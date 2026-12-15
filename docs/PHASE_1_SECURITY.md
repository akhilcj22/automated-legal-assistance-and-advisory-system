# Phase 1 security remediation

## Changes in this phase

- Flask sessions now use a stable secret supplied through `FLASK_SECRET_KEY`; startup fails closed when it is missing.
- Session cookies are HttpOnly, have configurable Secure/SameSite attributes, and CORS uses an explicit origin allowlist rather than wildcard access.
- Request body size is capped by `MAX_UPLOAD_BYTES` (5 MiB by default).
- Groq credentials are read from `GROQ_API_KEY`; the source no longer embeds a placeholder key.
- Admin credentials are read from `ADMIN_EMAIL` and a Werkzeug password hash in `ADMIN_PASSWORD_HASH`; successful admin login creates a server-side session.
- Flask's built-in development server no longer runs with debug mode enabled.

## Local configuration

1. Copy `Backend-code/.env.example` to `Backend-code/.env`.
2. Generate `FLASK_SECRET_KEY` using the command in the example file.
3. Set `GROQ_API_KEY` only if AI functionality is required.
4. Generate `ADMIN_PASSWORD_HASH` with Werkzeug; do not store a plaintext admin password in source control.
5. Keep `SESSION_COOKIE_SECURE=false` only for local HTTP development. Set it to `true` behind HTTPS.
6. Set `CORS_ORIGINS` to the exact deployed web origins. Native Flutter clients do not need browser CORS access.

## Remaining Phase 1 work

This PR is only the secure runtime-configuration slice. It does not yet complete authorization. Before production use, follow-up changes must:

- Replace caller-controlled `Username` and `Authority-Name` identity headers with verified server-side identity or signed bearer tokens across both Flutter clients.
- Add role and complaint-ownership guards to every protected route, including admin, citizen, and authority workflows.
- Replace username-only password reset with a verified, expiring, single-use reset challenge.
- Validate image content, decoded size, and safe storage paths; enforce authorization for evidence access.
- Correct complaint-to-authority resolution to update the specific complaint ID and use one transaction.
- Add backend tests for authentication, role isolation, ownership, reset flow, upload validation, and notification lifecycle.

Do not deploy the current prototype or accept real sensitive complaint evidence until those remaining controls are implemented and tested.
