from datetime import date
from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils, sanitize_input, MAX_LABEL_LENGTH
from config.calendarUtils import CalendarKeyboard
from dir.taskUtils import update_task_deadline
from texts.textsLoader import get_header
from dir.routine.helpers import _is_nav_button, _render_template
import db


def handle_edit_priority(state, curr_text):
    task_id = state.props.get('edit_task_id')

    if curr_text in ['A', 'B', 'C', 'D']:
        db.update_task_priority(task_id, curr_text)
        state.props['routine_mode'] = 'edit_task'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [['A', 'B', 'C', 'D']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([get_header('priority', 'title')]))


def handle_edit_labels(state, curr_text):
    task_id = state.props.get('edit_task_id')
    all_labels = db.get_all_labels()
    task_labels = db.get_task_labels(task_id)
    task_label_ids = [l['id'] for l in task_labels]

    if curr_text == '⊞':
        state.props['routine_mode'] = 'edit_labels_add'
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
    keys.append(['⊞'])
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([get_header('tasks', 'select_labels')]))


def handle_edit_labels_add(state, curr_text):
    task_id = state.props.get('edit_task_id')

    if curr_text and not _is_nav_button(curr_text):
        curr_text = sanitize_input(curr_text, MAX_LABEL_LENGTH)
        if not curr_text:
            state.currText = ''
            state.botLogic.tcd()
            return None
        label_id = db.create_label(curr_text)
        if label_id:
            db.add_task_label(task_id, label_id)
        state.props['routine_mode'] = 'edit_labels'
        state.currText = ''
        state.botLogic.tcd()
        return None

    new_label = get_header('tasks', 'new_label')
    if isinstance(new_label, dict):
        title = new_label.get('title', 'Новая метка:')
        enter = new_label.get('enter', 'Напиши название:')
    else:
        title = 'Новая метка:'
        enter = 'Напиши название:'

    KeyboardUtils.genkeys(state, [], home=True, previous=True)

    blocks = _render_template('new_label',
        title=title,
        enter=enter
    )
    return '\n'.join(FormatUtils.format(blocks))


def handle_edit_deadline(state, curr_text):
    task_id = state.props.get('edit_task_id')
    cal_mode = state.props.get('cal_mode', 'days')

    cal_year = state.props.get('cal_year')
    cal_month = state.props.get('cal_month')
    if cal_year is None:
        today = date.today()
        cal_year = today.year
        cal_month = today.month

    if curr_text == '✗':
        update_task_deadline(task_id, None)
        state.props['routine_mode'] = 'edit_task'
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
            state.props['routine_mode'] = 'edit_task'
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
    return '\n'.join(FormatUtils.format([get_header('deadline', 'select_date')]))
