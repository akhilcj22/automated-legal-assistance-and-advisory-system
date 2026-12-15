# Phase 1.4 — Private evidence storage and upload validation

## Storage model

- Flask's default public static-file route is disabled.
- Evidence files are stored outside the web/static directory in `PRIVATE_EVIDENCE_DIR`; by default this is `instance/private_evidence`.
- Stored filenames are random UUID keys with an extension selected from the detected file signature.
- New directories/files are restricted to owner-only permissions where the operating system supports POSIX modes.
- Database records store only the opaque filename, not a public static URL.

## Upload validation

The authority evidence endpoint accepts raw base64 image bytes and enforces:
- Strict base64 decoding (invalid characters and malformed input are rejected).
- A decoded image size limit controlled by `MAX_EVIDENCE_BYTES` (default 3 MiB).
- An allowlist of PNG, JPEG, and WebP signatures.
- Server-generated filenames; client filenames and extensions are never trusted.
- Existing API request-body cap remains controlled by `MAX_UPLOAD_BYTES`.

## Authorized retrieval

Evidence is served only through `GET /complaints/<report_id>/evidence`. The backend:
- Requires an authority bearer token.
- Confirms the report belongs to that authenticated authority.
- Validates the stored key format and resolves it inside the private storage directory.
- Detects the MIME type from file bytes and sends `nosniff` and `private, no-store` response headers.

The legacy `/static/images/<filename>` route is removed, and Flask no longer exposes a public static directory.

## Existing evidence migration

At startup, existing `/static/images/<filename>` references are migrated to private storage when the file exists, is within the configured size limit, and has an allowed image signature. Missing or invalid legacy files are hidden by clearing their database reference. After migration, leftover timestamp-named PNG files matching the previous uploader's naming convention are removed; unrelated static assets are preserved. Flask's public static route is disabled. Existing reports without a reliable authority owner remain inaccessible due to Phase 1.2 ownership scoping.

## Verification

Unit tests cover valid PNG/JPEG/WebP signatures, invalid base64, unsupported content, oversized files, and generated private filenames. Backend and Flutter CI must both pass before merge.
