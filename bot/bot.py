import telebot
from time import sleep
from config import messageUtils, botConfig, botLogic, keyboardUtils, botState, encodingUtils
from config.reminderScheduler import ReminderScheduler, handle_acknowledge_callback
from config.logger import get_logger
import db

log = get_logger('bot')

telebot.apihelper.CONNECT_TIMEOUT = 30
telebot.apihelper.READ_TIMEOUT = 30

bot = telebot.TeleBot(botConfig.BotConfig.token)
botstate = botState.BotState()
botstate.bot = bot
botlogic = botLogic.BotLogic(botstate)

scheduler = ReminderScheduler(bot)
scheduler.start()

messageUtils.MessageUtils.delete_old_messages_on_startup(bot, botstate)

# Cleanup game inventory on startup (remove elements without unlocked recipes)
db.cleanup_invalid_inventory()

# Ensure AI tables exist (lazy-created otherwise, but explicit is better)
try:
    from db import ai as _ai_db
    _ai_db.create_ai_tables()
except Exception as e:
    log.warning(f'ai tables init failed (non-fatal): {e}')

def handle_pinned_task_callback(call):
    data = call.data
    if not data.startswith('_pt_'):
        return False
    
    task_id = data[4:]
    
    task = db.get_task_full(task_id)
    if not task:
        bot.answer_callback_query(call.id, 'Задача не найдена')
        return True
    
    db.clear_pinned_message_id(botConfig.BotConfig.chatid)
    
    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
    except Exception:
        pass
    
    botstate.currDir = botstate.dirs.allTasks
    botstate.props['tasks_mode'] = 'board_task_detail'
    botstate.props['detail_task_id'] = task_id
    botstate.props['current_column_id'] = task['column_id']
    botstate.currText = ''
    botlogic.tcd()
    
    messageUtils.MessageUtils.update_pinned_message(bot, botstate)
    
    bot.answer_callback_query(call.id)
    return True

@bot.message_handler(commands=['start'])
def start_command(message):
    if botlogic.chmes(message):
        botstate.messageIds.append(message.message_id)
        botstate.currDir = botstate.dirs.main
        botstate.navHistory = []
        botstate.props = {}
        botstate.currText = ''
        botlogic.tcd()


@bot.message_handler(commands=['reset'])
def reset_command(message):
    """Очищает историю AI-помощника (Шики) для текущего чата."""
    if not botlogic.chmes(message):
        return
    botstate.messageIds.append(message.message_id)
    try:
        from db import ai as ai_db
        ai_db.reset(message.chat.id)
        bot.send_message(message.chat.id, 'память очищена, начинаю с чистого листа 🦊')
    except Exception as e:
        log.error(f'reset failed: {e}')
        bot.send_message(message.chat.id, f'не получилось: {e}')


@bot.message_handler(func=lambda message: True)
def echo_message(message):
    botlogic.mesaloc(message)


@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    if handle_acknowledge_callback(bot, call):
        return
    if handle_pinned_task_callback(call):
        return
    botlogic.callaloc(call)
    
def main():
    while True:
        try:
            log.info('Starting bot...')
            bot.polling(none_stop=True, timeout=60)
        except Exception as e:
            log.error(f'Bot polling error: {e}')
            log.info('Restarting in 5 seconds...')
            sleep(5)
        
main()
