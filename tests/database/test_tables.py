EXPECTED_TABLES = {
    "clinics", "users", "clinic_memberships", "specialist_profiles",
    "clients", "client_specialists", "appointments", "examinations",
    "examination_versions", "reminders", "telegram_connections",
    "notification_outbox", "notification_logs", "speech_sessions",
    "speech_transcripts", "auth_sessions", "audit_logs",
}


def test_all_expected_tables_exist(cursor):
    actual = {
        row[0] for row in cursor.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        """).fetchall()
    }
    assert actual == EXPECTED_TABLES, (
        f"Отличие списка таблиц.\n"
        f"Не хватает: {sorted(EXPECTED_TABLES - actual)}\n"
        f"Лишние: {sorted(actual - EXPECTED_TABLES)}"
    )


def test_expected_table_count(cursor):
    count = cursor.execute("""
        SELECT count(*) FROM information_schema.tables
        WHERE table_schema='public' AND table_type='BASE TABLE'
    """).fetchone()[0]
    assert count == 17
