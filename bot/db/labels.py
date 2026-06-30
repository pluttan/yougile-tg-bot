from db.connection import get_conn


def create_labels_tables():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS labels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_labels (
                task_id TEXT NOT NULL,
                label_id INTEGER NOT NULL,
                PRIMARY KEY (task_id, label_id),
                FOREIGN KEY (label_id) REFERENCES labels(id)
            )
        """)
        conn.commit()


create_labels_tables()


def get_all_labels():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM labels ORDER BY name")
        rows = cursor.fetchall()
    return [{'id': r[0], 'name': r[1]} for r in rows]


def create_label(name):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO labels (name) VALUES (?)", (name,))
        conn.commit()
        cursor.execute("SELECT id FROM labels WHERE name = ?", (name,))
        row = cursor.fetchone()
    return row[0] if row else None


def delete_label(label_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM task_labels WHERE label_id = ?", (label_id,))
        cursor.execute("DELETE FROM labels WHERE id = ?", (label_id,))
        conn.commit()


def get_task_labels(task_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT l.id, l.name FROM labels l
            JOIN task_labels tl ON l.id = tl.label_id
            WHERE tl.task_id = ?
            ORDER BY l.name
        """, (task_id,))
        rows = cursor.fetchall()
    return [{'id': r[0], 'name': r[1]} for r in rows]


def add_task_label(task_id, label_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO task_labels (task_id, label_id) VALUES (?, ?)", (task_id, label_id))
        conn.commit()


def remove_task_label(task_id, label_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM task_labels WHERE task_id = ? AND label_id = ?", (task_id, label_id))
        conn.commit()


def update_task_priority(task_id, priority):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE task SET priority = ? WHERE id = ?", (priority, task_id))
        conn.commit()


def update_task_description(task_id, description):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE task SET description = ? WHERE id = ?", (description, task_id))
        conn.commit()


def get_label_by_name(name):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM labels WHERE name = ?", (name,))
        row = cursor.fetchone()
    return {'id': row[0], 'name': row[1]} if row else None
