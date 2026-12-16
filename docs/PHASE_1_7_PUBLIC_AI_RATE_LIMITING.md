# Phase 1.7 — Public AI endpoint rate limiting

The unauthenticated `POST /ask` endpoint invokes an external AI service and must be protected against request bursts and cost abuse.

## Change

- Apply a limit of 10 requests per minute per client IP to `POST /ask`.
- Return a consistent JSON error with HTTP 429 when the limit is exceeded.
- Enable standard rate-limit response headers.
- Configure the storage backend through `RATELIMIT_STORAGE_URI`.
- Keep `memory://` as the local development/test fallback only.

## Production deployment requirement

Set `RATELIMIT_STORAGE_URI` to a shared Redis service in production. In-memory counters are process-local and reset on restart; they are not sufficient for multi-worker or multi-instance deployments. If the API is behind a reverse proxy, configure trusted proxy handling at the deployment boundary so the rate limiter receives the real client IP without trusting arbitrary forwarded headers.

## Verification

- Backend CI runs a route test that sends ten accepted requests and confirms the next request receives HTTP 429.
- This does not replace broader abuse monitoring, distributed denial-of-service protection, or rate limits for other sensitive endpoints.
