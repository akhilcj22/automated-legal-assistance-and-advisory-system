"""Run pending complaint-resolution email notifications.

Schedule this script from cron/systemd every five minutes. Run it from the
Backend-code directory using the same virtual environment as the Flask app.
"""
from app import app, process_notification_outbox


if __name__ == "__main__":
    with app.app_context():
        result = process_notification_outbox()
        print(result)
