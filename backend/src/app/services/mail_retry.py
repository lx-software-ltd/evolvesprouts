"""Retry decisions for a mail failure that no longer carries the AWS exception."""

from __future__ import annotations

from app.utils.retry import RETRYABLE_AWS_ERROR_CODES, _is_retryable_exception

# The kit reports a SES code, or the exception type when there is no code.
_RETRYABLE_NAMES = RETRYABLE_AWS_ERROR_CODES | {
    "ConnectionError",
    "TimeoutError",
    "ConnectTimeoutError",
    "ReadTimeoutError",
    "EndpointConnectionError",
}


class MailDeliveryError(RuntimeError):
    """SES did not accept the message. ``code`` is a SES code or an exception name."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def mail_failure_is_retryable(exc: Exception) -> bool:
    """True for a throttled or disconnected send, including a kit result code."""
    if isinstance(exc, MailDeliveryError):
        return exc.code in _RETRYABLE_NAMES
    return _is_retryable_exception(exc, retryable_error_codes=RETRYABLE_AWS_ERROR_CODES)
