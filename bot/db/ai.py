"""Persistent chat history + summary for the AI (Gemini) layer.

Stores raw (role, content) tuples. The Gemini adapter in `config/ai.py`
converts them to SDK-native Content objects.

Compaction strategy: when the count of non-summarized messages exceeds
`COMPACT_THRESHOLD`, ask the model to summarize the oldest `COMPACT_BATCH`
messages into `ai_summary.summary`, then mark those rows `in_summary=1`.
The live history sent to the model is always: current summary (if any) +
all rows with `in_summary=0`.
"""

from db.connection import get_conn
from datetime import datetime, timedelta


COMPACT_THRESHOLD = 40   # trigger compaction when > N live messages
COMPACT_BATCH = 20       # how many oldest messages to fold into summary


def create_ai_tables():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ai_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                ts TEXT NOT NULL,
                in_summary INTEGER NOT NULL DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_ai_messages_chat
            ON ai_messages(chat_id, in_summary, id)
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ai_summary (
                chat_id INTEGER PRIMARY KEY,
                summary TEXT NOT NULL,
                last_covered_id INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ai_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                chat_id INTEGER NOT NULL,
                model TEXT NOT NULL,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                candidates_tokens INTEGER NOT NULL DEFAULT 0,
                thoughts_tokens INTEGER NOT NULL DEFAULT 0,
                cached_tokens INTEGER NOT NULL DEFAULT 0,
                tool_use_tokens INTEGER NOT NULL DEFAULT 0,
                total_tokens INTEGER NOT NULL DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_ai_usage_ts
            ON ai_usage(ts)
        """)
        conn.commit()


def save_message(chat_id: int, role: str, content: str) -> int:
    """Role is 'user' or 'model' (Gemini convention)."""
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO ai_messages (chat_id, role, content, ts)
            VALUES (?, ?, ?, ?)
        """, (chat_id, role, content, datetime.now().isoformat()))
        conn.commit()
        return cur.lastrowid


def get_live_history(chat_id: int) -> list[dict]:
    """Returns non-summarized messages in chronological order.
    Each dict: {id, role, content, ts}.
    """
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, role, content, ts FROM ai_messages
            WHERE chat_id = ? AND in_summary = 0
            ORDER BY id ASC
        """, (chat_id,))
        rows = cur.fetchall()
    return [{'id': r[0], 'role': r[1], 'content': r[2], 'ts': r[3]} for r in rows]


def get_summary(chat_id: int) -> str | None:
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT summary FROM ai_summary WHERE chat_id = ?", (chat_id,))
        row = cur.fetchone()
    return row[0] if row else None


def count_live_messages(chat_id: int) -> int:
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT COUNT(*) FROM ai_messages
            WHERE chat_id = ? AND in_summary = 0
        """, (chat_id,))
        return cur.fetchone()[0]


def needs_compaction(chat_id: int) -> bool:
    return count_live_messages(chat_id) > COMPACT_THRESHOLD


def get_oldest_live_batch(chat_id: int, limit: int = COMPACT_BATCH) -> list[dict]:
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, role, content FROM ai_messages
            WHERE chat_id = ? AND in_summary = 0
            ORDER BY id ASC LIMIT ?
        """, (chat_id, limit))
        rows = cur.fetchall()
    return [{'id': r[0], 'role': r[1], 'content': r[2]} for r in rows]


def apply_compaction(chat_id: int, summary_text: str, last_covered_id: int):
    """Upsert summary, mark covered messages as in_summary=1."""
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT OR REPLACE INTO ai_summary (chat_id, summary, last_covered_id, updated_at)
            VALUES (?, ?, ?, ?)
        """, (chat_id, summary_text, last_covered_id, datetime.now().isoformat()))
        cur.execute("""
            UPDATE ai_messages SET in_summary = 1
            WHERE chat_id = ? AND id <= ? AND in_summary = 0
        """, (chat_id, last_covered_id))
        conn.commit()


def reset(chat_id: int):
    """Delete all AI history for a chat — for `/reset`-style commands.

    Note: does NOT touch `ai_usage` — you want to keep billing history
    even after wiping the conversation.
    """
    create_ai_tables()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM ai_messages WHERE chat_id = ?", (chat_id,))
        cur.execute("DELETE FROM ai_summary WHERE chat_id = ?", (chat_id,))
        conn.commit()


def record_usage(chat_id: int, model: str, usage) -> None:
    """Persist a single Gemini call's token usage.

    `usage` is the SDK's UsageMetadata object (or dict-like). Missing
    fields default to 0 — older SDKs / simple responses don't populate
    every field.
    """
    create_ai_tables()

    def _get(obj, name):
        if obj is None:
            return 0
        val = getattr(obj, name, None)
        if val is None and isinstance(obj, dict):
            val = obj.get(name)
        return int(val) if val else 0

    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO ai_usage
              (ts, chat_id, model,
               prompt_tokens, candidates_tokens, thoughts_tokens,
               cached_tokens, tool_use_tokens, total_tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            chat_id,
            model,
            _get(usage, 'prompt_token_count'),
            _get(usage, 'candidates_token_count'),
            _get(usage, 'thoughts_token_count'),
            _get(usage, 'cached_content_token_count'),
            _get(usage, 'tool_use_prompt_token_count'),
            _get(usage, 'total_token_count'),
        ))
        conn.commit()


def get_usage_stats(days: int = 1) -> dict:
    """Aggregate usage across the last N days.

    Returns:
        {
            'days': days,
            'requests': int,
            'prompt_tokens': int, 'candidates_tokens': int,
            'thoughts_tokens': int, 'cached_tokens': int,
            'tool_use_tokens': int, 'total_tokens': int,
            'requests_today': int,
        }
    """
    create_ai_tables()
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    today_cutoff = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT
              COUNT(*),
              COALESCE(SUM(prompt_tokens), 0),
              COALESCE(SUM(candidates_tokens), 0),
              COALESCE(SUM(thoughts_tokens), 0),
              COALESCE(SUM(cached_tokens), 0),
              COALESCE(SUM(tool_use_tokens), 0),
              COALESCE(SUM(total_tokens), 0)
            FROM ai_usage WHERE ts >= ?
        """, (cutoff,))
        row = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM ai_usage WHERE ts >= ?", (today_cutoff,))
        today = cur.fetchone()[0]
    return {
        'days': days,
        'requests': row[0],
        'prompt_tokens': row[1],
        'candidates_tokens': row[2],
        'thoughts_tokens': row[3],
        'cached_tokens': row[4],
        'tool_use_tokens': row[5],
        'total_tokens': row[6],
        'requests_today': today,
    }
