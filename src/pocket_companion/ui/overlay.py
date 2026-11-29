from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QWidget

from pocket_companion.domain.simulation import State


def pixel_heart():
    rows = (".##.##.", "#######", ".#####.", "..###..", "...#...")
    art = QImage(7, 5, QImage.Format.Format_ARGB32)
    art.fill(Qt.GlobalColor.transparent)
    for y, row in enumerate(rows):
        for x, token in enumerate(row):
            if token == "#":
                art.setPixelColor(x, y, QColor("#e87599"))
    return QPixmap.fromImage(art.scaled(14, 10))


class Overlay(QWidget):
    clicked = Signal()
    menu_requested = Signal(QPoint)
    dragged = Signal(QPoint, QPoint)
    dropped = Signal()

    def __init__(self, assets, settings):
        super().__init__()
        self.assets = assets
        self.state = State.IDLE
        self.frame_index = 0
        self.left = False
        self.low = False
        self.press = None
        self.offset = QPoint()
        self.dragging = False
        self.heart = pixel_heart()
        self.heart_mask = QRegion(self.heart.mask())
        self.mask_key = None
        self.sprite_mask = QRegion()
        self.heart_frame = 0
        self.heart_intensity = 1
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("Pocket Companion desktop pet")
        self.configure(settings)

    def configure(self, settings):
        self.settings = settings
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        if settings.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if flags != self.windowFlags():
            visible = self.isVisible()
            position = self.pos()
            self.setWindowFlags(flags)
            self.move(position)
            if visible:
                self.show()
        self.setFixedSize(settings.size, settings.size)
        self.update_art()

    def display(self, state, frame, left, low):
        changed = bool(self.heart_frame)
        if self.heart_frame:
            self.heart_frame = (self.heart_frame + 1) % 10
        if (state, frame, left, low) != (self.state, self.frame_index, self.left, self.low):
            self.state, self.frame_index, self.left, self.low = state, frame, left, low
            changed = True
        if changed:
            self.update_art()

    def heart_positions(self):
        if not self.heart_frame:
            return []
        size, frame = self.width(), self.heart_frame
        positions = [QPoint(size // 5, max(0, size // 3 - frame * 2))]
        if self.heart_intensity >= 1:
            positions.append(QPoint(size * 3 // 4, max(0, size // 3 - frame)))
        if self.heart_intensity >= 1.35:
            positions.append(QPoint(size // 2, max(0, size // 4 - frame * 2)))
        return positions

    def update_art(self):
        logical = self.assets.frame(self.state, self.frame_index, self.width(), 1, self.left, self.settings)
        key = logical.cacheKey(), self.devicePixelRatioF() != 1
        if self.mask_key != key:
            self.mask_key = key
            original = QRegion(logical.mask())
            self.sprite_mask = QRegion(original)
            if key[1]:
                for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    self.sprite_mask |= original.translated(x, y)
        mask = QRegion(self.sprite_mask)
        if self.low:
            mask |= QRegion(QRect(self.width() - 18, 7, 11, 11))
        for position in self.heart_positions():
            mask |= self.heart_mask.translated(position)
        if self.mask() != mask:
            self.setMask(mask)
        self.update()

    def resizeEvent(self, event):
        self.update_art()
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        pixmap = self.assets.frame(self.state, self.frame_index, self.width(), self.devicePixelRatioF(),
                                   self.left, self.settings)
        if not pixmap.isNull():
            painter.drawPixmap(0, 0, pixmap)
        if self.low:
            painter.fillRect(self.width() - 18, 7, 11, 11, QColor("#ffe07e"))
            painter.setPen(QColor("#3b293c"))
            painter.drawText(self.width() - 15, 16, "!")
        if self.heart_frame:
            painter.setOpacity((10 - self.heart_frame) / 9)
            for position in self.heart_positions():
                painter.drawPixmap(position, self.heart)

    def hearts(self, intensity=1):
        if not self.settings.reduced_motion and not self.settings.quiet:
            self.heart_intensity = intensity
            self.heart_frame = 1
            self.update_art()

    def mousePressEvent(self, event):
        if not self.mask().contains(event.position().toPoint()):
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.press = event.globalPosition().toPoint()
            self.offset = self.press - self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.menu_requested.emit(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event):
        if self.press is None:
            return
        point = event.globalPosition().toPoint()
        if self.dragging or (point - self.press).manhattanLength() >= QApplication.startDragDistance():
            self.dragging = True
            self.dragged.emit(point - self.offset, point)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.press is None:
            return
        dragging = self.dragging
        self.clear_press()
        if dragging:
            self.dropped.emit()
        else:
            self.clicked.emit()

    def clear_press(self):
        self.press = None
        self.dragging = False
        self.unsetCursor()

    def hideEvent(self, event):
        self.clear_press()
        self.heart_frame = 0
        self.update_art()
        super().hideEvent(event)
