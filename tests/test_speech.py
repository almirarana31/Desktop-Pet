from dataclasses import replace

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor

from pocket_companion.services.storage import Settings
from pocket_companion.ui.speech import SpeechBubble, bubble_placement


def test_bubble_repositions_at_edges_without_covering_pet():
    area = QRect(-1200, -100, 1200, 800)
    size = QSize(234, 88)
    for pet, side in (
        (QRect(-1140, 567, 96, 96), "bottom"),
        (QRect(-98, -99, 96, 96), "top"),
        (QRect(-650, -50, 96, 688), "right"),
        (QRect(-1188, -50, 96, 688), "left"),
    ):
        placed, edge, tip = bubble_placement(pet, size, area)
        assert edge == side and area.contains(placed) and not placed.intersects(pet)
        assert tip == (pet.center().x() - placed.x() if edge in ("top", "bottom") else pet.center().y() - placed.y())
    assert bubble_placement(area, size, area) is None


def test_bubble_wraps_scales_and_has_an_opaque_card(application):
    bubble = SpeechBubble(desktop=True)
    text = "You have been working hard!\nLet us take a little break."
    baseline = Settings(reduced_motion=True)
    bubble.configure(text, baseline, 272)
    short = bubble.height()
    bubble.configure(text, replace(baseline, bubble_text_size=16), 160)
    assert bubble.width() <= 160 and bubble.height() > short
    assert len(bubble.blocks) == 2 and bubble.blocks[0][1].bold()
    assert bubble.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert bubble.windowFlags() & Qt.WindowType.WindowTransparentForInput
    bubble.present(reduced=True)
    assert not bubble.isActiveWindow()
    image = bubble.grab().toImage()
    scale = bubble.devicePixelRatioF()
    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(round(15 * scale), round(15 * scale)) == QColor("#fff8eb")
    bubble.dismiss(reduced=True)
    assert not bubble.isVisible()
