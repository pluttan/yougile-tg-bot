from db.connection import database_path, get_conn


def get_today_tasks():
    from datetime import date
    today_str = date.today().strftime('%d.%m.%Y')

    with get_conn() as conn:
        cursor = conn.cursor()

        # Ищем задачи где deadline начинается с сегодняшней даты
        cursor.execute("""
            SELECT id, title, completed, deadline, columnId FROM task
            WHERE deadline LIKE ? AND archived = 0
            ORDER BY completed, deadline
        """, (f'{today_str}%',))

        rows = cursor.fetchall()

    tasks = []
    for row in rows:
        tasks.append({
            'id': row[0],
            'title': row[1],
            'completed': row[2],
            'deadline': row[3],
            'column_id': row[4]
        })
    return tasks


def create_pending_reminders_table(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            message_id INTEGER,
            chat_id INTEGER NOT NULL,
            sent_at TEXT NOT NULL,
            acknowledged INTEGER NOT NULL DEFAULT 0
        )
    """)


def add_pending_reminder(task_id, chat_id, message_id):
    from datetime import datetime
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pending_reminders_table(cursor)
        cursor.execute("""
            INSERT INTO pending_reminders (task_id, chat_id, message_id, sent_at)
            VALUES (?, ?, ?, ?)
        """, (task_id, chat_id, message_id, datetime.now().isoformat()))
        conn.commit()


def get_pending_reminders(chat_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pending_reminders_table(cursor)
        cursor.execute("""
            SELECT id, task_id, message_id, sent_at FROM pending_reminders
            WHERE chat_id = ? AND acknowledged = 0
        """, (chat_id,))
        rows = cursor.fetchall()
    return [{'id': r[0], 'task_id': r[1], 'message_id': r[2], 'sent_at': r[3]} for r in rows]


def acknowledge_reminder(reminder_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pending_reminders_table(cursor)
        cursor.execute("UPDATE pending_reminders SET acknowledged = 1 WHERE id = ?", (reminder_id,))
        conn.commit()


def delete_reminder(reminder_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pending_reminders_table(cursor)
        cursor.execute("DELETE FROM pending_reminders WHERE id = ?", (reminder_id,))
        conn.commit()


def get_reminder_by_message_id(message_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pending_reminders_table(cursor)
        cursor.execute("""
            SELECT id, task_id, message_id, sent_at FROM pending_reminders
            WHERE message_id = ? AND acknowledged = 0
        """, (message_id,))
        row = cursor.fetchone()
    if row:
        return {'id': row[0], 'task_id': row[1], 'message_id': row[2], 'sent_at': row[3]}
    return None


def get_tasks_with_time_deadline():
    from datetime import datetime
    now = datetime.now()
    current_date = now.strftime('%d.%m.%Y')
    current_time = now.strftime('%H:%M')

    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, deadline, columnId FROM task
            WHERE deadline LIKE ? AND archived = 0 AND completed = 0
        """, (f'{current_date} %',))

        rows = cursor.fetchall()

    tasks = []
    for row in rows:
        deadline_time = row[2].split()[1] if row[2] and ' ' in row[2] else None
        if deadline_time and deadline_time <= current_time:
            tasks.append({
                'id': row[0],
                'title': row[1],
                'deadline': row[2],
                'column_id': row[3]
            })
    return tasks


def is_reminder_sent_for_task(task_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_pending_reminders_table(cursor)
        cursor.execute("""
            SELECT id FROM pending_reminders
            WHERE task_id = ? AND acknowledged = 0
        """, (task_id,))
        row = cursor.fetchone()
    return row is not None
