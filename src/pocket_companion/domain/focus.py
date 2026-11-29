from dataclasses import dataclass
from time import monotonic
from uuid import uuid4


@dataclass
class FocusData:
    session_id: str = ""
    status: str = "idle"
    remaining_seconds: float = 0
    duration_seconds: int = 0
    completed_count: int = 0
    completed_minutes: int = 0
    last_rewarded_id: str = ""


class Focus:
    def __init__(self, data, clock=monotonic, id_factory=lambda: uuid4().hex):
        self.data = data
        self.clock = clock
        self.id_factory = id_factory
        self.deadline = 0
        if self.data.status == "running":
            self.data.status = "paused"

    def remaining(self):
        if self.data.status == "running":
            return max(0, self.deadline - self.clock())
        return self.data.remaining_seconds

    def start(self, minutes):
        if self.data.status != "idle" or not 1 <= minutes <= 120:
            return False
        self.data.session_id = self.id_factory()
        self.data.duration_seconds = minutes * 60
        self.data.remaining_seconds = minutes * 60
        self.data.status = "paused"
        return self.resume()

    def pause(self):
        if self.data.status != "running":
            return False
        self.data.remaining_seconds = self.remaining()
        self.data.status = "paused"
        return True

    def resume(self):
        if self.data.status != "paused":
            return False
        self.deadline = self.clock() + self.data.remaining_seconds
        self.data.status = "running"
        return True

    def cancel(self):
        if self.data.status == "idle":
            return False
        self.data.status = "idle"
        self.data.remaining_seconds = 0
        return True

    def complete(self, pet):
        if self.data.status != "running" or self.remaining() > 0:
            return False
        self.cancel()
        if not self.data.session_id or self.data.last_rewarded_id == self.data.session_id:
            return False
        self.data.last_rewarded_id = self.data.session_id
        self.data.completed_count += 1
        self.data.completed_minutes += self.data.duration_seconds // 60
        pet.coins += 10
        pet.adjust(affection=5)
        return True