class EncodingUtils:
    """Utility functions for encoding and decoding messages."""

    @staticmethod
    def numberencode(number):
        if number < 0:
            return None
        result = ""
        number += 1
        while number > 0:
            remainder = (number - 1) % 52
            if remainder < 26:
                char = chr(65 + remainder)
            else:
                char = chr(97 + (remainder - 26))
            result = char + result
            number = (number - 1) // 52
        return result

    @staticmethod
    def encode(message: str, button_pull):
        if not message:  # Handle empty strings
            return '_empty'
        if message[0] != '_':
            if message not in button_pull:
                button_pull.append(message)
                return EncodingUtils.numberencode(len(button_pull) - 1)
            else:
                return EncodingUtils.numberencode(button_pull.index(message))
        else:
            return message

    @staticmethod
    def numberdecode(column_str):
        if not column_str:
            return None
        if not isinstance(column_str, str):
            return None
        column_str = column_str[::-1]
        number = 0
        for i, char in enumerate(column_str):
            if 'A' <= char <= 'Z':
                number += (ord(char) - ord('A') + 1) * (52 ** i)
            elif 'a' <= char <= 'z':
                number += (ord(char) - ord('a') + 27) * (52 ** i)
            else:
                return None
        number -= 1
        return number

    @staticmethod
    def decode(encoded_message: str, button_pull):
        if not encoded_message:  # Handle empty strings
            return '_empty'
        if encoded_message[0] != '_':
            try:
                idx = int(EncodingUtils.numberdecode(encoded_message))
                if idx < len(button_pull):
                    return button_pull[idx]
                else:
                    return '_expired'  # Кнопка устарела
            except (ValueError, TypeError):
                return '_expired'
        else:
            return encoded_message