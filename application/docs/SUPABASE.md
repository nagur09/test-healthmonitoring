# Supabase PostgreSQL setup

Supabase is a platform built around PostgreSQL. This app uses Supabase as the managed PostgreSQL database; Flask remains the API and Celery/Redis remains the background queue.

1. Create a Supabase project and set a strong database password.
2. Open the project's **Connect** panel and copy a PostgreSQL connection string for a persistent server-side application.
3. Prefer the direct connection if the runtime network supports it. If direct IPv6 connectivity is unavailable, use the session pooler. Review current Supabase guidance before using a transaction pooler with an ORM or migrations.
4. Put the URI in `application/.env`, not in source control:

```dotenv
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:PORT/postgres?sslmode=require
```

Use the exact host, username, port and database from your Supabase dashboard; pooler credentials may differ. The URI above is only a format example.

5. Ensure API and worker share the same `DATABASE_URL`.
6. Apply schema migrations:

```powershell
flask --app app:create_app db upgrade
```

7. Start API and Celery worker as described in the root README.

Local PostgreSQL is recommended while developing because it is reproducible and does not require cloud credentials. Later, switching `DATABASE_URL` moves the same SQLAlchemy models/migrations to Supabase. SQLite is for tests, not the complete multi-process application.

This package does not currently implement Supabase Auth, Storage or Realtime. Those are distinct features, not required to use Supabase Postgres.
