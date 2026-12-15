# API security matrix

Source reviewed: current `Backend-code/app.py`. This is a source-level assessment; CI tests do not replace deployment integration testing.

| Route | Method | Intended caller | Current identity / access behavior |
|---|---|---|---|
| `/api/admin/login` | POST | Admin | Verifies configured admin email/password hash and returns an expiring admin bearer token. |
| `/login_user` | POST | Citizen | Verifies password and returns a citizen bearer token with account ID and token version. |
| `/login_authority` | POST | Authority | Verifies a unique authority name/password and returns an authority bearer token with account ID and token version. |
| `/register_user` | POST | Public | Creates a citizen account with a password hash. Email verification at signup remains outstanding. |
| `/password-reset/request` | POST | Public | Non-enumerating response; sends a short-lived one-time code to the registered email when eligible. |
| `/password-reset/confirm` | POST | Public | Requires username, reset code, and a new password; successful reset increments token version. |
| `/verify_user` | POST | Legacy | Disabled with HTTP 410. |
| `/reset_password` | POST | Legacy | Disabled with HTTP 410. |
| `/register_complaint` | POST | Citizen | Requires citizen bearer role; derives user identity from token subject and forces initial status to pending. |
| `/view_user_complaints` | GET | Citizen | Requires citizen bearer role; query is scoped to the authenticated user. |
| `/view_authority_complaints` | GET | Authority | Requires authority bearer role; query is scoped to the stable authority ID. |
| `/update_authority_complaint_status` | PUT | Authority | Requires authority bearer role and a specific assigned complaint ID. |
| `/emails` | GET | Admin | Requires admin bearer role. |
| `/update_status/<email_id>` | POST | Admin | Requires admin bearer role; assigns a unique authority record and updates the linked citizen complaint. |
| `/reload` | GET | Admin | Requires admin bearer role; triggers Gmail/AI processing. Prefer POST semantics and audit logging. |
| `/debug` | GET | Admin/developer | Requires admin bearer role; should be removed from production or restricted to local development. |
| `/add_authority` | POST | Admin | Requires admin bearer role. |
| `/get_authorities` | GET | Admin | Requires admin bearer role. |
| `/get_summary` | GET | Public/client | Public legal reference lookup; validate section input. |
| `/ask` | POST | Public/client | Public AI question endpoint; rate limiting and source/citation quality remain release-gate items. |
| `/complaints` | GET | Authority | Requires authority bearer role; returns only reports owned by that authority. |
| `/complaints/<id>` | GET | Authority | Requires authority bearer role and report ownership. |
| `/complaints` | POST | Authority | Requires authority bearer role; strict base64/image signature/size validation and private storage. |
| `/complaints/<id>/evidence` | GET | Authority | Requires authority bearer role and report ownership; private file key validation and no-store response. |
| `/admin/notifications/process` | POST | Admin | Requires admin bearer role; processes pending outbox events and optionally retries failed events. |
| `/static/images/<filename>` | GET | None | Removed; Flask public static serving is disabled. |

## Flutter client compatibility findings

- Citizen and authority bearer tokens are stored in Flutter secure storage; local display values are not used for authorization.
- Admin bearer tokens are stored in Flutter secure storage; the backend enforces the admin role.
- Shared API clients attach bearer tokens to protected requests, including evidence image retrieval.
- Password reset uses the registered email inbox; the registration flow still needs email verification.

## Security implementation references

- Authentication and role enforcement: `docs/PHASE_1_1_AUTHENTICATION.md`
- Resource ownership: `docs/PHASE_1_2_RESOURCE_OWNERSHIP.md`
- Password recovery: `docs/PHASE_1_3_PASSWORD_RECOVERY.md`
- Private evidence storage: `docs/PHASE_1_4_PRIVATE_EVIDENCE.md`
- Transactional notification outbox: `docs/PHASE_1_5_NOTIFICATION_OUTBOX.md`

## Remaining verification

- Add route-level integration tests proving cross-user and cross-role denial for all protected routes.
- Configure scheduled processing of the notification outbox and test real Gmail delivery/retry behavior.
- Add registration email verification, operational audit logging, and deployment-specific HTTPS/CORS/backup verification.
