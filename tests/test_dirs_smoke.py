"""Smoke-тесты всех dir-экранов: ловят ImportError/AttributeError на пустом state.

Цель — защитная сетка против регрессий когда один файл рефакторится и ломает
импорт в другом. Если какой-то dir-экран (epg/invest/settings/game) зависел от
функции в allTasksDir.py по старому пути — тест упадёт с ImportError.
"""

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
    from db.routine import create_routine_columns_table
    from db.settings import migrate_user_settings
    create_recurring_rules_table()
    create_routine_columns_table()
    migrate_user_settings()

    s = BotState()
    s.bot = MagicMock()
    s.botLogic = _FakeBotLogic()
    return s


class TestImportsAllDirs:
    """Все dir-модули должны импортироваться."""

    def test_import_mainDir(self):
        from dir.mainDir import mainDir
        assert callable(mainDir)

    def test_import_allTasksDir(self):
        from dir.allTasksDir import allTasksDir
        assert callable(allTasksDir)

    def test_import_routineDir(self):
        from dir.routineDir import routineDir
        assert callable(routineDir)

    def test_import_epgDir(self):
        from dir.epgDir import epgDir
        assert callable(epgDir)

    def test_import_investDir(self):
        from dir.investDir import investDir
        assert callable(investDir)

    def test_import_settingsDir(self):
        from dir.settingsDir import settingsDir
        assert callable(settingsDir)

    def test_import_gameDir(self):
        from dir.gameDir import gameDir
        assert callable(gameDir)

    def test_dirs_registry_complete(self):
        """Box dirs должен содержать все ожидаемые экраны."""
        from dirs import dirs
        expected = {'main', 'allTasks', 'routine', 'epg', 'invest', 'settings', 'game'}
        actual = set(dirs.keys())
        assert expected == actual, f'missing: {expected - actual}, extra: {actual - expected}'


class TestBotStartup:
    """Имитация того что делает bot.py при старте — тяжёлые импорты и init."""

    def test_bot_imports_chain(self):
        """Все модули которые import'ятся в bot.py должны подтягиваться без ошибок."""
        from config import messageUtils, botLogic, keyboardUtils, botState, encodingUtils
        from config.reminderScheduler import ReminderScheduler, handle_acknowledge_callback
        from config.logger import get_logger
        import db
        assert callable(ReminderScheduler)
        assert callable(get_logger)


class TestDirCallsSmoke:
    """Вызов каждого dir с минимальным/дефолтным state — не должен падать."""

    def test_epgDir_default(self, fake_state):
        """epg — календарь, на пустой БД должен отдать что-то осмысленное."""
        from dir.epgDir import epgDir
        result = epgDir(fake_state)
        # result может быть str или None; главное — не exception
        assert result is None or isinstance(result, str)

    def test_investDir_default(self, fake_state):
        from dir.investDir import investDir
        from db.invest import create_invest_tables
        create_invest_tables()
        fake_state.props['invest_mode'] = 'main'
        result = investDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_settingsDir_default(self, fake_state):
        from dir.settingsDir import settingsDir
        fake_state.props['settings_mode'] = 'main'
        result = settingsDir(fake_state)
        assert result is None or isinstance(result, str)

    def test_gameDir_default(self, fake_state):
        from dir.gameDir import gameDir
        from db.game import create_game_tables
        create_game_tables()
        fake_state.props['game_mode'] = 'menu'
        result = gameDir(fake_state)
        assert result is None or isinstance(result, str)


class TestNoStaleImports:
    """Grep-style guard: никто не должен импортить функции из корня allTasksDir
    кроме самой allTasksDir (после рефакторинга helpers/ handlers — только они)."""

    def test_no_helper_imports_from_allTasksDir(self):
        import os, re
        root = os.path.join(os.path.dirname(__file__), '..', 'bot')
        stale = []
        # Всё кроме функции allTasksDir — помочники больше не живут в allTasksDir.py
        pattern = re.compile(
            r'from\s+dir\.allTasksDir\s+import\s+(?!allTasksDir\b)',
            re.M
        )
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != '__pycache__']
            for f in files:
                if not f.endswith('.py'):
                    continue
                p = os.path.join(dirpath, f)
                try:
                    src = open(p, encoding='utf-8').read()
                except Exception:
                    continue
                if pattern.search(src):
                    stale.append(p)
        assert not stale, f'stale imports from dir.allTasksDir: {stale}'

    def test_no_helper_imports_from_routineDir(self):
        import os, re
        root = os.path.join(os.path.dirname(__file__), '..', 'bot')
        stale = []
        pattern = re.compile(
            r'from\s+dir\.routineDir\s+import\s+(?!routineDir\b|_HANDLERS\b)',
            re.M
        )
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != '__pycache__']
            for f in files:
                if not f.endswith('.py'):
                    continue
                p = os.path.join(dirpath, f)
                try:
                    src = open(p, encoding='utf-8').read()
                except Exception:
                    continue
                if pattern.search(src):
                    stale.append(p)
        assert not stale, f'stale imports from dir.routineDir: {stale}'
