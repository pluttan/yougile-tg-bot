import sys
import os
import pytest
import tempfile
import sqlite3

# Добавляем bot/ в PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Создаёт временную SQLite БД и подменяет database_path."""
    db_file = str(tmp_path / "test.db")

    import db.connection as conn_mod
    monkeypatch.setattr(conn_mod, 'database_path', db_file)

    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    from db.tables import create_tables
    create_tables(cursor)
    conn.commit()

    cursor.execute("PRAGMA table_info(task)")
    columns = [col[1] for col in cursor.fetchall()]
    if 'deadline' not in columns:
        cursor.execute("ALTER TABLE task ADD COLUMN deadline TEXT")
    if 'priority' not in columns:
        cursor.execute("ALTER TABLE task ADD COLUMN priority TEXT DEFAULT 'D'")
    if 'description' not in columns:
        cursor.execute("ALTER TABLE task ADD COLUMN description TEXT")

    from db.labels import create_labels_tables
    create_labels_tables()

    conn.commit()
    conn.close()

    return db_file
