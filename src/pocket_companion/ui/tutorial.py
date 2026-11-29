from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFormLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from pocket_companion.ui.theme import heading


class Tutorial(QDialog):
    def __init__(self, name=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Getting started")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.addWidget(heading("Meet your Pocket Companion" if name is not None else "Getting started"))
        if name is not None:
            self.name = QLineEdit(name)
            self.name.setAccessibleName("Pet name")
            self.name.setMaxLength(24)
            self.name.selectAll()
            self.name.setFocus()
            layout.addWidget(QLabel("Name your pet"))
            layout.addWidget(self.name)

        controls = QFormLayout()
        controls.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for gesture, instructions in (
            ("Click", "Open care and feed, pet, or play with your companion."),
            ("Drag the pet", "Move it to another spot on your desktop."),
            ("Pet Size", "Choose a size in the pet menu or on the wardrobe’s Desktop tab."),
            ("Right-click or use the tray", "Open the wardrobe or focus timer, hide the pet, or quit."),
        ):
            text = QLabel(instructions)
            text.setWordWrap(True)
            controls.addRow(gesture, text)
        layout.addLayout(controls)
        closing = QPushButton("Meet my pet" if name is not None else "Got it")
        closing.setProperty("primary", True)
        closing.setDefault(True)
        closing.clicked.connect(self.accept)
        if name is not None:
            self.name.textChanged.connect(lambda text: closing.setEnabled(bool(text.strip())))
        layout.addWidget(closing, alignment=Qt.AlignmentFlag.AlignRight)
        self.resize(460, self.sizeHint().height())
