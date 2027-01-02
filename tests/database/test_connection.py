def test_connected_to_expected_database(cursor):
    database, role = cursor.execute(
        "SELECT current_database(), current_user"
    ).fetchone()
    assert database == "medical_mis_test"
    assert role == "medical_owner"


def test_postgres_version_is_16(cursor):
    version = cursor.execute("SHOW server_version_num").fetchone()[0]
    assert int(version) // 10000 == 16
