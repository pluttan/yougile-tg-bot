import sqlite3
import json
import logging
import os
import threading
from contextlib import contextmanager

log = logging.getLogger('db')

database_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'bot.db')

_local = threading.local()


def get_connection():
    """Возвращает per-thread SQLite соединение с WAL mode."""
    if not hasattr(_local, 'connection') or _local.connection is None:
        conn = sqlite3.connect(database_path, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        _local.connection = conn
    return _local.connection


def close_connection():
    """Закрывает соединение текущего потока."""
    if hasattr(_local, 'connection') and _local.connection is not None:
        _local.connection.close()
        _local.connection = None


@contextmanager
def get_conn():
    """Context manager для одноразового SQLite соединения с гарантированным закрытием."""
    conn = sqlite3.connect(database_path, timeout=10)
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        yield conn
    finally:
        conn.close()


def _enable_wal():
    """Включает WAL mode для базы (вызывается один раз при старте)."""
    conn = sqlite3.connect(database_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.close()


_enable_wal()
