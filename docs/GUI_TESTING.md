# Autonomous Desktop GUI Testing System (`tests/gui/`)

> Real desktop input & visual verification harness for **D&D OmniCompanion** (Tkinter Client-Server architecture).

## 1. Architecture Overview

The GUI automation suite lives under [`tests/gui/`](../tests/gui/) and exercises the unmodified production application (`main.py`, `DM_GUI`, `ClientGUI`, `LoginDialog`, `CharacterManagerFrame`, `CharacterCreationWizardFrame`, `CharacterSheetFrame`, `CampaignEditorFrame`, `MapEditorWindow`) as real OS subprocesses:

| Module | Responsibility |
|---|---|
| `tests/gui/framework/desktop_driver.py` | Real OS input driver (`DesktopInputDriver`). Uses **PyAutoGUI** when running inside an unlocked interactive desktop session, and automatically falls back to Win32 `AttachThreadInput` + `SetKeyboardState` + `PostMessageW` (mouse move/click/double-click/drag/scroll, keys, hotkeys, and Unicode `WM_CHAR`) when Windows denies `SendInput`/`SetCursorPos` in non-interactive sessions. |
| `tests/gui/framework/screenshot_engine.py` | Captures full composited Z-order application screenshots (via PyAutoGUI on interactive desktops or Win32 `PrintWindow` `PW_RENDERFULLCONTENT=2`), saves step snapshots with optional cursor reticles/failure annotations, and computes image diff ratios & 64-bit dHash perceptual hashes. |
| `tests/gui/framework/isolation.py` | Ephemeral `IsolatedGuiEnvironment` injecting a subprocess `sitecustomize.py` bootstrap (`DND_MOCK_AUDIO=1`, temporary `DND_SETTINGS_PATH`, `DND_CHARACTERS_PATH`, `DND_AUTOSAVE_PATH`, isolated `campaigns/` & `client_data/`, dynamically allocated free TCP/UDP ports, and a read-only local diagnostic socket for widget geometry & Tk callback error tracking). Zero mutation of repository `client_data/`, `campaigns/`, or `manuals/`. |
| `tests/gui/framework/window_manager.py` | Subprocess launcher (`AppWindowManager`), readiness polling, focus management, in-process native Win32 resizing (`resize_window` with min/max bounds & stabilization check), log tail collection, and clean process teardown. |
| `tests/gui/framework/helpers.py` | Reusable interaction primitives (`GuiSession`: `click_at`, `double_click_at`, `right_click_at`, `drag`, `scroll`, `type_text`, `press_key`, `hotkey`, `click_widget`, `click_notebook_tab`, `select_combobox_option`, `click_menubar_item`, `assert_screen_contains`, `assert_no_tk_errors`, `resize_main_window`). |
| `tests/gui/framework/explorer.py` | Deterministic novelty-guided exploration mode (`AutonomousGuiExplorer`), using perceptual hashes (`dHash`) and widget trees to traverse screens and tabs while avoiding exit/destructive buttons and tight loops. |
| `tests/gui/framework/reporter.py` | Aggregates action timelines, screenshots, Tk errors, tracebacks, and covered GUI areas into JSON and Markdown reports (`tests/gui/reports/results/latest_report.md` and `.json`). |

## 2. Installation

Install the GUI test dependencies into your Python environment (kept separate from runtime dependencies in `requirements.txt`):

```powershell
C:\Users\gaian\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pip install -r requirements-gui-test.txt
```

(`PyAutoGUI>=0.9.54`, `Pillow>=10.0.0`, `numpy>=1.24.0`)

## 3. Running GUI Tests

All artifacts (`screenshots/`, `logs/`, `results/`) are written under `tests/gui/reports/` (gitignored).

```powershell
# Phase 1 Proof of Concept (~2.5s): Launcher -> Character Hub -> search input typing
python -X utf8 -m tests.gui.runner --poc

# Run a single functional/E2E scenario
python -X utf8 -m tests.gui.runner --scenario startup_nav
python -X utf8 -m tests.gui.runner --scenario characters
python -X utf8 -m tests.gui.runner --scenario campaigns
python -X utf8 -m tests.gui.runner --scenario vtt_map
python -X utf8 -m tests.gui.runner --scenario combat
python -X utf8 -m tests.gui.runner --scenario multiplayer_edge

# Run all E2E GUI scenarios + autonomous exploration
python -X utf8 -m tests.gui.runner --all --explore --steps 12

# Run fast unittest suite (isolation, screenshot metrics, reporter & live PoC)
python -X utf8 -m unittest tests.test_gui_automation_framework -v
```

## 4. Scenario Coverage Matrix

| Scenario Flag | Module | Covered Flows |
|---|---|---|
| `--poc` | `poc_launcher_flow.py` | Single-window launch, Character Hub navigation, real text entry |
| `--scenario startup_nav` | `scenario_a_startup_nav.py` | Launcher buttons, Campaign Library, Wizard Step 1, `LoginDialog`, `Escape` navigation, IT/EN live switch |
| `--scenario characters` | `scenario_b_characters.py` | 5-step Character Creation Wizard (`Explorer TestHero`), filter/search, `CharacterSheetFrame` HP/Notes edit + persistence, delete flow |
| `--scenario campaigns` | `scenario_c_campaigns.py` | Campaign creation in `CampaignEditorFrame`, DM notes + Save, reopen & persistence check, Launch DM Studio (`Avvia Partita`) |
| `--scenario vtt_map` | `scenario_d_vtt_map.py` | `HexMapCanvas` zoom/pan, token drag-and-drop, Grid switcher (Hex/Square/Gridless), distance ruler drag, FoW, Weather, Whiteboard draw/clear, Token right-click menu, `MapEditorWindow` via `Ctrl+K` (`Undo` + close) |
| `--scenario combat` | `scenario_e_combat_mechanics.py` | Party import, Campaign encounter deployment, NPC initiative rolls, Combat start/end modals, quick `-HP`/`+HP`, `Prono` condition dialog, `/roll 1d20+5`, Turn advance |
| `--scenario multiplayer_edge` | `scenario_f_multiplayer_edge.py` | **1 DM Server + 2 Player Clients** bidirectional token movement, chat broadcast, combat state sync, disconnect/reconnect via header pill; plus empty Wizard validation, 240-char special string, unreachable port handling, `1024x720` / `1366x768` resize |
| `--explore --steps N` | `explorer.py` | Automated screenshot-driven state discovery with loop avoidance |
| `--ai-explore --steps N` | `ai/ai_explorer.py` | Vision-driven interactive exploration via `AgentBridgeProvider`, including native `resize_window` (`width` in `640..3840`, `height` in `480..2160`) executed in-process via `AppWindowManager.resize_window()` without bypassing `window_bounds` coordinate validation |
| `--regressions` | `reg_def001..reg_def004` | Deterministic visual regression scenarios for Hub title prefix, search preview stability, responsive Wizard stepper pills, and traits wrapping |

## 5. Adding New Scenarios

1. Add a module under `tests/gui/scenarios/` exposing `run_scenario(reports_dir: Path, headless_driver: DesktopInputDriver | None = None) -> ScenarioResult`.
2. Wrap the test inside `with IsolatedGuiEnvironment(...) as env:` and `AppWindowManager`.
3. Drive all interactions through `GuiSession` (`click_widget`, `drag`, `scroll`, `type_text`, `hotkey`) — never bypass UI controls with direct app function calls.
4. Register the scenario in `tests/gui/runner.py` inside `get_scenario_registry()`.

## 6. Known Platform Notes (Windows)

- **Headless / Restricted Windows Sessions**: When Windows blocks global `SetCursorPos` / `SendInput` / `ImageGrab.grab()` (no interactive logon desktop attached), `DesktopInputDriver` and `ScreenshotEngine` automatically switch to per-HWND Win32 `PostMessageW` and `PrintWindow`, keeping desktop tests runnable both locally on an unlocked desktop (via PyAutoGUI) and in restricted CI runners.
- **Native Win32 Menubars**: Standard Tkinter `Menu` top-level cascades are OS-drawn non-client bars; `GuiSession.click_menubar_item()` activates them via `WM_SYSCOMMAND (SC_KEYMENU)` keyboard menu traversal.
- **Multi-Client `PrintWindow` Occlusion**: When multiple Tkinter processes overlap in headless/restricted sessions, Windows DWM/Tcl can suspend `WM_TIMER` (`after()` / `process_queue`) on 100%-occluded background windows when `ForegroundLockTimeout` blocks cross-process `BringWindowToTop`. Multi-process scenarios therefore tile windows at distinct `(x, y)` coordinates via `GuiSession.resize_main_window(..., x=..., y=...)`, while `ScreenshotEngine.capture_pid_window()` raises non-menu windows before `PrintWindow(PW_RENDERFULLCONTENT)` and excludes borderless `overrideredirect` toast/tooltip popups from Win32 window targeting.
- **Protected Directories**: Every test run uses isolated temporary folders, ensuring `client_data/`, `campaigns/`, and `manuals/` remain clean.
