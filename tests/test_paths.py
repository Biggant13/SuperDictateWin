import os
import sys
import pytest
from core import paths


def test_data_dir_exists():
    assert os.path.isdir(paths.DATA_DIR)


def test_data_dir_under_appdata_on_windows():
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "").lower()
        assert paths.DATA_DIR.lower().startswith(appdata)


def test_ensure_meetings_dir_creates():
    result = paths.ensure_meetings_dir()
    assert result == paths.MEETINGS_DIR
    assert os.path.isdir(result)


def test_ensure_meetings_dir_retries_on_permission_error(monkeypatch):
    calls = {"n": 0}
    real = os.makedirs

    def fake_makedirs(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] < 3:
            raise PermissionError("WinError 5")
        return real(*args, **kwargs)

    monkeypatch.setattr("os.makedirs", fake_makedirs)
    monkeypatch.setattr("time.sleep", lambda *_: None)

    assert paths.ensure_meetings_dir() == paths.MEETINGS_DIR
    assert calls["n"] == 3


def test_ensure_meetings_dir_raises_after_3_attempts(monkeypatch):
    monkeypatch.setattr("os.makedirs", lambda *a, **k: (_ for _ in ()).throw(PermissionError()))
    monkeypatch.setattr("time.sleep", lambda *_: None)

    with pytest.raises(PermissionError):
        paths.ensure_meetings_dir()