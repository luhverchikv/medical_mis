
#!/bin/sh
set -eu

# Проверяем, что пароли заданы и содержат только hex-символы.
for var in MEDICAL_OWNER_PASSWORD MEDICAL_APP_PASSWORD; do
    eval "value=\${$var:-}"
    case "$value" in
        ""|*[!0-9a-fA-F]*)
            echo "ERROR: $var must contain only hexadecimal characters."
            exit 1
            ;;
    esac
done

# Создаём роли и обе базы данных.
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set ON_ERROR_STOP=1 \
    --set owner_password="$MEDICAL_OWNER_PASSWORD" \
    --set app_password="$MEDICAL_APP_PASSWORD" <<'EOSQL'

CREATE ROLE medical_owner LOGIN PASSWORD :'owner_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

CREATE ROLE medical_app LOGIN PASSWORD :'app_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

CREATE DATABASE medical_mis OWNER medical_owner;
CREATE DATABASE medical_mis_test OWNER medical_owner;

-- Рабочая БД: убираем доступ PUBLIC.
REVOKE CONNECT, TEMP ON DATABASE medical_mis FROM PUBLIC;

-- Тестовая БД: доступ только владельцу и администратору.
REVOKE CONNECT, TEMP ON DATABASE medical_mis_test FROM PUBLIC;
REVOKE ALL ON DATABASE medical_mis_test FROM medical_app;

-- Приложение подключается только к рабочей БД.
GRANT CONNECT ON DATABASE medical_mis TO medical_app;

EOSQL

# Настраиваем схему и права приложения в рабочей БД.
psql --username "$POSTGRES_USER" --dbname medical_mis \
    --set ON_ERROR_STOP=1 <<'EOSQL'

GRANT USAGE ON SCHEMA public TO medical_app;

-- Права на будущие таблицы, создаваемые medical_owner.
ALTER DEFAULT PRIVILEGES FOR ROLE medical_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO medical_app;

-- Права на будущие последовательности.
ALTER DEFAULT PRIVILEGES FOR ROLE medical_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO medical_app;

EOSQL
