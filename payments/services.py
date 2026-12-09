"""Idempotency and retry-safety logic for payments.

Views stay thin; all payment creation/transition rules live here so every
caller (present or future) gets the same guarantees:

* Retried creation with the same idempotency key (scoped per user) or the
  same provider reference (merchant/checkout request id) returns the
  existing record instead of double-charging.
* Status transitions run under ``select_for_update()`` inside
  ``transaction.atomic()``; ``Completed`` and ``Failed`` are terminal
  (matching the M-Pesa callback's guard), so duplicate/late callbacks
  neither flip the status nor re-apply ``Payment.save()`` side effects.
* External provider calls go through :func:`call_payment_provider`, which
  enforces an explicit timeout and converts provider/network failures to
  clean exceptions (no bare ``except:``, no secrets logged).
"""

import inspect
import logging
from typing import Any, Callable, Optional, Tuple, Union

from django.db import IntegrityError, transaction
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import RequestException
from requests.exceptions import Timeout as RequestsTimeout

from .models import Payment

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 10.0

KNOWN_STATUSES = {"Pending", "Completed", "Failed"}
TERMINAL_STATUSES = {"Completed", "Failed"}
VALID_PURPOSES = {value for value, _label in Payment.PURPOSE_CHOICES}


class PaymentProviderError(Exception):
    """A payment provider call failed (network/HTTP layer)."""


class PaymentProviderTimeout(PaymentProviderError):
    """A payment provider call exceeded its timeout."""


def _clean(value: Optional[str]) -> str:
    return (value or "").strip()


def _find_existing_payment(*, user, idempotency_key, merchant_request_id, checkout_request_id):
    """Return the payment matching any supplied idempotency key/reference.

    Must be called inside ``transaction.atomic()`` (uses ``select_for_update``).
    Idempotency keys are scoped to the user; provider references are
    provider-unique, so they dedupe globally.
    """
    qs = Payment.objects.select_for_update()
    if idempotency_key:
        existing = qs.filter(user=user, idempotency_key=idempotency_key).first()
        if existing is not None:
            return existing
    if checkout_request_id:
        existing = qs.filter(checkout_request_id=checkout_request_id).first()
        if existing is not None:
            return existing
    if merchant_request_id:
        existing = qs.filter(merchant_request_id=merchant_request_id).first()
        if existing is not None:
            return existing
    return None


def create_payment(
    *,
    user,
    phone: str,
    purpose: str,
    merchant_request_id: str = "",
    checkout_request_id: str = "",
    idempotency_key: Optional[str] = None,
    description: str = "",
) -> Tuple[Payment, bool]:
    """Create a ``Pending`` payment, safely retryable.

    Returns ``(payment, created)``. A retry carrying an already-used
    idempotency key (for this user) or provider reference returns the
    original record with ``created=False`` instead of inserting a duplicate
    (the model's conditional unique constraints are the backstop under
    concurrency). ``idempotency_key`` values that are empty/blank are
    stored as ``NULL`` so unrelated key-less payments never collide.
    """
    if purpose not in VALID_PURPOSES:
        raise ValueError(f"unknown payment purpose: {purpose!r}")
    phone = _clean(phone)
    if not phone:
        raise ValueError("phone is required")
    merchant_request_id = _clean(merchant_request_id)
    checkout_request_id = _clean(checkout_request_id)
    idempotency_key = _clean(idempotency_key) or None

    with transaction.atomic():
        existing = _find_existing_payment(
            user=user,
            idempotency_key=idempotency_key,
            merchant_request_id=merchant_request_id,
            checkout_request_id=checkout_request_id,
        )
        if existing is not None:
            return existing, False
        try:
            # Inner atomic = savepoint: an IntegrityError from losing a
            # concurrently-inserted unique key/reference rolls back only
            # this insert, leaving the outer transaction usable for re-read.
            with transaction.atomic():
                payment = Payment.objects.create(
                    user=user,
                    phone=phone,
                    purpose=purpose,
                    merchant_request_id=merchant_request_id,
                    checkout_request_id=checkout_request_id,
                    idempotency_key=idempotency_key,
                    description=description,
                    status="Pending",
                )
            return payment, True
        except IntegrityError:
            existing = _find_existing_payment(
                user=user,
                idempotency_key=idempotency_key,
                merchant_request_id=merchant_request_id,
                checkout_request_id=checkout_request_id,
            )
            if existing is None:
                raise
            return existing, False


def transition_payment_status(payment: Union[Payment, int], new_status: str) -> Payment:
    """Move a payment to ``new_status`` exactly once, under row lock.

    Repeating the current status, or attempting to move out of a terminal
    status (``Completed``/``Failed``), is a no-op that returns the locked
    row unchanged — so duplicate provider callbacks cannot flip or
    re-credit a settled payment. Unknown target statuses are rejected.
    """
    if new_status not in KNOWN_STATUSES:
        raise ValueError(f"unknown payment status: {new_status!r}")
    pk = payment.pk if isinstance(payment, Payment) else payment
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=pk)
        if locked.status == new_status or locked.status in TERMINAL_STATUSES:
            return locked
        if locked.status not in KNOWN_STATUSES and locked.status != "Pending":
            # Legacy/unrecognised current status: allow settling into a
            # known one rather than wedging the payment forever.
            pass
        elif locked.status != "Pending":
            return locked
        locked.status = new_status
        # Full save (not update_fields): Payment.save() applies the
        # completion side effects (subscription/expiry) on this transition.
        locked.save()
        return locked


def complete_payment(payment: Union[Payment, int]) -> Payment:
    return transition_payment_status(payment, "Completed")


def fail_payment(payment: Union[Payment, int]) -> Payment:
    return transition_payment_status(payment, "Failed")


def call_payment_provider(
    func: Callable[..., Any],
    /,
    *args: Any,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    **kwargs: Any,
) -> Any:
    """Call an external payment-provider function with an enforced timeout.

    ``timeout`` is injected only when the callable accepts a ``timeout``
    argument (e.g. ``requests.post(..., timeout=...)``) and the caller did
    not pass one explicitly. Provider timeouts raise
    :class:`PaymentProviderTimeout`; other provider/network errors raise
    :class:`PaymentProviderError`. Only the exception type is logged —
    never arguments, payloads, or credentials.
    """
    if timeout is None or timeout <= 0:
        raise ValueError("timeout must be positive")
    if "timeout" not in kwargs:
        try:
            params = inspect.signature(func).parameters
        except (TypeError, ValueError):
            params = {}
        if "timeout" in params or any(
            p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()
        ):
            kwargs["timeout"] = timeout
    try:
        return func(*args, **kwargs)
    except (TimeoutError, RequestsTimeout) as exc:
        logger.warning(
            "Payment provider call timed out (%s)", type(exc).__name__
        )
        raise PaymentProviderTimeout("payment provider timed out") from exc
    except (RequestException, RequestsConnectionError, ConnectionError, OSError) as exc:
        logger.warning(
            "Payment provider call failed (%s)", type(exc).__name__
        )
        raise PaymentProviderError("payment provider call failed") from exc
