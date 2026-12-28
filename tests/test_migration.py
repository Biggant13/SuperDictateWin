import pytest
from core.migration import migrate_legacy_data


def _make_source(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "config.json").write_text('{"hotkey":"f9"}', encoding="utf-8")
    (src / "history.json").write_text("[]", encoding="utf-8")
    (src / "stats.json").write_text("{}", encoding="utf-8")
    (src / "superdictate.log").write_text("log", encoding="utf-8")
    meetings = src / "meetings"
    meetings.mkdir()
    (meetings / "2026-01-01_meeting.txt").write_text("text", encoding="utf-8")
    (meetings / "2026-01-01_meeting_anon.txt").write_text("anon", encoding="utf-8")
    return src


def test_migrate_copies_all(tmp_path):
    src = _make_source(tmp_path)
    dst = tmp_path / "dst"
    dst.mkdir()

    result = migrate_legacy_data(str(src), str(dst))

    for name in ("config.json", "history.json", "stats.json", "superdictate.log"):
        assert (dst / name).exists(), f"{name} не скопирован"
    assert (dst / "meetings" / "2026-01-01_meeting.txt").exists()
    assert (dst / "meetings" / "2026-01-01_meeting_anon.txt").exists()
    assert "config.json" in result
    # Оригиналы остаются
    assert (src / "config.json").exists()


def test_migrate_does_not_overwrite_existing(tmp_path):
    src = _make_source(tmp_path)
    dst = tmp_path / "dst"
    dst.mkdir()
    (dst / "config.json").write_text('{"hotkey":"F12"}', encoding="utf-8")

    migrate_legacy_data(str(src), str(dst))

    assert (dst / "config.json").read_text(encoding="utf-8") == '{"hotkey":"F12"}'


def test_migrate_same_dir_returns_empty(tmp_path):
    src = _make_source(tmp_path)
    assert migrate_legacy_data(str(src), str(src)) == []


def test_migrate_empty_source(tmp_path):
    src = tmp_path / "empty"
    src.mkdir()
    dst = tmp_path / "dst"
    dst.mkdir()
    assert migrate_legacy_data(str(src), str(dst)) == []


def test_migrate_missing_source(tmp_path):
    dst = tmp_path / "dst"
    dst.mkdir()
    assert migrate_legacy_data(str(tmp_path / "nope"), str(dst)) == []


def test_migrate_nested_meetings(tmp_path):
    src = tmp_path / "src"
    (src / "meetings" / "2026" / "01").mkdir(parents=True)
    (src / "meetings" / "2026" / "01" / "f.txt").write_text("x", encoding="utf-8")
    dst = tmp_path / "dst"
    dst.mkdir()

    migrate_legacy_data(str(src), str(dst))

    assert (dst / "meetings" / "2026" / "01" / "f.txt").exists()