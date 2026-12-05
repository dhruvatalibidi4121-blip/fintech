from __future__ import annotations

import hashlib
import hmac
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("gram-setu.razorpay")

PENDING_MESSAGE = "Payment Gateway Configuration Pending"


class PaymentNotConfigured(RuntimeError):
    pass


class PaymentGatewayError(RuntimeError):
    pass


def public_config() -> dict:
    return {
        "configured": settings.razorpay_configured,
        "mode": settings.razorpay_mode,
        "provider": "razorpay",
        "key_id": settings.RAZORPAY_KEY_ID if settings.razorpay_configured else "",
        "webhook_configured": bool(settings.RAZORPAY_WEBHOOK_SECRET),
        "message": (
            "Razorpay checkout is configured."
            if settings.razorpay_configured
            else PENDING_MESSAGE
        ),
    }


def _auth() -> tuple[str, str]:
    if not settings.razorpay_configured:
        raise PaymentNotConfigured(PENDING_MESSAGE)
    return settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET


def _url(path: str) -> str:
    return f"{settings.RAZORPAY_API_BASE_URL.rstrip('/')}/{path.lstrip('/')}"


def _amount_paise(amount: float) -> int:
    paise = int(round(float(amount) * 100))
    if paise <= 0:
        raise PaymentGatewayError("Payment amount must be greater than zero")
    return paise


def create_order(amount: float, receipt: str, notes: dict) -> dict:
    payload = {
        "amount": _amount_paise(amount),
        "currency": settings.RAZORPAY_CURRENCY,
        "receipt": receipt,
        "notes": notes,
        "payment_capture": 1,
    }
    try:
        response = httpx.post(
            _url("orders"),
            auth=_auth(),
            json=payload,
            timeout=settings.RAZORPAY_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        logger.error("Razorpay order request failed: %s", type(exc).__name__)
        raise PaymentGatewayError("Unable to reach the payment gateway") from exc
    if response.status_code >= 400:
        logger.error("Razorpay order creation failed with status %s", response.status_code)
        raise PaymentGatewayError("Payment gateway rejected the order")
    data = response.json()
    if not data.get("id"):
        raise PaymentGatewayError("Payment gateway returned an invalid order")
    return data


def verify_checkout_signature(order_id: str, payment_id: str, signature: str) -> bool:
    _, secret = _auth()
    expected = hmac.new(
        secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise PaymentNotConfigured(PENDING_MESSAGE)
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def fetch_payment(payment_id: str) -> dict:
    try:
        response = httpx.get(
            _url(f"payments/{payment_id}"),
            auth=_auth(),
            timeout=settings.RAZORPAY_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        logger.error("Razorpay payment fetch failed: %s", type(exc).__name__)
        raise PaymentGatewayError("Unable to verify the payment with the gateway") from exc
    if response.status_code >= 400:
        logger.error("Razorpay payment verification failed with status %s", response.status_code)
        raise PaymentGatewayError("Payment gateway could not verify this payment")
    return response.json()
