from dirs import dirs
import copy

# Маппинг dir -> (ключ props для mode, словарь parent-mode)
_NAV_PARENTS = {
    dirs.routine: ('routine_mode', 'list', {
        'column_view': 'list',
        'add_column': 'list',
        'edit_column': 'column_view',
        'add': 'column_view',
        'edit_task': 'column_view',
        'edit_select': 'column_view',
        'select_rule': 'edit_task',
        'select_weekdays': 'select_rule',
        'select_interval': 'select_rule',
        'edit_priority': 'edit_task',
        'edit_labels': 'edit_task',
        'edit_labels_add': 'edit_labels',
        'edit_deadline': 'edit_task',
    }),
    dirs.main: ('main_mode', 'menu', {
        'inbox_detail': 'inbox',
        'inbox_deadline': 'inbox_detail',
        'inbox_priority': 'inbox_detail',
        'inbox_labels': 'inbox_detail',
        'inbox_move': 'inbox_detail',
        'inbox': 'menu',
        'quick_add': 'menu',
        'search': 'menu',
        'search_results': 'search',
    }),
    dirs.settings: ('settings_mode', 'main', {
        'storytale': 'main',
        'language': 'main',
        'imgpack': 'main',
        'table_width': 'main',
        'routine_settings': 'main',
        'header': 'main',
        'wake_time': 'main',
        'decoration': 'main',
        'export': 'main',
        'stats': 'main',
        'ai_usage': 'main',
    }),
    dirs.epg: ('epg_view', 'menu', {
        'month': 'menu',
        'year': 'menu',
    }),
    dirs.allTasks: ('tasks_mode', 'projects', {
        'boards': 'projects',
        'columns': 'boards',
        'board_task_detail': 'board_tasks',
        'board_task_priority': 'board_task_detail',
        'board_task_labels': 'board_task_detail',
        'board_task_deadline': 'board_task_detail',
        'board_task_recurring': 'board_task_detail',
        'board_task_help': 'board_task_detail',
        'board_task_move': 'board_task_detail',
        'show_all': 'nav',
        'showall_task_detail': 'show_all',
        'showall_task_priority': 'showall_task_detail',
        'showall_task_labels': 'showall_task_detail',
        'showall_task_detail_deadline': 'showall_task_detail',
        'showall_task_recurring': 'showall_task_detail',
        'showall_task_help': 'showall_task_detail',
        'view': 'columns',
        'task_detail': 'view',
        'task_detail_priority': 'task_detail',
        'task_detail_labels': 'task_detail',
        'task_detail_deadline': 'task_detail',
        'task_detail_recurring': 'task_detail',
        'task_detail_help': 'task_detail',
        'add': 'view',
        'add_project': 'nav',
        'add_board': 'nav',
        'add_column': 'board_tasks',
        'rename_project': 'nav',
        'rename_board': 'board_tasks',
        'rename_column': 'board_tasks',
        'select_column_to_rename': 'board_tasks',
        'select_column_to_add_task': 'board_tasks',
    }),
}

# Маппинг dir -> ключ props для сохранения parent_mode в popNav
_DIR_MODE_KEYS = {
    dirs.routine: 'routine_mode',
    dirs.allTasks: 'tasks_mode',
    dirs.settings: 'settings_mode',
    dirs.epg: 'epg_view',
    dirs.main: 'main_mode',
}


class BotState:

    def __init__(self):
        self.currDir = dirs.main
        self.currText = ''
        self.currBtns = None
        self.currReplay = ''
        self.currScreenKey = None
        self.buttonPull = []
        self.props = {}
        self.bot = None
        self.botLogic = None
        self.dirs = dirs
        self.lastKeyboardMessageId = None
        self.navHistory = []
        self.messageIds = []

    def setScreen(self, key):
        self.currScreenKey = key

    def _get_parent_mode(self):
        # Специальная логика для allTasks (навигация с побочными эффектами)
        if self.currDir == dirs.allTasks:
            return self._get_allTasks_parent()

        # Специальная логика для settings (sub_mode)
        if self.currDir == dirs.settings:
            sub_mode = self.props.get('routine_sub_mode', 'main')
            if self.props.get('settings_mode') == 'routine_settings' and sub_mode != 'main':
                self.props['routine_sub_mode'] = 'main'
                return '__NAV_HANDLED__'

        # Общая логика: словарь parents
        nav = _NAV_PARENTS.get(self.currDir)
        if nav:
            mode_key, default, parents = nav
            mode = self.props.get(mode_key, default)
            return parents.get(mode)

        return None

    def _get_allTasks_parent(self):
        mode = self.props.get('tasks_mode', 'projects')
        now = self.props.get('now_allTasks')

        if mode == 'board_tasks':
            self.props['tasks_mode'] = 'nav'
            self.props['now_allTasks'] = 'show_boards'
            return '__NAV_HANDLED__'

        # now-навигация с побочными эффектами
        _now_nav = {
            'c': ('p', 'nav'),
            'cols': ('c', 'nav'),
        }
        if now in ('b', 'p'):
            return None
        if now in _now_nav:
            target_now, target_mode = _now_nav[now]
            self.props['now_allTasks'] = target_now
            self.props['tasks_mode'] = target_mode
            return '__NAV_HANDLED__'

        # Стандартный словарь parents
        _, _, parents = _NAV_PARENTS[dirs.allTasks]
        return parents.get(mode)

    def pushNav(self):
        if not self.navHistory or self.navHistory[-1] != self.currDir:
            self.navHistory.append(self.currDir)

        if len(self.navHistory) > 10:
            self.navHistory = self.navHistory[-10:]

    def popNav(self):
        parent_mode = self._get_parent_mode()

        if parent_mode == '__NAV_HANDLED__':
            return self.currDir

        if parent_mode:
            mode_key = _DIR_MODE_KEYS.get(self.currDir)
            if mode_key:
                self.props[mode_key] = parent_mode
            return self.currDir

        if len(self.navHistory) > 1:
            self.navHistory.pop()
            prev_dir = self.navHistory[-1]
            self.props = {}
            return prev_dir

        self.props = {}
        self.navHistory = []
        return dirs.main