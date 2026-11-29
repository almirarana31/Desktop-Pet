from PySide6.QtCore import QPoint, QRect

from pocket_companion.services.screen import clamp, spawn, taskbar_position


def test_negative_monitor_edges():
    area = QRect(-1920, -180, 1920, 1040)
    assert clamp(QPoint(-2000, -200), 96, area) == QPoint(-1920, -180)
    assert clamp(QPoint(10, 1000), 96, area) == QPoint(-96, 764)
    assert area.contains(QRect(spawn(96, area), spawn(96, area) + QPoint(95, 95)))


def test_tiny_area():
    assert clamp(QPoint(200, 300), 128, QRect(10, 20, 30, 40)) == QPoint(10, 20)


def test_taskbar_position_for_all_edges_and_auto_hide():
    bounds = QRect(-800, -300, 800, 600)
    point = QPoint(-450, 0)
    assert taskbar_position(point, 96, bounds, bounds) == (QPoint(-450, 204), False)
    for area, expected, vertical in (
        (QRect(-760, -300, 760, 600), QPoint(-760, 0), True),
        (QRect(-800, -300, 760, 600), QPoint(-136, 0), True),
        (QRect(-800, -260, 800, 560), QPoint(-450, -260), False),
        (QRect(-800, -300, 800, 560), QPoint(-450, 164), False),
    ):
        assert taskbar_position(point, 96, area, bounds) == (expected, vertical)
