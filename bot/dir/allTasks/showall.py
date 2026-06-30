"""Handlers для showall-экранов (список всех задач на выбранном уровне)."""

from datetime import date
from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils, sanitize_input, MAX_LABEL_LENGTH
from config.calendarUtils import CalendarKeyboard
from config.macroParser import MacroParser
from dir.taskUtils import add_task, update_task_title, update_task_deadline, toggle_task, delete_task
from texts.textsLoader import get_header
from dir.allTasks.helpers import (
    _is_nav_button, _t, _help, _get_template, _get_help_template, _render_template,
    _get_rules, _get_move_texts, _default_task_title,
    get_optimal_row_size, chunk_list, filter_service_column,
    format_task_title, get_all_tasks_flat, get_all_columns_flat,
)
import db


def handle_show_all(state, cursor):
    level = state.props.get('show_all_level', 'all')
    curr_text = state.currText

    if curr_text == '⊕':
        state.props['tasks_mode'] = 'showall_add_select'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '✎':
        state.props['tasks_mode'] = 'showall_edit_select'
        state.currText = ''
        state.botLogic.tcd()
        return None

    blocks = [get_header('tasks', 'all_tasks')]
    tasks_list = get_all_tasks_flat(cursor, level, state)

    current_path = None
    col_lines = []
    for t in tasks_list:
        if t['path'] != current_path:
            if col_lines:
                blocks.append('\n'.join(col_lines))
                blocks.append('')
            current_path = t['path']
            col_lines = [f"▸ {t['path']}"]
        mark = '✓' if t['completed'] else '✗'
        col_lines.append(f"  {mark} {t['title']}")
    if col_lines:
        blocks.append('\n'.join(col_lines))

    if len(blocks) == 1:
        blocks.append(get_header('tasks', 'no_tasks'))
        keys = [['⊕']]
    else:
        keys = [['⊕', '✎']]
    KeyboardUtils.genkeys(state, keys)
    return '\n'.join(FormatUtils.format(blocks))


def handle_showall_add_select(state, cursor):
    level = state.props.get('show_all_level', 'all')
    curr_text = state.currText
    columns = get_all_columns_flat(cursor, level, state)

    for col in columns:
        if curr_text == col['path']:
            column_id = col['id']
            task_id = add_task(_default_task_title(), column_id)
            state.props['tasks_mode'] = 'showall_task_detail'
            state.props['detail_task_id'] = task_id
            state.props['detail_task_column_id'] = column_id
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = [col['path'] for col in columns]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([
        _t('add_task'),
        _t('select_column')
    ]))


def handle_showall_edit_select(state, cursor):
    level = state.props.get('show_all_level', 'all')
    curr_text = state.currText
    tasks_list = get_all_tasks_flat(cursor, level, state)
    state.props['showall_tasks_list'] = tasks_list

    if curr_text.isdigit():
        idx = int(curr_text)
        if 0 <= idx < len(tasks_list):
            t = tasks_list[idx]
            state.props['tasks_mode'] = 'showall_task_detail'
            state.props['detail_task_id'] = t['id']
            state.props['detail_task_column_id'] = t['column_id']
            state.currText = ''
            state.botLogic.tcd()
            return None

    if curr_text.startswith('✎') and len(curr_text) > 1 and curr_text[1:].isdigit():
        idx = int(curr_text[1:])
        if 0 <= idx < len(tasks_list):
            t = tasks_list[idx]
            state.props['tasks_mode'] = 'showall_task_detail'
            state.props['detail_task_id'] = t['id']
            state.props['detail_task_column_id'] = t['column_id']
            state.currText = ''
            state.botLogic.tcd()
            return None

    if curr_text.startswith('✓ ') or curr_text.startswith('✗ '):
        clicked_title = curr_text[2:]
        for t in tasks_list:
            if t['title'] == clicked_title:
                state.props['tasks_mode'] = 'showall_task_detail'
                state.props['detail_task_id'] = t['id']
                state.props['detail_task_column_id'] = t['column_id']
                state.currText = ''
                state.botLogic.tcd()
                return None

    if curr_text.startswith('✎ '):
        title_to_edit = curr_text[2:]
        for t in tasks_list:
            if t['title'] == title_to_edit:
                state.props['tasks_mode'] = 'showall_task_detail'
                state.props['detail_task_id'] = t['id']
                state.props['detail_task_column_id'] = t['column_id']
                state.currText = ''
                state.botLogic.tcd()
                return None

    if not tasks_list:
        state.props['tasks_mode'] = 'show_all'
        state.currText = ''
        state.botLogic.tcd()
        return None

    n = len(tasks_list)

    if n > 20:
        task_lines = []
        for i, t in enumerate(tasks_list):
            mark = '✓' if t['completed'] else '✗'
            task_lines.append(f'[{i}] {mark} {t["title"]}')

        keys = chunk_list([str(i) for i in range(n)], 8)
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([
            _t('edit_task'),
            _t('number_toggle'),
            '\n'.join(task_lines)
        ]))
    elif n > 10:
        task_lines = []
        for i, t in enumerate(tasks_list):
            mark = '✓' if t['completed'] else '✗'
            task_lines.append(f'[{i}] {mark} {t["title"]}')

        row_size = get_optimal_row_size(n)
        keys = chunk_list([str(i) for i in range(n)], row_size)
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([
            _t('edit_task'),
            _t('number_toggle'),
            '\n'.join(task_lines)
        ]))
    else:
        keys = []
        for t in tasks_list:
            mark = '✓' if t['completed'] else '✗'
            keys.append(f'{mark} {t["title"]}')
        for t in tasks_list:
            keys.append(f'✎ {t["title"]}')
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([
            _t('edit_task'),
            _t('click_toggle'),
            _t('click_edit')
        ]))


def handle_showall_task_detail(state, cursor):
    curr_text = state.currText
    task_id = state.props.get('detail_task_id')

    cursor.execute("SELECT id, title, completed, deadline, priority, description FROM task WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    if not row:
        state.props['tasks_mode'] = 'show_all'
        state.currText = ''
        state.botLogic.tcd()
        return None

    task_title = row[1]
    task_completed = row[2]
    task_deadline = row[3]
    task_priority = row[4] or 'D'
    task_description = row[5]

    if curr_text == '✓' or curr_text == '✗':
        toggle_task(task_id)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '⊟':
        delete_task(task_id)
        state.props['tasks_mode'] = 'show_all'
        state.props.pop('detail_task_id', None)
        state.props.pop('detail_task_column_id', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '◷':
        state.props['tasks_mode'] = 'showall_task_detail_deadline'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '⚑':
        state.props['tasks_mode'] = 'showall_task_priority'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '⊡':
        state.props['tasks_mode'] = 'showall_task_labels'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '↻':
        state.props['tasks_mode'] = 'showall_task_recurring'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '?':
        state.props['tasks_mode'] = 'showall_task_help'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '→':
        state.props['tasks_mode'] = 'showall_task_move'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text and curr_text not in ['✓', '✗', '✎', '⊟', '◷', '⚑', '⊡', '↻', '?', '→'] and not _is_nav_button(curr_text):
        parsed = MacroParser.parse(curr_text)
        if parsed['title']:
            update_task_title(task_id, parsed['title'])
        if parsed['priority']:
            db.update_task_priority(task_id, parsed['priority'])
        if parsed['deadline']:
            update_task_deadline(task_id, parsed['deadline'])
        if parsed['description']:
            db.update_task_description(task_id, parsed['description'])
        for label_name in parsed['labels']:
            label = db.get_label_by_name(label_name)
            if not label:
                label_id = db.create_label(label_name)
            else:
                label_id = label['id']
            db.add_task_label(task_id, label_id)
        state.currText = ''
        state.botLogic.tcd()
        return None

    status_mark = '✓' if task_completed else '✗'
    action_mark = '✗' if task_completed else '✓'

    title_fmt = format_task_title(task_title, task_priority, task_completed)
    lines = [_t('task_title'), f'{status_mark} {title_fmt}']
    if task_deadline:
        lines.append(_t('deadline_label', deadline=task_deadline))
    lines.append(f'⚑ {task_priority}')
    labels = db.get_task_labels(task_id)
    if labels:
        labels_str = ', '.join([l['name'] for l in labels])
        lines.append(_t('labels_label', labels=labels_str))
    recurring = db.get_recurring_rule(task_id)
    if recurring:
        lines.append(f'↻ {recurring["rule_type"]}')
    if task_description:
        lines.append(f'▸ {task_description}')

    keys = [[action_mark, '◷', '⚑', '⊡', '↻'], ['?', '→', '⊟']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(lines))


def handle_showall_task_move(state, cursor):
    task_id = state.props.get('detail_task_id')
    move_step = state.props.get('move_step', 'project')
    curr_text = state.currText

    if move_step == 'project':
        projects = db.getAllProjects(cursor)

        for proj in projects:
            if curr_text == proj[1]:
                state.props['move_project'] = proj
                state.props['move_step'] = 'board'
                state.currText = ''
                state.botLogic.tcd()
                return None

        keys = [proj[1] for proj in projects]
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        move_texts = _get_move_texts()
        return '\n'.join(FormatUtils.format([move_texts.get('title', '→ Move'), move_texts.get('select_project', 'Select project:')]))

    if move_step == 'board':
        proj = state.props.get('move_project')
        boards = db.getAllBoards(cursor, proj[0])

        for board in boards:
            if curr_text == board[1]:
                state.props['move_board'] = board
                state.props['move_step'] = 'target_column'
                state.currText = ''
                state.botLogic.tcd()
                return None

        move_texts = _get_move_texts()
        keys = [board[1] for board in boards]
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([move_texts.get('title', '→ Move'), move_texts.get('project', 'Project: {name}').format(name=proj[1]), move_texts.get('select_board', 'Select board:')]))

    if move_step == 'target_column':
        board = state.props.get('move_board')
        columns = filter_service_column(db.getAllColumns(cursor, board[0]))

        for col in columns:
            if curr_text == col[1]:
                db.move_task_to_column(task_id, col[0])
                state.props['tasks_mode'] = 'showall_task_detail'
                state.props['detail_task_column_id'] = col[0]
                state.props.pop('move_step', None)
                state.props.pop('move_project', None)
                state.props.pop('move_board', None)
                state.currText = ''
                state.botLogic.tcd()
                return None

        move_texts = _get_move_texts()
        keys = [col[1] for col in columns]
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([move_texts.get('title', '→ Move'), move_texts.get('board', 'Board: {name}').format(name=board[1]), move_texts.get('select_column', 'Select column:')]))


def handle_showall_task_recurring(state, cursor):
    task_id = state.props.get('detail_task_id')
    curr_text = state.currText
    rules = _get_rules()

    if curr_text == rules.get('daily', 'ежедневно'):
        db.set_recurring_rule(task_id, 'daily')
        db.move_task_to_column(task_id, db.SERVICE_COLUMN_ID)
        state.props['tasks_mode'] = 'showall_task_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('weekly', 'еженедельно'):
        db.set_recurring_rule(task_id, 'weekly')
        db.move_task_to_column(task_id, db.SERVICE_COLUMN_ID)
        state.props['tasks_mode'] = 'showall_task_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('monthly', 'ежемесячно'):
        db.set_recurring_rule(task_id, 'monthly')
        db.move_task_to_column(task_id, db.SERVICE_COLUMN_ID)
        state.props['tasks_mode'] = 'showall_task_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('remove', 'убрать'):
        db.remove_recurring_rule(task_id)
        state.props['tasks_mode'] = 'showall_task_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [rules.get('daily', 'ежедневно'), rules.get('weekly', 'еженедельно'), rules.get('monthly', 'ежемесячно'), rules.get('remove', 'убрать')]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([get_header('recurring', 'title'), get_header('recurring', 'select_rule')]))


def handle_showall_task_help(state, cursor):
    keys = []
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    blocks = _render_template(_get_help_template('main'),
        title=_help('title'),
        intro=_help('intro'),
        priority=_help('priority'),
        deadline_date=_help('deadline_date'),
        deadline_time=_help('deadline_time'),
        label=_help('label'),
        complete=_help('complete'),
        description=_help('description'),
        example_title=_help('example_title'),
        example=_help('example')
    )
    return '\n'.join(FormatUtils.format(blocks))


def handle_showall_task_priority(state, cursor):
    curr_text = state.currText
    task_id = state.props.get('detail_task_id')

    if curr_text in ['A', 'B', 'C', 'D']:
        db.update_task_priority(task_id, curr_text)
        state.props['tasks_mode'] = 'showall_task_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [['A', 'B', 'C', 'D']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([get_header('priority', 'title')]))


def handle_showall_task_labels(state, cursor):
    curr_text = state.currText
    task_id = state.props.get('detail_task_id')
    all_labels = db.get_all_labels()
    task_labels = db.get_task_labels(task_id)
    task_label_ids = [l['id'] for l in task_labels]

    if curr_text == '⊕':
        state.props['tasks_mode'] = 'showall_task_labels_add'
        state.currText = ''
        state.botLogic.tcd()
        return None

    for label in all_labels:
        mark = '●' if label['id'] in task_label_ids else '○'
        if curr_text == f"{mark} {label['name']}":
            if label['id'] in task_label_ids:
                db.remove_task_label(task_id, label['id'])
            else:
                db.add_task_label(task_id, label['id'])
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = []
    for label in all_labels:
        mark = '●' if label['id'] in task_label_ids else '○'
        keys.append(f"{mark} {label['name']}")
    keys.append(['⊕'])
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([_t('select_labels')]))


def handle_showall_task_labels_add(state, cursor):
    curr_text = state.currText
    task_id = state.props.get('detail_task_id')

    if curr_text and not _is_nav_button(curr_text):
        curr_text = sanitize_input(curr_text, MAX_LABEL_LENGTH)
        if not curr_text:
            state.currText = ''
            state.botLogic.tcd()
            return None
        label_id = db.create_label(curr_text)
        if label_id:
            db.add_task_label(task_id, label_id)
        state.props['tasks_mode'] = 'showall_task_labels'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    new_label = get_header('tasks', 'new_label')
    new_label_title = new_label.get('title', 'Новая метка:') if isinstance(new_label, dict) else 'Новая метка:'
    new_label_enter = new_label.get('enter', 'Напиши название:') if isinstance(new_label, dict) else 'Напиши название:'
    return '\n'.join(FormatUtils.format([new_label_title, new_label_enter]))


def handle_showall_task_detail_deadline(state, cursor):
    curr_text = state.currText
    task_id = state.props.get('detail_task_id')
    cal_mode = state.props.get('cal_mode', 'days')

    cal_year = state.props.get('cal_year')
    cal_month = state.props.get('cal_month')
    if cal_year is None:
        today = date.today()
        cal_year = today.year
        cal_month = today.month

    if curr_text == '✗':
        update_task_deadline(task_id, None)
        state.props['tasks_mode'] = 'showall_task_detail'
        state.props.pop('cal_year', None)
        state.props.pop('cal_month', None)
        state.props.pop('cal_mode', None)
        state.props.pop('selected_date', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if cal_mode == 'time':
        selected_date = state.props.get('selected_date')
        parsed_time = CalendarKeyboard.parse_time(curr_text)
        if parsed_time is not None:
            if parsed_time:
                deadline = f'{selected_date} {parsed_time}'
            else:
                deadline = selected_date
            update_task_deadline(task_id, deadline)
            state.props['tasks_mode'] = 'showall_task_detail'
            state.props.pop('cal_year', None)
            state.props.pop('cal_month', None)
            state.props.pop('cal_mode', None)
            state.props.pop('selected_date', None)
            state.currText = ''
            state.botLogic.tcd()
            return None

        keys = CalendarKeyboard.get_time_keyboard()
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([f'{selected_date}', get_header('deadline', 'select_time')]))

    if cal_mode == 'months':
        new_year = CalendarKeyboard.parse_year_nav(curr_text, cal_year)
        if new_year:
            state.props['cal_year'] = new_year
            state.currText = ''
            state.botLogic.tcd()
            return None

        selected_month = CalendarKeyboard.parse_month_select(curr_text)
        if selected_month:
            state.props['cal_month'] = selected_month
            state.props['cal_mode'] = 'days'
            state.currText = ''
            state.botLogic.tcd()
            return None

        keys = CalendarKeyboard.get_months_keyboard(cal_year)
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format([get_header('deadline', 'select_month')]))

    if curr_text == '◂':
        new_month = cal_month - 1
        new_year = cal_year
        if new_month < 1:
            new_month = 12
            new_year -= 1
        state.props['cal_year'] = new_year
        state.props['cal_month'] = new_month
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '▸':
        new_month = cal_month + 1
        new_year = cal_year
        if new_month > 12:
            new_month = 1
            new_year += 1
        state.props['cal_year'] = new_year
        state.props['cal_month'] = new_month
        state.currText = ''
        state.botLogic.tcd()
        return None

    month_header = CalendarKeyboard.get_header(cal_year, cal_month)
    if curr_text == month_header:
        state.props['cal_mode'] = 'months'
        state.currText = ''
        state.botLogic.tcd()
        return None

    parsed_date = CalendarKeyboard.parse_date(curr_text, cal_year, cal_month)
    if parsed_date:
        state.props['selected_date'] = parsed_date
        state.props['cal_mode'] = 'time'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys, cal_year, cal_month = CalendarKeyboard.get_keyboard(cal_year, cal_month)
    state.props['cal_year'] = cal_year
    state.props['cal_month'] = cal_month
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([
        _t('select_date')
    ]))


def handle_showall_edit_input(state, cursor):
    curr_text = state.currText
    if curr_text and curr_text not in ['⊕', '✎', '⊟'] and not _is_nav_button(curr_text):
        task_id = state.props.get('edit_task_id')
        if task_id:
            update_task_title(task_id, curr_text)
        state.props['tasks_mode'] = 'show_all'
        state.props.pop('edit_task_id', None)
        state.props.pop('edit_task_title', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    old_title = state.props.get('edit_task_title', '')
    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format([
        _t('edit_task'),
        _t('current_title', title=old_title),
        _t('enter_new_title')
    ]))


SHOWALL_HANDLERS = {
    'show_all': handle_show_all,
    'showall_add_select': handle_showall_add_select,
    'showall_edit_select': handle_showall_edit_select,
    'showall_task_detail': handle_showall_task_detail,
    'showall_task_move': handle_showall_task_move,
    'showall_task_recurring': handle_showall_task_recurring,
    'showall_task_help': handle_showall_task_help,
    'showall_task_priority': handle_showall_task_priority,
    'showall_task_labels': handle_showall_task_labels,
    'showall_task_labels_add': handle_showall_task_labels_add,
    'showall_task_detail_deadline': handle_showall_task_detail_deadline,
    'showall_edit_input': handle_showall_edit_input,
}
