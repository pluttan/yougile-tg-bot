"""Smoke tests for the AI layer (Gemini/Шики).

Tests run without a real API key — they verify imports, tool schemas,
persona loading, and db history operations. Live API calls are covered
by a separate manual script, not pytest, to keep CI deterministic.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))


class TestImports:
    def test_import_ai(self):
        from config import ai
        assert callable(ai.ask)
        assert callable(ai.is_enabled)

    def test_import_ai_tools(self):
        from config import ai_tools
        assert len(ai_tools.ALL_TOOLS) == 14
        names = [t.__name__ for t in ai_tools.ALL_TOOLS]
        # routine core
        for n in ('list_routine_columns', 'list_routine_tasks', 'list_pending_routine_tasks',
                  'add_routine_task', 'toggle_task', 'delete_task', 'set_task_rule',
                  'get_routine_stats'):
            assert n in names, f'missing: {n}'
        # column management + inbox + global search
        for n in ('add_routine_column', 'rename_routine_column', 'delete_routine_column',
                  'create_inbox_task', 'search_tasks'):
            assert n in names, f'missing: {n}'
        # self-report usage
        assert 'get_ai_usage' in names

    def test_import_db_ai(self):
        from db import ai as ai_db
        assert callable(ai_db.save_message)
        assert callable(ai_db.get_live_history)
        assert callable(ai_db.needs_compaction)


class TestStripMarkdown:
    """Markdown artefacts don't render inside telegram <code> — strip before send."""

    def test_bold(self):
        from config.ai import _strip_markdown
        assert _strip_markdown('**жирный**') == 'жирный'
        assert _strip_markdown('__жирный__') == 'жирный'

    def test_italic(self):
        from config.ai import _strip_markdown
        assert _strip_markdown('*курсив*') == 'курсив'
        assert _strip_markdown('_курсив_') == 'курсив'

    def test_code(self):
        from config.ai import _strip_markdown
        assert _strip_markdown('`foo`') == 'foo'
        assert _strip_markdown('```py\ncode\n```') == 'code'

    def test_headings(self):
        from config.ai import _strip_markdown
        assert _strip_markdown('# Заголовок') == 'Заголовок'
        assert _strip_markdown('### Тройной') == 'Тройной'

    def test_bullets(self):
        from config.ai import _strip_markdown
        out = _strip_markdown('- первый\n- второй')
        assert '• первый' in out
        assert '• второй' in out

    def test_preserves_plain(self):
        from config.ai import _strip_markdown
        assert _strip_markdown('просто текст без маркдауна') == 'просто текст без маркдауна'

    def test_mixed(self):
        from config.ai import _strip_markdown
        out = _strip_markdown('**привет** андрей, попробовал `код` и *курсив*')
        assert '**' not in out
        assert '`' not in out
        assert 'привет' in out
        assert 'код' in out


class TestPersona:
    def test_shiki_dir_exists(self):
        from config.ai import _SHIKI_DIR, _PERSONA_FILES
        assert _SHIKI_DIR.exists(), f'missing: {_SHIKI_DIR}'
        for name in _PERSONA_FILES:
            assert (_SHIKI_DIR / name).exists(), f'missing file: {name}'

    def test_persona_loads(self):
        from config.ai import _load_persona
        text = _load_persona()
        assert 'Шики' in text
        assert 'кошкодевочка' in text.lower()
        # Bot-specific context должен добавляться
        assert 'telegram' in text.lower()


class TestToolDocstrings:
    """Gemini reads docstrings to build tool schemas — they must be non-empty."""
    def test_all_tools_have_docstrings(self):
        from config.ai_tools import ALL_TOOLS
        for tool in ALL_TOOLS:
            assert tool.__doc__, f'{tool.__name__} missing docstring'
            assert len(tool.__doc__.strip()) > 20, f'{tool.__name__} docstring too short'


class TestDBOperations:
    def test_save_and_load(self, tmp_db):
        from db import ai as ai_db
        ai_db.create_ai_tables()
        ai_db.save_message(chat_id=1, role='user', content='привет')
        ai_db.save_message(chat_id=1, role='model', content='привет, как дела')
        history = ai_db.get_live_history(1)
        assert len(history) == 2
        assert history[0]['role'] == 'user'
        assert history[1]['role'] == 'model'

    def test_compaction_threshold(self, tmp_db):
        from db import ai as ai_db
        ai_db.create_ai_tables()
        assert not ai_db.needs_compaction(1)
        # threshold is 40 — so 41 should trigger
        for i in range(ai_db.COMPACT_THRESHOLD + 1):
            ai_db.save_message(chat_id=1, role='user', content=f'msg {i}')
        assert ai_db.needs_compaction(1)

    def test_apply_compaction(self, tmp_db):
        from db import ai as ai_db
        ai_db.create_ai_tables()
        ids = [ai_db.save_message(1, 'user', f'm{i}') for i in range(5)]
        ai_db.apply_compaction(1, 'сводка трёх первых', ids[2])
        # after compaction: first 3 marked in_summary=1, last 2 still live
        assert len(ai_db.get_live_history(1)) == 2
        assert ai_db.get_summary(1) == 'сводка трёх первых'

    def test_reset(self, tmp_db):
        from db import ai as ai_db
        ai_db.create_ai_tables()
        ai_db.save_message(1, 'user', 'x')
        ai_db.apply_compaction(1, 'smry', 1)
        ai_db.reset(1)
        assert len(ai_db.get_live_history(1)) == 0
        assert ai_db.get_summary(1) is None


class TestDisabledFallback:
    """When GEMINI_API_KEY is absent, ask() must return None cleanly."""
    def test_ask_returns_none_without_key(self, monkeypatch):
        monkeypatch.delenv('GEMINI_API_KEY', raising=False)
        monkeypatch.delenv('GOOGLE_API_KEY', raising=False)
        from config import ai
        assert ai.is_enabled() is False
        assert ai.ask(chat_id=1, user_text='hi') is None


class TestUsageTracking:
    def test_record_and_aggregate(self, tmp_db):
        from db import ai as ai_db
        ai_db.create_ai_tables()

        class FakeUsage:
            prompt_token_count = 100
            candidates_token_count = 50
            thoughts_token_count = 10
            cached_content_token_count = 0
            tool_use_prompt_token_count = 5
            total_token_count = 165

        ai_db.record_usage(chat_id=1, model='gemini-2.5-flash', usage=FakeUsage())
        ai_db.record_usage(chat_id=1, model='gemini-2.5-flash', usage=FakeUsage())

        stats = ai_db.get_usage_stats(days=1)
        assert stats['requests'] == 2
        assert stats['prompt_tokens'] == 200
        assert stats['candidates_tokens'] == 100
        assert stats['thoughts_tokens'] == 20
        assert stats['tool_use_tokens'] == 10
        assert stats['total_tokens'] == 330
        assert stats['requests_today'] == 2

    def test_record_handles_none(self, tmp_db):
        """Missing usage metadata shouldn't crash."""
        from db import ai as ai_db
        ai_db.create_ai_tables()
        ai_db.record_usage(chat_id=1, model='x', usage=None)
        stats = ai_db.get_usage_stats(days=1)
        assert stats['requests'] == 1
        assert stats['total_tokens'] == 0

    def test_record_dict_usage(self, tmp_db):
        """Dict-shaped usage also works."""
        from db import ai as ai_db
        ai_db.create_ai_tables()
        ai_db.record_usage(chat_id=1, model='x', usage={
            'prompt_token_count': 42,
            'total_token_count': 42,
        })
        stats = ai_db.get_usage_stats(days=1)
        assert stats['prompt_tokens'] == 42


class TestLimits:
    def test_known_models(self):
        from config.ai_limits import get_limits
        limits = get_limits('gemini-2.5-flash')
        assert limits is not None
        assert limits['rpm'] > 0
        assert limits['rpd'] > 0
        assert limits['tpm'] > 0

    def test_prefix_match(self):
        """Preview/dated variants match on prefix."""
        from config.ai_limits import get_limits
        assert get_limits('gemini-2.5-flash-preview-0514') is not None

    def test_unknown_returns_none(self):
        from config.ai_limits import get_limits
        assert get_limits('claude-opus-4-7') is None


class TestUsageTool:
    def test_usage_tool_renders(self, tmp_db):
        from db import ai as ai_db
        from config.ai_tools import get_ai_usage
        ai_db.create_ai_tables()

        class U:
            prompt_token_count = 100
            candidates_token_count = 50
            total_token_count = 150

        ai_db.record_usage(chat_id=1, model='gemini-2.5-flash', usage=U())
        out = get_ai_usage(days=1)
        assert 'запросов' in out.lower() or 'токенов' in out.lower()
        assert '150' in out or '100' in out


class TestRetryLogic:
    """_is_retryable classifies exceptions correctly."""

    def test_503_retryable(self):
        from config.ai import _is_retryable
        assert _is_retryable(Exception('503 UNAVAILABLE'))
        assert _is_retryable(Exception('Service temporarily unavailable'))

    def test_429_NOT_retryable(self):
        """429 на free tier обычно суточный лимит — retry не помогает."""
        from config.ai import _is_retryable
        assert not _is_retryable(Exception('429 RATE_LIMIT exceeded'))
        assert not _is_retryable(Exception('429 RESOURCE_EXHAUSTED'))

    def test_504_retryable(self):
        from config.ai import _is_retryable
        assert _is_retryable(Exception('504 DEADLINE_EXCEEDED'))

    def test_400_not_retryable(self):
        from config.ai import _is_retryable
        assert not _is_retryable(Exception('400 INVALID_ARGUMENT'))

    def test_auth_not_retryable(self):
        from config.ai import _is_retryable
        assert not _is_retryable(Exception('PERMISSION_DENIED'))

    def test_retry_config_shape(self):
        """_RETRY_DELAYS produces 3 attempts total with backoff."""
        from config.ai import _RETRY_DELAYS
        # 1 initial + N retries
        assert len(_RETRY_DELAYS) >= 1
        # monotonically non-decreasing delays (backoff)
        assert list(_RETRY_DELAYS) == sorted(_RETRY_DELAYS)
