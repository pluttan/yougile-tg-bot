from dir.routine.helpers import format_rule_display
from dir.routine.list import handle_list, handle_add_column, handle_column_view, handle_edit_column
from dir.routine.task import handle_add, handle_edit_select, handle_edit_task
from dir.routine.rule import handle_select_rule, handle_select_weekdays, handle_select_interval
from dir.routine.meta import handle_edit_priority, handle_edit_labels, handle_edit_labels_add, handle_edit_deadline
import db


_HANDLERS = {
    'list': handle_list,
    'add_column': handle_add_column,
    'column_view': handle_column_view,
    'edit_column': handle_edit_column,
    'add': handle_add,
    'edit_select': handle_edit_select,
    'edit_task': handle_edit_task,
    'select_rule': handle_select_rule,
    'select_weekdays': handle_select_weekdays,
    'select_interval': handle_select_interval,
    'edit_priority': handle_edit_priority,
    'edit_labels': handle_edit_labels,
    'edit_labels_add': handle_edit_labels_add,
    'edit_deadline': handle_edit_deadline,
}


def routineDir(state):
    curr_text = state.currText
    mode = state.props.get('routine_mode', 'list')

    db.check_and_reset_recurring_tasks()

    handler = _HANDLERS.get(mode)
    if handler:
        return handler(state, curr_text)

    # Fallback: unknown mode → list
    state.props['routine_mode'] = 'list'
    state.currText = ''
    state.botLogic.tcd()
    return None
