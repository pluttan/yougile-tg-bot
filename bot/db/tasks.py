import json
from db.connection import get_conn


# === Создание проектов, досок, колонок ===

def create_project(title):
    """Создаёт новый проект. Возвращает ID."""
    import uuid
    from datetime import datetime
    project_id = str(uuid.uuid4())
    timestamp = int(datetime.now().timestamp() * 1000)
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO projects (id, title, timestamp)
            VALUES (?, ?, ?)
        """, (project_id, title, timestamp))
        conn.commit()
    return project_id


def create_board(title, project_id):
    """Создаёт новую доску в проекте. Возвращает ID."""
    import uuid
    board_id = str(uuid.uuid4())
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO board (id, title, projectId)
            VALUES (?, ?, ?)
        """, (board_id, title, project_id))
        conn.commit()
    return board_id


def create_column(title, board_id, color=0):
    """Создаёт новую колонку в доске. Возвращает ID."""
    import uuid
    column_id = str(uuid.uuid4())
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO column (id, title, boardId, color)
            VALUES (?, ?, ?, ?)
        """, (column_id, title, board_id, color))
        conn.commit()
    return column_id


def rename_project(project_id, new_title):
    """Переименовывает проект."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE projects SET title = ? WHERE id = ?", (new_title, project_id))
        conn.commit()


def rename_board(board_id, new_title):
    """Переименовывает доску."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE board SET title = ? WHERE id = ?", (new_title, board_id))
        conn.commit()


def rename_column(column_id, new_title):
    """Переименовывает колонку."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE column SET title = ? WHERE id = ?", (new_title, column_id))
        conn.commit()


def move_task_to_column(task_id, new_column_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE task SET columnId = ? WHERE id = ?", (new_column_id, task_id))
        conn.commit()


def get_task_full(task_id):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, completed, deadline, priority, description, columnId
            FROM task WHERE id = ?
        """, (task_id,))
        row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'title': row[1],
            'completed': row[2],
            'deadline': row[3],
            'priority': row[4] or 'D',
            'description': row[5],
            'column_id': row[6]
        }
    return None


def get_column_path(column_id):
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT title, boardId FROM column WHERE id = ?", (column_id,))
        col_row = cursor.fetchone()
        if not col_row:
            return None

        col_title, board_id = col_row

        cursor.execute("SELECT title, projectId FROM board WHERE id = ?", (board_id,))
        board_row = cursor.fetchone()
        if not board_row:
            return col_title

        board_title, project_id = board_row

        cursor.execute("SELECT title FROM projects WHERE id = ?", (project_id,))
        proj_row = cursor.fetchone()
        proj_title = proj_row[0] if proj_row else ''

    return f"{proj_title}/{board_title}/{col_title}"


def find_column_by_path(path):
    parts = path.strip('/').split('/')
    if len(parts) != 3:
        return None

    proj_name, board_name, col_name = parts

    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM projects WHERE title = ?", (proj_name,))
        proj_row = cursor.fetchone()
        if not proj_row:
            return None

        cursor.execute("SELECT id FROM board WHERE title = ? AND projectId = ?",
                       (board_name, proj_row[0]))
        board_row = cursor.fetchone()
        if not board_row:
            return None

        cursor.execute("SELECT id FROM column WHERE title = ? AND boardId = ?",
                       (col_name, board_row[0]))
        col_row = cursor.fetchone()

    return col_row[0] if col_row else None


def ensure_inbox_exists():
    """Создаёт структуру inbox если она не существует."""
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM projects WHERE title = ?", ("~",))
        proj_row = cursor.fetchone()

        if not proj_row:
            import uuid
            from datetime import datetime
            project_id = str(uuid.uuid4())
            timestamp = int(datetime.now().timestamp() * 1000)
            cursor.execute("""
                INSERT INTO projects (id, title, timestamp)
                VALUES (?, ?, ?)
            """, (project_id, "~", timestamp))
            conn.commit()
        else:
            project_id = proj_row[0]

        cursor.execute("SELECT id FROM board WHERE title = ? AND projectId = ?",
                       ("~", project_id))
        board_row = cursor.fetchone()

        if not board_row:
            import uuid
            board_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO board (id, title, projectId)
                VALUES (?, ?, ?)
            """, (board_id, "~", project_id))
            conn.commit()
        else:
            board_id = board_row[0]

        cursor.execute("SELECT id FROM column WHERE title = ? AND boardId = ?",
                       ("~", board_id))
        col_row = cursor.fetchone()

        if not col_row:
            import uuid
            column_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO column (id, title, boardId, color)
                VALUES (?, ?, ?, 0)
            """, (column_id, "~", board_id))
            conn.commit()
        else:
            column_id = col_row[0]

    return column_id


def get_default_inbox_column():
    column_id = find_column_by_path("~/~/~")
    if column_id:
        return column_id
    return ensure_inbox_exists()


def get_inbox_tasks_count():
    """Возвращает количество незавершённых задач во входящих."""
    column_id = find_column_by_path("~/~/~")
    if not column_id:
        return 0

    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM task
            WHERE columnId = ? AND completed = 0 AND archived = 0
        """, (column_id,))
        count = cursor.fetchone()[0]
    return count


def get_inbox_tasks():
    """Возвращает все незавершённые задачи из входящих."""
    column_id = find_column_by_path("~/~/~")
    if not column_id:
        return []

    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, completed, deadline, priority FROM task
            WHERE columnId = ? AND archived = 0
            ORDER BY completed, timestamp DESC
        """, (column_id,))
        rows = cursor.fetchall()

    return [{
        'id': r[0],
        'title': r[1],
        'completed': r[2],
        'deadline': r[3],
        'priority': r[4] or 'D'
    } for r in rows]


# === OVERDUE TASKS ===

def get_overdue_tasks():
    """Возвращает задачи с просроченным дедлайном (не выполненные, не архивированные)."""
    from datetime import date, datetime
    today = date.today()

    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, deadline, priority, columnId FROM task
            WHERE deadline IS NOT NULL AND deadline != ''
              AND completed = 0 AND archived = 0
        """)
        rows = cursor.fetchall()

    overdue = []
    for row in rows:
        deadline_str = row[2]
        try:
            date_part = deadline_str.split(' ')[0]
            task_date = datetime.strptime(date_part, '%d.%m.%Y').date()
            if task_date < today:
                overdue.append({
                    'id': row[0],
                    'title': row[1],
                    'deadline': deadline_str,
                    'priority': row[3],
                    'column_id': row[4]
                })
        except (ValueError, AttributeError):
            continue

    overdue.sort(key=lambda t: t.get('priority', 'D'))
    return overdue


def search_tasks(query):
    """Поиск задач по названию и описанию."""
    search_pattern = f'%{query}%'
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, completed, archived, deadline, priority, description, columnId
            FROM task
            WHERE (title LIKE ? OR description LIKE ?)
              AND archived = 0
            ORDER BY completed ASC, timestamp DESC
            LIMIT 20
        """, (search_pattern, search_pattern))
        rows = cursor.fetchall()

    return [{
        'id': r[0], 'title': r[1], 'completed': r[2], 'archived': r[3],
        'deadline': r[4], 'priority': r[5], 'description': r[6], 'column_id': r[7]
    } for r in rows]


def export_tasks_json():
    """Экспортирует все задачи, проекты, доски, колонки в JSON."""
    from datetime import datetime
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT id, title, timestamp, users FROM projects")
        projects = [{'id': r[0], 'title': r[1], 'timestamp': r[2], 'users': r[3]} for r in cursor.fetchall()]

        cursor.execute("SELECT id, title, projectId FROM board")
        boards = [{'id': r[0], 'title': r[1], 'projectId': r[2]} for r in cursor.fetchall()]

        cursor.execute("SELECT id, title, color, boardId FROM column")
        columns = [{'id': r[0], 'title': r[1], 'color': r[2], 'boardId': r[3]} for r in cursor.fetchall()]

        cursor.execute("""
            SELECT id, title, timestamp, columnId, archived, completed, deadline, priority, description
            FROM task
        """)
        tasks = [{
            'id': r[0], 'title': r[1], 'timestamp': r[2], 'columnId': r[3],
            'archived': r[4], 'completed': r[5], 'deadline': r[6],
            'priority': r[7], 'description': r[8]
        } for r in cursor.fetchall()]

    return json.dumps({
        'projects': projects,
        'boards': boards,
        'columns': columns,
        'tasks': tasks,
        'exported_at': datetime.now().isoformat()
    }, ensure_ascii=False, indent=2)


def get_productivity_stats():
    """Возвращает статистику продуктивности за последние 7 и 30 дней."""
    from datetime import date, timedelta

    today = date.today()

    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM task WHERE archived = 0")
        total_active = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM task WHERE archived = 0 AND completed = 1")
        total_completed = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM task WHERE archived = 0 AND completed = 0")
        total_pending = cursor.fetchone()[0]

        dates_7 = [(today - timedelta(days=i)).isoformat() for i in range(7)]
        placeholders = ','.join('?' * len(dates_7))
        cursor.execute(f"""
            SELECT COALESCE(SUM(completed), 0), COALESCE(SUM(total), 0)
            FROM routine_stats WHERE date IN ({placeholders})
        """, dates_7)
        row = cursor.fetchone()
        routine_completed_7d = row[0]
        routine_total_7d = row[1]

        dates_30 = [(today - timedelta(days=i)).isoformat() for i in range(30)]
        placeholders = ','.join('?' * len(dates_30))
        cursor.execute(f"""
            SELECT COALESCE(SUM(completed), 0), COALESCE(SUM(total), 0)
            FROM routine_stats WHERE date IN ({placeholders})
        """, dates_30)
        row = cursor.fetchone()
        routine_completed_30d = row[0]
        routine_total_30d = row[1]

    return {
        'total_active': total_active,
        'total_completed': total_completed,
        'total_pending': total_pending,
        'routine_7d': {'completed': routine_completed_7d, 'total': routine_total_7d},
        'routine_30d': {'completed': routine_completed_30d, 'total': routine_total_30d},
    }
