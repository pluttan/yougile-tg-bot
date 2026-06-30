"""CLI для просмотра расхода Gemini AI без захода в бота.

Usage:
    python bot/ai_stats.py              # сводка за сегодня + 7 + 30 дней
    python bot/ai_stats.py --days 1     # только за день
    python bot/ai_stats.py --days 30    # за месяц
    python bot/ai_stats.py --raw        # последние 20 сырых записей
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Make sure we import from the bot/ dir regardless of cwd
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

try:
    from dotenv import load_dotenv
    load_dotenv(_HERE.parent / '.env')
except ImportError:
    pass


def _fmt_int(n: int) -> str:
    return f'{n:,}'.replace(',', ' ')


def _print_stats(days: int, model: str):
    from db import ai as ai_db
    from config.ai_limits import get_limits

    stats = ai_db.get_usage_stats(days=days)
    limits = get_limits(model)

    label = {1: 'за 1 день', 7: 'за 7 дней', 30: 'за 30 дней'}.get(days, f'за {days} дн.')
    print(f'\n── расход {label} (модель {model}) ─────────────────')
    print(f'  запросов:         {stats["requests"]}')
    print(f'  сегодня:          {stats["requests_today"]}')
    print(f'  токенов всего:    {_fmt_int(stats["total_tokens"])}')
    print(f'    промт:          {_fmt_int(stats["prompt_tokens"])}')
    print(f'    ответ:          {_fmt_int(stats["candidates_tokens"])}')
    if stats['thoughts_tokens']:
        print(f'    thinking:       {_fmt_int(stats["thoughts_tokens"])}')
    if stats['tool_use_tokens']:
        print(f'    tool_use:       {_fmt_int(stats["tool_use_tokens"])}')
    if stats['cached_tokens']:
        print(f'    из кэша:        {_fmt_int(stats["cached_tokens"])}')

    if limits:
        rpd = stats['requests_today']
        pct = round(100 * rpd / limits['rpd'], 1) if limits['rpd'] else 0
        print(f'\n  free tier: {limits["rpm"]} RPM / {_fmt_int(limits["tpm"])} TPM / {limits["rpd"]} RPD')
        print(f'  сегодня: {rpd}/{limits["rpd"]} RPD ({pct}%)')
        if pct > 80:
            print('  ⚠ близко к суточному лимиту')


def _print_raw(limit: int):
    from db import ai as ai_db
    from db.connection import get_conn

    ai_db.create_ai_tables()
    print(f'\n── последние {limit} вызовов ─────────────────')
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT ts, chat_id, model, prompt_tokens, candidates_tokens,
                   thoughts_tokens, tool_use_tokens, total_tokens
            FROM ai_usage ORDER BY id DESC LIMIT ?
        """, (limit,))
        rows = cur.fetchall()

    if not rows:
        print('  (пусто)')
        return

    print(f'  {"ts":<19} {"chat":>10} {"prompt":>7} {"out":>7} {"think":>6} {"tool":>5} {"total":>7}')
    for r in rows:
        ts = r[0][:19]
        print(f'  {ts:<19} {r[1]:>10} {r[3]:>7} {r[4]:>7} {r[5]:>6} {r[6]:>5} {r[7]:>7}')


def main():
    p = argparse.ArgumentParser(description='Gemini AI usage stats for yougileTgBot')
    p.add_argument('--days', type=int, help='agg window, default prints 1/7/30 summary')
    p.add_argument('--raw', action='store_true', help='last 20 raw usage rows')
    p.add_argument('--raw-limit', type=int, default=20)
    args = p.parse_args()

    model = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')

    if args.raw:
        _print_raw(args.raw_limit)
        return

    if args.days:
        _print_stats(args.days, model)
    else:
        for d in (1, 7, 30):
            _print_stats(d, model)
    print()


if __name__ == '__main__':
    main()
