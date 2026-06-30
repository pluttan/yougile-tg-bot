# AGENTS.md

## Project Overview

A Russian-language Telegram bot for task management with a FastAPI backend and a Node.js EPG (calendar visualization) service. Uses SQLite for persistence.

### Architecture

```
yougileTgBot/
├── bot/                      # Python Telegram bot (pyTelegramBotAPI)
│   ├── bot.py                # Entry point, message handlers (/start, /reset, …)
│   ├── dirs.py               # Screen directory registry (Box)
│   ├── config/
│   │   ├── botState.py       # State machine for navigation
│   │   ├── botLogic.py       # Main bot logic controller
│   │   ├── botConfig.py      # Bot token and chat configuration
│   │   ├── keyboardUtils.py, formatUtils.py, messageUtils.py
│   │   ├── macroParser.py    # Quick-add macro parsing (+A, +t15.01, …)
│   │   ├── ai.py             # Gemini AI layer (Shiki persona, auto function-calling)
│   │   ├── ai_tools.py       # 12 tool functions exposed to the model
│   │   └── ai_persona.md     # System prompt (persona + rules)
│   ├── db/                   # SQLite access, one module per domain
│   │   ├── connection.py, tables.py, messages.py
│   │   ├── tasks.py, labels.py, reminders.py, recurring.py
│   │   ├── routine.py, invest.py, game.py, cache.py, settings.py
│   │   └── ai.py             # AI chat history + rolling summary
│   └── dir/                  # Screen handlers (state machine screens)
│       ├── _common.py        # shared utils (is_nav_button, render_blocks)
│       ├── mainDir.py        # dispatcher → main/ + search + AI fallback
│       ├── main/             # helpers, quick_add, inbox, search
│       ├── routineDir.py     # dispatcher → routine/*
│       ├── routine/          # helpers, list, task, rule, meta
│       ├── allTasksDir.py    # dispatcher → allTasks/*
│       ├── allTasks/         # helpers, management, nav, showall, board, column
│       ├── settingsDir.py    # dispatcher → settings/handlers
│       ├── settings/         # helpers, handlers (11 mode handlers)
│       ├── epgDir.py, investDir.py, gameDir.py   # smaller, still monolithic
│       └── taskUtils.py      # add/update/toggle/delete task primitives
├── backend/                  # FastAPI REST API
│   └── main.py               # Tasks/Projects/Boards/Columns CRUD
├── epg/                      # Node.js calendar screenshot service
│   └── screenshot.js         # Puppeteer-based calendar renderer
├── tests/                    # pytest suite, ~176 tests
└── Makefile                  # Build and run commands
```

**Screen dispatch pattern.** Each big screen (`routineDir`, `allTasksDir`,
`mainDir`, `settingsDir`) is now a thin function that reads `state.props['<>_mode']`
and looks it up in a HANDLERS dict imported from the screen's submodule. Each
handler is `(state, curr_text) -> str | None`. Returning `None` means the
handler triggered a state transition via `state.botLogic.tcd()`, so the outer
send is not needed.

---

## Build / Lint / Test Commands

### Installation

```bash
make install          # Install all dependencies (Python + Node.js)
make install-python   # Python dependencies only
make install-node     # Node.js dependencies only
```

### Running Services

```bash
make run              # Start all services (backend, epg, bot)
make run-backend      # Start FastAPI backend on port 8000
make run-epg          # Start EPG service on port 3001
make run-bot          # Start Telegram bot
make dev              # Development mode with auto-reload (watchdog)
make stop             # Stop all running services
```

### Cleanup

```bash
make clean            # Remove venv, node_modules, and bot.db
```

### Testing

`pytest` suite under `tests/` — currently ~176 tests.

```bash
make test                         # pytest -q tests/
venv/bin/python -m pytest -q tests/<file>.py   # targeted run
```

Layout:
- `tests/conftest.py` — `tmp_db` fixture (temp sqlite, creates core tables).
- `tests/test_db.py` — raw db layer.
- `tests/test_macro_parser.py` — quick-add macros.
- `tests/test_routine.py`, `test_all_tasks.py`, `test_main.py`, `test_settings.py` — dispatcher + handlers smoke.
- `tests/test_dirs_smoke.py` — cross-dir regression guard: every dir module must import and call cleanly, no one imports helpers from old monolithic paths.
- `tests/test_ai.py` — AI module imports, persona, db round-trip, compaction threshold.
- `tests/test_ai_tools.py` — unit tests for each of the 12 Gemini tool functions.

---

## Code Style Guidelines

### Python

#### Imports

Order imports as:
1. Standard library
2. Third-party packages
3. Local modules

```python
import sqlite3
import json
from datetime import date, datetime

from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup

from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
import db
```

#### Naming Conventions

| Element | Convention | Example |
|---------|------------|---------|
| Classes | PascalCase | `BotState`, `MessageUtils`, `FormatUtils` |
| Functions | snake_case | `get_all_labels`, `save_message_id` |
| Constants | UPPER_SNAKE | `ROUTINE_COLUMN_ID`, `SERVICE_COLUMN_ID` |
| Variables | snake_case | `curr_text`, `task_id`, `cal_month` |

#### Type Hints

Use type hints for function signatures, especially in:
- FastAPI endpoints (required by Pydantic)
- API client methods
- Public utility functions

```python
from typing import Optional, List

def get_tasks(columnId: Optional[str] = None, limit: int = 50) -> dict:
    ...
```

#### Docstrings

Use triple-quote docstrings in Russian for user-facing descriptions:

```python
def migrate_task_deadline():
    """Добавляет колонку deadline в таблицу task если её нет."""
    ...
```

#### String Formatting

Use f-strings:

```python
return f"{proj_title}/{board_title}/{col_title}"
print(f"Error: {e}")
```

#### SQL Queries

Always use parameterized queries with `?` placeholders:

```python
cursor.execute("SELECT * FROM task WHERE columnId = ?", (column_id,))
cursor.execute(
    "INSERT INTO task (id, title, columnId) VALUES (?, ?, ?)",
    (task_id, title, column_id)
)
```

#### Error Handling

Use try/except with specific exception types when possible:

```python
try:
    bot.delete_message(chat_id, message_id)
except Exception:
    pass  # Message already deleted
```

For critical errors, log with context:

```python
except Exception as e:
    print(f"Error sending photo: {e}")
```

### JavaScript (Node.js)

#### Module System

Use CommonJS (not ES modules):

```javascript
const express = require('express');
const puppeteer = require('puppeteer');
const path = require('path');
```

#### Naming Conventions

| Element | Convention | Example |
|---------|------------|---------|
| Functions | camelCase | `getColorByPercent`, `generateCalendarHtml` |
| Variables | camelCase | `viewportWidth`, `backgroundBase64` |
| Constants | camelCase or UPPER_SNAKE | `catppuccin`, `monthNames` |

#### Async/Await

Use async/await for asynchronous operations:

```javascript
app.get('/screenshot', async (req, res) => {
    try {
        const browser = await puppeteer.launch({ headless: "new" });
        const page = await browser.newPage();
        await page.setViewport({ width: 800, height: 600 });
        // ...
    } catch (error) {
        console.error('Error:', error);
        res.status(500).send('Error creating screenshot');
    }
});
```

#### Error Handling

Wrap async operations in try/catch:

```javascript
try {
    const metadata = await sharp(imagePath).metadata();
    return { width: metadata.width, height: metadata.height };
} catch (e) {
    return null;
}
```

---

## Database Schema

SQLite database at `bot/bot.db` with tables:
- `projects` - Project entities
- `board` - Boards within projects
- `column` - Columns within boards
- `task` - Tasks with title, deadline, priority, labels
- `labels` - Label definitions
- `task_labels` - Task-label associations
- `recurring_rules` - Recurring task configuration
- `routine_stats` - Daily routine completion stats
- `bot_messages` - Message ID tracking for cleanup
- `pinned_message` - Pinned message tracking

---

## State Machine Pattern

The bot uses a state machine for navigation. Key concepts:

- `BotState.currDir` — current screen function (main / allTasks / routine / settings / epg / invest / game).
- `BotState.props` — screen-specific state (`main_mode`, `tasks_mode`, `routine_mode`, `settings_mode`, …).
- `BotState.navHistory` — navigation stack for "back" functionality.
- Screen dispatchers return formatted text or `None` (when they triggered a redirect via `state.botLogic.tcd()`).

Current layout — each big screen is a thin dispatcher over a HANDLERS dict:

```python
# bot/dir/routineDir.py
from dir.routine.list import handle_list, handle_add_column, ...
from dir.routine.task import handle_add, handle_edit_task, ...

_HANDLERS = {'list': handle_list, 'add': handle_add, ...}

def routineDir(state):
    mode = state.props.get('routine_mode', 'list')
    handler = _HANDLERS.get(mode)
    if handler:
        return handler(state, state.currText)
    # unknown mode → reset to default
    state.props['routine_mode'] = 'list'
    state.currText = ''
    state.botLogic.tcd()
    return None
```

Handlers live in the per-screen subpackage (`bot/dir/routine/`, `bot/dir/allTasks/`,
`bot/dir/main/`, `bot/dir/settings/`) and share utils from `bot/dir/_common.py`
(`is_nav_button`, `render_blocks`) plus each package's own `helpers.py`.

---

## Common Patterns

### Adding a New Screen

1. Create package `bot/dir/yourDir/` with `helpers.py` + `handlers.py` (or a single file for simple screens).
2. Expose a `HANDLERS` dict from the subpackage.
3. Write `bot/dir/yourDir.py` as a thin dispatcher.
4. Register the dispatcher in `bot/dirs.py` (`Box`).
5. Add a smoke test in `tests/test_dirs_smoke.py` (import + call with empty state).

### Adding a new AI tool

1. Define a Python function in `bot/config/ai_tools.py` with a Russian docstring (Gemini reads it to build the schema) and simple types.
2. Return a human-readable `str` — Gemini paraphrases it back to the user.
3. Append the function to `ALL_TOOLS`.
4. Add a unit test in `tests/test_ai_tools.py`.

### Adding Database Migration

Add migration function in `db.py` and call at module load:

```python
def migrate_new_column():
    conn = sqlite3.connect(database_path)
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(task)")
    columns = [col[1] for col in cursor.fetchall()]
    if 'new_column' not in columns:
        cursor.execute("ALTER TABLE task ADD COLUMN new_column TEXT")
        conn.commit()
    conn.close()

migrate_new_column()  # Auto-run on import
```

### Creating Keyboard Buttons

```python
from config.keyboardUtils import KeyboardUtils

# Single column of buttons
keys = ['Option 1', 'Option 2', 'Option 3']
KeyboardUtils.genkeys(state, keys, home=True, previous=True)

# Multi-column row
keys = [['A', 'B', 'C', 'D'], 'Another option']
KeyboardUtils.genkeys(state, keys, home=True, previous=True)
```

---

## Important Notes

- **Language**: All user-facing strings are in Russian
- **Bot Token**: Stored in `bot/config/botConfig.py` (DO NOT commit real tokens)
- **Ports**: Backend runs on 8000, EPG on 3001
- **Virtual Environment**: Located at `./venv`, use `venv/bin/python`
