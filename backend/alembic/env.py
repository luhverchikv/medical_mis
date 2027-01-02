
from logging.config import fileConfig
import os

from alembic import context
from sqlalchemy import engine_from_config, pool, text
from sqlalchemy.engine import make_url

from app.config import get_migration_settings
from app.models.base import Base
from app.models import entities  # noqa: F401


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata

EXPECTED_USER = "medical_owner"
ALLOWED_DATABASES = {
    "test": "medical_mis_test",
    "main": "medical_mis",
}


def get_migration_url() -> str:
    settings = get_migration_settings()

    target = settings.migration_target.strip().lower()

    if target not in ALLOWED_DATABASES:
        raise RuntimeError(
            "MIGRATION_TARGET must be either 'test' or 'main'."
        )

    expected_database = ALLOWED_DATABASES[target]

    if target == "test":
        database_url = settings.migration_database_url
    else:
        database_url = settings.main_migration_database_url

    if not database_url:
        raise RuntimeError(
            f"Migration URL for target '{target}' is not configured."
        )

    try:
        parsed_url = make_url(database_url)
    except Exception as exc:
        raise RuntimeError("Invalid migration database URL.") from exc

    if parsed_url.database != expected_database:
        raise RuntimeError(
            f"Migration target '{target}' must use database "
            f"'{expected_database}'."
        )

    if parsed_url.username != EXPECTED_USER:
        raise RuntimeError(
            f"Migrations must connect as '{EXPECTED_USER}'."
        )

    return database_url


def verify_migration_role(connection) -> None:
    result = connection.execute(
        text(
            """
            SELECT
                current_database() AS database_name,
                current_user AS role_name,
                role.rolsuper AS is_superuser,
                role.rolbypassrls AS bypasses_rls,
                db.datdba = role.oid AS owns_database
            FROM pg_roles AS role
            JOIN pg_database AS db
                ON db.datname = current_database()
            WHERE role.rolname = current_user
            """
        )
    ).mappings().one()

    target = get_migration_settings().migration_target.strip().lower()
    expected_database = ALLOWED_DATABASES[target]

    if result["database_name"] != expected_database:
        raise RuntimeError("Connected to an unexpected database.")

    if result["role_name"] != EXPECTED_USER:
        raise RuntimeError("Connected with an unexpected database role.")

    if result["is_superuser"]:
        raise RuntimeError("Migration role must not be a superuser.")

    if result["bypasses_rls"]:
        raise RuntimeError("Migration role must not bypass RLS.")

    if not result["owns_database"]:
        raise RuntimeError("Migration role must own the target database.")


def run_migrations_offline() -> None:
    raise RuntimeError(
        "Offline migrations are disabled. "
        "Use an online connection with the verified migration role."
    )


def run_migrations_online() -> None:
    database_url = get_migration_url()

    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = database_url

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:
            verify_migration_role(connection)
            # Завершаем транзакцию автоматического SELECT
            # перед началом транзакции Alembic.
            connection.rollback()
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
