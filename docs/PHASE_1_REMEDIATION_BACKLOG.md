# Phase 1 security remediation backlog

This is the security release gate. The first five implementation slices are merged; do not begin product enhancements until the remaining verification and deployment work is complete.

## Completed implementation phases

- [x] **Phase 1.1 — Authentication:** signed expiring bearer tokens for admin, citizen, and authority; secure token storage in Flutter; logout clearing; role guards; legacy username-only reset disabled.
- [x] **Phase 1.2 — Resource ownership:** citizen complaints scoped to the authenticated account; authority queue and evidence reports scoped to stable authority IDs; exact complaint linkage; ambiguous authority names rejected.
- [x] **Phase 1.3 — Password recovery:** non-enumerating email code flow; keyed code hashes; 10-minute expiry; single-use; attempt and request limits; token version invalidation.
- [x] **Phase 1.4 — Evidence security:** strict base64 and image-signature validation; decoded size limit; generated names; private storage; authenticated owner-only evidence retrieval; public Flask static serving disabled.
- [x] **Phase 1.5 — Workflow integrity:** complaint status and outbox event committed atomically; idempotent notification event keys; retryable delivery outside the complaint transaction; admin retry endpoint.

## Remaining release-gate work

### Identity and authentication verification
- [ ] Add email verification during citizen registration; the password reset flow proves access to the registered inbox but registration does not currently verify ownership.
- [ ] Add route-level integration tests for every protected admin, citizen, authority, and evidence endpoint, including cross-user and cross-role denial.
- [ ] Add an explicit expired-token test and verify 401 handling/re-login UX in all Flutter clients.
- [ ] Add admin authentication rate limiting and audit logs for sensitive operations.

### Password recovery and notifications
- [ ] Run an end-to-end password reset test against the configured Gmail account, including delivery failure and resend limits.
- [ ] Configure a scheduled/monitored caller for `POST /admin/notifications/process` so pending outbox events are retried even when no authority status update occurs.
- [ ] Test notification retries, stale processing leases, manual failed-event retry, and provider-accepted/email-commit crash recovery.
- [ ] Review legacy resolved complaints before manually creating notifications; old rows are intentionally not re-enqueued automatically.

### Evidence and data verification
- [ ] Manually verify legacy evidence migration on a copy of the real deployment database and confirm old public image URLs return 404.
- [ ] Verify the reverse proxy/web server does not expose legacy static image directories or the private evidence directory.
- [ ] Confirm private directory ownership, permissions, backups, retention, and restore behavior.
- [ ] Perform end-to-end upload/retrieval tests with valid and invalid image files on target mobile devices.

### Deployment and operational readiness
- [ ] Configure production `FLASK_SECRET_KEY`, `GROQ_API_KEY`, `PASSWORD_RESET_SENDER`, and `NOTIFICATION_SENDER` securely.
- [ ] Enforce HTTPS, exact CORS origins, secure cookie settings, and network restrictions.
- [ ] Verify database backups, migrations, restore procedures, logging, monitoring, and incident response.
- [ ] Complete manual testing of login, logout, expiry, password reset, complaint ownership, authority assignment, evidence access, and notifications.

## Current release decision

**Not production-ready yet.** Security code phases 1.1–1.5 are implemented and CI-tested, but email delivery, deployment-specific file migration, end-to-end authorization, monitoring, and release verification still require manual validation.

No product enhancements should be started until the remaining release-gate items are closed.
