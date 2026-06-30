import inspect

from config.messageUtils import MessageUtils
from config.encodingUtils import EncodingUtils
from config.botConfig import BotConfig
from config.logger import get_logger

log = get_logger('botLogic')


class BotLogic:
    """Manages the main logic of the bot."""

    def __init__(self, bot_state):
        self.bot = bot_state.bot
        self.bot_state = bot_state
        bot_state.botLogic = self

    def chmes(self, message):
        if (message.chat.id != BotConfig.chatid):
            log.warning(f"Unauthorized access from chat_id={message.chat.id}")
            return False
        else:
            return True

    def tcd(self):
        self.bot_state.pushNav()
        self.bot_state.currScreenKey = None
        out = self.bot_state.currDir(self.bot_state)
        MessageUtils.send_long_message(
            self.bot, out, 
            bot_state=self.bot_state, 
            screen_key=self.bot_state.currScreenKey
        )
        MessageUtils.update_pinned_message(self.bot, self.bot_state)
        return out

    def pcd(self):
        if self.bot_state.currText == '_home':
            self.bot_state.currDir = self.bot_state.dirs.main
            self.bot_state.navHistory = []
            self.bot_state.props = {}
            self.tcd()
        elif self.bot_state.currText == '_prev':
            prev_dir = self.bot_state.popNav()
            self.bot_state.currDir = prev_dir
            self.bot_state.currScreenKey = None
            out = self.bot_state.currDir(self.bot_state)
            MessageUtils.send_long_message(
                self.bot, out, 
                bot_state=self.bot_state,
                screen_key=self.bot_state.currScreenKey
            )
            MessageUtils.update_pinned_message(self.bot, self.bot_state)
        elif self.bot_state.currText == '_help':
            # Устанавливаем режим помощи для текущего раздела
            self.bot_state.props['show_help'] = True
            self.bot_state.currText = ''
            self.tcd()
        elif self.bot_state.currText.startswith('_rt_'):
            # Toggle routine task from pinned message
            parts = self.bot_state.currText.split('_')
            if len(parts) >= 4:
                routine_type = parts[2]  # 'morning' or 'evening'
                task_id = '_'.join(parts[3:])  # task UUID
                import db
                db.toggle_routine_task(task_id)
            MessageUtils.update_pinned_message(self.bot, self.bot_state)
        elif self.bot_state.currText == '_expired':
            self.bot_state.currDir = self.bot_state.dirs.main
            self.bot_state.navHistory = []
            self.bot_state.props = {}
            self.tcd()

    def mesaloc(self, message):
        if (self.chmes(message)):
            # Добавляем сообщение пользователя в список для удаления
            self.bot_state.messageIds.append(message.message_id)
            self.bot_state.currText = message.text
            if (self.bot_state.currText[0] != '_'):
                self.tcd()
            else:
                self.pcd()

    def callaloc(self, call):
        log.debug(f"Callback: {self.bot_state.currText}")
        if (self.chmes(call.message)):
            self.bot.answer_callback_query(call.id)
            self.bot_state.currText = EncodingUtils.decode(
                call.data, self.bot_state.buttonPull)
            if (self.bot_state.currText[0] != '_'):
                self.tcd()
            else:
                self.pcd()
