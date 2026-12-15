"""Pure helpers for reliable complaint-resolution notifications."""
from datetime import timedelta
from email.utils import parseaddr


NOTIFICATION_SUBJECT = "Status Update Notification - ALAAS"


def valid_recipient(value):
    if not isinstance(value, str) or len(value) > 254:
        return None
    raw_value = value.strip()
    display_name, address = parseaddr(raw_value)
    if not address or address.count("@") != 1 or any(ch.isspace() for ch in address):
        return None
    if display_name and f"<{address}>" not in raw_value:
        return None
    if not display_name and raw_value != address:
        return None
    local, domain = address.rsplit("@", 1)
    if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
        return None
    return address


def resolution_event_id(complaint_id):
    value = str(complaint_id).strip()
    if not value or len(value) > 255:
        raise ValueError("Invalid complaint ID")
    return f"complaint-resolved:{value}"


def resolution_notification_body(subject, complaint_date):
    subject = (subject or "your complaint").strip()
    complaint_date = (complaint_date or "the submitted date").strip()
    return (
        "Dear User,\n\n"
        f"Your complaint with subject '{subject}' dated '{complaint_date}' "
        "has been marked as resolved.\n\n"
        "Best Regards,\nLegal Assistant"
    )


def retry_delay(attempts):
    """Exponential backoff capped at six hours."""
    return timedelta(minutes=min(5 * (2 ** max(0, attempts - 1)), 360))


def retry_state(attempts, max_attempts=5):
    return "failed" if attempts >= max_attempts else "pending"
