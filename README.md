<div align="center">
  <img src="src/pocket_companion/assets/sprites/idle_0.png" alt="Pixel-art cat" width="96" />
  <img src="src/pocket_companion/assets/sprites/dog_idle_0.png" alt="Pixel-art dog" width="96" />
  <img src="src/pocket_companion/assets/sprites/bunny_idle_0.png" alt="Pixel-art bunny" width="96" />

  <h1>Pocket Companion</h1>
  <p><strong>A tiny pet for the corner of your screen.</strong></p>
  <p>Pick a pixel pal, dress them up, and take little breaks together.</p>

  <a href="RELEASE_NOTES.md"><img alt="Version 1.5.2" src="https://img.shields.io/badge/version-1.5.2-f6c3d7?style=for-the-badge" /></a>
  <a href="#-getting-started"><img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-c6defe?style=for-the-badge" /></a>
  <a href="pyproject.toml"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-f9dfae?style=for-the-badge" /></a>
  <a href="requirements.txt"><img alt="Built with PySide6" src="https://img.shields.io/badge/GUI-PySide6-c6e8d5?style=for-the-badge" /></a>
  <a href="#-saves-and-privacy"><img alt="Offline play" src="https://img.shields.io/badge/play-offline-ddcff5?style=for-the-badge" /></a>
  <a href="src/pocket_companion/assets/LICENSE.txt"><img alt="Pixel art CC0 1.0" src="https://img.shields.io/badge/pixel%20art-CC0%201.0-fad2bc?style=for-the-badge" /></a>
</div>

## 🐾 Meet your pocket pal

Pocket Companion is a cosy desktop pet for Windows. A cat, dog, or bunny
roams in a small transparent overlay while you work. Give them a snack,
pick an outfit, or settle in for a focus session. Everything is saved locally.

- **Raise a pet.** Feed, pet, play, and rest together. Affection levels unlock
  coin rewards.
- **Dress them up.** Mix coats, eye colours, and accessories across six
  equipment slots, then nudge each piece into place.
- **Find your rhythm.** Start a focus session or choose a quieter setup
  with stationary mode, reduced motion, and adjustable speech bubbles.
- **Make it yours.** Six themes, five size presets, and a choice of personalities
  give the same little pet very different moods.

[Getting started](#-getting-started) · [Wardrobe](#-wardrobe-and-accessories) ·
[Focus and coins](#-focus-and-coins) · [Saves](#-saves-and-privacy) ·
[Developer guide](#-developer-guide)

## 🌱 Getting started

### Open a Windows build

If you have built or received `PocketCompanion-v1.5.2-Windows.zip`, extract it
into a new folder and open **PocketCompanion.exe**. Keep the `_internal`
folder beside the executable. The build is unsigned, so Windows SmartScreen
may display a warning.

From a source checkout, use the build instructions in the
[developer guide](#-developer-guide) to create the ZIP yourself. The app
targets Windows 10 and 11 x64. See the [QA report](QA_REPORT.md) for the
verified environment and remaining platform checks.

### Run from source

Install 64-bit Python 3.12, then run these commands in PowerShell from the
repository folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = (Join-Path $PWD 'src')
.\.venv\Scripts\python.exe -m pocket_companion
```

<details>
<summary>Install the dependencies offline using a local wheelhouse</summary>

Keep the pinned packages and their dependencies in a local folder, then use
this install command in place of the regular pip step.

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links C:\path\to\wheelhouse -r requirements.txt
```

</details>

### First launch and controls

Name your companion in the welcome tutorial. To revisit the guide, choose
**Getting started** from the pet or tray menu.

| Action | Where to do it |
| --- | --- |
| Check stats, feed, pet, play, or rest | Click the pet |
| Move your companion | Drag the visible sprite |
| Open the wardrobe, boutique, or focus timer | Right-click the pet or use the notification-area icon |
| Change size | Choose **Pet Size**, or open **Wardrobe → Desktop** for a live preview |
| Pause, hide, restore, save, or quit | Use the pet menu, tray menu, or Desktop controls window if the tray is unavailable |

| Size | Tiny | Small | Normal | Large | Extra Large |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scale | 50% | 75% | 100% | 150% | 200% |
| Logical pixels | 48 | 72 | 96 | 144 | 192 |

## 🎀 Wardrobe and accessories

<div align="center">
  <img src="qa/accessory-placement.png" alt="Pocket Companion wardrobe with a cat wearing a bell collar and controls for adjusting accessory placement" width="780" />
</div>

1. Open **Wardrobe → Accessories** and click a compatible item you own.
2. Look for **Pending Apply**. You can switch wardrobe tabs and keep the item
   staged.
3. Use **Left / right** and **Up / down** to move the item in the live preview.
4. Select **Apply to Desktop** to save the outfit and its placement.
   **Reset Placement** puts an item back at its default anchor.

Start with the free **Pink ribbon** and **Bell collar**. Search or filter the
43 accessories by category, ownership, equipped status, or favourites.
Locked items can be previewed before buying them in the boutique.

The six slots are **headwear**, **hair and ears**, **neck**, **face**, **back**,
and **body**. Items sharing a slot replace each other. A flower crown occupies
both the headwear and ear slots. Species-incompatible gear is set aside and
can return when you switch back to a compatible species. Placement is saved
per species and accessory and follows your pet when they turn.

| Wardrobe tab | What you can change |
| --- | --- |
| **Appearance** | Name, species, and expression |
| **Colours** | Coat, secondary fur, pattern, eyes, and ears |
| **Accessories** | Outfit, colour variants, favourites, and placement |
| **Personality** | Movement and behaviour style, with an animation preview |
| **Themes** | Strawberry Milk, Matcha Garden, Lavender Dream, Peach Cloud, Blueberry Sky, or Midnight Moon |
| **Desktop** | Size, roaming mode, speed, monitor, speech, quiet mode, sound, and startup options |

**Cancel** discards the draft and restores the saved theme. **Restore Defaults**
resets the draft. **Reset pet progress** is a separate confirmed action that
creates a backup before resetting.

See the [coat collection](qa/coat-contact.png), [accessory catalogue](qa/accessory-contact.png),
or [speech bubble examples](qa/speech-contact.png).

## ⏳ Focus and coins

Choose **15, 25, or 50 minutes**, or enter a custom duration from **1 to 120
minutes**. You can pause, resume, or cancel. An unfinished session reopens
paused after a restart. The desktop settings can pause roaming during focus.

| Activity | Reward |
| --- | --- |
| Finish a focus session | 10 coins and 5 affection |
| Daily check-in | 3 coins |
| First feed, pet, and play of the local day | 1 coin per action |
| Complete all three daily care actions | 3 bonus coins |
| Reach a new affection level | 4 coins |

Coins are earned in the app and spent in the **Pocket boutique**. A completed
focus session is rewarded once. Cancelling a session earns no reward.

## 💾 Saves and privacy

Your save folder is usually `%LOCALAPPDATA%\Pocket Companion`. The app runs
offline and uses no accounts, telemetry, or screen captures.

| File | Purpose |
| --- | --- |
| `companion.json` | Pet progress, wardrobe, focus history, and settings |
| `companion.backup.json` | Recovery copy if the primary save is damaged |
| `companion.before-reset.json` | Snapshot made before a confirmed progress reset |
| `companion.log` | Local diagnostic log |

Version 1.5.2 reads save schemas 1–6. When upgrading, quit the older copy
before starting the new executable. You can back up the save folder while the
app is closed. If a write fails, **Save now** in the pet menu retries it.

To uninstall, turn off **Launch when I sign in to Windows** if you enabled
it, quit the app, and delete the extracted app folder. To remove your progress
too, back up the save folder and then delete it separately.

## 🛠 Developer guide

### Build, test, and inspect

With the environment from [Run from source](#run-from-source) ready, run:

```powershell
.\.venv\Scripts\python.exe -m pytest
$env:QT_QPA_PLATFORM = 'windows'
.\.venv\Scripts\python.exe -m pytest
Remove-Item Env:QT_QPA_PLATFORM
.\.venv\Scripts\python.exe scripts\build_release.py
```

The release command regenerates sprites, tests both Qt backends, builds the
Windows executable with PyInstaller, and smoke-tests a clean extraction.
The resulting ZIP is written to `release/` along with a SHA-256 printed in
the console.

To smoke-test a packaged build on its own, run the following from the
extracted app folder. Exit code `0` means the app started, rendered the
pet, and saved and reloaded the test outfit in temporary data.

```powershell
$p = Start-Process .\PocketCompanion.exe -ArgumentList '--smoke-test' -PassThru -Wait
$p.ExitCode
```

<details>
<summary>Source map and art tools</summary>

| Path | What lives there |
| --- | --- |
| [`src/pocket_companion/domain/`](src/pocket_companion/domain) | Pet behaviour, focus timing, inventory, and cosmetics |
| [`src/pocket_companion/ui/`](src/pocket_companion/ui) | Desktop overlay, wardrobe, tray, themes, and speech |
| [`src/pocket_companion/services/`](src/pocket_companion/services) | Save migration, screen geometry, and sprite compositing |
| [`src/pocket_companion/assets/`](src/pocket_companion/assets) | Original 48×48 pixel matrices, palettes, attachment points, and sprites |
| [`tests/`](tests) | Behaviour, rendering, persistence, and UI regressions |
| [`tools/`](tools) | Sprite generator and contact-sheet renderer |

To regenerate the sprite contact sheets, set `PYTHONPATH` to `src` and
run `python tools/contact_sheets.py qa` from the project root using the
Windows Qt backend.

</details>

### Testing and troubleshooting

- **The pet is hidden.** Choose **Show pet** from the Windows tray or the
  **Desktop controls** window.
- **An accessory is visible in the wardrobe only.** Open the **Owned**
  filter, click the item, and select **Apply to Desktop**.
- **The window is hard to find after a monitor change.** Open the tray menu
  and choose **Reset position**.
- **You see an application-already-running prompt.** Quit the existing
  instance through its tray menu before opening another copy.

See [QA results and manual checks](QA_REPORT.md) and [release notes](RELEASE_NOTES.md)
for verification details. Before publicly distributing a Windows binary,
review the applicable Qt terms and arrange corresponding source availability
for the bundled libraries. [Qt distribution guidance](https://www.qt.io/development/open-source-lgpl-obligations)

The original pixel art is dedicated under **CC0 1.0**. [Artwork license](src/pocket_companion/assets/LICENSE.txt)
