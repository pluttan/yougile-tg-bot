import db
from config.keyboardUtils import KeyboardUtils

from dir.allTasks.management import MANAGEMENT_HANDLERS
from dir.allTasks.nav import handle_nav
from dir.allTasks.showall import SHOWALL_HANDLERS
from dir.allTasks.board import BOARD_HANDLERS
from dir.allTasks.column import COLUMN_HANDLERS


def allTasksDir(state):
    now = state.props.get('now_allTasks')
    mode = state.props.get('tasks_mode', 'nav')

    if now == 'p':
        mode = 'nav'
        state.props['tasks_mode'] = 'nav'

    if mode == 'nav' and now is None:
        now = 'p'
        state.props['now_allTasks'] = 'p'

    with db.get_conn() as conn:
        cursor = conn.cursor()

        if mode in SHOWALL_HANDLERS:
            return SHOWALL_HANDLERS[mode](state, cursor)

        if mode in BOARD_HANDLERS:
            return BOARD_HANDLERS[mode](state, cursor)

        if mode in COLUMN_HANDLERS:
            return COLUMN_HANDLERS[mode](state, cursor)

        if mode in MANAGEMENT_HANDLERS:
            return MANAGEMENT_HANDLERS[mode](state, cursor)

        nav_result = handle_nav(state, cursor, now)
        if nav_result != 'NOT_HANDLED':
            return nav_result

        KeyboardUtils.genkeys(state, [])
        return ''
