#!/usr/bin/env python3
"""
Скрипт для создания иконки JARVIS
Запускается перед сборкой для генерации jarvis.ico
"""

from PIL import Image, ImageDraw
import os


def create_jarvis_icon(output_path: str = "assets/jarvis.ico"):
    """Создает иконку JARVIS в формате ICO с множественными размерами."""
    
    # Создаем директорию если не существует
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # Размеры для ICO
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    images = []
    
    for size in sizes:
        img = Image.new('RGBA', size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        w, h = size
        cx, cy = w // 2, h // 2
        
        # Масштабируем отступы
        margin = max(1, w // 16)
        outer_radius = min(w, h) // 2 - margin
        middle_radius = int(outer_radius * 0.7)
        inner_radius = int(outer_radius * 0.4)
        core_radius = int(inner_radius * 0.5)
        
        # Цвета JARVIS
        accent = (0, 200, 255, 255)      # Яркий голубой
        accent_light = (0, 255, 255, 200) # Светлый циан
        core_color = (255, 255, 255, 255) # Белый ядро
        
        # Внешнее свечение (мягкое)
        glow_radius = outer_radius + margin
        for i in range(glow_radius, outer_radius, -1):
            alpha = int(30 * (1 - (glow_radius - i) / (glow_radius - outer_radius)))
            draw.ellipse(
                [cx - i, cy - i, cx + i, cy + i],
                outline=(0, 200, 255, alpha),
                width=1
            )
        
        # Внешнее кольцо
        draw.ellipse(
            [cx - outer_radius, cy - outer_radius, cx + outer_radius, cy + outer_radius],
            outline=accent,
            width=max(1, w // 32)
        )
        
        # Среднее кольцо
        draw.ellipse(
            [cx - middle_radius, cy - middle_radius, cx + middle_radius, cy + middle_radius],
            outline=accent_light,
            width=max(1, w // 64)
        )
        
        # Внутреннее кольцо (закрашенное)
        draw.ellipse(
            [cx - inner_radius, cy - inner_radius, cx + inner_radius, cy + inner_radius],
            fill=accent_light,
            outline=accent,
            width=max(1, w // 64)
        )
        
        # Центральное ядро
        draw.ellipse(
            [cx - core_radius, cy - core_radius, cx + core_radius, cy + core_radius],
            fill=core_color
        )
        
        images.append(img)
    
    # Сохраняем как ICO
    images[0].save(
        output_path,
        format='ICO',
        sizes=[img.size for img in images]
    )
    
    # Также сохраняем PNG для веба
    png_path = output_path.replace('.ico', '.png')
    images[-1].save(png_path, format='PNG')
    
    print(f"✅ Иконка создана: {output_path}")
    print(f"✅ PNG версия: {png_path}")
    print(f"   Размеры: {[f'{s[0]}x{s[1]}' for s in sizes]}")


def create_tray_icons(output_dir: str = "assets/tray"):
    """Создает иконки для системного трея (разные состояния)."""
    os.makedirs(output_dir, exist_ok=True)
    
    states = {
        'idle': (0, 200, 255, 255),       # Голубой
        'listening': (0, 255, 100, 255),  # Зеленый
        'processing': (255, 170, 0, 255), # Оранжевый
        'speaking': (255, 0, 100, 255),   # Розовый
        'error': (255, 50, 50, 255),      # Красный
        'muted': (128, 128, 128, 255),    # Серый
    }
    
    size = (64, 64)
    
    for state, color in states.items():
        img = Image.new('RGBA', size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        cx, cy = size[0] // 2, size[1] // 2
        radius = 24
        
        # Круг
        draw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            fill=color
        )
        
        # Белый центр
        core_radius = 12
        draw.ellipse(
            [cx - core_radius, cy - core_radius, cx + core_radius, cy + core_radius],
            fill=(255, 255, 255, 255)
        )
        
        output_path = os.path.join(output_dir, f"tray_{state}.png")
        img.save(output_path, format='PNG')
        print(f"✅ Tray icon: {output_path}")


if __name__ == "__main__":
    try:
        create_jarvis_icon()
        create_tray_icons()
        print("\n✨ Все иконки успешно созданы!")
    except ImportError:
        print("❌ PIL (Pillow) не установлен. Установите: pip install Pillow")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()