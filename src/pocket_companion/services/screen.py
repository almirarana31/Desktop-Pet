from PySide6.QtCore import QPoint


def clamp(point, size, area):
    right = area.x() + max(0, area.width() - size)
    bottom = area.y() + max(0, area.height() - size)
    return QPoint(max(area.x(), min(right, point.x())), max(area.y(), min(bottom, point.y())))


def spawn(size, area):
    return clamp(QPoint(area.right() - size - 20, area.bottom() - size - 12), size, area)


def taskbar_position(point, size, area, bounds):
    point = clamp(point, size, area)
    edges = ((area.left() - bounds.left(), "left"), (bounds.right() - area.right(), "right"),
             (area.top() - bounds.top(), "top"), (bounds.bottom() - area.bottom(), "bottom"))
    gap, edge = max(edges)
    if gap <= 0:
        edge = "bottom"
    vertical = edge in ("left", "right")
    if vertical:
        point.setX(area.left() if edge == "left" else max(area.left(), area.right() + 1 - size))
    else:
        point.setY(area.top() if edge == "top" else max(area.top(), area.bottom() + 1 - size))
    return point, vertical


def screen_at(app, point, fallback=None):
    direct = app.screenAt(point)
    if direct:
        return direct
    screens = app.screens()
    if not screens:
        return fallback or app.primaryScreen()

    def distance(screen):
        area = screen.availableGeometry()
        nearest = clamp(point, 1, area)
        delta = nearest - point
        return delta.x() ** 2 + delta.y() ** 2

    return min(screens, key=distance)
