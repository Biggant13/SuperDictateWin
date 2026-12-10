import logging
import sys
import os
from core.config import BASE_DIR

LOG_FILE = os.path.join(BASE_DIR, "superdictate.log")

class StreamToLogger:
    def __init__(self, logger, log_level=logging.INFO):
        self.logger = logger
        self.log_level = log_level
        self.linebuf = ''

    def write(self, buf):
        for line in buf.rstrip().splitlines():
            self.logger.log(self.log_level, line.rstrip())

    def flush(self):
        pass

def setup_logger():
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # Очищаем старые обработчики, чтобы избежать дублирования
    if logger.hasHandlers():
        logger.handlers.clear()
        
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    # 1. Файловый обработчик (delay=True, чтобы не блокировать файл)
    file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8', delay=True)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 2. Консольный обработчик (пишет напрямую в стандартный вывод)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # --- УБРАЛИ ПОДМЕНУ sys.stdout! ---
    # Теперь print() будет писать в консоль как обычно, а logger.info() — в файл и консоль.

    return logger

def open_log_file():
    if os.path.exists(LOG_FILE):
        os.startfile(LOG_FILE)