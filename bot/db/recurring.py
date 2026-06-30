from db.connection import database_path, get_conn, log


def create_recurring_rules_table():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recurring_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL UNIQUE,
                rule_type TEXT NOT NULL,
                rule_value TEXT,
                last_reset_date TEXT,
                FOREIGN KEY (task_id) REFERENCES task(id)
            )
        """)
        conn.commit()


create_recurring_rules_table()


def get_recurring_rule(task_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, task_id, rule_type, rule_value, last_reset_date
            FROM recurring_rules WHERE task_id = ?
        """, (task_id,))
        row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'task_id': row[1],
            'rule_type': row[2],
            'rule_value': row[3],
            'last_reset_date': row[4]
        }
    return None


def set_recurring_rule(task_id, rule_type, rule_value=None):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO recurring_rules (task_id, rule_type, rule_value)
            VALUES (?, ?, ?)
        """, (task_id, rule_type, rule_value))
        conn.commit()


def remove_recurring_rule(task_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM recurring_rules WHERE task_id = ?", (task_id,))
        conn.commit()


def get_all_recurring_tasks():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.id, t.title, t.completed, t.deadline, t.priority, t.description,
                   r.rule_type, r.rule_value, r.last_reset_date, t.columnId
            FROM task t
            JOIN recurring_rules r ON t.id = r.task_id
            WHERE t.archived = 0
            ORDER BY t.priority, t.title
        """)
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
        'last_reset_date': r[8],
        'column_id': r[9]
    } for r in rows]


def update_recurring_last_reset(task_id, date_str):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE recurring_rules SET last_reset_date = ? WHERE task_id = ?
        """, (date_str, task_id))
        conn.commit()


def check_and_reset_recurring_tasks():
    from datetime import date, datetime, timedelta

    today = date.today()
    today_str = today.isoformat()

    tasks = get_all_recurring_tasks()

    with get_conn() as conn:
        cursor = conn.cursor()

        for task in tasks:
            if not task['completed']:
                continue

            last_reset = task['last_reset_date']
            rule_type = task['rule_type']

            should_reset = False

            if rule_type == 'daily':
                if last_reset != today_str:
                    should_reset = True

            elif rule_type == 'weekly':
                if last_reset:
                    last_date = datetime.fromisoformat(last_reset).date()
                    days_diff = (today - last_date).days
                    if days_diff >= 7:
                        should_reset = True
                else:
                    should_reset = True

            elif rule_type == 'monthly':
                if last_reset:
                    last_date = datetime.fromisoformat(last_reset).date()
                    if today.month != last_date.month or today.year != last_date.year:
                        should_reset = True
                else:
                    should_reset = True

            elif rule_type == 'weekdays':
                rule_value = task['rule_value']
                if rule_value:
                    weekdays = [int(d) for d in rule_value.split(',')]
                    if today.weekday() in weekdays:
                        if last_reset != today_str:
                            should_reset = True

            elif rule_type == 'interval':
                rule_value = task['rule_value']
                if rule_value:
                    try:
                        interval_days = int(rule_value)
                        if last_reset:
                            last_date = datetime.fromisoformat(last_reset).date()
                            days_diff = (today - last_date).days
                            if days_diff >= interval_days:
                                should_reset = True
                        else:
                            should_reset = True
                    except ValueError as e:
                        log.warning(f"Invalid interval value '{rule_value}' for task {task['id']}: {e}")

            if should_reset:
                cursor.execute("UPDATE task SET completed = 0 WHERE id = ?", (task['id'],))
                cursor.execute("UPDATE recurring_rules SET last_reset_date = ? WHERE task_id = ?",
                              (today_str, task['id']))

        conn.commit()
