# Phase 1.5 — Transactional notification outbox

## What changed

- A resolved complaint and its notification event are committed in one database transaction.
- Email delivery no longer runs inside the authority's status-update request.
- Each event has a deterministic unique key (`complaint-resolved:<complaint-id>`) so the same resolution cannot enqueue duplicate events.
- Citizen complaints resolve their recipient from the registered user record. The username in `UserComplaint.from_user` is never treated as an email address.
- Gmail-originated complaints use the sender address only after basic address validation.
- Delivery is performed by a separate worker script: `python process_notifications.py`.
- Failed sends retry with exponential backoff, capped at six hours, and stop after five attempts.
- A worker lock prevents two workers from claiming the same pending row at the same time. Locks older than ten minutes are recovered.
- Provider error details are not stored; only the exception class is recorded to avoid persisting addresses, tokens, or message contents.

## Delivery semantics

This is an at-least-once outbox. A process can crash after the mail provider accepts a message but before the database marks the event as sent. In that narrow window, a retry can deliver a duplicate. Exactly-once delivery cannot be guaranteed without provider-side idempotency support.

## Worker schedule

Run from the `Backend-code` directory with the same Python environment used by the Flask backend. Example cron entry (replace the paths with the deployment's actual paths):

```cron
*/5 * * * * cd /path/to/ALAAS/Backend-code && /path/to/venv/bin/python process_notifications.py >> /var/log/alaas-notifications.log 2>&1
```

Configure `NOTIFICATION_SENDER` in `.env` to select the verified Gmail sender address. The default remains the sender previously used by the application.

## Verification

The helper tests cover recipient validation, message generation, bounded retry delay, and terminal retry state. Backend CI also compiles the worker and app and runs the security test suite.
