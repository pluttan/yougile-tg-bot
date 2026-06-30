"""Search handlers: search input + search results."""

from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from dir.main.helpers import _is_nav_button
import db


def handle_search(state, curr_text):
    if curr_text and not _is_nav_button(curr_text):
        results = db.search_tasks(curr_text)
        if results:
            state.props['search_results'] = results
            state.props['search_query'] = curr_text
            state.props['main_mode'] = 'search_results'
            state.currText = ''
            state.botLogic.tcd()
            return None
        else:
            KeyboardUtils.genkeys(state, [], home=True, previous=True)
            return '\n'.join(FormatUtils.format([
                '🔍 Поиск',
                f'По запросу "{curr_text}" ничего не найдено.',
                'Введите другой запрос:'
            ]))

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    return '\n'.join(FormatUtils.format(['🔍 Поиск задач', 'Введите текст для поиска:']))


def handle_search_results(state, curr_text):
    results = state.props.get('search_results', [])
    query = state.props.get('search_query', '')

    for i, task in enumerate(results):
        mark = '✓' if task['completed'] else '○'
        btn = f"{mark} {task['title']}"
        if curr_text == btn:
            state.props['inbox_task_id'] = task['id']
            state.props['main_mode'] = 'inbox_detail'
            state.currText = ''
            state.botLogic.tcd()
            return None

    if curr_text == '🔄 Новый поиск':
        state.props['main_mode'] = 'search'
        state.currText = ''
        state.botLogic.tcd()
        return None

    priority_icons = {'A': '🔴', 'B': '🟠', 'C': '🟡', 'D': '⚪'}
    lines = [f'🔍 Результаты: "{query}"', f'Найдено: {len(results)}', '']
    keys = []
    for task in results[:10]:
        mark = '✓' if task['completed'] else '○'
        icon = priority_icons.get(task.get('priority', 'D'), '⚪')
        dl = f'  ◷ {task["deadline"]}' if task.get('deadline') else ''
        lines.append(f'{icon} {mark} {task["title"]}{dl}')
        keys.append(f'{mark} {task["title"]}')

    keys.append('🔄 Новый поиск')
    KeyboardUtils.genkeys(state, keys, home=True, previous=True)
    return '\n'.join(FormatUtils.format(lines))


SEARCH_HANDLERS = {
    'search': handle_search,
    'search_results': handle_search_results,
}
