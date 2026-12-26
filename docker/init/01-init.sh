#!/bin/sh
set -eu

# Passwords in .env should be generated as long hexadecimal strings so they
# cannot break the SQL string literals below.
case "${MEDICAL_OWNER_PASSWORD}" in
  *[!0-9a-fA-F]*|'') echo "MEDICAL_OWNER_PASSWORD must be a non-empty hex string" >&2; exit 1 ;;
esac
case "${MEDICAL_APP_PASSWORD}" in
  *[!0-9a-fA-F]*|'') echo "MEDICAL_APP_PASSWORD must be a non-empty hex string" >&2; exit 1 ;;
esac

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 \
  --set owner_password="$MEDICAL_OWNER_PASSWORD" \
  --set app_password="$MEDICAL_APP_PASSWORD" <<'EOSQL'
CREATE ROLE medical_owner
  LOGIN PASSWORD :'owner_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

CREATE ROLE medical_app
  LOGIN PASSWORD :'app_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

CREATE DATABASE medical_mis OWNER medical_owner;
GRANT CONNECT ON DATABASE medical_mis TO medical_app;
EOSQL

psql --username "$POSTGRES_USER" --dbname medical_mis --set ON_ERROR_STOP=1 <<'EOSQL'
GRANT USAGE ON SCHEMA public TO medical_app;
ALTER DEFAULT PRIVILEGES FOR ROLE medical_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO medical_app;
ALTER DEFAULT PRIVILEGES FOR ROLE medical_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO medical_app;
EOSQL
