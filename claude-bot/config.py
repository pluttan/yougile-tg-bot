# -*- coding: utf-8 -*-
"""
Конфигурация Claude Telegram бота.
Скопируйте в config.py и заполните свои значения.
"""
import os

# Telegram API (получить на https://my.telegram.org)
API_ID = 33845614
API_HASH = "a80b39563c953f24eace82fae4c9a36f"

# Claude API ключ (получить на https://console.anthropic.com)
CLAUDE_API_KEY = os.environ.get("CLAUDE_API_KEY", "")  # ← Задайте через переменную окружения

# Целевой чат (username или ID)
# Примеры:
#   TARGET_CHAT = "username"        # username пользователя
#   TARGET_CHAT = 123456789         # ID чата/пользователя
#   TARGET_CHAT = "my_group_chat"   # username группы
TARGET_CHAT = "telephonist95"  # ← Укажите чат
