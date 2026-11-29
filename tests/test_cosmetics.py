from dataclasses import replace
from random import Random

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from pocket_companion.domain.cosmetics import (
    Collection, EYES, FURS, ITEMS, PATTERNS, PERSONALITIES, SPECIES, SPECIES_COATS, STARTERS, equipment_for,
)
from pocket_companion.domain.focus import Focus
from pocket_companion.domain.pet import Pet
from pocket_companion.domain.simulation import Simulation, State
from pocket_companion.services.assets import Assets
from pocket_companion.services.storage import PET_SIZES, Save, Settings, Store, decode


def test_collection_limits_care_daily_and_milestone_rewards():
    pet = Pet()
    collection = Collection()
    day = "2026-11-28"
    assert set(collection.owned) == STARTERS
    assert collection.checkin(day, pet) == 3
    assert collection.checkin(day, pet) == collection.checkin("2026-11-27", pet) == 0
    assert collection.care("feed", day, pet) == 1
    assert collection.care("feed", day, pet) == 0
    assert collection.care("sleep", day, pet) == 0
    assert collection.care("pet", day, pet) == 1
    assert collection.care("play", day, pet) == 4
    pet.affection = 42
    assert collection.award(pet) == 8
    assert collection.award(pet) == 0
    assert collection.purchase("hat", pet)
    assert not collection.purchase("hat", pet)
    assert not collection.purchase("winter", pet)
    assert pet.coins == 5
    assert collection.care("feed", "2026-11-29", pet) == 1
    assert collection.activity_actions == ["feed"]


def test_migration_and_cosmetic_storage(tmp_path):
    legacy = decode({"schema_version": 1, "pet": {"coins": 25, "affection": 65},
                     "settings": {"size": 128, "x": -88}})
    assert legacy.pet.coins == 25 and legacy.settings.size == 128
    assert legacy.collection.milestone == 3 and legacy.settings.species == "cat"
    assert legacy.collection.purchase("hat", legacy.pet)
    legacy.settings = replace(legacy.settings, species="bunny", equipment=(("hat", "Pastel"),), theme="midnight",
                              quiet=True, sound=True, volume=18, mode="taskbar", monitor="Test screen")
    store = Store(tmp_path)
    store.save(legacy, Focus(legacy.focus))
    decoded, _, _ = store.load()
    assert decoded.settings == legacy.settings and decoded.collection == legacy.collection
    invalid = decode({"schema_version": 2, "settings": {"species": "bad", "fur": "mint", "accessory": "hat"},
                      "collection": {"owned": ["fake"], "checkin_day": "invalid"}})
    assert invalid.settings == Settings() and set(invalid.collection.owned) == STARTERS
    assert not invalid.collection.checkin_day
    legacy_equipment = decode({"schema_version": 2, "settings": {"accessory": "collar", "species": "dog"},
                               "pet": {"coins": 31, "affection": 40}, "collection": {"owned": ["hat"]}})
    assert legacy_equipment.settings.equipment == (("collar", "Original"),)
    assert legacy_equipment.pet.coins == 31 and legacy_equipment.pet.affection == 40
    assert "hat" in legacy_equipment.collection.owned


def test_personality_changes_roaming_rest_and_decay(clock):
    playful = Simulation(Pet(), clock, Random(1))
    sleepy = Simulation(Pet(), clock, Random(1))
    independent = Simulation(Pet(), clock, Random(1))
    playful.configure(Settings(personality="playful"))
    sleepy.configure(Settings(personality="sleepy"))
    independent.configure(Settings(personality="independent"))
    assert playful.roam_until < sleepy.roam_until
    clock.now = sleepy.roam_until
    assert sleepy.behavior() == State.WALK
    clock.now = sleepy.roam_until
    sleepy.behavior()
    for _ in range(18):
        clock.now = sleepy.roam_until
        if sleepy.behavior() == State.SLEEP:
            break
    assert sleepy.nap_until > clock.now
    independent.advance()
    playful.advance()
    assert independent.pet.happiness > playful.pet.happiness


def test_each_species_accessory_layer_and_mirror(application):
    assets = Assets()
    for state, frames in assets.frames.items():
        for index in range(len(frames)):
            base = []
            for species in SPECIES:
                settings = Settings(species=species)
                original = assets.frame(state, index, assets.canvas, 1, False, settings).toImage()
                assert original.hasAlphaChannel()
                base.append(original)
                for item in ITEMS.values():
                    if item.kind != "accessory":
                        continue
                    dressed = replace(settings, equipment=((item.value, item.palettes[0]),))
                    layer = assets.frame(state, index, assets.canvas, 1, False, dressed).toImage()
                    left = assets.frame(state, index, assets.canvas, 1, True, dressed).toImage()
                    if species not in item.species:
                        assert layer == original
                        continue
                    assert layer != original, (state, index, species, item.title)
                    _, points = assets.pose(state, index, species)
                    positioned = [layer for name in ("back", "front")
                                  for layer in assets.positioned_layers(points, dressed.equipment, name)]
                    assert positioned
                    for x, y, source in positioned:
                        assert 0 <= x <= assets.canvas - source.width()
                        assert 0 <= y <= assets.canvas - source.height()
                    assert left == layer.flipped(Qt.Orientation.Horizontal)
            assert base[0] != base[1] and base[0] != base[2] and base[1] != base[2]
    assert len(assets.cache) <= 96


def test_dog_face_and_collar_are_separate_for_every_pose(application):
    assets = Assets()
    for state, frames in assets.frames.items():
        for index in range(len(frames)):
            for species in SPECIES:
                raw, points = assets.pose(state, index, species)
                neck_x, neck_y, _ = points["neck"]
                assert raw.pixelColor(neck_x, neck_y).alpha() == 255
                gear = (("collar", "Original"),)
                for x, y, face in assets.positioned_layers(points, gear, "front"):
                    assert y >= points["face"][1] + 2
                if species == "dog":
                    x, y = points["nose"]
                    assert raw.pixelColor(x, y) == QColor("#211b22")
                    assert raw.pixelColor(x - 1, y) == QColor("#ffe3b7")
                    assert raw.pixelColor(x + 2, y) == QColor("#ffe3b7")


def test_layers_at_both_pet_sizes_and_slot_conflicts(application):
    assets = Assets()
    outfit = (("hat", "Pastel"), ("glasses", "Original"), ("collar", "Pastel"), ("backpack", "Original"))
    assert len(equipment_for(outfit, ITEMS, "cat")) == 4
    assert len(equipment_for(outfit, ITEMS, "bunny")) == 3
    assert len(equipment_for((*outfit, ("flower", "Original")), ITEMS, "dog")) == 4
    assert "hat" not in dict(equipment_for((*outfit, ("flower", "Original")), ITEMS, "dog"))
    assert ("scarf", "Original") in equipment_for((*outfit, ("scarf", "bad")), ITEMS)
    for species in SPECIES:
        for state in State:
            for size in PET_SIZES:
                settings = Settings(species=species, equipment=outfit)
                right = assets.frame(state, 0, size, 1, False, settings).toImage()
                left = assets.frame(state, 0, size, 1, True, settings).toImage()
                assert right.width() == size and left == right.flipped(Qt.Orientation.Horizontal)


def test_every_accessory_palette_and_compatible_outfit(application):
    assets = Assets()
    for species in SPECIES:
        settings = Settings(species=species)
        base = assets.frame(State.IDLE, 0, 48, 1, False, settings).toImage()
        for key, item in ITEMS.items():
            if item.kind != "accessory" or species not in item.species:
                continue
            prior = []
            for palette in item.palettes:
                gear = replace(settings, equipment=((key, palette),))
                rendered = assets.frame(State.IDLE, 0, 48, 1, False, gear).toImage()
                assert rendered != base, (species, key, palette)
                assert all(rendered != image for image in prior), (species, key, palette)
                prior.append(rendered)
        outfit = (("strawberry", "Original"), ("ribbon", "Pastel"), ("collar", "Original"),
                  ("glasses", "Original"), ("backpack", "Original"), ("sweater", "Original"))
        for state in State:
            combined = assets.frame(state, 0, 96, 1, False, replace(settings, equipment=outfit)).toImage()
            for item in outfit:
                less = replace(settings, equipment=tuple(entry for entry in outfit if entry != item))
                assert assets.frame(state, 0, 96, 1, False, less).toImage() != combined, (species, state, item)


def test_palettes_patterns_eyes_and_sizes(application):
    assets = Assets()
    for species in SPECIES:
        for pattern in PATTERNS:
            for eye, shade in EYES.items():
                settings = Settings(species=species, pattern=pattern, eyes=eye)
                frame, pose = assets.pose(State.IDLE, 0, species)
                rendered = assets.frame(State.IDLE, 0, 48, 1, False, settings).toImage()
                assert frame.size() == rendered.size()
                for x, y in pose["eye_marks"]:
                    assert rendered.pixelColor(x, y) == QColor(shade)


def test_personality_switch_keeps_interaction_and_progress(clock):
    pet = Pet(affection=42, coins=38)
    sim = Simulation(pet, clock, Random(9))
    sim.care("play")
    previous = replace(pet)
    for name, profile in PERSONALITIES.items():
        sim.configure(Settings(personality=name))
        assert sim.behavior() == State.PLAY
        assert sim.dialogue() in (*profile.dialogue, *profile.requests)
        assert pet == previous
    clock.now = 2
    sim.configure(Settings(personality="shy"))
    assert sim.care("pet")[0] and sim.behavior() == State.BASHFUL


def test_grid_palette_swaps_keep_outlines_and_accessory_colors(application):
    assets = Assets()
    assert assets.canvas == 48
    for species, coats in SPECIES_COATS.items():
        expected = {"cat": 10, "dog": 8, "bunny": 6}[species]
        assert len(coats) == expected
        original, pose = assets.pose(State.IDLE, 0, species)
        outline_color = QColor("#211b22").rgba()
        outlines = [(x, y) for y in range(48) for x in range(48) if original.pixel(x, y) == outline_color]
        examples = []
        for coat in coats:
            look = Settings(species=species, fur=coat, pattern=FURS[coat][4], eyes="jade",
                            equipment=(("collar", "Pastel"),))
            bare = assets.frame(State.IDLE, 0, 48, 1, False, replace(look, equipment=())).toImage()
            assert all(bare.pixel(x, y) == outline_color for x, y in outlines)
            dressed = assets.frame(State.IDLE, 0, 48, 1, False, look).toImage()
            changed = replace(look, secondary="rose", ear_color="lilac", eyes="blue")
            recolored = assets.frame(State.IDLE, 0, 48, 1, False, changed).toImage()
            assert recolored != dressed
            for px, py, layer in assets.positioned_layers(pose, look.equipment, "front", species):
                for y in range(layer.height()):
                    for x in range(layer.width()):
                        if layer.pixelColor(x, y).alpha():
                            assert dressed.pixel(px + x, py + y) == recolored.pixel(px + x, py + y)
            examples.append(bare)
        assert all(art not in examples[:index] for index, art in enumerate(examples))


def test_schema_three_preserves_progress_and_defaults_for_new_preferences():
    saved = decode({
        "schema_version": 3,
        "pet": {"name": "Bean", "coins": 74, "affection": 63},
        "settings": {"species": "dog", "fur": "rose", "personality": "cheerful", "bubbles": "off",
                     "equipment": [["collar", "Pastel"], ["ribbon", "Original"]]},
        "focus": {"completed_count": 4, "completed_minutes": 95},
        "collection": {"owned": ["rose_fur", "collar", "ribbon"], "milestone": 3},
    })
    assert (saved.pet.name, saved.pet.coins, saved.pet.affection) == ("Bean", 74, 63)
    assert saved.settings.fur == "rose" and saved.settings.personality == "cheerful"
    assert saved.settings.equipment == (("ribbon", "Original"), ("collar", "Pastel"))
    assert saved.settings.secondary == "" and saved.settings.bubble_text_size == 11 and saved.settings.bubbles == "off"
    assert saved.focus.completed_minutes == 95 and saved.focus.completed_count == 4
