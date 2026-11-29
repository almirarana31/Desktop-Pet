from PySide6.QtCore import Property, QPropertyAnimation, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QWidget

from pocket_companion.domain.cosmetics import THEMES

BORDER = 3
GUTTER = 9
PADDING = 12
TEXT_FLAGS = Qt.AlignmentFlag.AlignCenter.value | Qt.TextFlag.TextWordWrap.value


def bubble_placement(pet, size, area):
    """Return an in-bounds position, the pointer edge and its target coordinate."""
    w, h = size.width(), size.height()
    center = pet.center()
    x = max(area.left(), min(center.x() - w // 2, area.right() - w + 1))
    y = max(area.top(), min(center.y() - h // 2, area.bottom() - h + 1))
    gap = 3
    for side, px, py in (
        ("bottom", x, pet.top() - h - gap),
        ("top", x, pet.bottom() + gap + 1),
        ("right", pet.left() - w - gap, y),
        ("left", pet.right() + gap + 1, y),
    ):
        rect = QRect(px, py, w, h)
        if area.contains(rect) and not rect.intersects(pet):
            return rect, side, center.x() - px if side in ("top", "bottom") else center.y() - py
    return None


class SpeechBubble(QWidget):
    def __init__(self, *, desktop=False):
        super().__init__()
        self.theme = "strawberry"
        self.message = ""
        self.edge = "bottom"
        self.tip = None
        self.opacity = 1.0
        self.limited = False
        self.blocks = []
        self.fade = QPropertyAnimation(self, b"reveal", self)
        self.fade.finished.connect(self.finish_fade)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if desktop:
            self.setWindowFlags(
                Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowTransparentForInput
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    @Property(float)
    def reveal(self):
        return self.opacity

    @reveal.setter
    def reveal(self, value):
        self.opacity = value
        self.update()

    def configure(self, message, settings, max_width=290, max_height=1000):
        font = QFont("Segoe UI", settings.bubble_text_size)
        title, separator, detail = message.partition("\n")
        bold = QFont(font)
        bold.setBold(True)
        content = ((title, bold), (detail, font)) if separator else ((message, font),)
        previous = self.message, self.theme, self.font(), self.size()
        self.message, self.theme = message, settings.theme
        self.setFont(font)
        margin = (GUTTER + PADDING) * 2
        width = min(max_width - margin, max(64, *(QFontMetrics(style).horizontalAdvance(line)
                                                   for text, style in content for line in text.split("\n"))))
        self.blocks = [
            (text, style, QFontMetrics(style).boundingRect(QRect(0, 0, max(1, width), 2000), TEXT_FLAGS, text).height())
            for text, style in content
        ]
        height = sum(block[2] for block in self.blocks) + 4 * (len(self.blocks) - 1)
        size = QSize(max(1, width) + margin, height + margin)
        self.limited = width <= 0 or size.height() > max_height
        self.setFixedSize(size)
        if previous != (self.message, self.theme, self.font(), self.size()):
            self.setAccessibleName(message)
            self.update()

    def aim(self, side, tip):
        if (self.edge, self.tip) != (side, tip):
            self.edge, self.tip = side, tip
            self.update()

    def present(self, reduced=False):
        was_visible = self.isVisible()
        self.fade.stop()
        self.show()
        if reduced:
            self.reveal = 1.0
        elif not was_visible:
            self.reveal = 0.0
            self.animate_to(1.0, 140)
        elif self.opacity < 1:
            self.animate_to(1.0, 120)

    def animate_to(self, opacity, duration):
        self.fade.setStartValue(self.opacity)
        self.fade.setEndValue(opacity)
        self.fade.setDuration(duration)
        self.fade.start()

    def dismiss(self, reduced=False):
        if not self.isVisible():
            return
        if reduced:
            self.hide()
        else:
            self.fade.stop()
            self.animate_to(0.0, 175)

    def finish_fade(self):
        if self.opacity == 0:
            self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setOpacity(self.opacity)
        _, _, card, ink, _, _ = THEMES[self.theme]
        fill = QColor("#fff8eb" if self.theme == "strawberry" else card)
        edge = QColor("#262129" if self.theme != "midnight" else "#e5d4ef")
        box = self.rect().adjusted(GUTTER, GUTTER, -GUTTER, -GUTTER)
        painter.fillRect(box.adjusted(BORDER, 0, -BORDER, 0), edge)
        painter.fillRect(box.adjusted(0, BORDER, 0, -BORDER), edge)
        painter.fillRect(box.adjusted(BORDER, BORDER, -BORDER, -BORDER), fill)
        horizontal = self.edge in ("bottom", "top")
        span = box.width() if horizontal else box.height()
        start = box.x() if horizontal else box.y()
        tip = max(start + 12, min(start + span - 13, self.tip if self.tip is not None else start + span // 2))
        painter.save()
        if self.edge == "bottom":
            painter.translate(tip, box.bottom() + 1)
        elif self.edge == "top":
            painter.translate(tip, box.top())
            painter.rotate(180)
        elif self.edge == "right":
            painter.translate(box.right() + 1, tip)
            painter.rotate(-90)
        else:
            painter.translate(box.left(), tip)
            painter.rotate(90)
        painter.fillRect(-7, -BORDER, 14, BORDER * 2, edge)
        painter.fillRect(-4, BORDER, 8, BORDER, edge)
        painter.fillRect(-2, BORDER * 2, 4, BORDER, edge)
        painter.fillRect(-4, -BORDER, 8, BORDER * 2, fill)
        painter.fillRect(-1, BORDER, 2, BORDER, fill)
        painter.restore()
        painter.setPen(QColor(ink))
        content = box.adjusted(PADDING, PADDING, -PADDING, -PADDING)
        y = content.top()
        for text, font, height in self.blocks:
            painter.setFont(font)
            painter.drawText(QRect(content.left(), y, content.width(), height), TEXT_FLAGS, text)
            y += height + 4
