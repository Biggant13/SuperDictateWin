import os
import json
import sys

from core.paths import CONFIG_FILE

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Конфиг переехал в %APPDATA%\SuperDictate
CONFIG_PATH = CONFIG_FILE

DEFAULT_CONFIG = {
    "hotkey": "f9",
    "model_name": "gigaam-v3-e2e-rnnt",
    "model_path": "./gigaam-v3-e2e-rnnt-onnx",
    "language": "ru",
    "overlay_position": "bottom",
    "beep_volume": 0.05,
    "sound_enabled": True,
    "input_device": "",
    "copy_method": "insert",
    "smart_insertion": True,
    "use_gpu": False,
}


def load_config():
    if not os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
            print(f"[Config] Создан файл: {CONFIG_PATH}")
        except Exception as e:
            print(f"[Config] Ошибка создания файла: {e}")
            return DEFAULT_CONFIG.copy()

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except json.JSONDecodeError as e:
        print(f"[Config] Файл конфигурации поврежден! Используем дефолты. Ошибка: {e}")
        cfg = DEFAULT_CONFIG.copy()
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
    except Exception as e:
        print(f"[Config] Не удалось прочитать конфиг: {e}")
        cfg = DEFAULT_CONFIG.copy()

    for key, val in DEFAULT_CONFIG.items():
        if key not in cfg:
            cfg[key] = val

    cfg["hotkey"] = str(cfg.get("hotkey", "f9")).lower().strip()
    cfg["overlay_position"] = str(cfg.get("overlay_position", "bottom")).lower()

    # ВАЖНО: model_path — относительный к BASE_DIR (папка с exe),
    # а не к config.json в %APPDATA%. После миграции иначе модель не найдётся.
    mp = cfg.get("model_path", "")
    if mp and not os.path.isabs(mp):
        cfg["model_path"] = os.path.abspath(os.path.join(BASE_DIR, mp))

    return cfg