"""Unit tests for AI tool functions. They're called by Gemini automatically
via function-calling; here we exercise them directly against a tmp db to
guarantee each one parses inputs, dispatches to db.*, and returns a
human-readable string.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))


@pytest.fixture
def routine_db(tmp_db):
    from db.routine import create_routine_columns_table
    from db.recurring import create_recurring_rules_table
    from db.game import create_game_tables  # toggle_task touches game.add_game_move
    create_routine_columns_table()
    create_recurring_rules_table()
    create_game_tables()
    return tmp_db


class TestListColumns:
    def test_empty(self, routine_db):
        from config.ai_tools import list_routine_columns
        out = list_routine_columns()
        assert 'нет' in out.lower() or 'пусто' in out.lower()

    def test_with_columns(self, routine_db):
        from config.ai_tools import list_routine_columns, add_routine_column
        add_routine_column('утро')
        add_routine_column('вечер')
        out = list_routine_columns()
        assert 'утро' in out
        assert 'вечер' in out


class TestAddColumn:
    def test_creates(self, routine_db):
        from config.ai_tools import add_routine_column
        import db
        out = add_routine_column('утро')
        assert 'создала' in out.lower()
        cols = db.get_routine_columns()
        assert any(c['title'] == 'утро' for c in cols)

    def test_duplicate(self, routine_db):
        from config.ai_tools import add_routine_column
        add_routine_column('утро')
        out = add_routine_column('утро')
        assert 'уже' in out.lower()

    def test_empty_name(self, routine_db):
        from config.ai_tools import add_routine_column
        out = add_routine_column('')
        assert 'пустое' in out.lower() or 'нечего' in out.lower()


class TestRenameColumn:
    def test_renames(self, routine_db):
        from config.ai_tools import add_routine_column, rename_routine_column
        import db
        add_routine_column('утро')
        rename_routine_column('утро', 'morning')
        titles = [c['title'] for c in db.get_routine_columns()]
        assert 'morning' in titles
        assert 'утро' not in titles

    def test_not_found(self, routine_db):
        from config.ai_tools import rename_routine_column
        out = rename_routine_column('несуществующая', 'new')
        assert 'не найдена' in out.lower()


class TestDeleteColumn:
    def test_deletes_empty(self, routine_db):
        from config.ai_tools import add_routine_column, delete_routine_column
        import db
        add_routine_column('tmp')
        out = delete_routine_column('tmp')
        assert 'пустой' in out.lower() or 'удалила' in out.lower()
        titles = [c['title'] for c in db.get_routine_columns()]
        assert 'tmp' not in titles

    def test_not_found(self, routine_db):
        from config.ai_tools import delete_routine_column
        out = delete_routine_column('нет')
        assert 'не найдена' in out.lower()


class TestAddRoutineTask:
    def test_creates_with_rule(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task
        import db
        add_routine_column('утро')
        out = add_routine_task('зарядка', 'утро', rule='daily', priority='B')
        assert 'создала' in out.lower()
        tasks = db.get_all_recurring_tasks()
        task = next((t for t in tasks if t['title'] == 'зарядка'), None)
        assert task is not None
        assert task['rule_type'] == 'daily'
        assert task.get('priority') == 'B'

    def test_weekdays_rule(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task
        import db
        add_routine_column('утро')
        add_routine_task('бег', 'утро', rule='weekdays', rule_value='0,2,4')
        tasks = db.get_all_recurring_tasks()
        bег = next(t for t in tasks if t['title'] == 'бег')
        assert bег['rule_type'] == 'weekdays'
        assert bег['rule_value'] == '0,2,4'

    def test_column_not_found(self, routine_db):
        from config.ai_tools import add_routine_task
        out = add_routine_task('x', 'такой_нет')
        assert 'не найдена' in out.lower()


class TestListTasks:
    def test_all(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task, list_routine_tasks
        add_routine_column('утро')
        add_routine_task('зарядка', 'утро')
        add_routine_task('душ', 'утро')
        out = list_routine_tasks()
        assert 'зарядка' in out
        assert 'душ' in out

    def test_filter_by_column(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task, list_routine_tasks
        add_routine_column('утро')
        add_routine_column('вечер')
        add_routine_task('зарядка', 'утро')
        add_routine_task('чтение', 'вечер')
        out_m = list_routine_tasks('утро')
        assert 'зарядка' in out_m
        assert 'чтение' not in out_m


class TestToggleAndDelete:
    def test_toggle(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task, toggle_task
        import db
        add_routine_column('утро')
        add_routine_task('зарядка', 'утро')
        toggle_task('зарядка')
        tasks = db.get_all_recurring_tasks()
        t = next(t for t in tasks if t['title'] == 'зарядка')
        assert t['completed']

    def test_delete(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task, delete_task
        import db
        add_routine_column('утро')
        add_routine_task('тест', 'утро')
        delete_task('тест')
        tasks = db.get_all_recurring_tasks()
        assert not any(t['title'] == 'тест' for t in tasks)

    def test_fuzzy_match(self, routine_db):
        """Partial title match (case-insensitive substring)."""
        from config.ai_tools import add_routine_column, add_routine_task, toggle_task
        import db
        add_routine_column('утро')
        add_routine_task('почистить зубы', 'утро')
        toggle_task('зубы')  # частичное совпадение
        tasks = db.get_all_recurring_tasks()
        t = next(t for t in tasks if 'зубы' in t['title'])
        assert t['completed']


class TestSetRule:
    def test_changes_rule(self, routine_db):
        from config.ai_tools import add_routine_column, add_routine_task, set_task_rule
        import db
        add_routine_column('утро')
        add_routine_task('зарядка', 'утро', rule='daily')
        set_task_rule('зарядка', 'weekly')
        tasks = db.get_all_recurring_tasks()
        t = next(t for t in tasks if t['title'] == 'зарядка')
        assert t['rule_type'] == 'weekly'


class TestPendingTasks:
    def test_lists_only_pending(self, routine_db):
        from config.ai_tools import (
            add_routine_column, add_routine_task,
            toggle_task, list_pending_routine_tasks,
        )
        add_routine_column('утро')
        add_routine_task('зарядка', 'утро')
        add_routine_task('душ', 'утро')
        add_routine_task('медитация', 'утро')
        toggle_task('душ')  # ✓
        out = list_pending_routine_tasks()
        assert 'зарядка' in out
        assert 'медитация' in out
        assert 'душ' not in out  # завершённая не должна попасть
        assert 'осталось 2' in out.lower()

    def test_all_done(self, routine_db):
        from config.ai_tools import (
            add_routine_column, add_routine_task,
            toggle_task, list_pending_routine_tasks,
        )
        add_routine_column('утро')
        add_routine_task('зарядка', 'утро')
        toggle_task('зарядка')
        out = list_pending_routine_tasks()
        assert 'выполнено' in out.lower() or 'ничего не осталось' in out.lower()

    def test_filter_by_column(self, routine_db):
        from config.ai_tools import (
            add_routine_column, add_routine_task,
            list_pending_routine_tasks,
        )
        add_routine_column('утро')
        add_routine_column('вечер')
        add_routine_task('зарядка', 'утро')
        add_routine_task('чтение', 'вечер')
        out = list_pending_routine_tasks('утро')
        assert 'зарядка' in out
        assert 'чтение' not in out


class TestInboxTask:
    def test_creates_in_inbox(self, tmp_db):
        from config.ai_tools import create_inbox_task
        import db
        out = create_inbox_task('купить молоко', priority='A')
        assert 'добавила' in out.lower()
        # задача должна быть в default inbox column
        inbox_id = db.get_default_inbox_column()
        assert inbox_id is not None


class TestSearchTasks:
    def test_finds(self, tmp_db):
        from config.ai_tools import create_inbox_task, search_tasks
        create_inbox_task('купить молоко')
        create_inbox_task('купить хлеб')
        out = search_tasks('купить')
        assert 'молоко' in out
        assert 'хлеб' in out

    def test_no_results(self, tmp_db):
        from config.ai_tools import search_tasks
        out = search_tasks('несуществующее_слово')
        assert 'ничего' in out.lower() or 'не нашла' in out.lower()

    def test_empty_query(self, tmp_db):
        from config.ai_tools import search_tasks
        out = search_tasks('')
        assert 'пустой' in out.lower()
