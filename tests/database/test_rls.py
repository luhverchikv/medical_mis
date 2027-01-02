RLS_TABLES = {
    "clinics", "clinic_memberships", "specialist_profiles", "clients",
    "client_specialists", "appointments", "examinations",
    "examination_versions", "reminders", "telegram_connections",
    "notification_outbox", "notification_logs", "speech_sessions",
    "speech_transcripts", "audit_logs",
}


def test_rls_enabled_and_forced_on_all_tenant_tables(cursor):
    rows = cursor.execute("""
        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
        FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relkind='r'
    """).fetchall()
    actual = {name: (enabled, forced) for name, enabled, forced in rows}
    for table in RLS_TABLES:
        assert table in actual, f"Нет таблицы {table}"
        assert actual[table] == (True, True), (
            f"RLS должен быть ENABLE + FORCE для {table}; "
            f"получено {actual[table]}"
        )


def test_rls_policy_names_and_count(cursor):
    rows = cursor.execute("""
        SELECT tablename, policyname
        FROM pg_policies
        WHERE schemaname='public'
    """).fetchall()
    actual = {(table, policy) for table, policy in rows}
    expected = {("clinics", "tenant_isolation"),
                ("clinic_memberships", "membership_isolation")}
    expected |= {
        (table, "tenant_isolation")
        for table in RLS_TABLES
        if table not in {"clinics", "clinic_memberships"}
    }
    assert actual == expected, (
        f"Набор RLS-политик не совпадает.\n"
        f"Не хватает: {sorted(expected - actual)}\n"
        f"Лишние: {sorted(actual - expected)}"
    )
    assert len(actual) == 15


def test_users_and_auth_sessions_are_not_rls_tables(cursor):
    rows = cursor.execute("""
        SELECT relname, relrowsecurity, relforcerowsecurity
        FROM pg_class
        WHERE relnamespace='public'::regnamespace
          AND relname IN ('users','auth_sessions')
    """).fetchall()
    assert len(rows) == 2
    assert all(not enabled and not forced for _, enabled, forced in rows)
