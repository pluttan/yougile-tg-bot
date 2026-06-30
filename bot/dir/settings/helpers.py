from texts.textsLoader import get_header
from dir._common import is_nav_button as _is_nav_button, render_blocks  # noqa: F401 — re-exported


def _t(key, **kwargs):
    return get_header('settings', key, **kwargs)


def _get_template(name):
    templates = get_header('settings', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _render_template(name, **kwargs):
    return render_blocks(_get_template(name), **kwargs)
