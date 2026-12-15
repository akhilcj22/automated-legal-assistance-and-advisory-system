# Legacy API security matrix

Source reviewed: Backend-code/app.py on the Phase 1 branch. This is a source-level assessment; it is not evidence that every workflow has been exercised.

| Route | Method | Intended caller | Current identity / access behavior | Required remediation |
|---|---|---|---|---|
| /emails | GET | Admin | No authorization guard | Admin role |
| /update_status/<email_id> | POST | Admin | No authorization guard | Admin role; validate status and specific record |
| /reload | GET | Admin | No authorization guard; triggers Gmail/AI processing | Admin role; POST semantics and CSRF/rate controls |
| /get_summary | GET | Public/client | No authentication | Public legal data only; validate section input |
| /debug | GET | Admin/developer | No authorization guard; exposes runtime data | Remove or restrict to local development |
| /api/admin/login | POST | Admin | Configured email + password hash; establishes Flask session | Add rate limiting and test session persistence in Flutter |
| /add_authority | POST | Admin | No authorization guard | Admin role; input validation and audit log |
| /get_authorities | GET | Admin/authority | No authorization guard | Role-based access; minimize exposed fields |
| /register_user | POST | Public | Creates account with hashed password | Validate fields, email, and password policy |
| /login_user | POST | Citizen | Verifies password and establishes Flask session | Return/use verified session or signed token in Flutter |
| /verify_user | POST | Citizen/client | Username existence lookup | Remove or redesign; username enumeration |
| /reset_password | POST | Citizen | Username alone permits password reset | Verified, expiring, single-use reset challenge |
| /register_complaint | POST | Citizen | Falls back to caller-supplied Username header | Derive identity from verified session/token only |
| /view_user_complaints | GET | Citizen | Trusts caller-supplied Username header | Derive identity from verified session/token only |
| /login_authority | POST | Authority | Verifies password and establishes Flask session | Return/use verified session or signed token in Flutter |
| /view_authority_complaints | GET | Authority | Trusts caller-supplied Authority-Name header | Derive authority ID from verified session/token |
| /update_authority_complaint_status | PUT | Authority | Accepts authority name; selects first matching processed email | Require authority role; target complaint ID; ownership check |
| /ask | POST | Public/client | No authentication; AI question endpoint | Rate limit, input limits, safe error handling and legal-source citations |
| /complaints | GET | Authority | Returns reports owned by the authenticated authority ID | Authority role and owner filter |
| /complaints/<id> | GET | Authority | Returns report only when owned by authenticated authority | Authority role and owner filter |
| /complaints | POST | Authority | Accepts base64 image and stores it under an opaque private key | Authority role; strict base64, size and image-signature validation |
| /complaints/<id>/evidence | GET | Authority | Serves private evidence only for a report owned by the authenticated authority | Authority role; private file key validation and no-store response |

## Flutter client compatibility findings

- Citizen bearer tokens are stored in Flutter secure storage; citizen complaint creation/listing derive identity from the token subject. Local display values are not used for authorization.
- Authority bearer tokens are stored in Flutter secure storage; complaint access is scoped to the authority database ID.
- Admin bearer tokens are stored in Flutter secure storage; the backend enforces the admin role.
- Flutter clients use shared API helpers to attach bearer tokens to protected requests.

## Safe migration sequence

1. Add a tested server-side token/session contract with role claims and expiration.
2. Add a shared Flutter API client that securely persists the credential and attaches it to protected requests.
3. Migrate user, authority, and admin login flows and verify logout/expiry behavior.
4. Add server-side decorators and resource-level ownership checks; remove identity headers as an authorization source.
5. Add integration tests proving cross-user and cross-role requests are rejected.
6. Replace username-only password reset, then harden evidence upload/storage and complaint resolution transactions.


## Current security implementation notes

- Citizen and authority complaint ownership is enforced by stable database IDs.
- Password recovery uses short-lived, single-use email codes; see `docs/PHASE_1_3_PASSWORD_RECOVERY.md`.
- Evidence uploads are stored outside Flask's public static directory and served through an authority-scoped endpoint; see `docs/PHASE_1_4_PRIVATE_EVIDENCE.md`.

- `PUT /update_authority_complaint_status` queues resolution email delivery in the same transaction as the terminal status update. The separate notification worker sends with bounded retries; see `docs/PHASE_1_5_NOTIFICATION_OUTBOX.md`.
