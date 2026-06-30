import colorsys
from PIL import Image, ImageDraw
import os
from pathlib import Path

def hex_to_rgb(hex_color):
    """Конвертирует шестнадцатеричный код цвета в кортеж RGB (0-1)."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))

def rgb_to_hex(rgb_color):
    """Конвертирует RGB кортеж (0-1) в шестнадцатеричный код цвета."""
    rgb_color = tuple(int(c * 255) for c in rgb_color)
    return f'#{rgb_color[0]:02x}{rgb_color[1]:02x}{rgb_color[2]:02x}'


def create_gradient(hex_colors, steps):
    """Создаёт градиент между заданными цветами."""
    rgb_colors = [hex_to_rgb(color) for color in hex_colors]
    gradient = []

    if steps <= 1:
        return hex_colors
    
    segments = len(hex_colors) - 1
    steps_per_segment = (steps-1) / segments

    for i in range(steps):
        if i == steps -1:
             gradient.append(rgb_to_hex(rgb_colors[-1]))
        elif i < steps and i % steps_per_segment == 0 :
           gradient.append(rgb_to_hex(rgb_colors[int(i // steps_per_segment)]))
        else:
           segment_index = int(i // steps_per_segment)
           progress_within_segment = (i % steps_per_segment) / steps_per_segment

           start_rgb = rgb_colors[segment_index]
           end_rgb = rgb_colors[segment_index + 1]

           r = start_rgb[0] + (end_rgb[0] - start_rgb[0]) * progress_within_segment
           g = start_rgb[1] + (end_rgb[1] - start_rgb[1]) * progress_within_segment
           b = start_rgb[2] + (end_rgb[2] - start_rgb[2]) * progress_within_segment

           gradient.append(rgb_to_hex((r, g, b)))

    return gradient


def darken_color(hex_color, factor=0.7):
    """Затемняет цвет на заданный фактор."""
    rgb = hex_to_rgb(hex_color)
    darker_rgb = tuple(c * factor for c in rgb)
    return rgb_to_hex(darker_rgb)

def draw_check_mark(draw, size, color):
    """Рисует галочку на изображении."""
    x0, y0 = size * 0.15, size * 0.5  # Начальная точка линии
    x1, y1 = size * 0.45, size * 0.8  # Угол галочки
    x2, y2 = size * 0.85, size * 0.2  # Конечная точка линии

    draw.line((x0, y0, x1, y1), fill=color, width=10)  # Увеличиваем толщину
    draw.line((x1-5, y1+1, x2, y2), fill=color, width=10)  # Увеличиваем толщину

def draw_cross(draw, size, color):
    """Рисует крестик на изображении."""
    x0, y0 = size * 0.2, size * 0.2  # Начальная точка левой линии
    x1, y1 = size * 0.8, size * 0.8  # Конечная точка левой линии
    x2, y2 = size * 0.8, size * 0.2  # Начальная точка правой линии
    x3, y3 = size * 0.2, size * 0.8  # Конечная точка правой линии

    draw.line((x0, y0, x1, y1), fill=color, width=10)  # Увеличиваем толщину
    draw.line((x2, y2, x3, y3), fill=color, width=10)  # Увеличиваем толщину


def generate_gradient_images_with_icons(hex_colors, num_steps, output_dir="gradient_images_with_icons"):
    """Генерирует изображения с градиентом и иконками (галочка, крестик, без иконки)."""
    gradient_colors = create_gradient(hex_colors, num_steps)
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    for i, hex_color in enumerate(gradient_colors):
        darker_color = darken_color(hex_color)
        
        # Без иконки
        image = Image.new("RGB", (100, 100), color=hex_color)
        file_path = os.path.join(output_dir, f"gradient_{i+1}_noicon.png")
        image.save(file_path)

        # С галочкой
        image = Image.new("RGB", (100, 100), color=hex_color)
        draw = ImageDraw.Draw(image)
        draw_check_mark(draw, 100, darker_color)
        file_path = os.path.join(output_dir, f"gradient_{i+1}_check.png")
        image.save(file_path)

        # С крестиком
        image = Image.new("RGB", (100, 100), color=hex_color)
        draw = ImageDraw.Draw(image)
        draw_cross(draw, 100, darker_color)
        file_path = os.path.join(output_dir, f"gradient_{i+1}_cross.png")
        image.save(file_path)




if __name__ == "__main__":
    hex_colors = ["#ed8796", "#ee99a0", "#f5a97f", "#eed49f", "#a6da95", "#8aadf4", "#b7bdf8"]
    num_steps = 30
    generate_gradient_images_with_icons(hex_colors, num_steps)
    print(f"{num_steps} изображений с градиентом сохранены в папку gradient_images.")