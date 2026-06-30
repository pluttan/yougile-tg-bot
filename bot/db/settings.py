from db.connection import database_path, get_conn


# === USER SETTINGS ===

def migrate_user_settings():
    """Создает таблицу настроек пользователя."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        conn.commit()


migrate_user_settings()


def get_user_setting(key, default=None):
    """Получает настройку пользователя."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM user_settings WHERE key = ?", (key,))
        row = cursor.fetchone()
    return row[0] if row else default


def set_user_setting(key, value):
    """Сохраняет настройку пользователя."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO user_settings (key, value) VALUES (?, ?)
        """, (key, str(value)))
        conn.commit()


def get_all_user_settings():
    """Получает все настройки пользователя."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM user_settings")
        rows = cursor.fetchall()
    return {row[0]: row[1] for row in rows}
