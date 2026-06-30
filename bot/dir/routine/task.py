from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from config.macroParser import MacroParser
from dir.taskUtils import add_task, update_task_title, update_task_deadline, toggle_task, delete_task
from texts.textsLoader import get_header
from dir.routine.helpers import _is_nav_button, _t, _get_rules, _render_template, format_rule_display
import db


def handle_add(state, curr_text):
    column_id = state.props.get('current_column_id')
    if not column_id:
        column_id = db.get_default_routine_column()
        state.props['current_column_id'] = column_id

    default_title = get_header('common', 'default_task_title')
    if not isinstance(default_title, str):
        default_title = 'новая задача'
    task_id = add_task(default_title, column_id)
    db.set_recurring_rule(task_id, 'daily')
    state.props['routine_mode'] = 'edit_task'
    state.props['edit_task_id'] = task_id
    state.currText = ''
    state.botLogic.tcd()
    return None


def handle_edit_select(state, curr_text):
    tasks = db.get_all_recurring_tasks()
    for t in tasks:
        btn_text = f"+ {t['title']}"
        if curr_text == btn_text:
            state.props['routine_mode'] = 'edit_task'
            state.props['edit_task_id'] = t['id']
            state.currText = ''
            state.botLogic.tcd()
            return None

    if not tasks:
        state.props['routine_mode'] = 'list'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [f"+ {t['title']}" for t in tasks]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format([
        get_header('buttons', 'select_task')
    ]))


def handle_edit_task(state, curr_text):
    task_id = state.props.get('edit_task_id')
    tasks = db.get_all_recurring_tasks()
    task = next((t for t in tasks if t['id'] == task_id), None)

    if not task:
        state.props['routine_mode'] = 'list'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '~' or curr_text == '!':
        toggle_task(task_id)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '-':
        column_id = task.get('column_id')
        delete_task(task_id)
        db.remove_recurring_rule(task_id)
        if column_id:
            state.props['routine_mode'] = 'column_view'
            state.props['current_column_id'] = column_id
        else:
            state.props['routine_mode'] = 'list'
        state.props.pop('edit_task_id', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '@':
        state.props['routine_mode'] = 'select_rule'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '◷':
        state.props['routine_mode'] = 'edit_deadline'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '⚑':
        state.props['routine_mode'] = 'edit_priority'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '⊡':
        state.props['routine_mode'] = 'edit_labels'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text and curr_text not in ['~', '!', '+', '-', '@', '◷', '⚑', '⊡'] and not _is_nav_button(curr_text):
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

    status_mark = '~' if task['completed'] else '!'
    action_mark = '!' if task['completed'] else '~'

    rule = db.get_recurring_rule(task_id)
    rules = _get_rules()
    rule_display = format_rule_display(rule['rule_type'], rule['rule_value']) if rule else rules.get('daily', 'ежедневно')

    title_fmt = MacroParser.format_priority(task['title'], task.get('priority', 'D'))

    deadline_line = _t('deadline_label', deadline=task['deadline']) if task.get('deadline') else ''
    priority_line = f"⚑ {task.get('priority', 'D')}"
    labels = db.get_task_labels(task_id)
    labels_line = _t('labels_label', labels=', '.join([l['name'] for l in labels])) if labels else ''
    rule_line = f"@ {rule_display}"
    description_line = f"▸ {task['description']}" if task.get('description') else ''

    blocks = _render_template('edit_task',
        task_header=_t('task_header'),
        status=status_mark,
        title_fmt=title_fmt,
        deadline_line=deadline_line,
        priority_line=priority_line,
        labels_line=labels_line,
        rule_line=rule_line,
        description_line=description_line
    )

    keys = [[action_mark, '◷', '⚑', '⊡', '@'], ['-']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(blocks))
