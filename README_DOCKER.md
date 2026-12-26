# Docker Compose setup for Medical MIS

This setup currently runs PostgreSQL and provides a one-shot Alembic migration container. It does **not** start an API server because the repository does not yet contain a FastAPI application/entry point.

## Files to copy into the repository

Copy these files into the repository root:

- `docker-compose.yml`
- `.env.example`
- `.dockerignore`
- `README_DOCKER.md`

Copy `Dockerfile` into `backend/Dockerfile` and `docker/init/01-init.sh` into `docker/init/01-init.sh`.

Expected layout:

```text
.
├── backend/
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── alembic/
│   ├── app/
│   └── requirements.txt
├── docker/
│   └── init/
│       └── 01-init.sh
├── docker-compose.yml
├── .dockerignore
├── .env.example
└── .gitignore
```

## 1. Prepare environment

From the repository root:

```bash
cp .env.example .env
```

Generate three long random hexadecimal passwords (one command per value):

```bash
openssl rand -hex 32
```

Use the results for `POSTGRES_ADMIN_PASSWORD`, `MEDICAL_OWNER_PASSWORD`, and `MEDICAL_APP_PASSWORD`. The init script intentionally accepts only hexadecimal passwords to avoid SQL quoting/injection issues.

Generate the application encryption key:

```bash
python3 -c "import os,base64; print(base64.b64encode(os.urandom(32)).decode())"
```

Set the result as `DATA_ENCRYPTION_KEY_B64`.

In both database URLs, replace `REPLACE_WITH_LONG_HEX_PASSWORD` with the exact `MEDICAL_OWNER_PASSWORD` value. Keep the hostname `db`; it is the Compose service name and works from inside the Docker network.

Do not commit `.env` to GitHub.

## 2. Start PostgreSQL

```bash
docker compose up -d db
docker compose ps
docker compose logs -f db
```

PostgreSQL data is stored in the named volume `medical_mis_pgdata`, so restarting/recreating the container does not delete the database.

The database port is bound to `127.0.0.1` on the server, not exposed to the public internet. For remote administration, use an SSH tunnel rather than opening port 5432 publicly.

## 3. Build the migration image

```bash
docker compose build migrate
```

## 4. Important: do not run the migration until the schema review is complete

The currently checked-in `0001_initial_schema.py` still uses `Base.metadata.create_all()` and has the model/constraint issues identified during code review. The Docker setup is ready, but **wait for the corrected explicit Alembic migration before running**:

```bash
docker compose run --rm migrate
```

After the migration is corrected, that command will apply it. It is safe to run again after new reviewed Alembic revisions are added; Alembic tracks the current revision.

## Database roles

The init script creates:

- `postgres_admin`: container bootstrap/administration account;
- `medical_owner`: owns the application database schema and is used by Alembic migrations;
- `medical_app`: restricted runtime role reserved for the future API.

Do not run the future API as `medical_owner`. It must use `medical_app`, which must not own the tables and must not have `BYPASSRLS`.

The current `app/config.py` has a single `DATABASE_URL` setting. Before adding the API container, we must split configuration into a migration URL and a runtime URL so the API cannot accidentally inherit the schema-owner credentials.

## Useful commands

```bash
docker compose ps
docker compose logs -f db
docker compose down
```

`docker compose down` preserves the named database volume. To permanently delete the database data, use `docker compose down -v` — this is destructive.
