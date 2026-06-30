from db.connection import database_path, get_conn


# === Функции для сохранения message_id ===

def create_messages_table(cursor):
    """Создаёт таблицу для хранения ID сообщений бота."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bot_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER NOT NULL,
            chat_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

def save_message_id(message_id, chat_id):
    """Сохраняет ID сообщения в базу."""
    with get_conn() as conn:
        cursor = conn.cursor()
        create_messages_table(cursor)
        cursor.execute(
            "INSERT INTO bot_messages (message_id, chat_id) VALUES (?, ?)",
            (message_id, chat_id)
        )
        conn.commit()

def get_all_message_ids(chat_id):
    """Возвращает все сохранённые ID сообщений для чата."""
    with get_conn() as conn:
        cursor = conn.cursor()
        create_messages_table(cursor)
        cursor.execute(
            "SELECT message_id FROM bot_messages WHERE chat_id = ?",
            (chat_id,)
        )
        ids = [row[0] for row in cursor.fetchall()]
    return ids

def clear_message_ids(chat_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_messages_table(cursor)
        cursor.execute("DELETE FROM bot_messages WHERE chat_id = ?", (chat_id,))
        conn.commit()


# === Pinned messages ===

def migrate_pinned_message_table():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(pinned_message)")
        columns = [col[1] for col in cursor.fetchall()]
        if columns and 'created_date' not in columns:
            cursor.execute("ALTER TABLE pinned_message ADD COLUMN created_date TEXT")
            conn.commit()


migrate_pinned_message_table()


def create_pinned_message_table(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pinned_message (
            chat_id INTEGER PRIMARY KEY,
            message_id INTEGER NOT NULL,
            created_date TEXT
        )
    """)


def get_pinned_message_info(chat_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pinned_message_table(cursor)
        cursor.execute(
            "SELECT message_id, created_date FROM pinned_message WHERE chat_id = ?",
            (chat_id,)
        )
        row = cursor.fetchone()
    if row:
        return {'message_id': row[0], 'created_date': row[1]}
    return None


def get_pinned_message_id(chat_id):
    info = get_pinned_message_info(chat_id)
    return info['message_id'] if info else None


def set_pinned_message_id(chat_id, message_id, created_date=None):
    from datetime import date
    if created_date is None:
        created_date = date.today().isoformat()
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pinned_message_table(cursor)
        cursor.execute(
            "INSERT OR REPLACE INTO pinned_message (chat_id, message_id, created_date) VALUES (?, ?, ?)",
            (chat_id, message_id, created_date)
        )
        conn.commit()


def clear_pinned_message_id(chat_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pinned_message_table(cursor)
        cursor.execute("DELETE FROM pinned_message WHERE chat_id = ?", (chat_id,))
        conn.commit()
