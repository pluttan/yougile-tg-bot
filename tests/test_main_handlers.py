"""Direct unit tests for main/ sub-handlers (quick_add, search, inbox).

These test the handler functions in isolation from the mainDir dispatcher —
same state-machine contract but skips menu rendering and AI fallback.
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
    create_recurring_rules_table()

    s = BotState()
    s.bot = MagicMock()
    s.botLogic = _FakeBotLogic()
    s.currDir = s.dirs.main
    return s


class TestQuickAdd:
    def test_shows_prompt_on_empty_input(self, fake_state):
        from dir.main.quick_add import handle_quick_add
        result = handle_quick_add(fake_state, '')
        assert isinstance(result, str)
        # quick_add renders its template — should be non-empty
        assert len(result) > 0

    def test_creates_task_on_text_input(self, fake_state):
        """Free-text in quick_add becomes a task in default inbox column."""
        from dir.main.quick_add import handle_quick_add
        import db

        handle_quick_add(fake_state, 'починить стул')
        inbox_tasks = db.get_inbox_tasks()
        titles = [t['title'] for t in inbox_tasks]
        assert 'починить стул' in titles
        # moves to inbox_detail
        assert fake_state.props['main_mode'] == 'inbox_detail'


class TestSearch:
    def test_empty_input_shows_prompt(self, fake_state):
        from dir.main.search import handle_search
        result = handle_search(fake_state, '')
        assert isinstance(result, str)
        assert 'Поиск' in result or 'поиск' in result.lower()

    def test_query_with_results_transitions_to_results(self, fake_state):
        from dir.main.search import handle_search
        from dir.main.quick_add import handle_quick_add

        handle_quick_add(fake_state, 'купить молоко')
        fake_state.props['main_mode'] = 'search'  # reset after quick_add moved us
        fake_state.currText = ''

        handle_search(fake_state, 'молоко')
        # found → transition to search_results
        assert fake_state.props['main_mode'] == 'search_results'
        assert 'search_results' in fake_state.props
        assert len(fake_state.props['search_results']) > 0

    def test_query_no_results_stays_in_search(self, fake_state):
        from dir.main.search import handle_search
        result = handle_search(fake_state, 'несуществующее')
        # no results → stay in search, show "nothing found"
        assert isinstance(result, str)
        assert 'не найдено' in result.lower()


class TestInboxHandler:
    def test_empty_inbox(self, fake_state):
        from dir.main.inbox import handle_inbox
        result = handle_inbox(fake_state, '')
        assert 'Нет задач' in result or 'ВХОДЯЩИЕ' in result

    def test_free_text_creates_task(self, fake_state):
        """Free text in inbox mode creates a task and jumps to detail."""
        from dir.main.inbox import handle_inbox
        import db

        handle_inbox(fake_state, 'выкинуть мусор')
        titles = [t['title'] for t in db.get_inbox_tasks()]
        assert 'выкинуть мусор' in titles
        assert fake_state.props['main_mode'] == 'inbox_detail'


class TestInboxPriority:
    def test_sets_priority(self, fake_state):
        from dir.main.inbox import handle_inbox, handle_inbox_priority
        import db

        handle_inbox(fake_state, 'важная задача')
        task_id = fake_state.props['inbox_task_id']

        fake_state.props['main_mode'] = 'inbox_priority'
        handle_inbox_priority(fake_state, 'A')

        task = db.get_task_full(task_id)
        assert task['priority'] == 'A'
        # returns to inbox_detail
        assert fake_state.props['main_mode'] == 'inbox_detail'

    def test_invalid_priority_ignored(self, fake_state):
        """Invalid priority letter doesn't save and stays on the screen."""
        from dir.main.inbox import handle_inbox, handle_inbox_priority

        handle_inbox(fake_state, 'задача')
        fake_state.props['main_mode'] = 'inbox_priority'
        handle_inbox_priority(fake_state, 'Z')  # invalid
        assert fake_state.props['main_mode'] == 'inbox_priority'


class TestInboxDeadline:
    def test_today_shortcut(self, fake_state):
        from datetime import date
        from dir.main.inbox import handle_inbox, handle_inbox_deadline
        import db

        handle_inbox(fake_state, 'позвонить')
        task_id = fake_state.props['inbox_task_id']

        fake_state.props['main_mode'] = 'inbox_deadline'
        handle_inbox_deadline(fake_state, 'Сегодня')

        task = db.get_task_full(task_id)
        assert task['deadline'] == date.today().strftime('%d.%m.%Y')
