# Phase 1.6 — Release verification and production gate

## Automated verification added

- Flask startup no longer downloads or initializes Gmail, Groq, sentence-transformer, LangChain, or FAISS integrations. Those integrations initialize only when the corresponding email or AI feature is invoked.
- The database URL can be overridden with `DATABASE_URL`, allowing route tests to use an isolated in-memory SQLite database.
- Backend CI compiles the backend and runs the complete security test suite.
- Route integration tests cover:
  - Missing authority authentication.
  - Authority-to-authority evidence isolation.
  - Private evidence upload and authenticated retrieval.
  - Rejection of malformed evidence payloads.
  - Forged citizen identity headers being ignored.
  - Stale authority token versions being rejected.
  - Resolution and notification-outbox persistence in the same transaction.
- Bearer authentication tests cover missing, malformed, expired, valid, and wrong-role tokens.

## Required production deployment checks

These are environment- and account-dependent and cannot be verified by repository CI alone. Complete them on the actual deployment before accepting real complaints or evidence:

- [ ] Serve the API only behind HTTPS; redirect or block plaintext HTTP.
- [ ] Store `FLASK_SECRET_KEY`, Gmail credentials, Groq API key, and other secrets in the deployment secret manager; rotate any credentials previously committed or shared.
- [ ] Set `CORS_ORIGINS` to the exact trusted frontend origins; do not use a wildcard with credentials.
- [ ] Set `PRIVATE_EVIDENCE_DIR` to durable storage outside every public web root; verify OS-level permissions and backup encryption.
- [ ] Configure and test database backups and a restore procedure.
- [ ] Configure the notification worker cron/systemd schedule and alert on permanently failed outbox events.
- [ ] Verify Gmail sender authorization and deliverability.
- [ ] Add registration email ownership verification before relying on email-based password recovery in production.
- [ ] Perform deployment smoke tests for login, logout/token expiry, citizen/authority/admin role isolation, evidence access, password reset, and notification retry.
- [ ] Confirm access/audit logging, retention, incident response, and evidence deletion policies.
- [ ] Review the applicable privacy, legal, and data-protection obligations for the deployment jurisdiction.

## Release decision

The repository now has automated security unit and route tests, but production readiness is not declared. The deployment checks above require an operator with access to the target infrastructure and service accounts. Until they are complete and documented, use synthetic test data only and do not upload real complaints, personal information, or evidence.
