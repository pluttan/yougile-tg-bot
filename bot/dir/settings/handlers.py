"""All 11 settings-screen handlers.

Each handler is (state, curr_text) -> str|None. Returning None means the
handler triggered a state transition via botLogic.tcd() and the outer
send is not needed.
"""

import re
import os
import tempfile
from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from config.botConfig import BotConfig
from texts.textsLoader import (
    get_storytale, get_header, get_decoration, get_decoration_art,
    list_storytales, list_headers, list_imgpacks, list_decorations, list_header_fonts,
    get_current_storytale, get_current_headers, get_current_imgpack, get_current_decoration,
    get_current_header_font, get_current_header_text_content, get_header_text, get_font_name_styled,
    set_storytale, set_headers, set_imgpack, set_decoration, set_header_font, set_header_text_content,
    clear_cache, get_table_width, set_table_width
)
from dir.settings.helpers import _is_nav_button, _t, _render_template
import db


_TIME_PATTERN = re.compile(r'^([01]?[0-9]|2[0-3]):([0-5][0-9])$')


def handle_main(state, curr_text):
    story = get_storytale('settings', 'main')
    btn_storytale = get_header('settings', 'storytale')
    btn_language = get_header('settings', 'language')
    btn_backgrounds = get_header('settings', 'backgrounds')
    btn_table_width = get_header('settings', 'table_width')
    btn_decoration = get_header('settings', 'decoration')
    btn_header = get_header('settings', 'header')
    btn_wake_time = get_header('settings', 'wake_time')
    btn_skip_columns = get_header('settings', 'skip_columns') or '⊚ Пропуск колонок'
    btn_hide_completed = '◉ Скрыть выполненные'
    btn_disable = get_header('settings', 'disable_bot')

    transitions = {
        btn_storytale: 'storytale',
        btn_language: 'language',
        btn_backgrounds: 'imgpack',
        btn_table_width: 'table_width',
        btn_decoration: 'decoration',
        btn_header: 'header',
        btn_wake_time: 'wake_time',
    }
    if curr_text in transitions:
        state.props['settings_mode'] = transitions[curr_text]
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == btn_disable:
        state.currText = ''
        return None

    if curr_text == btn_skip_columns:
        current = db.get_user_setting('skip_column_selection', 'true')
        new_value = 'false' if current == 'true' else 'true'
        db.set_user_setting('skip_column_selection', new_value)
        state.currText = ''
        state.botLogic.tcd()
        return None

    if curr_text == btn_hide_completed:
        current = db.get_user_setting('hide_completed', 'false')
        new_value = 'false' if current == 'true' else 'true'
        db.set_user_setting('hide_completed', new_value)
        state.currText = ''
        state.botLogic.tcd()
        return None

    btn_routine = '⏰ Настройки рутины'
    btn_export = '💾 Экспорт данных'
    btn_stats = '📊 Статистика'
    btn_ai_usage = '🦊 AI расход'

    transitions_bottom = {
        btn_export: 'export',
        btn_stats: 'stats',
        btn_routine: 'routine_settings',
        btn_ai_usage: 'ai_usage',
    }
    if curr_text in transitions_bottom:
        state.props['settings_mode'] = transitions_bottom[curr_text]
        state.currText = ''
        state.botLogic.tcd()
        return None

    keys = [
        btn_storytale, btn_language, btn_backgrounds, btn_table_width,
        btn_decoration, btn_header, btn_wake_time, btn_routine,
        btn_skip_columns, btn_hide_completed, btn_export, btn_stats,
        btn_ai_usage, btn_disable,
    ]
    KeyboardUtils.genkeys(state, keys, home=True, previous=False)

    labels = get_header('settings', 'labels')
    decoration_off = _t('decoration_off')
    curr_dec = get_current_decoration()
    wake_time = db.get_user_setting('wake_time', '07:00')
    wake_time_label_tpl = get_header('settings', 'wake_time_label') or 'Wake time: {value}'

    if isinstance(labels, dict):
        style_label = labels.get('style', 'Style: {value}').format(value=get_current_storytale())
        language_label = labels.get('language', 'Language: {value}').format(value=get_current_headers())
        background_label = labels.get('background', 'Background: {value}').format(value=get_current_imgpack())
        width_label = labels.get('width', 'Width: {value}').format(value=get_table_width())
        decoration_label = labels.get('decoration', 'Decor: {value}').format(value=curr_dec if curr_dec != 'none' else decoration_off)
        header_label = labels.get('header', 'Header: {value}').format(value=get_header_text())
    else:
        style_label = f"Style: {get_current_storytale()}"
        language_label = f"Language: {get_current_headers()}"
        background_label = f"Background: {get_current_imgpack()}"
        width_label = f"Width: {get_table_width()}"
        decoration_label = f"Decor: {curr_dec if curr_dec != 'none' else decoration_off}"
        header_label = f"Header: {get_header_text()}"

    wake_time_label = wake_time_label_tpl.format(value=wake_time) if isinstance(wake_time_label_tpl, str) else f"Wake time: {wake_time}"

    skip_columns = db.get_user_setting('skip_column_selection', 'true')
    skip_columns_status = '✔ Вкл' if skip_columns == 'true' else '✘ Выкл'
    skip_columns_label = f"Пропуск колонок: {skip_columns_status}"

    blocks = _render_template('main',
        story='\n'.join(story) if story else '',
        style_label=style_label,
        language_label=language_label,
        background_label=background_label,
        width_label=width_label,
        decoration_label=decoration_label,
        header_label=header_label,
        wake_time_label=wake_time_label,
        skip_columns_label=skip_columns_label
    )

    state.setScreen('settings_main')
    return '\n'.join(FormatUtils.format(blocks))


def _handle_pick(state, curr_text, available, current, setter, clear=True, template='', template_kwargs=None, screen_key=None, story_key=None):
    """Generic picker: list of options with marker, select → setter + back to main."""
    for name in available:
        mark = '●' if name == current else '○'
        if curr_text == f'{mark} {name}':
            setter(name)
            if clear:
                clear_cache()
            state.props['settings_mode'] = 'main'
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = []
    for name in available:
        mark = '●' if name == current else '○'
        keys.append(f'{mark} {name}')
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    kw = dict(template_kwargs or {})
    if story_key is not None:
        s = get_storytale('settings', story_key)
        kw['story'] = '\n'.join(s) if s else ''
    kw.setdefault('current', _t('current', value=current))

    blocks = _render_template(template, **kw)
    if screen_key:
        state.setScreen(screen_key)
    return '\n'.join(FormatUtils.format(blocks))


def handle_storytale(state, curr_text):
    return _handle_pick(
        state, curr_text,
        available=list_storytales(),
        current=get_current_storytale(),
        setter=set_storytale,
        template='storytale',
        screen_key='settings_storytale',
        story_key='storytale_select',
    )


def handle_language(state, curr_text):
    return _handle_pick(
        state, curr_text,
        available=list_headers(),
        current=get_current_headers(),
        setter=set_headers,
        template='language',
        screen_key='settings_language',
        story_key='language_select',
    )


def handle_imgpack(state, curr_text):
    current = get_current_imgpack()
    return _handle_pick(
        state, curr_text,
        available=list_imgpacks(),
        current=current,
        setter=set_imgpack,
        template='imgpack',
        screen_key='settings_images',
        template_kwargs={'select_imgpack': _t('select_imgpack')},
    )


def handle_table_width(state, curr_text):
    current = get_table_width()

    deltas = {'−': -1, '+': 1, '−5': -5, '+5': 5}
    if curr_text in deltas:
        set_table_width(current + deltas[curr_text])
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [['−5', '−', '+', '+5']], home=True, previous=True)
    blocks = _render_template('table_width',
        current_width=_t('current_width', value=current),
        width_range=_t('width_range')
    )
    return '\n'.join(FormatUtils.format(blocks))


def handle_decoration(state, curr_text):
    available = list_decorations()
    current = get_current_decoration()

    if curr_text == get_header('buttons', 'disable'):
        set_decoration('none')
        state.props['settings_mode'] = 'main'
        state.currText = ''
        state.botLogic.tcd()
        return None

    for name in available:
        if name == 'none':
            continue
        art = get_decoration_art(name)
        mark = '●' if name == current else '○'
        btn_text = f'{mark} {name} ({art})'
        if curr_text == btn_text:
            set_decoration(name)
            state.props['settings_mode'] = 'main'
            state.currText = ''
            state.botLogic.tcd()
            return None

    keys = []
    for name in available:
        if name == 'none':
            continue
        art = get_decoration_art(name)
        mark = '●' if name == current else '○'
        keys.append(f'{mark} {name} ({art})')
    keys.append(get_header('buttons', 'disable'))
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)

    current_art = get_decoration() if current != 'none' else ''
    blocks = _render_template('decoration',
        current_art=current_art,
        current_decoration=_t('current_decoration', value=current)
    )
    state.setScreen('settings_decoration')
    return '\n'.join(FormatUtils.format(blocks))


def handle_header(state, curr_text):
    sub_mode = state.props.get('header_sub_mode', 'main')
    header_settings = get_header('settings', 'header_settings')

    btn_change_text = header_settings.get('change_text', '✎ Изменить текст') if isinstance(header_settings, dict) else '✎ Изменить текст'
    btn_change_font = header_settings.get('change_font', '◈ Изменить шрифт') if isinstance(header_settings, dict) else '◈ Изменить шрифт'

    if sub_mode == 'main':
        if curr_text == btn_change_text:
            state.props['header_sub_mode'] = 'text'
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == btn_change_font:
            state.props['header_sub_mode'] = 'font'
            state.currText = ''
            state.botLogic.tcd()
            return None

        keys = [btn_change_text, btn_change_font]
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)

        text_label = header_settings.get('text_label', 'Текст: {value}') if isinstance(header_settings, dict) else 'Текст: {value}'
        font_label = header_settings.get('font_label', 'Шрифт: {value}') if isinstance(header_settings, dict) else 'Шрифт: {value}'

        blocks = _render_template('header',
            header_text=get_header_text(),
            text_label=text_label.format(value=get_current_header_text_content()),
            font_label=font_label.format(value=get_current_header_font())
        )
        state.setScreen('settings_header')
        return '\n'.join(FormatUtils.format(blocks))

    if sub_mode == 'text':
        if curr_text and not _is_nav_button(curr_text):
            set_header_text_content(curr_text)
            state.props['header_sub_mode'] = 'main'
            state.currText = ''
            state.botLogic.tcd()
            return None

        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        enter_text = header_settings.get('enter_new_text', 'Напиши новый текст:') if isinstance(header_settings, dict) else 'Напиши новый текст:'
        blocks = _render_template('header_text',
            current=_t('current', value=get_current_header_text_content()),
            enter_text=enter_text
        )
        return '\n'.join(FormatUtils.format(blocks))

    if sub_mode == 'font':
        available = list_header_fonts()
        current = get_current_header_font()

        for name in available:
            styled_name = get_font_name_styled(name)
            mark = '●' if name == current else '○'
            if curr_text == f'{mark} {styled_name}':
                set_header_font(name)
                state.props['header_sub_mode'] = 'main'
                state.currText = ''
                state.botLogic.tcd()
                return None

        keys = []
        for name in available:
            styled_name = get_font_name_styled(name)
            mark = '●' if name == current else '○'
            keys.append(f'{mark} {styled_name}')
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)

        select_font = header_settings.get('select_font', 'Изменить шрифт') if isinstance(header_settings, dict) else 'Изменить шрифт'
        blocks = _render_template('header_font',
            select_font=select_font,
            header_text=get_header_text(),
            current=_t('current', value=current)
        )
        return '\n'.join(FormatUtils.format(blocks))


def handle_wake_time(state, curr_text):
    if curr_text and not _is_nav_button(curr_text):
        if _TIME_PATTERN.match(curr_text.strip()):
            db.set_user_setting('wake_time', curr_text.strip())
            state.props['settings_mode'] = 'main'
            state.currText = ''
            state.botLogic.tcd()
            return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    current = db.get_user_setting('wake_time', '07:00')
    current_text = get_header('settings', 'wake_time_current') or 'Current: {value}'
    hint_text = get_header('settings', 'wake_time_hint') or 'Enter time in HH:MM format:'
    title_text = get_header('settings', 'wake_time') or 'Wake time'

    blocks = _render_template('wake_time',
        title=title_text,
        current=current_text.format(value=current) if isinstance(current_text, str) else f"Current: {current}",
        hint=hint_text
    )
    return '\n'.join(FormatUtils.format(blocks))


def handle_export(state, curr_text):
    json_data = db.export_tasks_json()
    tmp_path = os.path.join(tempfile.gettempdir(), 'tasks_export.json')
    with open(tmp_path, 'w', encoding='utf-8') as f:
        f.write(json_data)
    try:
        with open(tmp_path, 'rb') as f:
            state.bot.send_document(BotConfig.chatid, f, caption='💾 Экспорт задач')
    except Exception:
        pass
    os.remove(tmp_path)
    state.props['settings_mode'] = 'main'
    state.currText = ''
    state.botLogic.tcd()
    return None


def handle_stats(state, curr_text):
    stats = db.get_productivity_stats()
    r7 = stats['routine_7d']
    r30 = stats['routine_30d']
    pct_7 = round(r7['completed'] / r7['total'] * 100) if r7['total'] > 0 else 0
    pct_30 = round(r30['completed'] / r30['total'] * 100) if r30['total'] > 0 else 0

    lines = [
        '📊 Статистика', '',
        f'Всего активных задач: {stats["total_active"]}',
        f'Выполнено: {stats["total_completed"]}',
        f'Ожидают: {stats["total_pending"]}', '',
        f'Рутина за 7 дней: {r7["completed"]}/{r7["total"]} ({pct_7}%)',
        f'Рутина за 30 дней: {r30["completed"]}/{r30["total"]} ({pct_30}%)',
    ]

    overdue = db.get_overdue_tasks()
    if overdue:
        lines.append(f'\nПросрочено: {len(overdue)}')

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(lines))


def handle_routine_settings(state, curr_text):
    sub_mode = state.props.get('routine_sub_mode', 'main')

    if sub_mode == 'main':
        btn_sleep = '🌙 Время сна'
        btn_morning_dur = '☀ Длительность утра'
        btn_evening_dur = '🌙 Длительность вечера'

        morning_enabled = db.get_user_setting('morning_routine_enabled', 'true') == 'true'
        evening_enabled = db.get_user_setting('evening_routine_enabled', 'true') == 'true'

        btn_morning_toggle = f"☀ Утренняя: {'✔ вкл' if morning_enabled else '✘ выкл'}"
        btn_evening_toggle = f"🌙 Вечерняя: {'✔ вкл' if evening_enabled else '✘ выкл'}"

        transitions = {
            btn_sleep: 'sleep_time',
            btn_morning_dur: 'morning_duration',
            btn_evening_dur: 'evening_duration',
        }
        if curr_text in transitions:
            state.props['routine_sub_mode'] = transitions[curr_text]
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == btn_morning_toggle:
            new_val = 'false' if morning_enabled else 'true'
            db.set_user_setting('morning_routine_enabled', new_val)
            state.currText = ''
            state.botLogic.tcd()
            return None

        if curr_text == btn_evening_toggle:
            new_val = 'false' if evening_enabled else 'true'
            db.set_user_setting('evening_routine_enabled', new_val)
            state.currText = ''
            state.botLogic.tcd()
            return None

        sleep_time = db.get_user_setting('sleep_time', '23:00')
        morning_dur = db.get_user_setting('morning_routine_duration', '30')
        evening_dur = db.get_user_setting('evening_routine_duration', '30')

        lines = [
            '⏰ Настройки рутины',
            f'Время сна: {sleep_time}',
            f'Утро: {morning_dur} мин после пробуждения',
            f'Вечер: {evening_dur} мин до сна',
        ]

        keys = [btn_sleep, btn_morning_dur, btn_evening_dur, btn_morning_toggle, btn_evening_toggle]
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        return '\n'.join(FormatUtils.format(lines))

    if sub_mode == 'sleep_time':
        if curr_text and not _is_nav_button(curr_text):
            if _TIME_PATTERN.match(curr_text.strip()):
                db.set_user_setting('sleep_time', curr_text.strip())
                state.props['routine_sub_mode'] = 'main'
                state.currText = ''
                state.botLogic.tcd()
                return None

        current = db.get_user_setting('sleep_time', '23:00')
        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        return '\n'.join(FormatUtils.format([
            '🌙 Время сна',
            f'Текущее: {current}',
            'Введи время в формате ЧЧ:ММ:',
        ]))

    if sub_mode in ('morning_duration', 'evening_duration'):
        setting_key = 'morning_routine_duration' if sub_mode == 'morning_duration' else 'evening_routine_duration'
        title_icon = '☀' if sub_mode == 'morning_duration' else '🌙'
        title_word = 'утренней' if sub_mode == 'morning_duration' else 'вечерней'
        hint = 'после пробуждения' if sub_mode == 'morning_duration' else 'до сна'

        if curr_text and not _is_nav_button(curr_text):
            try:
                val = int(curr_text.strip())
                if 5 <= val <= 180:
                    db.set_user_setting(setting_key, str(val))
                    state.props['routine_sub_mode'] = 'main'
                    state.currText = ''
                    state.botLogic.tcd()
                    return None
            except Exception:
                pass

        current = db.get_user_setting(setting_key, '30')
        KeyboardUtils.genkeys(state, [['15', '30', '45', '60']], home=True, previous=True)
        return '\n'.join(FormatUtils.format([
            f'{title_icon} Длительность {title_word} рутины',
            f'Текущее: {current} мин',
            f'Сколько минут {hint} показывать рутину?',
        ]))


def handle_ai_usage(state, curr_text):
    """AI расход + лимиты. Кнопки: 1 день / 7 дней / 30 дней."""
    import os
    from db import ai as ai_db
    from config.ai_limits import get_limits

    period_map = {'1 день': 1, '7 дней': 7, '30 дней': 30}
    days = state.props.get('ai_usage_days', 1)

    if curr_text in period_map:
        days = period_map[curr_text]
        state.props['ai_usage_days'] = days
        state.currText = ''
        state.botLogic.tcd()
        return None

    model = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')
    stats = ai_db.get_usage_stats(days=days)
    limits = get_limits(model)

    label_days = {1: '1 день', 7: '7 дней', 30: '30 дней'}.get(days, f'{days} дн.')
    lines = [f'🦊 AI расход за {label_days}', '']
    lines.append(f'Модель: {model}')
    lines.append('')
    lines.append(f'Запросов: {stats["requests"]}')
    lines.append(f'Сегодня: {stats["requests_today"]}')
    lines.append('')
    lines.append(f'Токенов всего: {stats["total_tokens"]}')
    lines.append(f'  • промт: {stats["prompt_tokens"]}')
    lines.append(f'  • ответ: {stats["candidates_tokens"]}')
    if stats['thoughts_tokens']:
        lines.append(f'  • thinking: {stats["thoughts_tokens"]}')
    if stats['tool_use_tokens']:
        lines.append(f'  • tool_use: {stats["tool_use_tokens"]}')
    if stats['cached_tokens']:
        lines.append(f'  • из кэша: {stats["cached_tokens"]}')

    if limits:
        rpd_used = stats['requests_today']
        rpd_max = limits['rpd']
        rpd_pct = round(100 * rpd_used / rpd_max, 1) if rpd_max else 0
        lines.append('')
        lines.append(f'Free tier лимиты:')
        lines.append(f'  {limits["rpm"]} RPM / {limits["tpm"]:,} TPM / {limits["rpd"]} RPD')
        lines.append(f'  Сегодня: {rpd_used}/{rpd_max} ({rpd_pct}%)')
        if rpd_pct > 80:
            lines.append('  ⚠ близко к суточному лимиту')
    else:
        lines.append('')
        lines.append(f'Лимиты для {model} неизвестны — проверь AI Studio')

    keys = [['1 день', '7 дней', '30 дней']]
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(lines))


SETTINGS_HANDLERS = {
    'main': handle_main,
    'storytale': handle_storytale,
    'language': handle_language,
    'imgpack': handle_imgpack,
    'table_width': handle_table_width,
    'decoration': handle_decoration,
    'header': handle_header,
    'wake_time': handle_wake_time,
    'export': handle_export,
    'stats': handle_stats,
    'routine_settings': handle_routine_settings,
    'ai_usage': handle_ai_usage,
}
