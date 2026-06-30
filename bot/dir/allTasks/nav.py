"""Обработка навигации по уровням: projects (p) / boards (b/show_boards) / columns (c/cols)."""

from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from dir.allTasks.helpers import _t, _get_move_texts, filter_service_column
import db


def handle_nav(state, cursor, now):
    """Единая точка для всех now-уровней. Возвращает строку или None, или special sentinel 'NOT_HANDLED' если не сопоставилось."""
    if now == "p":
        return _nav_projects(state, cursor)
    if now == "b":
        return _nav_boards(state, cursor)
    if now == 'show_boards':
        return _nav_show_boards(state, cursor)
    if now == "c":
        return _nav_columns(state, cursor)
    if now == "cols":
        return _nav_cols(state, cursor)
    return 'NOT_HANDLED'


def _nav_projects(state, cursor):
    state.setScreen('tasks_projects')
    curr_text = state.currText

    if curr_text == '⊕ Добавить':
        state.props['tasks_mode'] = 'add_project'
        state.currText = ''
        state.botLogic.tcd()
        return None

    show_all_text = '⊙ ' + _t('show_all')
    out = FormatUtils.format([
        _t('all_tasks'),
        'Выберите проект:'
    ])
    it = db.getAllProjects(cursor)
    it = [p for p in it if p[1] != '~']
    keys = list(map(lambda a: a[1], it))
    keys.append([show_all_text, '⊕ Добавить'])
    KeyboardUtils.genkeys(state, keys)
    state.props['now_allTasks'] = 'b'
    state.props['projout_allTasks'] = it
    state.props['projoutkeys_allTasks'] = keys
    return '\n'.join(out)


def _nav_boards(state, cursor):
    keys = state.props.get('projoutkeys_allTasks')
    show_all_text = '⊙ ' + _t('show_all')

    if state.currText == '⊕ Добавить':
        state.props['tasks_mode'] = 'add_project'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if state.currText == show_all_text:
        state.props['show_all_level'] = 'all'
        state.props['tasks_mode'] = 'show_all'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if state.currText in keys:
        idx = keys.index(state.currText)
        proj = state.props['projout_allTasks'][idx]
        state.props['selected_project'] = proj
        state.setScreen('tasks_boards')
        move_texts = _get_move_texts()
        out = FormatUtils.format([
            _t('all_tasks'),
            move_texts.get('project', 'Project: {name}').format(name=proj[1]),
            move_texts.get('select_board', 'Select board:')
        ])
        it = db.getAllBoards(cursor, proj[0])
        keys = list(map(lambda a: a[1], it))
        keys.append(['⊙ Вывести все', '⊕ Добавить', '✎ Изменить'])
        KeyboardUtils.genkeys(state, keys)
        state.props['now_allTasks'] = 'c'
        state.props['bordout_allTasks'] = it
        state.props['bordoutkeys_allTasks'] = keys
        return '\n'.join(out)

    return 'NOT_HANDLED'


def _nav_show_boards(state, cursor):
    proj = state.props.get('selected_project')
    if proj:
        state.setScreen('tasks_boards')
        move_texts = _get_move_texts()
        out = FormatUtils.format([
            _t('all_tasks'),
            move_texts.get('project', 'Project: {name}').format(name=proj[1]),
            move_texts.get('select_board', 'Select board:')
        ])
        it = db.getAllBoards(cursor, proj[0])
        keys = list(map(lambda a: a[1], it))
        keys.append(['⊙ Вывести все', '⊕ Добавить', '✎ Изменить'])
        KeyboardUtils.genkeys(state, keys)
        state.props['now_allTasks'] = 'c'
        state.props['bordout_allTasks'] = it
        state.props['bordoutkeys_allTasks'] = keys
        return '\n'.join(out)
    state.props['now_allTasks'] = 'p'
    return None


def _nav_columns(state, cursor):
    keys = state.props.get('bordoutkeys_allTasks')
    proj = state.props.get('selected_project')

    if state.currText == '⊕ Добавить':
        state.props['tasks_mode'] = 'add_board'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if state.currText == '✎ Изменить':
        state.props['tasks_mode'] = 'rename_project'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if state.currText == '⊙ Вывести все':
        state.props['show_all_level'] = 'project'
        state.props['tasks_mode'] = 'show_all'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if state.currText in keys:
        idx = keys.index(state.currText)
        bord = state.props['bordout_allTasks'][idx]
        state.props['selected_board'] = bord

        skip_columns = db.get_user_setting('skip_column_selection', 'true')
        if skip_columns == 'true':
            state.props['tasks_mode'] = 'board_tasks'
        else:
            state.props['now_allTasks'] = 'cols'

        state.currText = ''
        state.botLogic.tcd()
        return None

    return 'NOT_HANDLED'


def _nav_cols(state, cursor):
    bord = state.props.get('selected_board')
    proj = state.props.get('selected_project')
    show_all_text = _t('show_all')

    if state.currText == '⊕':
        state.props['tasks_mode'] = 'add_column'
        state.currText = ''
        state.botLogic.tcd()
        return None

    if state.currText == show_all_text:
        state.props['show_all_level'] = 'board'
        state.props['tasks_mode'] = 'show_all'
        state.currText = ''
        state.botLogic.tcd()
        return None

    columns = filter_service_column(db.getAllColumns(cursor, bord[0]))

    for col in columns:
        if state.currText == col[1]:
            state.props['current_column_id'] = col[0]
            state.props['tasks_mode'] = 'view'
            state.currText = ''
            state.botLogic.tcd()
            return None

    move_texts = _get_move_texts()
    out = FormatUtils.format([
        _t('all_tasks'),
        move_texts.get('project', 'Project: {name}').format(name=proj[1]),
        move_texts.get('board', 'Board: {name}').format(name=bord[1]),
        move_texts.get('select_column', 'Select column:')
    ])
    keys = [col[1] for col in columns]
    keys.append(show_all_text)
    keys.append('⊕')
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(out)
