from fastapi import FastAPI, HTTPException, Query, Depends, Header
from pydantic import BaseModel, Field
from typing import Optional, List
from contextlib import contextmanager
import sqlite3
import uuid
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

app = FastAPI(title="Tasks API", version="1.0.0")

_API_KEY = os.getenv("BACKEND_API_KEY", "")


def verify_api_key(x_api_key: str = Header(default="")):
    if _API_KEY and x_api_key != _API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/health")
def health():
    return {"status": "ok"}


DATABASE_PATH = os.path.join(os.path.dirname(__file__), '..', 'bot', 'bot.db')


@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    columnId: str
    description: Optional[str] = Field(None, max_length=5000)
    completed: Optional[bool] = False
    archived: Optional[bool] = False


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    columnId: Optional[str] = None
    description: Optional[str] = Field(None, max_length=5000)
    completed: Optional[bool] = None
    archived: Optional[bool] = None


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class BoardCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    projectId: str


class ColumnCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    boardId: str
    color: Optional[int] = 0


# === TASKS ===

@app.get("/api-v2/tasks")
def get_tasks(
    columnId: Optional[str] = None,
    limit: int = Query(default=50, le=1000),
    offset: int = Query(default=0, ge=0, le=100000),
    includeDeleted: bool = False
):
    with get_db() as conn:
        cursor = conn.cursor()

        query = "SELECT * FROM task WHERE 1=1"
        params = []

        if columnId:
            query += " AND columnId = ?"
            params.append(columnId)

        if not includeDeleted:
            query += " AND archived = 0"

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()

    content = []
    for row in rows:
        content.append({
            "id": row["id"],
            "title": row["title"],
            "columnId": row["columnId"],
            "completed": bool(row["completed"]),
            "archived": bool(row["archived"]),
            "timestamp": row["timestamp"]
        })

    return {"content": content}


@app.get("/api-v2/tasks/{task_id}")
def get_task(task_id: str):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM task WHERE id = ?", (task_id,))
        row = cursor.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "id": row["id"],
        "title": row["title"],
        "columnId": row["columnId"],
        "completed": bool(row["completed"]),
        "archived": bool(row["archived"]),
        "timestamp": row["timestamp"]
    }


@app.post("/api-v2/tasks", dependencies=[Depends(verify_api_key)])
def create_task(task: TaskCreate):
    task_id = str(uuid.uuid4())
    timestamp = int(datetime.now().timestamp() * 1000)

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO task (id, title, columnId, completed, archived, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (task_id, task.title, task.columnId, int(task.completed), int(task.archived), timestamp))
        conn.commit()

    return {"id": task_id, "title": task.title}


@app.put("/api-v2/tasks/{task_id}", dependencies=[Depends(verify_api_key)])
def update_task(task_id: str, task: TaskUpdate):
    with get_db() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM task WHERE id = ?", (task_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Task not found")

        updates = []
        params = []

        if task.title is not None:
            updates.append("title = ?")
            params.append(task.title)
        if task.columnId is not None:
            updates.append("columnId = ?")
            params.append(task.columnId)
        if task.completed is not None:
            updates.append("completed = ?")
            params.append(int(task.completed))
        if task.archived is not None:
            updates.append("archived = ?")
            params.append(int(task.archived))

        if updates:
            query = f"UPDATE task SET {', '.join(updates)} WHERE id = ?"
            params.append(task_id)
            cursor.execute(query, params)
            conn.commit()

    return {"id": task_id, "updated": True}


@app.delete("/api-v2/tasks/{task_id}", dependencies=[Depends(verify_api_key)])
def delete_task(task_id: str):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE task SET archived = 1 WHERE id = ?", (task_id,))
        conn.commit()
    return {"id": task_id, "deleted": True}


# === PROJECTS ===

@app.get("/api-v2/projects")
def get_projects(limit: int = 50, offset: int = Query(default=0, ge=0)):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM projects LIMIT ? OFFSET ?", (limit, offset))
        rows = cursor.fetchall()

    return {"content": [{"id": row["id"], "title": row["title"], "timestamp": row["timestamp"]} for row in rows]}


@app.post("/api-v2/projects", dependencies=[Depends(verify_api_key)])
def create_project(project: ProjectCreate):
    project_id = str(uuid.uuid4())
    timestamp = int(datetime.now().timestamp() * 1000)

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO projects (id, title, timestamp) VALUES (?, ?, ?)",
                       (project_id, project.title, timestamp))
        conn.commit()

    return {"id": project_id, "title": project.title}


# === BOARDS ===

@app.get("/api-v2/boards")
def get_boards(projectId: Optional[str] = None, limit: int = 50, offset: int = Query(default=0, ge=0)):
    with get_db() as conn:
        cursor = conn.cursor()

        if projectId:
            cursor.execute("SELECT * FROM board WHERE projectId = ? LIMIT ? OFFSET ?", (projectId, limit, offset))
        else:
            cursor.execute("SELECT * FROM board LIMIT ? OFFSET ?", (limit, offset))

        rows = cursor.fetchall()

    return {"content": [{"id": row["id"], "title": row["title"], "projectId": row["projectId"]} for row in rows]}


@app.post("/api-v2/boards", dependencies=[Depends(verify_api_key)])
def create_board(board: BoardCreate):
    board_id = str(uuid.uuid4())

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO board (id, title, projectId) VALUES (?, ?, ?)",
                       (board_id, board.title, board.projectId))
        conn.commit()

    return {"id": board_id, "title": board.title}


# === COLUMNS ===

@app.get("/api-v2/columns")
def get_columns(boardId: Optional[str] = None, limit: int = 50, offset: int = Query(default=0, ge=0)):
    with get_db() as conn:
        cursor = conn.cursor()

        if boardId:
            cursor.execute("SELECT * FROM column WHERE boardId = ? LIMIT ? OFFSET ?", (boardId, limit, offset))
        else:
            cursor.execute("SELECT * FROM column LIMIT ? OFFSET ?", (limit, offset))

        rows = cursor.fetchall()

    return {"content": [{"id": row["id"], "title": row["title"], "boardId": row["boardId"], "color": row["color"]} for row in rows]}


@app.post("/api-v2/columns", dependencies=[Depends(verify_api_key)])
def create_column(column: ColumnCreate):
    column_id = str(uuid.uuid4())

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO column (id, title, boardId, color) VALUES (?, ?, ?, ?)",
                       (column_id, column.title, column.boardId, column.color))
        conn.commit()

    return {"id": column_id, "title": column.title}


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("BACKEND_HOST", "127.0.0.1")
    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
