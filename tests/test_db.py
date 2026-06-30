import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))


class TestProjects:
    def test_create_project(self, tmp_db):
        from db.tasks import create_project
        pid = create_project('Тестовый проект')
        assert pid is not None
        assert isinstance(pid, str)
        assert len(pid) == 36  # UUID

    def test_rename_project(self, tmp_db):
        from db.tasks import create_project, rename_project
        from db.connection import get_conn
        pid = create_project('Старое имя')
        rename_project(pid, 'Новое имя')
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title FROM projects WHERE id = ?", (pid,))
            row = cursor.fetchone()
        assert row[0] == 'Новое имя'


class TestBoards:
    def test_create_board(self, tmp_db):
        from db.tasks import create_project, create_board
        pid = create_project('Проект')
        bid = create_board('Доска', pid)
        assert bid is not None
        assert len(bid) == 36

    def test_rename_board(self, tmp_db):
        from db.tasks import create_project, create_board, rename_board
        from db.connection import get_conn
        pid = create_project('Проект')
        bid = create_board('Старая', pid)
        rename_board(bid, 'Новая')
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title FROM board WHERE id = ?", (bid,))
            row = cursor.fetchone()
        assert row[0] == 'Новая'


class TestColumns:
    def test_create_column(self, tmp_db):
        from db.tasks import create_project, create_board, create_column
        pid = create_project('Проект')
        bid = create_board('Доска', pid)
        cid = create_column('Колонка', bid)
        assert cid is not None
        assert len(cid) == 36

    def test_rename_column(self, tmp_db):
        from db.tasks import create_project, create_board, create_column, rename_column
        from db.connection import get_conn
        pid = create_project('Проект')
        bid = create_board('Доска', pid)
        cid = create_column('Старая', bid)
        rename_column(cid, 'Новая')
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title FROM column WHERE id = ?", (cid,))
            row = cursor.fetchone()
        assert row[0] == 'Новая'


class TestTasks:
    def _create_structure(self):
        from db.tasks import create_project, create_board, create_column
        pid = create_project('Проект')
        bid = create_board('Доска', pid)
        cid = create_column('Колонка', bid)
        return pid, bid, cid

    def _insert_task(self, column_id, title='Задача', priority='D'):
        import uuid
        from datetime import datetime
        from db.connection import get_conn
        task_id = str(uuid.uuid4())
        ts = int(datetime.now().timestamp() * 1000)
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO task (id, title, timestamp, columnId, archived, completed, priority)
                VALUES (?, ?, ?, ?, 0, 0, ?)
            """, (task_id, title, ts, column_id, priority))
            conn.commit()
        return task_id

    def test_get_task_full(self, tmp_db):
        from db.tasks import get_task_full
        _, _, cid = self._create_structure()
        tid = self._insert_task(cid, 'Тестовая задача', 'A')
        task = get_task_full(tid)
        assert task is not None
        assert task['title'] == 'Тестовая задача'
        assert task['priority'] == 'A'
        assert task['completed'] == 0

    def test_get_task_full_not_found(self, tmp_db):
        from db.tasks import get_task_full
        task = get_task_full('nonexistent-id')
        assert task is None

    def test_move_task_to_column(self, tmp_db):
        from db.tasks import get_task_full, move_task_to_column, create_project, create_board, create_column
        pid, bid, cid1 = self._create_structure()
        cid2 = create_column('Колонка 2', bid)
        tid = self._insert_task(cid1)
        move_task_to_column(tid, cid2)
        task = get_task_full(tid)
        assert task['column_id'] == cid2

    def test_search_tasks(self, tmp_db):
        from db.tasks import search_tasks
        _, _, cid = self._create_structure()
        self._insert_task(cid, 'Купить молоко')
        self._insert_task(cid, 'Купить хлеб')
        self._insert_task(cid, 'Позвонить врачу')
        results = search_tasks('Купить')
        assert len(results) == 2
        titles = [r['title'] for r in results]
        assert 'Купить молоко' in titles
        assert 'Купить хлеб' in titles

    def test_search_tasks_no_results(self, tmp_db):
        results = search_tasks('несуществующее')
        assert len(results) == 0


def search_tasks(query):
    from db.tasks import search_tasks as st
    return st(query)


class TestColumnPath:
    def test_get_column_path(self, tmp_db):
        from db.tasks import create_project, create_board, create_column, get_column_path
        pid = create_project('МойПроект')
        bid = create_board('МояДоска', pid)
        cid = create_column('МояКолонка', bid)
        path = get_column_path(cid)
        assert path == 'МойПроект/МояДоска/МояКолонка'

    def test_find_column_by_path(self, tmp_db):
        from db.tasks import create_project, create_board, create_column, find_column_by_path
        pid = create_project('П')
        bid = create_board('Д', pid)
        cid = create_column('К', bid)
        found = find_column_by_path('П/Д/К')
        assert found == cid

    def test_find_column_by_path_not_found(self, tmp_db):
        from db.tasks import find_column_by_path
        found = find_column_by_path('Нет/Такого/Пути')
        assert found is None

    def test_find_column_invalid_path(self, tmp_db):
        from db.tasks import find_column_by_path
        assert find_column_by_path('одна_часть') is None
        assert find_column_by_path('две/части') is None


class TestInbox:
    def test_ensure_inbox_exists(self, tmp_db):
        from db.tasks import ensure_inbox_exists, find_column_by_path
        cid = ensure_inbox_exists()
        assert cid is not None
        found = find_column_by_path('~/~/~')
        assert found == cid

    def test_get_default_inbox_column(self, tmp_db):
        from db.tasks import get_default_inbox_column
        cid = get_default_inbox_column()
        assert cid is not None

    def test_inbox_idempotent(self, tmp_db):
        from db.tasks import ensure_inbox_exists
        cid1 = ensure_inbox_exists()
        cid2 = ensure_inbox_exists()
        assert cid1 == cid2


class TestLabels:
    def test_create_label(self, tmp_db):
        from db.labels import create_label
        lid = create_label('баг')
        assert lid is not None
        assert isinstance(lid, int)

    def test_create_duplicate_label(self, tmp_db):
        from db.labels import create_label
        lid1 = create_label('баг')
        lid2 = create_label('баг')
        assert lid1 == lid2

    def test_get_all_labels(self, tmp_db):
        from db.labels import create_label, get_all_labels
        create_label('альфа')
        create_label('бета')
        labels = get_all_labels()
        names = [l['name'] for l in labels]
        assert 'альфа' in names
        assert 'бета' in names

    def test_delete_label(self, tmp_db):
        from db.labels import create_label, delete_label, get_all_labels
        lid = create_label('удалить')
        delete_label(lid)
        labels = get_all_labels()
        names = [l['name'] for l in labels]
        assert 'удалить' not in names

    def test_get_label_by_name(self, tmp_db):
        from db.labels import create_label, get_label_by_name
        create_label('поиск')
        label = get_label_by_name('поиск')
        assert label is not None
        assert label['name'] == 'поиск'

    def test_get_label_by_name_not_found(self, tmp_db):
        from db.labels import get_label_by_name
        label = get_label_by_name('нет_такого')
        assert label is None

    def test_task_labels(self, tmp_db):
        from db.labels import create_label, add_task_label, get_task_labels, remove_task_label
        lid1 = create_label('метка1')
        lid2 = create_label('метка2')
        add_task_label('task-123', lid1)
        add_task_label('task-123', lid2)
        labels = get_task_labels('task-123')
        assert len(labels) == 2
        remove_task_label('task-123', lid1)
        labels = get_task_labels('task-123')
        assert len(labels) == 1
        assert labels[0]['name'] == 'метка2'


class TestExport:
    def test_export_json(self, tmp_db):
        import json
        from db.tasks import create_project, create_board, create_column, export_tasks_json
        pid = create_project('Экспорт')
        bid = create_board('Доска', pid)
        create_column('Колонка', bid)
        result = export_tasks_json()
        data = json.loads(result)
        assert 'projects' in data
        assert 'boards' in data
        assert 'columns' in data
        assert 'tasks' in data
        assert 'exported_at' in data
        assert len(data['projects']) >= 1
