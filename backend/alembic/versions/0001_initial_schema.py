
"""Initial schema for the Medical MIS MVP.

Revision ID: 0001_initial
Revises:
"""

from alembic import op


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _execute_all(statements: tuple[str, ...]) -> None:
    for statement in statements:
        op.execute(statement)


def upgrade() -> None:
    # Required for the GiST exclusion constraint on appointments.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    # ---------------------------------------------------------
    # 1. Clinics
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE clinics (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            address TEXT,
            phone VARCHAR(30),
            email VARCHAR(255),
            timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # ---------------------------------------------------------
    # 2. Global users
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            email VARCHAR(255) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            is_verified BOOLEAN NOT NULL DEFAULT FALSE,
            last_login_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # ---------------------------------------------------------
    # 3. Clinic memberships
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE clinic_memberships (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            user_id UUID NOT NULL
                REFERENCES users(id) ON DELETE RESTRICT,
            role VARCHAR(30) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT uq_membership_clinic_user
                UNIQUE (clinic_id, user_id),

            CONSTRAINT uq_membership_clinic_id
                UNIQUE (clinic_id, id),

            CONSTRAINT ck_membership_role
                CHECK (role IN ('admin', 'specialist'))
        )
    """)

    # ---------------------------------------------------------
    # 4. Specialist profiles
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE specialist_profiles (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            membership_id UUID NOT NULL,
            full_name_enc BYTEA NOT NULL,
            specialty VARCHAR(150) NOT NULL,
            license_number_enc BYTEA,
            work_phone_enc BYTEA,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT uq_specialist_profile_membership
                UNIQUE (membership_id),

            CONSTRAINT uq_specialist_profiles_clinic_id
                UNIQUE (clinic_id, id),

            CONSTRAINT fk_specialist_profile_membership_tenant
                FOREIGN KEY (clinic_id, membership_id)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT
        )
    """)

    # ---------------------------------------------------------
    # 5. Clients
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE clients (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            created_by UUID NOT NULL,
            first_name_enc BYTEA NOT NULL,
            last_name_enc BYTEA NOT NULL,
            middle_name_enc BYTEA,
            birth_date_enc BYTEA NOT NULL,
            phone_enc BYTEA,
            birthday_token BYTEA NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_clients_creator_tenant
                FOREIGN KEY (clinic_id, created_by)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT uq_clients_clinic_id
                UNIQUE (clinic_id, id)
        )
    """)

    # ---------------------------------------------------------
    # 6. Client-specialist assignments
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE client_specialists (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            client_id UUID NOT NULL,
            specialist_id UUID NOT NULL,
            assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            assigned_by UUID NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,

            CONSTRAINT fk_client_specialist_client_tenant
                FOREIGN KEY (clinic_id, client_id)
                REFERENCES clients(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_client_specialist_profile_tenant
                FOREIGN KEY (clinic_id, specialist_id)
                REFERENCES specialist_profiles(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_client_specialist_assigner_tenant
                FOREIGN KEY (clinic_id, assigned_by)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT
        )
    """)

    # ---------------------------------------------------------
    # 7. Appointments
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE appointments (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            client_id UUID NOT NULL,
            specialist_id UUID NOT NULL,
            start_at TIMESTAMPTZ NOT NULL,
            end_at TIMESTAMPTZ NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'scheduled',
            appointment_type VARCHAR(30) NOT NULL DEFAULT 'primary',
            notes_enc BYTEA,
            created_by UUID NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_appointments_client_tenant
                FOREIGN KEY (clinic_id, client_id)
                REFERENCES clients(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_appointments_specialist_profile_tenant
                FOREIGN KEY (clinic_id, specialist_id)
                REFERENCES specialist_profiles(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_appointments_creator_tenant
                FOREIGN KEY (clinic_id, created_by)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT ck_appointments_positive_duration
                CHECK (end_at > start_at),

            CONSTRAINT ck_appointments_status
                CHECK (status IN (
                    'scheduled', 'completed', 'cancelled', 'no_show'
                )),

            CONSTRAINT ck_appointments_type
                CHECK (appointment_type IN ('primary', 'repeat')),

            CONSTRAINT uq_appointments_clinic_id
                UNIQUE (clinic_id, id),

            CONSTRAINT uq_appointments_identity_context
                UNIQUE (clinic_id, id, client_id, specialist_id),

            CONSTRAINT ex_appointments_no_overlap
                EXCLUDE USING gist (
                    clinic_id WITH =,
                    specialist_id WITH =,
                    tstzrange(start_at, end_at, '[)') WITH &&
                )
                WHERE (status = 'scheduled')
        )
    """)

    # ---------------------------------------------------------
    # 8. Examinations
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE examinations (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            client_id UUID NOT NULL,
            specialist_id UUID NOT NULL,
            appointment_id UUID,
            examination_date TIMESTAMPTZ NOT NULL,
            complaints_enc BYTEA,
            objective_enc BYTEA,
            diagnosis_enc BYTEA,
            recommendations_enc BYTEA,
            next_visit_at TIMESTAMPTZ,
            status VARCHAR(30) NOT NULL DEFAULT 'draft',
            signed_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_examinations_client_tenant
                FOREIGN KEY (clinic_id, client_id)
                REFERENCES clients(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_examinations_specialist_profile_tenant
                FOREIGN KEY (clinic_id, specialist_id)
                REFERENCES specialist_profiles(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_examinations_appointment_context
                FOREIGN KEY (
                    clinic_id, appointment_id, client_id, specialist_id
                )
                REFERENCES appointments(
                    clinic_id, id, client_id, specialist_id
                )
                ON DELETE RESTRICT,

            CONSTRAINT ck_examinations_status
                CHECK (status IN ('draft', 'completed', 'signed')),

            CONSTRAINT ck_examinations_signed_timestamp
                CHECK (
                    (status = 'signed' AND signed_at IS NOT NULL)
                    OR
                    (status <> 'signed' AND signed_at IS NULL)
                ),

            CONSTRAINT uq_examinations_clinic_id
                UNIQUE (clinic_id, id),

            CONSTRAINT uq_examinations_identity_context
                UNIQUE (clinic_id, id, client_id, specialist_id),

            CONSTRAINT uq_examinations_specialist_context
                UNIQUE (clinic_id, id, specialist_id)
        )
    """)

    # ---------------------------------------------------------
    # 9. Examination versions
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE examination_versions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            examination_id UUID NOT NULL,
            version INTEGER NOT NULL,
            data_enc BYTEA NOT NULL,
            changed_by UUID NOT NULL,
            change_reason TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_exam_versions_exam_tenant
                FOREIGN KEY (clinic_id, examination_id)
                REFERENCES examinations(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_exam_versions_actor_tenant
                FOREIGN KEY (clinic_id, changed_by)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT ck_examination_version_positive
                CHECK (version > 0),

            CONSTRAINT uq_examination_version
                UNIQUE (clinic_id, examination_id, version)
        )
    """)

    # ---------------------------------------------------------
    # 10. Reminders
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE reminders (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            client_id UUID NOT NULL,
            specialist_id UUID NOT NULL,
            appointment_id UUID,
            examination_id UUID,
            reminder_type VARCHAR(30) NOT NULL,
            remind_at TIMESTAMPTZ NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'pending',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            sent_at TIMESTAMPTZ,

            CONSTRAINT fk_reminders_client_tenant
                FOREIGN KEY (clinic_id, client_id)
                REFERENCES clients(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_reminders_specialist_profile_tenant
                FOREIGN KEY (clinic_id, specialist_id)
                REFERENCES specialist_profiles(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_reminders_appointment_context
                FOREIGN KEY (
                    clinic_id, appointment_id, client_id, specialist_id
                )
                REFERENCES appointments(
                    clinic_id, id, client_id, specialist_id
                )
                ON DELETE RESTRICT,

            CONSTRAINT fk_reminders_examination_context
                FOREIGN KEY (
                    clinic_id, examination_id, client_id, specialist_id
                )
                REFERENCES examinations(
                    clinic_id, id, client_id, specialist_id
                )
                ON DELETE RESTRICT,

            CONSTRAINT ck_reminders_type
                CHECK (reminder_type IN (
                    'appointment_24h', 'birthday', 'follow_up', 'custom'
                )),

            CONSTRAINT ck_reminders_status
                CHECK (status IN (
                    'pending', 'processing', 'sent', 'failed', 'cancelled'
                )),

            CONSTRAINT uq_reminders_clinic_id
                UNIQUE (clinic_id, id)
        )
    """)

    # ---------------------------------------------------------
    # 11. Telegram connections
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE telegram_connections (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            membership_id UUID NOT NULL,
            telegram_user_id BIGINT NOT NULL,
            chat_id_enc BYTEA NOT NULL,
            verification_token_hash VARCHAR(255),
            is_active BOOLEAN NOT NULL DEFAULT FALSE,
            verified_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_telegram_membership_tenant
                FOREIGN KEY (clinic_id, membership_id)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT uq_telegram_membership
                UNIQUE (membership_id),

            CONSTRAINT uq_telegram_clinic_user
                UNIQUE (clinic_id, telegram_user_id),

            CONSTRAINT uq_telegram_connections_clinic_id
                UNIQUE (clinic_id, id)
        )
    """)

    # ---------------------------------------------------------
    # 12. Notification outbox
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE notification_outbox (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            reminder_id UUID NOT NULL,
            payload JSONB NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            processed_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_outbox_reminder_tenant
                FOREIGN KEY (clinic_id, reminder_id)
                REFERENCES reminders(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT ck_outbox_status
                CHECK (status IN (
                    'pending', 'processing', 'sent', 'failed'
                )),

            CONSTRAINT ck_outbox_attempts
                CHECK (attempts >= 0)
        )
    """)

    # ---------------------------------------------------------
    # 13. Notification logs
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE notification_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            reminder_id UUID NOT NULL,
            telegram_connection_id UUID,
            telegram_message_id BIGINT,
            status VARCHAR(30) NOT NULL,
            error_message TEXT,
            sent_at TIMESTAMPTZ,

            CONSTRAINT fk_notification_logs_reminder_tenant
                FOREIGN KEY (clinic_id, reminder_id)
                REFERENCES reminders(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT fk_notification_logs_telegram_tenant
                FOREIGN KEY (clinic_id, telegram_connection_id)
                REFERENCES telegram_connections(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT ck_notification_logs_status
                CHECK (status IN ('sent', 'failed'))
        )
    """)

    # ---------------------------------------------------------
    # 14. Speech sessions
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE speech_sessions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            examination_id UUID NOT NULL,
            specialist_id UUID NOT NULL,
            field_name VARCHAR(50) NOT NULL,
            model_name VARCHAR(100) NOT NULL DEFAULT 'vosk',
            language VARCHAR(20) NOT NULL DEFAULT 'ru-RU',
            status VARCHAR(30) NOT NULL DEFAULT 'processing',
            started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            finished_at TIMESTAMPTZ,

            CONSTRAINT fk_speech_exam_specialist_context
                FOREIGN KEY (clinic_id, examination_id, specialist_id)
                REFERENCES examinations(clinic_id, id, specialist_id)
                ON DELETE RESTRICT,

            CONSTRAINT ck_speech_sessions_status
                CHECK (status IN (
                    'processing', 'completed', 'failed', 'cancelled'
                )),

            CONSTRAINT uq_speech_sessions_clinic_id
                UNIQUE (clinic_id, id)
        )
    """)

    # ---------------------------------------------------------
    # 15. Speech transcripts
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE speech_transcripts (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL,
            session_id UUID NOT NULL,
            transcript_enc BYTEA NOT NULL,
            is_final BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_speech_transcripts_session_tenant
                FOREIGN KEY (clinic_id, session_id)
                REFERENCES speech_sessions(clinic_id, id)
                ON DELETE RESTRICT
        )
    """)

    # ---------------------------------------------------------
    # 16. Authentication sessions
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE auth_sessions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL
                REFERENCES users(id) ON DELETE CASCADE,
            refresh_token_hash VARCHAR(255) NOT NULL UNIQUE,
            expires_at TIMESTAMPTZ NOT NULL,
            revoked_at TIMESTAMPTZ,
            ip_address INET,
            user_agent TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # ---------------------------------------------------------
    # 17. Audit logs
    # ---------------------------------------------------------
    op.execute("""
        CREATE TABLE audit_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            clinic_id UUID NOT NULL
                REFERENCES clinics(id) ON DELETE RESTRICT,
            actor_type VARCHAR(20) NOT NULL DEFAULT 'user',
            membership_id UUID,
            action VARCHAR(50) NOT NULL,
            entity_type VARCHAR(50) NOT NULL,
            entity_id UUID,
            ip_address INET,
            user_agent TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT fk_audit_actor_membership_tenant
                FOREIGN KEY (clinic_id, membership_id)
                REFERENCES clinic_memberships(clinic_id, id)
                ON DELETE RESTRICT,

            CONSTRAINT ck_audit_actor_context
                CHECK (
                    (actor_type = 'user' AND membership_id IS NOT NULL)
                    OR
                    (actor_type = 'system' AND membership_id IS NULL)
                ),

            CONSTRAINT ck_audit_actor_type
                CHECK (actor_type IN ('user', 'system'))
        )
    """)

    # ---------------------------------------------------------
    # Indexes
    # ---------------------------------------------------------
    _execute_all((
        "CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email))",
        "CREATE INDEX ix_users_active ON users (is_active)",

        "CREATE INDEX ix_memberships_user ON clinic_memberships (user_id)",
        """
        CREATE INDEX ix_memberships_clinic_role
        ON clinic_memberships (clinic_id, role, is_active)
        """,

        """
        CREATE INDEX ix_clients_clinic_active
        ON clients (clinic_id, is_active)
        """,
        """
        CREATE INDEX ix_clients_clinic_created
        ON clients (clinic_id, created_at)
        """,
        """
        CREATE INDEX ix_clients_clinic_birthday
        ON clients (clinic_id, birthday_token)
        """,

        """
        CREATE UNIQUE INDEX uq_client_specialist_active
        ON client_specialists (clinic_id, client_id, specialist_id)
        WHERE is_active IS TRUE
        """,
        """
        CREATE INDEX ix_client_specialists_owner
        ON client_specialists (clinic_id, specialist_id, is_active)
        """,
        """
        CREATE INDEX ix_client_specialists_client
        ON client_specialists (clinic_id, client_id)
        """,

        """
        CREATE INDEX ix_appointments_specialist_time
        ON appointments (clinic_id, specialist_id, start_at)
        """,
        """
        CREATE INDEX ix_appointments_client_time
        ON appointments (clinic_id, client_id, start_at)
        """,
        """
        CREATE INDEX ix_appointments_status_time
        ON appointments (clinic_id, status, start_at)
        """,

        """
        CREATE INDEX ix_examinations_client_date
        ON examinations (clinic_id, client_id, examination_date DESC)
        """,
        """
        CREATE INDEX ix_examinations_specialist_date
        ON examinations (clinic_id, specialist_id, examination_date DESC)
        """,
        """
        CREATE INDEX ix_examinations_followup
        ON examinations (clinic_id, next_visit_at)
        """,

        """
        CREATE INDEX ix_exam_versions_clinic_exam
        ON examination_versions (clinic_id, examination_id)
        """,

        "CREATE INDEX ix_reminders_due ON reminders (status, remind_at)",
        """
        CREATE INDEX ix_reminders_clinic_specialist_due
        ON reminders (clinic_id, specialist_id, remind_at)
        """,

        """
        CREATE INDEX ix_outbox_ready
        ON notification_outbox (status, available_at)
        """,

        """
        CREATE INDEX ix_notification_logs_reminder
        ON notification_logs (clinic_id, reminder_id)
        """,

        """
        CREATE INDEX ix_speech_sessions_exam
        ON speech_sessions (clinic_id, examination_id)
        """,

        """
        CREATE INDEX ix_speech_transcripts_session
        ON speech_transcripts (clinic_id, session_id, created_at)
        """,

        """
        CREATE INDEX ix_auth_sessions_user_expiry
        ON auth_sessions (user_id, expires_at)
        """,

        """
        CREATE INDEX ix_audit_clinic_created
        ON audit_logs (clinic_id, created_at)
        """,
        """
        CREATE INDEX ix_audit_clinic_entity
        ON audit_logs (clinic_id, entity_type, entity_id)
        """,
        """
        CREATE INDEX ix_audit_membership_created
        ON audit_logs (clinic_id, membership_id, created_at)
        """,
    ))

    # ---------------------------------------------------------
    # updated_at triggers
    # ---------------------------------------------------------
    op.execute("""
        CREATE FUNCTION public.medical_mis_set_updated_at()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$
    """)

    for table in (
        "clinics",
        "users",
        "specialist_profiles",
        "clients",
        "appointments",
        "examinations",
    ):
        op.execute(f"""
            CREATE TRIGGER trg_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW
            EXECUTE FUNCTION public.medical_mis_set_updated_at()
        """)

    # ---------------------------------------------------------
    # Row Level Security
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

    op.execute("""
        ALTER TABLE clinic_memberships ENABLE ROW LEVEL SECURITY
    """)
    op.execute("""
        ALTER TABLE clinic_memberships FORCE ROW LEVEL SECURITY
    """)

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

    tenant_tables = (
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
    )

    for table in tenant_tables:
        op.execute(
            f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'
        )
        op.execute(
            f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY'
        )
        op.execute(f"""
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
        """)

    # The application must not access these tables directly until
    # narrowly scoped authentication operations have been designed.
    op.execute("""
        REVOKE ALL PRIVILEGES ON TABLE users, auth_sessions
        FROM medical_app
    """)


def downgrade() -> None:
    # Drop in reverse dependency order.
    _execute_all((
        "DROP TABLE IF EXISTS audit_logs",
        "DROP TABLE IF EXISTS auth_sessions",
        "DROP TABLE IF EXISTS speech_transcripts",
        "DROP TABLE IF EXISTS speech_sessions",
        "DROP TABLE IF EXISTS notification_logs",
        "DROP TABLE IF EXISTS notification_outbox",
        "DROP TABLE IF EXISTS telegram_connections",
        "DROP TABLE IF EXISTS reminders",
        "DROP TABLE IF EXISTS examination_versions",
        "DROP TABLE IF EXISTS examinations",
        "DROP TABLE IF EXISTS appointments",
        "DROP TABLE IF EXISTS client_specialists",
        "DROP TABLE IF EXISTS clients",
        "DROP TABLE IF EXISTS specialist_profiles",
        "DROP TABLE IF EXISTS clinic_memberships",
        "DROP TABLE IF EXISTS users",
        "DROP TABLE IF EXISTS clinics",
        """
        DROP FUNCTION IF EXISTS public.medical_mis_set_updated_at()
        """,
    ))

    # btree_gist is intentionally not dropped: the extension may be
    # shared by other objects in this database.
