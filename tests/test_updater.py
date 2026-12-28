import json
import urllib.request
from unittest.mock import MagicMock

import pytest
from core.updater import parse_version, is_newer


@pytest.mark.parametrize("v,expected", [
    ("v2.6.0", (2, 6, 0)),
    ("2.6.0", (2, 6, 0)),
    ("2.6", (2, 6, 0)),
    ("v2.10.0", (2, 10, 0)),
    ("2.6.0-rc1", (2, 6, 0)),
    ("2.6.0+build1", (2, 6, 0)),
    ("", (0, 0, 0)),
    ("garbage", (0, 0, 0)),
])
def test_parse_version(v, expected):
    assert parse_version(v) == expected


def test_is_newer_basic():
    assert is_newer("2.6.1", "2.6.0")
    assert not is_newer("2.6.0", "2.6.0")
    assert not is_newer("2.5.9", "2.6.0")


def test_is_newer_numeric_not_lexicographic():
    assert is_newer("2.10.0", "2.9.0")
    assert not is_newer("2.9.0", "2.10.0")


def test_is_newer_v_prefix():
    assert is_newer("v3.0.0", "v2.9.9")


def _mock_urlopen(payload):
    resp = MagicMock()
    resp.__enter__ = lambda self: self
    resp.__exit__ = lambda *a: None
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    return resp


def test_check_for_update_newer(monkeypatch):
    from core import updater
    payload = {
        "tag_name": "v9.9.9",
        "html_url": "https://github.com/x/y/releases/v9.9.9",
        "body": "Changes",
        "assets": [
            {"name": "SuperDictate-Setup-9.9.9.exe",
             "browser_download_url": "https://x/setup.exe", "size": 123},
            {"name": "SuperDictate-Windows.zip",
             "browser_download_url": "https://x/win.zip", "size": 456},
        ],
    }
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _mock_urlopen(payload))
    r = updater.check_for_update()
    assert r["up_to_date"] is False
    assert r["version"] == "9.9.9"
    assert r["installer_url"] == "https://x/setup.exe"
    assert r["installer_size"] == 123


def test_check_for_update_up_to_date(monkeypatch):
    from core import updater
    from core.version import __version__
    payload = {"tag_name": f"v{__version__}", "assets": []}
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _mock_urlopen(payload))
    r = updater.check_for_update()
    assert r["up_to_date"] is True


def test_check_for_update_network_error(monkeypatch):
    from core import updater
    def boom(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    r = updater.check_for_update()
    assert "error" in r