from dir.settings.handlers import SETTINGS_HANDLERS


def settingsDir(state):
    curr_text = state.currText
    mode = state.props.get('settings_mode', 'main')

    handler = SETTINGS_HANDLERS.get(mode)
    if handler:
        return handler(state, curr_text)

    # Fallback: unknown mode → back to main
    state.props['settings_mode'] = 'main'
    state.currText = ''
    state.botLogic.tcd()
    return None
