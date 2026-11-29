from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPixmap, QPolygonF
from PySide6.QtWidgets import QLabel, QPushButton

from pocket_companion.domain.cosmetics import THEMES


def apply_theme(app, key):
    _, background, card, ink, accent, edge = THEMES[key]
    dark = key == "midnight"
    on_accent = "#282034" if dark else "#ffffff"
    palette = app.palette()
    for role, color in (
        (QPalette.ColorRole.Window, background), (QPalette.ColorRole.Base, card),
        (QPalette.ColorRole.WindowText, ink), (QPalette.ColorRole.Text, ink),
        (QPalette.ColorRole.ButtonText, ink), (QPalette.ColorRole.Button, card),
        (QPalette.ColorRole.Highlight, accent), (QPalette.ColorRole.HighlightedText, on_accent),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(f"""
        QDialog, QWidget#desktopControls {{ background: {background}; color: {ink}; }}
        QLabel {{ color: {ink}; background: transparent; }}
        QLabel[role="heading"] {{ font-size: 21px; font-weight: 700; }}
        QLabel[role="badge"] {{
            background: {card}; border: 1px solid {edge}; border-radius: 10px; padding: 5px 9px;
        }}
        QFrame#previewCard {{
            border: 1px solid {edge}; border-radius: 18px;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {card}, stop:1 {edge});
        }}
        QPushButton, QLineEdit, QSpinBox, QComboBox {{
            background: {card}; color: {ink}; border: 1px solid {edge};
            border-radius: 9px; padding: 5px 9px; min-height: 18px;
        }}
        QPushButton:hover, QComboBox:hover {{ background: {edge}; border-color: {accent}; }}
        QPushButton:pressed {{ background: {edge}; padding-top: 7px; padding-bottom: 3px; }}
        QPushButton:focus, QLineEdit:focus, QComboBox:focus {{ border-color: {accent}; }}
        QPushButton[primary="true"] {{ background: {accent}; color: {on_accent}; font-weight: 700; }}
        QPushButton:disabled {{ color: {ink}; background: {background}; border-style: dashed; }}
        QProgressBar {{
            background: {card}; border: 1px solid {edge}; border-radius: 8px;
            color: {ink}; text-align: center; min-height: 16px;
        }}
        QProgressBar::chunk {{ background: {edge}; border-radius: 7px; }}
        QTabWidget::pane {{ border: 1px solid {edge}; border-radius: 9px; background: {card}; }}
        QTabBar::tab {{ color: {ink}; background: {background}; padding: 7px 9px; }}
        QTabBar::tab:selected {{ background: {edge}; border-bottom: 2px solid {accent}; }}
        QMenu, QListWidget, QComboBox QAbstractItemView {{
            background: {card}; color: {ink}; border: 1px solid {edge};
        }}
        QMenu::item {{ padding: 5px 20px 5px 8px; border-radius: 6px; }}
        QMenu::item:selected, QListWidget::item:selected {{ background: {accent}; color: {on_accent}; }}
        QListWidget::item {{ padding: 5px; }}
        QMenu::separator {{ height: 1px; background: {edge}; margin: 3px 7px; }}
    """)


def heading(text):
    label = QLabel(text)
    label.setProperty("role", "heading")
    return label


class IllustratedButton(QPushButton):
    def __init__(self, label, artwork, reduced_motion):
        super().__init__(label)
        self.setIcon(icon(artwork))
        self.setIconSize(QSize(16, 16))
        self.reduced_motion = reduced_motion
        self.animation = QPropertyAnimation(self, b"iconSize", self)
        self.animation.setDuration(135)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.pressed.connect(lambda: self.resize_icon(14))
        self.released.connect(lambda: self.resize_icon(19 if self.underMouse() else 16))

    def enterEvent(self, event):
        self.resize_icon(19)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.resize_icon(16)
        super().leaveEvent(event)

    def resize_icon(self, size):
        self.animation.stop()
        if self.reduced_motion():
            self.setIconSize(QSize(16, 16))
            return
        self.animation.setStartValue(self.iconSize())
        self.animation.setEndValue(QSize(size, size))
        self.animation.start()


def icon(kind):
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    colors = {"heart": "#bd527b", "star": "#b78238", "leaf": "#5c947c", "moon": "#8263a6"}
    painter.setBrush(QColor(colors[kind]))
    if kind == "heart":
        shape = QPainterPath(QPointF(10, 17))
        shape.cubicTo(1, 11, 1, 4, 6, 4)
        shape.quadTo(8, 4, 10, 7)
        shape.quadTo(12, 4, 14, 4)
        shape.cubicTo(19, 4, 19, 11, 10, 17)
        painter.drawPath(shape)
    elif kind == "star":
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in (
            (10, 1), (12.5, 7), (19, 7), (14, 11), (16, 18),
            (10, 14), (4, 18), (6, 11), (1, 7), (7.5, 7),
        )]))
    elif kind == "leaf":
        painter.rotate(-25)
        painter.drawEllipse(1, 9, 15, 8)
    else:
        shape = QPainterPath(QPointF(10, 2))
        shape.cubicTo(1, 1, 0, 16, 9, 18)
        shape.quadTo(16, 19, 18, 12)
        shape.quadTo(7, 15, 10, 2)
        painter.drawPath(shape)
    painter.end()
    return QIcon(pixmap)
