import threading
import time
from datetime import datetime, date
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import db
from config.botConfig import BotConfig
from config.logger import get_logger

log = get_logger('reminder')


class ReminderScheduler:
    def __init__(self, bot):
        self.bot = bot
        self.running = False
        self.thread = None
        self._last_overdue_date = None

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    def _run(self):
        while self.running:
            try:
                self._check_reminders()
                self._check_overdue_summary()
            except Exception as e:
                log.error(f'Reminder check error: {e}')
            time.sleep(60)

    def _check_reminders(self):
        self._send_new_reminders()
        self._resend_unacknowledged()

    def _check_overdue_summary(self):
        """Отправляет утреннюю сводку просроченных задач (раз в день, в 9:00+)."""
        now = datetime.now()
        today = date.today()

        if self._last_overdue_date == today:
            return
        if now.hour < 9:
            return

        self._last_overdue_date = today

        try:
            overdue = db.get_overdue_tasks()
            if not overdue:
                return

            priority_icons = {'A': '🔴', 'B': '🟠', 'C': '🟡', 'D': '⚪'}
            lines = [f'📋 Просроченные задачи ({len(overdue)}):']
            lines.append('')
            for t in overdue[:15]:
                icon = priority_icons.get(t.get('priority', 'D'), '⚪')
                lines.append(f"{icon} {t['title']}  ◷ {t['deadline']}")

            if len(overdue) > 15:
                lines.append(f'\n...и ещё {len(overdue) - 15}')

            text = '\n'.join(lines)
            self.bot.send_message(BotConfig.chatid, text)
            log.info(f'Sent overdue summary: {len(overdue)} tasks')
        except Exception as e:
            log.error(f'Overdue summary error: {e}')
    
    def _send_new_reminders(self):
        tasks = db.get_tasks_with_time_deadline()
        for task in tasks:
            if db.is_reminder_sent_for_task(task['id']):
                continue
            self._send_reminder(task)
    
    def _send_reminder(self, task):
        text = f"⏰ {task['title']}\n◷ {task['deadline']}"
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton('✓ Прочитано', callback_data=f"_ack_{task['id']}"))
        
        try:
            msg = self.bot.send_message(BotConfig.chatid, text, reply_markup=markup)
            db.add_pending_reminder(task['id'], BotConfig.chatid, msg.message_id)
        except Exception as e:
            log.error(f'Send reminder error: {e}')
    
    def _resend_unacknowledged(self):
        reminders = db.get_pending_reminders(BotConfig.chatid)
        now = datetime.now()
        
        for reminder in reminders:
            sent_at = datetime.fromisoformat(reminder['sent_at'])
            minutes_passed = (now - sent_at).total_seconds() / 60
            
            if minutes_passed >= 5:
                try:
                    self.bot.delete_message(BotConfig.chatid, reminder['message_id'])
                except Exception as e:
                    log.warning(f'Delete reminder message failed: {e}')

                db.delete_reminder(reminder['id'])

                with db.get_conn() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT id, title, deadline FROM task WHERE id = ?", (reminder['task_id'],))
                    row = cursor.fetchone()

                if row:
                    task = {'id': row[0], 'title': row[1], 'deadline': row[2]}
                    self._send_reminder(task)


def handle_acknowledge_callback(bot, call):
    data = call.data
    if not data.startswith('_ack_'):
        return False
    
    task_id = data[5:]
    reminder = db.get_reminder_by_message_id(call.message.message_id)
    
    if reminder:
        db.acknowledge_reminder(reminder['id'])
    
    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
    except Exception as e:
        log.warning(f'Delete ack message failed: {e}')
    
    bot.answer_callback_query(call.id, 'Отмечено!')
    return True
