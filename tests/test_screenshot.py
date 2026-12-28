import os
import re
import pytest
from core import screenshot as sc


def test_next_index_empty(tmp_path):
    assert sc._next_index(str(tmp_path)) == 1


def test_next_index_increments(tmp_path):
    (tmp_path / "screenshot_01_14-00-00.png").write_bytes(b"x")
    (tmp_path / "screenshot_02_14-01-00.png").write_bytes(b"x")
    assert sc._next_index(str(tmp_path)) == 3


def test_next_index_gap(tmp_path):
    (tmp_path / "screenshot_05_14-00-00.png").write_bytes(b"x")
    assert sc._next_index(str(tmp_path)) == 6


def test_next_index_ignores_other(tmp_path):
    (tmp_path / "14-00-00.txt").write_text("x")
    (tmp_path / "random.png").write_bytes(b"x")
    assert sc._next_index(str(tmp_path)) == 1


def test_take_screenshot_missing_dir(tmp_path):
    with pytest.raises(FileNotFoundError):
        sc.take_screenshot(str(tmp_path / "nope"))


def test_take_screenshot_creates_png(tmp_path, monkeypatch):
    from PIL import Image
    fake = Image.new("RGB", (10, 10), (0, 0, 0))

    def fake_grab(all_screens=False):
        assert all_screens is False
        return fake

    monkeypatch.setattr("core.screenshot.ImageGrab.grab", fake_grab)
    path = sc.take_screenshot(str(tmp_path))

    assert os.path.isfile(path)
    assert path.endswith(".png")
    assert re.search(r"screenshot_01_\d{2}-\d{2}-\d{2}\.png$", os.path.basename(path))

    path2 = sc.take_screenshot(str(tmp_path))
    assert "screenshot_02_" in os.path.basename(path2)