"""Inbox handlers: inbox list + task detail + meta editors (deadline/priority/labels/move)."""

from datetime import date, timedelta
from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils, sanitize_input, MAX_LABEL_LENGTH
from config.macroParser import MacroParser
from dir.taskUtils import add_task, update_task_deadline, toggle_task, delete_task
from dir.allTasks.helpers import format_task_title
from dir.main.helpers import _is_nav_button
import db


def handle_inbox(state, curr_text):
    inbox_tasks = db.get_inbox_tasks()

    for i, t in enumerate(inbox_tasks):
        mark = '✓' if t['completed'] else '✗'
        btn = f'{mark} {t["title"]}'
        if curr_text == btn:
            state.props['inbox_task_id'] = t['id']
            state.props['main_mode'] = 'inbox_detail'
            state.currText = ''
            state.botLogic.tcd()
            return None

    if curr_text and not _is_nav_button(curr_text):
        parsed = MacroParser.parse(curr_text)

        column_id = None
        if parsed['path']:
            column_id = db.find_column_by_path(parsed['path'])
        if not column_id:
            column_id = db.get_default_inbox_column()

        if column_id:
            title = parsed['title'] or curr_text
            task_id = add_task(title, column_id)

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

            state.props['inbox_task_id'] = task_id
            state.props['main_mode'] = 'inbox_detail'
            state.currText = ''
            state.botLogic.tcd()
            return None

    header = ['📥 Входящие']
    if not inbox_tasks:
        header.append('Нет задач')
    else:
        for t in inbox_tasks:
            mark = '✓' if t['completed'] else '✗'
            dl = f' ◷{t["deadline"]}' if t['deadline'] else ''
            header.append(f'{mark} {t["title"]}{dl}')

    keys = []
    for t in inbox_tasks:
        mark = '✓' if t['completed'] else '✗'
        keys.append(f'{mark} {t["title"]}')

    KeyboardUtils.genkeys(state, keys, home=True, previous=False)
    return '\n'.join(FormatUtils.format(header))


def handle_inbox_detail(state, curr_text):
    task_id = state.props.get('inbox_task_id')

    with db.get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, completed, deadline, priority, description FROM task WHERE id = ?", (task_id,))
        row = cursor.fetchone()

        if not row:
            state.props['main_mode'] = 'inbox'
            state.currText = ''
            state.botLogic.tcd()
            return None

        task_title, task_completed, task_deadline, task_priority, task_description = row[1], row[2], row[3], row[4] or 'D', row[5]

        if curr_text == '✓' or curr_text == '✗':
            toggle_task(task_id)
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == '⊟':
            delete_task(task_id)
            state.props['main_mode'] = 'inbox'
            state.props.pop('inbox_task_id', None)
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == '◷':
            state.props['main_mode'] = 'inbox_deadline'
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == '⚑':
            state.props['main_mode'] = 'inbox_priority'
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == '⊡':
            state.props['main_mode'] = 'inbox_labels'
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == '→':
            state.props['main_mode'] = 'inbox_move'
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text and curr_text not in ['✓', '✗', '⊟', '◷', '⚑', '⊡', '→'] and not _is_nav_button(curr_text):
            parsed = MacroParser.parse(curr_text)

            column_id = None
            if parsed['path']:
                column_id = db.find_column_by_path(parsed['path'])
            if not column_id:
                column_id = db.get_default_inbox_column()

            if column_id:
                title = parsed['title'] or curr_text
                new_task_id = add_task(title, column_id)

                if parsed['priority']:
                    db.update_task_priority(new_task_id, parsed['priority'])
                if parsed['deadline']:
                    update_task_deadline(new_task_id, parsed['deadline'])
                if parsed['description']:
                    db.update_task_description(new_task_id, parsed['description'])
                for label_name in parsed['labels']:
                    label = db.get_label_by_name(label_name)
                    if not label:
                        label_id = db.create_label(label_name)
                    else:
                        label_id = label['id']
                    db.add_task_label(new_task_id, label_id)

                state.props['inbox_task_id'] = new_task_id
                state.currText = ''
                state.botLogic.tcd()
                return None

    status_mark = '✓' if task_completed else '✗'
    action_mark = '✗' if task_completed else '✓'
    title_fmt = format_task_title(task_title, task_priority, task_completed)

    lines = ['📥 Задача', f'{status_mark} {title_fmt}']
    if task_deadline:
        lines.append(f'◷ {task_deadline}')
    lines.append(f'⚑ {task_priority}')
    labels = db.get_task_labels(task_id)
    if labels:
        labels_str = ', '.join([l['name'] for l in labels])
        lines.append(f'⊡ {labels_str}')
    if task_description:
        lines.append(f'▸ {task_description}')

    keys = [[action_mark, '◷', '⚑', '⊡'], ['→', '⊟']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(lines))


def handle_inbox_deadline(state, curr_text):
    task_id = state.props.get('inbox_task_id')

    if curr_text and not _is_nav_button(curr_text):
        today = date.today()
        if curr_text == 'Сегодня':
            deadline = today.strftime('%d.%m.%Y')
        elif curr_text == 'Завтра':
            deadline = (today + timedelta(days=1)).strftime('%d.%m.%Y')
        elif curr_text == 'Через неделю':
            deadline = (today + timedelta(days=7)).strftime('%d.%m.%Y')
        else:
            deadline = curr_text

        update_task_deadline(task_id, deadline)
        state.props['main_mode'] = 'inbox_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, ['Сегодня', 'Завтра', 'Через неделю'], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['◷ Установить дедлайн', 'Введите дату (дд.мм.гггг) или выберите:']))


def handle_inbox_priority(state, curr_text):
    task_id = state.props.get('inbox_task_id')

    if curr_text in ['A', 'B', 'C', 'D']:
        db.update_task_priority(task_id, curr_text)
        state.props['main_mode'] = 'inbox_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [['A', 'B', 'C', 'D']], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['⚑ Установить приоритет', 'A — срочно, D — не срочно']))


def handle_inbox_labels(state, curr_text):
    task_id = state.props.get('inbox_task_id')

    if curr_text and not _is_nav_button(curr_text):
        curr_text = sanitize_input(curr_text, MAX_LABEL_LENGTH)
        if not curr_text:
            state.currText = ''
            state.botLogic.tcd()
            return None
        label = db.get_label_by_name(curr_text)
        if label:
            current_labels = db.get_task_labels(task_id)
            has_label = any(l['id'] == label['id'] for l in current_labels)
            if has_label:
                db.remove_task_label(task_id, label['id'])
            else:
                db.add_task_label(task_id, label['id'])
        else:
            label_id = db.create_label(curr_text)
            db.add_task_label(task_id, label_id)
        state.currText = ''
        state.botLogic.tcd()
        return None

    all_labels = db.get_all_labels()
    current_labels = db.get_task_labels(task_id)
    current_ids = [l['id'] for l in current_labels]

    label_keys = []
    for l in all_labels:
        mark = '✓ ' if l['id'] in current_ids else ''
        label_keys.append(f"{mark}{l['name']}")

    KeyboardUtils.genkeys(state, label_keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(['⊡ Метки', 'Выберите метку или введите новую:']))


def handle_inbox_move(state, curr_text):
    task_id = state.props.get('inbox_task_id')
    move_step = state.props.get('inbox_move_step', 'project')

    with db.get_conn() as conn:
        cursor = conn.cursor()

        if move_step == 'project':
            projects = db.getAllProjects(cursor)
            projects = [p for p in projects if p[1] != '~']

            for proj in projects:
                if curr_text == proj[1]:
                    state.props['inbox_move_project'] = proj
                    state.props['inbox_move_step'] = 'board'
                    state.currText = ''
                    state.botLogic.tcd()
                    return None

            keys = [p[1] for p in projects]
            KeyboardUtils.genkeys(state, keys, home=True, previous=True)
            return '\n'.join(FormatUtils.format(['→ Переместить', 'Выберите проект:']))

        if move_step == 'board':
            proj = state.props.get('inbox_move_project')
            boards = db.getAllBoards(cursor, proj[0])
            boards = [b for b in boards if b[1] != '~']

            for bord in boards:
                if curr_text == bord[1]:
                    state.props['inbox_move_board'] = bord
                    state.props['inbox_move_step'] = 'column'
                    state.currText = ''
                    state.botLogic.tcd()
                    return None

            keys = [b[1] for b in boards]
            KeyboardUtils.genkeys(state, keys, home=True, previous=True)
            return '\n'.join(FormatUtils.format(['→ Переместить', f'Проект: {proj[1]}', 'Выберите доску:']))

        if move_step == 'column':
            bord = state.props.get('inbox_move_board')
            columns = db.getAllColumns(cursor, bord[0])
            columns = [c for c in columns if c[1] != '~' and c[0] != db.SERVICE_COLUMN_ID]

            for col in columns:
                if curr_text == col[1]:
                    db.move_task_to_column(task_id, col[0])
                    state.props['main_mode'] = 'inbox'
                    state.props.pop('inbox_task_id', None)
                    state.props.pop('inbox_move_step', None)
                    state.props.pop('inbox_move_project', None)
                    state.props.pop('inbox_move_board', None)
                    state.currText = ''
                    state.botLogic.tcd()
                    return None

            keys = [c[1] for c in columns]
            KeyboardUtils.genkeys(state, keys, home=True, previous=True)
            return '\n'.join(FormatUtils.format(['→ Переместить', f'Доска: {bord[1]}', 'Выберите колонку:']))


INBOX_HANDLERS = {
    'inbox': handle_inbox,
    'inbox_detail': handle_inbox_detail,
    'inbox_deadline': handle_inbox_deadline,
    'inbox_priority': handle_inbox_priority,
    'inbox_labels': handle_inbox_labels,
    'inbox_move': handle_inbox_move,
}
