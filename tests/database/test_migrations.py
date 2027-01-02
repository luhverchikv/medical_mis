def test_alembic_revision_is_initial(cursor):
    row = cursor.execute("""
        SELECT version_num FROM alembic_version
    """).fetchone()
    assert row is not None
    assert row[0] == "0001_initial"


def test_only_one_alembic_head_is_applied(cursor):
    count = cursor.execute(
        "SELECT count(*) FROM alembic_version"
    ).fetchone()[0]
    assert count == 1
