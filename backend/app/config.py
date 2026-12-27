
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


# Корень проекта: каталог, в котором находятся .env и docker-compose.yml.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Настройки основного приложения."""

    app_name: str = "Medical MIS"
    environment: str = "development"

    # Runtime-подключение. Должно использовать роль medical_app.
    database_url: str

    # Требуется приложению для работы с зашифрованными данными.
    data_encryption_key_b64: str

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


class MigrationSettings(BaseSettings):
    """Отдельные настройки Alembic."""

    migration_database_url: str

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Загружает настройки приложения при первом обращении."""
    return Settings()


@lru_cache
def get_migration_settings() -> MigrationSettings:
    """Загружает настройки миграций независимо от настроек приложения."""
    return MigrationSettings()


class _SettingsProxy:
    """
    Ленивый доступ к настройкам приложения.

    Сохраняет совместимость с существующим кодом:
        from app.config import settings
        settings.database_url

    При импорте модуля настройки ещё не загружаются.
    """

    def __getattr__(self, name: str) -> Any:
        return getattr(get_settings(), name)


# Совместимость с существующими database.py и encryption.py.
# Реальная загрузка произойдёт только при обращении к атрибуту.
settings = _SettingsProxy()
