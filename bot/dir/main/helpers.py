from texts.textsLoader import get_header
from dir._common import is_nav_button as _base_is_nav, render_blocks


def _is_nav_button(text):
    """main-flavored: also treats any `_`-prefixed text as nav (internal callback)."""
    if not text:
        return False
    if text.startswith('_'):
        return True
    return _base_is_nav(text)


def _t(key, **kwargs):
    return get_header('main', key, **kwargs)


def _qa(key, **kwargs):
    qa = get_header('main', 'quick_add')
    if isinstance(qa, dict):
        text = qa.get(key, key)
        if isinstance(text, str) and kwargs:
            try:
                text = text.format(**kwargs)
            except KeyError:
                pass
        return text
    return key


def _get_template(name):
    templates = get_header('main', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _render_template(name, **kwargs):
    return render_blocks(_get_template(name), **kwargs)


def _get_menu():
    menu = get_header('main', 'menu')
    if isinstance(menu, dict):
        return menu
    return {
        'epg': '۞ График выполнений',
        'tasks': '⌬ Все задачи',
        'routine': '✦ Рутина',
        'investments': '◬ Инвестиции',
        'game': '⚗ Алхимик',
        'quick_add': '⊞ Новая задача',
        'diary': '✎ Запись в дневник',
        'notifications': '♫ Уведомления',
        'settings': '⟁ Настройки'
    }
