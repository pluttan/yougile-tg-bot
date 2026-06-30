from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from texts.textsLoader import get_header
from dir._common import is_nav_button as _is_nav_button  # noqa: F401 — re-exported
import db


def _t(key, **kwargs):
    """Получает текст из секции invest."""
    return get_header('invest', key, **kwargs)


def _btn(key, **kwargs):
    """Получает текст кнопки из секции invest.buttons."""
    buttons = get_header('invest', 'buttons')
    if isinstance(buttons, dict):
        text = buttons.get(key, key)
        if isinstance(text, str) and kwargs:
            try:
                text = text.format(**kwargs)
            except KeyError:
                pass
        return text
    return key


def _get_template(name):
    """Получает шаблон-массив из секции invest.templates."""
    templates = get_header('invest', 'templates')
    if isinstance(templates, dict):
        return templates.get(name, [])
    return []


def _render_template(name, **kwargs):
    """Рендерит шаблон с подстановкой значений. Каждый элемент массива - блок таблицы."""
    template = _get_template(name)
    blocks = []
    for block in template:
        if isinstance(block, str):
            try:
                # Разбиваем блок на строки и фильтруем пустые placeholder-ы
                lines = block.split('\n')
                rendered_lines = []
                for line in lines:
                    rendered = line.format(**kwargs)
                    # Пропускаем строки которые стали пустыми после подстановки
                    if rendered.strip():
                        rendered_lines.append(rendered)
                if rendered_lines:
                    blocks.append('\n'.join(rendered_lines))
            except KeyError:
                pass
    return blocks


def investDir(state):
    curr_text = state.currText
    mode = state.props.get('invest_mode', 'main')
    
    # Применяем ежедневное обновление при входе
    db.apply_daily_invest_update()
    
    # === Режим настройки штрафа за рутину ===
    if mode == 'set_routine_penalty':
        if curr_text and not _is_nav_button(curr_text):
            try:
                value = float(curr_text)
                if value >= 0:
                    db.set_invest_setting('routine_penalty', value)
            except ValueError:
                pass
            state.props['invest_mode'] = 'settings'
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        current = db.get_invest_setting('routine_penalty')
        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        
        blocks = _render_template('set_penalty',
            title=_t('routine_penalty_title'),
            current_value=_t('current_value', value=current),
            enter_text=_t('enter_routine_penalty')
        )
        return '\n'.join(FormatUtils.format(blocks))
    
    # === Режим настройки штрафа за запланированные ===
    if mode == 'set_planned_penalty':
        if curr_text and not _is_nav_button(curr_text):
            try:
                value = float(curr_text)
                if value >= 0:
                    db.set_invest_setting('planned_penalty', value)
            except ValueError:
                pass
            state.props['invest_mode'] = 'settings'
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        current = db.get_invest_setting('planned_penalty')
        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        
        blocks = _render_template('set_penalty',
            title=_t('planned_penalty_title'),
            current_value=_t('current_value', value=current),
            enter_text=_t('enter_planned_penalty')
        )
        return '\n'.join(FormatUtils.format(blocks))
    
    # === Режим погашения долга ===
    if mode == 'pay_debt':
        if curr_text and not _is_nav_button(curr_text):
            try:
                value = float(curr_text)
                if value > 0:
                    db.pay_invest_debt(value, _t('pay_reason'))
            except ValueError:
                pass
            state.props['invest_mode'] = 'main'
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        debt = db.get_invest_debt()
        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        
        blocks = _render_template('pay_debt',
            title=_t('pay_debt_title'),
            current_debt=_t('current_debt', amount=f'{debt:.0f}'),
            enter_text=_t('enter_pay_amount')
        )
        return '\n'.join(FormatUtils.format(blocks))
    
    # === Режим настроек ===
    if mode == 'settings':
        routine_penalty = db.get_invest_setting('routine_penalty')
        planned_penalty = db.get_invest_setting('planned_penalty')
        
        keys = [
            _btn('routine_penalty', value=routine_penalty),
            _btn('planned_penalty', value=planned_penalty)
        ]
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        
        if curr_text == keys[0]:
            state.props['invest_mode'] = 'set_routine_penalty'
            state.currText = ''
            state.botLogic.tcd()
            return None
        elif curr_text == keys[1]:
            state.props['invest_mode'] = 'set_planned_penalty'
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        blocks = _render_template('settings',
            title=_t('settings_title'),
            select_text=_t('settings_select')
        )
        return '\n'.join(FormatUtils.format(blocks))
    
    # === Режим истории ===
    if mode == 'history':
        history = db.get_invest_history(20)
        
        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        
        if not history:
            entries_text = _t('history_empty')
        else:
            entry_lines = []
            entry_template = _get_template('history_entry')
            for h in history:
                sign = '+' if h['amount'] >= 0 else ''
                for block in entry_template:
                    try:
                        rendered = block.format(
                            date=h['date'],
                            sign=sign,
                            amount=f"{h['amount']:.0f}",
                            reason=h['reason'],
                            debt_label=_t('debt_label'),
                            balance=f"{h['balance_after']:.0f}"
                        )
                        entry_lines.append(rendered)
                    except KeyError:
                        pass
                entry_lines.append('')
            entries_text = '\n'.join(entry_lines)
        
        blocks = _render_template('history',
            title=_t('history_title'),
            entries=entries_text
        )
        return '\n'.join(FormatUtils.format(blocks))
    
    # === Главный экран инвестиций ===
    debt = db.get_invest_debt()
    penalties = db.calculate_today_penalties()
    
    keys = [
        _btn('pay_debt'),
        _btn('history'),
        _btn('settings')
    ]
    KeyboardUtils.genkeys(state, keys, home=True, previous=False)
    
    if curr_text == keys[0]:
        state.props['invest_mode'] = 'pay_debt'
        state.currText = ''
        state.botLogic.tcd()
        return None
    elif curr_text == keys[1]:
        state.props['invest_mode'] = 'history'
        state.currText = ''
        state.botLogic.tcd()
        return None
    elif curr_text == keys[2]:
        state.props['invest_mode'] = 'settings'
        state.currText = ''
        state.botLogic.tcd()
        return None
    
    # Подготовка данных для шаблона
    debt_str = f'{debt:.0f}'
    debt_status = _t('debt_clear') if debt == 0 else _t('current_debt', amount=debt_str)
    
    # Рутина
    if penalties['routine_count'] > 0:
        routine_total_str = f"{penalties['routine_total']:.0f}"
        routine_pen_str = f"{penalties['routine_penalty']:.0f}"
        routine_status = _t('routine_not_done', count=penalties['routine_count'])
        routine_penalty_line = f"  {_t('penalty', amount=routine_total_str)}"
        routine_per_task_line = f"  ({_t('penalty_per_task', amount=routine_pen_str)})"
    else:
        routine_status = _t('routine_done')
        routine_penalty_line = ''
        routine_per_task_line = ''
    
    # План
    if penalties['planned_count'] > 0:
        planned_total_str = f"{penalties['planned_total']:.0f}"
        planned_pen_str = f"{penalties['planned_penalty']:.0f}"
        planned_status = _t('planned_not_done', count=penalties['planned_count'])
        planned_penalty_line = f"  {_t('penalty', amount=planned_total_str)}"
        planned_per_task_line = f"  ({_t('penalty_per_task', amount=planned_pen_str)})"
    else:
        planned_status = _t('planned_done')
        planned_penalty_line = ''
        planned_per_task_line = ''
    
    # Итого
    total = penalties['total_penalties']
    if total > 0:
        total_str = f'{total:.0f}'
        expected_str = f'{debt + total:.0f}'
        total_line = _t('debt_growth', amount=total_str)
        expected_line = _t('expected_debt', amount=expected_str)
    else:
        total_line = _t('no_penalties_today')
        expected_line = _t('debt_stays', amount=debt_str)
    
    blocks = _render_template('main',
        title=_t('title'),
        debt_status=debt_status,
        today_calc=_t('today_calc'),
        routine_status=routine_status,
        routine_penalty_line=routine_penalty_line,
        routine_per_task_line=routine_per_task_line,
        planned_status=planned_status,
        planned_penalty_line=planned_penalty_line,
        planned_per_task_line=planned_per_task_line,
        total_line=total_line,
        expected_line=expected_line
    )
    
    state.setScreen('invest')
    return '\n'.join(FormatUtils.format(blocks))
