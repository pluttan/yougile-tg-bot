from datetime import date, datetime, timedelta
from config.formatUtils import validate_name
from config.macroParser import MacroParser
from texts.textsLoader import get_header
from dir._common import is_nav_button as _is_nav_button, render_blocks as _render_template  # noqa: F401 — re-exported
import db


def _t(key, **kwargs):
    return get_header('tasks', key, **kwargs)


def _help(key, **kwargs):
    return get_header('help', key, **kwargs)


def _get_template(name):
    templates = get_header('tasks', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _get_help_template(name):
    templates = get_header('help', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _get_rules():
    rules = get_header('routine', 'rules')
    if isinstance(rules, dict):
        return rules
    return {
        'daily': 'ежедневно',
        'weekly': 'еженедельно',
        'monthly': 'ежемесячно',
        'weekdays': 'по дням',
        'remove': 'убрать'
    }


def _get_filters():
    filters = get_header('tasks', 'filters')
    if isinstance(filters, dict):
        return filters
    return {'3d': '3д', 'week': 'нед', 'month': 'мес', 'year': 'год', 'all': 'все'}


def _get_filter_labels():
    labels = get_header('tasks', 'filter_labels')
    if isinstance(labels, dict):
        return labels
    return {'3d': '3 дня', 'week': 'неделя', 'month': 'месяц', 'year': 'год'}


def _get_move_texts():
    move = get_header('tasks', 'move')
    if isinstance(move, dict):
        return move
    return {
        'title': '→ Переместить',
        'select_column': 'Выбери колонку:',
        'select_project': 'Выбери проект:',
        'select_board': 'Выбери доску:',
        'project': 'Проект: {name}',
        'board': 'Доска: {name}'
    }


def _default_task_title():
    title = get_header('common', 'default_task_title')
    if isinstance(title, str):
        return title
    return 'новая задача'


def get_optimal_row_size(n):
    if n <= 8:
        return n
    for size in range(8, 1, -1):
        if n % size == 0:
            return size
    for size in range(8, 1, -1):
        if n % size <= 2:
            return size
    return 4


def chunk_list(lst, size):
    return [lst[i:i + size] for i in range(0, len(lst), size)]


def filter_service_column(columns):
    return [c for c in columns if c[0] != db.SERVICE_COLUMN_ID]


def _is_valid_name(name):
    """Returns (cleaned_name, error) or (None, error)."""
    return validate_name(name)


def parse_deadline_date(deadline_str):
    if not deadline_str:
        return None
    try:
        if ' ' in deadline_str:
            return datetime.strptime(deadline_str.split()[0], '%d.%m.%Y').date()
        return datetime.strptime(deadline_str, '%d.%m.%Y').date()
    except Exception:
        return None


def format_task_title(title, priority, completed):
    if completed:
        return title
    return MacroParser.format_priority(title, priority)


def task_sort_key(t):
    return (t['completed'], MacroParser.priority_sort_key(t.get('priority', 'D')), t['title'])


def get_board_tasks(cursor, board_id, deadline_filter=None, hide_completed=False):
    columns = filter_service_column(db.getAllColumns(cursor, board_id))
    tasks_list = []

    today = date.today()
    filter_end = None
    if deadline_filter == '3d':
        filter_end = today + timedelta(days=3)
    elif deadline_filter == 'week':
        filter_end = today + timedelta(days=7)
    elif deadline_filter == 'month':
        filter_end = today + timedelta(days=30)
    elif deadline_filter == 'year':
        filter_end = today + timedelta(days=365)

    for coln in columns:
        tasks = db.getAllTasks(cursor, coln[0])
        for task in tasks:
            task_deadline = None
            task_priority = 'D'
            if len(task) > 9 and task[9]:
                task_deadline = task[9]
            if len(task) > 10 and task[10]:
                task_priority = task[10]

            deadline_date = parse_deadline_date(task_deadline)

            if filter_end and deadline_date:
                if deadline_date > filter_end:
                    continue
            elif filter_end and not deadline_date:
                continue

            if hide_completed and task[5]:
                continue

            tasks_list.append({
                'id': task[0],
                'title': task[1],
                'completed': task[5],
                'deadline': task_deadline,
                'priority': task_priority,
                'column_id': coln[0],
                'column_name': coln[1]
            })

    tasks_list.sort(key=task_sort_key)
    return tasks_list


def get_all_tasks_flat(cursor, level, state):
    tasks_list = []

    if level == 'all':
        projects = db.getAllProjects(cursor)
        for proj in projects:
            boards = db.getAllBoards(cursor, proj[0])
            for bord in boards:
                columns = filter_service_column(db.getAllColumns(cursor, bord[0]))
                for coln in columns:
                    tasks = db.getAllTasks(cursor, coln[0])
                    for task in tasks:
                        tasks_list.append({
                            'id': task[0],
                            'title': task[1],
                            'completed': task[5],
                            'column_id': coln[0],
                            'path': f'{proj[1]} / {bord[1]} / {coln[1]}'
                        })

    elif level == 'project':
        proj = state.props.get('selected_project')
        if proj:
            boards = db.getAllBoards(cursor, proj[0])
            for bord in boards:
                columns = filter_service_column(db.getAllColumns(cursor, bord[0]))
                for coln in columns:
                    tasks = db.getAllTasks(cursor, coln[0])
                    for task in tasks:
                        tasks_list.append({
                            'id': task[0],
                            'title': task[1],
                            'completed': task[5],
                            'column_id': coln[0],
                            'path': f'{bord[1]} / {coln[1]}'
                        })

    elif level == 'board':
        bord = state.props.get('selected_board')
        if bord:
            columns = filter_service_column(db.getAllColumns(cursor, bord[0]))
            for coln in columns:
                tasks = db.getAllTasks(cursor, coln[0])
                for task in tasks:
                    tasks_list.append({
                        'id': task[0],
                        'title': task[1],
                        'completed': task[5],
                        'column_id': coln[0],
                        'path': coln[1]
                    })

    return tasks_list


def get_all_columns_flat(cursor, level, state):
    columns_list = []

    if level == 'all':
        projects = db.getAllProjects(cursor)
        for proj in projects:
            boards = db.getAllBoards(cursor, proj[0])
            for bord in boards:
                columns = filter_service_column(db.getAllColumns(cursor, bord[0]))
                for coln in columns:
                    columns_list.append({
                        'id': coln[0],
                        'title': coln[1],
                        'path': f'{proj[1]} / {bord[1]} / {coln[1]}'
                    })

    elif level == 'project':
        proj = state.props.get('selected_project')
        if proj:
            boards = db.getAllBoards(cursor, proj[0])
            for bord in boards:
                columns = filter_service_column(db.getAllColumns(cursor, bord[0]))
                for coln in columns:
                    columns_list.append({
                        'id': coln[0],
                        'title': coln[1],
                        'path': f'{bord[1]} / {coln[1]}'
                    })

    elif level == 'board':
        bord = state.props.get('selected_board')
        if bord:
            columns = filter_service_column(db.getAllColumns(cursor, bord[0]))
            for coln in columns:
                columns_list.append({
                    'id': coln[0],
                    'title': coln[1],
                    'path': coln[1]
                })

    return columns_list
