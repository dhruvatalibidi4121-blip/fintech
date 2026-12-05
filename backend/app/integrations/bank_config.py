"""Typed, immutable view of the bank integration configuration.

Secrets live only in the backend process environment. ``public_summary`` is the
only representation that may be returned to clients or written to logs.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.config import settings

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


@dataclass(frozen=True)
class BankConfig:
    enabled: bool
    demo_mode: bool
    base_url: str
    api_key: str
    api_secret: str
    partner_id: str
    enquiry_path: str
    products_path: str
    eligibility_path: str
    verify_path: str
    auth_header: str
    auth_scheme: str
    signature_header: str
    timeout_seconds: float
    max_retries: int
    verify_ttl_seconds: int
    environment: str

    @classmethod
    def from_settings(cls) -> "BankConfig":
        return cls(
            enabled=settings.BANK_INTEGRATION_ENABLED,
            demo_mode=settings.BANK_DEMO_MODE,
            base_url=settings.BANK_API_BASE_URL.strip(),
            api_key=settings.BANK_API_KEY,
            api_secret=settings.BANK_API_SECRET,
            partner_id=settings.BANK_API_PARTNER_ID.strip(),
            enquiry_path=settings.BANK_API_ENQUIRY_PATH,
            products_path=settings.BANK_API_PRODUCTS_PATH,
            eligibility_path=settings.BANK_API_ELIGIBILITY_PATH,
            verify_path=settings.BANK_API_VERIFY_PATH,
            auth_header=settings.BANK_API_AUTH_HEADER,
            auth_scheme=settings.BANK_API_AUTH_SCHEME,
            signature_header=settings.BANK_API_SIGNATURE_HEADER,
            timeout_seconds=settings.BANK_API_TIMEOUT_SECONDS,
            max_retries=settings.BANK_API_MAX_RETRIES,
            verify_ttl_seconds=settings.BANK_VERIFY_TTL_SECONDS,
            environment=settings.ENV,
        )

    @property
    def has_credentials(self) -> bool:
        return bool(self.base_url and self.api_key)

    @property
    def provider_label(self) -> str:
        return self.partner_id or "Bank partner API"

    def missing_requirements(self) -> list[str]:
        """Human-readable missing configuration, without exposing values."""
        if not self.enabled:
            return [
                "Set BANK_INTEGRATION_ENABLED=true to enable a bank partner.",
                "Provide BANK_API_BASE_URL and BANK_API_KEY from an approved agreement.",
            ]
        if self.demo_mode:
            return []
        missing: list[str] = []
        if not self.base_url:
            missing.append("BANK_API_BASE_URL is required.")
        elif self.invalid_base_url():
            missing.append("BANK_API_BASE_URL must be a valid absolute URL.")
        elif self.insecure_base_url():
            missing.append("BANK_API_BASE_URL must use HTTPS outside development.")
        if not self.api_key:
            missing.append("BANK_API_KEY is required.")
        if not self.partner_id:
            missing.append("BANK_API_PARTNER_ID is recommended for partner routing.")
        return missing

    def invalid_base_url(self) -> bool:
        """True when a base URL is set but is not a usable absolute URL."""
        if not self.base_url:
            return False
        parsed = urlparse(self.base_url)
        return parsed.scheme not in ("http", "https") or not parsed.hostname

    def insecure_base_url(self) -> bool:
        if not self.base_url or self.invalid_base_url():
            return False
        parsed = urlparse(self.base_url)
        if parsed.scheme != "https":
            host = parsed.hostname or ""
            if self.environment != "development" or host not in LOCAL_HOSTS:
                return True
        return False

    def ready_for_verification(self) -> bool:
        """Minimum requirements to attempt an authenticated live probe."""
        return (
            self.enabled
            and not self.demo_mode
            and self.has_credentials
            and not self.invalid_base_url()
            and not self.insecure_base_url()
        )

    def configuration_issues(self) -> list[str]:
        """Actionable startup problems safe to log (never includes secrets)."""
        issues: list[str] = []
        if not self.enabled:
            return issues
        if self.demo_mode:
            issues.append(
                "BANK_DEMO_MODE=true - mock bank responses are used; no real bank is contacted."
            )
            return issues
        if not self.base_url:
            issues.append("BANK_API_BASE_URL is missing.")
        elif self.invalid_base_url():
            issues.append("BANK_API_BASE_URL must be an absolute URL such as https://host/path.")
        elif self.insecure_base_url():
            issues.append("BANK_API_BASE_URL must use HTTPS outside development.")
        if not self.api_key:
            issues.append("BANK_API_KEY is missing.")
        if not self.partner_id:
            issues.append("BANK_API_PARTNER_ID is not set (optional but recommended).")
        if self.timeout_seconds <= 0:
            issues.append("BANK_API_TIMEOUT_SECONDS must be greater than zero.")
        return issues

    def public_summary(self) -> dict:
        return {
            "enabled": self.enabled,
            "demo_mode": self.demo_mode,
            "provider": self.provider_label if (self.enabled and not self.demo_mode) else "",
            "has_credentials": self.has_credentials if self.enabled else False,
            "base_url_configured": bool(self.base_url) if self.enabled else False,
            "https": not self.insecure_base_url(),
            "environment": self.environment,
        }
