"""Low-level HTTP client for a bank / NBFC / LSP partner API.

The client is provider-agnostic and only calls endpoints explicitly configured
by the operator. Failures are converted into :class:`BankAPIError` values with
sanitised messages so credentials and raw partner payloads never leak to the
API response or logs.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from app.integrations.bank_auth import build_headers
from app.integrations.bank_config import BankConfig

logger = logging.getLogger("gram-setu.bank")


class BankAPIError(Exception):
    def __init__(self, message: str, *, status_code: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


class BankClient:
    def __init__(self, config: BankConfig):
        self.config = config

    # ---------- URL / transport ----------
    def _url(self, path: str) -> str:
        return self.config.base_url.rstrip("/") + "/" + path.lstrip("/")

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        retries: int | None = None,
    ) -> Any:
        raw = json.dumps(body, separators=(",", ":"), default=str).encode() if body is not None else None
        headers = build_headers(self.config, raw)
        attempts = max(1, int(retries if retries is not None else self.config.max_retries) + 1)
        try:
            timeout = max(1.0, min(float(self.config.timeout_seconds or 15.0), 120.0))
        except (TypeError, ValueError):
            timeout = 15.0
        last_error: Exception | None = None

        for attempt in range(attempts):
            try:
                response = httpx.request(
                    method,
                    self._url(path),
                    content=raw,
                    headers=headers,
                    timeout=timeout,
                )
            except httpx.TimeoutException:
                last_error = BankAPIError("Bank partner API timed out", retryable=True)
            except httpx.HTTPError:
                last_error = BankAPIError("Bank partner API is unreachable", retryable=True)
            except Exception as exc:  # noqa: BLE001 - invalid URL/TLS config must not 500
                logger.warning("Bank partner request could not be sent: %s", type(exc).__name__)
                last_error = BankAPIError("Bank partner API request could not be sent")
            else:
                if response.status_code in (401, 403):
                    raise BankAPIError(
                        "Bank partner rejected the configured credentials",
                        status_code=response.status_code,
                    )
                if response.status_code >= 500:
                    last_error = BankAPIError(
                        "Bank partner returned a server error",
                        status_code=response.status_code,
                        retryable=True,
                    )
                elif response.status_code >= 400:
                    raise BankAPIError(
                        f"Bank partner rejected the request (HTTP {response.status_code})",
                        status_code=response.status_code,
                    )
                else:
                    if not response.content:
                        return {}
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise BankAPIError("Bank partner returned invalid JSON") from exc

            # Only retry idempotent GETs / safe failures. Never retry POSTs that
            # could create a duplicate loan application.
            if method.upper() != "GET" or not isinstance(last_error, BankAPIError) or not last_error.retryable:
                break
            if attempt < attempts - 1:
                time.sleep(min(0.5 * (2**attempt), 2.0))

        raise last_error or BankAPIError("Bank partner request failed")

    # ---------- Operations ----------
    def verify(self) -> None:
        """Authenticated probe. Raises BankAPIError unless the partner answers 2xx."""
        path = self.config.verify_path or self.config.products_path
        self._request("GET", path, retries=0)

    def get_products(self) -> list[dict[str, Any]]:
        data = self._request("GET", self.config.products_path)
        return _normalise_products(data)

    def check_eligibility(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = self._request("POST", self.config.eligibility_path, body=payload, retries=0)
        return data if isinstance(data, dict) else {"result": data}

    def submit_enquiry(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = self._request("POST", self.config.enquiry_path, body=payload, retries=0)
        return {
            "reference": _reference(data),
            "response": data if isinstance(data, dict) else {"result": data},
        }


def _reference(data: Any) -> str | None:
    if not isinstance(data, dict):
        return None
    for key in ("reference", "reference_id", "enquiry_id", "lead_id", "id", "application_id"):
        value = data.get(key)
        if value:
            return str(value)
    nested = data.get("data")
    if isinstance(nested, dict):
        return _reference(nested)
    return None


def _pick(item: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in item and item[key] not in (None, ""):
            return item[key]
    return default


def _as_list(value: Any) -> list:
    """Coerce a partner field into a list without raising on odd shapes."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def _normalise_products(data: Any) -> list[dict[str, Any]]:
    rows: Any = data
    if isinstance(data, dict):
        for key in ("products", "loan_products", "items", "data"):
            value = data.get(key)
            if isinstance(value, list):
                rows = value
                break
            if isinstance(value, dict):
                for nested_key in ("products", "loan_products", "items"):
                    if isinstance(value.get(nested_key), list):
                        rows = value[nested_key]
                        break
    if not isinstance(rows, list):
        return []

    products: list[dict[str, Any]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        products.append(
            {
                "id": str(_pick(item, "id", "product_id", "code", default="")),
                "bank_name": str(_pick(item, "bank_name", "bank", "lender_name", "institution", default="Partner bank")),
                "product_name": str(_pick(item, "product_name", "name", "title", default="Loan product")),
                "description": str(_pick(item, "description", "details", default="")),
                "min_loan_amount": _pick(item, "min_loan_amount", "min_amount", "min", default=0),
                "max_loan_amount": _pick(item, "max_loan_amount", "max_amount", "max", default=0),
                "interest_rate_min": _pick(item, "interest_rate_min", "min_rate", "rate_min", default=0),
                "interest_rate_max": _pick(item, "interest_rate_max", "max_rate", "rate_max", default=0),
                "tenure_months_min": _pick(item, "tenure_months_min", "min_tenure", default=0),
                "tenure_months_max": _pick(item, "tenure_months_max", "max_tenure", default=0),
                "processing_fee_note": str(_pick(item, "processing_fee_note", "processing_fee", default="As per bank policy")),
                "eligibility": _as_list(_pick(item, "eligibility", "eligibility_criteria", default=[])),
                "required_documents": _as_list(_pick(item, "required_documents", "documents", default=[])),
                "official_url": str(_pick(item, "official_url", "url", default="")),
                "is_demo": False,
            }
        )
    return products
