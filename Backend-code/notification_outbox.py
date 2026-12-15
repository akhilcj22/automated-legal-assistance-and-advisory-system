"""Idempotency and retry policy helpers for notification delivery."""


def notification_event_key(complaint_id, event_type="resolved"):
    return f"complaint:{complaint_id}:{event_type}"


def notification_failure_status(attempts, max_attempts=5):
    return "failed" if attempts >= max_attempts else "pending"
