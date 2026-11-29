from pocket_companion.domain.simulation import State


class Animation:
    def __init__(self, assets, clock):
        self.assets = assets
        self.clock = clock
        self.state = State.IDLE
        self.started = clock()

    def frame(self, state, reduced_motion):
        now = self.clock()
        if state != self.state:
            self.state = state
            self.started = now
        if reduced_motion:
            return 0
        return int(max(0, now - self.started) * 1000 / self.assets.durations[state]) % max(
            1, len(self.assets.frames[state]))