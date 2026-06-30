from texts.textsLoader import get_header
from dir._common import is_nav_button as _is_nav_button, render_blocks  # noqa: F401 — re-exported


def _t(key, **kwargs):
    return get_header('routine', key, **kwargs)


def _get_template(name):
    templates = get_header('routine', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _render_template(name, **kwargs):
    return render_blocks(_get_template(name), **kwargs)


def _get_rules():
    rules = get_header('routine', 'rules')
    if isinstance(rules, dict):
        return rules
    return {
        'daily': 'ежедневно',
        'weekly': 'еженедельно',
        'monthly': 'ежемесячно',
        'weekdays': 'по дням',
        'remove': 'убрать'
    }


def _get_weekdays():
    weekdays = get_header('routine', 'weekdays')
    if isinstance(weekdays, list) and len(weekdays) == 7:
        return weekdays
    return ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']


def _get_rule_label(rule_type):
    rules = _get_rules()
    return rules.get(rule_type, rule_type)


def format_rule_display(rule_type, rule_value=None):
    weekday_names = _get_weekdays()
    if rule_type == 'weekdays' and rule_value:
        days = [int(d) for d in rule_value.split(',')]
        day_names = [weekday_names[d] for d in days]
        return ', '.join(day_names)
    if rule_type == 'interval' and rule_value:
        try:
            days = int(rule_value)
            interval_text = _t('interval_days', days=days)
            if interval_text:
                return interval_text
            return f"каждые {days} дн."
        except ValueError:
            pass
    return _get_rule_label(rule_type)
