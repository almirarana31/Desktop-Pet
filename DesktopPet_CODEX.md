# Pocket Companion — Codex development brief

## 1. Mission and constraints
Build a working Windows 10/11 desktop virtual pet MVP in one focused 4–8 hour development session. The pet is an unobtrusive companion for work and study, not a full-screen game. Prioritize reliable overlay behavior, interactions, persistence and a focus timer. No accounts, network calls, telemetry, paid APIs, or cloud services. Do not claim tests or Windows builds succeeded unless actually executed. If time is limited, defer optional features rather than shipping broken essentials.

## 2. Technical stack
- Python 3.12, PySide6 (Qt Widgets), standard-library JSON, pathlib, dataclasses, datetime, random, time, logging.
- pytest and pytest-qt for tests; PyInstaller for Windows packaging.
- Use a single Qt event loop, QTimer for animation and simulation; no busy loops or blocking sleeps. Separate domain logic from UI. Use dependency injection for clock and RNG so tests are deterministic.
- Store data under QStandardPaths.AppLocalDataLocation, never beside the executable. Use QLockFile to prevent concurrent instances writing the same save.

## 3. Repository structure
```text
PocketCompanion/
  AGENTS.md
  README.md
  pyproject.toml
  requirements.txt
  src/pocket_companion/
    __init__.py
    __main__.py
    app.py
    domain/{pet.py,simulation.py,focus.py}
    services/{storage.py,assets.py,screen.py}
    ui/{overlay.py,animation.py,menu.py,settings.py,tray.py}
    assets/{sprites/,manifest.json,LICENSE.txt}
  tools/generate_assets.py
  tests/{test_simulation.py,test_storage.py,test_focus.py,test_geometry.py,test_ui.py}
  packaging/pocket_companion.spec
  scripts/build_windows.ps1
```
Add package initializers as needed. Keep imports and resource lookup compatible with frozen builds. Document setup and commands in README and maintain AGENTS.md.

## 4. User experience
First launch: ask for a pet name (default Mochi, 1–24 characters), explain tray controls and spawn one cat near the bottom-right of the primary screen. No account or tutorial wall. Subsequent launches restore the pet and settings. The pet should never steal keyboard focus during autonomous motion. Clicking opens a compact non-modal interaction panel; right-click opens a menu. Dragging moves the pet and suspends autonomous motion until released. Double-click may open the stats panel. Provide Hide, Show, Pause movement, Settings, Focus timer and Quit via tray. Closing a panel must not quit the app. Quit saves and terminates all timers. If tray unavailable, expose a visible menu with Quit.

## 5. Overlay and geometry
Use a frameless translucent QWidget with Qt.Tool, Qt.FramelessWindowHint, Qt.WindowStaysOnTopHint and appropriate no-activation behavior; use WA_TranslucentBackground. Avoid a full-screen transparent window: only the small pet window should intercept mouse input. Optional click-through mode may use WindowTransparentForInput, but must remain reversible from tray. Default pet size 96 logical pixels; options 64/96/128. Use QScreen.availableGeometry() for the work area, including taskbar placement; do not draw over the taskbar by default. Clamp positions to available bounds, including negative monitor coordinates. Default to primary screen, support dragging between screens if practical; handle screen removal, DPI changes and work-area changes. Pause movement during drag, open menus, hidden state and focus mode if configured. Provide reset-position action. Do not hook global keyboard input, inspect other applications, or capture screens. Fullscreen-game detection is out of scope; provide manual hide and pause.

## 6. Pet simulation
Stats are floats clamped to 0–100: fullness (100 = fed), happiness, energy, affection. Initial values 80, 75, 80, 0. Coins start at 0. No death, illness, punishment or loss of purchased items. Active simulation uses elapsed monotonic time, not frame count. Per active minute: fullness -0.20, happiness -0.10, energy -0.15 while awake; sleeping restores energy +2/minute. Affection does not decay. Low fullness or energy triggers a gentle visual cue, not repeated notifications. Offline elapsed time uses UTC timestamps, clamped to 0–120 minutes; apply only 25% normal fullness/happiness decay, no affection loss or automatic rewards. Ignore negative elapsed time. Keep offline rules deterministic.

Actions: Feed +20 fullness (5-second cooldown); Pet +8 happiness and +2 affection (3-second cooldown); Play +15 happiness, -10 energy, +3 affection (10-second cooldown, requires energy >=10); Sleep toggles rest state, Wake exits it. All actions clamp stats and provide visible feedback. No consumable currency required for basic care. Level = 1 + floor(affection/20), capped at 6 for MVP. Optional accessories use coins earned from focus sessions, not real payments. Never create a punitive retention loop.

## 7. Animation and behavior
Implement explicit states IDLE, WALK, SLEEP, EAT, HAPPY, DRAG, FOCUS. Priority: drag > interaction animation > sleep > focus > autonomous behavior. Use a 100–125 ms frame timer and a separate movement timer (~30 ms) with elapsed time; target speed 30–55 logical pixels/sec. Idle 4–12 seconds, then optionally walk 2–5 seconds, choose direction and reverse at boundaries. Flip sprites horizontally for left/right. One-shot animations return to prior valid state. Sleep loops until wake; focus sits quietly. Hidden pet stops rendering and movement. Avoid excessive CPU use; no per-frame disk writes. Use cached pixmaps and nearest-neighbor scaling for pixel art. Include reduced-motion option that disables autonomous walking and uses static frames.

## 8. Art assets
Do not download copyrighted game sprites or rely on external art generation. Generate original simple 32x32 or 48x48 pixel-art cat frames using a deterministic Python script (Pillow or Qt image drawing). Use transparent PNGs, consistent baseline and palette. Minimum frames: idle 2, walk 4, sleep 2, eat 2, happy 2, drag 1, focus 1. Provide manifest mapping states to ordered frames, frame durations and anchor. If a frame is missing, use idle fallback and log warning. Include original asset provenance and license; do not assert rights over third-party assets. Optional second palette only after core works.

## 9. Focus timer
Default 25 minutes, presets 15/25/50 and custom 1–120. Start, pause, resume, cancel; confirmation for cancel if active. Track deadline using monotonic time while running; no decrement-per-tick drift. Show remaining MM:SS in panel and optional small tooltip. On completion award 10 coins and +5 affection exactly once per session, save immediately, display tray notification if enabled and happy animation. Cancel gives no reward. Prevent duplicate rewards after repeated callbacks or restart using session ID and atomic save. MVP restart behavior: save active session as paused with remaining duration; restore paused, never silently complete offline. No alarm audio required. Focus mode optionally disables roaming. Record completed session count and minutes.

## 10. UI and accessibility
Small clean panel with name, level, four labeled progress bars, coins, care buttons and focus shortcut. Settings: name, size, movement toggle, reduced motion, always-on-top, notifications, reset position, optional launch at startup only if implemented reliably (off by default). Use native Qt widgets and a restrained cozy palette, readable contrast, keyboard-accessible controls, tooltips and accessible names. Do not use color alone to convey stat status. Support light/dark system theme where practical. Panel should fit within current screen. Include about/version and privacy note. No placeholder buttons; hide unimplemented features.

## 11. Persistence and recovery
Versioned JSON schema: schema_version, pet {name, fullness, happiness, energy, affection, coins}, settings {size, movement, reduced_motion, always_on_top, notifications, screen_name, x, y}, focus {session_id, status, remaining_seconds, duration_seconds, completed_count, completed_minutes, last_rewarded_id}, last_saved_utc. Validate types/ranges and supply defaults for missing keys. Save atomically with temp file in same directory, flush and os.replace; maintain last-known-good backup. Save on meaningful actions, focus transitions, every 60 seconds and quit; debounce position writes. If primary save corrupt, try backup; preserve corrupt file with timestamp and inform user before resetting. Handle permission/disk errors visibly; keep in-memory state and allow retry. Never overwrite an unsupported newer schema. Use a rotating local log without personal content. Reset pet requires confirmation and preserves backup. No filesystem access outside app data and bundled resources except explicit user actions.

## 12. Implementation milestones
1. Hour 1: scaffold, original sprite generation, overlay and tray, launch smoke test.
2. Hours 2–3: animation, screen geometry, dragging, care actions and stats panel.
3. Hour 4: persistence, recovery, settings, single-instance behavior.
4. Hour 5: focus timer, rewards, pause/resume and notifications.
5. Hour 6: automated tests and edge-case fixes.
6. Hours 7–8: UI polish, Windows packaging, README, manual acceptance checks. Optional accessories only if all essentials pass.

## 13. Testing requirements
Unit tests: stat clamping, cooldowns, energy gate, elapsed-time independence, offline cap, negative clock changes, deterministic state transitions; focus pause/resume/cancel, exactly-once reward, restart paused; save roundtrip, invalid values, corrupt primary and backup recovery, unsupported schema, write failure; geometry clamp including negative coordinates and tiny work areas. Qt smoke tests (offscreen where supported): construct overlay/panel, invoke buttons, tray menu actions, hide/show and clean shutdown. Use temporary directories and fake clocks; never modify real user saves. Manual Windows checks: transparency, no focus stealing, taskbar avoidance, drag across monitors, DPI scaling, tray recovery, sleep/wake, restart persistence, packaged app asset loading, clean exit. Run pytest and report actual output. Offscreen tests do not establish native Windows overlay behavior.

## 14. Packaging and release
Provide reproducible PowerShell build script using venv, pinned tested dependencies and PyInstaller spec. Prefer onedir distribution zipped for reliable Qt plugin loading; optional onefile only if tested. Windowed executable, bundled sprites and manifest, original icon if available. No administrator privileges. Build on Windows; do not imply Linux builds create verified Windows binaries. Test from a clean folder without source tree. README: install, run from source, build, controls, save location, uninstall (explain optional data removal), privacy, known limitations, asset licenses. Include screenshots only if actually captured. No automatic update service or signing requirement; disclose unsigned executable and possible SmartScreen warning.

## 15. Acceptance criteria and handoff
A user can launch, see a transparent animated pet, drag it, interact with all four care actions, inspect stats, complete a short focus session, receive exactly one reward, quit and reopen with progress intact. Tray controls can recover a hidden pet. Pet does not cover the entire desktop with an input-blocking window. App remains responsive, works offline, and has no paid dependencies. Tests cover critical logic and documented manual checks identify any platform limitations. Report implemented/deferred features, test results, build artifact paths if created, launch commands, known bugs and next steps. Never mark an unverified feature as passed.

## 16. Explicitly out of scope
Multiplayer, cloud sync, AI chat, speech recognition, multiple pets, online shop, payments, advanced physics, macOS/Linux distribution, arbitrary sprite imports, system-wide activity monitoring. Optional cosmetics are local only and must not delay release.

## 17. Codex execution instruction
Read this file completely. Inspect repository before editing; preserve existing work. Create AGENTS.md with architecture, commands and safety constraints. Implement actual working code milestone by milestone, run tests after each subsystem, fix failures and document decisions. Do not stop at scaffolding or substitute mock UI for working functionality. Use original generated art. Keep scope within the one-day MVP. Ask only when a blocker cannot be resolved safely. If Windows is unavailable, implement and test portable logic, provide Windows build instructions and clearly mark native checks unverified. Finish with concise factual handoff.
