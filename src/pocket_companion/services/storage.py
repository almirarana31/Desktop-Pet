import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from pocket_companion.domain.focus import FocusData
from pocket_companion.domain.pet import Pet
from pocket_companion.domain.cosmetics import (
    EAR_COLORS, EYES, EXPRESSIONS, FURS, ITEMS, PATTERNS, PERSONALITIES, SECONDARY, SPECIES,
    STARTERS, THEMES, Collection, equipment_for,
)

SCHEMA = 6
ACCESSORY_OFFSET_LIMIT = 8
MIN_PET_SIZE = 48
MAX_PET_SIZE = 192
PET_SIZES = {48: "Tiny · 50%", 72: "Small · 75%", 96: "Normal · 100%",
             144: "Large · 150%", 192: "Extra Large · 200%"}


@dataclass
class Settings:
    size: int = 96
    movement: bool = True
    reduced_motion: bool = False
    always_on_top: bool = True
    notifications: bool = True
    pause_during_focus: bool = True
    screen_name: str = ""
    x: int | None = None
    y: int | None = None
    species: str = "cat"
    fur: str = "biscuit"
    pattern: str = "tabby"
    eyes: str = "plum"
    secondary: str = ""
    ear_color: str = ""
    expression: str = "gentle"
    equipment: tuple[tuple[str, str], ...] = ()
    accessory_offsets: tuple[tuple[str, str, int, int], ...] = ()
    favorites: tuple[str, ...] = ()
    personality: str = "gentle"
    theme: str = "strawberry"
    mode: str = "desktop"
    speed: int = 100
    frequency: int = 100
    monitor: str = ""
    bubbles: str = "occasional"
    bubble_text_size: int = 11
    quiet: bool = False
    sound: bool = False
    volume: int = 35


@dataclass
class Save:
    pet: Pet = field(default_factory=Pet)
    settings: Settings = field(default_factory=Settings)
    focus: FocusData = field(default_factory=FocusData)
    last_saved_utc: str = ""
    collection: Collection = field(default_factory=Collection)


class NewerSchema(ValueError):
    pass


def number(value, default, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        if type(value) in (int, float) and value == value and abs(value) != math.inf:
            return max(low, min(high, value))
        return default
    return value


def decode(raw):
    if not isinstance(raw, dict):
        raise ValueError("Invalid save object")
    version = raw.get("schema_version", 1)
    if type(version) is int and version > SCHEMA:
        raise NewerSchema("This save was written by a newer version of Pocket Companion.")
    if type(version) is not int or version not in (1, 2, 3, 4, 5, SCHEMA):
        raise ValueError("Invalid schema version")

    def section(name):
        value = raw.get(name)
        return value if isinstance(value, dict) else {}

    def string(values, key, default="", limit=128):
        value = values.get(key)
        return value.strip()[:limit] if isinstance(value, str) else default

    def day(values, key):
        try:
            return date.fromisoformat(string(values, key)).isoformat()
        except ValueError:
            return ""

    pet = Pet()
    values = section("pet")
    pet.name = string(values, "name", pet.name, 24) or pet.name
    for key in ("fullness", "happiness", "energy", "affection"):
        setattr(pet, key, number(values.get(key), getattr(pet, key), 0, 100))
    pet.coins = int(number(values.get("coins"), 0, 0, 10**12))
    pet.sleeping = values.get("sleeping") is True

    settings = Settings()
    values = section("settings")
    if type(values.get("size")) is int and MIN_PET_SIZE <= values["size"] <= MAX_PET_SIZE:
        settings.size = values["size"]
    for key in ("movement", "reduced_motion", "always_on_top", "notifications", "pause_during_focus", "quiet", "sound"):
        if type(values.get(key)) is bool:
            setattr(settings, key, values[key])
    settings.screen_name = string(values, "screen_name")
    settings.monitor = string(values, "monitor")
    for key, choices in (
        ("species", SPECIES), ("pattern", PATTERNS), ("eyes", EYES),
        ("secondary", SECONDARY), ("ear_color", EAR_COLORS),
        ("expression", EXPRESSIONS), ("personality", PERSONALITIES), ("theme", THEMES),
        ("mode", ("desktop", "taskbar", "stationary")), ("bubbles", ("off", "rare", "occasional", "often")),
    ):
        selection = string(values, key)
        if selection in choices:
            setattr(settings, key, selection)
    for key in ("speed", "frequency"):
        setattr(settings, key, int(number(values.get(key), 100, 50, 175)))
    settings.volume = int(number(values.get("volume"), 35, 0, 100))
    settings.bubble_text_size = int(number(values.get("bubble_text_size"), 11, 8, 18))
    collection_values = section("collection")
    owned = collection_values.get("owned")
    actions = collection_values.get("activity_actions")
    collection = Collection(
        owned=sorted(STARTERS | {key for key in ITEMS if isinstance(owned, list) and key in owned}),
        checkin_day=day(collection_values, "checkin_day"),
        activity_day=day(collection_values, "activity_day"),
        activity_actions=[key for key in ("feed", "pet", "play") if isinstance(actions, list) and key in actions],
        milestone=int(number(collection_values.get("milestone"), pet.level - 1, 0, 5)),
    )
    fur = string(values, "fur")
    if fur in FURS and (fur not in ("rose", "mint") or fur in collection.options("fur")):
        settings.fur = fur
    entries = values.get("equipment")
    if not isinstance(entries, list):
        entries = [(string(values, "accessory"), "Original")] if version < 3 else []
    settings.equipment = equipment_for(entries, collection.owned)
    offsets = {}
    positions = values.get("accessory_offsets")
    if isinstance(positions, list):
        for entry in positions:
            if not isinstance(entry, list) or len(entry) != 4:
                continue
            species, key, x, y = entry
            if (isinstance(key, str) and key in collection.owned and ITEMS[key].kind == "accessory"
                    and species in ITEMS[key].species and type(x) is int and type(y) is int):
                offsets[species, key] = tuple(max(-ACCESSORY_OFFSET_LIMIT, min(ACCESSORY_OFFSET_LIMIT, value))
                                              for value in (x, y))
    settings.accessory_offsets = tuple((species, key, *position)
                                       for (species, key), position in sorted(offsets.items()) if any(position))
    favorites = values.get("favorites")
    if isinstance(favorites, list):
        settings.favorites = tuple(key for key, item in ITEMS.items() if item.kind == "accessory" and key in favorites)
    for key in ("x", "y"):
        value = values.get(key)
        if type(value) is int and abs(value) <= 1_000_000:
            setattr(settings, key, value)

    values = section("focus")
    focus = FocusData(
        session_id=string(values, "session_id"),
        duration_seconds=int(number(values.get("duration_seconds"), 0, 0, 7200)),
        completed_count=int(number(values.get("completed_count"), 0, 0, 10**12)),
        completed_minutes=int(number(values.get("completed_minutes"), 0, 0, 10**12)),
        last_rewarded_id=string(values, "last_rewarded_id"),
    )
    if (values.get("status") in ("paused", "running") and focus.session_id
            and focus.session_id != focus.last_rewarded_id and focus.duration_seconds >= 60):
        focus.status = "paused"
        focus.remaining_seconds = number(values.get("remaining_seconds"), focus.duration_seconds, 0, focus.duration_seconds)
    return Save(pet, settings, focus, string(raw, "last_saved_utc"), collection)


def offline_seconds(timestamp, now):
    try:
        previous = datetime.fromisoformat(timestamp)
        if previous.tzinfo is not None:
            return max(0, (now - previous).total_seconds())
    except (ValueError, OverflowError):
        pass
    return 0


class Store:
    def __init__(self, directory, utc_now=lambda: datetime.now(timezone.utc)):
        self.directory = Path(directory)
        self.primary = self.directory / "companion.json"
        self.backup = self.directory / "companion.backup.json"
        self.reset_backup = self.directory / "companion.before-reset.json"
        self.utc_now = utc_now

    @staticmethod
    def read(path):
        payload = path.read_bytes()
        return decode(json.loads(payload)), payload

    def load(self):
        notices = []
        found_primary = self.primary.exists()
        for path in (self.primary, self.backup):
            try:
                data, _ = self.read(path)
            except FileNotFoundError:
                continue
            except (ValueError, OverflowError, RecursionError) as error:
                if isinstance(error, NewerSchema):
                    raise
                # Keep the original until the caller has displayed the recovery notice.
                stamp = self.utc_now().strftime("%Y%m%d-%H%M%S-%f")
                path.replace(path.with_name(f"{path.stem}.corrupt-{stamp}.json"))
                notices.append(f"An unreadable {path.name} was archived.")
                continue
            if path == self.backup:
                notices.append("Progress was restored from the backup.")
            return data, notices, False
        if notices or found_primary:
            notices.append("A fresh save will be created.")
        return Save(), notices, True

    @staticmethod
    def atomic(path, payload):
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def encode(self, data, focus):
        payload = asdict(data)
        payload["schema_version"] = SCHEMA
        payload["last_saved_utc"] = self.utc_now().isoformat()
        if focus.data.status == "running":
            payload["focus"]["status"] = "paused"
            payload["focus"]["remaining_seconds"] = focus.remaining()
        return json.dumps(payload, indent=2, allow_nan=False).encode("utf-8")

    def save(self, data, focus, *, preserve_reset=False, checkpoint=False):
        payload = self.encode(data, focus)
        previous = None
        for path in (self.primary, self.backup):
            try:
                _, existing = self.read(path)
            except NewerSchema:
                raise
            except (FileNotFoundError, ValueError, OverflowError, RecursionError):
                continue
            if path == self.primary:
                previous = existing
        if preserve_reset and previous is not None:
            self.atomic(self.reset_backup, previous)
        if previous is not None and not checkpoint:
            self.atomic(self.backup, previous)
        elif not self.backup.exists():
            self.atomic(self.backup, payload)
        self.atomic(self.primary, payload)
        if checkpoint:
            self.atomic(self.backup, payload)
