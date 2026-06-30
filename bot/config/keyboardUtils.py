from telebot.types import InlineKeyboardButton as Button, InlineKeyboardMarkup as Markup
from config.encodingUtils import EncodingUtils as eu
from texts.textsLoader import get_header


class KeyboardUtils:
    
    @staticmethod
    def genkeys(bot_state, keys, home=True, previous=True, help_btn=False):
        markup = Markup(row_width=8)
        for i in keys:
            if isinstance(i, list):
                row = [Button(k, callback_data=eu.encode(k, bot_state.buttonPull)) for k in i]
                markup.row(*row)
            else:
                markup.add(Button(i, callback_data=eu.encode(i, bot_state.buttonPull)))
        
        nav_buttons = []
        
        # Кнопка "назад" — скрываем если она ведёт туда же куда "домой"
        if previous:
            # Проверяем есть ли куда возвращаться кроме главной
            has_nav_history = len(bot_state.navHistory) > 1
            has_parent_mode = bot_state._get_parent_mode() is not None
            
            if has_nav_history or has_parent_mode:
                back_text = get_header('buttons', 'back') or "← Назад"
                nav_buttons.append(
                    Button(back_text, callback_data=eu.encode("_prev", bot_state.buttonPull))
                )
        
        if home:
            home_text = get_header('buttons', 'home') or "⌂ Домой"
            nav_buttons.append(
                Button(home_text, callback_data=eu.encode("_home", bot_state.buttonPull))
            )
        
        if help_btn:
            help_text = get_header('buttons', 'help') or "? Помощь"
            nav_buttons.append(
                Button(help_text, callback_data=eu.encode("_help", bot_state.buttonPull))
            )
        
        if nav_buttons:
            markup.row(*nav_buttons)
        
        bot_state.currBtns = markup
        return markup
