"""Initial schema for the Medical MIS MVP.

Revision ID: 0001_initial
Revises:
"""

from alembic import op
from app.models.base import Base
from app.models import entities  # noqa: F401


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Расширение необходимо до создания exclusion constraints.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    # Создаём таблицы, индексы и ограничения из ORM metadata.
    Base.metadata.create_all(bind=op.get_bind())

    # ---------------------------------------------------------
    # 1. Клиники
    # ---------------------------------------------------------
    op.execute("ALTER TABLE clinics ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE clinics FORCE ROW LEVEL SECURITY")

    op.execute("""
        CREATE POLICY tenant_isolation ON clinics
        USING (
            id = NULLIF(
                current_setting('app.current_clinic_id', true), ''
            )::uuid
            AND is_active IS TRUE
        )
        WITH CHECK (
            id = NULLIF(
                current_setting('app.current_clinic_id', true), ''
            )::uuid
        )
    """)

    # ---------------------------------------------------------
    # 2. Членство пользователей в клиниках
    # ---------------------------------------------------------
    op.execute(
        "ALTER TABLE clinic_memberships ENABLE ROW LEVEL SECURITY"
    )
    op.execute(
        "ALTER TABLE clinic_memberships FORCE ROW LEVEL SECURITY"
    )

    op.execute("""
        CREATE POLICY membership_isolation ON clinic_memberships
        USING (
            clinic_id = NULLIF(
                current_setting('app.current_clinic_id', true), ''
            )::uuid
            AND user_id = NULLIF(
                current_setting('app.current_user_id', true), ''
            )::uuid
            AND is_active IS TRUE
        )
        WITH CHECK (
            clinic_id = NULLIF(
                current_setting('app.current_clinic_id', true), ''
            )::uuid
            AND user_id = NULLIF(
                current_setting('app.current_user_id', true), ''
            )::uuid
        )
    """)

    # ---------------------------------------------------------
    # 3. Остальные таблицы с данными конкретной клиники
    # ---------------------------------------------------------
    tenant_tables = [
        "specialist_profiles",
        "clients",
        "client_specialists",
        "appointments",
        "examinations",
        "examination_versions",
        "reminders",
        "telegram_connections",
        "notification_outbox",
        "notification_logs",
        "speech_sessions",
        "speech_transcripts",
        "audit_logs",
    ]

    for table in tenant_tables:
        op.execute(
            f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'
        )
        op.execute(
            f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY'
        )
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON "{table}"
            USING (
                clinic_id = NULLIF(
                    current_setting('app.current_clinic_id', true), ''
                )::uuid
            )
            WITH CHECK (
                clinic_id = NULLIF(
                    current_setting('app.current_clinic_id', true), ''
                )::uuid
            )
            """
        )

    # ---------------------------------------------------------
    # 4. Глобальные таблицы авторизации
    # ---------------------------------------------------------
    # До появления специальных функций авторизации запрещаем
    # приложению прямой доступ к пользователям и auth-сессиям.
    op.execute("""
        REVOKE ALL PRIVILEGES ON TABLE users, auth_sessions
        FROM medical_app
    """)


def downgrade() -> None:
    # Удаление таблиц вместе с их RLS-политиками.
    Base.metadata.drop_all(bind=op.get_bind())