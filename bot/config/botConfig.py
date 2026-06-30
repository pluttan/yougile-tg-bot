import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))


class BotConfig:
    """Configuration settings for the bot."""

    token = os.getenv("BOT_TOKEN", "")
    chatid = int(os.getenv("BOT_CHAT_ID", "0"))