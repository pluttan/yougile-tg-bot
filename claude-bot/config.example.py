# -*- coding: utf-8 -*-
"""
Конфигурация Claude Telegram бота.
Скопируйте в config.py и заполните свои значения.
"""
import os

# Telegram API (получить на https://my.telegram.org)
API_ID = 12345678
API_HASH = "your_api_hash_here"

# Claude API ключ (получить на https://console.anthropic.com)
CLAUDE_API_KEY = os.environ.get("CLAUDE_API_KEY", "")  # или задать напрямую для локального запуска

# Целевой чат (username или ID)
# Примеры:
#   TARGET_CHAT = "username"        # username пользователя
#   TARGET_CHAT = 123456789         # ID чата/пользователя
#   TARGET_CHAT = "my_group_chat"   # username группы
TARGET_CHAT = "your_chat_username"  # ← Укажите чат
