"""Smoke tests for settingsDir dispatcher + SETTINGS_HANDLERS."""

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
    from db.settings import migrate_user_settings
    from db.connection import get_conn
    from db.routine import create_routine_stats_table
    migrate_user_settings()
    # stats handler reads routine_stats — create it up front
    with get_conn() as conn:
        cur = conn.cursor()
        create_routine_stats_table(cur)
        conn.commit()

    s = BotState()
    s.bot = MagicMock()
    s.botLogic = _FakeBotLogic()
    s.currDir = s.dirs.settings
    return s


class TestImports:
    def test_import_settingsDir(self):
        from dir.settingsDir import settingsDir
        assert callable(settingsDir)

    def test_import_handlers(self):
        from dir.settings.handlers import SETTINGS_HANDLERS
        assert isinstance(SETTINGS_HANDLERS, dict)
        assert len(SETTINGS_HANDLERS) == 12

    def test_all_handlers_registered(self):
        from dir.settings.handlers import SETTINGS_HANDLERS
        expected = {
            'main', 'storytale', 'language', 'imgpack', 'table_width',
            'decoration', 'header', 'wake_time', 'export', 'stats',
            'routine_settings', 'ai_usage',
        }
        assert set(SETTINGS_HANDLERS.keys()) == expected


class TestDispatch:
    """Each mode goes through the dispatcher without throwing."""

    def test_main_default(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'main'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_storytale(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'storytale'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_language(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'language'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_imgpack(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'imgpack'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_table_width(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'table_width'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_decoration(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'decoration'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_header_main(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'header'
        fake_state.props['header_sub_mode'] = 'main'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_header_text(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'header'
        fake_state.props['header_sub_mode'] = 'text'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_header_font(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'header'
        fake_state.props['header_sub_mode'] = 'font'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_wake_time(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'wake_time'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_stats(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'stats'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_routine_settings_main(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'routine_settings'
        fake_state.props['routine_sub_mode'] = 'main'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_routine_settings_sleep_time(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'routine_settings'
        fake_state.props['routine_sub_mode'] = 'sleep_time'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_routine_settings_morning_duration(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'routine_settings'
        fake_state.props['routine_sub_mode'] = 'morning_duration'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_ai_usage(self, fake_state):
        from dir.settingsDir import settingsDir
        from db import ai as ai_db
        ai_db.create_ai_tables()
        fake_state.props['settings_mode'] = 'ai_usage'
        result = settingsDir(fake_state)
        assert isinstance(result, str)
        assert 'AI' in result or 'расход' in result.lower()

    def test_ai_usage_period_switch(self, fake_state):
        from dir.settingsDir import settingsDir
        from db import ai as ai_db
        ai_db.create_ai_tables()
        fake_state.props['settings_mode'] = 'ai_usage'
        fake_state.currText = '7 дней'
        settingsDir(fake_state)
        assert fake_state.props.get('ai_usage_days') == 7

    def test_unknown_mode_falls_back(self, fake_state):
        """Unknown settings_mode → dispatcher resets to 'main'."""
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'totally_unknown'
        settingsDir(fake_state)
        assert fake_state.props['settings_mode'] == 'main'


class TestUserSettingsToggles:
    def test_skip_columns_toggle(self, fake_state):
        """Clicking the skip-columns button flips the user setting."""
        from dir.settingsDir import settingsDir
        import db

        fake_state.props['settings_mode'] = 'main'
        # default is 'true'
        initial = db.get_user_setting('skip_column_selection', 'true')

        # emulate click on the skip-columns button (label taken from header)
        from texts.textsLoader import get_header
        btn = get_header('settings', 'skip_columns') or '⊚ Пропуск колонок'
        fake_state.currText = btn
        settingsDir(fake_state)

        new_val = db.get_user_setting('skip_column_selection', 'true')
        assert new_val != initial

    def test_wake_time_set(self, fake_state):
        """Typing valid HH:MM in wake_time mode stores it."""
        from dir.settingsDir import settingsDir
        import db

        fake_state.props['settings_mode'] = 'wake_time'
        fake_state.currText = '07:30'
        settingsDir(fake_state)
        assert db.get_user_setting('wake_time') == '07:30'
        # returns to main after save
        assert fake_state.props['settings_mode'] == 'main'

    def test_wake_time_invalid_stays(self, fake_state):
        """Invalid time format doesn't save and doesn't leave the mode."""
        from dir.settingsDir import settingsDir
        import db

        fake_state.props['settings_mode'] = 'wake_time'
        fake_state.currText = 'not-a-time'
        settingsDir(fake_state)
        assert fake_state.props['settings_mode'] == 'wake_time'
