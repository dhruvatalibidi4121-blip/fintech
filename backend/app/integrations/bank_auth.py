"""Authentication helpers for the bank partner HTTP API.

Supports a bearer/API-key header and optional HMAC-SHA256 request signing.
Secrets are read from configuration at call time and never logged.
"""

from __future__ import annotations

import hashlib
import hmac

from app.integrations.bank_config import BankConfig


def build_headers(config: BankConfig, body: bytes | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/json",
        "User-Agent": "GramSetu/1.0 (+bank-integration)",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    if config.partner_id:
        headers["X-Partner-Id"] = config.partner_id

    scheme = config.auth_scheme.strip()
    token = config.api_key
    headers[config.auth_header] = f"{scheme} {token}".strip() if scheme else token

    signature = sign_body(config, body)
    if signature:
        headers[config.signature_header] = signature
    return headers


def sign_body(config: BankConfig, body: bytes | None) -> str | None:
    if not config.api_secret or body is None:
        return None
    return hmac.new(
        config.api_secret.encode(), body, hashlib.sha256
    ).hexdigest()
