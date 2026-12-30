"""Проверка обновлений через GitHub Releases API."""
import os
import re
import json
import urllib.request
import urllib.error
import subprocess
import tempfile
from core.version import __version__
import ctypes
import sys

GITHUB_REPO = "Biggant13/SuperDictateWin"
RELEASES_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
USER_AGENT = "SuperDictateUpdater"


def parse_version(v: str) -> tuple:
    """'v2.6.0' / '2.6.0' / '2.6.0-rc1' / '' → (2, 6, 0) / (0, 0, 0)."""
    if not v:
        return (0, 0, 0)
    v = v.strip().lstrip("vV")
    v = re.split(r"[-+]", v, 1)[0]
    parts = []
    for p in v.split("."):
        if p.isdigit():
            parts.append(int(p))
        else:
            break
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(latest: str, current: str = None) -> bool:
    if current is None:
        current = __version__
    return parse_version(latest) > parse_version(current)


def check_for_update(timeout: int = 10) -> dict:
    """Возвращает:
       {"up_to_date": True, "version": "2.6.0"}
       {"up_to_date": False, "version": "2.6.1", "installer_url": "...",
        "installer_size": N, "html_url": "...", "notes": "..."}
       {"error": "..."}
    """
    req = urllib.request.Request(RELEASES_API, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"error": "Релизы не найдены на GitHub"}
        return {"error": f"GitHub API: HTTP {e.code}"}
    except Exception as e:
        return {"error": f"Ошибка сети: {e}"}

    latest_tag = data.get("tag_name", "")
    if not latest_tag:
        return {"error": "В релизе нет тега"}
    latest_ver = latest_tag.lstrip("vV")

    if not is_newer(latest_ver):
        return {"up_to_date": True, "version": latest_ver}

    installer_url = None
    installer_size = 0
    zip_url = None
    for asset in data.get("assets", []):
        name = asset.get("name", "")
        url = asset.get("browser_download_url")
        size = int(asset.get("size", 0) or 0)
        if name.lower().endswith(".exe"):
            installer_url = url
            installer_size = size
        elif name.lower().endswith(".zip"):
            zip_url = url

    return {
        "up_to_date": False,
        "version": latest_ver,
        "html_url": data.get("html_url", ""),
        "notes": data.get("body", "") or "",
        "installer_url": installer_url,
        "installer_size": installer_size,
        "zip_url": zip_url,
    }


def download_file(url: str, dest: str, progress_cb=None, timeout: int = 60) -> str:
    """Скачивает файл. progress_cb(downloaded, total) — опционально."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length", 0))
        with open(dest, "wb") as f:
            downloaded = 0
            while True:
                buf = resp.read(8192)
                if not buf:
                    break
                f.write(buf)
                downloaded += len(buf)
                if progress_cb:
                    progress_cb(downloaded, total)
    return dest


def launch_installer(installer_path: str) -> None:
    if not os.path.isfile(installer_path):
        raise FileNotFoundError(installer_path)

    # Лог установки рядом с установщиком (во временной папке)
    log_path = os.path.join(os.path.dirname(installer_path), "install.log")

    params = (
        "/SILENT "
        "/SUPPRESSMSGBOXES "
        "/CLOSEAPPLICATIONS "
        "/NORESTART "
        f'/LOG="{log_path}"'
    )

    if sys.platform == "win32":
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", installer_path, params, None, 1
        )
        if ret <= 32:
            raise OSError(f"ShellExecuteW failed with code {ret}")
    else:
        import subprocess
        subprocess.Popen([installer_path] + params.split())


def temp_installer_path(filename: str = "") -> str:
    return os.path.join(tempfile.gettempdir(), filename or "SuperDictate-Setup.exe")