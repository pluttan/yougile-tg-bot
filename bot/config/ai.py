"""Gemini AI layer — persistent Shiki-persona assistant with auto function-calling.

Design:
- system_instruction = ai_persona.md (Shiki) + current summary (if any)
- history = all non-summarized ai_messages rows, in chronological order
- tools = ai_tools.ALL_TOOLS — SDK auto-calls them and feeds results back
- persist: only (user_text, final_model_text) go to sqlite — intermediate
  function_call / function_response are re-derivable; keeping them in db
  would balloon the summary input
- compaction: when live messages > threshold, Gemini itself summarizes
  the oldest batch into `ai_summary.summary`, messages marked in_summary=1
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from config.logger import get_logger
from db import ai as ai_db
from config import ai_tools

log = get_logger('ai')


def _strip_markdown(text: str) -> str:
    """Сryveть markdown из текста — telegram внутри <code> не рендерит MD.

    Покрывает: **bold**, *italic*, `code`, ```fenced```, # headings,
    - bullets, 1. numbered lists.
    """
    if not text:
        return text
    # fenced code blocks ```lang\n...\n``` → plain
    text = re.sub(r'```[a-zA-Z0-9]*\n(.*?)\n```', r'\1', text, flags=re.DOTALL)
    text = re.sub(r'```(.*?)```', r'\1', text, flags=re.DOTALL)
    # inline code
    text = re.sub(r'`([^`\n]+)`', r'\1', text)
    # bold / italic (greedy strip — не обрабатываем вложения)
    text = re.sub(r'\*\*([^\n*]+)\*\*', r'\1', text)
    text = re.sub(r'__([^\n_]+)__', r'\1', text)
    text = re.sub(r'(?<!\w)\*([^\n*]+)\*(?!\w)', r'\1', text)
    text = re.sub(r'(?<!\w)_([^\n_]+)_(?!\w)', r'\1', text)
    # headings → plain
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # bullets • instead of - or *
    text = re.sub(r'^\s*[-*]\s+', '• ', text, flags=re.MULTILINE)
    return text.strip()

_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')
# Авто-fallback когда основная модель упирается в суточный RPD (429).
# flash-lite обычно имеет более высокий дневной лимит, но хуже качество —
# так что это именно fallback, а не default.
_MODEL_FALLBACK = os.environ.get('GEMINI_MODEL_FALLBACK', 'gemini-2.5-flash-lite')

# После 429 на primary не пробуем его N минут — на free tier 429 почти
# всегда = суточная квота, тыкаться бессмысленно. Cooldown отсекает
# "2 api-call per user message" расход (flash 429 → lite).
_PRIMARY_COOLDOWN_SEC = 30 * 60
_primary_unavailable_until = 0.0  # monotonic timestamp

# Persona is assembled from the openclaw workspace files in config/shiki/:
# SOUL, IDENTITY, USER, AGENTS, TOOLS — same source of truth Andrew uses
# in his main Shiki context on pcomp (~/.openclaw/workspace/*.md).
_SHIKI_DIR = Path(__file__).parent / 'shiki'
_PERSONA_FILES = ['SOUL.md', 'IDENTITY.md', 'USER.md', 'AGENTS.md', 'TOOLS.md']

# 503 UNAVAILABLE — Gemini под нагрузкой. 504 DEADLINE_EXCEEDED — timeout.
# Эти retryable с быстрым backoff.
# 429 RESOURCE_EXHAUSTED — обычно суточная квота (на free tier RPD=20 для
# 2.5-flash). Ждать 30+ минут нет смысла; сразу fallback.
_RETRYABLE_MARKERS = ('503', 'UNAVAILABLE', '504', 'DEADLINE_EXCEEDED')
_RETRY_DELAYS = (1.0, 3.0)  # → 3 total attempts


def _is_retryable(exc: Exception) -> bool:
    msg = str(exc).upper()
    return any(m in msg for m in _RETRYABLE_MARKERS)


def is_enabled() -> bool:
    """True if GEMINI_API_KEY is set and the SDK imports cleanly."""
    if not (os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')):
        return False
    try:
        import google.genai  # noqa: F401
        return True
    except ImportError:
        return False


def _load_persona() -> str:
    """Assemble system prompt from all Shiki files (openclaw workspace copy)."""
    parts = []
    for name in _PERSONA_FILES:
        p = _SHIKI_DIR / name
        try:
            parts.append(f'# === {name} ===\n\n{p.read_text(encoding="utf-8").strip()}')
        except Exception as e:
            log.warning(f'could not load {name}: {e}')
    if not parts:
        log.error(f'no persona files loaded from {_SHIKI_DIR}')
        return 'Ты — Шики, кошкодевочка, помощник Андрея в telegram-боте рутины.'

    # Контекст для бота.
    # ВАЖНО: telegram рендерит ответ внутри <code>-рамки. Markdown не работает
    # (звёздочки и дефисы остаются сырыми). Инструкции жёсткие — модель
    # охотно добавляет **bold** и - bullets по привычке, нужно явно запретить.
    bot_context = (
        '\n\n# КОНТЕКСТ ЭТОГО КАНАЛА (telegram-бот Андрея)\n\n'
        'Ты живёшь в telegram-боте для рутины/задач. Твой ответ попадёт в рамку над клавиатурой.\n\n'
        'ФОРМАТ ОТВЕТА — ЖЁСТКИЕ ПРАВИЛА:\n'
        '- Только plain-text. Никакого markdown.\n'
        '- НЕ используй двойные звёздочки для жирного (**...**), одиночные для курсива (*...*), или подчёркивания (_..._) — они не рендерятся, останутся как мусорные символы.\n'
        '- НЕ используй заголовки (#, ##). Просто пиши абзацем.\n'
        '- Списки: либо перечисляй через запятую в одном абзаце, либо переноси строкой, но БЕЗ `- ` и `* ` впереди. Можешь использовать «•» если реально нужен буллет.\n'
        '- НЕ используй `backticks` — они тоже не рендерятся в этой рамке.\n'
        '- Ответ в 2-5 строк по умолчанию. Длинные списки (>10 пунктов) урезай до первых 5-7 + «и ещё N».\n\n'
        'ИНСТРУМЕНТЫ И ДЕЙСТВИЯ:\n'
        '- Tools (list_routine_*, add_routine_*, toggle_task, search_tasks, get_ai_usage и пр.) дёргай смело — это твой рабочий контур.\n'
        '- Если Андрей пишет расплывчато — сначала посмотри состояние (list_*, stats), потом реагируй.\n'
        '- Над ответом уже будет заголовок «ШИКИ 🦊» в рамке — не приветствуй и не представляйся повторно.\n'
        '- ВАЖНО про follow-up: если Андрей уточняет («а что именно», «детальнее», «какие конкретно»), не пересказывай предыдущий ответ из памяти — **зови tool заново** с более узким параметром. Пример: на «что с рутиной» → list_routine_columns; на «а что осталось» → list_pending_routine_tasks (а не повтор списка).\n'
        '- Для вопросов «что осталось / что не сделал / что недоделано» есть отдельный tool list_pending_routine_tasks — он сразу фильтрует pending по колонкам.\n'
    )
    return '\n\n---\n\n'.join(parts) + bot_context


def _build_system_prompt(chat_id: int) -> str:
    parts = [_load_persona()]
    summary = ai_db.get_summary(chat_id)
    if summary:
        parts.append(
            '\n---\n\n'
            '## Что было в разговоре раньше (краткое резюме)\n\n'
            + summary
        )
    return '\n'.join(parts)


def _build_history(chat_id: int) -> list:
    """Convert live (non-summarized) db rows to Gemini Content objects."""
    from google.genai import types
    rows = ai_db.get_live_history(chat_id)
    history = []
    for r in rows:
        history.append(types.Content(
            role=r['role'],
            parts=[types.Part(text=r['content'])],
        ))
    return history


def ask(chat_id: int, user_text: str) -> str | None:
    """Send a user message to Gemini with auto function-calling.

    Returns the model's final text, or None if AI layer is disabled.
    Persists user + final-assistant messages. Triggers compaction if needed.
    """
    if not is_enabled():
        return None

    from google import genai
    from google.genai import types

    def _call(model: str):
        """One model attempt with retry on transient errors."""
        last_exc: Exception | None = None
        for attempt, delay in enumerate([0.0, *_RETRY_DELAYS]):
            if delay:
                time.sleep(delay)
            try:
                client = genai.Client()
                chat = client.chats.create(
                    model=model,
                    config=types.GenerateContentConfig(
                        system_instruction=_build_system_prompt(chat_id),
                        tools=ai_tools.ALL_TOOLS,
                    ),
                    history=_build_history(chat_id),
                )
                response = chat.send_message(user_text)
                text = _strip_markdown((response.text or '').strip())
                try:
                    ai_db.record_usage(chat_id, model, getattr(response, 'usage_metadata', None))
                except Exception as ue:
                    log.warning(f'failed to record usage (non-fatal): {ue}')
                return text, None  # success
            except Exception as e:
                last_exc = e
                if not _is_retryable(e):
                    return None, e
                log.warning(f'gemini transient error on {model} (attempt {attempt + 1}/{len(_RETRY_DELAYS) + 1}): {e}')
        return None, last_exc

    global _primary_unavailable_until
    now = time.monotonic()
    primary_on_cooldown = now < _primary_unavailable_until

    if primary_on_cooldown and _MODEL_FALLBACK and _MODEL_FALLBACK != _MODEL:
        # Знаем что primary в cooldown после недавнего 429 — сразу на fallback
        reply, err = _call(_MODEL_FALLBACK)
    else:
        reply, err = _call(_MODEL)
        # RPD 429 на primary → ставим cooldown и пробуем fallback
        if reply is None and err is not None and '429' in str(err) and _MODEL_FALLBACK and _MODEL_FALLBACK != _MODEL:
            _primary_unavailable_until = now + _PRIMARY_COOLDOWN_SEC
            log.warning(
                f'{_MODEL} quota exhausted (429), falling back to {_MODEL_FALLBACK} '
                f'(primary на cooldown {_PRIMARY_COOLDOWN_SEC // 60} мин)'
            )
            reply, err = _call(_MODEL_FALLBACK)

    if reply is None:
        if err is not None:
            log.error(f'gemini ask failed: {err}')
        return None

    ai_db.save_message(chat_id, 'user', user_text)
    if reply:
        ai_db.save_message(chat_id, 'model', reply)

    if ai_db.needs_compaction(chat_id):
        try:
            _compact(chat_id)
        except Exception as e:
            log.error(f'compaction failed (non-fatal): {e}')

    return reply or None


def _compact(chat_id: int):
    """Ask Gemini to summarize the oldest batch of live messages."""
    from google import genai
    from google.genai import types

    batch = ai_db.get_oldest_live_batch(chat_id, ai_db.COMPACT_BATCH)
    if not batch:
        return

    existing_summary = ai_db.get_summary(chat_id)
    transcript = '\n'.join(f"[{m['role']}] {m['content']}" for m in batch)

    prompt_parts = []
    if existing_summary:
        prompt_parts.append('Предыдущее резюме разговора:\n' + existing_summary)
    prompt_parts.append(
        'Добавь в резюме следующие новые сообщения (сжато, сохранив важные факты, решения, '
        'предпочтения Андрея по рутине, что было создано/удалено, паттерны поведения). '
        'Возвращай одно цельное обновлённое резюме на русском, lowercase, сжато:\n\n'
        + transcript
    )

    client = genai.Client()
    resp = client.models.generate_content(
        model=_MODEL,
        contents='\n\n'.join(prompt_parts),
    )
    try:
        ai_db.record_usage(chat_id, _MODEL, getattr(resp, 'usage_metadata', None))
    except Exception as ue:
        log.warning(f'failed to record compaction usage (non-fatal): {ue}')

    new_summary = (resp.text or '').strip()
    if not new_summary:
        log.warning('compaction returned empty summary, skipping')
        return

    last_id = batch[-1]['id']
    ai_db.apply_compaction(chat_id, new_summary, last_id)
    log.info(f'compacted {len(batch)} messages for chat {chat_id} (up to id {last_id})')
