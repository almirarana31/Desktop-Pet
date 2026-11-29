from dataclasses import replace
from time import monotonic

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout,
    QGraphicsDropShadowEffect, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QStyledItemDelegate, QStyle,
    QTabWidget, QVBoxLayout, QWidget,
)

from pocket_companion.domain.cosmetics import (
    EAR_COLORS, EYES, EXPRESSIONS, FURS, ITEMS, PATTERNS, PERSONALITIES, SECONDARY, SLOTS, SPECIES,
    THEMES, available_coats, equipment_for,
)
from pocket_companion.domain.simulation import State
from pocket_companion.services.storage import ACCESSORY_OFFSET_LIMIT, MAX_PET_SIZE, PET_SIZES, Settings
from pocket_companion.ui.animation import Animation
from pocket_companion.ui.speech import SpeechBubble
from pocket_companion.ui.theme import heading

TILE_DETAILS = Qt.ItemDataRole.UserRole + 1


class AccessoryTile(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(130, 97)

    def paint(self, painter, option, index):
        title, status = index.data(TILE_DETAILS)
        rect = option.rect.adjusted(3, 3, -3, -3)
        palette = option.palette
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        painter.setBrush(palette.highlight() if selected else palette.button())
        painter.setPen(palette.highlight().color() if option.state & QStyle.StateFlag.State_HasFocus
                       else palette.mid().color())
        painter.drawRoundedRect(rect, 7, 7)
        art = rect.adjusted(6, 5, -6, -(rect.height() - 32))
        index.data(Qt.ItemDataRole.DecorationRole).paint(painter, art)
        painter.setPen(palette.highlightedText().color() if selected else palette.buttonText().color())
        name = rect.adjusted(6, 32, -6, -22)
        painter.drawText(name, Qt.AlignmentFlag.AlignCenter.value | Qt.TextFlag.TextWordWrap.value, title)
        font = painter.font()
        font.setPointSizeF(max(8, font.pointSizeF() - 1))
        painter.setFont(font)
        painter.drawText(rect.adjusted(5, rect.height() - 22, -5, -4), Qt.AlignmentFlag.AlignCenter, status)
        painter.restore()


class PetSizeControl(QWidget):
    changed = Signal()

    def __init__(self, size):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.preset = QComboBox()
        self.preset.setAccessibleName("Pet size preset")
        layout.addWidget(self.preset)
        self.indicator = QLabel()
        layout.addWidget(self.indicator)
        row = QHBoxLayout()
        self.decrease = QPushButton("Decrease Size")
        self.increase = QPushButton("Increase Size")
        self.reset = QPushButton("Reset Size")
        for button in (self.decrease, self.increase, self.reset):
            row.addWidget(button)
        layout.addLayout(row)
        self.decrease.clicked.connect(lambda: self.setValue(max(n for n in PET_SIZES if n < self.value())))
        self.increase.clicked.connect(lambda: self.setValue(min(n for n in PET_SIZES if n > self.value())))
        self.reset.clicked.connect(lambda: self.setValue(96))
        self.setValue(size)
        self.preset.currentIndexChanged.connect(self.refresh)

    def value(self):
        return self.preset.currentData()

    def setValue(self, size):
        self.preset.blockSignals(True)
        self.preset.clear()
        for value, label in PET_SIZES.items():
            self.preset.addItem(label, value)
        if size not in PET_SIZES:
            self.preset.addItem(f"Saved custom size · {size} px", size)
        self.preset.setCurrentIndex(self.preset.findData(size))
        self.preset.blockSignals(False)
        self.refresh()

    def refresh(self):
        size = self.value()
        self.indicator.setText(f"{size} px · {size / 96:.0%}")
        self.decrease.setEnabled(size > min(PET_SIZES))
        self.increase.setEnabled(size < max(PET_SIZES))
        self.reset.setEnabled(size != 96)
        self.changed.emit()


class Preview(QFrame):
    def __init__(self, assets, look, title, size=144, *, match_size=False):
        super().__init__()
        self.setObjectName("previewCard")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setOffset(0, 3)
        shadow.setColor(QColor(64, 39, 59, 40))
        self.setGraphicsEffect(shadow)
        self.assets = assets
        self.look = look
        self.title = title
        self.sprite_size = size
        self.match_size = match_size
        self.animation = Animation(assets, monotonic)
        layout = QVBoxLayout(self)
        self.caption = heading("")
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self.art = QLabel()
        self.art.setFixedSize(size, size)
        self.art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.art.setAccessibleName("Animated pet preview")
        layout.addWidget(self.art, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.timer = QTimer(self)
        self.timer.setInterval(125)
        self.timer.timeout.connect(self.refresh)
        self.last_frame = None

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()
        self.refresh()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def refresh(self):
        settings, state, left = self.look()
        if self.match_size:
            self.sprite_size = settings.size
        frame = self.animation.frame(state, settings.reduced_motion)
        title = self.title()
        if self.caption.text() != title:
            self.caption.setText(title)
        pixmap = self.assets.frame(state, frame, self.sprite_size, self.devicePixelRatioF(), left, settings)
        if self.last_frame != pixmap.cacheKey():
            self.art.setPixmap(pixmap)
            self.last_frame = pixmap.cacheKey()


class Wardrobe(QDialog):
    def __init__(self, save, assets, screens, apply, theme, reset_position, reset_pet, startup):
        super().__init__()
        self.setWindowTitle("Pet wardrobe")
        self.save = save
        self.apply = apply
        self.theme = theme
        self.reset_pet = reset_pet
        self.startup = startup
        self.controls = {}
        self.equipment = save.settings.equipment
        self.accessory_offsets = {(species, key): (x, y) for species, key, x, y in save.settings.accessory_offsets}
        self.favorites = save.settings.favorites
        self.try_on = None
        layout = QVBoxLayout(self)
        layout.addWidget(heading("Pet wardrobe"))
        body = QHBoxLayout()
        layout.addLayout(body)
        sidebar = QVBoxLayout()
        self.name = QLineEdit(save.pet.name)
        self.name.setMaxLength(24)
        self.preview_state = QComboBox()
        self.preview_state.setAccessibleName("Preview animation")
        for state in State:
            self.preview_state.addItem(state.value.capitalize(), state)
        self.preview = Preview(assets, self.look, lambda: self.name.text().strip() or save.pet.name,
                               MAX_PET_SIZE, match_size=True)
        self.speech = SpeechBubble()
        sidebar.addWidget(self.speech, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.speech.hide()
        sidebar.addWidget(self.preview)
        sidebar.addWidget(self.preview_state)
        self.preview_left = QCheckBox("Face left in pose preview")
        self.preview_left.toggled.connect(self.preview.refresh)
        sidebar.addWidget(self.preview_left)
        self.speech_toggle = QCheckBox("Preview speech bubble")
        self.speech_toggle.toggled.connect(self.refresh_speech)
        sidebar.addWidget(self.speech_toggle)
        sidebar.addStretch()
        body.addLayout(sidebar)
        tabs = QTabWidget()
        body.addWidget(tabs, 1)

        def page(label):
            content = QWidget()
            form = QFormLayout(content)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(content)
            tabs.addTab(scroll, label)
            return form

        appearance = page("Appearance")
        appearance.addRow("Pet &name", self.name)
        self.choice(appearance, "species", "Species", SPECIES)
        self.choice(appearance, "expression", "Expression", EXPRESSIONS)
        colors = page("Colours")
        available = tuple(dict.fromkeys((*available_coats(save.settings.species, save.collection), save.settings.fur)))
        self.choice(colors, "fur", "Primary coat", {key: FURS[key][0] for key in available})
        self.choice(colors, "secondary", "Secondary fur", {key: value[0] for key, value in SECONDARY.items()})
        self.choice(colors, "pattern", "Pattern", PATTERNS)
        self.choice(colors, "eyes", "Eyes", {key: key.capitalize() for key in EYES})
        self.choice(colors, "ear_color", "Ear colour", {key: value[0] for key, value in EAR_COLORS.items()})
        self.build_accessories(tabs, assets)
        personality = page("Personality")
        self.choice(personality, "personality", "Temperament", {key: value.label for key, value in PERSONALITIES.items()})
        self.bio = QLabel()
        self.bio.setWordWrap(True)
        personality.addRow(self.bio)
        theme_page = page("Themes")
        self.choice(theme_page, "theme", "Palette", {key: value[0] for key, value in THEMES.items()})
        desktop = page("Desktop")
        self.choice(desktop, "mode", "Movement", {"desktop": "Desktop roaming", "taskbar": "Along taskbar edge", "stationary": "Stationary"})
        self.choice(desktop, "monitor", "Preferred monitor", {"": "Last used", **{name: name for name in screens}})
        self.choice(desktop, "bubbles", "Speech bubbles", {"off": "Off", "rare": "Rare", "occasional": "Occasional", "often": "Often"})
        self.pet_size = PetSizeControl(save.settings.size)
        self.controls["size"] = self.pet_size
        desktop.addRow("Pet Size", self.pet_size)
        self.pet_size.changed.connect(self.preview.refresh)
        for key, label, low, high in (("speed", "Speed", 50, 175), ("frequency", "Roaming frequency", 50, 175),
                                       ("volume", "Sound volume", 0, 100), ("bubble_text_size", "Speech text size", 8, 18)):
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setSingleStep(1 if key == "bubble_text_size" else 5)
            spin.setSuffix(" pt" if key == "bubble_text_size" else "%")
            spin.setAccessibleName(label)
            spin.setValue(getattr(save.settings, key))
            desktop.addRow(label, spin)
            self.controls[key] = spin
        self.options = {}
        for key, label in (
            ("movement", "Allow roaming"), ("reduced_motion", "Reduce motion"),
            ("always_on_top", "Keep pet above windows"), ("notifications", "Focus notifications"),
            ("pause_during_focus", "Pause roaming during focus"), ("quiet", "Quiet mode"),
            ("sound", "Play care and reward chimes"),
        ):
            check = QCheckBox(label)
            check.setChecked(getattr(save.settings, key))
            desktop.addRow(check)
            self.options[key] = check
            self.controls[key] = check
        self.startup_box = QCheckBox("Launch when I sign in to Windows")
        if startup.available:
            try:
                self.startup_box.setChecked(startup.enabled())
                desktop.addRow(self.startup_box)
            except OSError:
                self.startup_box.setEnabled(False)
        position = QPushButton("Reset position")
        position.clicked.connect(reset_position)
        desktop.addRow(position)
        reset = QPushButton("Reset pet progress…")
        reset.clicked.connect(self.ask_reset)
        desktop.addRow(reset)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel
                                   | QDialogButtonBox.StandardButton.RestoreDefaults)
        apply_button = buttons.button(QDialogButtonBox.StandardButton.Apply)
        apply_button.setText("Apply to Desktop")
        apply_button.setProperty("primary", True)
        apply_button.clicked.connect(self.commit)
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self.defaults)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.controls["theme"].currentIndexChanged.connect(lambda: self.theme(self.controls["theme"].currentData()))
        self.controls["theme"].currentIndexChanged.connect(self.refresh_speech)
        self.controls["bubble_text_size"].valueChanged.connect(self.refresh_speech)
        self.controls["personality"].currentIndexChanged.connect(self.refresh_bio)
        self.name.textChanged.connect(self.preview.refresh)
        self.preview_state.currentIndexChanged.connect(self.preview.refresh)
        self.controls["species"].currentIndexChanged.connect(
            lambda: self.refresh_accessories(preview_selection=self.accessories.isVisible())
        )
        self.controls["species"].currentIndexChanged.connect(self.refresh_coats)
        self.controls["fur"].currentIndexChanged.connect(self.apply_coat_pattern)
        for key in ("species", "fur", "pattern", "eyes", "expression", "ear_color", "secondary"):
            self.controls[key].currentIndexChanged.connect(self.preview.refresh)
        self.refresh_bio()
        self.resize(715, 432)

    def refresh_coats(self):
        combo = self.controls["fur"]
        prior = combo.currentData()
        species = self.controls["species"].currentData()
        choices = available_coats(species, self.save.collection)
        combo.blockSignals(True)
        combo.clear()
        for key in choices:
            combo.addItem(FURS[key][0], key)
        selection = prior if prior in choices else {"cat": "biscuit", "dog": "golden", "bunny": "white"}[species]
        combo.setCurrentIndex(combo.findData(selection))
        combo.blockSignals(False)
        if prior != selection:
            self.apply_coat_pattern()
        self.preview.refresh()

    def apply_coat_pattern(self):
        key = self.controls["fur"].currentData()
        coat = FURS.get(key)
        if coat:
            pattern = self.controls["pattern"]
            pattern.setCurrentIndex(pattern.findData(coat[4]))
            eyes = self.controls["eyes"]
            if key in ("cat_black", "dog_black", "bunny_black", "tuxedo", "tortoiseshell", "black_tan") and eyes.currentData() == "plum":
                eyes.setCurrentIndex(eyes.findData("amber"))

    def refresh_speech(self):
        if not self.speech_toggle.isChecked():
            self.speech.hide()
            return
        settings = self.draft()
        self.speech.configure(PERSONALITIES[settings.personality].dialogue[0], settings, 180)
        self.speech.show()

    def build_accessories(self, tabs, assets):
        page = QWidget()
        layout = QVBoxLayout(page)
        filters = QHBoxLayout()
        self.accessory_category = QComboBox()
        self.accessory_category.setAccessibleName("Accessory category")
        for key, label in {"": "All accessories", **SLOTS}.items():
            self.accessory_category.addItem(label, key)
        filters.addWidget(self.accessory_category)
        self.accessory_filter = QComboBox()
        self.accessory_filter.setAccessibleName("Accessory ownership filter")
        self.accessory_filter.addItems(("All", "Owned", "Locked", "Equipped", "Favourites"))
        filters.addWidget(self.accessory_filter)
        self.accessory_search = QLineEdit()
        self.accessory_search.setAccessibleName("Search accessories")
        self.accessory_search.setPlaceholderText("Search accessories")
        filters.addWidget(self.accessory_search, 1)
        layout.addLayout(filters)
        self.accessories = QListWidget()
        self.accessories.setAccessibleName("Accessory catalogue")
        self.accessories.setViewMode(QListView.ViewMode.IconMode)
        self.accessories.setResizeMode(QListView.ResizeMode.Adjust)
        self.accessories.setMovement(QListView.Movement.Static)
        self.accessories.setWrapping(True)
        self.accessories.setWordWrap(True)
        self.accessories.setIconSize(QSize(34, 34))
        self.accessories.setGridSize(QSize(137, 103))
        self.accessories.setItemDelegate(AccessoryTile(self.accessories))
        self.accessories.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.accessories, 1)
        self.accessory_status = QLabel()
        self.accessory_status.setWordWrap(True)
        layout.addWidget(self.accessory_status)
        actions = QHBoxLayout()
        self.accessory_color = QComboBox()
        self.accessory_color.setAccessibleName("Accessory colour")
        actions.addWidget(self.accessory_color)
        self.try_button = QPushButton("Try on")
        self.try_button.clicked.connect(self.preview_accessory)
        actions.addWidget(self.try_button)
        self.wear_button = QPushButton("Equip")
        self.wear_button.clicked.connect(self.toggle_accessory)
        actions.addWidget(self.wear_button)
        self.favorite_button = QPushButton("Favourite")
        self.favorite_button.clicked.connect(self.toggle_favorite)
        actions.addWidget(self.favorite_button)
        layout.addLayout(actions)
        position = QHBoxLayout()
        self.position_x = QSpinBox()
        self.position_y = QSpinBox()
        for label, field in (("Left / right", self.position_x), ("Up / down", self.position_y)):
            position.addWidget(QLabel(label))
            field.setAccessibleName(label)
            field.setRange(-ACCESSORY_OFFSET_LIMIT, ACCESSORY_OFFSET_LIMIT)
            field.setToolTip("Negative moves left or up. The placement follows the pet when it turns.")
            field.valueChanged.connect(self.move_accessory)
            position.addWidget(field)
        self.reset_position = QPushButton("Reset Placement")
        self.reset_position.clicked.connect(lambda: self.move_accessory(reset=True))
        position.addWidget(self.reset_position)
        layout.addLayout(position)
        remove = QPushButton("Remove all accessories")
        remove.clicked.connect(self.remove_all_accessories)
        layout.addWidget(remove)
        for control in (self.accessory_category, self.accessory_filter):
            control.currentIndexChanged.connect(self.refresh_accessories)
        self.accessory_search.textChanged.connect(self.refresh_accessories)
        self.accessories.currentItemChanged.connect(self.accessory_selected)
        self.accessories.itemClicked.connect(self.stage_selected_accessory)
        self.accessories.itemActivated.connect(self.stage_selected_accessory)
        self.accessory_color.currentIndexChanged.connect(self.change_accessory_color)
        self.accessory_assets = assets
        index = tabs.addTab(page, "Accessories")
        tabs.currentChanged.connect(lambda current: self.accessory_selected() if current == index else self.clear_accessory_preview())
        self.refresh_accessories(preview_selection=False)

    def selected_accessory(self):
        row = self.accessories.currentItem()
        return row.data(Qt.ItemDataRole.UserRole) if row else None

    def accessory_selected(self):
        self.try_on = None
        key = self.selected_accessory()
        item = ITEMS.get(key)
        if item is not None and self.controls["species"].currentData() in item.species and key not in dict(self.equipment):
            self.try_on = (key, item.palettes[0])
        self.update_accessory_controls()
        self.preview.refresh()

    def stage_selected_accessory(self):
        key = self.selected_accessory()
        if key in self.save.collection.owned and key not in dict(self.equipment):
            self.toggle_accessory()

    def clear_accessory_preview(self):
        if self.try_on:
            self.try_on = None
            self.update_accessory_controls()
            self.preview.refresh()

    def refresh_accessories(self, *_, preview_selection=True):
        previous = self.selected_accessory()
        search = self.accessory_search.text().strip().casefold()
        category = self.accessory_category.currentData()
        filter_name = self.accessory_filter.currentText()
        species = self.controls["species"].currentData()
        owned, worn = self.save.collection.owned, dict(self.equipment)
        self.accessories.blockSignals(True)
        self.accessories.clear()
        selected = None
        for key, item in ITEMS.items():
            if item.kind != "accessory" or (category and item.slot != category) or search not in item.title.casefold():
                continue
            if not {"All": True, "Owned": key in owned, "Locked": key not in owned,
                    "Equipped": key in worn, "Favourites": key in self.favorites}[filter_name]:
                continue
            status = "Owned" if key in owned else "Locked"
            if key in worn:
                if species not in item.species:
                    status = "Set aside"
                elif dict(self.save.settings.equipment).get(key) != worn[key]:
                    status = "Pending Apply"
                else:
                    status = "Equipped"
            row = QListWidgetItem(self.accessory_assets.thumbnail(key), f"{item.title}\n{status}")
            row.setToolTip(f"{item.title} · {status}")
            row.setData(Qt.ItemDataRole.UserRole, key)
            row.setData(TILE_DETAILS, (item.title, status))
            self.accessories.addItem(row)
            if key == previous:
                selected = row
        if self.accessories.count():
            self.accessories.setCurrentItem(selected or self.accessories.item(0))
        self.accessories.blockSignals(False)
        if preview_selection and (previous != self.selected_accessory() or self.try_on is None):
            self.accessory_selected()
            return
        if self.try_on and self.selected_accessory() != self.try_on[0]:
            self.try_on = None
            self.preview.refresh()
        self.update_accessory_controls()

    def update_accessory_controls(self):
        key = self.selected_accessory()
        item = ITEMS.get(key)
        worn = dict(self.equipment)
        compatible = item is not None and self.controls["species"].currentData() in item.species
        self.accessory_color.blockSignals(True)
        self.accessory_color.clear()
        if item is not None:
            self.accessory_color.addItems(list(item.palettes))
            palette = self.try_on[1] if self.try_on and self.try_on[0] == key else worn.get(key, item.palettes[0])
            self.accessory_color.setCurrentText(palette)
        self.accessory_color.blockSignals(False)
        species = self.controls["species"].currentData()
        placement = self.accessory_offsets.get((species, key), (0, 0))
        saved_position = next(((x, y) for animal, item_key, x, y in self.save.settings.accessory_offsets
                               if (animal, item_key) == (species, key)), (0, 0))
        editable = compatible and key in self.save.collection.owned
        for field, value in zip((self.position_x, self.position_y), placement):
            field.blockSignals(True)
            field.setValue(value)
            field.setEnabled(editable)
            field.blockSignals(False)
        self.reset_position.setEnabled(editable and any(placement))
        self.accessory_color.setEnabled(compatible and len(item.palettes) > 1)
        self.try_button.setEnabled(compatible)
        trying = self.try_on is not None and self.try_on[0] == key and compatible
        self.try_button.setText("Stop preview" if trying else "Try on")
        self.wear_button.setEnabled(key in worn or (compatible and key in self.save.collection.owned))
        self.wear_button.setText("Remove" if key in worn else "Equip")
        self.favorite_button.setEnabled(item is not None)
        self.favorite_button.setText("Unfavourite" if key in self.favorites else "Favourite")
        if item is None:
            message = "No matching accessories."
        elif not compatible:
            message = "Set aside until you return to a compatible species." if key in worn else "Fits a different species."
        elif key not in self.save.collection.owned:
            message = f"{item.price} coins in the Pocket boutique"
        else:
            message = SLOTS[item.slot]
        if trying:
            message = f"Preview · {'Apply to wear · ' if key in self.save.collection.owned else ''}{message}"
        elif editable and key in worn and (
            dict(self.save.settings.equipment).get(key) != worn[key]
            or placement != saved_position
        ):
            message = f"Pending Apply · {message}"
        self.accessory_status.setText(message)

    def move_accessory(self, *_, reset=False):
        key = self.selected_accessory()
        species = self.controls["species"].currentData()
        if key not in self.save.collection.owned or species not in ITEMS[key].species:
            return
        position = (0, 0) if reset else (self.position_x.value(), self.position_y.value())
        if any(position):
            self.accessory_offsets[species, key] = position
        else:
            self.accessory_offsets.pop((species, key), None)
        self.stage_selected_accessory()
        self.update_accessory_controls()
        self.preview.refresh()

    def preview_accessory(self):
        key = self.selected_accessory()
        if key:
            self.try_on = None if self.try_on and self.try_on[0] == key else (key, self.accessory_color.currentText())
            self.update_accessory_controls()
            self.preview.refresh()

    def change_accessory_color(self):
        key = self.selected_accessory()
        palette = self.accessory_color.currentText()
        if key in dict(self.equipment):
            self.equipment = tuple((item, palette if item == key else color) for item, color in self.equipment)
            self.try_on = None
            self.update_accessory_controls()
            self.preview.refresh()
        elif key:
            self.try_on = (key, palette)
            self.update_accessory_controls()
            self.preview.refresh()

    def toggle_accessory(self):
        key = self.selected_accessory()
        if key in dict(self.equipment):
            self.equipment = tuple(entry for entry in self.equipment if entry[0] != key)
        elif key in self.save.collection.owned and self.controls["species"].currentData() in ITEMS[key].species:
            self.equipment = equipment_for((*self.equipment, (key, self.accessory_color.currentText())),
                                           self.save.collection.owned)
        self.try_on = None
        self.refresh_accessories(preview_selection=False)
        self.preview.refresh()

    def toggle_favorite(self):
        key = self.selected_accessory()
        if key is None:
            return
        if key in self.favorites:
            self.favorites = tuple(item for item in self.favorites if item != key)
        else:
            chosen = {*self.favorites, key}
            self.favorites = tuple(item for item in ITEMS if item in chosen)
        self.refresh_accessories()

    def remove_all_accessories(self):
        self.equipment = ()
        self.try_on = None
        self.refresh_accessories(preview_selection=False)
        self.preview.refresh()

    def refresh_bio(self):
        profile = PERSONALITIES[self.controls["personality"].currentData()]
        self.bio.setText(profile.description + "\n\n“" + profile.dialogue[0] + "”")
        self.preview_state.setCurrentIndex(self.preview_state.findData(State(profile.activity)))
        self.preview.refresh()
        self.refresh_speech()

    def choice(self, form, key, label, choices):
        combo = QComboBox()
        combo.setAccessibleName(label)
        for value, text in choices.items():
            combo.addItem(text, value)
        combo.setCurrentIndex(max(0, combo.findData(getattr(self.save.settings, key))))
        self.controls[key] = combo
        form.addRow(label, combo)
        return combo

    def look(self):
        settings = self.draft()
        state = self.preview_state.currentData()
        left = self.preview_left.isChecked()
        if self.try_on and settings.species in ITEMS[self.try_on[0]].species:
            preview = equipment_for((*settings.equipment, self.try_on), ITEMS, settings.species)
            settings = replace(settings, equipment=preview)
        return settings, state, left

    def draft(self):
        values = {}
        for key, control in self.controls.items():
            if isinstance(control, QComboBox):
                values[key] = control.currentData()
            elif isinstance(control, QCheckBox):
                values[key] = control.isChecked()
            else:
                values[key] = control.value()
        offsets = tuple((species, key, *position) for (species, key), position in sorted(self.accessory_offsets.items()))
        return replace(self.save.settings, equipment=self.equipment, accessory_offsets=offsets,
                       favorites=self.favorites, **values)

    def defaults(self):
        self.name.setText("Mochi")
        self.startup_box.setChecked(False)
        settings = Settings()
        self.favorites = settings.favorites
        self.accessory_offsets.clear()
        self.remove_all_accessories()
        for key, control in self.controls.items():
            value = getattr(settings, key)
            if isinstance(control, QComboBox):
                control.setCurrentIndex(control.findData(value))
            elif isinstance(control, QCheckBox):
                control.setChecked(value)
            else:
                control.setValue(value)
        self.preview.refresh()

    def commit(self):
        name = self.name.text().strip()
        if not name:
            self.error.setText("Enter a name for your pet.")
            self.error.show()
            self.name.setFocus()
            return
        if self.startup.available and self.startup_box.isEnabled():
            try:
                enabled = self.startup_box.isChecked()
                if self.startup.enabled() != enabled:
                    self.startup.set(enabled)
            except OSError:
                self.error.setText("Windows did not allow the startup preference to change.")
                self.error.show()
                return
        settings = self.draft()
        owned = self.save.collection.owned
        if self.try_on:
            key, _ = self.try_on
            if key in owned and settings.species in ITEMS[key].species:
                outfit = equipment_for((*settings.equipment, self.try_on), owned)
                settings = replace(settings, equipment=outfit)
        self.apply(name, settings)
        self.accept()

    def reject(self):
        self.theme(self.save.settings.theme)
        super().reject()

    def ask_reset(self):
        if self.reset_pet(self):
            self.theme(self.save.settings.theme)
            self.accept()


class Shop(QDialog):
    def __init__(self, save, assets, purchase, equip, checkin, day):
        super().__init__()
        self.setWindowTitle("Pocket boutique")
        self.save = save
        self.purchase = purchase
        self.equip = equip
        self.checkin = checkin
        self.day = day
        layout = QVBoxLayout(self)
        layout.addWidget(heading("Pocket boutique"))
        self.status = QLabel()
        layout.addWidget(self.status)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.items = QListWidget()
        self.items.setAccessibleName("Cosmetic items")
        row.addWidget(self.items, 1)
        self.preview = Preview(assets, self.look, self.item_title, size=112)
        row.addWidget(self.preview)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.buy = QPushButton("Buy")
        self.buy.clicked.connect(self.confirm)
        self.buy.setProperty("primary", True)
        actions.addWidget(self.buy)
        self.wear = QPushButton("Equip")
        self.wear.clicked.connect(self.wear_item)
        actions.addWidget(self.wear)
        self.daily = QPushButton("Daily check-in")
        self.daily.clicked.connect(self.claim)
        actions.addWidget(self.daily)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.items.currentRowChanged.connect(self.update_controls)
        self.refresh()
        self.resize(485, 355)

    def key(self):
        return list(ITEMS)[max(0, self.items.currentRow())]

    def item_title(self):
        return ITEMS[self.key()].title

    def look(self):
        key = self.key()
        item = ITEMS[key]
        settings = self.save.settings
        if item.kind == "accessory":
            palette = dict(settings.equipment).get(key, item.palettes[0])
            equipment = settings.equipment
            if settings.species in item.species:
                equipment = equipment_for((*equipment, (key, palette)), ITEMS, settings.species)
            settings = replace(settings, equipment=equipment)
        else:
            settings = replace(settings, fur=item.value)
        return settings, State.IDLE, False

    def equipped(self, key):
        item = ITEMS[key]
        return (key in dict(self.save.settings.equipment) if item.kind == "accessory"
                else self.save.settings.fur == item.value)

    def refresh(self):
        index = max(0, self.items.currentRow())
        self.items.blockSignals(True)
        self.items.clear()
        for key, item in ITEMS.items():
            equipped = self.equipped(key)
            status = ("Equipped" if equipped else "Owned") if key in self.save.collection.owned else f"Locked · {item.price} coins"
            if item.kind == "accessory":
                if self.save.settings.species not in item.species:
                    status = "Set aside" if equipped else f"{status} · Different species"
                self.items.addItem(QListWidgetItem(self.preview.assets.thumbnail(key), f"{item.title}  ·  {status}"))
            else:
                self.items.addItem(f"{item.title}  ·  {status}")
        self.items.setCurrentRow(index)
        self.items.blockSignals(False)
        count = len(self.save.collection.activity_actions) if self.save.collection.activity_day == self.day() else 0
        self.status.setText(f"{self.save.pet.coins} coins  ·  Daily care {count}/3")
        self.daily.setEnabled(self.save.collection.checkin_day < self.day())
        self.update_controls()

    def update_controls(self):
        key = self.key()
        item = ITEMS[key]
        owned = key in self.save.collection.owned
        equipped = self.equipped(key)
        self.buy.setText("Owned" if owned else f"Buy for {item.price}")
        self.buy.setEnabled(not owned and self.save.pet.coins >= item.price)
        self.wear.setText("Unequip" if equipped else "Equip")
        self.wear.setEnabled(owned and (equipped or item.kind == "fur" or self.save.settings.species in item.species))
        self.preview.refresh()

    def confirm(self):
        key = self.key()
        item = ITEMS[key]
        answer = QMessageBox.question(self, "Buy cosmetic?", f"Buy {item.title} for {item.price} coins?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes and self.purchase(key):
            self.feedback.setText(f"Unlocked {item.title}.")
            self.refresh()

    def wear_item(self):
        self.equip(self.key())
        self.refresh()

    def claim(self):
        reward = self.checkin()
        self.feedback.setText(f"Daily check-in earned {reward} coins." if reward else "Today's check-in is already claimed.")
        self.refresh()
