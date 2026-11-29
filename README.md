# Pocket Companion

Pocket Companion is a small animated desktop pet for Windows 10 and 11.
Make a cat, dog, or bunny your own, care for it between tasks, and earn
coins for the Pocket boutique. It runs offline without accounts,
payments, or telemetry.

## Run on Windows

Extract `release/PocketCompanion-v1.5.2-Windows.zip` and open
`PocketCompanion.exe` from the extracted
`PocketCompanion` directory. Keep the executable and its `_internal` folder
together. The app is unsigned, so Windows SmartScreen may show a warning.

To run from source, use 64-bit Python 3.12 and PowerShell in the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = (Join-Path $PWD 'src')
.\.venv\Scripts\python.exe -m pocket_companion
```

To set up offline, use a local wheelhouse containing the pinned packages.

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links C:\path\to\wheelhouse -r requirements.txt
```

## Controls

- Click the pet for care and stats. Drag it to move it, or right-click it for
  the pet menu.
- Choose **Pet Size** in the pet or tray menu, or use the wardrobe’s **Desktop** tab.
  The five presets are Tiny (50%), Small (75%), Normal (100%), Large (150%),
  and Extra Large (200%). The wardrobe includes a live preview, a current size
  indicator and increase, decrease and reset controls. The chosen size is saved.
- The first launch opens a short tutorial with the naming prompt.
  **Getting started** in the pet and tray menus reopens the instructions.
- Use the notification-area icon to show or hide the pet, pause movement,
  open the wardrobe, boutique or focus timer, save or quit. When the tray is unavailable, a
  Desktop controls window provides the same actions.
- Use the **Pet wardrobe** to preview a species, colours, patterns, expressions,
  accessories and animations. The accessory grid can filter by category,
  ownership, equipped items or favourites. Selecting an item previews it
  immediately. Clicking a compatible owned accessory stages it even if you
  switch tabs. Use **Left / right** and **Up / down** to adjust its placement
  in the preview. **Apply to Desktop** saves the outfit and placement.
  **Reset Placement** returns the item to its default anchor.
  Theme previews update open app windows
  immediately. Apply saves the draft and Cancel restores the saved theme.
  Reset to Default resets the draft. Reset pet progress is a separate
  confirmed action with a pre-reset backup.
- The redesigned cat, dog and bunny are built from original 48×48 pixel
  matrices. The Colours tab includes 24 species coat choices plus the
  existing boutique palettes. Primary coat, secondary fur, pattern,
  eyes and ears remain independently adjustable.
- The **Pocket boutique** offers two free starter accessories and paid
  virtual cosmetics. Inspect any item in the preview, buy it with coins,
  and equip or unequip it from the boutique or wardrobe. A daily check-in
  earns 3 coins. The first feed, pet, and play action of each local day
  each earns 1 coin, with 3 bonus coins for completing all three. Each
  new affection level earns 4 coins.
- The 43 accessories span six slots. A hat, glasses, collar and backpack
  can be worn together. Items that share a slot replace one another. A flower
  crown uses both the headwear and ear slots. When a species cannot wear an
  equipped item, it is set aside and returns with a compatible species
  unless you remove or replace it.
- The **Personality** tab shows descriptions and previews a representative animation.
  Changing the personality keeps current care statistics, affection,
  coins, focus history and inventory. Use **Preview speech bubble** to see
  the current personality, theme and speech text size together.
- **Desktop** settings include pet size, speed, movement frequency, free
  roaming, taskbar-edge movement, stationary mode, preferred monitor,
  focus pause, bubble frequency and text size, quiet mode, reduced motion, and sound
  volume. Sound and startup are off by default. The Windows startup toggle
  is available in the packaged executable and writes a per-user startup
  preference when applied.
- The focus panel offers 15, 25 and 50-minute presets and custom 1–120-minute
  sessions. A completed session adds 10 coins and 5 affection. In-progress
  sessions reopen paused after a restart.

## Saves, privacy and uninstall

Saves live in Qt's AppLocalDataLocation, typically
`%LOCALAPPDATA%\Pocket Companion`. The directory contains the primary JSON
save, its backup, any recovery archives, a lock and rotating diagnostics.
It may also contain a pre-reset save. After a write error, use **Save now**
from the pet menu to retry.
Version 1.5.2 reads schema 1–6 saves. A legacy single accessory becomes
an outfit entry, with its original colour and ownership intact. Existing
coats and palettes retain their save IDs. New settings use safe defaults.

Turn off the startup setting if you enabled it. Quit the app and delete
its extracted folder to uninstall. To also remove
your pet, focus history and diagnostics, delete the app data directory after
backing up any progress you want to keep.

The program does not access the network, inspect other apps, capture screens
or monitor system-wide input. Artwork was generated for this project and is
dedicated under CC0. See [asset license](src/pocket_companion/assets/LICENSE.txt).

## Build and test

```powershell
.\.venv\Scripts\python.exe scripts\build_release.py
```

Use the Python environment from **Run on Windows**. The release script regenerates
assets, runs both Qt test suites, builds and smoke-tests the extracted app,
then writes one versioned Windows ZIP in `release/` and prints its SHA-256.
Rebuilding the same version replaces the archive after verification.
To run tests separately, use `.\.venv\Scripts\python.exe -m pytest`.
Set `$env:QT_QPA_PLATFORM = 'windows'` to exercise the Windows Qt backend.

For a standalone packaging check, extract the ZIP to an empty folder with
no source checkout and use PowerShell from the extracted app folder.

```powershell
$p = Start-Process .\PocketCompanion.exe -ArgumentList '--smoke-test' -PassThru -Wait
$p.ExitCode
```

Exit code 0 confirms that the native application started, loaded all species
and accessory layers, opened the wardrobe and boutique, displayed a speech
bubble, resized the pet, and read the chosen size back from a temporary save.

See [QA_REPORT.md](QA_REPORT.md) for test results and [RELEASE_NOTES.md](RELEASE_NOTES.md)
for version 1.5 changes and remaining platform checks.

Before public binary distribution, review the bundled Qt for Python licensing
and arrange corresponding source availability for the exact Qt binaries.
See [Qt's distribution guidance](https://www.qt.io/development/open-source-lgpl-obligations).
The verification ZIP is unsigned.

Sprite and attachment contact sheets are in [qa](qa). To regenerate them,
set `PYTHONPATH` to the source folder and run
`python tools/contact_sheets.py qa` using the Windows Qt backend.
The sheets cover every animation state, coat preset and accessory
category, plus mirrored outfits, all five size presets and bubble
placement examples.

## Interactive Windows acceptance checklist

- Open a document, type while the pet roams, and check that the editor retains
  focus. Check that the pet background is transparent and only a small
  window occupies desktop space.
- Move the taskbar or change display scaling while the app is open. Drag the
  pet between monitors, including one left of the primary, then disconnect a
  monitor. Check that the pet stays in a usable work area.
- Hide and restore the pet through the Windows tray. Feed, pet, play, sleep
  and wake. Close each panel and check that the pet stays available.
- Cycle themes, preview costumes on all species, buy an item and check that
  it is equipped after a restart. Test chimes with sound enabled, then enable
  startup, sign out and back in, and disable it again.
- Run a one-minute focus session, close and reopen the app, and confirm a
  single reward. Also quit midway through a session and verify paused restore.
- Quit through the tray and verify the pet and tray icon disappear. Repeat
  from the extracted ZIP without the source checkout.

## Known limitations

The pet uses its visible sprite and effects as the mouse interaction area.
Fullscreen apps can be accommodated with manual hide or movement pause.
Click-through is deferred. Some broad hats fit cats and dogs only.
Completed sessions can raise tray notifications subject to Windows settings.
Windows controls native title bars and notification presentation.
Integer sprite scaling is used at 48, 96, 144 and 192 px on a 100% scale display.
Other sizes and DPI settings use nearest-neighbour scaling.
The interactive checklist includes display and shell behavior that Qt smoke
tests alone cannot verify.
