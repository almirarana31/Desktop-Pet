from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from pocket_companion.services.storage import PET_SIZES


def build_menu(controller):
    menu = QMenu()
    actions = {}
    def sync_sizes():
        for size in PET_SIZES:
            actions[f"size_{size}"].setChecked(size == controller.data.settings.size)

    for name, label, callback in (
        ("show", "Show pet", controller.show_pet),
        ("hide", "Hide pet", controller.hide_pet),
        ("pause", "Pause movement", controller.toggle_pause),
        ("stats", "Pet care", controller.show_panel),
        ("focus", "Focus timer", controller.show_focus),
        ("settings", "Pet wardrobe and settings", controller.show_settings),
        ("shop", "Pocket boutique", controller.show_shop),
        ("position", "Reset position", controller.reset_position),
        ("save", "Save now", controller.persist),
        ("help", "Getting started", controller.show_help),
        ("about", "About Pocket Companion", controller.about),
        ("quit", "Quit", controller.quit),
    ):
        if name in ("stats", "about", "quit"):
            menu.addSeparator()
        if name == "position":
            sizes = menu.addMenu("Pet Size")
            for size, label in PET_SIZES.items():
                choice = sizes.addAction(label)
                choice.setCheckable(True)
                choice.triggered.connect(lambda checked=False, width=size: controller.resize_pet(width))
                actions[f"size_{size}"] = choice
        action = menu.addAction(label)
        action.triggered.connect(lambda checked=False, run=callback: run())
        actions[name] = action
    menu.aboutToShow.connect(lambda: controller.menu_opened(menu, actions))
    menu.aboutToShow.connect(sync_sizes)
    menu.aboutToHide.connect(lambda: controller.open_menus.discard(menu))
    return menu, actions


def make_tray(controller, icon):
    tray = QSystemTrayIcon(icon)
    tray.setToolTip("Pocket Companion")
    menu, actions = build_menu(controller)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: controller.show_pet()
                           if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    return tray, menu, actions
