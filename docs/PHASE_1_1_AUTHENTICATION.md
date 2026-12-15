# Phase 1.1 — Authentication and role enforcement

## API authentication contract

Protected API calls must send:

```http
Authorization: Bearer <access_token>
```

Login endpoints return `access_token`, `token_type` (`Bearer`), `expires_in`, and the authenticated role. Tokens are signed with `FLASK_SECRET_KEY` and expire after `ACCESS_TOKEN_TTL_SECONDS` (default 3600 seconds).

| Login endpoint | Token role | Token subject |
|---|---|---|
| `POST /api/admin/login` | `admin` | Configured admin email |
| `POST /login_user` | `citizen` | User database ID |
| `POST /login_authority` | `authority` | Authority database ID |

## Protected endpoints

- Admin: `GET /emails`, `POST /update_status/<email_id>`, `GET /reload`, `GET /debug`, `POST /add_authority`, `GET /get_authorities`.
- Citizen: `POST /register_complaint`, `GET /view_user_complaints`.
- Authority: `GET /view_authority_complaints`, `PUT /update_authority_complaint_status`, and evidence report list/detail/upload/image routes.

The server derives citizen and authority identity from the verified token. Caller-provided `Username` and `Authority-Name` headers are no longer used for authorization. Authority status changes require the assigned complaint ID.

## Flutter clients

Both Flutter apps store bearer tokens using `flutter_secure_storage`. Set the API host at build time for devices/environments where localhost is not the backend:

```bash
flutter run --dart-define=API_BASE_URL=https://your-api-host
```

Do not use plain SharedPreferences or client-side login flags as proof of authentication. Local display names may be retained for UI display only.

## Temporary compatibility decision

The legacy username-only `/verify_user` and `/reset_password` endpoints now return HTTP 410. They were unsafe because a caller could reset an account password using only a username. Password recovery remains disabled until the verified, expiring, single-use reset flow is implemented in the next security phase.

## Scope and remaining work

This PR establishes the signed token contract, role checks, client token storage/headers, and logout token clearing. It does not complete the security release gate. Remaining work includes full route ownership tests, secure password recovery, private evidence storage and authorization, strict upload validation, transactional complaint lifecycle updates, rate limiting, token revocation/session invalidation, and deployment verification.
