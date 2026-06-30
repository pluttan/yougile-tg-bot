import subprocess
import json
import requests
import os
import random


def get_screenshot(numbers, output_path='output.png'):
    try:
        url = f'http://localhost:3000/screenshot?images={json.dumps(numbers)}'
        print(url)
        response = requests.get(url)
        response.raise_for_status()
        with open(output_path, 'wb') as f:
            f.write(response.content)
        print(f"Скриншот сохранен в {output_path}")
        return True
    except requests.exceptions.RequestException as e:
        print(f"Ошибка при получении скриншота: {e}")
        return False


if __name__ == '__main__':
    image_paths = [str(random.randint(1, 30))+"C" for i in range(1000)]
    get_screenshot(image_paths, 'my_screenshot.png')
