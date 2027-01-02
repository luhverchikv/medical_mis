EXPECTED_INDEXES = {
    "ix_examinations_client_date",
    "ix_examinations_specialist_date",
    "ix_examinations_followup",
    "ix_exam_versions_clinic_exam",
    "ix_reminders_due",
    "ix_reminders_clinic_specialist_due",
    "ix_outbox_ready",
    "ix_notification_logs_reminder",
    "ix_speech_sessions_exam",
    "ix_speech_transcripts_session",
    "ix_auth_sessions_user_expiry",
    "ix_audit_clinic_created",
    "ix_audit_clinic_entity",
    "ix_audit_membership_created",
}


def test_required_indexes_exist(cursor):
    actual = {
        row[0] for row in cursor.execute("""
            SELECT indexname FROM pg_indexes
            WHERE schemaname='public'
        """).fetchall()
    }
    missing = EXPECTED_INDEXES - actual
    assert not missing, f"Отсутствуют индексы: {sorted(missing)}"


def test_primary_keys_and_unique_indexes_are_valid(cursor):
    invalid = cursor.execute("""
        SELECT indexrelid::regclass::text
        FROM pg_index
        WHERE indrelid IN (
            SELECT oid FROM pg_class
            WHERE relnamespace='public'::regnamespace AND relkind='r'
        )
        AND (NOT indisvalid OR NOT indisready)
    """).fetchall()
    assert not invalid, f"Невалидные индексы: {invalid}"
