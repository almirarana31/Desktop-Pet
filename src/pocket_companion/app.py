import logging
import sys
from collections import deque
from dataclasses import replace
from logging.handlers import RotatingFileHandler
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QLockFile, QObject, QPoint, QStandardPaths, QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QDialog, QLabel, QMessageBox,
    QPushButton, QSystemTrayIcon, QTabWidget, QVBoxLayout, QWidget,
)

from pocket_companion import __version__
from pocket_companion.domain.cosmetics import ITEMS, PERSONALITIES, SPECIES, equipment_for
from pocket_companion.domain.focus import Focus
from pocket_companion.domain.simulation import Simulation, State
from pocket_companion.services.assets import Assets, ROOT
from pocket_companion.services.desktop import Chime, Startup
from pocket_companion.services.screen import clamp, screen_at, spawn, taskbar_position
from pocket_companion.services.storage import MAX_PET_SIZE, MIN_PET_SIZE, NewerSchema, Save, Store, offline_seconds
from pocket_companion.ui.animation import Animation
from pocket_companion.ui.menu import FocusPanel, PetPanel
from pocket_companion.ui.overlay import Overlay
from pocket_companion.ui.speech import SpeechBubble, bubble_placement
from pocket_companion.ui.theme import apply_theme
from pocket_companion.ui.tray import build_menu, make_tray
from pocket_companion.ui.tutorial import Tutorial
from pocket_companion.ui.wardrobe import Shop, Wardrobe


class DesktopControls(QWidget):
    def closeEvent(self, event):
        if self.property("quitting"):
            event.accept()
        else:
            event.ignore()
            self.showMinimized()


class Controller(QObject):
    def __init__(self, app, store, data, *, clock=monotonic, rng=None, use_tray=True):
        super().__init__()
        self.app = app
        self.store = store
        self.chime = Chime(store.directory)
        self.startup = Startup()
        self.data = data
        self.simulation = Simulation(data.pet, clock, rng)
        self.simulation.configure(data.settings)
        self.simulation.offline(offline_seconds(data.last_saved_utc, store.utc_now()))
        self.focus = Focus(data.focus, clock)
        self.open_menus = set()
        self.paused = False
        self.save_error = False
        self.closing = False
        self.assets = Assets()
        self.preview_theme(data.settings.theme)
        self.icon = QIcon(str(ROOT / "sprites/idle_0.png"))
        self.animation = Animation(self.assets, clock)
        self.overlay = Overlay(self.assets, data.settings)
        self.overlay.clicked.connect(self.show_panel)
        self.overlay.menu_requested.connect(self.popup)
        self.overlay.dragged.connect(self.drag)
        self.overlay.dropped.connect(self.position_save)
        self.bubble = SpeechBubble(desktop=True)
        self.bubble_until = 0
        self.last_spoken = float("-inf")
        self.recent_speech = deque(maxlen=5)
        self.dialogue_at = clock() + 25
        self.panel = PetPanel(self.care, self.show_focus, self.show_settings, lambda: self.data.settings.reduced_motion)
        self.focus_panel = FocusPanel(self.focus, self.change_focus)
        self.settings_panel = None
        self.shop = None
        self.menu, self.actions = build_menu(self)
        self.tray = None
        self.fallback = None
        if use_tray and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray, self.tray_menu, self.tray_actions = make_tray(self, self.icon)
            self.tray.show()
        else:
            self.fallback_menu, self.fallback_actions = build_menu(self)
            self.fallback = DesktopControls()
            self.fallback.setObjectName("desktopControls")
            self.fallback.setWindowTitle("Pocket Companion")
            layout = QVBoxLayout(self.fallback)
            label = QLabel("Desktop controls")
            layout.addWidget(label)
            button = QPushButton("Pet menu")
            button.setMenu(self.fallback_menu)
            layout.addWidget(button)
            restore = QPushButton("Show pet")
            restore.clicked.connect(self.show_pet)
            layout.addWidget(restore)
            quit_button = QPushButton("Quit")
            quit_button.clicked.connect(self.quit)
            layout.addWidget(quit_button)
            self.fallback.show()
        self.screen = None
        self.screen_connections = set()
        for screen in app.screens():
            self.watch_screen(screen)
        app.screenAdded.connect(self.watch_screen)
        app.screenRemoved.connect(self.screen_removed)
        self.restore_position()
        self.overlay.winId()
        self.overlay.windowHandle().screenChanged.connect(self.refresh_display)
        self.movement_at = clock()
        self.state = State.IDLE
        self.walk_x = float(self.overlay.x())
        self.movement_timer = self.timer(30, self.move_tick)
        self.frame_timer = self.timer(110, self.draw_frame)
        self.simulation_timer = self.timer(250, self.tick)
        self.autosave_timer = self.timer(60_000, self.persist)
        self.position_timer = QTimer(self)
        self.position_timer.setSingleShot(True)
        self.position_timer.setInterval(800)
        self.position_timer.timeout.connect(self.persist)
        self.show_pet()

    def timer(self, interval, callback):
        timer = QTimer(self)
        timer.setInterval(interval)
        timer.timeout.connect(callback)
        timer.start()
        return timer

    def watch_screen(self, screen):
        if screen in self.screen_connections:
            return
        self.screen_connections.add(screen)
        screen.availableGeometryChanged.connect(self.reflow)
        screen.geometryChanged.connect(self.reflow)
        screen.logicalDotsPerInchChanged.connect(self.refresh_display)

    def screen_removed(self, screen):
        self.screen_connections.discard(screen)
        if self.screen == screen:
            self.screen = self.app.primaryScreen()
        QTimer.singleShot(0, self.reflow)

    def refresh_display(self, *_):
        self.overlay.update_art()

    def place(self, point, screen):
        self.screen = screen
        area = screen.availableGeometry()
        size = max(1, min(self.data.settings.size, area.width(), area.height()))
        if self.overlay.width() != size:
            self.overlay.setFixedSize(size, size)
        if self.data.settings.mode == "taskbar":
            point, self.walk_vertical = taskbar_position(point, self.overlay.width(), area, screen.geometry())
        else:
            point = clamp(point, self.overlay.width(), area)
            self.walk_vertical = False
        self.overlay.move(point)
        self.walk_x = float(self.overlay.x())
        self.walk_y = float(self.overlay.y())
        self.position_bubble()

    def preferred_screen(self):
        name = self.data.settings.monitor
        return next((screen for screen in self.app.screens() if name and screen.name() == name), None)

    def restore_position(self):
        settings = self.data.settings
        preferred = self.preferred_screen()
        screen = preferred or self.app.primaryScreen()
        if settings.screen_name:
            saved_screen = next((item for item in self.app.screens() if item.name() == settings.screen_name), None)
            if saved_screen is not None and (preferred is None or saved_screen == preferred) and settings.x is not None and settings.y is not None:
                self.place(QPoint(settings.x, settings.y), saved_screen)
                return
        self.place(spawn(self.overlay.width(), screen.availableGeometry()), screen)

    def reflow(self, *_):
        if not self.closing:
            screen = self.screen or self.app.primaryScreen()
            self.place(self.overlay.pos(), screen)
            if hasattr(self, "position_timer"):
                self.position_save()

    def reset_position(self):
        screen = self.preferred_screen() or self.app.primaryScreen()
        self.place(spawn(self.overlay.width(), screen.availableGeometry()), screen)
        self.position_save()

    def drag(self, position, pointer):
        self.bubble.hide()
        self.place(position, screen_at(self.app, pointer, self.screen))
        self.state = State.DRAG
        self.draw_frame()

    def position_save(self):
        if not self.closing:
            self.position_timer.start()

    def resize_pet(self, size):
        size = max(MIN_PET_SIZE, min(MAX_PET_SIZE, size))
        if size != self.data.settings.size:
            self.apply_settings(self.data.pet.name, replace(self.data.settings, size=size))
            if self.settings_panel is not None and self.settings_panel.isVisible():
                self.settings_panel.pet_size.setValue(size)

    def move_tick(self):
        now = self.simulation.clock()
        elapsed = max(0, now - self.movement_at)
        self.movement_at = now
        settings = self.data.settings
        focusing = self.focus.data.status == "running" and settings.pause_during_focus
        previous = self.state
        self.state = self.simulation.behavior(
            drag=self.overlay.dragging, focus=focusing,
            roam=settings.movement and settings.mode != "stationary" and not settings.reduced_motion and not self.paused
            and self.overlay.press is None and not self.open_menus,
        )
        if self.state not in (State.WALK, State.RUN):
            return
        if previous not in (State.WALK, State.RUN):
            drift = .55 + self.simulation.profile.turns
            self.vertical_drift = self.simulation.rng.uniform(-drift, drift)
        area = self.screen.availableGeometry()
        dx = self.simulation.speed * settings.speed / 100 * min(elapsed, .15)
        if self.walk_vertical:
            self.walk_y += self.simulation.direction * dx
        else:
            self.walk_x += self.simulation.direction * dx
            if settings.mode == "desktop":
                self.walk_y += self.vertical_drift * dx
        left, top = area.x(), area.y()
        right = left + max(0, area.width() - self.overlay.width())
        bottom = top + max(0, area.height() - self.overlay.height())
        axis, low, high = (self.walk_y, top, bottom) if self.walk_vertical else (self.walk_x, left, right)
        if axis <= low or axis >= high:
            self.simulation.direction = 1 if axis <= low else -1
        self.walk_x = max(left, min(right, self.walk_x))
        self.walk_y = max(top, min(bottom, self.walk_y))
        point = QPoint(round(self.walk_x), round(self.walk_y))
        if point != self.overlay.pos():
            self.overlay.move(point)
            self.position_bubble()

    def draw_frame(self):
        pet = self.data.pet
        frame = self.animation.frame(self.state, self.data.settings.reduced_motion)
        self.overlay.display(self.state, frame, self.simulation.direction < 0,
                             pet.fullness < 25 or pet.energy < 20)

    def refresh_panels(self):
        if self.panel.isVisible():
            self.panel.refresh(self.data.pet)
        if self.focus_panel.isVisible():
            self.focus_panel.refresh()

    def tick(self):
        self.simulation.advance()
        self.complete_focus()
        self.refresh_panels()
        self.update_dialogue()

    def preview_theme(self, key):
        apply_theme(self.app, key)

    def position_bubble(self, opening=False):
        if not opening and not self.bubble.isVisible():
            return False
        area = self.screen.availableGeometry()
        pet = self.overlay.geometry()
        placement = bubble_placement(pet, self.bubble.size(), area)
        if placement is None:
            side_width = max(pet.left() - area.left(), area.right() - pet.right()) - 3
            width = max(side_width, area.width() if self.bubble.width() > area.width() else 0)
            if 88 <= width < self.bubble.width():
                self.bubble.configure(self.bubble.message, self.data.settings, width, area.height())
                if not self.bubble.limited:
                    placement = bubble_placement(pet, self.bubble.size(), area)
        if placement is None:
            self.bubble.hide()
            return False
        rect, edge, tip = placement
        self.bubble.move(rect.topLeft())
        self.bubble.aim(edge, tip)
        return True

    def say(self, message, *, priority=False):
        settings = self.data.settings
        now = self.simulation.clock()
        if not self.overlay.isVisible() or settings.quiet or settings.bubbles == "off" or self.overlay.dragging:
            return False
        if not priority and (now - self.last_spoken < 2.5 or (message in self.recent_speech and now - self.last_spoken < 24)):
            return False
        area = self.screen.availableGeometry()
        self.bubble.configure(message, settings, min(300, area.width()), area.height())
        if self.bubble.limited:
            self.bubble.hide()
            return False
        if not self.position_bubble(opening=True):
            return False
        self.bubble.present(settings.reduced_motion)
        self.last_spoken = now
        self.recent_speech.append(message)
        self.bubble_until = now + max(3.5, min(8, 1.4 + len(message) / 17))
        return True

    def contextual_dialogue(self):
        pet = self.data.pet
        hour = self.store.utc_now().astimezone().hour
        for condition, lines in (
            (pet.fullness < 28, ("Is it snack time?", "My tummy could use a tiny treat.")),
            (pet.energy < 30, ("A little rest sounds lovely.", "My paws could use a break.")),
            (pet.happiness < 35, ("A little company would be nice.", "Want to play for a moment?")),
            (pet.affection >= 70, ("No place like home with you.", "You're my favourite human.")),
            (hour < 10, ("Morning, little world!", "A fresh day for us.")),
            (hour >= 20, ("It's nice and peaceful here.", "Hope you had a good day.")),
        ):
            fresh = tuple(line for line in lines if line not in self.recent_speech)
            if condition and fresh:
                return self.simulation.rng.choice(fresh)
        return self.simulation.dialogue(self.recent_speech)

    def update_dialogue(self):
        now = self.simulation.clock()
        if self.bubble_until and now >= self.bubble_until:
            self.bubble_until = 0
            self.bubble.dismiss(self.data.settings.reduced_motion)
        if now < self.dialogue_at:
            return
        settings = self.data.settings
        interval = {"often": 50, "occasional": 165, "rare": 360, "off": 360}[settings.bubbles]
        interval *= self.simulation.profile.bubbles
        self.dialogue_at = now + interval
        if self.open_menus or self.focus.data.status == "running" or self.state == State.SLEEP:
            return
        self.say(self.contextual_dialogue())

    def complete_focus(self):
        if self.focus.complete(self.data.pet):
            extra = self.data.collection.award(self.data.pet)
            self.simulation.animate(State.HAPPY)
            self.panel.feedback.setText(f"Focus complete · +{10 + extra} coins and +5 affection")
            self.say("You did it!\nTake a little break. ♡", priority=True)
            self.play_chime()
            self.persist(checkpoint=True)
            if self.shop is not None and self.shop.isVisible():
                self.shop.refresh()
            if self.tray is not None and self.data.settings.notifications and not self.data.settings.quiet:
                self.tray.showMessage("Focus complete", f"+{10 + extra} coins and +5 affection")

    def care(self, action):
        self.simulation.advance()
        success, message = self.simulation.care(action)
        if success:
            reward = self.data.collection.care(action, self.day(), self.data.pet)
            if reward:
                message += f" · +{reward} coins"
            if action == "pet":
                self.overlay.hearts(self.simulation.profile.reaction)
            self.play_chime()
            self.say({"feed": "Yum, thank you!", "pet": "That was lovely.", "play": "Again, again!",
                      "sleep": "Sweet dreams…" if self.data.pet.sleeping else "Good morning!"}[action])
        self.panel.feedback.setText(message)
        if success:
            self.persist()
        self.refresh_panels()
        if self.shop is not None and self.shop.isVisible():
            self.shop.refresh()

    def day(self):
        return self.store.utc_now().astimezone().date().isoformat()

    def play_chime(self):
        settings = self.data.settings
        if settings.sound and not settings.quiet:
            self.chime.play(settings.volume)

    def purchase(self, key):
        if not self.data.collection.purchase(key, self.data.pet):
            return False
        self.simulation.animate(State.HAPPY)
        self.say("A new treasure!")
        self.play_chime()
        self.persist(checkpoint=True)
        self.refresh_panels()
        return True

    def equip(self, key):
        if key not in self.data.collection.owned:
            return
        item = ITEMS[key]
        settings = self.data.settings
        if item.kind == "accessory":
            if key in dict(settings.equipment):
                equipment = tuple(entry for entry in settings.equipment if entry[0] != key)
            elif settings.species in item.species:
                equipment = equipment_for((*settings.equipment, (key, item.palettes[0])), self.data.collection.owned)
            else:
                return
            settings = replace(settings, equipment=equipment)
        else:
            settings = replace(settings, fur="biscuit" if settings.fur == item.value else item.value)
        self.apply_settings(self.data.pet.name, settings)

    def checkin(self):
        reward = self.data.collection.checkin(self.day(), self.data.pet)
        if reward:
            self.simulation.animate(State.HAPPY)
            self.say("A little gift for today!")
            self.play_chime()
            self.persist(checkpoint=True)
            self.refresh_panels()
        return reward

    def change_focus(self, action, *args):
        self.complete_focus()
        transition = {"start": self.focus.start, "pause": self.focus.pause,
                      "resume": self.focus.resume, "cancel": self.focus.cancel}[action]
        if transition(*args):
            if action == "start":
                self.say("One thing at a time. You've got this!", priority=True)
            self.persist()
        self.refresh_panels()

    def apply_settings(self, name, settings):
        previous = self.data.settings
        anchor = self.overlay.pos() + QPoint(0, self.overlay.height())
        self.data.pet.name = name
        self.data.settings = settings
        self.simulation.advance()
        self.simulation.configure(settings)
        if previous.personality != settings.personality:
            self.dialogue_at = self.simulation.clock() + 25 * PERSONALITIES[settings.personality].bubbles
        self.preview_theme(settings.theme)
        if settings.quiet or settings.bubbles == "off":
            self.bubble.hide()
        elif self.bubble.isVisible():
            area = self.screen.availableGeometry()
            self.bubble.configure(self.bubble.message, settings, min(300, area.width()), area.height())
        self.overlay.configure(settings)
        if previous.monitor != settings.monitor and self.preferred_screen():
            self.reset_position()
        elif previous.size != settings.size:
            area = self.screen.availableGeometry()
            size = min(settings.size, area.width(), area.height())
            self.place(anchor - QPoint(0, size), self.screen)
        else:
            self.reflow()
        self.refresh_panels()
        self.persist()

    def reset_pet(self, parent):
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        if QMessageBox.question(parent, "Reset progress?", "Start over? A copy of the current progress will be kept.",
                                buttons, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return False
        if not self.persist():
            return False
        new_data = Save(settings=replace(self.data.settings, equipment=(), accessory_offsets=(), favorites=(), fur="biscuit"))
        new_focus = Focus(new_data.focus, self.simulation.clock)
        try:
            self.store.save(new_data, new_focus, preserve_reset=True)
        except (OSError, ValueError):
            self.report_save_error()
            return False
        self.data = new_data
        self.focus = new_focus
        self.focus_panel.focus = new_focus
        self.simulation = Simulation(new_data.pet, self.simulation.clock, self.simulation.rng)
        self.simulation.configure(new_data.settings)
        self.overlay.configure(new_data.settings)
        if self.shop is not None:
            self.shop.close()
        self.panel.feedback.clear()
        self.refresh_panels()
        return True

    def menu_opened(self, menu, actions):
        self.open_menus.add(menu)
        self.bubble.hide()
        actions["show"].setEnabled(not self.overlay.isVisible())
        actions["hide"].setEnabled(self.overlay.isVisible())
        actions["pause"].setText("Resume movement" if self.paused else "Pause movement")

    def popup(self, point):
        self.menu.popup(clamp(point, 1, self.screen.availableGeometry()))

    def show_pet(self):
        self.overlay.show()
        self.movement_at = self.simulation.clock()
        self.move_tick()
        self.draw_frame()
        self.movement_timer.start()
        self.frame_timer.start()

    def hide_pet(self):
        self.overlay.hide()
        self.bubble.hide()
        self.movement_timer.stop()
        self.frame_timer.stop()
        self.state = State.IDLE
        self.simulation.behavior(roam=False)

    def toggle_pause(self):
        self.paused = not self.paused

    def show_dialog(self, dialog):
        area = self.screen.availableGeometry()
        dialog.ensurePolished()
        size = dialog.size() if dialog.testAttribute(Qt.WidgetAttribute.WA_Resized) else dialog.sizeHint()
        size = size.expandedTo(dialog.minimumSizeHint()).boundedTo(area.size())
        dialog.resize(size)
        x = min(self.overlay.x(), area.right() - dialog.width() + 1)
        y = self.overlay.y() - dialog.height() - 8
        if y < area.top():
            y = min(self.overlay.y() + self.overlay.height() + 8, area.bottom() - dialog.height() + 1)
        dialog.move(max(area.left(), x), max(area.top(), y))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def show_panel(self):
        self.panel.refresh(self.data.pet)
        self.show_dialog(self.panel)

    def show_focus(self):
        self.focus_panel.refresh()
        self.show_dialog(self.focus_panel)

    def show_settings(self):
        if self.settings_panel is not None and self.settings_panel.isVisible():
            self.settings_panel.activateWindow()
            return
        if self.settings_panel is not None:
            self.settings_panel.deleteLater()
        if self.shop is not None:
            self.shop.close()
        self.settings_panel = Wardrobe(
            self.data, self.assets, [screen.name() for screen in self.app.screens()],
            self.apply_settings, self.preview_theme, self.reset_position, self.reset_pet, self.startup,
        )
        self.show_dialog(self.settings_panel)

    def show_shop(self):
        if self.settings_panel is not None and self.settings_panel.isVisible():
            self.settings_panel.reject()
        if self.shop is not None:
            self.shop.close()
            self.shop.deleteLater()
        self.shop = Shop(self.data, self.assets, self.purchase, self.equip, self.checkin, self.day)
        self.show_dialog(self.shop)

    def about(self):
        QMessageBox.information(self.panel if self.panel.isVisible() else self.fallback,
                                "About Pocket Companion",
                                f"Pocket Companion {__version__}\n\n"
                                "Your pet and focus history stay on this device. "
                                "No accounts, network calls or activity monitoring.")

    def show_help(self):
        Tutorial(parent=self.panel if self.panel.isVisible() else self.fallback).exec()

    def persist(self, *, checkpoint=False):
        self.position_timer.stop()
        self.simulation.advance()
        settings = self.data.settings
        settings.screen_name = self.screen.name()
        settings.x, settings.y = self.overlay.x(), self.overlay.y()
        try:
            self.store.save(self.data, self.focus, checkpoint=checkpoint)
        except (OSError, ValueError):
            self.report_save_error()
            return False
        if self.save_error:
            self.panel.feedback.setText("Progress saved.")
        self.save_error = False
        return True

    def report_save_error(self):
        self.panel.feedback.setText("Progress could not be saved. Use Save now from the pet menu to retry.")
        logging.error("Unable to write local progress")
        if not self.save_error:
            self.save_error = True
            warning = QMessageBox(QMessageBox.Icon.Warning, "Save failed",
                                  "Progress is still in memory. Use Save now from the pet menu to retry.")
            warning.setWindowModality(Qt.WindowModality.NonModal)
            self.save_warning = warning
            warning.show()

    def shutdown(self):
        self.closing = True
        for timer in (self.movement_timer, self.frame_timer, self.simulation_timer,
                      self.autosave_timer, self.position_timer):
            timer.stop()
        if self.tray is not None:
            self.tray.hide()
        if self.fallback is not None:
            self.fallback.setProperty("quitting", True)
        for widget in (self.overlay, self.bubble, self.panel, self.focus_panel, self.settings_panel, self.shop, self.fallback,
                       getattr(self, "save_warning", None)):
            if widget is not None:
                widget.close()

    def quit(self):
        self.complete_focus()
        if not self.persist():
            buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            if QMessageBox.question(None, "Quit without saving?", "Some progress could be lost.",
                                    buttons, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
        self.shutdown()
        self.app.quit()


def welcome(data):
    dialog = Tutorial(data.pet.name)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    data.pet.name = dialog.name.text().strip()
    return True


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Pocket Companion")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(ROOT / "sprites/idle_0.png")))
    app.setQuitOnLastWindowClosed(False)
    apply_theme(app, "strawberry")
    if "--smoke-test" in sys.argv[1:]:
        return smoke_test(app)
    directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    lock = QLockFile(str(directory / "companion.lock"))
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if not lock.tryLock(0):
            error = lock.error()
            if error == QLockFile.LockError.LockFailedError:
                QMessageBox.information(None, "Pocket Companion", "Pocket Companion is already running. Check the notification area.")
            else:
                QMessageBox.critical(None, "Pocket Companion", "The local save directory could not be locked.")
            return 1
        try:
            handler = RotatingFileHandler(directory / "companion.log", maxBytes=128_000, backupCount=2,
                                          encoding="utf-8")
            logging.basicConfig(level=logging.WARNING, handlers=[handler])
        except OSError:
            QMessageBox.warning(None, "Pocket Companion", "The local diagnostic log could not be opened.")
        store = Store(directory)
        data, notices, fresh = store.load()
    except (OSError, NewerSchema) as error:
        message = str(error) if isinstance(error, NewerSchema) else "The local save could not be accessed."
        QMessageBox.critical(None, "Pocket Companion", message)
        lock.unlock()
        return 1
    try:
        if notices:
            QMessageBox.warning(None, "Save recovery", "\n".join(notices))
        if fresh and not welcome(data):
            return 0
        controller = Controller(app, store, data)
        app.aboutToQuit.connect(lambda: final_save(controller))
        controller.persist()
        return app.exec()
    finally:
        lock.unlock()


def final_save(controller):
    if not controller.closing:
        controller.persist()
        controller.shutdown()


def smoke_test(app):
    """Check a clean bundled launch without touching the normal user save."""
    with TemporaryDirectory(prefix="pocket-companion-smoke-") as temporary:
        controller = Controller(app, Store(temporary), Save(), use_tray=False)

        def finish():
            loaded = all(frames and all(not frame.isNull() for frame in frames)
                         for frames in controller.assets.frames.values())
            variants = all(set(parts) == set(SPECIES) - {"cat"} and all(frames and all(not frame.isNull() for frame in frames)
                                                   for frames in parts.values())
                           for parts in controller.assets.variants.values())
            controller.show_settings()
            wardrobe = controller.settings_panel
            tabs = wardrobe.findChild(QTabWidget)
            tabs.setCurrentIndex(2)
            wardrobe.accessory_search.setText("Pink ribbon")
            wardrobe_ready = wardrobe.preview.timer.isActive() and "ribbon" in dict(wardrobe.look()[0].equipment)
            wardrobe.stage_selected_accessory()
            wardrobe.position_x.setValue(3)
            tabs.setCurrentIndex(0)
            controller.movement_timer.stop()
            controller.frame_timer.stop()
            controller.overlay.display(State.IDLE, 0, False, False)
            bare = controller.overlay.grab().toImage()
            wardrobe.commit()
            app.processEvents()
            equipped = controller.overlay.grab().toImage() != bare
            controller.show_shop()
            shop_ready = controller.shop.preview.timer.isActive()
            speech_ready = controller.say("You did it!\nTake a little break.")
            controller.actions["size_144"].trigger()
            ready = (
                loaded and variants and len(controller.assets.layers) >= 42 and wardrobe_ready and equipped
                and controller.assets.canvas == 48 and shop_ready and speech_ready
                and controller.overlay.isVisible() and controller.persist()
                and controller.store.load()[0].settings.size == 144
                and controller.store.load()[0].settings.equipment == (("ribbon", "Original"),)
                and controller.store.load()[0].settings.accessory_offsets == (("cat", "ribbon", 3, 0),)
                and not controller.overlay.mask().contains(QPoint(1, 1))
            )
            controller.shutdown()
            app.exit(0 if ready else 1)

        QTimer.singleShot(250, finish)
        return app.exec()
