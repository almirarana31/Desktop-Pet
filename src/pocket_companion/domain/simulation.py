from enum import StrEnum
from random import Random
from time import monotonic

from pocket_companion.domain.cosmetics import PERSONALITIES


class State(StrEnum):
    IDLE = "idle"
    WALK = "walk"
    SLEEP = "sleep"
    EAT = "eat"
    HAPPY = "happy"
    DRAG = "drag"
    FOCUS = "focus"
    RUN = "run"
    STRETCH = "stretch"
    PLAY = "play"
    BORED = "bored"
    BASHFUL = "bashful"
    INVESTIGATE = "investigate"
    TRICK = "trick"
    BLINK = "blink"
    SIT = "sit"
    AFFECTION = "affection"
    WAG = "wag"
    TWITCH = "twitch"
    YAWN = "yawn"


class Simulation:
    def __init__(self, pet, clock=monotonic, rng=None):
        self.pet = pet
        self.clock = clock
        self.rng = rng if rng is not None else Random()
        self.last = clock()
        self.cooldowns = {}
        self.effect = State.IDLE
        self.effect_until = self.last
        self.direction = 1
        self.speed = 40
        self.walk = False
        self.profile = PERSONALITIES["gentle"]
        self.frequency = 1
        self.nap_until = 0
        self.idles = 0
        self.turn_at = 0
        self.roam_until = self.last + self.rng.uniform(4, 12)

    def configure(self, settings):
        profile = PERSONALITIES[settings.personality]
        frequency = settings.frequency / 100
        if (self.profile, self.frequency) != (profile, frequency):
            self.profile, self.frequency = profile, frequency
            self.walk = False
            self.nap_until = 0
            self.roam_until = self.clock() + self.idle_time()

    def idle_time(self):
        return self.rng.uniform(*self.profile.idle) / self.frequency

    def offline(self, seconds):
        minutes = min(120, max(0, seconds / 60)) * .25
        self.pet.adjust(fullness=-.20 * minutes, happiness=-.10 * minutes)

    def animate(self, state, duration=1.2):
        self.effect = state
        self.effect_until = self.clock() + duration

    def dialogue(self, recent=()):
        profile = self.profile
        pool = profile.requests if profile.requests and self.rng.random() < profile.request_chance else profile.dialogue
        fresh = tuple(line for line in (*pool, *profile.dialogue) if line not in recent)
        return self.rng.choice(fresh or pool)

    def care(self, action):
        now = self.clock()
        if action == "sleep":
            self.pet.sleeping = not self.pet.sleeping
            self.nap_until = 0
            self.effect_until = now
            if not self.pet.sleeping:
                self.animate(State.STRETCH)
            return True, "Resting" if self.pet.sleeping else "Awake"
        remaining = self.cooldowns.get(action, now) - now
        if remaining > 0:
            return False, f"Ready again in {remaining:.0f}s" if remaining >= 1 else "Ready in a moment"
        if action == "play" and self.pet.energy < 10:
            return False, "Too tired to play. Try a nap."
        cooldown, effect, changes, message = {
            "feed": (5, State.EAT, {"fullness": 20}, "Snack enjoyed"),
            "pet": (3, State.AFFECTION, {"happiness": 8, "affection": 2}, "Feeling loved"),
            "play": (10, State.PLAY, {"happiness": 15, "energy": -10, "affection": 3}, "Playtime!"),
        }[action]
        if action == "play":
            self.pet.sleeping = False
            self.nap_until = 0
        self.pet.adjust(**changes)
        self.cooldowns[action] = now + cooldown
        if action == "pet" and self.profile == PERSONALITIES["shy"]:
            effect = State.BASHFUL
        self.animate(effect, 1.2 * self.profile.reaction)
        return True, message

    def advance(self):
        now = self.clock()
        elapsed = max(0, now - self.last)
        self.last = max(self.last, now)
        minutes = elapsed / 60
        rest = elapsed if self.pet.sleeping else max(0, min(now, self.nap_until) - (now - elapsed))
        happiness_rate = -.07 if self.profile == PERSONALITIES["independent"] else -.10
        self.pet.adjust(fullness=-.20 * minutes, happiness=happiness_rate * minutes,
                        energy=(2 * rest - .15 * (elapsed - rest)) / 60)
        return elapsed

    def behavior(self, *, drag=False, focus=False, roam=True):
        now = self.clock()
        priority = None
        if drag:
            priority = State.DRAG
        elif now < self.effect_until:
            priority = self.effect
        elif self.pet.sleeping:
            priority = State.SLEEP
        elif focus:
            priority = State.FOCUS
        elif now < self.nap_until:
            priority = State.SLEEP
        elif not roam:
            priority = State.BORED if self.pet.happiness < 25 else State.IDLE
        if priority is not None:
            self.walk = False
            if now >= self.roam_until:
                self.roam_until = now + self.idle_time()
            return priority
        if now >= self.roam_until:
            self.walk = not self.walk
            if self.walk:
                if self.profile.nap_chance and self.rng.random() < self.profile.nap_chance:
                    self.walk = False
                    self.nap_until = now + self.rng.uniform(*self.profile.nap)
                    self.roam_until = self.nap_until + self.idle_time()
                    return State.SLEEP
                self.direction = self.rng.choice((-1, 1))
                self.speed = self.rng.uniform(30, 55) * self.profile.pace
                self.roam_until = now + self.rng.uniform(2, 5)
                self.turn_at = now + 1.1
            else:
                self.roam_until = now + self.idle_time()
                self.idles += 1
                profile = self.profile
                if self.idles % 5 == 0:
                    gesture = State.WAG if profile == PERSONALITIES["playful"] else (
                        State.TWITCH if profile in (PERSONALITIES["curious"], PERSONALITIES["shy"]) else State.SIT)
                    self.animate(gesture)
                    return gesture
                if (self.idles % 3 == 0 if profile == PERSONALITIES["gentle"]
                        else self.rng.random() < profile.activity_chance):
                    activity = State(profile.activity)
                    self.animate(activity, 1.2 * profile.reaction)
                    return activity
        if self.walk:
            if self.profile.turns and now >= self.turn_at:
                self.turn_at = now + 1.1
                if self.rng.random() < self.profile.turns:
                    self.direction *= -1
            return State.RUN if self.speed >= 57 else State.WALK
        return State.BORED if self.pet.happiness < 25 else State.IDLE
