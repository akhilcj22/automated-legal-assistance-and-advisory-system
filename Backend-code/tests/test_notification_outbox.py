import sys
import unittest

from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from notification_outbox import (
    ensure_notification_event,
    notification_event_key,
    notification_failure_status,
)


Base = declarative_base()


class OutboxEventRecord(Base):
    __tablename__ = "test_outbox_events"
    id = Column(Integer, primary_key=True)
    event_key = Column(String(512), unique=True, nullable=False)
    complaint_id = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False)


class NotificationOutboxHelperTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        self.session = sessionmaker(bind=engine)()

    def tearDown(self):
        self.session.close()

    def test_event_key_is_stable_and_event_specific(self):
        self.assertEqual(notification_event_key("42"), "complaint:42:resolved")
        self.assertEqual(
            notification_event_key("42", "rejected"), "complaint:42:rejected"
        )

    def test_event_creation_is_idempotent(self):
        key = notification_event_key("42")
        first, created_first = ensure_notification_event(
            self.session, OutboxEventRecord, key,
            complaint_id="42", status="pending",
        )
        self.session.commit()
        second, created_second = ensure_notification_event(
            self.session, OutboxEventRecord, key,
            complaint_id="42", status="pending",
        )
        self.session.commit()
        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.id, second.id)
        self.assertEqual(self.session.query(OutboxEventRecord).count(), 1)

    def test_failures_are_retried_until_max_attempts(self):
        self.assertEqual(notification_failure_status(1), "pending")
        self.assertEqual(notification_failure_status(4), "pending")
        self.assertEqual(notification_failure_status(5), "failed")
        self.assertEqual(notification_failure_status(8), "failed")


if __name__ == "__main__":
    unittest.main()
