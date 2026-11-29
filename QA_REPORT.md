# Pocket Companion 1.5.0 QA report

## 1.5.1 accessory follow-up

The 1.5.0 regression explicitly clicked Equip before Apply, so it missed
the case where an owned item was sitting in the try-on preview. Apply now
commits the current compatible owned try-on. The regression compares
desktop pixels and saved equipment after Apply without a separate Equip
click. Locked and stopped previews stay out of the saved outfit.

The native click-through and a species change outside the Accessories tab
were checked independently. All 43 tests passed on each Qt backend
(25.23 seconds offscreen and 24.89 seconds on Windows).

| Run information | Result |
|---|---|
| Date | 28 November 2026, Australia/Sydney |
| Environment | Windows 11 x64 build 26200, Python 3.13.3, PySide6 6.12.0, pytest 8.4.2, PyInstaller 6.22.3 |
| Native display | One monitor, 1536 × 816 logical work area, 125% scaling |
| Automated tests | 42 unique tests and 84 executions, all passed, 0 failed or skipped |
| Feature coverage rows | 21 PASS, 0 FAIL, 2 BLOCKED, 5 NOT TESTED |
| Backends | Offscreen (28.86 s) and native Windows Qt (31.44 s) |
| Data isolation | Temporary save roots for tests, captures and frozen smoke |
| Release ZIP | release/PocketCompanion-v1.5.0-Windows.zip |
| SHA-256 | 42152089221725b1e171dea2816c19cd8d3f74655458550c9ccdcce57d5f8461 |

The manual rows below are separate from the 84 pytest executions. The
cached environment ran Qt QTest with the built-in test fixture.

## Defects and corrections

| Defect | Root cause | Fix |
|---|---|---|
| Selecting an accessory left the preview undressed | The selection handler cleared try-on state. Search could retain the selected row without refreshing the preview. | Selecting or filtering previews immediately. Equip stages an owned item. Apply refreshes the overlay and saves the outfit. |
| Round-glasses variants looked identical | The indexed asset contained only the fixed outline colour. | Added palette-indexed frame details and verified the rendered palettes differ. |
| Corner chrome and transparent input area | The overlay painted grips, installed a resize cursor and handled manual resize drags. Its mouse region included empty corners. | Removed corner resizing and used a silhouette mask for the sprite and effects. Introduced five wardrobe and menu presets with a live preview. |
| Several ZIPs in the distribution folder | The earlier source and binary packaging commands used different output names and reused build directories. | Inspected all three ZIPs and confirmed distinct hashes. Moved the old source ZIP, binary ZIPs and checksum to build/release-history. The release command now verifies one staged ZIP before replacing the corresponding release. |
| Binary README linked to unavailable QA files | The binary included the repository README unchanged. | Added a standalone README.txt and LICENSE.txt to the binary and kept QA evidence in the repository. |

## Feature inventory and coverage

| Test ID | Feature | Test scenario | Expected result | Actual result | Status | Notes |
|---|---|---|---|---|---|---|
| LIFE-01 | First launch and tutorial | Enter a name, test an empty input, save and reload | Valid name persists and the next launch finds an existing save | Empty input disables Continue. Name is trimmed and restored | PASS | Real Qt dialog with a temporary store |
| LIFE-02 | Exit and tray controls | Open care, pause movement, hide, restore and shut down | App remains usable and render timers stop when hidden | Pet menu, fallback and native tray actions passed | PASS | Native tray icon and Hide and Show callbacks exercised |
| LIFE-03 | Duplicate instances | Try two locks at the same temporary save path | Only one writer at a time | Second lock refused until first released | PASS | Direct QLockFile regression |
| LIFE-04 | Launch at sign-in | Toggle Windows startup and sign out and back in | Windows follows the selected preference | Registry value handling exercised with a test double | NOT TESTED | Actual sign-in cycle still required |
| OVER-01 | Transparent overlay and drag | Inspect flags, former grip pixels and mask. Drag visible sprite | Frameless non-focusing window and movable pet | Transparent corners, mask boundaries, drag and live always-on-top flag changes passed | PASS | Native Windows at 125% scaling |
| OVER-02 | Movement modes and bounds | Seed roaming, sample stationary and roaming, clamp at taskbar edges | Position remains in the work area and movement respects the mode | State and geometry regressions and native samples passed | PASS | Includes simulated negative coordinates |
| OVER-03 | Physical multi-monitor and mixed DPI | Drag between monitors while speech is visible, then disconnect one | Pet and bubble reposition safely | One native monitor available | BLOCKED | Synthetic screen-edge geometry passed |
| OVER-04 | Foreground editor | Type in another app while the pet moves | Editor keeps focus | Qt no-focus flags verified | NOT TESTED | Real desktop interaction remains manual |
| SIZE-01 | Five size presets | Preview, increase, decrease, reset, apply and use menu | Square sizing persists and remains within bounds | Five captures and settings round-trips passed. Bottom alignment retained on resize | PASS | Previous custom sizes remain readable |
| SIZE-02 | Removed corner resizing | Click and drag from a former grip | No resize and transparent corner | Width unchanged and mouse mask excludes the corner | PASS | Source and frozen checks |
| ART-01 | Species, coats and patterns | Render each fur preset, each pattern and eye colour across species | Facial and outline pixels stay intact | Coat, marked-eye and outline assertions passed | PASS | Representative secondary and ear colour changes verified |
| ART-02 | Animations and mirroring | Render all compatible species and item combinations through every pose | Attachments remain in bounds and mirror exactly | All 162 PNGs and state/anchor regressions passed | PASS | Covers each primary accessory palette in all frames |
| WARD-01 | Select, equip, apply and remove | Inspect preview and desktop pixels before and after changes | Outfit appears and disappears on demand | Pixel comparisons passed in source. Frozen overlay pixels changed after Apply | PASS | Persisted equipment read back |
| WARD-02 | Palettes and combinations | Render each item palette and remove individual layers from a six-slot outfit | Every item makes a visible contribution | All supported colours and representative combined outfits passed | PASS | Multiple species, sizes and states |
| WARD-03 | Search, filter, favourites and drafts | Locked try-on, equip, slot conflict, species switch, cancel, reset | Draft and ownership rules hold through the flow | UI and save checks passed | PASS | Includes outfit restore behaviour |
| PET-01 | Feed, pet, play, sleep and wake | Use controls and repeat actions at stat limits | Cooldowns and stats remain valid | Qt actions, clamps, elapsed time and progression passed | PASS | Includes wake and energy recovery |
| PERS-01 | Personality | Switch every profile during active animation | Appearance, progression and currency are preserved | All profiles accepted. Seeded tests cover timing, naps and dialogue pools | PASS | Behaviour variation tested in source |
| SPEECH-01 | Speech controls | Preview, wrap, reposition, repeat, dismiss and disable | Opaque text, safe placement and cooldown | Paint, opacity and geometry tests passed | PASS | Includes negative coordinates and theme preview |
| SHOP-01 | Shop, inventory and rewards | Confirm and cancel a purchase, try insufficient funds or a duplicate, equip, claim rewards | No negative balances or repeated rewards | Transaction, indicators and persistence regressions passed | PASS | Daily check-in and affection milestones covered |
| FOCUS-01 | Focus timer | Start, pause, resume, cancel, complete and reload | Elapsed-time timer, paused restore and exactly one reward | Deterministic tests passed. A real 60-second session paid 10 coins once, verified at 61.99 seconds | PASS | Includes custom duration, focus pose and duplicate callback |
| FOCUS-02 | Sleep, suspend and notifications | Suspend Windows during focus and check notification delivery | Deadline survives suspension and settings govern notification | Physical suspend and OS toast not exercised | NOT TESTED | Deterministic elapsed-time cases passed |
| SET-01 | Themes | Preview all themes and cancel | Immediate styling and original theme restored | All six themes updated and were captured | PASS | Cross-window stylesheet |
| SET-02 | Desktop options and audio | Validate movement, speech, quiet, volume and startup preferences | Preferences persist and update the applicable controls | Native UI and preference tests passed, including generated chime volume | PASS | Audio and registry use test doubles |
| SET-03 | Audio hardware | Enable chimes on actual speakers and change volume | Playback audible at selected volume | Actual speaker output unverified | NOT TESTED | PCM and volume tests passed |
| STORE-01 | Save and recovery | Round-trip stored progress, migrate, corrupt the primary or backup and simulate write failure | Progress persists or recovers atomically | Save migration and atomic recovery regressions passed | PASS | Temporary directories only |
| BUILD-01 | Independent Windows executable | Run from clean extraction with developer Python and Qt overrides cleared | Bundled runtime starts, renders and saves, then exits | Exit code 0. Loaded assets, opened wardrobe/shop, rendered ribbon, showed speech, resized and read temporary save | PASS | No source checkout required |
| BUILD-02 | Production save location | Run normal first launch in a disposable Windows profile | Writes under LocalAppData | Production path reviewed and tests isolated | NOT TESTED | No real user save directory modified |
| BUILD-03 | Windows 10 and Python 3.12 | Repeat build and acceptance on target combinations | Equivalent results | Windows 11 and Python 3.13.3 used here | BLOCKED | Target OS and interpreter unavailable |

Additional reviewed surfaces include About and privacy, Save now, Reset
position, Getting started, Quit, Qt keyboard navigation, wardrobe name,
face and palette controls, buy/equip controls, and focus duration presets.
The application has no registered global keyboard shortcuts.

## Visual verification

- Reviewed [cat](qa/cat-contact.png), [dog](qa/dog-contact.png) and
  [bunny](qa/bunny-contact.png) pose sheets, the [coat sheet](qa/coat-contact.png),
  and [accessories](qa/accessory-contact.png). The sheets cover every species,
  animation state and accessory plus representative mirrored outfits.
- Reviewed native [overlay sizes](qa/release/overlay-sizes.png),
  [wardrobe](qa/release/wardrobe.png), [size controls](qa/release/size-settings.png),
  [boutique](qa/release/boutique.png), [all themes](qa/release/themes.png),
  [tutorial](qa/release/tutorial.png) and [speech](qa/release/speech.png).
  The captures showed visible outfits and transparent former grip areas.

## Resource sample

One Windows process ran for 60 seconds with a four-item outfit. CPU is
process CPU time as a percentage of one logical core. Memory is working
set. A multi-hour memory soak remains untested.

| Mode | Duration | CPU | Working set | Cached pixmaps |
|---|---:|---:|---:|---:|
| Stationary, animated | 20 s | 0.86% | 69.9 → 70.2 MiB | 7 |
| Roaming | 20 s | 3.51% | 70.2 → 72.1 MiB | 45 |
| Hidden | 20 s | 0.00% measured | 72.1 → 72.0 MiB | 45 |

The pixmap cache is capped at 96 entries. Both frame and movement timers
stopped while the pet was hidden.

## Release status

The end-user ZIP contains the executable, README.txt, LICENSE.txt and
the runtime directory. The required Python standard-library archive is
inside the runtime directory. Archive validation rejects an additional
nested ZIP, source modules, caches and logs.

No unresolved critical defect surfaced in the executed runs. The executable
is unsigned. Public binary distribution still needs the corresponding Qt
source and licensing arrangements described in
[Qt’s distribution guidance](https://www.qt.io/development/open-source-lgpl-obligations).
