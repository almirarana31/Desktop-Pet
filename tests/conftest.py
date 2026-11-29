import os
from dataclasses import dataclass

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@dataclass
class Clock:
    now: float = 0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def application(request):
    try:
        return request.getfixturevalue("qapp")
    except pytest.FixtureLookupError:
        pass
    from PySide6.QtWidgets import QApplication
    existing = QApplication.instance()
    return existing if existing is not None else QApplication([])
