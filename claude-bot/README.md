# Claude Telegram Bot

Скрипт для автоматических ответов в Telegram чате с использованием Claude API.
Работает от вашего личного аккаунта через Telethon.

## Установка

```bash
cd claude-bot
pip install telethon anthropic
```

## Настройка

1. Скопируйте конфиг:
```bash
cp config.example.py config.py
```

2. Отредактируйте `config.py`:
   - `CLAUDE_API_KEY` — ваш ключ от Claude API
   - `TARGET_CHAT` — username или ID чата для прослушивания

## Запуск

```bash
python claude_telegram.py
```

При первом запуске потребуется авторизация:
- Введите номер телефона
- Введите код из Telegram

После этого создастся файл `claude_session.session` и повторная авторизация не потребуется.

## Как работает

1. Скрипт слушает сообщения в указанном чате
2. При получении сообщения отправляет его в Claude API
3. Отвечает на сообщение ответом от Claude
4. Сохраняет контекст последних 20 сообщений
