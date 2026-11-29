import json
from datetime import datetime, timezone

import pytest

from pocket_companion.domain.focus import Focus
from pocket_companion.services.storage import NewerSchema, Save, Store, decode, offline_seconds


def test_roundtrip(tmp_path):
    store = Store(tmp_path)
    data = Save()
    data.pet.name = "Miso"
    data.pet.sleeping = True
    data.pet.fullness = 42.5
    data.settings.x = -230
    data.settings.size = 128
    store.save(data, Focus(data.focus))
    restored, notices, fresh = store.load()
    assert restored.pet == data.pet and restored.settings == data.settings
    assert restored.last_saved_utc and not notices and not fresh


def test_invalid_values():
    data = decode({"pet": {"name": " ", "fullness": float("nan"), "energy": -12, "affection": 120,
                           "coins": True}, "settings": {"size": 96.0, "movement": "no", "x": False},
                   "focus": {"status": []}})
    assert (data.pet.name, data.pet.fullness, data.pet.energy, data.pet.affection, data.pet.coins) == (
        "Mochi", 80, 0, 100, 0)
    assert data.settings.movement and data.settings.x is None and data.settings.size == 96
    assert data.focus.status == "idle"


def test_corrupt_recovery(tmp_path):
    store = Store(tmp_path)
    data = Save()
    data.pet.coins = 10
    store.save(data, Focus(data.focus))
    data.pet.coins = 20
    store.save(data, Focus(data.focus))
    store.primary.write_text("{")
    recovered, messages, fresh = store.load()
    assert not fresh and recovered.pet.coins == 10 and len(messages) == 2
    assert len(list(tmp_path.glob("companion.corrupt-*.json"))) == 1
    store.backup.write_bytes(b"\xff")
    recovered, messages, fresh = store.load()
    assert fresh and recovered.pet.coins == 0 and len(messages) == 2
    assert len(list(tmp_path.glob("companion.backup.corrupt-*.json"))) == 1


def test_newer_schema_never_overwritten(tmp_path):
    store = Store(tmp_path)
    payload = json.dumps({"schema_version": 99})
    store.primary.write_text(payload)
    with pytest.raises(NewerSchema):
        store.load()
    data = Save()
    with pytest.raises(NewerSchema):
        store.save(data, Focus(data.focus))
    assert store.primary.read_text() == payload and not store.backup.exists()


def test_atomic_write_failure_preserves_primary_and_allows_retry(tmp_path, monkeypatch):
    store = Store(tmp_path)
    data = Save()
    focus = Focus(data.focus)
    store.save(data, focus)
    previous = store.primary.read_bytes()
    data.pet.coins = 10

    def fail(source, target):
        raise PermissionError("simulated disk failure")

    with monkeypatch.context() as patch:
        patch.setattr("pocket_companion.services.storage.os.replace", fail)
        with pytest.raises(PermissionError):
            store.save(data, focus)
    assert store.primary.read_bytes() == previous and data.pet.coins == 10
    assert {p.name for p in tmp_path.iterdir()} == {store.primary.name, store.backup.name}
    store.save(data, focus)
    assert store.load()[0].pet.coins == 10


def test_reset_creates_separate_archive(tmp_path):
    store = Store(tmp_path)
    old, new = Save(), Save()
    old.pet.coins = 36
    store.save(old, Focus(old.focus))
    store.save(new, Focus(new.focus), preserve_reset=True)
    store.save(new, Focus(new.focus))
    assert store.read(store.reset_backup)[0].pet.coins == 36
    assert store.load()[0].pet.coins == 0


def test_offline_timestamp():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert offline_seconds("2025-12-31T23:59:00+00:00", now) == 60
    assert offline_seconds("2030-01-01T00:00:00+00:00", now) == 0
    assert offline_seconds("2025-12-31T23:59:00", now) == 0