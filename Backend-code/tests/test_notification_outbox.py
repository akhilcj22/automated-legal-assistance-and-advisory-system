import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from notification_outbox import (
    NOTIFICATION_SUBJECT,
    resolution_notification_body,
    retry_delay,
    retry_state,
    resolution_event_id,
    valid_recipient,
)


class NotificationOutboxHelperTests(unittest.TestCase):
    def test_resolution_event_id_is_deterministic_and_validated(self):
        self.assertEqual(
            resolution_event_id("123"),
            "complaint-resolved:123",
        )
        with self.assertRaises(ValueError):
            resolution_event_id("")

    def test_recipient_parser_accepts_email_and_display_name(self):
        self.assertEqual(valid_recipient("user@example.com"), "user@example.com")
        self.assertEqual(
            valid_recipient("Citizen Name <user@example.com>"),
            "user@example.com",
        )

    def test_recipient_parser_rejects_usernames_and_invalid_addresses(self):
        self.assertIsNone(valid_recipient("citizen_username"))
        self.assertIsNone(valid_recipient("not-an-email"))
        self.assertIsNone(valid_recipient("user @example.com"))
        self.assertIsNone(valid_recipient("Citizen <user @example.com>"))
        self.assertIsNone(valid_recipient(None))

    def test_resolution_notification_has_expected_subject_and_content(self):
        self.assertIn("resolved", resolution_notification_body("Case", "2026-12-15"))
        self.assertEqual(
            NOTIFICATION_SUBJECT,
            "Status Update Notification - ALAAS",
        )

    def test_retry_backoff_is_bounded(self):
        self.assertEqual(retry_delay(1).total_seconds(), 300)
        self.assertEqual(retry_delay(2).total_seconds(), 600)
        self.assertEqual(retry_delay(20).total_seconds(), 21600)

    def test_retry_state_stops_after_max_attempts(self):
        self.assertEqual(retry_state(1), "pending")
        self.assertEqual(retry_state(4), "pending")
        self.assertEqual(retry_state(5), "failed")


if __name__ == "__main__":
    unittest.main()
