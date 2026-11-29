# Pocket Companion 1.5.2

- Clicking a compatible owned accessory stages it across wardrobe tabs.
  Pending Apply identifies items waiting to be saved.
- Left / right and Up / down adjust each owned accessory in the preview.
  Apply to Desktop saves the offset per species and accessory. Reset
  Placement restores the default position. Existing saves retain their gear.

# Pocket Companion 1.5.1

Apply now equips the compatible owned accessory shown in the wardrobe
preview. Locked items remain available to try on. Stop preview or Cancel
discards the temporary fitting.

# Pocket Companion 1.5.0

Extract the Windows ZIP in release/ and open PocketCompanion.exe. Keep the
bundled _internal directory alongside it.

## Changes

- Accessory selection previews immediately. Equipped gear appears on the
  desktop after Apply. Round-glasses colour variants now render distinctly.
- Removed resize grips and corner dragging. The pet keeps its transparent
  desktop overlay, with mouse input limited to visible artwork and effects.
- Added Tiny, Small, Normal, Large and Extra Large in the pet and tray menus
  and wardrobe. The wardrobe has a live size preview and increase, decrease
  and reset controls.
- Existing saves and previously chosen custom sizes are preserved.
- A single release command stages and checks the Windows ZIP before writing
  it to release/. Earlier archives were preserved in build/release-history.

## Verification and limitations

All 42 tests passed on both Qt backends. The extracted Windows 11 executable
passed its smoke test. See [QA_REPORT.md](QA_REPORT.md) for the checksum,
visual evidence and resource measurements.

The executable is unsigned. Windows 10, physical mixed-DPI monitor,
system suspension and real sign-in tests remain open. See the
[Qt binary distribution guidance](https://www.qt.io/development/open-source-lgpl-obligations)
before public redistribution.
