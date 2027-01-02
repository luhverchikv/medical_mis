EXPECTED_CONSTRAINTS = {
    "ck_membership_role",
    "fk_specialist_profile_membership_tenant",
    "fk_clients_creator_tenant",
    "fk_client_specialist_client_tenant",
    "fk_client_specialist_profile_tenant",
    "fk_client_specialist_assigner_tenant",
    "ck_appointments_positive_duration",
    "ck_appointments_status",
    "ck_appointments_type",
    "ex_appointments_no_overlap",
    "fk_examinations_appointment_context",
    "ck_examinations_status",
    "ck_examinations_signed_timestamp",
    "ck_examination_version_positive",
    "fk_reminders_appointment_context",
    "fk_reminders_examination_context",
    "ck_reminders_type",
    "ck_reminders_status",
    "fk_telegram_membership_tenant",
    "ck_outbox_status",
    "ck_outbox_attempts",
    "ck_audit_actor_context",
    "ck_audit_actor_type",
}


def test_required_named_constraints_exist(cursor):
    actual = {
        row[0] for row in cursor.execute("""
            SELECT conname
            FROM pg_constraint
            WHERE connamespace = 'public'::regnamespace
        """).fetchall()
    }
    missing = EXPECTED_CONSTRAINTS - actual
    assert not missing, f"Отсутствуют ограничения: {sorted(missing)}"


def test_all_tenant_tables_have_clinic_id(cursor):
    tenant_tables = {
        "specialist_profiles", "clients", "client_specialists", "appointments",
        "examinations", "examination_versions", "reminders", "telegram_connections",
        "notification_outbox", "notification_logs", "speech_sessions",
        "speech_transcripts", "audit_logs",
    }
    rows = cursor.execute("""
        SELECT table_name FROM information_schema.columns
        WHERE table_schema='public' AND column_name='clinic_id'
    """).fetchall()
    actual = {r[0] for r in rows}
    assert tenant_tables <= actual
