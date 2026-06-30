import uuid
from datetime import datetime
import db


def add_task(title, column_id):
    with db.get_conn() as conn:
        cursor = conn.cursor()
        task_id = str(uuid.uuid4())
        timestamp = int(datetime.now().timestamp() * 1000)
        cursor.execute("""
            INSERT INTO task (id, title, columnId, completed, archived, timestamp, deadline)
            VALUES (?, ?, ?, 0, 0, ?, NULL)
        """, (task_id, title, column_id, timestamp))
        conn.commit()
    return task_id


def update_task_title(task_id, new_title):
    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE task SET title = ? WHERE id = ?", (new_title, task_id))
        conn.commit()


def update_task_deadline(task_id, deadline):
    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE task SET deadline = ? WHERE id = ?", (deadline, task_id))
        conn.commit()


def toggle_task(task_id):
    """Toggles task completion status. Returns True if task was marked complete."""
    was_completed = False
    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT completed FROM task WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        if row:
            new_status = 0 if row[0] else 1
            cursor.execute("UPDATE task SET completed = ? WHERE id = ?", (new_status, task_id))
            conn.commit()
            was_completed = new_status == 1

    # Reward game move if task was marked as completed
    if was_completed:
        db.add_game_move()

    return was_completed


def delete_task(task_id):
    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM task WHERE id = ?", (task_id,))
        conn.commit()


def get_task_by_id(task_id):
    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, completed, deadline FROM task WHERE id = ?", (task_id,))
        row = cursor.fetchone()
    if row:
        return {'id': row[0], 'title': row[1], 'completed': row[2], 'deadline': row[3]}
    return None


def get_tasks_for_column(column_id):
    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, completed, deadline FROM task
            WHERE columnId = ? AND archived = 0
        """, (column_id,))
        tasks = cursor.fetchall()
    return [{'id': t[0], 'title': t[1], 'completed': t[2], 'deadline': t[3]} for t in tasks]
