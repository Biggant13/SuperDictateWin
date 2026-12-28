import os
import re
import threading
import numpy as np
import pytest
from core.meeting import MeetingRecorder


class _DummyAudio:
    def __init__(self):
        self.recording = False
    def start(self):
        self.recording = True
        return True
    def stop(self):
        self.recording = False
        return True
    def get_audio(self):
        return np.zeros(16000, dtype=np.float32)


class _DummyTranscriber:
    def transcribe_only(self, *a, **k): return ""
    def transcribe_and_paste(self, *a, **k): pass


def test_start_creates_folder_and_transcript(tmp_path, monkeypatch):
    monkeypatch.setattr("core.paths.MEETINGS_DIR", str(tmp_path))
    monkeypatch.setattr("core.paths.ensure_meetings_dir", lambda: str(tmp_path))

    mr = MeetingRecorder(_DummyAudio(), _DummyAudio(), _DummyTranscriber(),
                         threading.Lock())
    assert mr.start("prompt") is True

    # Папка встречи
    assert mr.meeting_dir and os.path.isdir(mr.meeting_dir)
    assert os.path.dirname(mr.meeting_dir) == str(tmp_path)
    assert re.match(r"\d{2}\.\d{2}\.\d{4}_\d{2}-\d{2}-\d{2}_\w+",
                    os.path.basename(mr.meeting_dir))

    # Transcript внутри папки, имя — только время
    assert os.path.dirname(mr.file_path) == mr.meeting_dir
    assert re.match(r"\d{2}-\d{2}-\d{2}\.txt$", os.path.basename(mr.file_path))
    assert os.path.isfile(mr.file_path)

    # Не вызываем stop() — иначе полетит multiprocessing воркер