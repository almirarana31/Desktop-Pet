from dataclasses import dataclass


@dataclass
class Pet:
    name: str = "Mochi"
    fullness: float = 80
    happiness: float = 75
    energy: float = 80
    affection: float = 0
    coins: int = 0
    sleeping: bool = False

    @property
    def level(self):
        return min(6, 1 + int(self.affection // 20))

    def adjust(self, **changes):
        for name, delta in changes.items():
            setattr(self, name, max(0, min(100, getattr(self, name) + delta)))