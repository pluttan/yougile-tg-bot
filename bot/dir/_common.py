"""Shared utilities used across all dir-modules.

Put things here only when they're truly identical across ≥3 screens —
resist the temptation to add screen-specific helpers.
"""

from texts.textsLoader import get_header


_NAV_BUTTONS = {'← Назад', '⌂ Домой', '<- Назад', '^ Домой', '← Back', '⌂ Home'}


def is_nav_button(text) -> bool:
    """True if `text` matches Back / Home in any supported language.

    Checks localized buttons (via get_header('buttons', ...)) plus the
    known legacy Russian and English variants.
    """
    if not text:
        return False
    back = get_header('buttons', 'back') or '← Back'
    home = get_header('buttons', 'home') or '⌂ Home'
    return text == back or text == home or text in _NAV_BUTTONS


def render_blocks(template, **kwargs) -> list:
    """Format a template (list of strings) with **kwargs, line-by-line.

    Lines that don't format (missing key) are skipped, as are empty
    lines. Each kept block keeps its newlines.

    Args:
        template: list of format strings (each can contain its own newlines).
        **kwargs: values substituted into {placeholders}.

    Returns:
        list of non-empty, rendered block strings.
    """
    blocks = []
    for block in template:
        if not isinstance(block, str):
            continue
        try:
            lines = block.split('\n')
            rendered_lines = []
            for line in lines:
                rendered = line.format(**kwargs)
                if rendered.strip():
                    rendered_lines.append(rendered)
            if rendered_lines:
                blocks.append('\n'.join(rendered_lines))
        except KeyError:
            pass
    return blocks
