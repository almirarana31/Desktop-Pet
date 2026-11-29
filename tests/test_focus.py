from pocket_companion.domain.focus import Focus, FocusData
from pocket_companion.domain.pet import Pet
from pocket_companion.services.storage import Save, Store


def test_focus_pause_resume_cancel_and_reward(clock):
    pet = Pet()
    ids = iter(("first", "second"))
    focus = Focus(FocusData(), clock, ids.__next__)
    assert not focus.start(0)
    assert focus.start(1)
    assert not focus.start(2)
    clock.now += 13
    assert focus.pause() and focus.remaining() == 47
    clock.now += 200
    assert focus.remaining() == 47 and not focus.complete(pet)
    assert focus.resume()
    clock.now += 46.9
    assert not focus.complete(pet)
    clock.now += .2
    assert focus.complete(pet) and not focus.complete(pet)
    assert (pet.coins, pet.affection, focus.data.completed_count, focus.data.completed_minutes) == (10, 5, 1, 1)
    assert focus.start(5) and focus.cancel()
    clock.now += 999
    assert not focus.complete(pet) and pet.coins == 10


def test_active_save_restores_paused_and_reward_survives_restart(tmp_path, clock):
    store = Store(tmp_path)
    data = Save()
    focus = Focus(data.focus, clock)
    assert focus.start(1)
    clock.now = 20
    store.save(data, focus)
    clock.now = 7200
    restored, _, _ = store.load()
    focus = Focus(restored.focus, clock)
    assert restored.focus.status == "paused" and focus.remaining() == 40
    assert not focus.complete(restored.pet)
    assert focus.resume()
    clock.now += 40
    assert focus.complete(restored.pet)
    store.save(restored, focus)
    again, _, _ = store.load()
    focus = Focus(again.focus, clock)
    assert not focus.complete(again.pet) and again.pet.coins == 10
    assert focus.data.completed_count == 1