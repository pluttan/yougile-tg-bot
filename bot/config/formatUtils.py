import re

try:
    from wcwidth import wcswidth as _wcswidth
except ImportError:
    _wcswidth = None


def visual_len(text: str) -> int:
    """Visual width of a string in monospace cells.

    Emoji and other wide chars occupy 2 cells while len() returns 1.
    Falls back to len() if wcwidth is unavailable or returns -1 (unknown char).
    """
    if not text:
        return 0
    if _wcswidth is not None:
        w = _wcswidth(text)
        if w >= 0:
            return w
    return len(text)


# Telegram monospace рендерит emoji слегка шире чем 2 cells (2.1-2.5 в разных
# билдах). wcswidth даёт ровно 2, поэтому grid-padding считается корректно
# "по сетке", но визуально правая рамка уходит вправо. Компенсация:
# после каждого emoji вставляем HAIR SPACE (U+200A). Он тонкий в monospace,
# но занимает немного горизонтальной ширины и двигает рамку обратно.
_EMOJI_RANGES = (
    (0x1F300, 0x1FFFF),   # pictographs / emoticons / symbols & pict extended
    (0x2600, 0x27BF),     # misc symbols + dingbats (🦊 в 0x1F98A)
)
_HAIR_SPACE = ' '


def _is_emoji_cp(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in _EMOJI_RANGES)


def pad_emojis(text: str) -> str:
    """Insert HAIR SPACE after each emoji codepoint for telegram monospace."""
    if not text:
        return text
    out = []
    for ch in text:
        out.append(ch)
        if _is_emoji_cp(ord(ch)):
            out.append(_HAIR_SPACE)
    return ''.join(out)


_table_width = 30

MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 2000
MAX_LABEL_LENGTH = 50


def sanitize_input(text, max_length=MAX_TITLE_LENGTH):
    """Очищает пользовательский ввод: strip, ограничение длины."""
    if not text:
        return ''
    text = text.strip()
    if len(text) > max_length:
        text = text[:max_length]
    return text


def validate_name(name, max_length=MAX_TITLE_LENGTH):
    """Проверяет и очищает название (проект/доска/колонка/лейбл).
    Возвращает (cleaned_name, error_message). error_message=None если всё ок.
    """
    if not name:
        return None, 'Название не может быть пустым'
    name = name.strip()
    if not name:
        return None, 'Название не может быть пустым'
    if '~' in name:
        return None, 'Символ ~ зарезервирован'
    if len(name) > max_length:
        name = name[:max_length]
    return name, None


def get_table_width():
    return _table_width


def set_table_width(width):
    global _table_width
    _table_width = max(20, min(50, width))


class FormatUtils:

    @staticmethod
    def format(text_lines, width=None):
        if width is None:
            width = _table_width
        formatted_lines = []

        if not text_lines:
            return formatted_lines

        # Filter out None values
        text_lines = [t if t is not None else '' for t in text_lines]

        formatted_lines.append("╔" + "═" * width + "╗")
        first_line = True

        for text in text_lines:
            if text is None:
                text = ''
            if not isinstance(text, str):
                text = str(text)

            if first_line:
                # Берём только первую строку для заголовка
                header_text = text.split('\n')[0] if '\n' in text else text
                # Компенсируем "жирные" эмодзи в telegram monospace
                header_text = pad_emojis(header_text)
                ln = visual_len(header_text)
                # Обрезаем если слишком длинный (по visual width)
                while ln > width - 2 and header_text:
                    header_text = header_text[:-1]
                    ln = visual_len(header_text)
                header_upper = header_text.upper()
                ln_upper = visual_len(header_upper)  # upper может слегка изменить ширину
                line = "║" + " " * ((width - ln_upper) // 2 + (width - ln_upper) %
                                    2) + header_upper + " " * ((width - ln_upper) // 2) + "║"
                formatted_lines.append(line)
                formatted_lines.append("╠" + "═" * width + "╣")
                first_line = False
                continue

            sub_texts = text.split('\n')

            for sub_text in sub_texts:
                parts = re.split(r"(\s+)", sub_text)

                line = "║ "
                current_line_length = visual_len(line)

                for i, part in enumerate(parts):
                    part_vlen = visual_len(part)
                    if part.strip() == "":
                        if current_line_length + part_vlen <= width + 1:
                            line += part
                            current_line_length += part_vlen
                        else:
                            line += " " * (width + 1 - current_line_length) + "║"
                            formatted_lines.append(line)
                            line = "║ " + part if (part and part[0] != ' ') else "║" + part
                            current_line_length = visual_len(line)
                    else:
                        if current_line_length + part_vlen <= width:
                            line += part
                            current_line_length += part_vlen
                            if i < len(parts) - 1 and parts[i + 1].strip() != "":
                                line += " "
                                current_line_length += 1
                        else:
                            line += " " * (width + 1 - current_line_length) + "║"
                            formatted_lines.append(line)
                            line = "║ " + part
                            current_line_length = visual_len(line)
                            if i < len(parts) - 1 and parts[i + 1].strip() != "":
                                current_line_length += 1

                if sub_text.strip():
                    line += " " * (width + 1 - current_line_length) + "║"
                    formatted_lines.append(line)
                else:
                    # Пустая строка — добавляем пустую строку как разделитель
                    formatted_lines.append("║" + " " * width + "║")

        formatted_lines[0] = '<code>' + formatted_lines[0]
        formatted_lines.append("╚" + "═" * width + "╝</code>")
        return formatted_lines

    @staticmethod
    def formatTask(task, numberTask=0, width=28):
        formatted_lines = []

        if not task:
            return formatted_lines

        words = task.split()
        line = f"[{str(numberTask)}] "
        lenline = len(line)  # Длина префикса с номером
        current_line_length = len(line)

        for word in words:
            if current_line_length + len(word) + 1 <= width + 1:
                line += word + " "
                current_line_length += len(word) + 1
            else:
                # Заполняем пробелами до конца строки
                line += " " * (width + 1 - current_line_length)
                # Добавляем строку без trailing spaces
                formatted_lines.append(line.rstrip())
                line = " " * lenline + word + " "  # Создаем новую строку с отступом
                current_line_length = lenline + len(word) + 1

        if line.strip():  # Добавляем последнюю строку, если она не пустая (убрали лишние пробелы)
            formatted_lines.append(line.rstrip())

        formatted_lines[-1] += '\n'

        return formatted_lines

    @staticmethod
    def transform(text):
        mapping = {
            'а': 'ⲁ', 'б': 'ⳝ', 'в': 'ⲃ', 'г': 'ⲅ', 'д': 'ⲇ', 'е': 'ⲉ', 'ё': 'ⲉ', 'ж': 'ⲿ', 'з': 'ⳅ',
            'и': 'υ', 'й': 'ύ', 'к': 'ⲕ', 'л': 'ⲗ', 'м': 'ⲙ', 'н': 'ⲏ', 'о': 'ⲟ', 'п': 'ⲡ', 'р': 'ⲣ',
            'с': 'ⲥ', 'т': 'ⲧ', 'у': 'ⲩ', 'ф': 'ⲫ', 'х': 'ⲭ', 'ц': 'ц', 'ч': 'ⳡ', 'ш': 'ⲱ', 'щ': 'պ',
            'ъ': 'ъ', 'ы': 'ы', 'ь': 'ь', 'э': 'э', 'ю': 'ю', 'я': 'я',
            'А': 'ⲁ', 'Б': 'ⳝ', 'В': 'ⲃ', 'Г': 'ⲅ', 'Д': 'ⲇ', 'Е': 'ⲉ', 'Ё': 'ⲉ', 'Ж': 'ⲿ', 'З': 'ⳅ',
            'И': 'υ', 'Й': 'ύ', 'К': 'ⲕ', 'Л': 'ⲗ', 'М': 'ⲙ', 'Н': 'ⲏ', 'О': 'ⲟ', 'П': 'ⲡ', 'Р': 'ⲣ',
            'С': 'ⲥ', 'Т': 'ⲧ', 'У': 'ⲩ', 'Ф': 'ⲫ', 'Х': 'ⲭ', 'Ц': 'ц', 'Ч': 'ⳡ', 'Ш': 'ⲱ', 'Щ': 'պ',
            'Ъ': 'ъ', 'Ы': 'ы', 'Ь': 'ь', 'Э': 'э', 'Ю': 'ю', 'Я': 'я'
        }

        transformed_text = ""
        for char in text:
            # Если символ не в mapping, оставляем его как есть
            transformed_text += mapping.get(char, char)
        return transformed_text
