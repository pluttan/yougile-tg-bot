from db.connection import database_path, get_conn, log


# === Кэширование Telegram file_id ===

def create_file_cache_table():
    """Создаёт таблицу для кэширования file_id."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS file_cache (
                file_path TEXT PRIMARY KEY,
                file_id TEXT NOT NULL,
                md5_hash TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def migrate_file_cache_md5():
    """Добавляет колонку md5_hash если её нет."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(file_cache)")
        columns = [col[1] for col in cursor.fetchall()]
        if columns and 'md5_hash' not in columns:
            cursor.execute("ALTER TABLE file_cache ADD COLUMN md5_hash TEXT")
            conn.commit()


create_file_cache_table()
migrate_file_cache_md5()


def _calculate_md5(file_path):
    """Вычисляет MD5 хэш файла."""
    import hashlib
    try:
        with open(file_path, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()
    except Exception as e:
        log.warning(f"Cannot calculate MD5 for {file_path}: {e}")
        return None


def get_cached_file_id(file_path):
    """Возвращает закэшированный file_id для файла, если MD5 совпадает."""
    current_md5 = _calculate_md5(file_path)
    if not current_md5:
        return None

    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT file_id, md5_hash FROM file_cache WHERE file_path = ?", (file_path,))
        row = cursor.fetchone()

        if row:
            cached_file_id, cached_md5 = row
            # Проверяем совпадение MD5
            if cached_md5 == current_md5:
                return cached_file_id
            # MD5 не совпадает - файл изменился
            log.debug(f"[Cache] File changed: {file_path}, invalidating cache")
        return None


def cache_file_id(file_path, file_id):
    """Сохраняет file_id для файла вместе с MD5 хэшем."""
    md5_hash = _calculate_md5(file_path)
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO file_cache (file_path, file_id, md5_hash, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (file_path, file_id, md5_hash))
        conn.commit()


def cleanup_file_cache(max_age_days=30):
    """Удаляет записи из file_cache старше max_age_days дней."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM file_cache WHERE updated_at < datetime('now', ?)",
            (f'-{max_age_days} days',)
        )
        deleted = cursor.rowcount
        conn.commit()
    if deleted > 0:
        log.info(f"[Cache] Очищено {deleted} устаревших записей из file_cache")


cleanup_file_cache()
