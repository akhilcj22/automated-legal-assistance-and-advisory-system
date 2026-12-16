# Registration email verification

## Flow

1. Registration creates the citizen account in an unverified state and emails a six-digit code to the submitted address.
2. The client submits the username and code to `POST /email-verification/confirm`.
3. A successful verification activates the account.
4. Unverified accounts cannot obtain a citizen login token.
5. `POST /email-verification/request` allows a pending account to request another code without revealing whether an account exists.

## Security controls

- Codes are generated randomly, stored only as keyed HMAC hashes, expire after 10 minutes, and are single-use.
- Each challenge allows at most five attempts.
- Resend requests are limited per source IP and per account.
- Existing accounts are migrated as verified to avoid unexpectedly locking out existing users. Newly registered accounts are explicitly unverified.
- Password reset remains a separate flow.

## Deployment notes

The existing Gmail integration and `PASSWORD_RESET_SENDER` setting are reused. Configure and verify mail delivery before enabling registration in production. Accounts whose first email delivery fails can request a new code using the resend endpoint.
