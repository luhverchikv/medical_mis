import os
import pytest
import psycopg
from psycopg.conninfo import conninfo_to_dict
from dotenv import load_dotenv

load_dotenv()


def _dsn():
    value = os.getenv("TEST_DATABASE_URL") or os.getenv("MIGRATION_DATABASE_URL")
    if not value:
        pytest.exit(
            "Не задан TEST_DATABASE_URL или MIGRATION_DATABASE_URL. "
            "Тесты остановлены до подключения.",
            returncode=2,
        )
    return value


def _connect_checked(dsn, *, expected_user="medical_owner"):
    # Предварительная проверка DSN до открытия соединения.
    info = conninfo_to_dict(dsn)
    if info.get("dbname") != "medical_mis_test":
        pytest.exit(
            "ОПАСНО: тестовый DSN должен указывать строго на medical_mis_test. "
            "Подключение не выполнялось.",
            returncode=2,
        )
    if info.get("user") != expected_user:
        pytest.exit(
            f"Тестовый DSN должен использовать роль {expected_user}. "
            "Подключение не выполнялось.",
            returncode=2,
        )

    conn = psycopg.connect(dsn, autocommit=False)
    try:
        row = conn.execute(
            "SELECT current_database(), current_user"
        ).fetchone()
        if row != ("medical_mis_test", expected_user):
            pytest.exit(
                "ОПАСНО: фактическая БД или роль подключения не совпадает "
                "с ожидаемыми. Тесты остановлены.",
                returncode=2,
            )
    except Exception:
        conn.close()
        raise
    return conn


@pytest.fixture(scope="session")
def db_dsn():
    return _dsn()


@pytest.fixture(scope="session")
def db_conn(db_dsn):
    conn = _connect_checked(db_dsn)
    yield conn
    conn.rollback()
    conn.close()


@pytest.fixture
def cursor(db_conn):
    # Проверки только читают данные; закрываем транзакцию после каждого теста.
    yield db_conn
    db_conn.rollback()


@pytest.fixture(scope="session")
def app_dsn():
    value = os.getenv("TEST_APP_DATABASE_URL")
    if not value:
        return None
    info = conninfo_to_dict(value)
    if info.get("dbname") != "medical_mis_test" or info.get("user") != "medical_app":
        pytest.exit(
            "TEST_APP_DATABASE_URL должен указывать на medical_mis "
            "под ролью medical_app. Подключение не выполнялось.",
            returncode=2,
        )
    return value


@pytest.fixture(scope="session")
def app_conn(app_dsn):
    if not app_dsn:
        pytest.skip(
            "Не задан TEST_APP_DATABASE_URL. Проверка RLS от имени "
            "medical_app требует отдельного тестового подключения."
        )
    conn = _connect_checked(app_dsn, expected_user="medical_app")
    yield conn
    conn.rollback()
    conn.close()
