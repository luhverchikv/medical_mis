def test_medical_app_has_no_direct_access_to_auth_tables(cursor):
    for table in ("users", "auth_sessions"):
        privileges = cursor.execute("""
            SELECT
              has_table_privilege('medical_app', %s, 'SELECT'),
              has_table_privilege('medical_app', %s, 'INSERT'),
              has_table_privilege('medical_app', %s, 'UPDATE'),
              has_table_privilege('medical_app', %s, 'DELETE')
        """, (f"public.{table}",)*4).fetchone()
        assert privileges == (False, False, False, False), (
            f"medical_app неожиданно имеет права на {table}: {privileges}"
        )


def test_medical_app_has_no_table_grants_in_test_database(cursor):
    grants = cursor.execute("""
        SELECT table_name, privilege_type
        FROM information_schema.role_table_grants
        WHERE grantee='medical_app' AND table_schema='public'
    """).fetchall()
    assert not grants, f"Найдены неожиданные права medical_app: {grants}"
