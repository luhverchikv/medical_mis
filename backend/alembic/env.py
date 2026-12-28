from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool, text

from app.config import get_migration_settings
from app.models.base import Base
from app.models import entities  # noqa: F401 — регистрация ORM-моделей


config = context.config
EXPECTED_DATABASE = "medical_mis_test"
EXPECTED_USER = "medical_owner"

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def get_migration_url() -> str:
    """
    Получает исключительно MIGRATION_DATABASE_URL.

    Запрещено использовать DATABASE_URL как запасной вариант.
    """
    settings = get_migration_settings()
    return settings.migration_database_url


def verify_migration_role(connection) -> None:
    """
    Проверяет фактическую роль PostgreSQL до запуска миграций.

    Требования:
    - current_user должен быть medical_owner;
    - роль не должна быть superuser;
    - роль не должна иметь BYPASSRLS;
    - роль должна владеть подключённой базой данных.
    """
    result = connection.execute(
        text(
            """
            SELECT
                current_database() AS database_name,
                current_user AS role_name,
                r.rolsuper AS is_superuser,
                r.rolbypassrls AS bypass_rls,
                (d.datdba = r.oid) AS owns_database
            FROM pg_roles AS r
            JOIN pg_database AS d
                ON d.datname = current_database()
            WHERE r.rolname = current_user
            """
        )
    ).mappings().one_or_none()

    if result is None:
        raise RuntimeError(
            "Не удалось определить роль или текущую базу PostgreSQL."
        )

    if result["database_name"] != EXPECTED_DATABASE:
        raise RuntimeError(
            "Миграции разрешены только в medical_mis_test. "
            f"Текущая база: {result['database_name']!r}."
        )
    
    if result["role_name"] != EXPECTED_USER:
        raise RuntimeError(
            f"Миграции разрешены только под ролью {EXPECTED_USER}. "
            f"Текущая роль: {result['role_name']!r}."
        )
        
    if result["is_superuser"]:
        raise RuntimeError(
            "Запуск миграций под superuser запрещён."
        )

    if result["bypass_rls"]:
        raise RuntimeError(
            "Роль миграций не должна иметь атрибут BYPASSRLS."
        )

    if not result["owns_database"]:
        raise RuntimeError(
            "Роль medical_owner должна владеть базой данных, "
            "в которой выполняются миграции."
        )


def run_migrations_offline() -> None:
    """
    Offline-режим намеренно запрещён.

    Без подключения к PostgreSQL невозможно проверить фактическую
    роль, поэтому SQL-генерация через этот env.py не выполняется.
    """
    raise RuntimeError(
        "Offline-режим Alembic отключён: невозможно проверить "
        "фактическую роль PostgreSQL. Используйте online-режим "
        "с MIGRATION_DATABASE_URL."
    )


def run_migrations_online() -> None:
    migration_url = get_migration_url()

    # Не используем URL из alembic.ini как fallback.
    config.set_main_option(
        "sqlalchemy.url",
        migration_url.replace("%", "%%"),
    )

    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:
            # Проверка выполняется до context.run_migrations().
            verify_migration_role(connection)
            connection.commit()

            context.configure(
                connection=connection,
                target_metadata=Base.metadata,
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
