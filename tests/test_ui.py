from dataclasses import replace
from random import Random

import pytest
from PySide6.QtCore import QLockFile, QPoint, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox, QPushButton, QTabWidget

from pocket_companion.app import Controller, welcome
from pocket_companion.domain.cosmetics import ITEMS, THEMES
from pocket_companion.domain.simulation import State
from pocket_companion.services.storage import MAX_PET_SIZE, MIN_PET_SIZE, Save, Store
from pocket_companion.ui.tutorial import Tutorial


@pytest.fixture
def controller(application, tmp_path, clock):
    application.setQuitOnLastWindowClosed(False)
    item = Controller(application, Store(tmp_path), Save(), clock=clock, rng=Random(5), use_tray=False)
    yield item
    item.shutdown()


def test_pet_panel_tray_menu_and_clean_shutdown(controller):
    item = controller
    flags = item.overlay.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert item.overlay.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert item.overlay.width() == 96 and item.overlay.isVisible()
    assert all(not frame.isNull() for frames in item.assets.frames.values() for frame in frames)
    QTest.mouseClick(item.overlay, Qt.MouseButton.LeftButton)
    assert item.panel.isVisible()
    for action in ("feed", "pet", "play", "sleep"):
        QTest.mouseClick(item.panel.buttons[action], Qt.MouseButton.LeftButton)
    assert item.data.pet.fullness == 100 and item.data.pet.affection == 5 and item.data.pet.sleeping
    QTest.mouseClick(item.panel.buttons["sleep"], Qt.MouseButton.LeftButton)
    assert not item.data.pet.sleeping
    item.panel.close()
    assert item.overlay.isVisible()
    item.actions["pause"].trigger()
    assert item.paused
    item.actions["hide"].trigger()
    assert not item.overlay.isVisible() and not item.frame_timer.isActive()
    item.fallback_actions["show"].trigger()
    assert item.overlay.isVisible() and item.frame_timer.isActive()
    item.shutdown()
    assert not any(timer.isActive() for timer in (
        item.frame_timer, item.movement_timer, item.position_timer, item.autosave_timer, item.simulation_timer))


def test_drag_settings_and_focus_integration(controller, clock):
    item = controller
    QTest.mousePress(item.overlay, Qt.MouseButton.LeftButton, pos=QPoint(35, 35))
    QTest.mouseMove(item.overlay, QPoint(-35, -35))
    assert item.overlay.dragging and item.state == State.DRAG
    QTest.mouseRelease(item.overlay, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert item.position_timer.isActive()
    item.actions["settings"].trigger()
    settings = item.settings_panel
    settings.name.setText("Pip")
    sizes = settings.controls["size"]
    sizes.setValue(128)
    settings.options["reduced_motion"].setChecked(True)
    settings.commit()
    assert (item.data.pet.name, item.overlay.width()) == ("Pip", 128)
    item.actions["focus"].trigger()
    item.focus_panel.duration.setValue(1)
    QTest.mouseClick(item.focus_panel.main, Qt.MouseButton.LeftButton)
    clock.now = 25
    QTest.mouseClick(item.focus_panel.main, Qt.MouseButton.LeftButton)
    assert item.focus_panel.time.text() == "00:35"
    QTest.mouseClick(item.focus_panel.main, Qt.MouseButton.LeftButton)
    clock.now += 35
    item.tick()
    item.tick()
    assert item.data.pet.coins == 10 and item.store.load()[0].pet.coins == 10
    assert item.data.focus.completed_count == 1
    assert item.focus_panel.time.text() == "01:00"
    item.store.primary.write_text("{")
    recovered, _, _ = item.store.load()
    assert recovered.pet.coins == 10 and recovered.focus.status == "idle"


def test_wardrobe_previews_cancel_apply_and_defaults(controller):
    item = controller
    item.actions["settings"].trigger()
    wardrobe = item.settings_panel
    initial = item.app.styleSheet()
    controls = wardrobe.controls
    assert wardrobe.preview.timer.isActive()
    pixmap = wardrobe.preview.art.pixmap().cacheKey()
    controls["species"].setCurrentIndex(controls["species"].findData("bunny"))
    controls["theme"].setCurrentIndex(controls["theme"].findData("midnight"))
    wardrobe.accessory_search.setText("Pink ribbon")
    wardrobe.toggle_accessory()
    assert item.app.styleSheet() != initial
    assert wardrobe.preview.art.pixmap().cacheKey() != pixmap
    assert item.data.settings.species == "cat"
    wardrobe.reject()
    assert item.app.styleSheet() == initial and not wardrobe.preview.timer.isActive()

    item.show_settings()
    wardrobe = item.settings_panel
    for key, value in (("species", "dog"), ("theme", "matcha"), ("mode", "taskbar"), ("bubbles", "off")):
        control = wardrobe.controls[key]
        control.setCurrentIndex(control.findData(value))
    wardrobe.commit()
    data, _, _ = item.store.load()
    assert (data.settings.species, data.settings.theme, data.settings.mode) == ("dog", "matcha", "taskbar")
    item.say("A test")
    assert not item.bubble.isVisible()
    item.show_settings()
    item.settings_panel.defaults()
    assert item.settings_panel.draft().species == "cat"
    assert item.settings_panel.draft().theme == "strawberry"
    item.settings_panel.reject()
    assert item.data.settings.theme == "matcha"


def test_shop_purchase_confirmation_equipment_and_checkin(controller, monkeypatch):
    item = controller
    item.data.pet.coins = 20
    item.actions["shop"].trigger()
    shop = item.shop
    shop.items.setCurrentRow(list(ITEMS).index("hat"))
    assert "Locked" in shop.items.currentItem().text()
    assert not shop.wear.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    QTest.mouseClick(shop.buy, Qt.MouseButton.LeftButton)
    assert item.data.pet.coins == 20
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    QTest.mouseClick(shop.buy, Qt.MouseButton.LeftButton)
    assert "Owned" in shop.items.currentItem().text()
    QTest.mouseClick(shop.wear, Qt.MouseButton.LeftButton)
    assert "Equipped" in shop.items.currentItem().text()
    assert item.store.load()[0].settings.equipment == (("hat", "Original"),)
    QTest.mouseClick(shop.wear, Qt.MouseButton.LeftButton)
    assert not item.data.settings.equipment
    QTest.mouseClick(shop.daily, Qt.MouseButton.LeftButton)
    assert item.data.pet.coins == 11 and not shop.daily.isEnabled()
    assert item.checkin() == 0


def test_outfit_staging_filter_variants_and_species_switch(controller):
    item = controller
    item.data.collection.owned.extend(("hat", "glasses", "backpack"))
    item.show_settings()
    wardrobe = item.settings_panel
    wardrobe.accessory_search.setText("Strawberry")
    assert not wardrobe.wear_button.isEnabled()
    assert "strawberry" in dict(wardrobe.look()[0].equipment)
    assert not wardrobe.draft().equipment
    for name in ("Mushroom", "Round glasses", "Bell collar", "Mini backpack"):
        wardrobe.accessory_search.setText(name)
        wardrobe.toggle_accessory()
    wardrobe.accessory_search.setText("Bell collar")
    wardrobe.accessory_color.setCurrentText("Pastel")
    wardrobe.toggle_favorite()
    assert len(wardrobe.draft().equipment) == 4
    species = wardrobe.controls["species"]
    species.setCurrentIndex(species.findData("bunny"))
    wardrobe.accessory_search.setText("Mushroom")
    assert "Set aside" in wardrobe.accessories.currentItem().text()
    assert not wardrobe.try_button.isEnabled()
    species.setCurrentIndex(species.findData("dog"))
    assert "Pending Apply" in wardrobe.accessories.currentItem().text()
    wardrobe.accessory_search.clear()
    wardrobe.accessory_filter.setCurrentText("Favourites")
    assert wardrobe.accessories.count() == 1
    personality = wardrobe.controls["personality"]
    personality.setCurrentIndex(personality.findData("cheerful"))
    assert "celebratory" in wardrobe.bio.text()
    assert not item.data.settings.equipment and item.data.settings.personality == "gentle"
    wardrobe.commit()
    restored, _, _ = item.store.load()
    assert restored.settings.personality == "cheerful" and restored.settings.species == "dog"
    assert dict(restored.settings.equipment)["collar"] == "Pastel" and restored.settings.favorites == ("collar",)
    assert item.overlay.settings == restored.settings

    item.show_settings()
    wardrobe = item.settings_panel
    wardrobe.preview_state.setCurrentIndex(wardrobe.preview_state.findData(State.IDLE))
    wardrobe.options["reduced_motion"].setChecked(True)
    wardrobe.preview_left.setChecked(True)
    wardrobe.preview.refresh()
    settings, state, left = wardrobe.look()
    assert settings.equipment == restored.settings.equipment and state == State.IDLE and left
    assert wardrobe.preview.art.pixmap().cacheKey() == item.assets.frame(
        state, 0, wardrobe.preview.sprite_size, wardrobe.preview.devicePixelRatioF(), True, settings
    ).cacheKey()
    wardrobe.remove_all_accessories()
    assert not wardrobe.draft().equipment
    wardrobe.defaults()
    assert not wardrobe.draft().favorites
    wardrobe.reject()
    assert item.data.settings.equipment == restored.settings.equipment


def test_speech_cooldown_context_preview_and_settings(controller, clock):
    item = controller
    settings = replace(item.data.settings, reduced_motion=True, bubbles="often", bubble_text_size=14)
    item.apply_settings(item.data.pet.name, settings)
    assert item.say("Hello!")
    assert not item.say("Too soon") and item.bubble.isVisible()
    clock.now += 3
    assert not item.say("Hello!")
    item.data.pet.fullness = 11
    first = item.contextual_dialogue()
    assert item.say(first)
    assert item.contextual_dialogue() != first
    clock.now += 8
    item.update_dialogue()
    assert not item.bubble.isVisible()
    item.show_settings()
    wardrobe = item.settings_panel
    wardrobe.speech_toggle.setChecked(True)
    assert wardrobe.speech.isVisible() and wardrobe.speech.font().pointSize() == 14
    wardrobe.controls["bubble_text_size"].setValue(17)
    assert wardrobe.speech.font().pointSize() == 17
    wardrobe.reject()
    assert item.store.load()[0].settings.bubble_text_size == 14


def test_size_presets_and_no_manual_resize(controller):
    item = controller
    pet = item.overlay
    area = item.screen.availableGeometry()
    item.place(area.center(), item.screen)
    floor = pet.geometry().bottom()
    pixels = pet.grab().toImage()
    assert pixels.pixelColor(4, 4).alpha() == 0 and not pet.mask().contains(QPoint(5, 5))
    assert not pet.mask().contains(QPoint(90, 90))
    QTest.mousePress(pet, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    QTest.mouseMove(pet, QPoint(-20, -20))
    QTest.mouseRelease(pet, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    assert pet.width() == 96 and not pet.dragging and not item.panel.isVisible()
    item.show_settings()
    wardrobe = item.settings_panel
    sizes = wardrobe.pet_size
    sizes.increase.click()
    assert sizes.value() == 144 and wardrobe.preview.sprite_size == 144 and pet.width() == 96
    sizes.reset.click()
    sizes.decrease.click()
    assert sizes.value() == 72 and wardrobe.preview.sprite_size == 72
    wardrobe.commit()
    assert pet.width() == 72 and pet.geometry().bottom() == floor
    for value in (MAX_PET_SIZE, MIN_PET_SIZE, 96):
        item.actions[f"size_{value}"].trigger()
        assert pet.width() == value and area.contains(pet.geometry())
        assert item.store.load()[0].settings.size == value


def test_select_preview_apply_and_remove_visible_outfit(controller, application):
    item = controller
    item.show_settings()
    wardrobe = item.settings_panel
    wardrobe.options["reduced_motion"].setChecked(True)
    wardrobe.preview.refresh()
    bare_preview = wardrobe.preview.art.pixmap().toImage()
    bare_overlay = item.overlay.grab().toImage()
    wardrobe.accessory_search.setText("Pink ribbon")
    assert wardrobe.preview.art.pixmap().toImage() != bare_preview
    assert not wardrobe.draft().equipment
    wardrobe.toggle_accessory()
    wardrobe.accessory_search.setText("Bell collar")
    wardrobe.accessory_color.setCurrentText("Pastel")
    assert "collar" not in dict(wardrobe.draft().equipment)
    wardrobe.commit()
    application.processEvents()
    assert item.overlay.grab().toImage() != bare_overlay
    restored, _, _ = item.store.load()
    assert len(restored.settings.equipment) == 2
    assert dict(restored.settings.equipment)["collar"] == "Pastel"
    item.show_settings()
    item.settings_panel.remove_all_accessories()
    item.settings_panel.commit()
    application.processEvents()
    assert item.overlay.grab().toImage() == bare_overlay


def test_apply_leaves_locked_and_stopped_previews_unequipped(controller):
    for search, stop in (("Mushroom", False), ("Pink ribbon", True)):
        controller.show_settings()
        wardrobe = controller.settings_panel
        wardrobe.accessory_search.setText(search)
        assert wardrobe.look()[0].equipment
        if stop:
            wardrobe.preview_accessory()
        wardrobe.commit()
        assert not controller.overlay.settings.equipment
        assert not controller.store.load()[0].settings.equipment


def test_owned_click_survives_tab_switch_and_placement_updates_desktop(controller, application):
    item = controller
    bare = item.overlay.grab().toImage()
    item.show_settings()
    wardrobe = item.settings_panel
    tabs = wardrobe.findChild(QTabWidget)
    tabs.setCurrentIndex(2)
    wardrobe.accessory_search.setText("Pink ribbon")
    row = wardrobe.accessories.currentItem()
    QTest.mouseClick(wardrobe.accessories.viewport(), Qt.MouseButton.LeftButton,
                     pos=wardrobe.accessories.visualItemRect(row).center())
    assert wardrobe.draft().equipment == (("ribbon", "Original"),)
    original_placement = wardrobe.preview.art.pixmap().toImage()
    wardrobe.position_x.setValue(6)
    wardrobe.position_y.setValue(-3)
    assert wardrobe.preview.art.pixmap().toImage() != original_placement
    tabs.setCurrentIndex(0)
    wardrobe.commit()
    application.processEvents()
    moved = item.overlay.grab().toImage()
    assert moved != bare
    restored, _, _ = item.store.load()
    assert restored.settings.equipment == (("ribbon", "Original"),)
    assert restored.settings.accessory_offsets == (("cat", "ribbon", 6, -3),)
    item.show_settings()
    wardrobe = item.settings_panel
    wardrobe.accessory_search.setText("Pink ribbon")
    wardrobe.reset_position.click()
    wardrobe.commit()
    application.processEvents()
    reset = item.overlay.grab().toImage()
    assert reset != moved and reset != bare
    assert not item.store.load()[0].settings.accessory_offsets


def test_tutorial_acceptance_and_saved_launch(application, tmp_path):
    store = Store(tmp_path)
    data, _, fresh = store.load()
    assert fresh
    exercised = []

    def complete_tutorial():
        tutorial = next(widget for widget in application.topLevelWidgets() if isinstance(widget, Tutorial))
        button = next(button for button in tutorial.findChildren(QPushButton) if button.isDefault())
        tutorial.name.setText(" ")
        exercised.append(not button.isEnabled())
        tutorial.name.setText("  Bean  ")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)

    QTimer.singleShot(0, complete_tutorial)
    assert welcome(data) and exercised == [True]
    from pocket_companion.domain.focus import Focus
    store.save(data, Focus(data.focus))
    restored, _, fresh = store.load()
    assert restored.pet.name == "Bean" and not fresh


def test_user_save_lock_refuses_a_second_writer(tmp_path):
    first = QLockFile(str(tmp_path / "companion.lock"))
    second = QLockFile(str(tmp_path / "companion.lock"))
    assert first.tryLock(0)
    assert not second.tryLock(0)
    first.unlock()
    assert second.tryLock(0)
    second.unlock()


def test_each_theme_preview_and_cancel(controller):
    item = controller
    item.show_settings()
    wardrobe = item.settings_panel
    field = wardrobe.controls["theme"]
    original = item.app.styleSheet()
    seen = set()
    for theme, (_, _, card, _, _, _) in THEMES.items():
        field.setCurrentIndex(field.findData(theme))
        current = item.app.styleSheet()
        assert card in current and current not in seen
        seen.add(current)
    wardrobe.reject()
    assert item.app.styleSheet() == original and item.data.settings.theme == "strawberry"
