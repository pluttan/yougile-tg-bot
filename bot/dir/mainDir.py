from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils, sanitize_input, MAX_LABEL_LENGTH
from config.macroParser import MacroParser
from texts.textsLoader import get_storytale, get_header
from dir.taskUtils import add_task, update_task_deadline
from dir.main.helpers import (
    _is_nav_button, _t, _qa, _get_template, _render_template, _get_menu,
)
from dir.main.search import SEARCH_HANDLERS
from dir.main.quick_add import handle_quick_add
from dir.main.inbox import INBOX_HANDLERS
import db


def mainDir(state):
    curr_text = state.currText
    mode = state.props.get('main_mode', 'menu')

    if mode == 'quick_add':
        return handle_quick_add(state, curr_text)

    # Inbox и всё связанное (detail/deadline/priority/labels/move)
    if mode in INBOX_HANDLERS:
        return INBOX_HANDLERS[mode](state, curr_text)

    # Поиск
    if mode in SEARCH_HANDLERS:
        return SEARCH_HANDLERS[mode](state, curr_text)

    menu = _get_menu()
    inbox_count = db.get_inbox_tasks_count()
    inbox_label = f'📥 Входящие ({inbox_count})' if inbox_count > 0 else '📥 Входящие'
    
    keys = [
        [menu.get('tasks', '⌬ Все задачи'), menu.get('routine', '✦ Рутина')],
        [menu.get('investments', '◬ Инвестиции'), menu.get('game', '⚗ Алхимия')],
        ['⊕ Новая задача', inbox_label],
        '🔍 Поиск',
        menu.get('epg', '۞ График выполнений'),
        menu.get('settings', '⟁ Настройки')
    ]
    KeyboardUtils.genkeys(state, keys, home=False, previous=False)
    
    story = get_storytale('main', 'greeting')
    out = FormatUtils.format([get_header('main', 'title')] + story)

    if curr_text == menu.get('tasks', '⌬ Все задачи'):
        state.currDir = state.dirs.allTasks
        state.props['now_allTasks'] = 'p'
        state.botLogic.tcd()
    elif curr_text == menu.get('routine', '✦ Рутина'):
        state.currDir = state.dirs.routine
        state.botLogic.tcd()
    elif curr_text == menu.get('investments', '◬ Инвестиции'):
        state.currDir = state.dirs.invest
        state.props['invest_mode'] = 'main'
        state.botLogic.tcd()
    elif curr_text == menu.get('game', '⚗ Алхимия'):
        state.currDir = state.dirs.game
        state.props['game_mode'] = 'menu'
        state.botLogic.tcd()
    elif curr_text.startswith('⊕') or curr_text == menu.get('quick_add', '⊕ Новая задача'):
        state.props['main_mode'] = 'quick_add'
        state.currText = ''
        state.botLogic.tcd()
    elif curr_text.startswith('📥 Входящие'):
        state.props['main_mode'] = 'inbox'
        state.currText = ''
        state.botLogic.tcd()
    elif curr_text == '🔍 Поиск':
        state.props['main_mode'] = 'search'
        state.currText = ''
        state.botLogic.tcd()
    elif curr_text == menu.get('epg', '۞ График выполнений'):
        state.currDir = state.dirs.epg
        state.botLogic.tcd()
    elif curr_text == menu.get('settings', '⟁ Настройки'):
        state.currDir = state.dirs.settings
        state.botLogic.tcd()
    elif curr_text and not _is_nav_button(curr_text):
        # Сначала пробуем AI (Шики) — если доступен и есть ключ
        try:
            from config import ai as ai_module
            if ai_module.is_enabled():
                from config.botConfig import BotConfig
                # typing indicator — Gemini может отвечать 2-5 сек
                try:
                    state.bot.send_chat_action(BotConfig.chatid, 'typing')
                except Exception:
                    pass
                reply = ai_module.ask(BotConfig.chatid, curr_text)
                if reply:
                    state.setScreen('main')
                    state.currText = ''
                    return '\n'.join(FormatUtils.format(['Шики 🦊', reply]))
        except Exception:
            pass  # fallback to macro-parser

        # Fallback: любой текст на главной создаёт задачу (как быстрое добавление)
        parsed = MacroParser.parse(curr_text)
        
        column_id = None
        if parsed['path']:
            column_id = db.find_column_by_path(parsed['path'])
        if not column_id:
            column_id = db.get_default_inbox_column()
        
        if column_id:
            title = parsed['title'] or curr_text
            task_id = add_task(title, column_id)
            
            if parsed['priority']:
                db.update_task_priority(task_id, parsed['priority'])
            if parsed['deadline']:
                update_task_deadline(task_id, parsed['deadline'])
            if parsed['description']:
                db.update_task_description(task_id, parsed['description'])
            for label_name in parsed['labels']:
                label = db.get_label_by_name(label_name)
                if not label:
                    label_id = db.create_label(label_name)
                else:
                    label_id = label['id']
                db.add_task_label(task_id, label_id)
            
            # Переходим к редактированию задачи
            state.props['inbox_task_id'] = task_id
            state.props['main_mode'] = 'inbox_detail'
            state.currText = ''
            state.botLogic.tcd()
        else:
            state.setScreen('main')
            return '\n'.join(out)
    else:
        state.setScreen('main')
        return '\n'.join(out)

