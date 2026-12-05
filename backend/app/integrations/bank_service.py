"""High-level bank integration state machine: pending / demo / live.

Live mode is only reported after an authenticated call to the configured
partner succeeds. Until then the platform behaves honestly: enquiries are
captured locally and marked "Pending Bank Integration". Demo mode is explicit
and every simulated response is labelled as such.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from app.integrations.bank_client import BankAPIError, BankClient
from app.integrations.bank_config import BankConfig

logger = logging.getLogger("gram-setu.bank")

PENDING = "pending"
DEMO = "demo"
LIVE = "live"

STATE_META = {
    PENDING: {
        "label": "Pending Bank Integration",
        "indicator": "red",
        "connected": False,
    },
    DEMO: {
        "label": "Demo Mode",
        "indicator": "yellow",
        "connected": False,
    },
    LIVE: {
        "label": "Live Integration",
        "indicator": "green",
        "connected": True,
    },
}

_verify_lock = threading.Lock()
_verify_cache: dict[str, Any] = {"key": None, "at": 0.0, "ok": False, "error": None}


class BankStateError(Exception):
    """Raised when an action requires a state the integration is not in."""


class BankValidationError(Exception):
    """Raised when input for a bank-facing action is invalid."""


def reset_cache() -> None:
    with _verify_lock:
        _verify_cache.update({"key": None, "at": 0.0, "ok": False, "error": None})


def _cache_key(config: BankConfig) -> tuple[str, str]:
    return (config.base_url, config.partner_id)


def _verified(config: BankConfig) -> tuple[bool, str | None]:
    key = _cache_key(config)
    now = time.time()
    with _verify_lock:
        if (
            _verify_cache["key"] == key
            and now - _verify_cache["at"] < config.verify_ttl_seconds
        ):
            return bool(_verify_cache["ok"]), _verify_cache["error"]

    ok = False
    error: str | None = None
    try:
        BankClient(config).verify()
        ok = True
    except BankAPIError as exc:
        error = exc.message
        logger.warning("Bank partner verification failed: %s", exc.message)
    except Exception:  # noqa: BLE001 - never leak internals or crash status
        error = "Bank partner verification failed"
        logger.exception("Unexpected error while verifying bank partner")

    with _verify_lock:
        _verify_cache.update({"key": key, "at": time.time(), "ok": ok, "error": error})
    return ok, error


def current_state() -> str:
    config = BankConfig.from_settings()
    if not config.enabled:
        return PENDING
    if config.demo_mode:
        return DEMO
    if not config.has_credentials or config.invalid_base_url() or config.insecure_base_url():
        return PENDING
    ok, _ = _verified(config)
    return LIVE if ok else PENDING


def is_live() -> bool:
    return current_state() == LIVE


def is_demo() -> bool:
    return current_state() == DEMO


def provider_label() -> str:
    config = BankConfig.from_settings()
    if current_state() == LIVE:
        return config.provider_label
    if current_state() == DEMO:
        return "Demo Bank Partner (simulated)"
    return ""


def connect_status() -> dict[str, Any]:
    config = BankConfig.from_settings()
    state = current_state()
    meta = STATE_META[state]
    requirements: list[str] = []
    message: str
    verified_error: str | None = None

    if state == PENDING:
        if not config.enabled:
            message = (
                "Bank integration is not enabled. Loan schemes, indicative "
                "eligibility and enquiries remain available; enquiries are saved "
                "as Pending Bank Integration."
            )
        elif not config.has_credentials:
            message = (
                "Bank credentials are not configured. Enquiries are saved as "
                "Pending Bank Integration until an approved partner API is connected."
            )
        elif config.invalid_base_url():
            message = (
                "BANK_API_BASE_URL is not a valid absolute URL (expected "
                "https://host/path). Enquiries are saved as Pending Bank Integration."
            )
        elif config.insecure_base_url():
            message = (
                "Bank partner URL must use HTTPS outside development. Enquiries "
                "are saved as Pending Bank Integration."
            )
        else:
            _, verified_error = _verified(config)
            message = (
                "Bank partner could not be verified"
                + (f" ({verified_error})." if verified_error else ".")
                + " Enquiries are saved as Pending Bank Integration until verification succeeds."
            )
        requirements = config.missing_requirements()
        if (
            config.ready_for_verification()
            and verified_error
        ):
            requirements.append("Verify the partner credentials, endpoint and network access.")
    elif state == DEMO:
        message = (
            "Demo mode is ON. Sample products and simulated responses are used; "
            "no real bank is contacted and nothing shown is a real approval."
        )
        requirements = ["Set BANK_DEMO_MODE=false and provide partner credentials to go live."]
    else:
        message = (
            "Connected to the configured bank partner. Consented enquiries are "
            "submitted to the partner; approval still depends on lender verification."
        )

    return {
        **config.public_summary(),
        "state": state,
        "mode": state,
        "connected": meta["connected"],
        "label": meta["label"],
        "indicator": meta["indicator"],
        "provider": provider_label(),
        "message": message,
        "requirements": requirements,
        "can_submit": state in (DEMO, LIVE),
        "demo": state == DEMO,
    }


DEMO_PRODUCTS: list[dict[str, Any]] = [
    {
        "id": "demo-agri-term",
        "bank_name": "Demo Agri Bank (Simulated)",
        "product_name": "Demo Agri Term Loan",
        "description": "Simulated product for testing the dashboard. Not a real offer.",
        "min_loan_amount": 50000,
        "max_loan_amount": 1000000,
        "interest_rate_min": 8.5,
        "interest_rate_max": 12.0,
        "tenure_months_min": 12,
        "tenure_months_max": 84,
        "processing_fee_note": "Simulated: up to 1% (demo only)",
        "eligibility": ["Simulated: rural micro-enterprise", "Simulated: basic KYC"],
        "required_documents": ["Simulated: ID proof", "Simulated: business plan"],
        "official_url": "",
        "is_demo": True,
        "simulated": True,
    },
    {
        "id": "demo-mudra",
        "bank_name": "Demo Mudra Partner (Simulated)",
        "product_name": "Demo Micro Enterprise Loan",
        "description": "Simulated Mudra-style product. No application is sent to a bank.",
        "min_loan_amount": 10000,
        "max_loan_amount": 1000000,
        "interest_rate_min": 9.0,
        "interest_rate_max": 14.0,
        "tenure_months_min": 12,
        "tenure_months_max": 60,
        "processing_fee_note": "Simulated: as per demo policy",
        "eligibility": ["Simulated: non-farm micro-enterprise"],
        "required_documents": ["Simulated: KYC", "Simulated: business proof"],
        "official_url": "",
        "is_demo": True,
        "simulated": True,
    },
]


def get_products() -> dict[str, Any]:
    config = BankConfig.from_settings()
    state = current_state()
    if state == DEMO:
        return {"state": state, "simulated": True, "products": DEMO_PRODUCTS}
    if state == PENDING:
        return {"state": state, "simulated": False, "products": []}
    products = BankClient(config).get_products()
    return {"state": state, "simulated": False, "products": products}


def check_eligibility(payload: dict[str, Any]) -> dict[str, Any]:
    config = BankConfig.from_settings()
    state = current_state()
    if state == PENDING:
        raise BankStateError("Bank integration is pending; live eligibility checks are unavailable.")
    if state == DEMO:
        raw_amount = payload.get("requested_amount", 0)
        try:
            amount = float(raw_amount or 0)
        except (TypeError, ValueError) as exc:
            raise BankValidationError("requested_amount must be a number") from exc
        if amount < 0:
            raise BankValidationError("requested_amount must be zero or positive")
        return {
            "state": DEMO,
            "simulated": True,
            "eligible": amount <= 1_000_000,
            "note": "Simulated eligibility in demo mode. Not a lender decision.",
        }
    result = BankClient(config).check_eligibility(payload)
    return {"state": LIVE, "simulated": False, "result": result}


def submit_enquiry(enquiry_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    config = BankConfig.from_settings()
    state = current_state()
    if state == PENDING:
        return {
            "ok": False,
            "state": PENDING,
            "simulated": False,
            "status": "pending",
            "error": "Bank integration is pending; enquiry stored locally.",
            "reference": None,
        }
    if state == DEMO:
        return {
            "ok": True,
            "state": DEMO,
            "simulated": True,
            "status": "demo",
            "reference": f"DEMO-{enquiry_id[:8].upper()}",
            "error": None,
        }
    try:
        result = BankClient(config).submit_enquiry(payload)
        return {
            "ok": True,
            "state": LIVE,
            "simulated": False,
            "status": "submitted",
            "reference": result.get("reference"),
            "error": None,
        }
    except BankAPIError as exc:
        logger.warning("Bank enquiry submission failed: %s", exc.message)
        return {
            "ok": False,
            "state": LIVE,
            "simulated": False,
            "status": "error",
            "reference": None,
            "error": exc.message,
        }
    except Exception:  # noqa: BLE001 - never 500 the enquiry flow
        logger.exception("Unexpected error while submitting bank enquiry")
        return {
            "ok": False,
            "state": LIVE,
            "simulated": False,
            "status": "error",
            "reference": None,
            "error": "Bank partner request failed unexpectedly",
        }


def log_configuration() -> None:
    config = BankConfig.from_settings()
    if not config.enabled:
        logger.info(
            "Bank integration: disabled (pending). Loan dashboard continues in local mode."
        )
    elif config.demo_mode:
        logger.info("Bank integration: DEMO mode (simulated responses; no real bank calls).")
    else:
        for problem in config.configuration_issues():
            logger.warning("Bank integration config: %s", problem)
        if config.ready_for_verification():
            logger.info(
                "Bank integration: configured for %s; live state requires a successful authenticated probe.",
                config.provider_label,
            )
        else:
            logger.error(
                "Bank integration: enabled but not ready; the dashboard will show Pending Bank Integration."
            )
