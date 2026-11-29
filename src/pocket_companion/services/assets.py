import json
import logging
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap, QTransform

from pocket_companion.domain.cosmetics import ACCESSORY_ART, ANATOMY, EAR_COLORS, EYES, FURS, ITEMS, SECONDARY, equipment_for
from pocket_companion.domain.simulation import State

ROOT = Path(__file__).resolve().parent.parent / "assets"
PIXELS = {"o": "#211b22", "w": "#fff1dc", "g": "#f6ca64", "r": "#e78294"}
PATTERN_LAYERS = json.loads((ROOT / "patterns.json").read_text(encoding="utf-8"))


class Assets:
    def __init__(self, root=ROOT):
        self.frames = {}
        self.variants = {}
        self.attachments = {}
        self.durations = {}
        self.cache = OrderedDict()
        self.layer_cache = {}
        self.icons = {}
        try:
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            states = manifest["states"]
            self.canvas = manifest["canvas"]
        except (OSError, ValueError, KeyError):
            logging.warning("Sprite resources are unavailable")
            self.canvas = 48
            states = {}
        self.layers = ACCESSORY_ART
        for state in State:
            spec = states.get(state, {})
            self.frames[state] = self.load_frames(root, spec.get("frames", []))
            self.variants[state] = {
                species: self.load_frames(root, paths) for species, paths in spec.get("species", {}).items()
            }
            self.attachments[state] = spec.get("attachments", {})
            self.durations[state] = spec.get("duration_ms", 110)
        self.fallback = next((frame for frame in self.frames[State.IDLE] if not frame.isNull()), QImage())

    @staticmethod
    def load_frames(root, paths):
        images = [QImage(str(root / path)).convertToFormat(QImage.Format.Format_ARGB32) for path in paths]
        if any(image.isNull() for image in images):
            logging.warning("Sprite frame is unavailable")
        return images

    def pose(self, state, index, species):
        frames = self.variants[state].get(species, self.frames[state])
        poses = self.attachments[state].get(species, ())
        if frames and poses:
            frame = frames[index % len(frames)]
            if not frame.isNull():
                return frame, poses[index % len(poses)]
        return self.fallback, {}

    def layer_image(self, key, palette, index, scale):
        cache_key = key, palette, index, scale
        if cache_key in self.layer_cache:
            return self.layer_cache[cache_key]
        data = self.layers[key]
        rows = data["layers"][index]["pixels"]
        colors = {**PIXELS, **dict(zip("ab", data["palettes"][palette]))}
        colors = {symbol: QColor(value).rgba() for symbol, value in colors.items()}
        image = QImage(max(map(len, rows)), len(rows), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        for y, row in enumerate(rows):
            for x, symbol in enumerate(row):
                if symbol in colors:
                    image.setPixel(x, y, colors[symbol])
        if scale != 1:
            image = image.scaled(max(1, round(image.width() * scale)), max(1, round(image.height() * scale)))
        self.layer_cache[cache_key] = image
        return image

    def positioned_layers(self, points, equipment, pass_name, species="cat", offsets=()):
        positions = {key: (x, y) for key, x, y in offsets}
        for slot in ANATOMY[species]["layer_order"]:
            for key, palette in equipment:
                if ITEMS[key].slot != slot:
                    continue
                if key in positions:
                    dx, dy = positions[key]
                    parts = list(self.item_layers(points, key, palette))
                    if not parts:
                        continue
                    dx = max(-min(x for _, x, _, _ in parts),
                             min(dx, self.canvas - max(x + image.width() for _, x, _, image in parts)))
                    dy = max(-min(y for _, _, y, _ in parts),
                             min(dy, self.canvas - max(y + image.height() for _, _, y, image in parts)))
                    yield from ((x + dx, y + dy, image) for phase, x, y, image in parts if phase == pass_name)
                else:
                    yield from ((x, y, image) for _, x, y, image in self.item_layers(points, key, palette, pass_name))

    def item_layers(self, points, key, palette, pass_name=None):
        for index, layer in enumerate(self.layers[key]["layers"]):
            if (pass_name is not None and layer["pass"] != pass_name) or layer["anchor"] not in points:
                continue
            x, y, scale = points[layer["anchor"]]
            dx, dy = layer["offset"]
            image = self.layer_image(key, palette, index, scale)
            yield layer["pass"], x + round(dx * scale), y + round(dy * scale), image

    def thumbnail(self, key):
        if key not in self.icons:
            image = QImage(20, 20, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            palette = ITEMS[key].palettes[0]
            layers = self.layers[key]["layers"]
            for index, layer in enumerate(layers):
                if index == 0 and layer["pass"] == "back" and ITEMS[key].slot == "neck":
                    continue
                sprite = self.layer_image(key, palette, index, 1)
                painter.drawImage((20 - sprite.width()) // 2, (20 - sprite.height()) // 2, sprite)
            painter.end()
            visible = [(x, y) for y in range(20) for x in range(20) if image.pixelColor(x, y).alpha()]
            left, right = min(x for x, _ in visible), max(x for x, _ in visible)
            top, bottom = min(y for _, y in visible), max(y for _, y in visible)
            artwork = image.copy(left, top, right - left + 1, bottom - top + 1)
            artwork = artwork.scaled(29, 26, Qt.AspectRatioMode.KeepAspectRatio)
            self.icons[key] = QIcon(QPixmap.fromImage(artwork))
        return self.icons[key]

    def composite(self, state, index, species, fur, pattern, eyes, expression, secondary, ears, equipment, offsets):
        source, points = self.pose(state, index, species)
        if source.isNull():
            return source
        body = source.copy()
        _, coat, light, shade, _ = FURS[fur]
        light = SECONDARY[secondary][1] or light
        tones = {QColor(original).rgba(): QColor(new).rgba() for original, new in (
            ("#dda576", coat), ("#ffe3b7", light), ("#493b4e", EYES[eyes]),
            ("#e593a4", EAR_COLORS[ears][1]),
        )}
        for y in range(body.height()):
            for x in range(body.width()):
                pixel = body.pixel(x, y)
                if pixel in tones:
                    body.setPixel(x, y, tones[pixel])
        ox, oy = points.get("pattern_origin", (0, 0))
        colors = {"M": QColor(shade).rgba(), "A": QColor(light).rgba()}
        fur_token = QColor("#dda576").rgba()
        for x, y, rows in PATTERN_LAYERS.get(pattern, ()) if points else ():
            for dy, row in enumerate(rows):
                for dx, token in enumerate(row):
                    px, py = ox + x + dx, oy + y + dy
                    if token in colors and 0 <= px < self.canvas and 0 <= py < self.canvas and source.pixel(px, py) == fur_token:
                        body.setPixel(px, py, colors[token])
        for x, y in points.get("eye_marks", ()):
            if expression == "bright":
                body.setPixelColor(x, y, QColor("#fff6df"))
            elif expression == "sleepy":
                for dx in (0, 1):
                    body.setPixelColor(x + dx, y, QColor(coat))
                    body.setPixelColor(x + dx, y + 1, QColor(EYES[eyes]))
        if not equipment or not points:
            return body
        image = QImage(body.size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        for x, y, layer in self.positioned_layers(points, equipment, "back", species, offsets):
            painter.drawImage(x, y, layer)
        painter.drawImage(0, 0, body)
        for x, y, layer in self.positioned_layers(points, equipment, "front", species, offsets):
            painter.drawImage(x, y, layer)
        painter.end()
        return image

    def frame(self, state, index, size, density, left, settings=None):
        if settings is None:
            look = "cat", "biscuit", "tabby", "plum", "gentle", "", "", (), ()
        else:
            equipment = equipment_for(settings.equipment, self.layers, settings.species)
            equipped = dict(equipment)
            offsets = tuple((item, x, y) for species, item, x, y in settings.accessory_offsets
                            if species == settings.species and item in equipped)
            look = (settings.species, settings.fur, settings.pattern, settings.eyes, settings.expression,
                    settings.secondary, settings.ear_color, equipment, offsets)
        key = state, index, size, density, left, look
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        source = self.composite(state, index, *look)
        if source.isNull():
            return QPixmap()
        pixels = max(1, round(size * density))
        pixmap = QPixmap.fromImage(source).scaled(pixels, pixels, Qt.AspectRatioMode.KeepAspectRatio,
                                                  Qt.TransformationMode.FastTransformation)
        if left:
            pixmap = pixmap.transformed(QTransform().scale(-1, 1))
        pixmap.setDevicePixelRatio(density)
        self.cache[key] = pixmap
        if len(self.cache) > 96:
            self.cache.popitem(last=False)
        return pixmap
