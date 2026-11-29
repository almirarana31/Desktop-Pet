from math import ceil

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
    QProgressBar, QPushButton, QSpinBox, QVBoxLayout,
)
from pocket_companion.ui.theme import IllustratedButton, heading, icon


class PetPanel(QDialog):
    def __init__(self, care, open_focus, open_wardrobe, reduced_motion):
        super().__init__()
        self.setWindowTitle("Pocket Companion")
        self.setWindowFlag(Qt.WindowType.Tool)
        self.resize(306, 320)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        self.title = heading("")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.title)
        self.summary = QLabel()
        self.summary.setProperty("role", "badge")
        layout.addWidget(self.summary)
        self.bars = {}
        grid = QGridLayout()
        for index, stat in enumerate(("fullness", "happiness", "energy", "affection")):
            label = QLabel(stat.capitalize())
            emblem = QLabel()
            emblem.setPixmap(icon(("leaf", "star", "moon", "heart")[index]).pixmap(18, 18))
            bar = QProgressBar()
            bar.setAccessibleName(stat.capitalize())
            bar.setRange(0, 100)
            grid.addWidget(emblem, index, 0)
            grid.addWidget(label, index, 1)
            grid.addWidget(bar, index, 2)
            self.bars[stat] = bar
        layout.addLayout(grid)
        actions = QGridLayout()
        self.buttons = {}
        for index, (action, label, hint) in enumerate((
            ("feed", "Feed", "Restore 20 fullness"),
            ("pet", "Pet", "Add 8 happiness and 2 affection"),
            ("play", "Play", "Spend 10 energy to add happiness and affection"),
            ("sleep", "Sleep", "Toggle rest to restore energy"),
        )):
            button = IllustratedButton(label, ("leaf", "heart", "star", "moon")[index], reduced_motion)
            button.setToolTip(hint)
            button.clicked.connect(lambda checked=False, key=action: care(key))
            actions.addWidget(button, index // 2, index % 2)
            self.buttons[action] = button
        layout.addLayout(actions)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        focus = QPushButton("Focus timer…")
        focus.setProperty("primary", True)
        focus.clicked.connect(open_focus)
        shortcuts = QHBoxLayout()
        wardrobe = QPushButton("Wardrobe…")
        wardrobe.clicked.connect(open_wardrobe)
        shortcuts.addWidget(wardrobe)
        shortcuts.addWidget(focus)
        layout.addLayout(shortcuts)

    def refresh(self, pet):
        self.title.setText(pet.name)
        self.summary.setText(f"Level {pet.level}  ·  {pet.coins} coins")
        for name, bar in self.bars.items():
            bar.setValue(round(getattr(pet, name)))
        self.buttons["sleep"].setText("Wake" if pet.sleeping else "Sleep")


class FocusPanel(QDialog):
    def __init__(self, focus, transition):
        super().__init__()
        self.focus = focus
        self.transition = transition
        self.setWindowTitle("Focus timer")
        self.setWindowFlag(Qt.WindowType.Tool)
        self.resize(310, 250)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        self.time = QLabel()
        self.time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = self.time.font()
        font.setPointSize(30)
        self.time.setFont(font)
        layout.addWidget(self.time)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)
        self.presets = QHBoxLayout()
        self.choices = []
        for minutes in (15, 25, 50):
            button = QPushButton(f"{minutes} min")
            button.clicked.connect(lambda checked=False, value=minutes: self.duration.setValue(value))
            self.presets.addWidget(button)
            self.choices.append(button)
        layout.addLayout(self.presets)
        self.duration = QSpinBox()
        self.duration.setRange(1, 120)
        self.duration.setValue(25)
        self.duration.setSuffix(" min")
        self.duration.setAccessibleName("Focus duration in minutes")
        layout.addWidget(self.duration)
        actions = QHBoxLayout()
        self.main = QPushButton()
        self.main.setProperty("primary", True)
        self.main.clicked.connect(self.advance)
        self.cancel = QPushButton("Cancel session")
        self.cancel.clicked.connect(self.ask_cancel)
        actions.addWidget(self.main)
        actions.addWidget(self.cancel)
        layout.addLayout(actions)
        self.history = QLabel()
        layout.addWidget(self.history)
        self.duration.valueChanged.connect(self.refresh)
        self.refresh()

    def advance(self):
        status = self.focus.data.status
        if status == "idle":
            self.transition("start", self.duration.value())
        else:
            self.transition("pause" if status == "running" else "resume")

    def ask_cancel(self):
        if QMessageBox.question(self, "Cancel focus session?", "End this session without a reward?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.transition("cancel")

    def refresh(self):
        data = self.focus.data
        idle = data.status == "idle"
        seconds = self.duration.value() * 60 if idle else ceil(self.focus.remaining())
        minutes, seconds = divmod(seconds, 60)
        self.time.setText(f"{minutes:02}:{seconds:02}")
        self.status.setText({"idle": "Ready to focus", "running": "Focusing", "paused": "Paused"}[data.status])
        self.main.setText({"idle": "Start", "running": "Pause", "paused": "Resume"}[data.status])
        self.cancel.setEnabled(not idle)
        self.duration.setEnabled(idle)
        for button in self.choices:
            button.setEnabled(idle)
        self.history.setText(f"Completed  {data.completed_count} sessions · {data.completed_minutes} min")
