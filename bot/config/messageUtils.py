from config.botConfig import BotConfig
from config.formatUtils import get_table_width
from config.logger import get_logger
from datetime import date
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import db
import time

log = get_logger('messageUtils')

class MessageUtils:

    BOT_HEADER_TEXT = '𝖗𝖔𝖚𝖙𝖎𝖓𝖊 𝖇𝖔𝖙'

    @staticmethod
    def _get_padded_header():
        from texts.textsLoader import get_decoration, get_header_text
        
        header = get_header_text()
        decoration = get_decoration()
        target_width = get_table_width() + 2
        
        if decoration:
            total_len = len(header) + len(decoration) + 2
            if total_len < target_width:
                padding_count = target_width - total_len
                line = header + (' ' * padding_count) + decoration
                return '<code> ' + line + '</code>\n'
            else:
                return '<code> ' + header + '\n' + decoration + '</code>\n'
        else:
            if len(header) < target_width:
                padding = ' ' * (target_width - len(header))
                header = header + padding
            return '<code> ' + header + '</code>\n'

    @staticmethod
    def _add_header(text):
        header = MessageUtils._get_padded_header()
        if not text:
            return header.strip()
        return header + text

    @staticmethod
    def _delete_all_messages(bot, bot_state):
        if not bot_state or not bot_state.messageIds:
            return
        
        pinned_id = db.get_pinned_message_id(BotConfig.chatid)
        
        for msg_id in bot_state.messageIds:
            if msg_id == pinned_id:
                continue
            try:
                bot.delete_message(chat_id=BotConfig.chatid, message_id=msg_id)
            except Exception:
                pass
        
        bot_state.messageIds = [pinned_id] if pinned_id else []
        bot_state.lastKeyboardMessageId = None
        db.clear_message_ids(BotConfig.chatid)

    @staticmethod
    def _send_and_track(bot, chat_id, text, reply_markup, bot_state, skip_header=False):
        """Sends one telegram message, tracks its id for later cleanup.

        skip_header=True — caller (send_long_message) is sending a follow-up
        chunk of a split message; the decorative header belongs only on the
        first chunk.
        """
        text_to_send = text if skip_header else MessageUtils._add_header(text)
        msg = bot.send_message(chat_id, text_to_send, reply_markup=reply_markup, parse_mode="HTML")
        if bot_state:
            bot_state.messageIds.append(msg.message_id)
            db.save_message_id(msg.message_id, chat_id)
            if reply_markup:
                bot_state.lastKeyboardMessageId = msg.message_id
        return msg

    @staticmethod
    def send_message_with_bg(bot, text, screen_key, bot_state=None):
        from texts.textsLoader import get_background
        
        bg_path = get_background(screen_key)
        
        if bg_path:
            return MessageUtils.send_photo_message(bot, bg_path, text, bot_state)
        
        MessageUtils._delete_all_messages(bot, bot_state)
        reply_markup = bot_state.currBtns if bot_state else None
        msg = MessageUtils._send_and_track(bot, BotConfig.chatid, text, reply_markup, bot_state)
        if bot_state:
            bot_state.currBtns = None
        return msg

    @staticmethod
    def send_photo_message(bot, photo_path, caption, bot_state=None, skip_delete=False):
        if not photo_path:
            return None

        if not skip_delete:
            MessageUtils._delete_all_messages(bot, bot_state)

        caption_with_header = MessageUtils._add_header(caption)
        reply_markup = bot_state.currBtns if bot_state else None

        # Telegram photo caption limit is 1024 chars. If we exceed it, the API
        # returns 400 "message caption is too long" and we hit the fallback
        # three retries later. Detect early and route through text instead —
        # photo + long caption is the unsupported combo, not either alone.
        # 1000 leaves headroom for HTML tags that telegram counts as chars.
        TG_CAPTION_LIMIT = 1000
        if len(caption_with_header) > TG_CAPTION_LIMIT:
            log.info(
                f'caption too long ({len(caption_with_header)} > {TG_CAPTION_LIMIT}), '
                f'skipping photo for {photo_path} and using text-only send'
            )
            msg = bot.send_message(
                BotConfig.chatid,
                caption_with_header,
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
            if bot_state:
                bot_state.messageIds.append(msg.message_id)
                db.save_message_id(msg.message_id, BotConfig.chatid)
                if reply_markup:
                    bot_state.lastKeyboardMessageId = msg.message_id
                bot_state.currBtns = None
            return msg

        # Проверяем кэш file_id
        cached_file_id = db.get_cached_file_id(photo_path)
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                if cached_file_id:
                    # Используем закэшированный file_id (без загрузки файла)
                    msg = bot.send_photo(
                        BotConfig.chatid, 
                        cached_file_id, 
                        caption=caption_with_header, 
                        reply_markup=reply_markup,
                        parse_mode="HTML",
                        timeout=60
                    )
                else:
                    # Загружаем файл и кэшируем file_id
                    with open(photo_path, 'rb') as photo:
                        msg = bot.send_photo(
                            BotConfig.chatid, 
                            photo, 
                            caption=caption_with_header, 
                            reply_markup=reply_markup,
                            parse_mode="HTML",
                            timeout=60
                        )
                    # Сохраняем file_id в кэш
                    if msg.photo:
                        file_id = msg.photo[-1].file_id  # Берём самое большое фото
                        db.cache_file_id(photo_path, file_id)
                
                if bot_state:
                    bot_state.messageIds.append(msg.message_id)
                    db.save_message_id(msg.message_id, BotConfig.chatid)
                    if reply_markup:
                        bot_state.lastKeyboardMessageId = msg.message_id
                    bot_state.currBtns = None
                return msg
            except Exception as e:
                log.error(f"Error sending photo (attempt {attempt + 1}/{max_retries}): {e}")
                # Если ошибка с file_id — сбросим кэш и попробуем с файлом
                if cached_file_id and 'wrong file identifier' in str(e).lower():
                    cached_file_id = None
                    continue
                if attempt < max_retries - 1:
                    time.sleep(2)
                else:
                    # Fallback to text-only message
                    try:
                        msg = bot.send_message(
                            BotConfig.chatid,
                            caption_with_header,
                            reply_markup=reply_markup,
                            parse_mode="HTML"
                        )
                        if bot_state:
                            bot_state.messageIds.append(msg.message_id)
                            db.save_message_id(msg.message_id, BotConfig.chatid)
                            if reply_markup:
                                bot_state.lastKeyboardMessageId = msg.message_id
                            bot_state.currBtns = None
                        return msg
                    except Exception as e2:
                        log.error(f"Fallback text message also failed: {e2}")
                        return None
        return None

    @staticmethod
    def format_pinned_message(tasks):
        if not tasks:
            return '⧗ Сегодня задач нет'
        
        total = len(tasks)
        completed = sum(1 for t in tasks if t['completed'])
        
        if len(tasks) < 6:
            return f'⧗ Задачи на сегодня ({completed}/{total})'
        
        lines = [f'⧗ Задачи на сегодня ({completed}/{total})']
        for t in tasks:
            mark = '✓' if t['completed'] else '✗'
            time_part = ''
            if t['deadline'] and ' ' in t['deadline']:
                time_part = f" {t['deadline'].split()[1]}"
            lines.append(f'{mark} {t["title"]}{time_part}')
        return '\n'.join(lines)

    @staticmethod
    def _build_pinned_keyboard(tasks):
        markup = InlineKeyboardMarkup()
        row = []
        
        if len(tasks) < 6:
            for t in tasks:
                mark = '✓' if t['completed'] else '✗'
                title = t['title'][:20] + '…' if len(t['title']) > 20 else t['title']
                row.append(InlineKeyboardButton(f'{mark} {title}', callback_data=f"_pt_{t['id']}"))
                markup.row(*row)
                row = []
        else:
            for i, t in enumerate(tasks):
                mark = '✓' if t['completed'] else '✗'
                row.append(InlineKeyboardButton(f'{mark}{i}', callback_data=f"_pt_{t['id']}"))
                if len(row) >= 5:
                    markup.row(*row)
                    row = []
            if row:
                markup.row(*row)
        
        return markup if tasks else None

    @staticmethod
    def update_pinned_message(bot, bot_state):
        from datetime import date as dt_date
        tasks = db.get_today_tasks()
        text = MessageUtils.format_pinned_message(tasks)
        markup = MessageUtils._build_pinned_keyboard(tasks)
        
        pinned_info = db.get_pinned_message_info(BotConfig.chatid)
        today_str = dt_date.today().isoformat()
        
        need_recreate = False
        if not pinned_info:
            need_recreate = True
        elif pinned_info['created_date'] != today_str:
            need_recreate = True
        
        if not need_recreate and pinned_info:
            try:
                bot.edit_message_text(
                    text,
                    chat_id=BotConfig.chatid,
                    message_id=pinned_info['message_id'],
                    reply_markup=markup
                )
            except Exception as e:
                err_msg = str(e).lower()
                if 'message is not modified' in err_msg:
                    pass
                elif 'message to edit not found' in err_msg:
                    need_recreate = True
                else:
                    need_recreate = True
        
        if need_recreate:
            if pinned_info:
                try:
                    bot.delete_message(BotConfig.chatid, pinned_info['message_id'])
                except Exception:
                    pass
            
            msg = bot.send_message(BotConfig.chatid, text, reply_markup=markup)
            db.set_pinned_message_id(BotConfig.chatid, msg.message_id, today_str)
            if bot_state:
                bot_state.messageIds.append(msg.message_id)
                db.save_message_id(msg.message_id, BotConfig.chatid)
        
        # Обновляем закреплённое сообщение рутины
        MessageUtils.update_routine_pinned_message(bot, bot_state)

    @staticmethod
    def format_routine_pinned_message(tasks, routine_type):
        """Форматирует закреплённое сообщение для рутины."""
        if routine_type == 'morning':
            header = '☀ Утренняя рутина'
        else:
            header = '🌙 Вечерняя рутина'
        
        if not tasks:
            return f'{header}\nНет задач'
        
        total = len(tasks)
        completed = sum(1 for t in tasks if t['completed'])
        
        lines = [f'{header} ({completed}/{total})']
        for t in tasks:
            mark = '✓' if t['completed'] else '✗'
            lines.append(f'{mark} {t["title"]}')
        
        return '\n'.join(lines)

    @staticmethod
    def _build_routine_keyboard(tasks, routine_type):
        """Создаёт клавиатуру для закреплённого сообщения рутины."""
        if not tasks:
            return None
        
        markup = InlineKeyboardMarkup()
        row = []
        
        for i, t in enumerate(tasks):
            mark = '✓' if t['completed'] else '✗'
            row.append(InlineKeyboardButton(f'{mark}{i}', callback_data=f"_rt_{routine_type}_{t['id']}"))
            if len(row) >= 5:
                markup.row(*row)
                row = []
        if row:
            markup.row(*row)
        
        return markup

    @staticmethod
    def update_routine_pinned_message(bot, bot_state):
        """Обновляет/создаёт/удаляет закреплённое сообщение рутины."""
        routine_type = db.is_routine_time()
        
        routine_pinned = db.get_user_setting('routine_pinned_message_id', None)
        
        if not routine_type:
            # Время рутины закончилось — удаляем сообщение
            if routine_pinned:
                try:
                    bot.delete_message(BotConfig.chatid, int(routine_pinned))
                except:
                    pass
                db.set_user_setting('routine_pinned_message_id', '')
            return
        
        # Получаем задачи рутины
        if routine_type == 'morning':
            tasks = db.get_morning_routine_tasks()
        else:
            tasks = db.get_evening_routine_tasks()
        
        # Если все задачи выполнены — скрываем
        if tasks and all(t['completed'] for t in tasks):
            if routine_pinned:
                try:
                    bot.delete_message(BotConfig.chatid, int(routine_pinned))
                except:
                    pass
                db.set_user_setting('routine_pinned_message_id', '')
            return
        
        text = MessageUtils.format_routine_pinned_message(tasks, routine_type)
        markup = MessageUtils._build_routine_keyboard(tasks, routine_type)
        
        if routine_pinned:
            try:
                bot.edit_message_text(
                    text,
                    chat_id=BotConfig.chatid,
                    message_id=int(routine_pinned),
                    reply_markup=markup
                )
                return
            except Exception as e:
                err_msg = str(e).lower()
                if 'message is not modified' in err_msg:
                    return
                # Сообщение не найдено — создаём новое
        
        # Создаём новое сообщение
        msg = bot.send_message(BotConfig.chatid, text, reply_markup=markup)
        db.set_user_setting('routine_pinned_message_id', str(msg.message_id))
        if bot_state:
            bot_state.messageIds.append(msg.message_id)
            db.save_message_id(msg.message_id, BotConfig.chatid)

    @staticmethod
    def load_message_ids_from_db(bot_state):
        if bot_state:
            bot_state.messageIds = db.get_all_message_ids(BotConfig.chatid)

    @staticmethod
    def delete_old_messages_on_startup(bot, bot_state):
        MessageUtils.load_message_ids_from_db(bot_state)
        MessageUtils._delete_all_messages(bot, bot_state)
        
        if bot_state and bot_state.botLogic:
            bot_state.botLogic.tcd()

    @staticmethod
    def send_long_message(bot, out, max_length=4000, bot_state=None, screen_key=None):
        if not out:
            return
        
        MessageUtils._delete_all_messages(bot, bot_state)
        
        if screen_key:
            from texts.textsLoader import get_background
            bg_path = get_background(screen_key)
            if bg_path:
                MessageUtils.send_photo_message(bot, bg_path, out, bot_state, skip_delete=True)
                return
        
        if len(out) <= max_length:
            MessageUtils._send_and_track(bot, BotConfig.chatid, out, bot_state.currBtns, bot_state)
            bot_state.currBtns = None
            return
        
        code = False
        if out.startswith('<code>') and out.endswith('</code>'):
            out = out[6:-7]
            code = True
        
        parts = []
        buffer = ""
        for line in out.split("\n"):
            if len(buffer) + len(line) + 1 <= max_length:
                buffer += line + "\n"
            else:
                parts.append(buffer.strip())
                buffer = line + "\n"
        if buffer:
            parts.append(buffer.strip())
        
        for i, part in enumerate(parts):
            if code:
                part = f"<code>{part}</code>"
            # header только на первую часть — остальные продолжение контента
            skip_header = i > 0
            if i == len(parts) - 1 and bot_state.currBtns:
                MessageUtils._send_and_track(bot, BotConfig.chatid, part, bot_state.currBtns, bot_state, skip_header=skip_header)
            else:
                MessageUtils._send_and_track(bot, BotConfig.chatid, part, None, bot_state, skip_header=skip_header)
        
        bot_state.currBtns = None
