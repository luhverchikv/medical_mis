
from sqlalchemy import create_mock_engine
from sqlalchemy.orm import configure_mappers

from app.models.base import Base
from app.models import entities  # noqa: F401


def main():
    print("=" * 60)
    print("1. Проверка SQLAlchemy ORM")
    print("=" * 60)

    try:
        configure_mappers()
        print("[OK] Все ORM-мапперы сконфигурированы")
    except Exception as exc:
        print("[ERROR] Ошибка конфигурации ORM:")
        raise

    print()
    print("=" * 60)
    print("2. Проверка структуры таблиц")
    print("=" * 60)

    tables = Base.metadata.sorted_tables

    for table in tables:
        print(
            f"[TABLE] {table.name}: "
            f"{len(table.columns)} columns, "
            f"{len(table.constraints)} constraints, "
            f"{len(table.indexes)} indexes"
        )

    print(f"\nВсего таблиц: {len(tables)}")

    print()
    print("=" * 60)
    print("3. Компиляция PostgreSQL DDL")
    print("=" * 60)

    statements = []

    def collect_ddl(statement, *args, **kwargs):
        compiled = statement.compile(
            dialect=engine.dialect
        )
        statements.append(str(compiled))

    engine = create_mock_engine(
        "postgresql+psycopg://",
        collect_ddl,
    )

    try:
        Base.metadata.create_all(engine, checkfirst=False)
        print("[OK] PostgreSQL DDL успешно скомпилирован")
        print(f"Количество SQL-команд: {len(statements)}")
    except Exception:
        print("[ERROR] Ошибка компиляции PostgreSQL DDL")
        raise

    print()
    print("=" * 60)
    print("4. Итог")
    print("=" * 60)

    print("ORM: OK")
    print("PostgreSQL DDL: OK")
    print("Подключения к БД не было.")
    print("Таблицы в PostgreSQL не создавались.")


if __name__ == "__main__":
    main()
