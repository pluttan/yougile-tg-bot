"""Quick-add mode: full-text parse into task with macros."""

from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from config.macroParser import MacroParser
from dir.taskUtils import add_task, update_task_deadline
from dir.main.helpers import _is_nav_button, _qa, _render_template
import db


def handle_quick_add(state, curr_text):
    if curr_text and not _is_nav_button(curr_text):
        parsed = MacroParser.parse(curr_text)

        column_id = None
        if parsed['path']:
            column_id = db.find_column_by_path(parsed['path'])
        if not column_id:
            column_id = db.get_default_inbox_column()
        if not column_id:
            state.props['main_mode'] = 'menu'
            state.currText = ''
            state.botLogic.tcd()
            return None

        title = parsed['title'] or _qa('default_title')
        task_id = add_task(title, column_id)

        if parsed['priority']:
            db.update_task_priority(task_id, parsed['priority'])
        if parsed['deadline']:
            update_task_deadline(task_id, parsed['deadline'])
        if parsed['description']:
            db.update_task_description(task_id, parsed['description'])
        for label_name in parsed['labels']:
            label = db.get_label_by_name(label_name)
            if not label:
                label_id = db.create_label(label_name)
            else:
                label_id = label['id']
            db.add_task_label(task_id, label_id)

        state.props['inbox_task_id'] = task_id
        state.props['main_mode'] = 'inbox_detail'
        state.currText = ''
        state.botLogic.tcd()
        return None

    KeyboardUtils.genkeys(state, [], home=True, previous=True)
    example_path = 'проект/доска/колонка'
    blocks = _render_template('quick_add',
        title=_qa('title'),
        intro=_qa('intro'),
        priority=_qa('priority'),
        deadline=_qa('deadline'),
        label=_qa('label'),
        path=_qa('path', path=example_path),
        default_path=''
    )
    return '\n'.join(FormatUtils.format(blocks))
