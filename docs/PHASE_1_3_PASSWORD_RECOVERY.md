# Phase 1.3 — Secure password recovery

## API flow

1. The client calls `POST /password-reset/request` with a username.
2. The API always returns the same generic success message, whether or not the account exists.
3. For an eligible account, a six-digit code is sent to the email address stored on that account.
4. The client submits username, code, and new password to `POST /password-reset/confirm`.

The old `/verify_user` and `/reset_password` username-only endpoints remain disabled with HTTP 410.

## Security controls

- Reset codes expire after 10 minutes and are single-use.
- Only a keyed HMAC of the code is stored; the raw code is sent by email and is never stored or logged.
- Older active codes are invalidated when a new code is issued.
- Maximum 5 code attempts per challenge.
- Request limits: 5 requests per source IP per hour and 3 requests per account per hour.
- Unknown usernames and mail-delivery failures receive the same public response as successful requests.
- New passwords must be 10–128 characters.
- A successful reset increments the account token version, invalidating existing citizen bearer tokens.
- Expired challenge records are periodically removed during reset requests.

## Email configuration

Set `PASSWORD_RESET_SENDER` in `Backend-code/.env`. The existing Gmail integration is used to deliver codes to the account's registered email address.

**Registration verification:** The citizen registration flow now requires a six-digit email verification code before login is enabled. Existing accounts are migrated as verified to avoid locking out current users. See `docs/REGISTRATION_EMAIL_VERIFICATION.md` for the verification and resend flow. This change is tracked separately from password recovery.

## Verification

The backend test suite covers six-digit code generation, keyed hashing, correct/incorrect code verification, invalid values, and the password length policy. CI also compiles the backend and runs all security unit tests.

This phase does not complete private evidence storage, strict upload validation, notification outbox/transaction handling, or production release readiness.
