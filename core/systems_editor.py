from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                               QListWidget, QListWidgetItem, QPushButton, 
                               QMessageBox, QInputDialog)
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from core.qt_utils import get_qapp

class SystemsEditorDialog(QDialog):
    def __init__(self, current_systems, on_save_callback):
        super().__init__()
        self.systems = current_systems.copy()
        self.on_save_callback = on_save_callback

        self.setWindowTitle("Словарь систем и проектов")
        self.resize(400, 500)
        self.setStyleSheet("""
            QDialog { background-color: #1e1e1e; }
            QLabel { color: #cccccc; font-family: 'Segoe UI'; font-size: 13px; }
            QListWidget { 
                background-color: #252525; color: #ffffff; border: 1px solid #333; 
                border-radius: 4px; padding: 5px; font-family: 'Segoe UI'; font-size: 13px;
            }
            QListWidget::item { padding: 5px; border-radius: 3px; }
            QListWidget::item:selected { background-color: #3a3a3a; color: #ffa726; font-weight: bold; }
            QPushButton { 
                background-color: #2d2d2d; color: white; border: 1px solid #444; 
                border-radius: 4px; padding: 6px 12px; font-family: 'Segoe UI';
            }
            QPushButton:hover { background-color: #3a3a3a; }
            QPushButton#btn_new { border-color: #2196f3; }
            QPushButton#btn_new:hover { background-color: #1e3a5f; }
            QPushButton#btn_del { border-color: #f44336; }
            QPushButton#btn_del:hover { background-color: #5f1e1e; }
            QPushButton#btn_save { 
                background-color: #4CAF50; color: white; border: none; font-weight: bold; font-size: 14px;
            }
            QPushButton#btn_save:hover { background-color: #45a049; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Слова, которые нужно скрывать (названия проектов, систем, компаний):"))

        self.list_widget = QListWidget()
        self.refresh_list()
        layout.addWidget(self.list_widget)

        # Кнопки
        btn_layout = QHBoxLayout()
        
        self.btn_add = QPushButton("➕ Добавить")
        self.btn_add.setObjectName("btn_new")
        self.btn_add.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_add.clicked.connect(self.add_item)
        
        self.btn_del = QPushButton("🗑 Удалить")
        self.btn_del.setObjectName("btn_del")
        self.btn_del.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_del.clicked.connect(self.delete_item)
        
        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_del)
        layout.addLayout(btn_layout)

        self.btn_save = QPushButton("💾 Сохранить")
        self.btn_save.setObjectName("btn_save")
        self.btn_save.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_save.setMinimumHeight(35)
        self.btn_save.clicked.connect(self.save_and_close)
        layout.addWidget(self.btn_save)

    def refresh_list(self):
        self.list_widget.clear()
        for item in sorted(self.systems):
            self.list_widget.addItem(item)

    def add_item(self):
        text, ok = QInputDialog.getText(self, "Добавить", "Введите название проекта или системы:")
        if ok and text.strip():
            new_item = text.strip()
            if new_item.lower() not in [s.lower() for s in self.systems]:
                self.systems.append(new_item)
                self.refresh_list()
            else:
                QMessageBox.warning(self, "Внимание", "Такое слово уже есть в списке.")

    def delete_item(self):
        selected = self.list_widget.currentItem()
        if selected:
            item_text = selected.text()
            self.systems.remove(item_text)
            self.refresh_list()

    def save_and_close(self):
        self.on_save_callback(self.systems)
        self.accept()

def open_systems_window(root, current_systems, on_save_callback):
    app = get_qapp()
    dialog = SystemsEditorDialog(current_systems, on_save_callback)
    dialog.exec()