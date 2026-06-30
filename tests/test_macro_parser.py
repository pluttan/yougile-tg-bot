import sys
import os
import pytest
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bot'))

from config.macroParser import MacroParser


class TestParseBasic:
    def test_empty_string(self):
        result = MacroParser.parse('')
        assert result['title'] == ''
        assert result['priority'] is None
        assert result['completed'] is None
        assert result['labels'] == []
        assert result['deadline'] is None
        assert result['path'] is None
        assert result['description'] is None

    def test_none_input(self):
        result = MacroParser.parse(None)
        assert result['title'] == ''

    def test_plain_text(self):
        result = MacroParser.parse('Купить молоко')
        assert result['title'] == 'Купить молоко'
        assert result['priority'] is None

    def test_whitespace_normalization(self):
        result = MacroParser.parse('  много   пробелов  ')
        assert result['title'] == 'много пробелов'


class TestPriority:
    def test_priority_a_latin(self):
        result = MacroParser.parse('Задача +A')
        assert result['priority'] == 'A'
        assert result['title'] == 'Задача'

    def test_priority_b_latin_lower(self):
        result = MacroParser.parse('Задача +b')
        assert result['priority'] == 'B'

    def test_priority_cyrillic(self):
        result = MacroParser.parse('Задача +А')
        assert result['priority'] == 'A'

    def test_priority_cyrillic_lower(self):
        result = MacroParser.parse('Задача +б')
        assert result['priority'] == 'B'

    def test_priority_v_cyrillic(self):
        result = MacroParser.parse('Задача +В')
        assert result['priority'] == 'C'

    def test_priority_g_cyrillic(self):
        result = MacroParser.parse('Задача +г')
        assert result['priority'] == 'D'

    def test_priority_in_middle(self):
        result = MacroParser.parse('Сделать +A быстро')
        assert result['priority'] == 'A'
        assert result['title'] == 'Сделать быстро'


class TestCompleted:
    def test_completed_lower(self):
        result = MacroParser.parse('Задача +o')
        assert result['completed'] is True
        assert result['title'] == 'Задача'

    def test_completed_upper(self):
        result = MacroParser.parse('Задача +O')
        assert result['completed'] is True

    def test_no_completed(self):
        result = MacroParser.parse('Задача')
        assert result['completed'] is None


class TestLabels:
    def test_single_label(self):
        result = MacroParser.parse('Задача +xбаг')
        assert result['labels'] == ['баг']
        assert result['title'] == 'Задача'

    def test_multiple_labels(self):
        result = MacroParser.parse('Задача +xбаг +xсрочно')
        assert 'баг' in result['labels']
        assert 'срочно' in result['labels']
        assert len(result['labels']) == 2

    def test_no_labels(self):
        result = MacroParser.parse('Задача')
        assert result['labels'] == []


class TestDeadline:
    def test_today(self):
        result = MacroParser.parse('Задача +tСегодня')
        expected = date.today().strftime('%d.%m.%Y')
        assert result['deadline'] == expected

    def test_today_lower(self):
        result = MacroParser.parse('Задача +tсегодня')
        expected = date.today().strftime('%d.%m.%Y')
        assert result['deadline'] == expected

    def test_tomorrow(self):
        result = MacroParser.parse('Задача +tЗавтра')
        expected = (date.today() + timedelta(days=1)).strftime('%d.%m.%Y')
        assert result['deadline'] == expected

    def test_week(self):
        result = MacroParser.parse('Задача +tНеделя')
        expected = (date.today() + timedelta(days=7)).strftime('%d.%m.%Y')
        assert result['deadline'] == expected

    def test_week_accusative(self):
        result = MacroParser.parse('Задача +tНеделю')
        expected = (date.today() + timedelta(days=7)).strftime('%d.%m.%Y')
        assert result['deadline'] == expected

    def test_full_datetime(self):
        result = MacroParser.parse('Задача +t15.06.2026,14:30')
        assert result['deadline'] == '15.06.2026 14:30'

    def test_date_with_year(self):
        result = MacroParser.parse('Задача +t15.06.2026')
        assert result['deadline'] == '15.06.2026'

    def test_date_with_short_year(self):
        result = MacroParser.parse('Задача +t15.06.26')
        assert result['deadline'] == '15.06.2026'

    def test_date_time_no_year(self):
        result = MacroParser.parse('Задача +t15.12,10:00')
        today = date.today()
        target = date(today.year, 12, 15)
        year = today.year if target >= today else today.year + 1
        assert result['deadline'] == f'15.12.{year} 10:00'

    def test_date_only(self):
        result = MacroParser.parse('Задача +t25.12')
        today = date.today()
        target = date(today.year, 12, 25)
        year = today.year if target >= today else today.year + 1
        assert result['deadline'] == f'25.12.{year}'

    def test_no_deadline(self):
        result = MacroParser.parse('Задача')
        assert result['deadline'] is None


class TestPath:
    def test_path(self):
        result = MacroParser.parse('Задача +pпроект/доска/колонка')
        assert result['path'] == 'проект/доска/колонка'
        assert result['title'] == 'Задача'

    def test_no_path(self):
        result = MacroParser.parse('Задача')
        assert result['path'] is None


class TestDescription:
    def test_description_with_priority(self):
        # +d без отдельного приоритета перехватывается как priority=D,
        # поэтому описание работает только когда приоритет задан явно
        result = MacroParser.parse('Задача +A +d Подробное описание')
        assert result['description'] == 'Подробное описание'
        assert result['priority'] == 'A'
        assert result['title'] == 'Задача'

    def test_description_stops_at_macro(self):
        result = MacroParser.parse('+A Задача +d описание +xметка')
        assert result['description'] == 'описание'

    def test_d_alone_is_priority(self):
        # +d без другого приоритета = приоритет D
        result = MacroParser.parse('Задача +d')
        assert result['priority'] == 'D'
        assert result['description'] is None

    def test_no_description(self):
        result = MacroParser.parse('Задача')
        assert result['description'] is None


class TestCombined:
    def test_all_macros(self):
        result = MacroParser.parse('Купить молоко +A +tЗавтра +xмагазин +d не забыть сдачу')
        assert result['title'] == 'Купить молоко'
        assert result['priority'] == 'A'
        assert result['deadline'] == (date.today() + timedelta(days=1)).strftime('%d.%m.%Y')
        assert 'магазин' in result['labels']
        assert result['description'] == 'не забыть сдачу'

    def test_priority_and_completed(self):
        result = MacroParser.parse('Задача +B +o')
        assert result['priority'] == 'B'
        assert result['completed'] is True
        assert result['title'] == 'Задача'


class TestFormatPriority:
    def test_priority_a_uppercase(self):
        assert MacroParser.format_priority('задача', 'A') == 'ЗАДАЧА'

    def test_priority_b_unchanged(self):
        assert MacroParser.format_priority('Задача', 'B') == 'Задача'

    def test_priority_none_unchanged(self):
        assert MacroParser.format_priority('Задача', None) == 'Задача'


class TestPrioritySortKey:
    def test_sort_order(self):
        assert MacroParser.priority_sort_key('A') == 0
        assert MacroParser.priority_sort_key('B') == 1
        assert MacroParser.priority_sort_key('C') == 2
        assert MacroParser.priority_sort_key('D') == 3
        assert MacroParser.priority_sort_key(None) == 3

    def test_unknown_priority(self):
        assert MacroParser.priority_sort_key('Z') == 3
