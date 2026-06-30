import json
import os
import logging

log = logging.getLogger('textsLoader')

_texts_dir = os.path.dirname(os.path.abspath(__file__))
_storytale_cache = {}
_headers_cache = {}
_imgpack_cache = {}

_current_storytale = 'gnome'
_current_headers = 'ru'
_current_imgpack = 'default'

# Маппинг языка на storytale (для автопереключения)
_lang_storytale_map = {
    'ru': 'gnome',
    'en': 'gnome_en'
}


def _load_settings_from_db():
    """Загружает настройки из БД при старте."""
    global _current_storytale, _current_headers, _current_imgpack, _current_decoration
    global _current_header_font, _current_header_text
    
    try:
        import db
        settings = db.get_all_user_settings()
        
        if 'storytale' in settings:
            _current_storytale = settings['storytale']
        if 'headers' in settings:
            _current_headers = settings['headers']
        if 'imgpack' in settings:
            _current_imgpack = settings['imgpack']
        if 'decoration' in settings:
            _current_decoration = settings['decoration']
        if 'header_font' in settings:
            _current_header_font = settings['header_font']
        if 'header_text' in settings:
            _current_header_text = settings['header_text']
        if 'table_width' in settings:
            from config.formatUtils import set_table_width as _set_width
            try:
                _set_width(int(settings['table_width']))
            except:
                pass
    except Exception as e:
        log.error(f"Error loading settings from DB: {e}")


def _load_json(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        log.error(f"Error loading {filepath}: {e}")
        return {}


def get_storytale(key, subkey=None):
    global _storytale_cache, _current_storytale
    
    if _current_storytale not in _storytale_cache:
        filepath = os.path.join(_texts_dir, 'storytale', f'{_current_storytale}.json')
        _storytale_cache[_current_storytale] = _load_json(filepath)
    
    data = _storytale_cache.get(_current_storytale, {})
    section = data.get(key, {})
    
    if subkey:
        result = section.get(subkey, [])
    else:
        result = section
    
    if isinstance(result, list):
        return result
    return []


def get_header(key, subkey=None, **kwargs):
    global _headers_cache, _current_headers
    
    if _current_headers not in _headers_cache:
        filepath = os.path.join(_texts_dir, 'headers', f'{_current_headers}.json')
        _headers_cache[_current_headers] = _load_json(filepath)
    
    data = _headers_cache.get(_current_headers, {})
    
    if subkey:
        section = data.get(key, {})
        result = section.get(subkey, key)
    else:
        result = data.get(key, key)
    
    if isinstance(result, str) and kwargs:
        try:
            result = result.format(**kwargs)
        except KeyError:
            pass
    
    return result


def get_menu_buttons():
    return get_header('main', 'menu')


def set_storytale(name):
    global _current_storytale
    _current_storytale = name
    try:
        import db
        db.set_user_setting('storytale', name)
    except Exception:
        pass


def set_headers(name):
    global _current_headers, _current_storytale
    _current_headers = name
    try:
        import db
        db.set_user_setting('headers', name)
    except Exception:
        pass
    
    # Автопереключение storytale при смене языка
    if name in _lang_storytale_map:
        new_storytale = _lang_storytale_map[name]
        # Проверяем, существует ли файл storytale
        storytale_path = os.path.join(_texts_dir, 'storytale', f'{new_storytale}.json')
        if os.path.exists(storytale_path):
            set_storytale(new_storytale)


def get_current_storytale():
    # Возвращаем имя без языкового суффикса для отображения
    name = _current_storytale
    for suffix in ['_en', '_ru', '_de', '_fr', '_es']:
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def get_current_headers():
    return _current_headers


def list_storytales():
    storytale_dir = os.path.join(_texts_dir, 'storytale')
    files = []
    try:
        for f in os.listdir(storytale_dir):
            if f.endswith('.json'):
                name = f[:-5]
                # Скрываем языковые варианты (_en, _ru и т.д.)
                if not any(name.endswith(suffix) for suffix in ['_en', '_ru', '_de', '_fr', '_es']):
                    files.append(name)
    except Exception:
        pass
    return files


def list_headers():
    headers_dir = os.path.join(_texts_dir, 'headers')
    files = []
    try:
        for f in os.listdir(headers_dir):
            if f.endswith('.json'):
                files.append(f[:-5])
    except Exception:
        pass
    return files


def clear_cache():
    global _storytale_cache, _headers_cache, _imgpack_cache
    _storytale_cache = {}
    _headers_cache = {}
    _imgpack_cache = {}


def get_background(screen_key):
    global _imgpack_cache, _current_imgpack
    
    if _current_imgpack not in _imgpack_cache:
        manifest_path = os.path.join(_texts_dir, 'img', _current_imgpack, 'manifest.json')
        _imgpack_cache[_current_imgpack] = _load_json(manifest_path)
    
    manifest = _imgpack_cache.get(_current_imgpack, {})
    filename = manifest.get(screen_key)
    
    if not filename:
        return None
    
    pack_dir = os.path.join(_texts_dir, 'img', _current_imgpack)
    
    for ext in ['.png', '.jpg', '.jpeg', '.webp']:
        filepath = os.path.join(pack_dir, filename + ext)
        if os.path.exists(filepath):
            return filepath
    
    return None


def set_imgpack(name):
    global _current_imgpack
    _current_imgpack = name
    try:
        import db
        db.set_user_setting('imgpack', name)
    except Exception:
        pass


def get_current_imgpack():
    return _current_imgpack


def list_imgpacks():
    img_dir = os.path.join(_texts_dir, 'img')
    packs = []
    try:
        for d in os.listdir(img_dir):
            pack_path = os.path.join(img_dir, d)
            if os.path.isdir(pack_path):
                manifest = os.path.join(pack_path, 'manifest.json')
                if os.path.exists(manifest):
                    packs.append(d)
    except Exception:
        pass
    return packs


def get_table_width():
    from config.formatUtils import get_table_width as _get_width
    return _get_width()


def set_table_width(width):
    from config.formatUtils import set_table_width as _set_width
    _set_width(width)
    try:
        import db
        db.set_user_setting('table_width', str(width))
    except Exception:
        pass


_decorations_cache = None
_current_decoration = 'stars'


def _load_decorations():
    global _decorations_cache
    if _decorations_cache is None:
        filepath = os.path.join(_texts_dir, 'decorations.json')
        data = _load_json(filepath)
        _decorations_cache = data.get('sparkles', {})
    return _decorations_cache


def get_decoration():
    decorations = _load_decorations()
    return decorations.get(_current_decoration, '')


def set_decoration(name):
    global _current_decoration
    _current_decoration = name
    try:
        import db
        db.set_user_setting('decoration', name)
    except Exception:
        pass


def get_current_decoration():
    return _current_decoration


def list_decorations():
    decorations = _load_decorations()
    return list(decorations.keys())


def get_decoration_art(name):
    decorations = _load_decorations()
    return decorations.get(name, '')


_header_fonts_cache = None
_current_header_font = 'gothic'
_current_header_text = 'routine bot'


def _load_header_fonts():
    global _header_fonts_cache
    if _header_fonts_cache is None:
        filepath = os.path.join(_texts_dir, 'header_fonts.json')
        _header_fonts_cache = _load_json(filepath)
    return _header_fonts_cache


def _apply_font(text, font_name):
    data = _load_header_fonts()
    fonts = data.get('fonts', {})
    font_data = fonts.get(font_name, {})
    char_map = font_data.get('map', {})
    
    if not char_map:
        return text
    
    result = ''
    for c in text.lower():
        result += char_map.get(c, c)
    return result


def get_header_text():
    return _apply_font(_current_header_text, _current_header_font)


def get_font_name_styled(font_name):
    return _apply_font(font_name.replace('_', ' '), font_name)


def set_header_font(font_name):
    global _current_header_font
    _current_header_font = font_name
    try:
        import db
        db.set_user_setting('header_font', font_name)
    except Exception:
        pass


def set_header_text_content(text):
    global _current_header_text
    _current_header_text = text
    try:
        import db
        db.set_user_setting('header_text', text)
    except Exception:
        pass


def get_current_header_font():
    return _current_header_font


def get_current_header_text_content():
    return _current_header_text


def list_header_fonts():
    data = _load_header_fonts()
    fonts = data.get('fonts', {})
    return list(fonts.keys())


# Загружаем настройки из БД при импорте модуля
_load_settings_from_db()
