import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import (
    Column, DateTime, Integer, MetaData, String, Table, Text, create_engine, insert, select
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from notification_worker import process_notification_outbox


class FakeGmail:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail
        self.messages = []

    def send_message(self, **kwargs):
        if self.should_fail:
            raise RuntimeError("simulated provider failure")
        self.messages.append(kwargs)


class NotificationWorkerTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        metadata = MetaData()
        self.outbox = Table(
            "notification_outbox", metadata,
            Column("id", String(300), primary_key=True),
            Column("recipient_email", String(254), nullable=False),
            Column("subject", String(255), nullable=False),
            Column("body", Text, nullable=False),
            Column("status", String(20), nullable=False),
            Column("attempts", Integer, nullable=False),
            Column("created_at", DateTime, nullable=False),
            Column("next_attempt_at", DateTime, nullable=False),
            Column("locked_at", DateTime),
            Column("sent_at", DateTime),
            Column("last_error", String(100)),
        )
        self.resolved = Table(
            "resolved_complaint", metadata,
            Column("id", String(255), primary_key=True),
            Column("status", String(50)),
        )
        metadata.create_all(self.engine)
        self.now = datetime.utcnow()
        with self.engine.begin() as connection:
            connection.execute(insert(self.outbox).values(
                id="complaint-resolved:42",
                recipient_email="citizen@example.com",
                subject="Resolved",
                body="Your complaint is resolved",
                status="pending",
                attempts=0,
                created_at=self.now,
                next_attempt_at=self.now,
            ))
            connection.execute(insert(self.resolved).values(id="42", status="resolved"))

    def tearDown(self):
        self.engine.dispose()

    def test_success_marks_outbox_and_complaint_notified(self):
        gmail = FakeGmail()
        result = process_notification_outbox(self.engine, gmail)
        with self.engine.connect() as connection:
            outbox = connection.execute(select(self.outbox)).mappings().one()
            complaint = connection.execute(select(self.resolved)).mappings().one()
        self.assertEqual(result["sent"], 1)
        self.assertEqual(outbox["status"], "sent")
        self.assertEqual(complaint["status"], "notified")
        self.assertEqual(gmail.messages[0]["to"], "citizen@example.com")

    def test_provider_failure_schedules_retry(self):
        gmail = FakeGmail(should_fail=True)
        result = process_notification_outbox(self.engine, gmail)
        with self.engine.connect() as connection:
            outbox = connection.execute(select(self.outbox)).mappings().one()
        self.assertEqual(result["retried"], 1)
        self.assertEqual(outbox["status"], "pending")
        self.assertEqual(outbox["attempts"], 1)
        self.assertEqual(outbox["last_error"], "RuntimeError")
        self.assertGreater(outbox["next_attempt_at"], self.now)

    def test_exhausted_attempt_becomes_failed(self):
        with self.engine.begin() as connection:
            connection.execute(
                self.outbox.update().values(attempts=4)
            )
        result = process_notification_outbox(
            self.engine, FakeGmail(should_fail=True), max_attempts=5
        )
        with self.engine.connect() as connection:
            outbox = connection.execute(select(self.outbox)).mappings().one()
        self.assertEqual(result["permanently_failed"], 1)
        self.assertEqual(outbox["status"], "failed")
        self.assertEqual(outbox["attempts"], 5)

    def test_stale_processing_lease_is_recovered(self):
        with self.engine.begin() as connection:
            connection.execute(
                self.outbox.update().values(
                    status="processing",
                    locked_at=self.now - timedelta(minutes=20),
                )
            )
        result = process_notification_outbox(self.engine, FakeGmail())
        self.assertEqual(result["sent"], 1)


if __name__ == "__main__":
    unittest.main()
