"""Handlers для CRUD-операций над проектами/досками/колонками."""

from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from dir.allTasks.helpers import _is_nav_button, _is_valid_name, filter_service_column
import db


def handle_add_project(state, cursor):
    curr_text = state.currText
    if curr_text and not _is_nav_button(curr_text):
        cleaned, error = _is_valid_name(curr_text)
        if error:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format(['⊕ Новый проект', f'❌ {error}', 'Введите название:']))
        db.create_project(cleaned)
        state.props['tasks_mode'] = None
        state.props['now_allTasks'] = 'p'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['⊕ Новый проект', 'Введите название:']))


def handle_add_board(state, cursor):
    curr_text = state.currText
    proj = state.props.get('selected_project')
    if curr_text and not _is_nav_button(curr_text):
        cleaned, error = _is_valid_name(curr_text)
        if error:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format(['⊕ Новая доска', f'Проект: {proj[1]}', f'❌ {error}', 'Введите название:']))
        db.create_board(cleaned, proj[0])
        state.props['tasks_mode'] = None
        state.props['now_allTasks'] = 'b'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['⊕ Новая доска', f'Проект: {proj[1]}', 'Введите название:']))


def handle_add_column(state, cursor):
    curr_text = state.currText
    bord = state.props.get('selected_board')
    if curr_text and not _is_nav_button(curr_text):
        cleaned, error = _is_valid_name(curr_text)
        if error:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format(['⊕ Новая колонка', f'Доска: {bord[1]}', f'❌ {error}', 'Введите название:']))
        db.create_column(cleaned, bord[0])
        state.props['tasks_mode'] = 'columns'
        state.props['now_allTasks'] = 'cols'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['⊕ Новая колонка', f'Доска: {bord[1]}', 'Введите название:']))


def handle_rename_project(state, cursor):
    curr_text = state.currText
    proj = state.props.get('selected_project')
    if curr_text and not _is_nav_button(curr_text):
        cleaned, error = _is_valid_name(curr_text)
        if error:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format(['✎ Переименовать проект', f'Текущее: {proj[1]}', f'❌ {error}', 'Введите новое название:']))
        db.rename_project(proj[0], cleaned)
        state.props['selected_project'] = (proj[0], cleaned)
        state.props['tasks_mode'] = None
        state.props['now_allTasks'] = 'p'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['✎ Переименовать проект', f'Текущее: {proj[1]}', 'Введите новое название:']))


def handle_rename_board(state, cursor):
    curr_text = state.currText
    bord = state.props.get('selected_board')
    if curr_text and not _is_nav_button(curr_text):
        cleaned, error = _is_valid_name(curr_text)
        if error:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format(['✎ Переименовать доску', f'Текущее: {bord[1]}', f'❌ {error}', 'Введите новое название:']))
        db.rename_board(bord[0], cleaned)
        state.props['selected_board'] = (bord[0], cleaned)
        state.props['tasks_mode'] = 'board_tasks'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['✎ Переименовать доску', f'Текущее: {bord[1]}', 'Введите новое название:']))


def handle_rename_column(state, cursor):
    curr_text = state.currText
    col_id = state.props.get('rename_column_id')
    col_name = state.props.get('rename_column_name')
    if curr_text and not _is_nav_button(curr_text):
        cleaned, error = _is_valid_name(curr_text)
        if error:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format(['✎ Переименовать колонку', f'Текущее: {col_name}', f'❌ {error}', 'Введите новое название:']))
        db.rename_column(col_id, cleaned)
        state.props['tasks_mode'] = 'board_tasks'
        state.props.pop('rename_column_id', None)
        state.props.pop('rename_column_name', None)
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['✎ Переименовать колонку', f'Текущее: {col_name}', 'Введите новое название:']))


def handle_select_column_to_rename(state, cursor):
    bord = state.props.get('selected_board')
    columns = filter_service_column(db.getAllColumns(cursor, bord[0]))

    for col in columns:
        if state.currText == col[1]:
            state.props['rename_column_id'] = col[0]
            state.props['rename_column_name'] = col[1]
            state.props['tasks_mode'] = 'rename_column'
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = [col[1] for col in columns]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(['✎ Выберите колонку для переименования:']))


def handle_select_column_to_add_task(state, cursor):
    bord = state.props.get('selected_board')
    columns = filter_service_column(db.getAllColumns(cursor, bord[0]))

    for col in columns:
        if state.currText == col[1]:
            state.props['current_column_id'] = col[0]
            state.props['tasks_mode'] = 'board_tasks'
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = [col[1] for col in columns]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(['⊕ Выберите колонку для добавления:']))


MANAGEMENT_HANDLERS = {
    'add_project': handle_add_project,
    'add_board': handle_add_board,
    'add_column': handle_add_column,
    'rename_project': handle_rename_project,
    'rename_board': handle_rename_board,
    'rename_column': handle_rename_column,
    'select_column_to_rename': handle_select_column_to_rename,
    'select_column_to_add_task': handle_select_column_to_add_task,
}
