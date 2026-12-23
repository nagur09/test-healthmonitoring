# API reference

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Application information |
| GET | `/healthz` | Process liveness |
| GET | `/readyz` | PostgreSQL and Redis readiness |
| GET | `/api/status` | API status |
| GET | `/api/services` | List registered services |
| POST | `/api/services` | Register a service |
| POST | `/api/jobs` | Enqueue a health check |
| GET | `/api/jobs/{id}` | Retrieve job state/result |
| GET | `/metrics` | Prometheus metrics |

Register:
```json
{"name":"Example","url":"https://example.com","description":"Public test endpoint"}
```
Returns `201 Created`; duplicate URL returns `409`; unsafe URL returns `400`.

Submit:
```json
{"service_id":1}
```
Returns `202 Accepted`. Job state is `queued`, `running`, `succeeded` or `failed`. PostgreSQL is the durable source of truth.
