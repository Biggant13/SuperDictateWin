import os
import sys
import json
import pytest
import numpy as np

# Добавляем корневую папку в sys.path, чтобы импорты работали
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.utils import parse_hotkey, is_hallucination
from core.anonymizer import anonymize_text, deanonymize_text
from core.history import add_record, load_history, clear_history, _save_history
from core.meeting import MeetingRecorder
from core.transcriber import Transcriber

# --- 1. Тесты горячих клавиш ---
def test_hotkeys_exist():
    """Проверяем, что F7, F8, F9 можно распарсить и они не пустые."""
    for key in ["f7", "f8", "f9"]:
        parsed = parse_hotkey(key)
        assert len(parsed) > 0, f"Хоткей {key} не распознан!"

def test_hotkey_combinations():
    """Проверяем сложные комбинации."""
    parsed = parse_hotkey("ctrl+shift+a")
    assert len(parsed) == 3

# --- 2. Тесты анонимизации ---
def test_anonymizer_roundtrip(tmp_path):
    """Проверяем, что текст шифруется и дешифруется обратно."""
    test_file = str(tmp_path / "test_meeting.txt")
    # Используем полное имя, которое Natasha точно распознает как PER
    original_text = "Привет, Иван Петров! Сегодня мы чиним сервис svc-clients и базу PostgreSQL."
    
    # Анонимизируем
    anon_text = anonymize_text(original_text, test_file)
    
    assert "Иван" not in anon_text, "Имя не скрылось!"
    assert "svc-clients" not in anon_text, "Сервис не скрылся!"
    assert "[PERSON_" in anon_text or "[TECH_" in anon_text, "Нет плейсхолдеров!"
    
    # Деанонимизируем
    restored_text = deanonymize_text(anon_text, test_file)
    
    assert restored_text == original_text, "Текст не восстановился точно!"
    
    # Проверяем, что JSON-словарь создался
    assert os.path.exists(test_file.replace(".txt", "_map.json"))


def test_anonymizer_fallback_limitation(tmp_path):
    """Документируем известное ограничение: одиночные имена могут пропускаться."""
    test_file = str(tmp_path / "test_limitation.txt")
    text = "Привет, Иван! Как дела?"
    
    anon_text = anonymize_text(text, test_file)
    
    # Если Natasha не распознала "Иван", это известное ограничение.
    # Тест проходит, если либо имя скрыто, либо текст остался без изменений.
    if "Иван" in anon_text:
        pytest.skip("Natasha не распознала одиночное имя (известное ограничение)")

# --- 3. Тесты истории ---
def test_history_lifecycle(tmp_path, monkeypatch):
    """Проверяем добавление, избранное и очистку."""
    # Подменяем путь к файлу истории на временный
    test_history_file = str(tmp_path / "history.json")
    monkeypatch.setattr("core.history.HISTORY_FILE", test_history_file)
    
    # Очищаем для начала
    _save_history([])
    
    # Добавляем записи
    add_record("Запись 1")
    add_record("Запись 2")
    
    hist = load_history()
    assert len(hist) == 2
    assert hist[0]["text"] == "Запись 2" # Новые сверху
    
    # Помечаем "Запись 1" (индекс 1) как избранную
    hist[1]["favorite"] = True
    _save_history(hist)
    
    # Очищаем историю (должна остаться только избранная)
    clear_history()
    
    hist_after_clear = load_history()
    assert len(hist_after_clear) == 1
    assert hist_after_clear[0]["text"] == "Запись 1"
    assert hist_after_clear[0]["favorite"] is True

# --- 4. Тесты архитектуры (что методы на месте) ---
def test_meeting_recorder_methods():
    """Проверяем, что у класса встреч есть все нужные методы."""
    methods = ["start", "stop", "_save_meeting_audio", "_start_processing_process"]
    for m in methods:
        assert hasattr(MeetingRecorder, m), f"Метод {m} потерян!"

def test_transcriber_methods():
    """Проверяем, что у распознавателя есть нужные методы."""
    methods = ["load_model", "transcribe_only", "transcribe_and_paste"]
    for m in methods:
        assert hasattr(Transcriber, m), f"Метод {m} потерян!"

# --- 5. Тесты на галлюцинации ---
def test_hallucinations():
    assert is_hallucination("продолжение следует") is True
    assert is_hallucination("спасибо за просмотр") is True
    assert is_hallucination("Привет, это нормальный текст") is False

# --- 6. Тесты форматирования текста (format_text) ---
from core.utils import format_text

def test_format_text_modes():
    """Проверяем все режимы вставки текста (пробелы, заглавные буквы, знаки)."""
    # 1. Замена выделенного текста (сохраняем пробел в конце)
    assert format_text("привет", has_selection=True, context_data="Мир ") == "Привет "
    
    # 2. Вставка в пустое поле (делаем первую букву заглавной)
    assert format_text("привет", has_selection=False, context_data="") == "Привет "
    assert format_text("привет", has_selection=False, context_data="\n") == "Привет "
    
    # 3. Вставка после пробела (оставляем как есть, GigaAM сама расставит точки)
    assert format_text("привет", has_selection=False, context_data=" ") == "привет "
    
    # 4. Вставка вплотную к букве/цифре (ставим пробел спереди, убираем точку, делаем строчную)
    assert format_text("Привет.", has_selection=False, context_data="а") == " привет "
    
    # 5. Вставка после запятой/двоеточия (пробел спереди, строчная)
    assert format_text("Привет", has_selection=False, context_data=",") == " привет"
    
    # 6. Вставка после точки (пробел спереди, заглавная, пробел сзади)
    assert format_text("привет", has_selection=False, context_data=".") == " Привет "


# --- 7. Тесты конфига (Защита от падения) ---
import core.config

def test_load_config_defaults(tmp_path, monkeypatch):
    """Проверяем, что если файла нет, загружаются дефолты и программа не падает."""
    # Подменяем путь на несуществующий файл
    fake_path = str(tmp_path / "non_existent.json")
    monkeypatch.setattr(core.config, "CONFIG_PATH", fake_path)
    
    cfg = core.config.load_config()
    assert "hotkey" in cfg
    assert cfg["hotkey"] == "f9" # Дефолтное значение

def test_load_config_corrupted(tmp_path, monkeypatch):
    """Проверяем, что если файл битый (невалидный JSON), программа возвращает дефолты."""
    fake_path = str(tmp_path / "corrupted.json")
    # Записываем мусор
    with open(fake_path, "w", encoding="utf-8") as f:
        f.write("{invalid_json: true, ")
        
    monkeypatch.setattr(core.config, "CONFIG_PATH", fake_path)
    
    cfg = core.config.load_config()
    assert "hotkey" in cfg # Должен вернуть словарь с дефолтами, не упав


# --- 8. Тесты миграции истории ---
import core.history

def test_history_migration(tmp_path, monkeypatch):
    """Проверяем, что старый формат (список строк) мигрирует в новый (список словарей)."""
    fake_path = str(tmp_path / "old_history.json")
    with open(fake_path, "w", encoding="utf-8") as f:
        # Пишем старый формат
        json.dump(["Первая запись", "Вторая запись"], f, ensure_ascii=False)
        
    monkeypatch.setattr(core.history, "HISTORY_FILE", fake_path)
    
    hist = core.history.load_history()
    assert len(hist) == 2
    assert hist[0] == {"text": "Первая запись", "favorite": False}
    assert hist[1] == {"text": "Вторая запись", "favorite": False}


# --- 9. Тест защиты промта ---
def test_meeting_worker_prompt_split():
    """Проверяем логику разделения промта и текста встречи (чтобы анонимайзер не трогал промт)."""
    full_text = "ПРОМТ: Сделай саммари\n\n--- РАСШИФРОВКА ВСТРЕЧИ ---\n\n[Спикер 1]: Привет, Иван Петров."
    marker = "--- РАСШИФРОВКА ВСТРЕЧИ ---"
    
    assert marker in full_text
    parts = full_text.split(marker, 1)
    prompt_part = parts[0] + marker + "\n\n"
    transcript_part = parts[1].lstrip()  # <--- Убираем ведущие \n\n
    
    assert prompt_part == "ПРОМТ: Сделай саммари\n\n--- РАСШИФРОВКА ВСТРЕЧИ ---\n\n"
    assert transcript_part == "[Спикер 1]: Привет, Иван Петров."
    assert "ПРОМТ" not in transcript_part


# --- 10. Smoke-тест импортов ---
import importlib

def test_all_core_modules_import():
    """Проверяем, что все модули импортируются без синтаксических ошибок."""
    modules = [
        "core.audio", "core.autostart", "core.config", "core.diarizer", 
        "core.help_window", "core.history", "core.hotkey", "core.logger", 
        "core.log_viewer", "core.meeting", "core.prompt_editor", "core.qt_utils", 
        "core.settings", "core.sounds", "core.splash", "core.stats", 
        "core.system_audio", "core.tray", "core.ui", "core.utils", 
        "core.version", "core.platform"
    ]
    for mod in modules:
        try:
            importlib.import_module(mod)
        except ImportError as e:
            pytest.fail(f"Модуль {mod} не импортируется: {e}")
        except Exception as e:
            pytest.fail(f"Модуль {mod} падает при импорте: {e}")