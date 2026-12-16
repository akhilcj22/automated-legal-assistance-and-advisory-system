# Phase 1 security remediation backlog

This is the Phase 1 security release backlog. Do not start product or UI enhancements until the remaining release gates are implemented, reviewed, and tested. The table below records the original baseline findings; it is historical context, not a statement that every listed vulnerability still exists on current main.

## Original findings (baseline before Phase 1 remediation)

| Area | Current behavior | Required outcome |
|---|---|---|
| Citizen identity | `/register_complaint` falls back to the caller-controlled `Username` header; `/view_user_complaints` trusts that header directly. | Derive the user exclusively from a verified access token/session and enforce ownership in the database query. |
| Authority identity | `/view_authority_complaints` trusts `Authority-Name`; `/update_authority_complaint_status` accepts an authority name in the request body. | Derive authority identity from verified credentials; authorize assignment and status changes against the specific complaint ID. |
| Admin access | `/emails`, `/update_status/<email_id>`, `/reload`, `/add_authority`, and `/get_authorities` have no server-side admin guard. | Require an authenticated admin role on every admin operation. |
| Password recovery | `/verify_user` reveals whether a username exists; `/reset_password` changes a password using only a username and new password. | Replace with an opaque, single-use, short-lived challenge delivered to a verified contact method; rate-limit and avoid account enumeration. |
| Evidence | `/complaints` lists all reports; `/complaints/<id>` exposes report details; `/static/images/<filename>` serves uploaded evidence publicly. | Enforce ownership/role access for metadata and evidence; store files outside the public web root and serve only after authorization. |
| Upload validation | Base64 image input is decoded without strict base64 validation, content signature/MIME checks, decoded-size enforcement, or generated safe extension. | Validate encoded and decoded size, allowlisted formats, file signatures, and safe generated names; reject malformed content. |
| Complaint resolution | Authority status update selects the first processed email assigned to a supplied authority name, then matches a citizen complaint by sender. | Require a complaint identifier, verify assignment, update only that record, and commit the state transition atomically. |
| Session lifecycle | Login routes set Flask session values, but Flutter clients persist local identity strings/booleans and do not maintain an authenticated cookie or bearer-token contract. | Define a documented API token/session contract; migrate all citizen, authority, and admin requests, logout, expiry, and unauthorized handling together. |
| Operational endpoints | `/debug` exposes operational data; `/reload` can trigger Gmail/AI/database processing without an access guard. | Remove debug exposure and restrict operational tasks to authorized administrators with audit logging. |

## Implementation sequence

### 1. Authentication contract and client migration
- [ ] Introduce signed, expiring access tokens (or a verified cookie-session mechanism supported by every Flutter client).
- [ ] Return identity and role from login; never accept identity from caller-controlled headers or body fields.
- [ ] Add shared authenticated HTTP handling in citizen and admin apps.
- [ ] Persist tokens using secure storage, not plain preferences; implement logout and expiry handling.
- [ ] Add tests for missing, malformed, expired, and wrong-role credentials.

### 2. Server-side authorization and ownership
- [ ] Add role guards for admin, citizen, and authority routes.
- [ ] Scope citizen complaint reads and writes to the authenticated user.
- [ ] Scope authority reads and updates to the authenticated authority and assigned complaint.
- [ ] Protect authority management and all processed-email operations as admin-only.
- [ ] Remove or restrict `/debug`; protect `/reload` and operational actions.
- [ ] Add cross-role and cross-user negative tests for every protected route.

### 3. Password recovery
- [ ] Add a verified email/OTP challenge flow with cryptographically random tokens.
- [ ] Store only a hash of the reset token, with expiry and single-use semantics.
- [ ] Rate-limit verification and reset attempts; return non-enumerating responses.
- [ ] Remove the username-only reset endpoint and old username-existence UI.
- [ ] Test replay, expiry, invalid token, enumeration, and successful reset.

### 4. Evidence and upload security
- [ ] Validate JSON shape, strict base64, decoded byte count, MIME allowlist, and file signature.
- [ ] Generate opaque filenames and store files outside the public static directory.
- [ ] Add authenticated evidence download with owner/role checks.
- [ ] Remove public static serving of evidence and unrestricted report listing.
- [ ] Test malformed, oversized, mismatched, unauthorized, and valid uploads.

### 5. Complaint workflow integrity
- [ ] Use a complaint ID for authority status updates.
- [ ] Verify that the authenticated authority is assigned to that exact complaint.
- [ ] Update processed/resolved/citizen complaint records in one database transaction.
- [ ] Make notification delivery idempotent and move external email sending outside the transaction.
- [ ] Test duplicate requests, invalid transitions, unrelated same-sender complaints, and notification retries.

### 6. Verification and release gate
- [ ] Add isolated backend tests that do not initialize Gmail, transformer models, or external APIs at import time.
- [ ] Add route-level tests for all roles and sensitive resources.
- [ ] Run backend CI and both Flutter analyze/test jobs.
- [ ] Perform manual integration testing with real token expiry, logout, and role-isolation cases.
- [ ] Review deployment secrets, HTTPS, CORS origins, cookie/token settings, backups, and audit logging.
- [ ] Do not accept real sensitive complaint/evidence data until all release-gate items pass.

## Current release decision

**Not production-ready.** The merged configuration hardening (secret key, environment-based credentials, CORS allowlist, upload request-size cap, and debug-off) is useful but does not close the authorization, password-reset, evidence-access, or workflow-integrity vulnerabilities above.

No product enhancements should be started until the release gate is complete.


## Implementation progress (December 2026)

- Phase 1.2 resource ownership: implemented in the merged backend and documented in `docs/PHASE_1_2_RESOURCE_OWNERSHIP.md`.
- Phase 1.3 password recovery: implemented in the merged backend and citizen app; email ownership at registration remains a release requirement. See `docs/PHASE_1_3_PASSWORD_RECOVERY.md`.
- Phase 1.4 private evidence storage: implemented in the merged backend and authority app. See `docs/PHASE_1_4_PRIVATE_EVIDENCE.md`.
- Phase 1.1 authentication foundation: implemented in the merged backend; see `docs/PHASE_1_1_AUTHENTICATION.md`.
- Phase 1.2 resource ownership: implemented in the merged backend; see `docs/PHASE_1_2_RESOURCE_OWNERSHIP.md`.
- Phase 1.3 password recovery: implemented in the merged backend and citizen app. Registration email ownership verification remains outstanding; see `docs/PHASE_1_3_PASSWORD_RECOVERY.md`.
- Phase 1.4 private evidence storage: implemented in the merged backend and authority app; see `docs/PHASE_1_4_PRIVATE_EVIDENCE.md`.
- Phase 1.5 notification outbox: merged into `main` in PR #25. The worker still needs to be deployed, scheduled, and monitored; see `docs/PHASE_1_5_NOTIFICATION_OUTBOX.md`.
- Phase 1.6: PR #27 adds isolated route tests and lazy external-service initialization. Its CI run completed successfully with 32 tests. The tests are targeted samples, not exhaustive coverage of every protected route or negative role/ownership case. PR #27 remains under review; see `docs/PHASE_1_6_RELEASE_VERIFICATION.md`.
- Remaining release gates include route coverage expansion, rate limiting for sensitive/public endpoints (including `/ask`), registration email verification, worker scheduling, and infrastructure checks for HTTPS, secrets, CORS, durable evidence storage, backups, audit controls, and deployment smoke tests.
