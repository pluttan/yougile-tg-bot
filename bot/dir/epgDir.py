import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import requests
from datetime import datetime, date
from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from config.messageUtils import MessageUtils
from config.botConfig import BotConfig
from config.logger import get_logger
from texts.textsLoader import get_storytale, get_background, get_header
import db

log = get_logger('epgDir')


def _t(key, **kwargs):
    """Получает текст из секции epg."""
    return get_header('epg', key, **kwargs)


def _get_template(name):
    """Получает шаблон-массив из секции epg.templates."""
    templates = get_header('epg', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _render_template(name, **kwargs):
    """Рендерит шаблон с подстановкой значений."""
    template = _get_template(name)
    blocks = []
    for block in template:
        if isinstance(block, str):
            try:
                lines = block.split('\n')
                rendered_lines = []
                for line in lines:
                    rendered = line.format(**kwargs)
                    if rendered.strip():
                        rendered_lines.append(rendered)
                if rendered_lines:
                    blocks.append('\n'.join(rendered_lines))
            except KeyError:
                pass
    return blocks


def _get_months():
    """Получает названия месяцев из локализации."""
    months = get_header('months')
    if isinstance(months, list) and len(months) == 12:
        return months
    return [
        'January', 'February', 'March', 'April', 'May', 'June',
        'July', 'August', 'September', 'October', 'November', 'December'
    ]


def get_month_screenshot(data, output_path='output.png'):
    """Генерирует скриншот месячного календаря."""
    try:
        url = f'http://localhost:3001/screenshot?data={json.dumps(data)}'
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with open(output_path, 'wb') as f:
            f.write(response.content)
        return True
    except requests.exceptions.RequestException as e:
        log.error(f"EPG error: {e}")
        return False


def get_year_screenshot(data, output_path='output.png'):
    """Генерирует скриншот годового графика."""
    try:
        url = f'http://localhost:3001/screenshot-year?data={json.dumps(data)}'
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with open(output_path, 'wb') as f:
            f.write(response.content)
        return True
    except requests.exceptions.RequestException as e:
        log.error(f"EPG error: {e}")
        return False


def get_tasks_by_day_month(cursor, year, month):
    """Получает статистику задач по дням месяца."""
    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1)
    else:
        end_date = datetime(year, month + 1, 1)
    
    start_ts = int(start_date.timestamp() * 1000)
    end_ts = int(end_date.timestamp() * 1000)
    
    cursor.execute("""
        SELECT 
            date(timestamp / 1000, 'unixepoch', 'localtime') as task_date,
            completed
        FROM task 
        WHERE timestamp >= ? AND timestamp < ? AND archived = 0
    """, (start_ts, end_ts))
    
    tasks = cursor.fetchall()
    
    days_stats = {}
    for task_date_str, completed in tasks:
        if task_date_str:
            day = int(task_date_str.split('-')[2])
            if day not in days_stats:
                days_stats[day] = {'total': 0, 'completed': 0}
            days_stats[day]['total'] += 1
            if completed:
                days_stats[day]['completed'] += 1
    
    days_percent = {}
    for day, stats in days_stats.items():
        if stats['total'] > 0:
            days_percent[day] = round(stats['completed'] / stats['total'] * 100)
    
    return days_percent, days_stats


def get_tasks_by_day_year(cursor, year):
    """Получает статистику задач по дням года."""
    start_date = datetime(year, 1, 1)
    end_date = datetime(year + 1, 1, 1)
    
    start_ts = int(start_date.timestamp() * 1000)
    end_ts = int(end_date.timestamp() * 1000)
    
    cursor.execute("""
        SELECT 
            date(timestamp / 1000, 'unixepoch', 'localtime') as task_date,
            completed
        FROM task 
        WHERE timestamp >= ? AND timestamp < ? AND archived = 0
    """, (start_ts, end_ts))
    
    tasks = cursor.fetchall()
    
    days_stats = {}
    for task_date_str, completed in tasks:
        if task_date_str:
            if task_date_str not in days_stats:
                days_stats[task_date_str] = {'total': 0, 'completed': 0}
            days_stats[task_date_str]['total'] += 1
            if completed:
                days_stats[task_date_str]['completed'] += 1
    
    days_percent = {}
    for date_str, stats in days_stats.items():
        if stats['total'] > 0:
            days_percent[date_str] = round(stats['completed'] / stats['total'] * 100)
    
    return days_percent, days_stats


def epgDir(state):
    """Директория для генерации графика выполнения задач."""
    
    view_mode = state.props.get('epg_view', 'menu')
    
    # === МЕНЮ ВЫБОРА ===
    if view_mode == 'menu':
        keys = [_t('month_option'), _t('year_option')]
        KeyboardUtils.genkeys(state, keys)
        
        if state.currText == keys[0]:
            state.props['epg_view'] = 'month'
            state.botLogic.tcd()
            return None
        elif state.currText == keys[1]:
            state.props['epg_view'] = 'year'
            state.botLogic.tcd()
            return None
        
        story = get_storytale('epg', 'menu')
        state.setScreen('epg_menu')
        
        blocks = _render_template('menu',
            title=_t('title'),
            story='\n'.join(story) if story else '',
            month_desc=_t('month_desc'),
            year_desc=_t('year_desc')
        )
        return '\n'.join(FormatUtils.format(blocks))
    
    with db.get_conn() as conn:
        cursor = conn.cursor()
        today = date.today()

        # === МЕСЯЧНЫЙ ВИД ===
        if view_mode == 'month':
            # Проверяем переход на годовой график ДО генерации
            if state.currText == _t('year_graph'):
                state.props['epg_view'] = 'year'
                state.botLogic.tcd()
                return None

            year = today.year
            month = today.month

            days_percent, days_stats = get_tasks_by_day_month(cursor, year, month)

            start_date = f'{year}-{month:02d}-01'
            if month == 12:
                end_day = 31
            else:
                end_day = (datetime(year, month + 1, 1) - datetime(year, month, 1)).days
            date_list = [f'{year}-{month:02d}-{d:02d}' for d in range(1, end_day + 1)]
            routine_stats = db.get_routine_stats_for_dates(date_list)
            routine_days = {int(d.split('-')[2]): routine_stats[d] for d in routine_stats}

            bg_path = get_background('epg_month')
            calendar_data = {
                'year': year,
                'month': month - 1,
                'days': days_percent,
                'routine': routine_days,
                'background': bg_path
            }

            output_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'epg_month.png')
            success = get_month_screenshot(calendar_data, output_path)

            if success and os.path.exists(output_path):
                try:
                    total = sum(s['total'] for s in days_stats.values())
                    completed = sum(s['completed'] for s in days_stats.values())
                    pct = (completed / total * 100) if total > 0 else 0

                    KeyboardUtils.genkeys(state, [_t('retry'), _t('year_graph')])

                    month_names = _get_months()
                    blocks = _render_template('month_caption',
                        month_year=f'{month_names[month-1]} {year}',
                        completed=_t('completed', completed=completed, total=total, percent=f'{pct:.0f}')
                    )
                    caption = '\n'.join(FormatUtils.format(blocks))

                    MessageUtils.send_photo_message(state.bot, output_path, caption, state)
                    return None
                except Exception as e:
                    state.props['epg_view'] = 'menu'
                    KeyboardUtils.genkeys(state, [_t('retry')])
                    return _t('error', error=str(e))
            else:
                state.props['epg_view'] = 'menu'
                KeyboardUtils.genkeys(state, [_t('retry')])
                return _t('generation_failed')

        # === ГОДОВОЙ ВИД ===
        elif view_mode == 'year':
            # Проверяем переход на месячный график ДО генерации
            if state.currText == _t('month_graph'):
                state.props['epg_view'] = 'month'
                state.botLogic.tcd()
                return None

            year = today.year

            days_percent, days_stats = get_tasks_by_day_year(cursor, year)

            all_dates = [f'{year}-{m:02d}-{d:02d}'
                         for m in range(1, 13)
                         for d in range(1, 32)
                         if d <= (31 if m in [1,3,5,7,8,10,12] else 30 if m != 2 else 29)]
            routine_stats = db.get_routine_stats_for_dates(all_dates)

            bg_path = get_background('epg_year')
            year_data = {
                'year': year,
                'days': days_percent,
                'routine': routine_stats,
                'background': bg_path
            }

            output_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'epg_year.png')
            success = get_year_screenshot(year_data, output_path)

            if success and os.path.exists(output_path):
                try:
                    total = sum(s['total'] for s in days_stats.values())
                    completed = sum(s['completed'] for s in days_stats.values())
                    pct = (completed / total * 100) if total > 0 else 0
                    days_count = len(days_stats)

                    KeyboardUtils.genkeys(state, [_t('retry'), _t('month_graph')])

                    blocks = _render_template('year_caption',
                        year_label=_t('year_label', year=year),
                        completed=_t('completed_simple', completed=completed, total=total, percent=f'{pct:.0f}'),
                        days_count=_t('days_count', count=days_count)
                    )
                    caption = '\n'.join(FormatUtils.format(blocks))

                    MessageUtils.send_photo_message(state.bot, output_path, caption, state)
                    return None
                except Exception as e:
                    state.props['epg_view'] = 'menu'
                    KeyboardUtils.genkeys(state, [_t('retry')])
                    return _t('error', error=str(e))
            else:
                state.props['epg_view'] = 'menu'
                KeyboardUtils.genkeys(state, [_t('retry')])
                return _t('generation_failed')

    return None
