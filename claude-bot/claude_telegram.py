# -*- coding: utf-8 -*-
"""
Claude Telegram Bot - работает от вашего аккаунта через Telethon.
Отвечает на сообщения в указанном чате используя Claude API.

Использование:
1. Установите зависимости: pip install telethon anthropic
2. Укажите API ключи в config.py
3. Запустите: python claude_telegram.py
"""

import asyncio
import base64
import os
import tempfile
from telethon import TelegramClient, events
from anthropic import Anthropic

# Импорт конфигурации
try:
    from config import API_ID, API_HASH, CLAUDE_API_KEY
except ImportError:
    print("Ошибка: создайте файл config.py с настройками!")
    print("Пример в config.example.py")
    exit(1)

# Инициализация клиентов
client = TelegramClient('claude_session', API_ID, API_HASH)
anthropic = Anthropic(
    base_url="http://127.0.0.1:8045",
    api_key=CLAUDE_API_KEY
)

# История сообщений для контекста (отдельно для каждого чата)
conversation_histories = {}
MAX_HISTORY = 20


def get_chat_history(chat_id):
    """Получает историю для конкретного чата."""
    if chat_id not in conversation_histories:
        conversation_histories[chat_id] = []
    return conversation_histories[chat_id]


async def get_claude_response(chat_id: int, message_text: str, sender_name: str, image_data: list = None) -> str:
    """Получает ответ от Claude API."""

    history = get_chat_history(chat_id)

    # Формируем контент сообщения
    if image_data:
        # Сообщение с картинками
        content = []
        for img in image_data:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": img["media_type"],
                    "data": img["data"]
                }
            })
        content.append({
            "type": "text",
            "text": f"{sender_name}: {message_text}"
        })
    else:
        content = f"{sender_name}: {message_text}"

    # Добавляем сообщение в историю
    history.append({
        "role": "user",
        "content": content
    })

    # Ограничиваем историю
    while len(history) > MAX_HISTORY:
        history.pop(0)

    try:
        # Используем streaming для моделей с thinking
        assistant_message = ""
        with anthropic.messages.stream(
            model="claude-opus-4-5-thinking",
            max_tokens=32768,
            system="""Ты — дружелюбный ассистент в Telegram чате.
Отвечай кратко и по делу. Используй русский язык.
Можешь использовать эмодзи для выразительности.

Когда тебе дают контекст в формате [Сообщение на которое отвечают], это сообщение другого человека, на которое пользователь ответил с тегом #claude. Учитывай этот контекст при ответе.

Ты можешь анализировать изображения и читать текст из файлов, которые тебе присылают.""",
            messages=history
        ) as stream:
            for text in stream.text_stream:
                assistant_message += text

        # Сохраняем ответ в историю
        history.append({
            "role": "assistant",
            "content": assistant_message
        })

        return assistant_message

    except Exception as e:
        return f"❌ Ошибка Claude API: {str(e)}"


async def download_and_encode_media(event):
    """Скачивает и кодирует медиа в base64."""
    images = []
    file_text = ""

    message = event.message

    # Проверяем есть ли медиа
    if message.media:
        try:
            # Скачиваем файл
            file_bytes = await event.client.download_media(message, bytes)

            if file_bytes:
                # Определяем тип файла
                if message.photo:
                    # Это фото
                    encoded = base64.b64encode(file_bytes).decode('utf-8')
                    images.append({
                        "media_type": "image/jpeg",
                        "data": encoded
                    })
                elif message.document:
                    mime_type = message.document.mime_type or ""
                    file_name = ""
                    for attr in message.document.attributes:
                        if hasattr(attr, 'file_name'):
                            file_name = attr.file_name
                            break

                    # Изображения
                    if mime_type.startswith("image/"):
                        encoded = base64.b64encode(file_bytes).decode('utf-8')
                        images.append({
                            "media_type": mime_type,
                            "data": encoded
                        })
                    # Текстовые файлы
                    elif mime_type.startswith("text/") or file_name.endswith(('.txt', '.py', '.js', '.json', '.md', '.csv', '.xml', '.html', '.css', '.yaml', '.yml', '.sh', '.bat', '.log', '.ini', '.conf', '.cfg')):
                        try:
                            file_text = f"\n\n[Содержимое файла {file_name}]:\n```\n{file_bytes.decode('utf-8')}\n```"
                        except UnicodeDecodeError:
                            file_text = f"\n\n[Файл {file_name} не удалось прочитать как текст]"
                    else:
                        file_text = f"\n\n[Прикреплён файл: {file_name or 'без имени'}, тип: {mime_type}]"

        except Exception as e:
            print(f"Ошибка загрузки медиа: {e}")

    return images, file_text


async def process_claude_request(event):
    """Обрабатывает запрос к Claude."""

    message_text = event.message.text or ""

    # Отвечаем только если есть тег #claude
    if '#claude' not in message_text.lower():
        return

    # Получаем ID чата для разделения истории
    chat_id = event.chat_id

    # Убираем тег из сообщения
    clean_text = message_text.replace('#claude', '').replace('#Claude', '').replace('#CLAUDE', '').strip()

    # Загружаем медиа из текущего сообщения
    images, file_text = await download_and_encode_media(event)
    clean_text += file_text

    # Проверяем, есть ли reply на другое сообщение
    reply_context = ""
    reply_images = []
    if event.message.reply_to_msg_id:
        try:
            reply_msg = await event.message.get_reply_message()
            if reply_msg:
                # Определяем имя отправителя оригинального сообщения
                if reply_msg.out:
                    reply_name = "Я"
                else:
                    reply_sender = await reply_msg.get_sender()
                    reply_name = getattr(reply_sender, 'first_name', 'User') or 'User'

                reply_text = reply_msg.text or ""

                # Загружаем медиа из reply сообщения
                class FakeEvent:
                    def __init__(self, msg, client):
                        self.message = msg
                        self.client = client

                fake_event = FakeEvent(reply_msg, event.client)
                reply_imgs, reply_file_text = await download_and_encode_media(fake_event)
                reply_images = reply_imgs
                reply_text += reply_file_text

                if reply_text or reply_images:
                    reply_context = f"""[Сообщение на которое отвечают (от {reply_name})]:
{reply_text}

"""
        except Exception as e:
            print(f"Ошибка получения reply: {e}")

    # Объединяем картинки
    all_images = reply_images + images

    # Формируем полный запрос
    if reply_context:
        if clean_text:
            full_query = f"{reply_context}[Вопрос/комментарий к этому сообщению]: {clean_text}"
        else:
            full_query = f"{reply_context}[Задача]: Прокомментируй или ответь на это сообщение"
    else:
        if not clean_text and not all_images:
            return
        full_query = clean_text or "Что на этом изображении?"

    # Получаем имя отправителя
    if event.out:
        sender_name = "Я"
    else:
        sender = await event.get_sender()
        sender_name = getattr(sender, 'first_name', 'User') or 'User'

    img_info = f" + {len(all_images)} изображений" if all_images else ""
    print(f"📩 [{chat_id}] {sender_name}: {full_query[:60]}...{img_info}")

    # Отправляем заглушку
    thinking_msg = await event.reply("🤔 Claude думает...")

    # Получаем ответ от Claude
    response = await get_claude_response(chat_id, full_query, sender_name, all_images if all_images else None)

    # Редактируем сообщение с ответом
    await thinking_msg.edit(response)
    print(f"🤖 Claude: {response[:50]}...")


@client.on(events.NewMessage(func=lambda e: e.is_private))
async def handle_new_message(event):
    """Обрабатывает новые сообщения во всех личках."""
    await process_claude_request(event)


@client.on(events.MessageEdited(func=lambda e: e.is_private))
async def handle_edited_message(event):
    """Обрабатывает отредактированные сообщения во всех личках."""
    await process_claude_request(event)


async def main():
    """Главная функция."""
    print("🚀 Запуск Claude Telegram бота...")
    print("📍 Слушаю все личные чаты")
    print("⏳ Подключение к Telegram...")

    await client.start()

    me = await client.get_me()
    print(f"✅ Подключено как: {me.first_name} (@{me.username})")
    print("👂 Слушаю сообщения... (Ctrl+C для выхода)")
    print("💡 Триггер: #claude (новые сообщения и редактирование)")

    await client.run_until_disconnected()


if __name__ == '__main__':
    asyncio.run(main())
