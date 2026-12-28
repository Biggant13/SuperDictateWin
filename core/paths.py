import os
import sys
import time


def _get_data_dir() -> str:
    r"""%APPDATA%\SuperDictate (Windows) / ~/.local/share/SuperDictate (Linux)."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, "SuperDictate")
    os.makedirs(path, exist_ok=True)
    return path


DATA_DIR = _get_data_dir()

CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
STATS_FILE = os.path.join(DATA_DIR, "stats.json")
LOG_FILE = os.path.join(DATA_DIR, "superdictate.log")
CRASH_LOG_FILE = os.path.join(DATA_DIR, "crash.log")
MEETINGS_DIR = os.path.join(DATA_DIR, "meetings")


def ensure_meetings_dir() -> str:
    """Создаёт meetings/ с повторами — защита от временного WinError 5."""
    for attempt in range(3):
        try:
            os.makedirs(MEETINGS_DIR, exist_ok=True)
            return MEETINGS_DIR
        except PermissionError:
            if attempt == 2:
                raise
            time.sleep(0.5)
    return MEETINGS_DIR