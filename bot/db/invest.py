from db.connection import database_path, get_conn


# === Система инвестиций ===

def create_invest_tables():
    """Создаёт таблицы для системы инвестиций."""
    with get_conn() as conn:
        cursor = conn.cursor()

        # Настройки инвестиций
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS invest_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        # История изменений баланса
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS invest_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                reason TEXT NOT NULL,
                balance_after REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


create_invest_tables()


# Значения по умолчанию
INVEST_DEFAULT_SETTINGS = {
    'routine_penalty': 50,      # Штраф за невыполненную рутинную задачу
    'planned_penalty': 100,     # Штраф за невыполненную запланированную задачу
    'debt': 0,                  # Текущий долг (положительное = должен)
    'last_update_date': None    # Дата последнего обновления
}


def get_invest_setting(key):
    """Получает значение настройки инвестиций."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM invest_settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        if row:
            return row[0]
        return str(INVEST_DEFAULT_SETTINGS.get(key, ''))


def set_invest_setting(key, value):
    """Устанавливает значение настройки инвестиций."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO invest_settings (key, value) VALUES (?, ?)
        """, (key, str(value)))
        conn.commit()


def get_invest_debt():
    """Возвращает текущий долг."""
    val = get_invest_setting('debt')
    try:
        return float(val) if val else 0.0
    except ValueError:
        return 0.0


def set_invest_debt(amount):
    """Устанавливает долг."""
    set_invest_setting('debt', amount)


def get_invest_last_update_date():
    """Возвращает дату последнего обновления."""
    val = get_invest_setting('last_update_date')
    return val if val else None


def set_invest_last_update_date(date_str):
    """Устанавливает дату последнего обновления."""
    set_invest_setting('last_update_date', date_str)


def add_invest_history(date_str, amount, reason, balance_after):
    """Добавляет запись в историю изменений баланса."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO invest_history (date, amount, reason, balance_after)
            VALUES (?, ?, ?, ?)
        """, (date_str, amount, reason, balance_after))
        conn.commit()


def get_invest_history(limit=30):
    """Возвращает последние записи истории."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, date, amount, reason, balance_after, created_at
            FROM invest_history
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()
        return [{
            'id': r[0],
            'date': r[1],
            'amount': r[2],
            'reason': r[3],
            'balance_after': r[4],
            'created_at': r[5]
        } for r in rows]


def calculate_today_penalties():
    """Рассчитывает штрафы за сегодня (для превью)."""
    from datetime import date
    from db.recurring import get_all_recurring_tasks
    from db.reminders import get_today_tasks

    routine_penalty = float(get_invest_setting('routine_penalty') or INVEST_DEFAULT_SETTINGS['routine_penalty'])
    planned_penalty = float(get_invest_setting('planned_penalty') or INVEST_DEFAULT_SETTINGS['planned_penalty'])

    # Невыполненные рутинные задачи
    routine_tasks = get_all_recurring_tasks()
    uncompleted_routine = sum(1 for t in routine_tasks if not t['completed'])
    routine_total = uncompleted_routine * routine_penalty

    # Невыполненные задачи с дедлайном на сегодня
    today_tasks = get_today_tasks()
    # Исключаем рутинные задачи (у них есть recurring rule)
    routine_ids = {t['id'] for t in routine_tasks}
    planned_uncompleted = sum(1 for t in today_tasks if not t['completed'] and t['id'] not in routine_ids)
    planned_total = planned_uncompleted * planned_penalty

    total_penalties = routine_total + planned_total

    return {
        'routine_count': uncompleted_routine,
        'routine_penalty': routine_penalty,
        'routine_total': routine_total,
        'planned_count': planned_uncompleted,
        'planned_penalty': planned_penalty,
        'planned_total': planned_total,
        'total_penalties': total_penalties
    }


def apply_daily_invest_update():
    """Применяет ежедневное обновление долга (добавляет штрафы)."""
    from datetime import date

    today_str = date.today().isoformat()
    last_update = get_invest_last_update_date()

    if last_update == today_str:
        return None  # Уже обновлено сегодня

    penalties = calculate_today_penalties()
    current_debt = get_invest_debt()
    new_debt = current_debt + penalties['total_penalties']

    # Сохраняем изменения
    set_invest_debt(new_debt)
    set_invest_last_update_date(today_str)

    # Добавляем в историю
    reason_parts = []
    if penalties['routine_total'] > 0:
        reason_parts.append(f"рутина: {penalties['routine_count']} x {penalties['routine_penalty']:.0f}")
    if penalties['planned_total'] > 0:
        reason_parts.append(f"план: {penalties['planned_count']} x {penalties['planned_penalty']:.0f}")

    if penalties['total_penalties'] > 0:
        reason = ', '.join(reason_parts) if reason_parts else 'штрафы'
        add_invest_history(today_str, penalties['total_penalties'], reason, new_debt)

    return {
        'old_debt': current_debt,
        'new_debt': new_debt,
        'added': penalties['total_penalties'],
        'penalties': penalties
    }


def pay_invest_debt(amount, reason="погашение"):
    """Погашает часть долга."""
    from datetime import date

    current = get_invest_debt()
    new_debt = max(0, current - amount)  # Долг не может быть отрицательным

    set_invest_debt(new_debt)
    add_invest_history(date.today().isoformat(), -amount, reason, new_debt)

    return new_debt
