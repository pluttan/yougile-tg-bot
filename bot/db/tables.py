import json
from db.connection import database_path, get_conn, log


def create_tables(cursor):
    try:
        cursor.execute(f"""
            CREATE TABLE projects (
                id UUID PRIMARY KEY,
                title VARCHAR(255),
                timestamp BIGINT,
                users JSONB
            );
        """)
        cursor.execute(f"""
            CREATE TABLE board (
                id UUID PRIMARY KEY,
                title VARCHAR(255),
                projectId UUID,
                stickers JSONB,
                FOREIGN KEY (projectId) REFERENCES projects(id)
            );
        """)
        cursor.execute(f"""
            CREATE TABLE column (
                id UUID PRIMARY KEY,
                title VARCHAR(255),
                color INTEGER,
                boardId UUID,
                FOREIGN KEY (boardId) REFERENCES board(id)
            );
        """)
        cursor.execute(f"""
            CREATE TABLE task (
                id UUID PRIMARY KEY,
                title VARCHAR(255),
                timestamp BIGINT,
                columnId UUID,
                archived BOOLEAN NOT NULL DEFAULT FALSE,
                completed BOOLEAN NOT NULL DEFAULT FALSE,
                subtasks UUID[],
                createdBy UUID,
                checklists JSONB,
                FOREIGN KEY (columnId) REFERENCES column(id)
            );
        """)
        log.info("Таблицы успешно созданы.")
    except Exception as e:
        log.error(f"Ошибка при создании таблицы: {e}")


def _update_record(cursor, table_name, data, id_field='id'):
    sql = f"SELECT {id_field} FROM {table_name} WHERE {id_field} = ?"
    cursor.execute(sql, (data.get(id_field),))
    if cursor.fetchone():
        update_sql = f"UPDATE {table_name} SET "
        update_values = []

        for key, value in data.items():
            if key != id_field and value is not None:
                if isinstance(value, dict) or isinstance(value, list):
                    update_sql += f"{key} = ?, "
                    update_values.append(json.dumps(value))
                elif isinstance(value, bool):
                    update_sql += f"{key} = ?, "
                    update_values.append(int(value))
                else:
                    update_sql += f"{key} = ?, "
                    update_values.append(value)

        if update_values:
            update_sql = update_sql.rstrip(', ') + f" WHERE {id_field} = ?"
            update_values.append(data.get(id_field))
            cursor.execute(update_sql, update_values)
            return True
    return False


def upsert_project(cursor, data):
    if not _update_record(cursor, 'projects', data):
        sql = """
            INSERT OR REPLACE INTO projects (id, title, timestamp, users)
            VALUES (?, ?, ?, ?)
        """
        values = (
            data.get('id'),
            data.get('title'),
            data.get('timestamp'),
            json.dumps(data.get('users')) if data.get('users') else None
        )
        cursor.execute(sql, values)


def upsert_board(cursor, data):
    if not _update_record(cursor, 'board', data):
        sql = """
            INSERT OR REPLACE INTO board (id, title, projectId, stickers)
            VALUES (?, ?, ?, ?)
        """
        values = (
            data.get('id'),
            data.get('title'),
            data.get('projectId'),
            json.dumps(data.get('stickers')) if data.get('stickers') else None
        )
        cursor.execute(sql, values)


def upsert_column(cursor, data):
    if not _update_record(cursor, 'column', data):
        sql = """
          INSERT OR REPLACE INTO column (id, title, color, boardId)
          VALUES (?, ?, ?, ?)
        """
        values = (
            data.get('id'),
            data.get('title'),
            data.get('color'),
            data.get('boardId')
        )
        cursor.execute(sql, values)


def upsert_task(cursor, data):
    if not _update_record(cursor, 'task', data):
        sql = """
            INSERT OR REPLACE INTO task (id, title, timestamp, columnId, archived, completed, subtasks, createdBy, checklists)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        values = (
            data.get('id'),
            data.get('title'),
            data.get('timestamp'),
            data.get('columnId'),
            int(data.get('archived', False)),
            int(data.get('completed', False)),
            json.dumps(data.get('subtasks')) if data.get('subtasks') else None,
            data.get('createdBy'),
            json.dumps(data.get('checklists')) if data.get(
                'checklists') else None
        )
        cursor.execute(sql, values)


def download(cursor):
    pass


def checkupdate():
    pass

def getAllProjects(cursor):
    cursor.execute("SELECT * FROM projects")
    rows = cursor.fetchall()
    return rows

def getAllBoards(cursor, projectId):
    cursor.execute(f"SELECT * FROM board WHERE projectId=?", (projectId,))
    rows = cursor.fetchall()
    return rows

def getAllColumns(cursor, boardId):
    cursor.execute(f"SELECT * FROM column WHERE boardId=?", (boardId,))
    rows = cursor.fetchall()
    return rows

def getAllTasks(cursor, columnId):
    cursor.execute(f"SELECT * FROM task WHERE columnId=?", (columnId,))
    rows = cursor.fetchall()
    return rows

frst = False
if frst:
    with get_conn() as conn:
        cursor = conn.cursor()
        create_tables(cursor)
        download(cursor)
        conn.commit()


def migrate_task_deadline():
    """Добавляет колонку deadline в таблицу task если её нет."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(task)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'deadline' not in columns:
            cursor.execute("ALTER TABLE task ADD COLUMN deadline TEXT")
            conn.commit()


def migrate_task_priority_description():
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(task)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'priority' not in columns:
            cursor.execute("ALTER TABLE task ADD COLUMN priority TEXT DEFAULT 'D'")
        if 'description' not in columns:
            cursor.execute("ALTER TABLE task ADD COLUMN description TEXT")
        conn.commit()


# Автоматически запускаем миграцию при импорте
migrate_task_deadline()
migrate_task_priority_description()
