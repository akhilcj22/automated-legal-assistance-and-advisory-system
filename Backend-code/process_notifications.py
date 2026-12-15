"""Run pending complaint-resolution notifications without importing the Flask app.

Schedule this script from cron/systemd every five minutes. Run it from the
Backend-code directory using the backend virtual environment.
"""
from simplegmail import Gmail

from notification_worker import create_worker_engine, process_notification_outbox


if __name__ == "__main__":
    engine = create_worker_engine()
    gmail = Gmail()
    try:
        print(process_notification_outbox(engine, gmail))
    finally:
        engine.dispose()
