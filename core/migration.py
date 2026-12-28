import os
import shutil


def migrate_legacy_data(
    source_dir: str | None = None,
    target_dir: str | None = None,
) -> list[str]:
    """Переносит данные из папки с exe в %APPDATA%\\SuperDictate.

    Копирует только отсутствующие файлы — ничего не перезаписывает.
    Старые файлы остаются на месте.

    Args:
        source_dir: Откуда копировать (по умолчанию BASE_DIR из core.config).
        target_dir: Куда копировать (по умолчанию DATA_DIR из core.paths).

    Returns:
        Список перенесённых элементов (для логов и тестов).
    """
    if source_dir is None:
        from core.config import BASE_DIR
        source_dir = BASE_DIR
    if target_dir is None:
        from core.paths import DATA_DIR
        target_dir = DATA_DIR

    if os.path.abspath(source_dir) == os.path.abspath(target_dir):
        return []
    if not os.path.isdir(source_dir):
        return []

    migrated: list[str] = []

    for name in ("config.json", "history.json", "stats.json",
                 "superdictate.log", "crash.log"):
        src = os.path.join(source_dir, name)
        dst = os.path.join(target_dir, name)
        if os.path.exists(src) and not os.path.exists(dst):
            try:
                os.makedirs(target_dir, exist_ok=True)
                shutil.copy2(src, dst)
                migrated.append(name)
            except OSError as e:
                print(f"[Migration] Не удалось скопировать {name}: {e}")

    old_meetings = os.path.join(source_dir, "meetings")
    if os.path.isdir(old_meetings):
        try:
            new_meetings = os.path.join(target_dir, "meetings")
            os.makedirs(new_meetings, exist_ok=True)
            count = 0
            for root, _dirs, files in os.walk(old_meetings):
                rel = os.path.relpath(root, old_meetings)
                dest_dir = new_meetings if rel == "." else os.path.join(new_meetings, rel)
                os.makedirs(dest_dir, exist_ok=True)
                for fn in files:
                    src = os.path.join(root, fn)
                    dst = os.path.join(dest_dir, fn)
                    if not os.path.exists(dst):
                        try:
                            shutil.copy2(src, dst)
                            count += 1
                        except OSError as e:
                            print(f"[Migration] {fn}: {e}")
            if count:
                migrated.append(f"meetings/ ({count} файлов)")
        except OSError as e:
            print(f"[Migration] Ошибка копирования meetings/: {e}")

    if migrated:
        print(f"[Migration] Перенесено в {target_dir}: {', '.join(migrated)}")
        print(f"[Migration] Старые файлы оставлены в {source_dir} — можно удалить вручную.")

    return migrated