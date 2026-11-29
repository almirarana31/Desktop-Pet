"""Render reproducible attachment and accessory QA sheets with the app compositor."""
from dataclasses import replace
from pathlib import Path
import argparse

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication

from pocket_companion.domain.cosmetics import FURS, ITEMS, SPECIES, SPECIES_COATS, SLOTS
from pocket_companion.domain.simulation import State
from pocket_companion.services.assets import Assets
from pocket_companion.services.storage import Settings
from pocket_companion.ui.speech import SpeechBubble


MARKS = {
    "head": "#b74183", "left_ear": "#db5874", "right_ear": "#ef843f", "face": "#368c86",
    "eyes": "#286e9c", "neck": "#c12550", "chest": "#8974c6", "back": "#358255",
    "tail": "#9b5b24", "body": "#825260",
}
CARD = "#fff9f9"
INK = "#442a46"


def sheet(assets, species, target):
    cell, row_height = 100, 110
    image = QImage(775, 165 + row_height * len(State), QImage.Format.Format_RGB32)
    image.fill(QColor("#faedf2"))
    paint = QPainter(image)
    paint.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
    paint.setPen(QColor(INK))
    paint.drawText(20, 35, f"{SPECIES[species]} sprite and attachment contact sheet")
    paint.setFont(QFont("Segoe UI", 10))
    for index, (key, color) in enumerate(MARKS.items()):
        x, y = 24 + index % 5 * 143, 57 + index // 5 * 25
        paint.fillRect(x, y - 10, 11, 11, QColor(color))
        paint.drawText(x + 17, y, key.replace("_", " ").title())
    for index, title in enumerate(("Frame 1", "Frame 2", "Frame 3", "Frame 4", "Anchors", "Outfit", "Mirrored")):
        paint.drawText(82 + index * cell, 124, title)
    base = Settings(species=species)
    wardrobe = replace(base, equipment=(("strawberry", "Original"), ("ribbon", "Pastel"),
                                       ("collar", "Original"), ("glasses", "Original"),
                                       ("backpack", "Original"), ("sweater", "Original")))
    for row, state in enumerate(State):
        y = 136 + row * row_height
        paint.setPen(QColor(INK))
        paint.drawText(10, y + 58, state.value.title())
        for frame in range(len(assets.frames[state])):
            x = 72 + frame * cell
            paint.fillRect(x, y, 96, 96, QColor(CARD))
            paint.drawPixmap(x, y, assets.frame(state, frame, 96, 1, False, base))
        x = 472
        paint.fillRect(x, y, 96, 96, QColor(CARD))
        paint.drawPixmap(x, y, assets.frame(state, 0, 96, 1, False, base))
        _, points = assets.pose(state, 0, species)
        for name, color in MARKS.items():
            px, py, _ = points[name]
            paint.fillRect(x + px * 2, y + py * 2, 4, 4, QColor(color))
        for column, left in enumerate((False, True)):
            x = 572 + column * cell
            paint.fillRect(x, y, 96, 96, QColor(CARD))
            paint.drawPixmap(x, y, assets.frame(state, 0, 96, 1, left, wardrobe))
    paint.end()
    if not image.save(str(target)):
        raise OSError(f"Unable to write {target}")


def catalog(assets, target):
    columns, cell_width, cell_height = 5, 172, 100
    rows = [(slot, [(key, item) for key, item in ITEMS.items() if item.slot == slot]) for slot in SLOTS]
    height = 56 + sum(32 + (len(items) + columns - 1) // columns * cell_height for _, items in rows)
    image = QImage(columns * cell_width + 20, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#faedf2"))
    paint = QPainter(image)
    paint.setPen(QColor(INK))
    paint.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
    paint.drawText(14, 37, "Pocket Companion accessory catalogue")
    paint.setFont(QFont("Segoe UI", 10))
    y = 56
    for slot, entries in rows:
        paint.drawText(14, y + 17, SLOTS[slot])
        y += 32
        for index, (key, item) in enumerate(entries):
            x = 10 + index % columns * cell_width
            top = y + index // columns * cell_height
            paint.fillRect(x, top, cell_width - 8, cell_height - 6, QColor(CARD))
            for variant, palette in enumerate(item.palettes):
                dressed = Settings(species=item.species[0], equipment=((key, palette),))
                paint.drawPixmap(x + 9 + variant * 63, top, assets.frame(State.IDLE, 0, 64, 1, False, dressed))
            paint.drawText(QRect(x + 7, top + 65, cell_width - 14, 27),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, item.title)
        y += (len(entries) + columns - 1) // columns * cell_height
    paint.end()
    if not image.save(str(target)):
        raise OSError(f"Unable to write {target}")


def coats(assets, target):
    columns, width, height = 5, 156, 145
    groups = [(SPECIES[species], species, entries) for species, entries in SPECIES_COATS.items()]
    assigned = {key for entries in SPECIES_COATS.values() for key in entries}
    groups.append(("Legacy and boutique palettes", "cat", [key for key in FURS if key not in assigned]))
    sheet_height = 65 + sum(30 + ((len(entries) + columns - 1) // columns) * height for _, _, entries in groups)
    canvas = QImage(columns * width + 24, sheet_height, QImage.Format.Format_RGB32)
    canvas.fill(QColor("#e0d3c7"))
    painter = QPainter(canvas)
    painter.setPen(QColor(INK))
    painter.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
    painter.drawText(14, 37, "Pocket Companion coat collection")
    y = 53
    for label, species, coats_for_species in groups:
        painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        painter.drawText(14, y + 20, label)
        y += 30
        painter.setFont(QFont("Segoe UI", 11))
        for index, fur in enumerate(coats_for_species):
            x, top = 12 + index % columns * width, y + index // columns * height
            painter.fillRect(x, top, width - 8, height - 8, QColor("#f8eee3"))
            settings = Settings(species=species, fur=fur, pattern=FURS[fur][4], eyes="amber")
            painter.drawPixmap(x + 26, top + 3, assets.frame(State.IDLE, 0, 96, 1, False, settings))
            painter.drawText(QRect(x + 2, top + 98, width - 12, 30), Qt.AlignmentFlag.AlignCenter, FURS[fur][0])
        y += ((len(coats_for_species) + columns - 1) // columns) * height
    painter.end()
    if not canvas.save(str(target)):
        raise OSError(f"Unable to write {target}")


def speech(assets, target):
    canvas = QImage(860, 435, QImage.Format.Format_RGB32)
    canvas.fill(QColor("#ded2c6"))
    painter = QPainter(canvas)
    painter.setPen(QColor(INK))
    painter.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
    painter.drawText(16, 35, "Speech bubbles and desktop sizes")
    for i, (species, theme, message, size, side) in enumerate((
        ("cat", "strawberry", "You've been working hard!\nLet's take a little break.", 64, "bottom"),
        ("dog", "matcha", "Catch me if you can!", 96, "top"),
        ("bunny", "midnight", "I'm happy you're here!", 128, "left"),
    )):
        x = 12 + i * 282
        painter.fillRect(x, 55, 270, 340, QColor("#eaded3"))
        settings = Settings(species=species, theme=theme, size=size, fur=("biscuit", "golden", "white")[i],
                            bubble_text_size=(12, 15, 11)[i])
        bubble = SpeechBubble(desktop=True)
        bubble.configure(message, settings, 246)
        bubble.aim(side, None)
        art = assets.frame(State.IDLE, 0, size, 1, i == 1, settings)
        if side == "bottom":
            painter.drawPixmap(x + (270 - bubble.width()) // 2, 103, bubble.grab())
            painter.drawPixmap(x + (270 - size) // 2, 230, art)
        elif side == "top":
            painter.drawPixmap(x + (270 - size) // 2, 102, art)
            painter.drawPixmap(x + (270 - bubble.width()) // 2, 211, bubble.grab())
        else:
            bubble.configure(message, settings, 152)
            painter.drawPixmap(x, 144, art)
            painter.drawPixmap(x + 116, 166, bubble.grab())
        painter.setFont(QFont("Segoe UI", 11))
        painter.drawText(x + 11, 379, f"{SPECIES[species]} · {size} px · pointer {side}")
    painter.end()
    if not canvas.save(str(target)):
        raise OSError(f"Unable to write {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    assets = Assets()
    for species in SPECIES:
        sheet(assets, species, options.output / f"{species}-contact.png")
    catalog(assets, options.output / "accessory-contact.png")
    coats(assets, options.output / "coat-contact.png")
    speech(assets, options.output / "speech-contact.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
