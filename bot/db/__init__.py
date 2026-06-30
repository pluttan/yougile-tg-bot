# db package - re-exports all public functions from submodules
# so that `import db` and `db.function_name()` continues to work

from db.connection import database_path, get_connection, get_conn, log, close_connection

# Tables, migrations, upsert functions
from db.tables import (
    create_tables, _update_record, upsert_project, upsert_board, upsert_column, upsert_task,
    download, checkupdate, getAllProjects, getAllBoards, getAllColumns, getAllTasks,
    migrate_task_deadline, migrate_task_priority_description,
)

# Messages
from db.messages import (
    create_messages_table, save_message_id, get_all_message_ids, clear_message_ids,
    migrate_pinned_message_table, create_pinned_message_table,
    get_pinned_message_info, get_pinned_message_id, set_pinned_message_id, clear_pinned_message_id,
)

# Routine
from db.routine import (
    ROUTINE_COLUMN_ID, SERVICE_COLUMN_ID, ROUTINE_BOARD_ID,
    MORNING_ROUTINE_COLUMN_NAME, EVENING_ROUTINE_COLUMN_NAME,
    create_routine_stats_table, save_routine_stats, get_routine_stats_for_dates,
    get_routine_tasks, get_last_routine_reset_date, set_last_routine_reset_date,
    create_routine_columns_table, get_routine_columns, add_routine_column,
    get_routine_column, update_routine_column_title, delete_routine_column,
    get_routine_tasks_by_column, get_routine_column_stats, get_default_routine_column,
    migrate_routine_tasks_to_columns,
    ensure_routine_columns,
    get_morning_routine_tasks, get_evening_routine_tasks,
    is_routine_time, toggle_routine_task,
)

# Cache
from db.cache import (
    create_file_cache_table, migrate_file_cache_md5,
    get_cached_file_id, cache_file_id, cleanup_file_cache,
)

# Reminders
from db.reminders import (
    get_today_tasks, create_pending_reminders_table,
    add_pending_reminder, get_pending_reminders, acknowledge_reminder,
    delete_reminder, get_reminder_by_message_id,
    get_tasks_with_time_deadline, is_reminder_sent_for_task,
)

# Labels
from db.labels import (
    create_labels_tables, get_all_labels, create_label, delete_label,
    get_task_labels, add_task_label, remove_task_label,
    update_task_priority, update_task_description, get_label_by_name,
)

# Tasks
from db.tasks import (
    create_project, create_board, create_column,
    rename_project, rename_board, rename_column,
    move_task_to_column, get_task_full, get_column_path, find_column_by_path,
    ensure_inbox_exists, get_default_inbox_column,
    get_inbox_tasks_count, get_inbox_tasks,
    get_overdue_tasks, search_tasks, export_tasks_json, get_productivity_stats,
)

# Recurring
from db.recurring import (
    create_recurring_rules_table, get_recurring_rule, set_recurring_rule,
    remove_recurring_rule, get_all_recurring_tasks, update_recurring_last_reset,
    check_and_reset_recurring_tasks,
)

# Invest
from db.invest import (
    create_invest_tables, INVEST_DEFAULT_SETTINGS,
    get_invest_setting, set_invest_setting,
    get_invest_debt, set_invest_debt,
    get_invest_last_update_date, set_invest_last_update_date,
    add_invest_history, get_invest_history,
    calculate_today_penalties, apply_daily_invest_update, pay_invest_debt,
)

# Settings
from db.settings import (
    migrate_user_settings, get_user_setting, set_user_setting, get_all_user_settings,
)

# Game (Alchemist)
from db.game import (
    get_alchemy_data, BASE_ELEMENTS, ELEMENT_ICONS, ELEMENT_PRICES, RECIPES,
    MAX_MOVES_PER_DAY, MANA_COST_PER_CRAFT,
    create_game_tables, get_game_player, update_game_player,
    get_game_inventory, add_to_inventory, remove_from_inventory, get_inventory_count,
    get_map_tile, clear_map_tile, is_recipe_unlocked, unlock_recipe, get_unlocked_recipes,
    cleanup_invalid_inventory, craft_elements, get_craftable_recipes, quick_craft,
    check_and_refresh_mana, check_and_reset_daily_moves, add_game_move, use_game_move,
    get_available_moves, get_quick_craft_options, get_recipes_for_element, manual_craft,
    get_element_icon, get_element_price,
)

