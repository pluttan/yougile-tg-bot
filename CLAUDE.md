# CLAUDE.md

Guidance for Claude Code (claude.ai/code) working in this repo.

## Project Overview

Russian-language Telegram bot for task management + routine tracking. Python Telegram bot (pyTelegramBotAPI) on top of SQLite, optional FastAPI backend for external HTTP access, optional Node.js service that renders a calendar screenshot. An AI assistant layer (Gemini, Shiki persona) sits on top of the main menu and handles free-form user input via auto function-calling over a set of routine/inbox tools.

## Build / Run

```bash
make install          # all deps (python + node)
make run              # all services (backend :8000, epg :3001, bot)
make run-bot          # just the bot (most common during dev)
make dev              # auto-reload (watchdog)
make stop             # kill backgrounded services
make test             # pytest -q tests/
make clean            # wipe venv, node_modules, bot.db
```

## Architecture

```
bot/
├── bot.py                # entry: handlers (/start, /reset, echo, callbacks)
├── dirs.py               # Box registry of screens
├── config/
│   ├── botState.py       # navigation state machine
│   ├── botLogic.py       # dispatch + send
│   ├── keyboard/format/message/macroParser utils
│   ├── ai.py             # Gemini client (google-genai SDK)
│   ├── ai_tools.py       # 12 tool functions over db.*
│   └── ai_persona.md     # system prompt (Shiki persona)
├── db/                   # sqlite access, one module per domain
│   ├── connection, tables, messages, labels, tasks
│   ├── routine, recurring, reminders, invest, game
│   ├── cache, settings, ai
│   └── ...
└── dir/
    ├── _common.py                 # is_nav_button, render_blocks
    ├── mainDir.py                 # dispatcher → main/* + AI fallback
    ├── main/{helpers,quick_add,inbox,search}.py
    ├── routineDir.py              # dispatcher → routine/*
    ├── routine/{helpers,list,task,rule,meta}.py
    ├── allTasksDir.py             # dispatcher → allTasks/*
    ├── allTasks/{helpers,management,nav,showall,board,column}.py
    ├── settingsDir.py             # dispatcher → settings/handlers
    ├── settings/{helpers,handlers}.py
    ├── epgDir.py, investDir.py, gameDir.py
    └── taskUtils.py               # primitives

backend/main.py           # FastAPI (/api-v2/tasks, /projects, /boards, /columns)
epg/screenshot.js         # Puppeteer calendar renderer on :3001
tests/                    # pytest suite (~176 tests)
```

## State Machine Pattern

Each big screen is a thin dispatcher:

```python
# bot/dir/routineDir.py
from dir.routine.list import handle_list, handle_add_column
from dir.routine.task import handle_add, handle_edit_task

_HANDLERS = {'list': handle_list, 'add': handle_add, ...}

def routineDir(state):
    mode = state.props.get('routine_mode', 'list')
    handler = _HANDLERS.get(mode)
    if handler:
        return handler(state, state.currText)
    # unknown mode → reset
    state.props['routine_mode'] = 'list'; state.currText = ''
    state.botLogic.tcd(); return None
```

Each handler is `(state, curr_text) -> str | None`. Returning `None` means the handler already triggered a transition via `state.botLogic.tcd()` — outer send is skipped.

Shared utils: `bot/dir/_common.py` — `is_nav_button(text)`, `render_blocks(template, **kwargs)`.

## AI Layer (optional)

Requires `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in `.env`. Uses `google-genai` SDK with Gemini 2.5 Flash by default (override via `GEMINI_MODEL`).

Flow: user writes free text in main menu → `mainDir` calls `ai.ask(chat_id, text)` → Gemini client with persona + history + 12 tools via auto function-calling → model invokes tools as needed, returns final text → persisted in `ai_messages`, compacted via `ai_summary` when >40 live messages. `/reset` wipes both.

Adding a tool: Python fn with Russian docstring (Gemini reads it for schema) → return `str` → append to `ALL_TOOLS` in `ai_tools.py` → unit test in `tests/test_ai_tools.py`.

## Code Conventions

- **Python**: snake_case fns, PascalCase classes, UPPER_SNAKE consts. f-strings. Parameterized SQL with `?`. Type hints where helpful.
- **JavaScript**: CommonJS, camelCase, async/await with try/catch.
- **Language**: all user-facing strings in Russian.
- **Commit messages**: English, no Claude/AI attribution — signed as `pluttan`.

## Database

SQLite at `bot/bot.db`. Per-domain modules under `bot/db/`. Migrations are auto-run `create_*_table()` helpers + `PRAGMA table_info` column checks — called lazily on first use or explicitly at bot startup (`bot/bot.py`).

## Testing

`pytest` under `tests/`. Run with `make test` or `venv/bin/python -m pytest -q tests/`.

Key fixtures (`tests/conftest.py`):
- `tmp_db` — temp sqlite + tables. Most handler tests build on this.

Suites:
- `test_db.py`, `test_macro_parser.py` — low-level.
- `test_routine.py`, `test_all_tasks.py`, `test_main.py`, `test_settings.py` — dispatcher smoke + handler behaviour.
- `test_dirs_smoke.py` — regression guard: every dir module imports cleanly; nobody imports helpers from deleted monolith paths.
- `test_ai.py`, `test_ai_tools.py` — AI module + each of the 12 tools.

When adding a feature, add a smoke or unit test. When moving a function between files, grep for call sites — `test_dirs_smoke.py::TestNoStaleImports` catches the obvious cases.
