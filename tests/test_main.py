"""Smoke-тесты для mainDir — ловим ImportError/AttributeError во всех mode-ветках."""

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
    s.currDir = s.dirs.main
    return s


def _create_inbox_task(cursor=None):
    """Создаёт inbox колонку + одну задачу; возвращает task_id."""
    from db.tasks import ensure_inbox_exists
    from db.connection import get_conn
    import uuid
    from datetime import datetime
    inbox_id = ensure_inbox_exists()
    task_id = str(uuid.uuid4())
    ts = int(datetime.now().timestamp() * 1000)
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO task (id, title, timestamp, columnId, archived, completed, priority)
            VALUES (?, ?, ?, ?, 0, 0, 'D')
        """, (task_id, 'Tинбокс-таск', ts, inbox_id))
        conn.commit()
    return task_id


class TestMainDir:
    def test_import_mainDir(self):
        from dir.mainDir import mainDir
        assert callable(mainDir)

    def test_default_menu(self, fake_state):
        from dir.mainDir import mainDir
        result = mainDir(fake_state)
        # menu возвращает строку с заголовком
        assert result is not None
        assert isinstance(result, str)

    def test_quick_add_prompt(self, fake_state):
        from dir.mainDir import mainDir
        fake_state.props['main_mode'] = 'quick_add'
        result = mainDir(fake_state)
        assert result is not None

    def test_inbox_empty(self, fake_state):
        from dir.mainDir import mainDir
        fake_state.props['main_mode'] = 'inbox'
        result = mainDir(fake_state)
        assert result is not None
        assert 'ВХОДЯЩИЕ' in result  # FormatUtils апперкейсит заголовки

    def test_inbox_with_task(self, fake_state):
        from dir.mainDir import mainDir
        _create_inbox_task()
        fake_state.props['main_mode'] = 'inbox'
        result = mainDir(fake_state)
        assert 'Tинбокс-таск' in result

    def test_inbox_detail_no_import_error(self, fake_state):
        """Ловит регрессию: 'from dir.allTasksDir import format_task_title'."""
        from dir.mainDir import mainDir
        task_id = _create_inbox_task()
        fake_state.props['main_mode'] = 'inbox_detail'
        fake_state.props['inbox_task_id'] = task_id
        # Не должно бросить ImportError/AttributeError
        result = mainDir(fake_state)
        assert result is not None

    def test_inbox_deadline_mode(self, fake_state):
        """inbox_deadline — календарь, не падает на empty state."""
        from dir.mainDir import mainDir
        task_id = _create_inbox_task()
        fake_state.props['main_mode'] = 'inbox_deadline'
        fake_state.props['inbox_task_id'] = task_id
        result = mainDir(fake_state)
        assert result is not None

    def test_inbox_priority_mode(self, fake_state):
        from dir.mainDir import mainDir
        task_id = _create_inbox_task()
        fake_state.props['main_mode'] = 'inbox_priority'
        fake_state.props['inbox_task_id'] = task_id
        result = mainDir(fake_state)
        assert result is not None

    def test_inbox_labels_mode(self, fake_state):
        from dir.mainDir import mainDir
        task_id = _create_inbox_task()
        fake_state.props['main_mode'] = 'inbox_labels'
        fake_state.props['inbox_task_id'] = task_id
        result = mainDir(fake_state)
        assert result is not None

    def test_search_prompt(self, fake_state):
        from dir.mainDir import mainDir
        fake_state.props['main_mode'] = 'search'
        result = mainDir(fake_state)
        assert result is not None

    def test_search_results_empty(self, fake_state):
        from dir.mainDir import mainDir
        fake_state.props['main_mode'] = 'search_results'
        fake_state.props['search_query'] = 'несуществующее'
        result = mainDir(fake_state)
        assert result is not None
