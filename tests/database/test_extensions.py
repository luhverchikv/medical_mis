def test_btree_gist_extension_installed(cursor):
    row = cursor.execute("""
        SELECT extversion FROM pg_extension WHERE extname='btree_gist'
    """).fetchone()
    assert row is not None, "Расширение btree_gist не установлено"


def test_updated_at_function_exists(cursor):
    exists = cursor.execute("""
        SELECT EXISTS (
            SELECT 1 FROM pg_proc p
            JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname='public'
              AND p.proname='medical_mis_set_updated_at'
        )
    """).fetchone()[0]
    assert exists


def test_updated_at_triggers_exist(cursor):
    expected = {
        "trg_clinics_updated_at", "trg_users_updated_at",
        "trg_specialist_profiles_updated_at", "trg_clients_updated_at",
        "trg_appointments_updated_at", "trg_examinations_updated_at",
    }
    actual = {
        r[0] for r in cursor.execute("""
            SELECT tgname FROM pg_trigger
            WHERE NOT tgisinternal
              AND tgrelid IN (
                SELECT oid FROM pg_class
                WHERE relnamespace='public'::regnamespace
              )
        """).fetchall()
    }
    assert expected <= actual, f"Нет триггеров: {sorted(expected - actual)}"
