import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from notification_outbox import notification_event_key, notification_failure_status


class NotificationOutboxHelperTests(unittest.TestCase):
    def test_event_key_is_stable_and_event_specific(self):
        self.assertEqual(notification_event_key("42"), "complaint:42:resolved")
        self.assertEqual(
            notification_event_key("42", "rejected"), "complaint:42:rejected"
        )

    def test_failures_are_retried_until_max_attempts(self):
        self.assertEqual(notification_failure_status(1), "pending")
        self.assertEqual(notification_failure_status(4), "pending")
        self.assertEqual(notification_failure_status(5), "failed")
        self.assertEqual(notification_failure_status(8), "failed")


if __name__ == "__main__":
    unittest.main()
