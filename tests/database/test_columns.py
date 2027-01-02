EXPECTED_COLUMNS = {
    "clinics": {"id", "name", "timezone", "is_active", "created_at", "updated_at"},
    "users": {"id", "email", "password_hash", "is_active", "is_verified"},
    "clinic_memberships": {"id", "clinic_id", "user_id", "role", "is_active"},
    "specialist_profiles": {"id", "clinic_id", "membership_id", "full_name_enc", "specialty"},
    "clients": {"id", "clinic_id", "created_by", "first_name_enc", "last_name_enc",
                "birth_date_enc", "birthday_token", "is_active"},
    "client_specialists": {"id", "clinic_id", "client_id", "specialist_id", "assigned_by"},
    "appointments": {"id", "clinic_id", "client_id", "specialist_id", "start_at",
                     "end_at", "status", "appointment_type", "created_by"},
    "examinations": {"id", "clinic_id", "client_id", "specialist_id", "appointment_id",
                     "examination_date", "status", "signed_at"},
    "examination_versions": {"id", "clinic_id", "examination_id", "version", "data_enc", "changed_by"},
    "reminders": {"id", "clinic_id", "client_id", "specialist_id", "reminder_type",
                  "remind_at", "status"},
    "telegram_connections": {"id", "clinic_id", "membership_id", "telegram_user_id",
                             "chat_id_enc", "is_active"},
    "notification_outbox": {"id", "clinic_id", "reminder_id", "payload", "status", "attempts"},
    "notification_logs": {"id", "clinic_id", "reminder_id", "status"},
    "speech_sessions": {"id", "clinic_id", "examination_id", "specialist_id", "status"},
    "speech_transcripts": {"id", "clinic_id", "session_id", "created_at"},
    "auth_sessions": {"id", "user_id", "refresh_token_hash", "expires_at", "revoked_at"},
    "audit_logs": {"id", "clinic_id", "actor_type", "membership_id", "action",
                   "entity_type", "entity_id", "created_at"},
}


def test_required_columns_exist(cursor):
    actual = {}
    rows = cursor.execute("""
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
    """).fetchall()
    for table, column in rows:
        actual.setdefault(table, set()).add(column)

    for table, required in EXPECTED_COLUMNS.items():
        assert table in actual, f"Нет таблицы {table}"
        missing = required - actual[table]
        assert not missing, f"{table}: отсутствуют колонки {sorted(missing)}"
