from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from texts.textsLoader import get_header
from dir.routine.helpers import _is_nav_button, _t, _get_rules, _get_weekdays, _render_template
import db


def handle_select_rule(state, curr_text):
    task_id = state.props.get('edit_task_id')
    rules = _get_rules()

    if curr_text == rules.get('daily', 'ежедневно'):
        db.set_recurring_rule(task_id, 'daily')
        state.props['routine_mode'] = 'edit_task'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('weekly', 'еженедельно'):
        db.set_recurring_rule(task_id, 'weekly')
        state.props['routine_mode'] = 'edit_task'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('monthly', 'ежемесячно'):
        db.set_recurring_rule(task_id, 'monthly')
        state.props['routine_mode'] = 'edit_task'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('weekdays', 'по дням'):
        state.props['routine_mode'] = 'select_weekdays'
        state.props['selected_weekdays'] = []
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == rules.get('interval', 'интервал'):
        state.props['routine_mode'] = 'select_interval'
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [
        rules.get('daily', 'ежедневно'),
        rules.get('weekly', 'еженедельно'),
        rules.get('monthly', 'ежемесячно'),
        rules.get('weekdays', 'по дням'),
        rules.get('interval', 'интервал')
    ]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    blocks = _render_template('select_rule',
        select_rule=_t('select_rule')
    )
    return '\n'.join(FormatUtils.format(blocks))


def handle_select_weekdays(state, curr_text):
    task_id = state.props.get('edit_task_id')
    selected = state.props.get('selected_weekdays', [])

    if curr_text == get_header('buttons', 'ready'):
        if selected:
            rule_value = ','.join(str(d) for d in sorted(selected))
            db.set_recurring_rule(task_id, 'weekdays', rule_value)
        state.props['routine_mode'] = 'edit_task'
        state.props.pop('selected_weekdays', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    weekday_names = _get_weekdays()
    for i, name in enumerate(weekday_names):
        mark = '>' if i in selected else '<'
        if curr_text == f'{mark} {name}':
            if i in selected:
                selected.remove(i)
            else:
                selected.append(i)
            state.props['selected_weekdays'] = selected
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = []
    for i, name in enumerate(weekday_names):
        mark = '>' if i in selected else '<'
        keys.append(f'{mark} {name}')
    keys.append(get_header('buttons', 'ready'))
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    selected_text = _t('selected', days=', '.join(weekday_names[d] for d in sorted(selected))) if selected else _t('nothing_selected')

    blocks = _render_template('select_weekdays',
        select_weekdays=_t('select_weekdays'),
        selected_text=selected_text
    )
    return '\n'.join(FormatUtils.format(blocks))


def handle_select_interval(state, curr_text):
    task_id = state.props.get('edit_task_id')

    quick_intervals = ['2', '3', '4', '5', '7', '10', '14', '30']

    if curr_text in quick_intervals:
        db.set_recurring_rule(task_id, 'interval', curr_text)
        state.props['routine_mode'] = 'edit_task'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text and curr_text.isdigit() and not _is_nav_button(curr_text):
        days = int(curr_text)
        if days >= 1:
            db.set_recurring_rule(task_id, 'interval', str(days))
            state.props['routine_mode'] = 'edit_task'
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = [
        ['2', '3', '4', '5'],
        ['7', '10', '14', '30']
    ]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    return '\n'.join(FormatUtils.format([
        _t('select_interval') or '@ Выбери интервал в днях:',
        _t('select_interval_hint') or 'Или введи число дней'
    ]))
