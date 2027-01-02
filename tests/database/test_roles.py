def test_database_roles_exist_and_are_restricted(cursor):
    rows = cursor.execute("""
        SELECT rolname, rolsuper, rolcreatedb, rolcreaterole,
               rolbypassrls, rolinherit
        FROM pg_roles
        WHERE rolname IN ('medical_owner', 'medical_app')
    """).fetchall()
    roles = {r[0]: r[1:] for r in rows}
    assert set(roles) == {"medical_owner", "medical_app"}

    for name in ("medical_owner", "medical_app"):
        superuser, createdb, createrole, bypassrls, inherit = roles[name]
        assert not superuser, f"{name} неожиданно SUPERUSER"
        assert not createdb, f"{name} имеет CREATEDB"
        assert not createrole, f"{name} имеет CREATEROLE"
        assert not bypassrls, f"{name} имеет BYPASSRLS"

    assert roles["medical_owner"][-1] is False
    assert roles["medical_app"][-1] is False


def test_medical_app_does_not_own_tables(cursor):
    owned = cursor.execute("""
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_roles r ON r.oid=c.relowner
        WHERE n.nspname='public' AND r.rolname='medical_app'
          AND c.relkind IN ('r','p','v','m','S')
    """).fetchall()
    assert not owned, f"medical_app владеет объектами: {owned}"


def test_medical_app_has_no_connect_to_test_database(cursor):
    allowed = cursor.execute("""
        SELECT has_database_privilege('medical_app', current_database(), 'CONNECT')
    """).fetchone()[0]
    assert allowed is False, (
        "По текущей конфигурации medical_app не должен подключаться "
        "к medical_mis_test. Для поведенческих RLS-тестов потребуется "
        "отдельно и осознанно выдать тестовые права только в этой БД."
    )
