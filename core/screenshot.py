"""Скриншоты встреч."""
import os
import re
import datetime
from PIL import ImageGrab


def _next_index(folder: str) -> int:
    """Ищем максимальный существующий screenshot_NN_*.png → +1."""
    pattern = re.compile(r"^screenshot_(\d+)_")
    max_n = 0
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            m = pattern.match(name)
            if m:
                max_n = max(max_n, int(m.group(1)))
    return max_n + 1


def take_screenshot(target_dir: str) -> str:
    """Снимает основной монитор (с оверлеем) → PNG в target_dir.

    Имя: screenshot_01_14-31-22.png (номер + время).
    Возвращает полный путь к файлу.
    """
    if not target_dir or not os.path.isdir(target_dir):
        raise FileNotFoundError(f"Папка встречи не найдена: {target_dir}")

    idx = _next_index(target_dir)
    time_str = datetime.datetime.now().strftime("%H-%M-%S")
    filename = f"screenshot_{idx:02d}_{time_str}.png"
    full_path = os.path.join(target_dir, filename)

    img = ImageGrab.grab(all_screens=False)
    img.save(full_path, "PNG")
    return full_path