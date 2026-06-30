"""Smoke-тесты для рефакторённого allTasksDir."""

import sys
import os
import pytest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))


class _FakeBotLogic:
    def tcd(self):
        pass


@pytest.fixture
def fake_state(tmp_db):
    from config.botState import BotState
    from db.recurring import create_recurring_rules_table
    create_recurring_rules_table()

    s = BotState()
    s.bot = MagicMock()
    s.botLogic = _FakeBotLogic()
    s.currDir = s.dirs.allTasks
    return s


class TestImports:
    def test_import_helpers(self):
        from dir.allTasks import helpers
        for n in ('_t', '_help', '_is_nav_button', '_render_template', '_get_rules',
                  '_get_filters', '_get_filter_labels', '_get_move_texts',
                  'format_task_title', 'get_board_tasks', 'get_all_tasks_flat',
                  'get_all_columns_flat', 'filter_service_column'):
            assert callable(getattr(helpers, n)), n

    def test_import_nav(self):
        from dir.allTasks import nav
        assert callable(nav.handle_nav)

    def test_import_management(self):
        from dir.allTasks import management
        assert isinstance(management.MANAGEMENT_HANDLERS, dict)
        assert len(management.MANAGEMENT_HANDLERS) == 8
        for k in ('add_project', 'add_board', 'add_column', 'rename_project',
                  'rename_board', 'rename_column',
                  'select_column_to_rename', 'select_column_to_add_task'):
            assert k in management.MANAGEMENT_HANDLERS

    def test_import_showall(self):
        from dir.allTasks import showall
        assert isinstance(showall.SHOWALL_HANDLERS, dict)
        assert len(showall.SHOWALL_HANDLERS) == 12
        assert 'show_all' in showall.SHOWALL_HANDLERS

    def test_import_board(self):
        from dir.allTasks import board
        assert isinstance(board.BOARD_HANDLERS, dict)
        assert len(board.BOARD_HANDLERS) == 9
        for k in ('board_tasks', 'board_task_detail', 'board_task_move',
                  'board_task_recurring', 'board_task_help', 'board_task_priority',
                  'board_task_labels', 'board_task_labels_add', 'board_task_deadline'):
            assert k in board.BOARD_HANDLERS

    def test_import_column(self):
        from dir.allTasks import column
        assert isinstance(column.COLUMN_HANDLERS, dict)
        assert len(column.COLUMN_HANDLERS) == 11
        for k in ('add', 'edit_select', 'edit_input', 'view',
                  'task_detail', 'task_detail_recurring', 'task_detail_help',
                  'task_detail_priority', 'task_detail_labels',
                  'task_detail_labels_add', 'task_detail_deadline'):
            assert k in column.COLUMN_HANDLERS

    def test_allTasksDir_dispatcher(self):
        from dir.allTasksDir import allTasksDir
        assert callable(allTasksDir)


class TestHandlerCoverage:
    """Проверка что все 40+ режимов покрыты хоть одним dict."""

    def test_no_mode_overlap(self):
        from dir.allTasks.management import MANAGEMENT_HANDLERS
        from dir.allTasks.showall import SHOWALL_HANDLERS
        from dir.allTasks.board import BOARD_HANDLERS
        from dir.allTasks.column import COLUMN_HANDLERS
        all_dicts = [MANAGEMENT_HANDLERS, SHOWALL_HANDLERS, BOARD_HANDLERS, COLUMN_HANDLERS]
        keys = []
        for d in all_dicts:
            keys.extend(d.keys())
        assert len(keys) == len(set(keys)), f'mode overlap: {keys}'

    def test_all_handlers_callable(self):
        from dir.allTasks.management import MANAGEMENT_HANDLERS
        from dir.allTasks.showall import SHOWALL_HANDLERS
        from dir.allTasks.board import BOARD_HANDLERS
        from dir.allTasks.column import COLUMN_HANDLERS
        for d in (MANAGEMENT_HANDLERS, SHOWALL_HANDLERS, BOARD_HANDLERS, COLUMN_HANDLERS):
            for mode, handler in d.items():
                assert callable(handler), f'{mode} handler not callable'


class TestProjectsNav:
    def test_empty_projects(self, fake_state):
        """Пустая БД — nav режим, показывает выбор проектов."""
        from dir.allTasksDir import allTasksDir
        result = allTasksDir(fake_state)
        assert result is not None
        assert isinstance(result, str)
        # После первого входа now становится 'b' (список проектов выдан)
        assert fake_state.props.get('now_allTasks') in ('b', 'p')

    def test_project_created_appears(self, fake_state):
        """Созданный проект попадает в projout_allTasks props после рендера списка."""
        from dir.allTasksDir import allTasksDir
        from db.tasks import create_project
        create_project('Мой проект')
        allTasksDir(fake_state)
        projout = fake_state.props.get('projout_allTasks', [])
        titles = [p[1] for p in projout]
        assert 'Мой проект' in titles


class TestManagement:
    def test_add_project_prompt(self, fake_state):
        """mode=add_project без now — показывает промпт ввода."""
        from dir.allTasksDir import allTasksDir
        fake_state.props['tasks_mode'] = 'add_project'
        # Без now_allTasks, чтобы диспатчер не сбросил mode в 'nav'
        result = allTasksDir(fake_state)
        assert result is not None
        assert 'проект' in result.lower()

    def test_add_project_creates(self, fake_state):
        """Ввод названия в add_project создаёт проект в БД."""
        from dir.allTasksDir import allTasksDir
        from db.connection import get_conn
        fake_state.props['tasks_mode'] = 'add_project'
        fake_state.currText = 'TestProj'
        allTasksDir(fake_state)
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title FROM projects WHERE title = ?", ('TestProj',))
            row = cursor.fetchone()
        assert row is not None
