import os
import time
import threading
import datetime
import numpy as np
import logging
import multiprocessing
import wave

logger = logging.getLogger(__name__)

# --- ЭТОТ ФУНКЦИЯ БУДЕТ РАБОТАТЬ В ОТДЕЛЬНОМ ПРОЦЕССЕ ---
def _meeting_worker(wav_path, output_txt_path, prompt_text, config_dict, record_start_time, record_end_time):
    """Воркер для обработки встречи."""
    import logging
    import datetime
    import time
    import os
    import sys
    
    from core.logger import setup_logger, StreamToLogger
    setup_logger() # Инициализируем логгер для нового процесса
    
    worker_logger = logging.getLogger("MeetingWorker")
    # Перенаправляем print в логгер
    # sys.stdout = StreamToLogger(worker_logger, logging.INFO)
    # sys.stderr = StreamToLogger(worker_logger, logging.ERROR)
    
    process_start_time = time.time()
    try:
        worker_logger.info(f"[Worker] Старт обработки: {wav_path}")
        
        # 1. Чтение аудио
        with wave.open(wav_path, "r") as wf:
            frames = wf.readframes(wf.getnframes())
            audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32767.0
            sample_rate = wf.getframerate()
            
        # 2. Диаризация
        from core.diarizer import SpeakerDiarizer
        diarizer = SpeakerDiarizer()
        worker_logger.info("[Worker] Запуск диаризации...")
        segments = diarizer.diarize(audio, sample_rate=sample_rate)
        worker_logger.info(f"[Worker] Диаризация завершена. Сегментов: {len(segments)}")
        
        # 3. Распознавание
        from core.transcriber import Transcriber
        transcriber = Transcriber(config_dict)
        transcriber.load_model()
        worker_logger.info("[Worker] Модель загружена. Начинаю распознавание...")
        import threading
        local_lock = threading.Lock()
        
        # Собираем текст в память, чтобы потом записать всё вместе с метаданными
        transcription_lines = []
        
        if not segments:
            worker_logger.warning("[Worker] Диаризация не дала результатов. Сплошной текст.")
            chunk_size = sample_rate * 30
            for i in range(0, len(audio), chunk_size):
                chunk = audio[i:i+chunk_size]
                if float(np.sqrt(np.mean(chunk ** 2))) < 0.003: continue
                text = transcriber.transcribe_only(chunk, local_lock)
                if text: transcription_lines.append(text + "\n")
        else:
            # Группировка сегментов
            grouped = []
            current = None
            for seg in segments:
                if current and seg["speaker"] == current["speaker"] and (seg["start"] - current["end"]) < 1.5:
                    current["end"] = seg["end"]
                else:
                    if current: grouped.append(current)
                    current = seg
            if current: grouped.append(current)
            
            for seg in grouped:
                start_sample = int(seg["start"] * sample_rate)
                end_sample = int(seg["end"] * sample_rate)
                chunk = audio[start_sample:end_sample]
                if len(chunk) < sample_rate * 0.3: continue
                text = transcriber.transcribe_only(chunk, local_lock)
                if text:
                    spk = seg.get("speaker", 0)
                    if isinstance(spk, int):
                        speaker_label = f"Спикер {spk + 1}"
                    else:
                        speaker_label = str(spk).replace("SPEAKER_", "Спикер ")
                    transcription_lines.append(f"[{speaker_label}]: {text}\n")
                    
        # --- СБОРКА МЕТАДАННЫХ И ЗАПИСЬ ---
        process_end_time = time.time()
        
        # Считаем время
        if record_start_time and record_end_time and record_end_time > record_start_time:
            record_duration = record_end_time - record_start_time
        else:
            record_duration = len(audio) / sample_rate
        process_duration = process_end_time - process_start_time
        
        def fmt_time(sec):
            return f"{int(sec//3600):02d}:{int((sec%3600)//60):02d}:{int(sec%60):02d}"
            
        model_ver = config_dict.get("model_variant", "v3").lower()
        model_name = "GigaAM v4 (ONNX)" if model_ver == "v4" else "GigaAM v3"
        date_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        
        header = (
            f"--- МЕТАДАННЫЕ ВСТРЕЧИ ---\n"
            f"Дата: {date_str}\n"
            f"Модель: {model_name}\n"
            f"Время записи: {fmt_time(record_duration)}\n"
            f"Время обработки: {fmt_time(process_duration)}\n"
            f"---------------------------\n\n"
        )
        
        # Записываем всё в файл
        with open(output_txt_path, "w", encoding="utf-8") as f:
            f.write(header)
            if prompt_text and prompt_text.strip():
                f.write(prompt_text.strip() + "\n\n--- РАСШИФРОВКА ВСТРЕЧИ ---\n\n")
            else:
                f.write("--- РАСШИФРОВКА ВСТРЕЧИ ---\n\n")
            f.write("".join(transcription_lines))
                        
        worker_logger.info(f"[Worker] ✅ Готово! Сохранено: {output_txt_path}")
        
        # --- ОБЕЗЛИЧИВАНИЕ ---
        try:
            from core.anonymizer import anonymize_text
            with open(output_txt_path, "r", encoding="utf-8") as f:
                full_text = f.read()
            
            # --- РАЗДЕЛЯЕМ ПРОМТ И ТЕКСТ ВСТРЕЧИ ---
            marker = "--- РАСШИФРОВКА ВСТРЕЧИ ---"
            if marker in full_text:
                parts = full_text.split(marker, 1)
                prompt_part = parts[0] + marker + "\n\n"
                transcript_part = parts[1]
            else:
                prompt_part = ""
                transcript_part = full_text
            
            # Обезличиваем ТОЛЬКО текст расшифровки
            anon_transcript = anonymize_text(transcript_part, output_txt_path)
            
            # Склеиваем обратно
            anon_text = prompt_part + anon_transcript
            
            anon_path = output_txt_path.replace(".txt", "_anon.txt")
            with open(anon_path, "w", encoding="utf-8") as f:
                f.write(anon_text)
            worker_logger.info(f"[Worker] 🛡️ Обезличенная версия сохранена: {anon_path}")
        except Exception as e:
            worker_logger.error(f"[Worker] ❌ Ошибка обезличивания: {e}")
        
    except Exception as e:
        worker_logger.error(f"[Worker] ❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        import traceback
        try:
            with open(output_txt_path + ".error.log", "w", encoding="utf-8") as ef:
                ef.write(traceback.format_exc())
        except: pass

# --- ОСНОВНОЙ КЛАСС ---
class MeetingRecorder:
    def __init__(self, audio_mic, audio_sys, transcriber, processing_lock):
        self.audio_mic = audio_mic
        self.audio_sys = audio_sys
        self.transcriber = transcriber
        self.processing_lock = processing_lock
        # Диаризатор тут не нужен, он будет создаваться в воркере
        
        self.recording = False
        self.is_processing = False
        self.file_path = ""
        self.current_wav_path = "" # Путь к сохраненному аудио
        self.meeting_dir = ""
        self.record_start_time = 0.0
        self.record_end_time = 0.0

    def start(self, prompt_text=""):
        if self.recording or self.is_processing:
            return False

        try:
            from core.paths import MEETINGS_DIR, ensure_meetings_dir
            ensure_meetings_dir()

            now = datetime.datetime.now()
            days_ru = ["Понедельник", "Вторник", "Среда", "Четверг",
                       "Пятница", "Суббота", "Воскресенье"]
            day_name = days_ru[now.weekday()]

            # Имя папки — как раньше имя .txt: 29.12.2026_14-30-00_Вторник
            folder_name = now.strftime("%d.%m.%Y_%H-%M-%S") + f"_{day_name}"
            self.meeting_dir = os.path.join(MEETINGS_DIR, folder_name)
            os.makedirs(self.meeting_dir, exist_ok=True)

            # Имя файла внутри — только время: 14-30-00.txt
            time_str = now.strftime("%H-%M-%S")
            self.file_path = os.path.join(self.meeting_dir, f"{time_str}.txt")

            if not self.audio_mic.start():
                return False
            if not self.audio_sys.start():
                self.audio_mic.stop()
                return False

            self.recording = True
            self.record_start_time = time.time()
            with open(self.file_path, "w", encoding="utf-8") as f:
                if prompt_text and prompt_text.strip():
                    f.write(prompt_text.strip() + "\n\n--- РАСШИФРОВКА ВСТРЕЧИ ---\n\n")
                else:
                    f.write("--- РАСШИФРОВКА ВСТРЕЧИ ---\n\n")
            logger.info(f"[Meeting] 🎤 Запись встречи начата: {self.meeting_dir}")
            return True
        except Exception as e:
            logger.error(f"[Meeting] Ошибка старта: {e}")
            self.recording = False
            return False

    def stop(self):
        if not self.recording:
            return False
            
        self.recording = False
        self.record_end_time = time.time()
        self.audio_mic.stop()
        self.audio_sys.stop()
        
        # Сохраняем аудио СРАЗУ, пока оно в памяти
        self._save_meeting_audio()
        
        # Запускаем обработку в отдельном ПРОЦЕССЕ
        self.is_processing = True
        threading.Thread(target=self._start_processing_process, daemon=True).start()
        
        logger.info("[Meeting] ⏹ Запись остановлена. Расшифровка запущена в фоновом процессе...")
        return True

    def _save_meeting_audio(self):
        try:
            from core.paths import MEETINGS_DIR, ensure_meetings_dir
            ensure_meetings_dir()

            mic_audio = self.audio_mic.get_audio()
            sys_audio = self.audio_sys.get_audio()
            min_len = min(len(mic_audio), len(sys_audio))
            if min_len > 0:
                mixed_audio = np.clip(mic_audio[:min_len] + sys_audio[:min_len], -1.0, 1.0)
            else:
                mixed_audio = mic_audio if len(mic_audio) > 0 else sys_audio

            if len(mixed_audio) == 0:
                return

            time_str = datetime.datetime.now().strftime("%H-%M-%S")
            base_dir = self.meeting_dir if (self.meeting_dir and os.path.isdir(self.meeting_dir)) else MEETINGS_DIR
            self.current_wav_path = os.path.join(base_dir, f"{time_str}_meeting.wav")

            max_val = np.max(np.abs(mixed_audio))
            if max_val > 0:
                mixed_audio = mixed_audio / max_val * 32767
            else:
                mixed_audio = np.zeros_like(mixed_audio)
            audio_int16 = mixed_audio.astype(np.int16)

            with wave.open(self.current_wav_path, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(audio_int16.tobytes())
            logger.info(f"[Meeting] 💾 Сырое аудио сохранено: {self.current_wav_path}")
        except Exception as e:
            logger.error(f"[Meeting] Ошибка при сохранении аудио: {e}")
            
    def _start_processing_process(self):
        """Запускает воркер в отдельном процессе."""
        try:
            if not self.current_wav_path or not os.path.exists(self.current_wav_path):
                logger.error("[Meeting] WAV файл не найден, обработка невозможна.")
                self.is_processing = False
                return

            # Получаем конфиг для передачи в процесс
            from core.config import load_config
            config_dict = load_config()
            
            prompts_dict = config_dict.get("meeting_prompts", {})
            active_name = config_dict.get("active_meeting_prompt", "По умолчанию")
            prompt_text = prompts_dict.get(active_name, "")

            # Создаем и запускаем процесс
            p = multiprocessing.Process(
                target=_meeting_worker,
                args=(self.current_wav_path, self.file_path, prompt_text, config_dict, self.record_start_time, self.record_end_time),
                daemon=True
            )
            p.start()
            
            # Ждем завершения процесса в потоке
            p.join()
            
            if p.exitcode != 0:
                logger.error(f"[Meeting] ⚠️ Процесс расшифровки завершился аварийно (код {p.exitcode}). "
                             f"Аудио сохранено: {self.current_wav_path}. Попробуйте расшифровать вручную через трей.")
            else:
                logger.info(f"[Meeting] ✅ Процесс расшифровки успешно завершен.")
                
        except Exception as e:
            logger.error(f"[Meeting] Ошибка запуска процесса: {e}")
        finally:
            self.is_processing = False

# --- ФУНКЦИЯ ДЛЯ РУЧНОЙ РАСШИФРОВКИ ЧЕРЕЗ ТРЕЙ ---
def transcribe_meeting_file(wav_path: str, output_txt_path: str, prompt_text: str = "", config_dict: dict = None):
    """Запускает расшифровку файла в отдельном процессе (для кнопки в трее)."""
    if config_dict is None:
        from core.config import load_config
        config_dict = load_config()
        
    logger.info(f"[Meeting] 🚀 Запуск ручного процесса расшифровки: {wav_path}")
    
    # Передаем 0.0 для времени записи, так как это ручная расшифровка старого файла
    p = multiprocessing.Process(
        target=_meeting_worker,
        args=(wav_path, output_txt_path, prompt_text, config_dict, 0.0, 0.0, None),
        daemon=True
    )
    p.start()