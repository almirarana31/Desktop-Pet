# Pocket Companion

DesktopPet_CODEX.md is the authoritative product specification. The target is an
offline Windows 10/11 x64 desktop companion using Python 3.12 and PySide6 Qt
Widgets. Keep save files and logs in Qt's AppLocalDataLocation and guard
production startup with QLockFile.

## Architecture and conventions

- app.py owns application lifecycle, timers, screen signals, and coordination
  between the overlay, panels, persistence, and pure domain code.
- domain/ contains care, behavior, progression and focus deadlines. Inject
  clocks and random generators in tests. Use monotonic time for live behavior
  and timezone-aware UTC for offline decay and saves.
- domain/cosmetics.py defines the catalogue, personalities and theme tokens.
  Keep unlocks, daily bookkeeping and affection milestones with the pet save.
- services/ owns validation, atomic replacement, backup, screen geometry and
  cached sprites. Keep persistence snapshots consistent across pet and focus.
- ui/ owns Qt widgets, signals, input and rendering. Keep care and reward rules
  in the domain. ui/theme.py styles every panel and ui/wardrobe.py contains
  wardrobe and boutique previews. Preserve keyboard accessibility and keep
  the overlay small.
- tools/generate_assets.py compiles original, hand-authored 48×48 pixel
  matrices and per-frame attachment points with the standard library.
  Species components and attachments live in assets/pixel_matrices.json,
  coat palettes and masks in coats.json and patterns.json, and render
  order in anatomy.json. Item art, slot occupancy, species compatibility
  and palettes live in layers.json.
- ui/speech.py paints the stepped bubble and computes monitor-safe
  placement. Keep dialogue scheduling and recurrence in the controller.
- Keep startup, simulation and rendering on the Qt event loop. Avoid blocking
  waits, frame-dependent stats, per-frame saves, global hooks and network calls.

## Milestones

1. Package layout, original art, overlay, tray and trayless controls implemented.
2. Care, animation, walking, drag and screen geometry implemented.
3. Settings, local saves, backup, recovery and single-instance guard implemented.
4. Focus timer, paused restart, rewards and notification preference implemented.
5. Domain, storage, geometry and Qt interaction tests exercised in two Qt platforms.
6. Windows onedir packaging and standalone smoke test. Interactive acceptance
   and a build using the target Python 3.12 toolchain remain release checks.
7. Version 1.1 adds the themed wardrobe, three species, cosmetics, dialogue,
   the boutique and desktop preferences. Schema 2 reads schema 1 saves and
   supplies appearance, inventory and behavior defaults.
8. Version 1.2 adds species-specific anatomy, layered outfits, searchable
   wardrobe tiles, and expanded personality behavior. Schema 3 migrates
   single-accessory saves while keeping inventory and progression.
9. Version 1.3 replaces generated shapes with pixel matrices, adds species
   coats and animations, and introduces themed speech cards. Schema 4 reads
   the first three schemas and defaults the new appearance and speech fields.
10. Version 1.4 adds a first-run tutorial, direct corner resizing and exact
    sizes in the wardrobe. Schema 5 reads earlier saves and stores arbitrary
    supported sizes. Keep the renderer's animation picker for outfit checks.

## Verification

- Run `python tools/generate_assets.py` when sprite code changes.
- Run `python -m pytest` for deterministic domain, recovery and Qt smoke checks.
- Run again with `QT_QPA_PLATFORM=windows` on Windows when changing native UI.
- Use temporary directories for all tests. Keep regular user saves untouched.
- Exercise wardrobe Cancel/Apply, purchased layers on all frames and species,
  duplicate prevention for rewards, and migration from an earlier save.
  Mock Windows startup writes and sound playback in automated tests.
  Apply must commit a compatible owned try-on, and leave locked or stopped
  try-ons out of the save. Verify rendered overlay pixels after Apply.
  Clicking owned gear stages it across tabs. Schema 6 stores validated
  offsets per species and accessory. Apply offsets to both compositor passes
  before mirroring, and include them in the pixmap cache key.
- Regenerate and inspect the QA sheets with `python tools/contact_sheets.py qa`
  using `PYTHONPATH=src` and the Windows Qt backend. Check the neck, muzzle,
  headwear and mirrored outfit columns when modifying species or accessories.
- Build with `python scripts/build_release.py` and confirm the frozen executable
  can load assets and write a test save using `--smoke-test` from a clean folder.
- Follow the interactive Windows checklist in README before marking a release
  verified. Record platform, interpreter and actual test outcomes.
