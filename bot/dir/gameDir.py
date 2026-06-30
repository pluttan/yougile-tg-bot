import os
import json
import requests
from config.keyboardUtils import KeyboardUtils
from config.formatUtils import FormatUtils
from config.messageUtils import MessageUtils
from config.logger import get_logger
from texts.textsLoader import get_storytale, get_header, get_background
from dir._common import is_nav_button as _is_nav_button  # noqa: F401 — re-exported
import db
import traceback

log = get_logger('gameDir')


def _t(key, **kwargs):
    """Gets text from game section."""
    val = get_header('game', key)
    if isinstance(val, str) and kwargs:
        try:
            return val.format(**kwargs)
        except KeyError:
            pass
    return val if val else key


def _ts(section, key, **kwargs):
    """Gets text from game subsection."""
    sec = get_header('game', section)
    if isinstance(sec, dict):
        val = sec.get(key, key)
        if isinstance(val, str) and kwargs:
            try:
                return val.format(**kwargs)
            except KeyError:
                pass
        return val
    return key


def _get_element_name(element_id):
    """Gets localized element name with icon."""
    if not element_id:
        return "?"
    elements = get_header('game', 'elements')
    if isinstance(elements, dict):
        return elements.get(element_id, element_id)
    icon = db.ELEMENT_ICONS.get(element_id, '')
    return f"{icon} {element_id}"


def _get_element_icon(element_id):
    """Gets element icon."""
    return db.ELEMENT_ICONS.get(element_id, '?')


def _get_menu():
    """Returns game menu items from localization."""
    menu = get_header('game', 'menu')
    if isinstance(menu, dict):
        return menu
    return {
        'map': '🗺 Map',
        'inventory': '🎒 Inventory',
        'craft': '⚗ Craft',
        'shop': '🏪 Shop',
        'stats': '📊 Stats'
    }


def get_map_screenshot(data, output_path='game_map.png'):
    """Generates game map screenshot via EPG service."""
    try:
        url = 'http://localhost:3001/screenshot-game-map'
        response = requests.post(url, json=data, timeout=60)
        response.raise_for_status()
        with open(output_path, 'wb') as f:
            f.write(response.content)
        return True
    except requests.exceptions.RequestException as e:
        log.error(f"Map screenshot error: {e}")
        return False


def get_visible_tiles(player_x, player_y, camera_x=0, camera_y=0, radius=8):
    """Gets tiles visible around camera position. Returns {key: {element, quantity}}."""
    tiles = {}
    center_x = player_x + camera_x
    center_y = player_y + camera_y
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            x = center_x + dx
            y = center_y + dy
            tile_data = db.get_map_tile(x, y)
            if tile_data:
                element, quantity = tile_data
                tiles[f"{x},{y}"] = {"element": element, "quantity": quantity}
    return tiles


def gameDir(state):
    try:
        return _gameDir_impl(state)
    except Exception as e:
        log.error(f"Game error: {e}")
        log.error(f"Traceback:")
        traceback.print_exc()
        log.error(f"=== END ERROR ===")
        raise


def _gameDir_impl(state):
    curr_text = state.currText
    mode = state.props.get('game_mode', 'menu')
    
    # Check daily resets
    db.check_and_refresh_mana()
    db.check_and_reset_daily_moves()
    
    player = db.get_game_player()
    
    # Initialize player if not exists
    if not player:
        db.create_game_tables()
        player = db.get_game_player()
        if not player:
            # Fallback default
            player = {
                'x': 0, 'y': 0, 'coins': 100,
                'mana': 9999, 'max_mana': 9999,
                'moves_today': 9999, 'last_move_date': None, 'last_mana_refresh': None
            }
    
    # === MAIN MENU - Shows map+craft directly ===
    if mode == 'menu':
        state.props['game_mode'] = 'map'
        state.props['craft_elem1'] = None
        state.props['craft_elem2'] = None
        state.props['craft_message'] = None
        state.currText = ''
        state.botLogic.tcd()
        return None
    
    # === STATS ===
    if mode == 'stats':
        KeyboardUtils.genkeys(state, [], home=True, previous=True)
        
        unlocked = len(db.get_unlocked_recipes()) + len(db.BASE_ELEMENTS)
        
        lines = [
            _ts('stats', 'title'),
            _ts('stats', 'position', x=player['x'], y=player['y']),
            _ts('stats', 'coins', coins=player['coins']),
            _ts('stats', 'mana', mana=player['mana'], max_mana=player['max_mana']),
            _ts('stats', 'moves', moves=db.get_available_moves(), max_moves=db.MAX_MOVES_PER_DAY),
            _ts('stats', 'discoveries', count=unlocked)
        ]
        
        state.setScreen('game_stats')
        return '\n'.join(FormatUtils.format(lines))
    
    # === MAP + CRAFT (unified main game screen) ===
    if mode == 'map':
        x, y = player['x'], player['y']
        control_mode = state.props.get('control_mode', 'hero')
        cam_x = state.props.get('camera_x', 0)
        cam_y = state.props.get('camera_y', 0)
        zoom_level = state.props.get('zoom_level', 1)
        
        # Craft state
        selected1 = state.props.get('craft_elem1')
        selected2 = state.props.get('craft_elem2')
        inventory = db.get_game_inventory()
        available = [(e, q) for e, q in inventory.items() if q >= 1]
        
        # Movement buttons
        move_up = '⬆'
        move_up_left = '↖'
        move_up_right = '↗'
        move_down_left = '↙'
        move_down_right = '↘'
        move_down = '⬇'
        
        # Control buttons
        mode_hero = '🚶'
        mode_camera = '📷'
        toggle_btn = mode_camera if control_mode == 'hero' else mode_hero
        zoom_in_btn = '+'
        zoom_out_btn = '-'
        shop_btn = '🏪'
        
        # Craft buttons
        craft_btn = '⚗️'
        recipes_btn = '📖'
        clear_btn = '✖'
        
        def move_player(new_x, new_y):
            tile_data = db.get_map_tile(new_x, new_y)
            if tile_data:
                element, quantity = tile_data
                collected = db.clear_map_tile(new_x, new_y, amount=quantity)
                if collected > 0:
                    db.add_to_inventory(element, collected)
            db.update_game_player(x=new_x, y=new_y)
            state.props['camera_x'] = 0
            state.props['camera_y'] = 0
        
        def scroll_camera(dx, dy):
            state.props['camera_x'] = cam_x + dx
            state.props['camera_y'] = cam_y + dy
        
        # === Handle craft actions ===
        if curr_text == craft_btn and selected1 and selected2:
            result = db.manual_craft(selected1, selected2)
            if result['success']:
                state.props['craft_elem1'] = None
                state.props['craft_elem2'] = None
                if result['new_discovery']:
                    state.props['craft_message'] = f"NEW! {_get_element_icon(result['result'])}"
                else:
                    state.props['craft_message'] = f"✓ {_get_element_icon(result['result'])}"
            else:
                state.props['craft_message'] = '✗'
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        if curr_text == clear_btn:
            state.props['craft_elem1'] = None
            state.props['craft_elem2'] = None
            state.props['craft_message'] = None
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        if curr_text == recipes_btn:
            state.props['game_mode'] = 'recipes'
            state.props['recipes_filter'] = selected1
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        # === Handle movement ===
        if control_mode == 'hero':
            if curr_text == move_up:
                move_player(x, y + 1)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_down:
                move_player(x, y - 1)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_up_left:
                new_y = y + 1 if x % 2 == 0 else y
                move_player(x - 1, new_y)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_up_right:
                new_y = y + 1 if x % 2 == 0 else y
                move_player(x + 1, new_y)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_down_left:
                new_y = y if x % 2 == 0 else y - 1
                move_player(x - 1, new_y)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_down_right:
                new_y = y if x % 2 == 0 else y - 1
                move_player(x + 1, new_y)
                state.currText = ''
                state.botLogic.tcd()
                return None
        else:
            if curr_text == move_up:
                scroll_camera(0, 2)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_down:
                scroll_camera(0, -2)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_up_left:
                scroll_camera(-2, 1)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_up_right:
                scroll_camera(2, 1)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_down_left:
                scroll_camera(-2, -1)
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == move_down_right:
                scroll_camera(2, -1)
                state.currText = ''
                state.botLogic.tcd()
                return None
        
        # Toggle control mode
        if curr_text == toggle_btn:
            state.props['control_mode'] = 'camera' if control_mode == 'hero' else 'hero'
            if control_mode == 'camera':
                state.props['camera_x'] = 0
                state.props['camera_y'] = 0
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        # Zoom controls
        if curr_text == zoom_in_btn:
            state.props['zoom_level'] = min(2, zoom_level + 1)
            state.currText = ''
            state.botLogic.tcd()
            return None
        elif curr_text == zoom_out_btn:
            state.props['zoom_level'] = max(0, zoom_level - 1)
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        # Shop navigation
        if curr_text == shop_btn:
            state.props['game_mode'] = 'shop'
            state.currText = ''
            state.botLogic.tcd()
            return None
        
        # === Handle element selection and quick craft ===
        if curr_text and not _is_nav_button(curr_text):
            # Quick craft (format: "⚡icon")
            if curr_text.startswith('⚡') and selected1:
                quick_opts = db.get_quick_craft_options(selected1)
                for opt in quick_opts:
                    if curr_text == f"⚡{_get_element_icon(opt['result'])}":
                        if db.quick_craft(opt['result']):
                            state.props['craft_message'] = f"✓ {_get_element_icon(opt['result'])}"
                            state.props['craft_elem1'] = None
                            state.props['craft_elem2'] = None
                        state.currText = ''
                        state.botLogic.tcd()
                        return None
            
            # Element selection (format: "icon qty" or "✓icon qty")
            for elem, qty in available:
                icon = _get_element_icon(elem)
                btn_normal = f"{icon}{qty}"
                btn_selected = f"✓{icon}{qty}"
                
                if curr_text in [btn_normal, btn_selected]:
                    if selected1 == elem:
                        state.props['craft_elem1'] = None
                    elif selected2 == elem:
                        state.props['craft_elem2'] = None
                    elif not selected1:
                        state.props['craft_elem1'] = elem
                    elif not selected2 and elem != selected1:
                        state.props['craft_elem2'] = elem
                    else:
                        state.props['craft_elem1'] = elem
                        state.props['craft_elem2'] = None
                    
                    state.props['craft_message'] = None
                    state.currText = ''
                    state.botLogic.tcd()
                    return None
        
        # Refresh selections
        selected1 = state.props.get('craft_elem1')
        selected2 = state.props.get('craft_elem2')
        
        # === Build keyboard ===
        keys = []
        
        # Row 1-2: Movement arrows
        keys.append([move_up_left, move_up, move_up_right])
        keys.append([move_down_left, move_down, move_down_right])
        
        # Row 3: Controls
        keys.append([toggle_btn, zoom_out_btn, zoom_in_btn, shop_btn])
        
        # Row 4+: Inventory (rows of 5)
        row = []
        for elem, qty in sorted(available, key=lambda x: x[0]):
            icon = _get_element_icon(elem)
            if elem == selected1 or elem == selected2:
                btn = f"✓{icon}{qty}"
            else:
                btn = f"{icon}{qty}"
            row.append(btn)
            if len(row) == 5:
                keys.append(row)
                row = []
        if row:
            keys.append(row)
        
        # Quick craft row (only when 1 element selected)
        if selected1 and not selected2:
            quick_opts = db.get_quick_craft_options(selected1)
            if quick_opts:
                quick_row = [f"⚡{_get_element_icon(opt['result'])}" for opt in quick_opts[:5]]
                keys.append(quick_row)
        
        # Action row (craft controls)
        action_row = []
        if selected1 or selected2:
            action_row.append(clear_btn)
        if selected1:
            action_row.append(recipes_btn)
        if selected1 and selected2:
            action_row.append(craft_btn)
        if action_row:
            keys.append(action_row)
        
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        
        # === Generate map image ===
        zoom_sizes = {0: 24, 1: 32, 2: 48}
        hex_size = zoom_sizes.get(zoom_level, 32)
        radius_by_zoom = {0: 12, 1: 10, 2: 8}
        tile_radius = radius_by_zoom.get(zoom_level, 10)
        tiles = get_visible_tiles(x, y, cam_x, cam_y, radius=tile_radius)
        
        # Build selected elements list for highlighting
        selected_elems = []
        if selected1:
            selected_elems.append(selected1)
        if selected2:
            selected_elems.append(selected2)
        
        map_data = {
            'playerX': x,
            'playerY': y,
            'cameraX': cam_x,
            'cameraY': cam_y,
            'hexSize': hex_size,
            'controlMode': control_mode,
            'tiles': tiles,
            'inventory': inventory,
            'selectedElements': selected_elems,
            'mana': player['mana'],
            'maxMana': player['max_mana'],
            'coins': player['coins'],
            'moves': db.get_available_moves(),
            'background': get_background('game_map')
        }
        
        output_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'game_map.png')
        success = get_map_screenshot(map_data, output_path)
        
        if success and os.path.exists(output_path):
            try:
                # Build caption with craft status
                msg = state.props.get('craft_message', '')
                if selected1 and selected2:
                    caption = f"{_get_element_icon(selected1)}+{_get_element_icon(selected2)}=? {msg}"
                elif selected1:
                    caption = f"{_get_element_icon(selected1)}+? {msg}"
                else:
                    mode_icon = "🚶" if control_mode == 'hero' else "📷"
                    caption = f"({x},{y}) {mode_icon} {msg}"
                
                MessageUtils.send_photo_message(state.bot, output_path, caption.strip(), state)
                return None
            except Exception as e:
                log.error(f"Map photo error: {e}")
        
        state.setScreen('game_map')
        return f"({x}, {y})"
    
    # === RECIPES (show what can be crafted with element) ===
    if mode == 'recipes':
        filter_elem = state.props.get('recipes_filter')
        
        if filter_elem:
            recipes = db.get_recipes_for_element(filter_elem)
        else:
            # Show all craftable recipes
            inventory = db.get_game_inventory()
            recipes = db.get_craftable_recipes(inventory)
        
        # Handle recipe click (for quick craft)
        if curr_text and not _is_nav_button(curr_text):
            for r in recipes:
                icon = _get_element_icon(r['result'])
                # Unlocked and craftable recipes
                if r.get('unlocked') and r.get('can_craft', True):
                    if curr_text == f"✓{icon}":
                        db.quick_craft(r['result'])
                        state.currText = ''
                        state.botLogic.tcd()
                        return None
                # Unknown recipes - show ingredients hint
                if curr_text == f"?{icon}" or curr_text == f"{icon}":
                    pass  # Just show, no action for locked
        
        # Build keyboard
        keys = []
        row = []
        for r in recipes:
            icon = _get_element_icon(r['result'])
            is_unlocked = r.get('unlocked', False)
            can_craft = r.get('can_craft', True)
            
            if is_unlocked and can_craft:
                btn = f"✓{icon}"
            elif is_unlocked:
                btn = f"{icon}"
            else:
                btn = f"?{icon}"
            
            row.append(btn)
            if len(row) == 4:
                keys.append(row)
                row = []
        if row:
            keys.append(row)
        
        KeyboardUtils.genkeys(state, keys, home=True, previous=True)
        
        # Build text
        lines = ['📖 Recipes']
        if filter_elem:
            lines.append(f"With: {_get_element_icon(filter_elem)}")
        
        # Show recipe details
        for r in recipes[:8]:
            icon = _get_element_icon(r['result'])
            ing_icons = ' + '.join([_get_element_icon(i) for i in r['ingredients']])
            is_unlocked = r.get('unlocked', False)
            
            if is_unlocked:
                lines.append(f"{ing_icons} = {icon}")
            else:
                lines.append(f"? + ? = {icon}")
        
        if len(recipes) > 8:
            lines.append(f"...+{len(recipes) - 8} more")
        
        state.setScreen('game_recipes')
        return '\n'.join(FormatUtils.format(lines))
    
    # === SHOP ===
    if mode == 'shop':
        sub_mode = state.props.get('shop_mode', 'main')
        
        if sub_mode == 'main':
            sell_btn = _ts('shop', 'sell')
            buy_btn = _ts('shop', 'buy')
            
            if curr_text == sell_btn:
                state.props['shop_mode'] = 'sell'
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == buy_btn:
                state.props['shop_mode'] = 'buy'
                state.currText = ''
                state.botLogic.tcd()
                return None
            
            keys = [sell_btn, buy_btn]
            KeyboardUtils.genkeys(state, keys, home=True, previous=True)
            
            lines = [
                _ts('shop', 'title'),
                f"Coins: {player['coins']}"
            ]
            
            state.setScreen('game_shop')
            return '\n'.join(FormatUtils.format(lines))
        
        elif sub_mode == 'sell':
            inventory = db.get_game_inventory()
            sellable = [(e, q) for e, q in inventory.items() if q > 0]
            
            if curr_text and not _is_nav_button(curr_text):
                for elem, qty in sellable:
                    if _get_element_name(elem) == curr_text:
                        price = db.ELEMENT_PRICES.get(elem, 1)
                        db.remove_from_inventory(elem)
                        new_coins = player['coins'] + price
                        db.update_game_player(coins=new_coins)
                        state.currText = ''
                        state.botLogic.tcd()
                        return None
            
            if not sellable:
                KeyboardUtils.genkeys(state, [], home=True, previous=True)
                return '\n'.join(FormatUtils.format([_ts('shop', 'title'), _ts('inventory', 'empty')]))
            
            keys = []
            for elem, qty in sellable:
                price = db.ELEMENT_PRICES.get(elem, 1)
                keys.append(_get_element_name(elem))
            KeyboardUtils.genkeys(state, keys, home=True, previous=True)
            
            lines = [_ts('shop', 'sell'), f"Coins: {player['coins']}"]
            for elem, qty in sellable:
                price = db.ELEMENT_PRICES.get(elem, 1)
                lines.append(f"{_get_element_name(elem)} x{qty} = {price} coins each")
            
            state.setScreen('game_shop_sell')
            return '\n'.join(FormatUtils.format(lines))
        
        elif sub_mode == 'buy':
            mana_upgrade_btn = _ts('shop', 'mana_upgrade')
            mana_refill_btn = _ts('shop', 'mana_refill')
            
            MANA_UPGRADE_COST = 50
            MANA_REFILL_COST = 20
            
            if curr_text == mana_upgrade_btn and player['coins'] >= MANA_UPGRADE_COST:
                db.update_game_player(
                    coins=player['coins'] - MANA_UPGRADE_COST,
                    max_mana=player['max_mana'] + 10
                )
                state.currText = ''
                state.botLogic.tcd()
                return None
            elif curr_text == mana_refill_btn and player['coins'] >= MANA_REFILL_COST:
                db.update_game_player(
                    coins=player['coins'] - MANA_REFILL_COST,
                    mana=player['max_mana']
                )
                state.currText = ''
                state.botLogic.tcd()
                return None
            
            keys = [
                f"{mana_upgrade_btn} ({MANA_UPGRADE_COST})",
                f"{mana_refill_btn} ({MANA_REFILL_COST})"
            ]
            KeyboardUtils.genkeys(state, keys, home=True, previous=True)
            
            lines = [
                _ts('shop', 'buy'),
                f"Coins: {player['coins']}",
                f"Mana: {player['mana']}/{player['max_mana']}"
            ]
            
            state.setScreen('game_shop_buy')
            return '\n'.join(FormatUtils.format(lines))
    
    return None
