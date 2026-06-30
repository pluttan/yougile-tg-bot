"""Tool functions exposed to the AI layer (Gemini auto function-calling).

All functions:
- take simple types (str/int)
- return str (human-readable result the model reads and paraphrases)
- look up tasks/columns by *title* (case-insensitive substring), since the
  chat user doesn't know UUIDs

Gemini parses the docstring and type hints to build the tool schema,
so docstrings here are load-bearing — keep them clear and in the style
you want the model to imitate back to the user.
"""

from datetime import date, timedelta
from dir.taskUtils import add_task, toggle_task as _toggle, delete_task as _delete
import db


# ───────────── helpers ─────────────

def _find_column(name_query: str) -> dict | None:
    name_query = (name_query or '').strip().lower()
    if not name_query:
        return None
    for c in db.get_routine_columns():
        if name_query in c['title'].lower():
            return c
    return None


def _find_task(title_query: str) -> dict | None:
    title_query = (title_query or '').strip().lower()
    if not title_query:
        return None
    for t in db.get_all_recurring_tasks():
        if title_query in t['title'].lower():
            return t
    return None


def _rule_label(rule_type: str, rule_value: str | None) -> str:
    mapping = {
        'daily': 'ежедневно',
        'weekly': 'еженедельно',
        'monthly': 'ежемесячно',
    }
    if rule_type == 'weekdays' and rule_value:
        names = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']
        idxs = [int(d) for d in rule_value.split(',') if d.strip().isdigit()]
        return ', '.join(names[i] for i in idxs if 0 <= i < 7)
    if rule_type == 'interval' and rule_value:
        return f'каждые {rule_value} дн.'
    return mapping.get(rule_type, rule_type)


# ───────────── tools ─────────────

def list_routine_columns() -> str:
    """Вернуть список всех колонок рутины с количеством задач в каждой.

    Returns:
        str: человекочитаемый список колонок и их прогресса (выполнено/всего).
    """
    cols = db.get_routine_columns()
    if not cols:
        return 'колонок в рутине пока нет'
    lines = []
    for c in cols:
        s = db.get_routine_column_stats(c['id'])
        lines.append(f"- {c['title']}: {s['completed']}/{s['total']}")
    return '\n'.join(lines)


def list_routine_tasks(column: str = '') -> str:
    """Вернуть ВСЕ задачи рутины с маркерами ✓ (выполнено) и ✗ (нет).

    Зови когда Андрей спрашивает:
      - «что в рутине», «покажи задачи», «какие задачи»
      - «что в <колонке>» — передай её название в column
    Если спрашивает «что осталось» или «что не выполнено» — используй
    отдельный tool list_pending_routine_tasks, он сразу фильтрует pending.

    Args:
        column: название колонки (частичное совпадение). Пусто = все колонки.

    Returns:
        str: список вида "✓/✗ название [правило, prio=A]" по каждой задаче.
        Для pending фильтруй ✗ руками или зови list_pending_routine_tasks.
    """
    if column.strip():
        col = _find_column(column)
        if not col:
            return f'колонка "{column}" не найдена'
        tasks = db.get_routine_tasks_by_column(col['id'])
        header = f"задачи в «{col['title']}»:"
    else:
        tasks = db.get_all_recurring_tasks()
        header = 'все задачи рутины:'

    if not tasks:
        return header + '\n(пусто)'

    lines = [header]
    for t in tasks:
        mark = '✓' if t['completed'] else '✗'
        rule = _rule_label(t.get('rule_type'), t.get('rule_value'))
        prio = t.get('priority', 'D')
        lines.append(f"- {mark} {t['title']} [{rule}, prio={prio}]")
    return '\n'.join(lines)


def add_routine_task(
    title: str,
    column: str,
    rule: str = 'daily',
    rule_value: str = '',
    priority: str = 'D',
) -> str:
    """Добавить новую задачу в рутину.

    Args:
        title: текст задачи, например "выпить воды".
        column: название целевой колонки (частичное совпадение ок).
        rule: правило повторения: "daily", "weekly", "monthly", "weekdays", "interval".
        rule_value: для "weekdays" — индексы дней через запятую, где 0=пн..6=вс (например "0,2,4" = пн/ср/пт). Для "interval" — число дней (например "3"). Для daily/weekly/monthly — пусто.
        priority: приоритет "A" (высокий) .. "D" (низкий). По умолчанию "D".

    Returns:
        str: подтверждение с деталями созданной задачи.
    """
    col = _find_column(column)
    if not col:
        return f'колонка "{column}" не найдена. создай её сначала или используй существующую.'

    task_id = add_task(title, col['id'])
    db.set_recurring_rule(task_id, rule, rule_value or None)
    if priority and priority.upper() in ('A', 'B', 'C', 'D'):
        db.update_task_priority(task_id, priority.upper())

    rule_txt = _rule_label(rule, rule_value or None)
    return f'создала "{title}" в «{col["title"]}», правило: {rule_txt}, приоритет: {priority.upper()}'


def toggle_task(task_title: str) -> str:
    """Переключить статус задачи (выполнено ↔ не выполнено).

    Args:
        task_title: название задачи (частичное совпадение).

    Returns:
        str: что получилось.
    """
    t = _find_task(task_title)
    if not t:
        return f'задача "{task_title}" не найдена'
    _toggle(t['id'])
    # re-fetch after toggle
    t2 = _find_task(task_title)
    status = 'выполнено' if t2 and t2['completed'] else 'не выполнено'
    return f'переключила "{t["title"]}" → {status}'


def delete_task(task_title: str) -> str:
    """Удалить задачу из рутины полностью.

    Args:
        task_title: название задачи (частичное совпадение).

    Returns:
        str: подтверждение удаления.
    """
    t = _find_task(task_title)
    if not t:
        return f'задача "{task_title}" не найдена'
    _delete(t['id'])
    db.remove_recurring_rule(t['id'])
    return f'удалила "{t["title"]}"'


def set_task_rule(task_title: str, rule: str, rule_value: str = '') -> str:
    """Сменить правило повторения задачи.

    Args:
        task_title: название задачи (частичное совпадение).
        rule: "daily", "weekly", "monthly", "weekdays", "interval".
        rule_value: для weekdays — индексы через запятую (0=пн..6=вс), для interval — число дней, иначе пусто.

    Returns:
        str: подтверждение.
    """
    t = _find_task(task_title)
    if not t:
        return f'задача "{task_title}" не найдена'
    db.set_recurring_rule(t['id'], rule, rule_value or None)
    return f'поменяла правило "{t["title"]}" → {_rule_label(rule, rule_value or None)}'


def get_routine_stats(days: int = 7) -> str:
    """Вернуть статистику выполнения рутины за последние N дней.

    Args:
        days: сколько дней назад считать (по умолчанию 7).

    Returns:
        str: по дням — сколько выполнено из скольких, плюс общий процент.
    """
    if days < 1:
        days = 7
    today = date.today()
    dates = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days)]
    stats = db.get_routine_stats_for_dates(dates)
    by_date = {s['date']: s for s in stats} if stats else {}

    lines = [f'статистика за последние {days} дн.:']
    total_done = 0
    total_all = 0
    for d in reversed(dates):  # oldest first
        s = by_date.get(d)
        if s:
            total_done += s['completed']
            total_all += s['total']
            lines.append(f"- {d}: {s['completed']}/{s['total']}")
        else:
            lines.append(f"- {d}: (нет данных)")
    if total_all:
        pct = round(100 * total_done / total_all, 1)
        lines.append(f'итого: {total_done}/{total_all} ({pct}%)')
    return '\n'.join(lines)


# ───────────── registry ─────────────

def list_pending_routine_tasks(column: str = '') -> str:
    """Вернуть только НЕвыполненные (pending) задачи рутины, сгруппированные по колонкам.

    Зови когда Андрей спрашивает:
      - «что осталось», «что не сделал», «что недоделано»
      - «что сделать», «какие задачи висят»
      - просит детализацию после общего «что в рутине»

    Args:
        column: если указать — только из этой колонки. Частичное совпадение ок.

    Returns:
        str: группы по колонкам с pending-задачами. Если всё выполнено — так и скажет.
    """
    if column.strip():
        col = _find_column(column)
        if not col:
            return f'колонка "{column}" не найдена'
        columns = [col]
    else:
        columns = db.get_routine_columns()

    if not columns:
        return 'колонок в рутине нет'

    lines = []
    total_pending = 0
    for c in columns:
        col_tasks = db.get_routine_tasks_by_column(c['id'])
        pending = [t for t in col_tasks if not t['completed']]
        if not pending:
            continue
        lines.append(f"▸ {c['title']} ({len(pending)} осталось):")
        for t in pending:
            rule = _rule_label(t.get('rule_type'), t.get('rule_value'))
            prio = t.get('priority', 'D')
            lines.append(f"  ✗ {t['title']} [{rule}, prio={prio}]")
        total_pending += len(pending)

    if not lines:
        return 'всё выполнено, ничего не осталось ^-^'

    lines.insert(0, f'осталось {total_pending}:')
    return '\n'.join(lines)


ALL_TOOLS = [
    list_routine_columns,
    list_routine_tasks,
    list_pending_routine_tasks,
    add_routine_task,
    toggle_task,
    delete_task,
    set_task_rule,
    get_routine_stats,
]


# ───────────── дополнительные tools (колонки + inbox + поиск) ─────────────

def add_routine_column(title: str) -> str:
    """Создать новую колонку в рутине (например "утро", "вечер", "работа").

    Args:
        title: название колонки.

    Returns:
        str: подтверждение создания или сообщение что такая уже есть.
    """
    title = (title or '').strip()
    if not title:
        return 'пустое название — нечего создавать'
    existing = _find_column(title)
    if existing and existing['title'].lower() == title.lower():
        return f'колонка «{title}» уже существует'
    db.add_routine_column(title)
    return f'создала колонку «{title}»'


def rename_routine_column(old_title: str, new_title: str) -> str:
    """Переименовать колонку рутины.

    Args:
        old_title: текущее название (частичное совпадение).
        new_title: новое название.

    Returns:
        str: подтверждение.
    """
    col = _find_column(old_title)
    if not col:
        return f'колонка «{old_title}» не найдена'
    new_title = (new_title or '').strip()
    if not new_title:
        return 'новое название пустое, отменила'
    db.update_routine_column_title(col['id'], new_title)
    return f'переименовала «{col["title"]}» → «{new_title}»'


def delete_routine_column(column_title: str) -> str:
    """Удалить колонку рутины вместе со всеми её задачами.

    Args:
        column_title: название колонки (частичное совпадение).

    Returns:
        str: подтверждение или ошибка.
    """
    col = _find_column(column_title)
    if not col:
        return f'колонка «{column_title}» не найдена'
    tasks = db.get_routine_tasks_by_column(col['id'])
    db.delete_routine_column(col['id'])
    n = len(tasks)
    if n:
        return f'удалила колонку «{col["title"]}» вместе с {n} задач(ами)'
    return f'удалила колонку «{col["title"]}» (была пустой)'


def create_inbox_task(title: str, priority: str = 'D', deadline: str = '') -> str:
    """Создать задачу во входящих (inbox) — не в рутине.

    Для разовых задач без повторения: купить, позвонить, починить и т.п.
    Если нужна повторяющаяся задача — используй add_routine_task.

    Args:
        title: текст задачи.
        priority: "A" (высокий) .. "D" (низкий). По умолчанию "D".
        deadline: дедлайн в формате "дд.мм.гггг" или пусто.

    Returns:
        str: подтверждение.
    """
    title = (title or '').strip()
    if not title:
        return 'пустой заголовок, нечего создавать'
    column_id = db.get_default_inbox_column()
    if not column_id:
        return 'inbox не настроен, не смогла создать задачу'
    task_id = add_task(title, column_id)
    if priority.upper() in ('A', 'B', 'C', 'D'):
        db.update_task_priority(task_id, priority.upper())
    if deadline.strip():
        from dir.taskUtils import update_task_deadline
        update_task_deadline(task_id, deadline.strip())
    extras = []
    if priority.upper() != 'D':
        extras.append(f'prio={priority.upper()}')
    if deadline.strip():
        extras.append(f'◷{deadline.strip()}')
    tail = f' [{", ".join(extras)}]' if extras else ''
    return f'добавила во входящие: «{title}»{tail}'


def search_tasks(query: str) -> str:
    """Поиск задач по всему проекту (не только рутина) по тексту заголовка.

    Args:
        query: текст для поиска.

    Returns:
        str: список найденных задач (до 10), с указанием колонки.
    """
    query = (query or '').strip()
    if not query:
        return 'пустой запрос'
    results = db.search_tasks(query)
    if not results:
        return f'по запросу "{query}" ничего не нашла'
    lines = [f'нашла {len(results)} по "{query}":']
    for t in results[:10]:
        mark = '✓' if t['completed'] else '✗'
        prio = t.get('priority', 'D')
        lines.append(f"- {mark} {t['title']} [prio={prio}]")
    if len(results) > 10:
        lines.append(f'...и ещё {len(results) - 10}')
    return '\n'.join(lines)


ALL_TOOLS = ALL_TOOLS + [
    add_routine_column,
    rename_routine_column,
    delete_routine_column,
    create_inbox_task,
    search_tasks,
]


# ───────────── tool для самоотчёта: токены + лимиты ─────────────

def get_ai_usage(days: int = 1) -> str:
    """Вернуть сводку о расходе AI-токенов за последние N дней + лимиты Gemini free tier.

    Используй когда Андрей спрашивает "сколько ты потратила токенов", "как у нас с лимитами",
    "сколько запросов осталось на сегодня".

    Args:
        days: за сколько дней агрегировать (1 = сегодня, 7 = неделя и т.д.).

    Returns:
        str: запросы, токены (промт/ответ/thinking/tool_use/кеш), плюс процент от суточного лимита.
    """
    if days < 1:
        days = 1

    from db import ai as _ai_db
    from config.ai_limits import get_limits
    import os

    stats = _ai_db.get_usage_stats(days=days)
    model = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')
    limits = get_limits(model)

    lines = [f'расход за последние {days} дн. (модель {model}):']
    lines.append(f'- запросов всего: {stats["requests"]}')
    lines.append(f'- запросов сегодня: {stats["requests_today"]}')
    lines.append(f'- токенов всего: {stats["total_tokens"]}')
    lines.append(f'  • промт: {stats["prompt_tokens"]}')
    lines.append(f'  • ответ: {stats["candidates_tokens"]}')
    if stats['thoughts_tokens']:
        lines.append(f'  • thinking: {stats["thoughts_tokens"]}')
    if stats['tool_use_tokens']:
        lines.append(f'  • tool_use prompt: {stats["tool_use_tokens"]}')
    if stats['cached_tokens']:
        lines.append(f'  • из кеша: {stats["cached_tokens"]}')

    if limits:
        rpd_pct = round(100 * stats['requests_today'] / limits['rpd'], 1) if limits['rpd'] else 0
        lines.append('')
        lines.append(f'free tier лимиты {model}:')
        lines.append(f'- {limits["rpm"]} RPM, {limits["tpm"]} TPM, {limits["rpd"]} RPD')
        lines.append(f'- сегодня использовано {stats["requests_today"]}/{limits["rpd"]} RPD ({rpd_pct}%)')
    else:
        lines.append('')
        lines.append(f'лимиты для {model} не известны — проверь Google AI Studio')
    return '\n'.join(lines)


ALL_TOOLS = ALL_TOOLS + [get_ai_usage]
