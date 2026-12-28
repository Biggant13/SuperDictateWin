import os
import threading
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QProgressBar, QMessageBox, QApplication,
)
from PySide6.QtCore import Signal, QObject

from core import updater
from core.version import __version__


class _Bridge(QObject):
    check_done = Signal(dict)
    progress = Signal(int, int)
    download_done = Signal(str)
    error = Signal(str)


class UpdateDialog(QDialog):
    def __init__(self, on_install_cb=None):
        super().__init__()
        self.on_install_cb = on_install_cb
        self.setWindowTitle("Проверка обновлений")
        self.resize(560, 500)
        self.setStyleSheet("""
            QDialog { background-color: #1e1e1e; color: #eee; }
            QLabel { color: #eee; }
            QTextEdit { background: #2a2a2a; color: #ddd; border: 1px solid #444; }
            QProgressBar { color: #eee; }
        """)

        self.bridge = _Bridge()
        self.bridge.check_done.connect(self._on_check)
        self.bridge.progress.connect(self._on_progress)
        self.bridge.download_done.connect(self._on_download_done)
        self.bridge.error.connect(self._on_error)

        self.info = None
        self.installer_path = None

        root = QVBoxLayout(self)
        self.lbl_current = QLabel(f"Текущая версия: <b>{__version__}</b>")
        root.addWidget(self.lbl_current)

        self.lbl_status = QLabel("Проверка...")
        self.lbl_status.setStyleSheet("color: #aaa; font-style: italic;")
        root.addWidget(self.lbl_status)

        self.txt_notes = QTextEdit()
        self.txt_notes.setReadOnly(True)
        self.txt_notes.setPlaceholderText("Описание изменений появится здесь")
        root.addWidget(self.txt_notes)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        btns = QHBoxLayout()
        self.btn_check = QPushButton("Проверить ещё раз")
        self.btn_check.clicked.connect(self._check)
        btns.addWidget(self.btn_check)
        btns.addStretch()
        self.btn_install = QPushButton("Скачать и установить")
        self.btn_install.setEnabled(False)
        self.btn_install.clicked.connect(self._download_and_install)
        btns.addWidget(self.btn_install)
        self.btn_close = QPushButton("Закрыть")
        self.btn_close.clicked.connect(self.accept)
        btns.addWidget(self.btn_close)
        root.addLayout(btns)

        self._check()

    def _check(self):
        self.lbl_status.setText("Проверка...")
        self.lbl_status.setStyleSheet("color: #aaa; font-style: italic;")
        self.btn_install.setEnabled(False)
        self.btn_check.setEnabled(False)

        def worker():
            result = updater.check_for_update()
            self.bridge.check_done.emit(result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_check(self, result):
        self.btn_check.setEnabled(True)

        if result.get("error"):
            self.lbl_status.setText(f"⚠ {result['error']}")
            self.lbl_status.setStyleSheet("color: #f44336;")
            return

        if result.get("up_to_date"):
            self.lbl_status.setText(
                f"✓ Установлена последняя версия ({result.get('version', __version__)})"
            )
            self.lbl_status.setStyleSheet("color: #4caf50;")
            return

        self.info = result
        latest = result.get("version")
        self.lbl_status.setText(f"Доступна новая версия: <b>{latest}</b>")
        self.lbl_status.setStyleSheet("color: #ffc107;")
        self.txt_notes.setPlainText(result.get("notes") or "(описание отсутствует)")

        if result.get("installer_url"):
            self.btn_install.setEnabled(True)
        else:
            self.lbl_status.setText(
                f"Версия {latest} есть, но установщик не найден в релизе. "
                f"Скачайте вручную: {result.get('html_url')}"
            )
            self.lbl_status.setStyleSheet("color: #ff9800;")

    def _download_and_install(self):
        if not self.info or not self.info.get("installer_url"):
            return

        url = self.info["installer_url"]
        filename = url.rsplit("/", 1)[-1]
        self.installer_path = updater.temp_installer_path(filename)
        expected_size = int(self.info.get("installer_size") or 0)

        self.btn_install.setEnabled(False)
        self.btn_check.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.lbl_status.setText("Скачивание...")
        self.lbl_status.setStyleSheet("color: #aaa;")

        def worker():
            try:
                def cb(d, t):
                    self.bridge.progress.emit(d, t)
                updater.download_file(url, self.installer_path, cb)
                actual = os.path.getsize(self.installer_path)
                if expected_size and actual != expected_size:
                    raise RuntimeError(
                        f"Размер не совпадает: {actual} ≠ {expected_size}"
                    )
                self.bridge.download_done.emit(self.installer_path)
            except Exception as e:
                self.bridge.error.emit(str(e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_progress(self, downloaded, total):
        if total > 0:
            pct = int(downloaded * 100 / total)
            self.progress.setValue(pct)
            mb_d = downloaded / (1024 * 1024)
            mb_t = total / (1024 * 1024)
            self.lbl_status.setText(f"Скачивание... {mb_d:.1f} / {mb_t:.1f} МБ ({pct}%)")

    def _on_download_done(self, path):
        self.progress.setValue(100)
        self.lbl_status.setText("Установщик скачан.")
        self.lbl_status.setStyleSheet("color: #4caf50;")

        reply = QMessageBox.question(
            self, "Установка обновления",
            "Установщик скачан.\n\n"
            "Установить сейчас?\n"
            "Приложение закроется и перезапустится.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            self.lbl_status.setText(f"Установщик сохранён: {path}")
            self.btn_check.setEnabled(True)
            return

        try:
            updater.launch_installer(path)
        except Exception as e:
            self._on_error(f"Не удалось запустить установщик: {e}")
            return

        self.lbl_status.setText("Установщик запущен. Приложение закрывается...")
        if self.on_install_cb:
            self.on_install_cb()
        else:
            QApplication.instance().quit()

    def _on_error(self, msg):
        self.btn_install.setEnabled(True)
        self.btn_check.setEnabled(True)
        self.lbl_status.setText(f"⚠ Ошибка: {msg}")
        self.lbl_status.setStyleSheet("color: #f44336;")


def open_update_dialog(root=None, on_install_cb=None):
    dlg = UpdateDialog(on_install_cb=on_install_cb)
    dlg.exec()