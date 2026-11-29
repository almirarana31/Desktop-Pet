from random import Random

import pytest

from pocket_companion.domain.pet import Pet
from pocket_companion.domain.simulation import Simulation, State


def test_care_clamps_and_cooldowns(clock):
    pet = Pet(fullness=95, happiness=99, affection=99, energy=10)
    sim = Simulation(pet, clock)
    assert sim.care("feed")[0] and pet.fullness == 100
    assert sim.care("pet")[0] and pet.happiness == 100 and pet.level == 6
    assert not sim.care("pet")[0]
    assert sim.care("play")[0] and pet.energy == 0
    clock.now += 5
    assert sim.care("feed")[0]
    assert not sim.care("play")[0]
    clock.now += 5
    assert not sim.care("play")[0]
    pet.energy = 10
    assert sim.care("play")[0]
    assert sim.care("sleep")[0] and pet.sleeping
    assert sim.care("sleep")[0] and not pet.sleeping


def test_elapsed_and_negative_clock(clock):
    first, second = Pet(), Pet()
    a, b = Simulation(first, clock), Simulation(second, clock)
    for _ in range(12):
        clock.now += 10
        a.advance()
    b.advance()
    for metric in ("fullness", "happiness", "energy"):
        assert getattr(first, metric) == pytest.approx(getattr(second, metric))
    assert first.energy == pytest.approx(79.7)
    clock.now -= 60
    assert a.advance() == 0
    clock.now += 60
    a.care("sleep")
    clock.now += 60
    a.advance()
    assert first.energy == pytest.approx(81.7)


def test_offline_is_capped(clock):
    pet = Pet()
    sim = Simulation(pet, clock)
    sim.offline(-60)
    assert pet == Pet()
    sim.offline(100_000)
    assert (pet.fullness, pet.happiness, pet.energy, pet.affection, pet.coins) == (74, 72, 80, 0, 0)


def test_seeded_roaming_and_state_priority(clock):
    pet = Pet()
    a, b = Simulation(pet, clock, Random(5)), Simulation(Pet(), clock, Random(5))
    assert a.behavior() == b.behavior() == State.IDLE
    clock.now = a.roam_until
    assert a.behavior() == b.behavior() == State.WALK
    assert (a.direction, a.speed, a.roam_until) == (b.direction, b.speed, b.roam_until)
    clock.now = a.roam_until
    assert a.behavior() == State.IDLE
    a.care("sleep")
    a.care("feed")
    assert a.behavior(drag=True, focus=True) == State.DRAG
    assert a.behavior(focus=True) == State.EAT
    clock.now += 2
    assert a.behavior(focus=True) == State.SLEEP
    a.care("sleep")
    assert a.behavior(focus=True) == State.STRETCH
    clock.now += 2
    assert a.behavior(focus=True) == State.FOCUS
    assert a.behavior(roam=False) == State.IDLE
