# Security Model

## Authentication

The platform supports:

- JWT bearer tokens.
- HTTP-only access token cookies for the dashboard.
- API keys passed through `X-API-Key`.

Passwords are hashed with bcrypt through Passlib. API keys are generated with secure random bytes and stored only as HMAC-SHA256 hashes.

## Authorization

RBAC is enforced through permission dependencies:

- `admin`: full platform control.
- `operator`: workflows, agents, memory, secrets, API keys, jobs, analytics.
- `viewer`: read-oriented access plus agent execution.

## CSRF

Cookie-authenticated unsafe methods require `X-CSRF-Token` to match the `csrf_token` cookie. Bearer-token and API-key clients are not dependent on cookies.

## Rate Limiting

`RateLimitMiddleware` stores per-minute counters in Redis keyed by a hash of bearer token, API key, or client IP plus path. Redis failures are logged and allowed through so the API remains available during cache incidents.

## Secrets

User secrets are encrypted with Fernet. In development the encryption key is derived from `SECRET_KEY`; in production set a dedicated `FERNET_KEY`.

## Audit Logs

Audit records are written for registration, login, user changes, API key changes, secret changes, and memory/workflow mutations. Audit data is exposed only to `audit:read`.

## HTTP Security Headers

The API gateway sets:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy`
- `Content-Security-Policy`

## Security Testing

Run:

```bash
make security
pytest -m security
```

CI runs Bandit, Ruff, compile checks, migrations, and tests.

