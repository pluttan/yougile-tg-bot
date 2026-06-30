from db.connection import database_path, get_conn, log


ROUTINE_COLUMN_ID = '0b1e7974-32c8-4800-a527-75da7380269b'

SERVICE_COLUMN_ID = '00000000-0000-0000-0000-000000000001'
ROUTINE_BOARD_ID = '00000000-0000-0000-0000-000000000002'  # Виртуальная доска рутины

MORNING_ROUTINE_COLUMN_NAME = "☀ Утро"
EVENING_ROUTINE_COLUMN_NAME = "🌙 Вечер"


def create_routine_stats_table(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS routine_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL UNIQUE,
            total INTEGER NOT NULL DEFAULT 0,
            completed INTEGER NOT NULL DEFAULT 0
        )
    """)


def save_routine_stats(date_str, total, completed):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_routine_stats_table(cursor)
        cursor.execute("""
            INSERT OR REPLACE INTO routine_stats (date, total, completed)
            VALUES (?, ?, ?)
        """, (date_str, total, completed))
        conn.commit()


def get_routine_stats_for_dates(date_list):
    with get_conn() as conn:
        cursor = conn.cursor()
        create_routine_stats_table(cursor)
        placeholders = ','.join('?' * len(date_list))
        cursor.execute(f"""
            SELECT date, total, completed FROM routine_stats
            WHERE date IN ({placeholders})
        """, date_list)
        result = {row[0]: {'total': row[1], 'completed': row[2]} for row in cursor.fetchall()}
        return result


def get_routine_tasks(cursor):
    cursor.execute("""
        SELECT id, title, completed, deadline FROM task
        WHERE columnId = ? AND archived = 0
    """, (ROUTINE_COLUMN_ID,))
    return cursor.fetchall()


def get_last_routine_reset_date():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS routine_meta (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        cursor.execute("SELECT value FROM routine_meta WHERE key = 'last_reset_date'")
        row = cursor.fetchone()
        return row[0] if row else None


def set_last_routine_reset_date(date_str):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS routine_meta (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        cursor.execute("""
            INSERT OR REPLACE INTO routine_meta (key, value) VALUES ('last_reset_date', ?)
        """, (date_str,))
        conn.commit()


# === Routine columns ===

def create_routine_columns_table():
    """Создаёт таблицу для колонок рутины."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS routine_columns (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                position INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


create_routine_columns_table()


def get_routine_columns():
    """Возвращает все колонки рутины, отсортированные по позиции."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, position FROM routine_columns
            ORDER BY position, created_at
        """)
        rows = cursor.fetchall()
        return [{'id': r[0], 'title': r[1], 'position': r[2]} for r in rows]


def add_routine_column(title):
    """Создаёт новую колонку рутины. Возвращает ID."""
    import uuid
    with get_conn() as conn:
        cursor = conn.cursor()

        # Получаем максимальную позицию
        cursor.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM routine_columns")
        position = cursor.fetchone()[0]

        column_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO routine_columns (id, title, position)
            VALUES (?, ?, ?)
        """, (column_id, title, position))
        conn.commit()
        return column_id


def get_routine_column(column_id):
    """Возвращает колонку рутины по ID."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, position FROM routine_columns WHERE id = ?", (column_id,))
        row = cursor.fetchone()
        if row:
            return {'id': row[0], 'title': row[1], 'position': row[2]}
        return None


def update_routine_column_title(column_id, title):
    """Обновляет название колонки рутины."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE routine_columns SET title = ? WHERE id = ?", (title, column_id))
        conn.commit()


def delete_routine_column(column_id):
    """Удаляет колонку рутины и все её задачи."""
    with get_conn() as conn:
        cursor = conn.cursor()

        # Удаляем правила повторения для задач этой колонки
        cursor.execute("""
            DELETE FROM recurring_rules WHERE task_id IN (
                SELECT id FROM task WHERE columnId = ?
            )
        """, (column_id,))

        # Удаляем метки задач
        cursor.execute("""
            DELETE FROM task_labels WHERE task_id IN (
                SELECT id FROM task WHERE columnId = ?
            )
        """, (column_id,))

        # Удаляем задачи
        cursor.execute("DELETE FROM task WHERE columnId = ?", (column_id,))

        # Удаляем колонку
        cursor.execute("DELETE FROM routine_columns WHERE id = ?", (column_id,))

        conn.commit()


def get_routine_tasks_by_column(column_id):
    """Возвращает все рутинные задачи для указанной колонки."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.id, t.title, t.completed, t.deadline, t.priority, t.description,
                   r.rule_type, r.rule_value, r.last_reset_date
            FROM task t
            JOIN recurring_rules r ON t.id = r.task_id
            WHERE t.columnId = ? AND t.archived = 0
            ORDER BY t.priority, t.title
        """, (column_id,))
        rows = cursor.fetchall()
        return [{
            'id': r[0],
            'title': r[1],
            'completed': r[2],
            'deadline': r[3],
            'priority': r[4] or 'D',
            'description': r[5],
            'rule_type': r[6],
            'rule_value': r[7],
            'last_reset_date': r[8]
        } for r in rows]


def get_routine_column_stats(column_id):
    """Возвращает статистику колонки: total, completed."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*), SUM(CASE WHEN t.completed = 1 THEN 1 ELSE 0 END)
            FROM task t
            JOIN recurring_rules r ON t.id = r.task_id
            WHERE t.columnId = ? AND t.archived = 0
        """, (column_id,))
        row = cursor.fetchone()
        return {'total': row[0] or 0, 'completed': row[1] or 0}


def get_default_routine_column():
    """Возвращает колонку по умолчанию для рутины. Создаёт если нет."""
    columns = get_routine_columns()
    if columns:
        return columns[0]['id']
    # Создаём колонку по умолчанию
    return add_routine_column('Основное')


def migrate_routine_tasks_to_columns():
    """Миграция: переносит существующие рутинные задачи в колонку по умолчанию."""
    with get_conn() as conn:
        cursor = conn.cursor()

        # Проверяем, есть ли задачи со старым SERVICE_COLUMN_ID
        cursor.execute("""
            SELECT COUNT(*) FROM task t
            JOIN recurring_rules r ON t.id = r.task_id
            WHERE t.columnId = ?
        """, (SERVICE_COLUMN_ID,))
        count = cursor.fetchone()[0]

        if count > 0:
            # Получаем или создаём колонку по умолчанию
            default_column = get_default_routine_column()

            # Переносим задачи
            cursor.execute("""
                UPDATE task SET columnId = ?
                WHERE columnId = ? AND id IN (SELECT task_id FROM recurring_rules)
            """, (default_column, SERVICE_COLUMN_ID))
            conn.commit()
            log.info(f"[MIGRATION] Перенесено {count} рутинных задач в колонку по умолчанию")


migrate_routine_tasks_to_columns()


# ==================== ROUTINE COLUMNS ====================

def ensure_routine_columns():
    """Создаёт фиксированные колонки рутины если их нет."""
    with get_conn() as conn:
        cursor = conn.cursor()

        # Проверяем есть ли утренняя колонка
        cursor.execute("SELECT id FROM routine_columns WHERE title = ?", (MORNING_ROUTINE_COLUMN_NAME,))
        morning = cursor.fetchone()

        if not morning:
            import uuid
            morning_id = str(uuid.uuid4())
            cursor.execute("SELECT MAX(position) FROM routine_columns")
            max_order = cursor.fetchone()[0] or 0
            cursor.execute("INSERT INTO routine_columns (id, title, position) VALUES (?, ?, ?)",
                          (morning_id, MORNING_ROUTINE_COLUMN_NAME, max_order + 1))

        # Проверяем есть ли вечерняя колонка
        cursor.execute("SELECT id FROM routine_columns WHERE title = ?", (EVENING_ROUTINE_COLUMN_NAME,))
        evening = cursor.fetchone()

        if not evening:
            import uuid
            evening_id = str(uuid.uuid4())
            cursor.execute("SELECT MAX(position) FROM routine_columns")
            max_order = cursor.fetchone()[0] or 0
            cursor.execute("INSERT INTO routine_columns (id, title, position) VALUES (?, ?, ?)",
                          (evening_id, EVENING_ROUTINE_COLUMN_NAME, max_order + 1))

        conn.commit()


def get_morning_routine_tasks():
    """Возвращает задачи из утренней колонки рутины."""
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM routine_columns WHERE title = ?", (MORNING_ROUTINE_COLUMN_NAME,))
        col = cursor.fetchone()

        if not col:
            return []

        cursor.execute("""
            SELECT id, title, completed FROM routine_task
            WHERE columnId = ? ORDER BY sort_order
        """, (col[0],))

        tasks = [{'id': r[0], 'title': r[1], 'completed': r[2]} for r in cursor.fetchall()]
        return tasks


def get_evening_routine_tasks():
    """Возвращает задачи из вечерней колонки рутины."""
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM routine_columns WHERE title = ?", (EVENING_ROUTINE_COLUMN_NAME,))
        col = cursor.fetchone()

        if not col:
            return []

        cursor.execute("""
            SELECT id, title, completed FROM routine_task
            WHERE columnId = ? ORDER BY sort_order
        """, (col[0],))

        tasks = [{'id': r[0], 'title': r[1], 'completed': r[2]} for r in cursor.fetchall()]
        return tasks


def is_routine_time():
    """
    Проверяет, сейчас время рутины.
    Возвращает: 'morning', 'evening' или None
    """
    from datetime import datetime
    from db.settings import get_user_setting

    wake_time = get_user_setting('wake_time', '07:00')
    sleep_time = get_user_setting('sleep_time', '23:00')
    morning_duration = int(get_user_setting('morning_routine_duration', '30'))
    evening_duration = int(get_user_setting('evening_routine_duration', '30'))
    morning_enabled = get_user_setting('morning_routine_enabled', 'true') == 'true'
    evening_enabled = get_user_setting('evening_routine_enabled', 'true') == 'true'

    now = datetime.now()
    current_minutes = now.hour * 60 + now.minute

    try:
        wake_h, wake_m = map(int, wake_time.split(':'))
        wake_minutes = wake_h * 60 + wake_m

        sleep_h, sleep_m = map(int, sleep_time.split(':'))
        sleep_minutes = sleep_h * 60 + sleep_m
    except (ValueError, AttributeError) as e:
        log.warning(f"Invalid time format wake='{wake_time}' sleep='{sleep_time}': {e}")
        return None

    # Утренняя рутина: от wake_time до wake_time + duration
    if morning_enabled:
        morning_end = wake_minutes + morning_duration
        if wake_minutes <= current_minutes < morning_end:
            return 'morning'

    # Вечерняя рутина: от sleep_time - duration до sleep_time
    if evening_enabled:
        evening_start = sleep_minutes - evening_duration
        if evening_start <= current_minutes < sleep_minutes:
            return 'evening'

    return None


def toggle_routine_task(task_id):
    """Переключает статус выполнения задачи рутины."""
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT completed FROM routine_task WHERE id = ?", (task_id,))
        row = cursor.fetchone()

        if row:
            new_status = 0 if row[0] else 1
            cursor.execute("UPDATE routine_task SET completed = ? WHERE id = ?", (new_status, task_id))
            conn.commit()


# Инициализация колонок рутины
ensure_routine_columns()
