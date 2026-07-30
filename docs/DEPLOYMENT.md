# Deployment Guide

## Requirements

- Docker Engine with Docker Compose v2.
- A domain name for production.
- A strong `SECRET_KEY` and `DEFAULT_ADMIN_PASSWORD`.
- External backups for PostgreSQL volumes in production.

## Development Deployment

```bash
cp .env.example .env
docker compose up --build -d
```

The Nginx container listens on ports `80` and `443`. If no certificate exists in the `nginx_certs` volume, a self-signed certificate for `localhost` is generated automatically.

## Production Deployment

1. Create `.env` from `.env.example`.
2. Set `ENVIRONMENT=production`.
3. Set a strong `SECRET_KEY`.
4. Set a Fernet key with:

   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

5. Set `DEFAULT_ADMIN_PASSWORD` to a strong one-time bootstrap password.
6. Replace database and Grafana passwords.
7. Start the stack:

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
   ```

## TLS Certificates

For real certificates, mount the certificate and private key into the `nginx_certs` volume using these names:

- `/etc/nginx/certs/fullchain.pem`
- `/etc/nginx/certs/privkey.pem`

The default Nginx configuration serves both HTTP and HTTPS and forwards WebSocket upgrade headers.

## Database Migrations

The API container runs:

```bash
alembic upgrade head
python scripts/create_admin.py
```

For controlled release pipelines, run migrations as a separate deployment step:

```bash
docker compose run --rm api alembic upgrade head
```

## Backups

Use PostgreSQL logical backups:

```bash
docker compose exec db pg_dump -U app -d ai_saas > backup.sql
```

Restore:

```bash
docker compose exec -T db psql -U app -d ai_saas < backup.sql
```

## Scaling

Scale stateless services horizontally:

```bash
docker compose up -d --scale worker=4 --scale api=2
```

Keep one scheduler instance unless a distributed lock is added around scheduled dispatch.

