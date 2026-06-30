import json
import os
from db.connection import database_path, get_conn, log


# === ALCHEMIST GAME ===

# Load alchemy data from JSON
_alchemy_data = None

def _load_alchemy_data():
    global _alchemy_data
    if _alchemy_data is None:
        alchemy_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'alchemy.json')
        with open(alchemy_path, 'r', encoding='utf-8') as f:
            _alchemy_data = json.load(f)
        # Build recipes lookup: (sorted ingredients tuple) -> result
        _alchemy_data['_recipes_lookup'] = {}
        for result, ingredients in _alchemy_data.get('recipes', {}).items():
            key = tuple(sorted(ingredients))
            _alchemy_data['_recipes_lookup'][key] = result
    return _alchemy_data

def get_alchemy_data():
    return _load_alchemy_data()

# Base elements that spawn on map
BASE_ELEMENTS = get_alchemy_data()['base_elements']

# Element icons for display
def get_element_icon(element_id):
    data = get_alchemy_data()
    elem = data.get('elements', {}).get(element_id, {})
    return elem.get('icon', '?')

def get_element_price(element_id):
    data = get_alchemy_data()
    elem = data.get('elements', {}).get(element_id, {})
    return elem.get('price', 1)

# Build ELEMENT_ICONS dict for compatibility
ELEMENT_ICONS = {k: v.get('icon', '?') for k, v in get_alchemy_data().get('elements', {}).items()}
ELEMENT_PRICES = {k: v.get('price', 1) for k, v in get_alchemy_data().get('elements', {}).items()}

# Recipes lookup (built from JSON)
RECIPES = get_alchemy_data()['_recipes_lookup']

MAX_MOVES_PER_DAY = 99999  # Infinite for testing
MANA_COST_PER_CRAFT = 0    # Free crafting for testing


def create_game_tables():
    """Creates tables for the Alchemist game."""
    with get_conn() as conn:
        cursor = conn.cursor()

        # Player state
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_player (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                x INTEGER DEFAULT 0,
                y INTEGER DEFAULT 0,
                coins INTEGER DEFAULT 100,
                mana INTEGER DEFAULT 9999,
                max_mana INTEGER DEFAULT 9999,
                moves_today INTEGER DEFAULT 9999,
                last_move_date TEXT,
                last_mana_refresh TEXT
            )
        """)

        # Inventory
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_inventory (
                element_id TEXT PRIMARY KEY,
                quantity INTEGER DEFAULT 0
            )
        """)

        # Discovered map tiles (procedural, only store visited)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_map (
                x INTEGER,
                y INTEGER,
                element_id TEXT,
                quantity INTEGER DEFAULT 1,
                PRIMARY KEY (x, y)
            )
        """)

        # Migration: add quantity column if not exists
        cursor.execute("PRAGMA table_info(game_map)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'quantity' not in columns:
            cursor.execute("ALTER TABLE game_map ADD COLUMN quantity INTEGER DEFAULT 1")

        # Unlocked recipes
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_recipes (
                result_id TEXT PRIMARY KEY,
                unlocked INTEGER DEFAULT 0
            )
        """)

        # Initialize player if not exists
        cursor.execute("INSERT OR IGNORE INTO game_player (id) VALUES (1)")

        # Set infinite mana/moves for testing
        cursor.execute("""
            UPDATE game_player SET mana = 9999, max_mana = 9999, moves_today = 9999, coins = 100
            WHERE id = 1
        """)

        conn.commit()


create_game_tables()


def get_game_player():
    """Returns the player's game state."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT x, y, coins, mana, max_mana, moves_today, last_move_date, last_mana_refresh
            FROM game_player WHERE id = 1
        """)
        row = cursor.fetchone()
        if row:
            return {
                'x': row[0],
                'y': row[1],
                'coins': row[2],
                'mana': row[3],
                'max_mana': row[4],
                'moves_today': row[5],
                'last_move_date': row[6],
                'last_mana_refresh': row[7]
            }
        return None


def update_game_player(**kwargs):
    """Updates player state with given fields."""
    with get_conn() as conn:
        cursor = conn.cursor()

        fields = []
        values = []
        for key, value in kwargs.items():
            fields.append(f"{key} = ?")
            values.append(value)

        if fields:
            sql = f"UPDATE game_player SET {', '.join(fields)} WHERE id = 1"
            cursor.execute(sql, values)
            conn.commit()


def get_game_inventory():
    """Returns all items in player's inventory."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT element_id, quantity FROM game_inventory WHERE quantity > 0")
        rows = cursor.fetchall()
        return {row[0]: row[1] for row in rows}


def add_to_inventory(element_id, quantity=1):
    """Adds element to inventory."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO game_inventory (element_id, quantity) VALUES (?, ?)
            ON CONFLICT(element_id) DO UPDATE SET quantity = quantity + ?
        """, (element_id, quantity, quantity))
        conn.commit()


def remove_from_inventory(element_id, quantity=1):
    """Removes element from inventory. Returns True if successful."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT quantity FROM game_inventory WHERE element_id = ?", (element_id,))
        row = cursor.fetchone()
        if not row or row[0] < quantity:
            return False
        cursor.execute("""
            UPDATE game_inventory SET quantity = quantity - ? WHERE element_id = ?
        """, (quantity, element_id))
        conn.commit()
        return True


def get_inventory_count(element_id):
    """Returns quantity of element in inventory."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT quantity FROM game_inventory WHERE element_id = ?", (element_id,))
        row = cursor.fetchone()
        return row[0] if row else 0


def get_map_tile(x, y):
    """Returns (element_id, quantity) at map tile, or generates if not exists."""
    import random
    import math
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT element_id, quantity FROM game_map WHERE x = ? AND y = ?", (x, y))
        row = cursor.fetchone()

        if row is not None:
            # Tile exists in DB - return it (even if cleared, don't regenerate)
            log.debug(f"get_map_tile EXISTING ({x},{y}): element={row[0]}, qty={row[1]}")
            return (row[0], row[1]) if row[0] else None

        # Generate new tile using non-overlapping cluster algorithm
        log.debug(f"get_map_tile GENERATING NEW ({x},{y})")
        # Use seeded random based on coordinates for consistency
        seed = hash((x * 73856093, y * 19349663)) & 0xFFFFFFFF
        rng = random.Random(seed)

        # Small cluster size (3x3) with gaps between clusters
        cluster_scale = 3
        cluster_x = x // cluster_scale
        cluster_y = y // cluster_scale

        # Position within cluster (0, 1, 2)
        pos_in_cluster_x = x % cluster_scale
        pos_in_cluster_y = y % cluster_scale

        # Only center of cluster has elements (1,1 position) - creates gaps
        is_cluster_center = (pos_in_cluster_x == 1 and pos_in_cluster_y == 1)

        # Each cluster has unique element based on its coordinates
        cluster_seed = hash((cluster_x * 83492791, cluster_y * 47820613)) & 0xFFFFFFFF
        cluster_rng = random.Random(cluster_seed)

        # 50% of clusters have elements, only at center position
        if is_cluster_center and cluster_rng.random() < 0.5:
            spawnable = list(BASE_ELEMENTS)
            element = spawnable[cluster_rng.randint(0, len(spawnable) - 1)]

            # Quantity based on distance from center (0,0)
            distance = math.sqrt(x * x + y * y)
            base_qty = max(1, int(distance / 5))  # Further = more
            # Add randomness +-3
            quantity = max(1, min(50, base_qty + rng.randint(-3, 3)))
        else:
            element = None
            quantity = 0

        cursor.execute("""
            INSERT INTO game_map (x, y, element_id, quantity) VALUES (?, ?, ?, ?)
        """, (x, y, element, quantity))
        conn.commit()
        return (element, quantity) if element else None


def clear_map_tile(x, y, amount=1):
    """Removes amount from tile. Clears element if quantity reaches 0. Returns collected amount."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT element_id, quantity FROM game_map WHERE x = ? AND y = ?", (x, y))
        row = cursor.fetchone()
        log.debug(f"clear_map_tile ({x},{y}): row={row}")
        if not row or not row[1]:
            return 0

        current_qty = row[1]
        collected = min(amount, current_qty)
        new_qty = current_qty - collected

        log.debug(f"clear_map_tile ({x},{y}): current={current_qty}, collecting={collected}, new={new_qty}")

        if new_qty <= 0:
            cursor.execute("UPDATE game_map SET element_id = NULL, quantity = 0 WHERE x = ? AND y = ?", (x, y))
        else:
            cursor.execute("UPDATE game_map SET quantity = ? WHERE x = ? AND y = ?", (new_qty, x, y))

        conn.commit()
        return collected


def is_recipe_unlocked(result_id):
    """Checks if recipe is unlocked."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT unlocked FROM game_recipes WHERE result_id = ?", (result_id,))
        row = cursor.fetchone()
        return row[0] == 1 if row else False


def unlock_recipe(result_id):
    """Unlocks a recipe."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO game_recipes (result_id, unlocked) VALUES (?, 1)
            ON CONFLICT(result_id) DO UPDATE SET unlocked = 1
        """, (result_id,))
        conn.commit()


def get_unlocked_recipes():
    """Returns list of unlocked recipe result IDs."""
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT result_id FROM game_recipes WHERE unlocked = 1")
        rows = cursor.fetchall()
        return [row[0] for row in rows]


def cleanup_invalid_inventory():
    """
    Removes elements from inventory that player doesn't have recipes for.
    Keeps base elements and elements with unlocked recipes.
    Called on bot restart.
    """
    with get_conn() as conn:
        cursor = conn.cursor()

        # Get all elements in inventory
        cursor.execute("SELECT element_id, quantity FROM game_inventory WHERE quantity > 0")
        inventory_items = cursor.fetchall()

        # Get unlocked recipes
        cursor.execute("SELECT result_id FROM game_recipes WHERE unlocked = 1")
        unlocked = set(row[0] for row in cursor.fetchall())

        # Base elements are always valid
        valid_elements = set(BASE_ELEMENTS) | unlocked

        # Remove invalid elements
        removed = []
        for elem_id, qty in inventory_items:
            if elem_id not in valid_elements:
                cursor.execute("DELETE FROM game_inventory WHERE element_id = ?", (elem_id,))
                removed.append(f"{elem_id} x{qty}")

        conn.commit()

    if removed:
        log.info(f"[CLEANUP] Removed invalid elements from inventory: {', '.join(removed)}")

    return removed


def craft_elements(elem1, elem2, elem3=None):
    """
    Attempts to craft elements. Returns result element or None.
    Automatically sorts ingredients for recipe matching.
    """
    # Sort ingredients for consistent matching
    if elem3:
        ingredients = tuple(sorted([elem1, elem2, elem3]))
    else:
        ingredients = tuple(sorted([elem1, elem2]))

    return RECIPES.get(ingredients)


def get_craftable_recipes(inventory):
    """
    Returns list of recipes that can be crafted with current inventory.
    Each item: {'result': str, 'ingredients': [str, str], 'unlocked': bool}
    """
    craftable = []
    unlocked = set(get_unlocked_recipes())
    alchemy = get_alchemy_data()

    for result, ingredients in alchemy.get('recipes', {}).items():
        # Check if we have all ingredients
        can_craft = True
        ingredient_counts = {}
        for ing in ingredients:
            ingredient_counts[ing] = ingredient_counts.get(ing, 0) + 1

        for ing, needed in ingredient_counts.items():
            if inventory.get(ing, 0) < needed:
                can_craft = False
                break

        if can_craft:
            craftable.append({
                'result': result,
                'ingredients': ingredients,
                'unlocked': result in unlocked
            })

    # Sort: unlocked first, then by result name
    craftable.sort(key=lambda x: (not x['unlocked'], x['result']))
    return craftable


def quick_craft(result_id):
    """
    Crafts an element by result name (for unlocked recipes).
    Returns True if successful, False otherwise.
    """
    alchemy = get_alchemy_data()
    recipes = alchemy.get('recipes', {})

    if result_id not in recipes:
        return False

    ingredients = recipes[result_id]
    inventory = get_game_inventory()

    # Check ingredients
    ingredient_counts = {}
    for ing in ingredients:
        ingredient_counts[ing] = ingredient_counts.get(ing, 0) + 1

    for ing, needed in ingredient_counts.items():
        if inventory.get(ing, 0) < needed:
            return False

    # Consume ingredients
    for ing in ingredients:
        remove_from_inventory(ing)

    # Add result
    add_to_inventory(result_id)
    return True


def check_and_refresh_mana():
    """Checks if mana should be refreshed based on wake_time."""
    from datetime import datetime, date
    from db.settings import get_user_setting

    player = get_game_player()
    if not player:
        return False

    wake_time = get_user_setting('wake_time', '07:00')
    today_str = date.today().isoformat()

    # Already refreshed today
    if player['last_mana_refresh'] == today_str:
        return False

    # Check if current time is past wake_time
    try:
        wake_hour, wake_min = map(int, wake_time.split(':'))
        now = datetime.now()
        if now.hour > wake_hour or (now.hour == wake_hour and now.minute >= wake_min):
            update_game_player(
                mana=player['max_mana'],
                last_mana_refresh=today_str
            )
            return True
    except ValueError as e:
        log.warning(f"Invalid wake_time format '{wake_time}': {e}")

    return False


def check_and_reset_daily_moves():
    """Resets moves counter if it's a new day."""
    from datetime import date

    player = get_game_player()
    if not player:
        return

    today_str = date.today().isoformat()
    if player['last_move_date'] != today_str:
        update_game_player(moves_today=0, last_move_date=today_str)


def add_game_move():
    """Adds a move to player (called when task is completed). Max 5/day."""
    from datetime import date

    check_and_reset_daily_moves()
    player = get_game_player()

    if player and player['moves_today'] < MAX_MOVES_PER_DAY:
        update_game_player(moves_today=player['moves_today'] + 1)
        return True
    return False


def use_game_move():
    """Uses one move. Returns True if successful."""
    check_and_reset_daily_moves()
    player = get_game_player()

    if player and player['moves_today'] > 0:
        update_game_player(moves_today=player['moves_today'] - 1)
        return True
    return False


def get_available_moves():
    """Returns number of available moves today."""
    check_and_reset_daily_moves()
    player = get_game_player()
    return player['moves_today'] if player else 0


def get_quick_craft_options(element_id):
    """
    Returns list of recipes that can be quick-crafted using the given element.
    Only returns unlocked recipes where we have all ingredients.
    Each item: {'result': str, 'ingredients': [str, str]}
    """
    alchemy = get_alchemy_data()
    recipes = alchemy.get('recipes', {})
    inventory = get_game_inventory()
    unlocked = set(get_unlocked_recipes())

    options = []
    for result, ingredients in recipes.items():
        # Must be unlocked
        if result not in unlocked:
            continue
        # Must contain our selected element
        if element_id not in ingredients:
            continue
        # Check if we have all ingredients
        ingredient_counts = {}
        for ing in ingredients:
            ingredient_counts[ing] = ingredient_counts.get(ing, 0) + 1

        can_craft = True
        for ing, needed in ingredient_counts.items():
            if inventory.get(ing, 0) < needed:
                can_craft = False
                break

        if can_craft:
            options.append({
                'result': result,
                'ingredients': ingredients
            })

    return options


def get_recipes_for_element(element_id):
    """
    Returns all recipes that use the given element as ingredient.
    Each item: {'result': str, 'ingredients': [str, str], 'unlocked': bool, 'can_craft': bool}
    """
    alchemy = get_alchemy_data()
    recipes = alchemy.get('recipes', {})
    inventory = get_game_inventory()
    unlocked = set(get_unlocked_recipes())

    results = []
    for result, ingredients in recipes.items():
        if element_id not in ingredients:
            continue

        # Check if we have all ingredients
        ingredient_counts = {}
        for ing in ingredients:
            ingredient_counts[ing] = ingredient_counts.get(ing, 0) + 1

        can_craft = True
        for ing, needed in ingredient_counts.items():
            if inventory.get(ing, 0) < needed:
                can_craft = False
                break

        results.append({
            'result': result,
            'ingredients': ingredients,
            'unlocked': result in unlocked,
            'can_craft': can_craft
        })

    # Sort: can_craft first, then unlocked, then by name
    results.sort(key=lambda x: (not x['can_craft'], not x['unlocked'], x['result']))
    return results


def manual_craft(elem1, elem2):
    """
    Attempts to craft two elements together.
    Returns: {'success': bool, 'result': str or None, 'new_discovery': bool}
    """
    ingredients = tuple(sorted([elem1, elem2]))
    result = RECIPES.get(ingredients)

    if not result:
        return {'success': False, 'result': None, 'new_discovery': False}

    inventory = get_game_inventory()

    # Check ingredients
    ingredient_counts = {}
    for ing in [elem1, elem2]:
        ingredient_counts[ing] = ingredient_counts.get(ing, 0) + 1

    for ing, needed in ingredient_counts.items():
        if inventory.get(ing, 0) < needed:
            return {'success': False, 'result': result, 'new_discovery': False}

    # Check if this is a new discovery
    unlocked = set(get_unlocked_recipes())
    new_discovery = result not in unlocked

    # Consume ingredients
    remove_from_inventory(elem1)
    remove_from_inventory(elem2)

    # Add result
    add_to_inventory(result)

    # Unlock recipe if new
    if new_discovery:
        unlock_recipe(result)

    return {'success': True, 'result': result, 'new_discovery': new_discovery}
