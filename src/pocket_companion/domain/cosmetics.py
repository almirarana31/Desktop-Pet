from dataclasses import dataclass, field
import json
from pathlib import Path


ASSET_ROOT = Path(__file__).resolve().parents[1] / "assets"
ANATOMY = json.loads((ASSET_ROOT / "anatomy.json").read_text(encoding="utf-8"))
SPECIES = {key: data["label"] for key, data in ANATOMY.items()}
COATS = json.loads((ASSET_ROOT / "coats.json").read_text(encoding="utf-8"))
FURS = COATS["coats"]
SPECIES_COATS = COATS["species"]
EYES = {"plum": "#3b293c", "jade": "#377565", "blue": "#3c679a", "amber": "#d69a3e"}
PATTERNS = {"plain": "Solid", "tabby": "Stripes", "patch": "Calico patches", "tuxedo": "Bib",
            "points": "Colour points", "speckled": "Spots", "tortoiseshell": "Tortoiseshell", "tricolour": "Tricolour"}
SECONDARY = {"": ("Coat default", ""), "ivory": ("Ivory", "#fff1d4"), "rose": ("Rose", "#e9a1ae"),
             "tan": ("Tan", "#bd855d"), "slate": ("Slate", "#797586"), "cocoa": ("Cocoa", "#785260")}
EAR_COLORS = {"": ("Default", "#e593a4"), "peach": ("Peach", "#e9a989"), "berry": ("Berry", "#b96886"),
              "lilac": ("Lilac", "#b694c5"), "cream": ("Cream", "#f6d6b5")}
EXPRESSIONS = {"gentle": "Gentle", "bright": "Bright", "sleepy": "Dreamy"}
THEMES = {
    "strawberry": ("Strawberry Milk", "#fff3f3", "#fffafa", "#552e43", "#a93a69", "#efd1dd"),
    "matcha": ("Matcha Garden", "#eff6e9", "#fbfff5", "#314632", "#46744b", "#d1e4cc"),
    "lavender": ("Lavender Dream", "#f3edff", "#fcf8ff", "#483657", "#754e9c", "#e1d4f5"),
    "peach": ("Peach Cloud", "#fff0e6", "#fffbf3", "#613b30", "#a65339", "#f1d5c5"),
    "blueberry": ("Blueberry Sky", "#eaf5ff", "#f8fcff", "#2c425e", "#3c639b", "#c9dff2"),
    "midnight": ("Midnight Moon", "#252338", "#312e47", "#f5eaf9", "#cea5ef", "#504760"),
}


@dataclass(frozen=True)
class Personality:
    label: str
    idle: tuple[int, int]
    pace: float
    nap_chance: float
    dialogue: tuple[str, ...]
    description: str = "A little of everything, with a steady rhythm."
    nap: tuple[int, int] = (8, 20)
    bubbles: float = 1
    reaction: float = 1
    activity: str = "stretch"
    activity_chance: float = .33
    turns: float = 0
    requests: tuple[str, ...] = ()
    request_chance: float = 0


PERSONALITIES = {
    "gentle": Personality("Gentle", (4, 12), 1, 0, ("You got this!", "I'm happy you're here!")),
    "playful": Personality("Playful", (3, 6), 1.3, .02, ("Catch me if you can!", "I have so much energy!"),
                           "Runs often and starts little games.", bubbles=.7, reaction=1.3,
                           activity="play", activity_chance=.68, requests=("Can we play?", "Where's my toy?"),
                           request_chance=.72),
    "sleepy": Personality("Sleepy", (9, 17), .68, .46, ("Just five more minutes…", "Time for a little nap.", "Zzz…"),
                          "Strolls slowly, yawns often and takes long naps.", nap=(16, 32),
                          bubbles=1.3, reaction=.8, activity="yawn", activity_chance=.82),
    "affectionate": Personality("Affectionate", (5, 9), 1, .08, ("I'm happy you're here!", "You're doing great."),
                                "Looks for company and gives extra hearts.", bubbles=.58, reaction=1.55,
                                activity="affection", activity_chance=.55, requests=("Can I have a hug?", "Time for pets?"),
                                request_chance=.75),
    "curious": Personality("Curious", (3, 7), 1.18, .05, ("What's over there?", "Let's explore!", "Ooh, what's that?"),
                           "Explores diagonally, changes course and peers at new places.", bubbles=.86,
                           activity="investigate", activity_chance=.65, turns=.58),
    "independent": Personality("Independent", (10, 19), .9, .12, ("Just doing my own thing.", "Don't mind me."),
                                "Wanders quietly and stays content with less attention.", bubbles=1.8,
                                reaction=.75, activity_chance=.16),
    "shy": Personality("Shy", (9, 16), .60, .12, ("Hello, if you're free.", "It's nice here with you."),
                       "Takes small steps, then peeks out for a bashful hello.", bubbles=1.45,
                       reaction=.72, activity="bashful", activity_chance=.62),
    "mischievous": Personality("Mischievous", (4, 8), 1.22, .05, ("I definitely didn't do anything.", "Hehe…", "Nothing suspicious here!"),
                               "Doubles back and does cheeky little tricks.", bubbles=.8, reaction=1.2,
                               activity="trick", activity_chance=.7, turns=.72),
    "cheerful": Personality("Cheerful", (5, 9), 1.07, .06, ("You've got this!", "A tiny cheer for you!"),
                            "Makes celebratory jumps and shares encouragement.", bubbles=.78,
                            reaction=1.45, activity="happy", activity_chance=.77),
}


@dataclass(frozen=True)
class Item:
    title: str
    price: int
    kind: str
    value: str
    slot: str = ""
    palettes: tuple[str, ...] = ()
    species: tuple[str, ...] = ()
    occupies: tuple[str, ...] = ()


SLOTS = {"head": "Headwear", "ear": "Hair & ears", "neck": "Neck", "face": "Face", "back": "Back", "body": "Body"}
ACCESSORY_ART = json.loads((ASSET_ROOT / "layers.json").read_text(encoding="utf-8"))
ITEMS = {
    key: Item(data["title"], data["price"], "accessory", key, data["slot"],
              tuple(data["palettes"]), tuple(data.get("species", SPECIES)),
              (data["slot"], *data.get("occupies", ())))
    for key, data in ACCESSORY_ART.items()
}
ITEMS.update({
    "rose_fur": Item("Rose quartz fur", 8, "fur", "rose"),
    "mint_fur": Item("Mint cream fur", 8, "fur", "mint"),
})
STARTERS = frozenset(key for key, item in ITEMS.items() if item.price == 0)
FREE_FURS = ("biscuit", "marshmallow", "cocoa")


def available_coats(species, collection):
    return tuple(dict.fromkeys((*SPECIES_COATS[species], *FREE_FURS, *collection.options("fur"))))


def equipment_for(entries, owned, species=None):
    equipped = {}
    for entry in entries:
        if not isinstance(entry, (tuple, list)) or len(entry) != 2:
            continue
        key, palette = entry
        item = ITEMS.get(key) if isinstance(key, str) else None
        if item is None or item.kind != "accessory" or key not in owned:
            continue
        if species is not None and species not in item.species:
            continue
        conflicts = tuple(slot for slot, (other, _) in equipped.items()
                          if set(item.occupies).intersection(ITEMS[other].occupies))
        for slot in conflicts:
            equipped.pop(slot)
        equipped[item.slot] = (key, palette if palette in item.palettes else item.palettes[0])
    return tuple(equipped[slot] for slot in SLOTS if slot in equipped)


@dataclass
class Collection:
    owned: list[str] = field(default_factory=lambda: sorted(STARTERS))
    checkin_day: str = ""
    activity_day: str = ""
    activity_actions: list[str] = field(default_factory=list)
    milestone: int = 0

    def options(self, kind):
        return [item.value for key, item in ITEMS.items() if key in self.owned and item.kind == kind]

    def purchase(self, key, pet):
        item = ITEMS.get(key)
        if item is None or key in self.owned or pet.coins < item.price:
            return False
        pet.coins -= item.price
        self.owned.append(key)
        self.owned.sort()
        return True

    def checkin(self, day, pet):
        if day <= self.checkin_day:
            return 0
        self.checkin_day = day
        pet.coins += 3
        return 3

    def care(self, action, day, pet):
        if day > self.activity_day:
            self.activity_day = day
            self.activity_actions.clear()
        reward = 0
        if day == self.activity_day and action in ("feed", "pet", "play") and action not in self.activity_actions:
            self.activity_actions.append(action)
            reward = 1 + (3 if len(self.activity_actions) == 3 else 0)
        return self.award(pet, reward)

    def award(self, pet, reward=0):
        level = pet.level - 1
        if level > self.milestone:
            reward += 4 * (level - self.milestone)
            self.milestone = level
        pet.coins += reward
        return reward
