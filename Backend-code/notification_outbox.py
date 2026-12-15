"""Idempotency and retry policy helpers for notification delivery."""


def notification_event_key(complaint_id, event_type="resolved"):
    return f"complaint:{complaint_id}:{event_type}"


def notification_failure_status(attempts, max_attempts=5):
    return "failed" if attempts >= max_attempts else "pending"


def ensure_notification_event(session, model, event_key, **values):
    """Add an outbox event once; leave commit control to the caller's transaction."""
    existing = session.query(model).filter_by(event_key=event_key).first()
    if existing is not None:
        return existing, False
    notification = model(event_key=event_key, **values)
    session.add(notification)
    return notification, True
