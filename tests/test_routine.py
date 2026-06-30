"""Smoke-тесты для рефакторённого routineDir (dispatcher + routine/*.py хендлеры)."""

import sys
import os
import pytest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))


class _FakeBotLogic:
    def tcd(self):
        pass


@pytest.fixture
def fake_state(tmp_db, monkeypatch):
    """BotState с мок-ботом и mock tcd."""
    # Предотвращаем расчёты recurring на старте роутера
    import db
    monkeypatch.setattr(db, 'check_and_reset_recurring_tasks', lambda: None)

    from config.botState import BotState
    s = BotState()
    s.bot = MagicMock()
    s.botLogic = _FakeBotLogic()
    s.currDir = s.dirs.routine
    from db.routine import create_routine_columns_table
    from db.recurring import create_recurring_rules_table
    create_routine_columns_table()
    create_recurring_rules_table()
    return s


class TestImports:
    def test_import_helpers(self):
        from dir.routine import helpers
        assert callable(helpers.format_rule_display)
        assert callable(helpers._is_nav_button)
        assert callable(helpers._t)
        assert callable(helpers._get_rules)
        assert callable(helpers._get_weekdays)

    def test_import_list(self):
        from dir.routine import list as routine_list
        for name in ('handle_list', 'handle_add_column', 'handle_column_view', 'handle_edit_column'):
            assert callable(getattr(routine_list, name))

    def test_import_task(self):
        from dir.routine import task
        for name in ('handle_add', 'handle_edit_select', 'handle_edit_task'):
            assert callable(getattr(task, name))

    def test_import_rule(self):
        from dir.routine import rule
        for name in ('handle_select_rule', 'handle_select_weekdays', 'handle_select_interval'):
            assert callable(getattr(rule, name))

    def test_import_meta(self):
        from dir.routine import meta
        for name in ('handle_edit_priority', 'handle_edit_labels', 'handle_edit_labels_add', 'handle_edit_deadline'):
            assert callable(getattr(meta, name))

    def test_routineDir_exports_dispatcher(self):
        from dir.routineDir import routineDir, _HANDLERS
        assert callable(routineDir)
        assert 'list' in _HANDLERS
        assert 'edit_deadline' in _HANDLERS
        assert len(_HANDLERS) == 14  # 14 режимов


class TestFormatRuleDisplay:
    def test_daily(self):
        from dir.routine.helpers import format_rule_display
        assert format_rule_display('daily')  # не пустое

    def test_weekdays(self):
        from dir.routine.helpers import format_rule_display
        out = format_rule_display('weekdays', '0,2,4')
        # должны быть 3 дня разделены запятой
        assert out.count(',') == 2

    def test_interval(self):
        from dir.routine.helpers import format_rule_display
        out = format_rule_display('interval', '5')
        assert '5' in out


class TestListMode:
    def test_empty_list(self, fake_state):
        from dir.routineDir import routineDir
        # Empty DB: нет колонок
        result = routineDir(fake_state)
        # Возвращает текст "нет колонок"
        assert result is not None
        assert isinstance(result, str)

    def test_list_with_column(self, fake_state):
        from dir.routineDir import routineDir
        import db
        db.add_routine_column('Утро')
        result = routineDir(fake_state)
        assert result is not None
        assert 'Утро' in result


class TestAddColumn:
    def test_add_column_via_handler(self, fake_state):
        """Ввод текста в add_column режиме создаёт колонку и переходит в column_view."""
        from dir.routineDir import routineDir
        import db

        fake_state.props['routine_mode'] = 'add_column'
        fake_state.currText = 'Вечер'
        routineDir(fake_state)

        columns = db.get_routine_columns()
        titles = [c['title'] for c in columns]
        assert 'Вечер' in titles
        assert fake_state.props['routine_mode'] == 'column_view'
        assert 'current_column_id' in fake_state.props


class TestAddTask:
    def test_add_task_creates_and_enters_edit(self, fake_state):
        from dir.routineDir import routineDir
        import db

        column_id = db.add_routine_column('Колонка')
        fake_state.props['routine_mode'] = 'add'
        fake_state.props['current_column_id'] = column_id
        routineDir(fake_state)

        # handle_add создал задачу и перешёл в edit_task
        assert fake_state.props['routine_mode'] == 'edit_task'
        assert 'edit_task_id' in fake_state.props

        # Задача существует с recurring_rule=daily
        task_id = fake_state.props['edit_task_id']
        rule = db.get_recurring_rule(task_id)
        assert rule is not None
        assert rule['rule_type'] == 'daily'


class TestSelectRule:
    def test_weekly_rule(self, fake_state):
        from dir.routineDir import routineDir
        from dir.routine.helpers import _get_rules
        import db

        column_id = db.add_routine_column('Col')
        fake_state.props['routine_mode'] = 'add'
        fake_state.props['current_column_id'] = column_id
        routineDir(fake_state)
        task_id = fake_state.props['edit_task_id']

        # Теперь переключим на select_rule и выберем еженедельно
        fake_state.props['routine_mode'] = 'select_rule'
        rules = _get_rules()
        fake_state.currText = rules.get('weekly', 'еженедельно')
        routineDir(fake_state)

        rule = db.get_recurring_rule(task_id)
        assert rule['rule_type'] == 'weekly'
        assert fake_state.props['routine_mode'] == 'edit_task'

    def test_weekdays_rule(self, fake_state):
        """Выбор weekdays переводит в select_weekdays."""
        from dir.routineDir import routineDir
        from dir.routine.helpers import _get_rules
        import db

        column_id = db.add_routine_column('Col')
        fake_state.props['routine_mode'] = 'add'
        fake_state.props['current_column_id'] = column_id
        routineDir(fake_state)

        fake_state.props['routine_mode'] = 'select_rule'
        rules = _get_rules()
        fake_state.currText = rules.get('weekdays', 'по дням')
        routineDir(fake_state)

        assert fake_state.props['routine_mode'] == 'select_weekdays'
        assert fake_state.props.get('selected_weekdays') == []


class TestUnknownMode:
    def test_unknown_mode_falls_back_to_list(self, fake_state):
        from dir.routineDir import routineDir
        fake_state.props['routine_mode'] = 'totally_unknown'
        routineDir(fake_state)
        assert fake_state.props['routine_mode'] == 'list'
