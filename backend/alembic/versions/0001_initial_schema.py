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
    # Initial bootstrap migration. For subsequent changes, use Alembic autogenerate
    # and review the resulting explicit operations before applying them.
    Base.metadata.create_all(bind=op.get_bind())

    # Prevent overlapping active appointments for the same specialist.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("ALTER TABLE appointments ADD CONSTRAINT ex_appointments_no_overlap EXCLUDE USING gist (clinic_id WITH =, specialist_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status = 'scheduled')")

    # Tenant isolation: application DB role must not own these tables and must not
    # have BYPASSRLS. Backend sets app.current_clinic_id transaction-locally only
    # after verifying an active membership.
    # Clinic root rows are visible only when the selected tenant context matches.
    op.execute("ALTER TABLE clinics ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE clinics FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation ON clinics USING (id = NULLIF(current_setting('app.current_clinic_id', true), '')::uuid) WITH CHECK (id = NULLIF(current_setting('app.current_clinic_id', true), '')::uuid)")

    tenant_tables = [
        "clinic_memberships", "specialist_profiles", "clients", "client_specialists",
        "appointments", "examinations", "examination_versions", "reminders",
        "telegram_connections", "notification_outbox", "notification_logs",
        "speech_sessions", "speech_transcripts", "audit_logs",
    ]
    for table in tenant_tables:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        op.execute(
            f'''CREATE POLICY tenant_isolation ON "{table}"
            USING (clinic_id = NULLIF(current_setting('app.current_clinic_id', true), '')::uuid)
            WITH CHECK (clinic_id = NULLIF(current_setting('app.current_clinic_id', true), '')::uuid)'''
        )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON clinics")
    tenant_tables = [
        "audit_logs", "speech_transcripts", "speech_sessions", "notification_logs",
        "notification_outbox", "telegram_connections", "reminders", "examination_versions",
        "examinations", "appointments", "client_specialists", "clients",
        "specialist_profiles", "clinic_memberships",
    ]
    for table in tenant_tables:
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"')
    op.execute("ALTER TABLE appointments DROP CONSTRAINT IF EXISTS ex_appointments_no_overlap")
    Base.metadata.drop_all(bind=op.get_bind())
