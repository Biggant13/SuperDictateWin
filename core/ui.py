import time
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QTimer, QPoint, QRect
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath


class RecordingOverlay(QWidget):
    WIDTH = 250
    HEIGHT = 56
    PADDING = 10
    NUM_SEGMENTS = 16
    SEGMENT_GAP = 2

    COLOR_BG        = QColor("#1e1e1e")
    COLOR_DOT_REC   = QColor("#ff4444")
    COLOR_DOT_PROC  = QColor("#ffaa00")
    COLOR_TEXT      = QColor("#ffffff")
    COLOR_TEXT_DIM  = QColor("#888888")
    COLOR_BAR_BG    = QColor("#2b2b2b")
    COLOR_SEG_LOW   = QColor("#4caf50")
    COLOR_SEG_MID   = QColor("#ffc107")
    COLOR_SEG_HIGH  = QColor("#f44336")

    def __init__(self, is_recording_cb, is_processing_cb, position,
                 level_cb=None, elapsed_cb=None, source_cb=None,
                 initial_x=None, initial_y=None, on_pos_change_cb=None,
                 on_screenshot_cb=None, show_camera_cb=None):
        super().__init__()
        self.is_recording_cb = is_recording_cb
        self.is_processing_cb = is_processing_cb
        self.level_cb = level_cb
        self.elapsed_cb = elapsed_cb
        self.source_cb = source_cb
        self.on_pos_change_cb = on_pos_change_cb
        self._on_screenshot_cb = on_screenshot_cb
        self._show_camera_cb = show_camera_cb or (lambda: False)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(self.WIDTH, self.HEIGHT)

        self._bg_alpha = 220
        self._active_count = -1
        self._last_timer_str = ""
        self._is_dragging = False
        self._drag_pos = QPoint()

        # Кнопка камеры
        self._camera_rect = None              # QRect в координатах виджета
        self._camera_success_until = 0.0      # время, до которого рисуем ✓

        self._update_position(initial_x, initial_y)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(50)

        self.hide()

    def _update_position(self, x, y):
        screen = QApplication.primaryScreen().geometry()
        if x is not None and y is not None:
            if x < 0 or x > screen.width() - 50 or y < 0 or y > screen.height() - 50:
                x = (screen.width() - self.WIDTH) // 2
                y = screen.height() - self.HEIGHT - 80
        else:
            x = (screen.width() - self.WIDTH) // 2
            y = screen.height() - self.HEIGHT - 80
        self.move(int(x), int(y))

    # --- Публичный API для main.py ---
    def show_screenshot_ok(self, duration_ms: int = 2000):
        """Показать зелёную галочку на месте камеры (после скриншота)."""
        self._camera_success_until = time.time() + duration_ms / 1000.0
        self.update()

    # --- Отрисовка иконок ---
    def _draw_camera_icon(self, painter, rect: QRect):
        r = rect
        w, h = r.width(), r.height()

        body_w = int(w * 0.85)
        body_h = int(h * 0.55)
        body_x = r.left() + (w - body_w) // 2
        body_y = r.bottom() - body_h
        body = QRect(body_x, body_y, body_w, body_h)

        bump_w = int(w * 0.30)
        bump_h = int(h * 0.20)
        bump_x = r.left() + (w - bump_w) // 2
        bump_y = body_y - bump_h
        bump = QRect(bump_x, bump_y, bump_w, bump_h)

        painter.setBrush(QColor(90, 90, 90))
        painter.setPen(QPen(QColor(220, 220, 220), 1))
        painter.drawRoundedRect(body, 2, 2)
        painter.drawRect(bump)

        cx, cy = body.center().x(), body.center().y()
        r_outer = max(3, min(body_w, body_h) // 3)
        painter.setBrush(QColor(30, 30, 30))
        painter.setPen(QPen(QColor(200, 200, 200), 1))
        painter.drawEllipse(cx - r_outer, cy - r_outer, r_outer * 2, r_outer * 2)

        r_inner = max(2, r_outer // 2)
        painter.setBrush(QColor(255, 80, 80))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(cx - r_inner, cy - r_inner, r_inner * 2, r_inner * 2)

    def _draw_checkmark(self, painter, rect: QRect):
        pen = QPen(QColor(76, 175, 80), 3)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        x0, y0 = rect.left(), rect.top()
        w, h = rect.width(), rect.height()
        p1 = QPoint(int(x0 + w * 0.20), int(y0 + h * 0.55))
        p2 = QPoint(int(x0 + w * 0.42), int(y0 + h * 0.78))
        p3 = QPoint(int(x0 + w * 0.80), int(y0 + h * 0.25))
        painter.drawLine(p1, p2)
        painter.drawLine(p2, p3)

    # --- Отрисовка ---
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 1. Фон
        painter.setBrush(self.COLOR_BG)
        painter.setPen(Qt.NoPen)
        painter.setOpacity(self._bg_alpha / 255.0)
        painter.drawRoundedRect(0, 0, self.WIDTH, self.HEIGHT, 8, 8)
        painter.setOpacity(1.0)

        # 2. Точка и текст
        is_proc = self.is_processing_cb()
        is_rec = self.is_recording_cb()

        dot_color = self.COLOR_DOT_PROC if is_proc else self.COLOR_DOT_REC
        painter.setBrush(dot_color)
        painter.drawEllipse(self.PADDING, 8, 12, 12)

        text = "Перевожу в текст" if is_proc else "REC"
        if is_rec and self.source_cb:
            src = self.source_cb()
            if src == "micro": text = "REC Micro"
            elif src == "system": text = "REC System"

        painter.setPen(self.COLOR_TEXT)
        painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
        painter.drawText(self.PADDING + 18, 18, text)

        # 3. Кнопка камеры (только если show_camera_cb() == True)
        show_camera = bool(self._show_camera_cb()) and self._on_screenshot_cb is not None
        camera_size = 22
        cam_x = self.WIDTH - self.PADDING - camera_size   # 218
        cam_y = 4
        if show_camera:
            self._camera_rect = QRect(cam_x, cam_y, camera_size, camera_size)
        else:
            self._camera_rect = None

        # 4. Таймер (с учётом места под камеру)
        elapsed = 0.0
        if self.elapsed_cb:
            try: elapsed = float(self.elapsed_cb() or 0.0)
            except: pass
        total = max(0, int(elapsed))
        timer_str = f"{total // 60}:{total % 60:02d}"

        painter.setFont(QFont("Consolas", 11, QFont.Bold))
        fm = painter.fontMetrics()
        timer_right = self.WIDTH - self.PADDING
        if show_camera:
            timer_right -= (camera_size + 4)
        painter.drawText(timer_right - fm.horizontalAdvance(timer_str), 18, timer_str)

        # 5. Камера или галочка
        if show_camera:
            if time.time() < self._camera_success_until:
                self._draw_checkmark(painter, self._camera_rect)
            else:
                self._draw_camera_icon(painter, self._camera_rect)

        # 6. VU-метр
        bar_left = self.PADDING
        bar_right = self.WIDTH - self.PADDING
        total_w = bar_right - bar_left
        seg_w = (total_w - (self.NUM_SEGMENTS - 1) * self.SEGMENT_GAP) / self.NUM_SEGMENTS

        level = 0.0
        if is_rec and self.level_cb:
            try: level = max(0.0, min(1.0, float(self.level_cb() or 0.0)))
            except: pass
        active_segs = int(round(level * self.NUM_SEGMENTS)) if is_rec else 0

        painter.setPen(Qt.NoPen)
        for i in range(self.NUM_SEGMENTS):
            x0 = bar_left + i * (seg_w + self.SEGMENT_GAP)
            ratio = i / (self.NUM_SEGMENTS - 1)
            if i < active_segs:
                color = (self.COLOR_SEG_LOW if ratio < 0.6
                         else (self.COLOR_SEG_MID if ratio < 0.85 else self.COLOR_SEG_HIGH))
            else:
                color = self.COLOR_BAR_BG
            painter.setBrush(color)
            painter.drawRect(int(x0), 30, int(seg_w), 14)

    def _poll(self):
        try:
            processing = self.is_processing_cb()
            recording = self.is_recording_cb()

            if processing or recording:
                if not self.isVisible():
                    self.show()
                    self.raise_()
            else:
                if self.isVisible():
                    self.hide()

            if self.isVisible():
                self.update()
        except Exception:
            pass

    # --- Мышь: сначала hit-test по камере, потом перетаскивание ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._camera_rect is not None and self._camera_rect.contains(event.position().toPoint()):
                if self._on_screenshot_cb is not None:
                    try:
                        self._on_screenshot_cb()
                    except Exception:
                        pass
                event.accept()
                return

            self._is_dragging = True
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._is_dragging and event.buttons() == Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._is_dragging = False
            if self.on_pos_change_cb:
                self.on_pos_change_cb(self.x(), self.y())
            event.accept()