"""Backward-compatible import path.

The implementation moved to :mod:`app.integrations.bank_service` as part of the
modular bank integration architecture. Existing imports may keep using this
module.
"""

from app.integrations.bank_service import (  # noqa: F401
    DEMO,
    LIVE,
    PENDING,
    BankStateError,
    BankValidationError,
    check_eligibility,
    connect_status,
    current_state,
    get_products,
    is_demo,
    is_live,
    log_configuration,
    provider_label,
    reset_cache,
    submit_enquiry,
)
from app.integrations.bank_client import BankAPIError  # noqa: F401
from app.integrations.bank_config import BankConfig  # noqa: F401
