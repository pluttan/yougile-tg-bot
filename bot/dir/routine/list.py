from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils, sanitize_input
from texts.textsLoader import get_storytale
from dir.routine.helpers import _is_nav_button, _t, _render_template, format_rule_display
import db


def handle_list(state, curr_text):
    columns = db.get_routine_columns()

    for col in columns:
        stats = db.get_routine_column_stats(col['id'])
        btn_text = f"▸ {col['title']} ({stats['completed']}/{stats['total']})"
        if curr_text == btn_text:
            state.props['routine_mode'] = 'column_view'
            state.props['current_column_id'] = col['id']
            state.currText = ''
            state.botLogic.tcd()
            return None

    if curr_text == '+':
        state.props['routine_mode'] = 'add_column'
        state.currText = ''
        state.botLogic.tcd()
        return None

    state.currText = ''

    keys = []
    column_lines = []

    for col in columns:
        stats = db.get_routine_column_stats(col['id'])
        btn_text = f"▸ {col['title']} ({stats['completed']}/{stats['total']})"
        column_lines.append(btn_text)
        keys.append(btn_text)

    keys.append(['+'])
    KeyboardUtils.genkeys(state, keys)

    if not columns:
        story = get_storytale('routine', 'empty')
        state.setScreen('routine_empty')

        blocks = _render_template('empty',
            title=_t('title'),
            story='\n'.join(story) if story else '',
            empty=_t('empty') or 'Нет колонок. Нажми + чтобы создать.'
        )
        return '\n'.join(FormatUtils.format(blocks))

    all_tasks = db.get_all_recurring_tasks()
    total = len(all_tasks)
    completed = sum(1 for t in all_tasks if t['completed'])

    story = get_storytale('routine', 'list')
    state.setScreen('routine_list')

    title = _t('title') or 'Рутина'
    completed_text = _t('completed', completed=completed, total=total) or f'Выполнено: {completed}/{total}'

    blocks = [title]
    if story:
        blocks.append('\n'.join(story))
    blocks.append(completed_text)
    blocks.append('\n'.join(column_lines))

    return '\n'.join(FormatUtils.format(blocks))


def handle_add_column(state, curr_text):
    if curr_text and not _is_nav_button(curr_text):
        curr_text = sanitize_input(curr_text)
        if not curr_text:
            state.currText = ''
            state.botLogic.tcd()
            return None
        column_id = db.add_routine_column(curr_text)
        state.props['routine_mode'] = 'column_view'
        state.props['current_column_id'] = column_id
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format([
        _t('new_column') or 'Новая колонка',
        _t('enter_column_name') or 'Введите название:'
    ]))


def handle_column_view(state, curr_text):
    column_id = state.props.get('current_column_id')
    column = db.get_routine_column(column_id)

    if not column:
        state.props['routine_mode'] = 'list'
        state.currText = ''
        state.botLogic.tcd()
        return None

    tasks = db.get_routine_tasks_by_column(column_id)

    if curr_text.startswith('~ ') or curr_text.startswith('! '):
        clicked_title = curr_text[2:]
        for t in tasks:
            if t['title'] == clicked_title:
                state.props['routine_mode'] = 'edit_task'
                state.props['edit_task_id'] = t['id']
                state.currText = ''
                state.botLogic.tcd()
                return None

    if curr_text == '+':
        state.props['routine_mode'] = 'add'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '✎':
        state.props['routine_mode'] = 'edit_column'
        state.currText = ''
        state.botLogic.tcd()
        return None

    state.currText = ''

    keys = []
    task_lines = []

    for t in tasks:
        mark = '~' if t['completed'] else '!'
        rule_display = format_rule_display(t['rule_type'], t['rule_value'])
        task_lines.append(f'{mark} {t["title"]} ({rule_display})')
        keys.append(f'{mark} {t["title"]}')

    keys.append(['+', '✎'])
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    stats = db.get_routine_column_stats(column_id)

    state.setScreen('routine_column')

    header = f"▸ {column['title']}"
    completed_text = _t('completed', completed=stats['completed'], total=stats['total']) or f"Выполнено: {stats['completed']}/{stats['total']}"

    if not tasks:
        return '\n'.join(FormatUtils.format([
            header,
            completed_text,
            _t('no_tasks') or 'Нет задач. Нажми + чтобы добавить.'
        ]))

    return '\n'.join(FormatUtils.format([
        header,
        completed_text,
        '\n'.join(task_lines)
    ]))


def handle_edit_column(state, curr_text):
    column_id = state.props.get('current_column_id')
    column = db.get_routine_column(column_id)

    if not column:
        state.props['routine_mode'] = 'list'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == '-':
        db.delete_routine_column(column_id)
        state.props['routine_mode'] = 'list'
        state.props.pop('current_column_id', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text and not _is_nav_button(curr_text) and curr_text != '-':
        curr_text = sanitize_input(curr_text)
        if not curr_text:
            state.currText = ''
            state.botLogic.tcd()
            return None
        db.update_routine_column_title(column_id, curr_text)
        state.props['routine_mode'] = 'column_view'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [['-']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    return '\n'.join(FormatUtils.format([
        f"✎ {column['title']}",
        _t('edit_column_hint') or 'Введите новое название или нажмите - для удаления'
    ]))
