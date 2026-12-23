# Service Health Monitoring Platform

A local-first implementation of the GitOps EKS flagship application's core.

## Database decision
**Use PostgreSQL from the beginning.** The uploaded project handoff defines PostgreSQL as the durable store for services, jobs and results. SQLite is included for fast automated tests only. Supabase is a managed PostgreSQL platform, not a different database engine: this app can use Supabase Postgres by changing `DATABASE_URL`. Redis remains the Celery broker and is not the durable database.

## Architecture
```text
Client -> Flask API -> PostgreSQL (services/jobs/results)
                 \-> Redis -> Celery worker -> HTTP health check
                                      \-------> PostgreSQL (result)
Prometheus -> Flask /metrics
```

## Contents
- `application/`: Flask API, SQLAlchemy models, migrations, Celery worker, tests, Docker and GitLab CI.
- `gitops/`: Helm chart and Argo CD Application starter.
- `infrastructure/`: future Terraform repository placeholder; no AWS resources are created.

## Run locally (Windows PowerShell)

Prerequisites: Python 3.11+, Docker Desktop with Compose.

```powershell
Set-Location .\service-health-monitoring-platform\application
Copy-Item .env.example .env
docker compose up -d postgres redis
docker compose ps
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
flask --app app:create_app db upgrade
```

Run API in PowerShell window 1:
```powershell
flask --app app:create_app run --host 127.0.0.1 --port 5000
```

Run worker in PowerShell window 2:
```powershell
celery -A worker.celery_app:celery worker --loglevel=INFO --pool=solo
```
`--pool=solo` is convenient for a Windows host process. The Docker worker runs in Linux.

Test:
```powershell
Invoke-RestMethod http://127.0.0.1:5000/
Invoke-RestMethod http://127.0.0.1:5000/healthz
Invoke-RestMethod http://127.0.0.1:5000/readyz
Invoke-RestMethod http://127.0.0.1:5000/api/status
pytest -q
ruff check .
```

Register a permitted public target:
```powershell
$body = @{ name = "Example"; url = "https://example.com"; description = "Demo target" } | ConvertTo-Json
$service = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/services -ContentType "application/json" -Body $body
$jobBody = @{ service_id = $service.id } | ConvertTo-Json
$job = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/jobs -ContentType "application/json" -Body $jobBody
Invoke-RestMethod "http://127.0.0.1:5000/api/jobs/$($job.id)"
```
The job returns `202 Accepted`; poll its URL until `succeeded` or `failed`.

Run the whole stack in containers instead:
```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f api worker
```
Stop without deleting data: `docker compose down`. Destructively remove local database/cache volumes: `docker compose down -v`.

## Supabase
Read `application/docs/SUPABASE.md`. Create a Supabase project, copy its PostgreSQL connection string from the dashboard's Connect panel, and set `DATABASE_URL` in your private `.env`. Example format only:
```text
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:PORT/postgres?sslmode=require
```
Use the exact host, username, port and database shown in Supabase. A session pooler is useful if direct database networking is unavailable. API and worker must use the same database URL. Run `flask --app app:create_app db upgrade` against that database. Never commit `.env` or expose the password.

Supabase Auth, Storage and Realtime are **not wired yet**. The current Supabase integration is managed PostgreSQL. Add Auth later if/when the project defines users, roles and authorization.

## Security and limitations
- URL validation allows HTTP(S), rejects embedded credentials and non-public IP destinations, and disables redirects. This is a learning baseline, not complete SSRF protection; production needs domain allowlists and egress controls.
- API authentication/authorization is not included. Do not expose this API publicly yet.
- Kubernetes chart is a starter; configure real secrets, ingress/TLS, policies, storage and resource tuning before real use.
- AWS is deliberately not provisioned. Follow the handoff's local-first milestones.
