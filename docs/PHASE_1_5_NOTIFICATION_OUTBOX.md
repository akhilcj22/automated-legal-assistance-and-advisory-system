# Phase 1.5 — Transactional complaint status and notification outbox

## Complaint status transaction

For terminal authority status changes, the backend now performs the following in one SQLAlchemy transaction:
- Update the exact citizen complaint linked by `user_complaint_id`.
- Insert the resolved complaint record.
- Insert one notification outbox event using a unique event key.
- Delete the active processed-complaint row.

The database commit happens before any Gmail call. A notification failure therefore cannot roll back the complaint status or lose the durable notification event. For citizen-submitted complaints, the processing path resolves the stored username to the account's registered email address before creating the processed complaint, so notifications are addressed to the email inbox rather than the display username.

## Outbox behavior

- Event keys are deterministic: `complaint:<id>:resolved`.
- The unique event key prevents duplicate outbox rows for the same transition.
- Delivery attempts are claimed with a processing lease.
- Failures return to pending and are retried up to five attempts; exhausted events become failed.
- Successful delivery marks the outbox row sent and the resolved complaint notified.
- The API attempts delivery immediately after the status transaction commits.
- Admins can process pending events using `POST /admin/notifications/process`; send `{"retry_failed": true}` to reset failed events for another attempt.
- Configure `NOTIFICATION_SENDER` in `Backend-code/.env`.

## Delivery guarantee and operational notes

Email delivery is **at-least-once**, not exactly-once. If a worker crashes after the provider accepts an email but before the outbox row is marked sent, a later lease retry may send a duplicate. The unique event key prevents duplicate queue records but cannot make Gmail delivery transactional.

The old database-only `track_status_changes` loop was removed. Existing resolved rows are not automatically re-enqueued because their previous delivery state is uncertain; review them manually before creating new notifications.

## Verification

Unit tests cover deterministic event keys, idempotent outbox insertion, and retry exhaustion. Backend CI compiles the application and runs the complete security test suite.
