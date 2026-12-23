# Project guide

- Flask: HTTP API.
- SQLAlchemy: Python ORM and database access.
- Flask-Migrate/Alembic: versioned schema migrations.
- PostgreSQL: durable services/jobs/results store.
- Supabase: optional managed PostgreSQL provider.
- SQLite: isolated test database.
- Redis: Celery message broker.
- Celery: asynchronous task execution.
- Docker Compose: local integration.
- Helm/Argo CD: Kubernetes packaging and GitOps.
- GitLab CI: lint, test, build, publish, then update GitOps desired state.

The API and worker both need the same `DATABASE_URL` and `REDIS_URL`. Redis transports messages; PostgreSQL stores durable records. Comments/docstrings in code explain responsibility and non-obvious decisions rather than restating every Python statement.

Important next hardening tasks: authentication/authorization, URL allowlists and egress policy, explicit retries/time limits/idempotency, pagination, structured logs, TLS ingress, Kubernetes policies, secret management and backups.
