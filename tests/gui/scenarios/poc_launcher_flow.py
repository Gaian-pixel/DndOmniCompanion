"""
Phase 1 Proof of Concept:
1. Launches the real `main.py` application in an isolated environment.
2. Brings the Launcher window to the foreground.
3. Captures an initial screenshot (`poc_01_launcher`).
4. Moves the desktop mouse to the Character Hub button (`Gestione Eroi` / `Character Hub`) and clicks it.
5. Types `"Aragorn"` into the search input field using real desktop keyboard input.
6. Captures another screenshot (`poc_02_char_hub_typed`).
7. Verifies UI screen transition, input value `"Aragorn"`, visual pixel diff, and zero Tk errors.
"""

from __future__ import annotations

import time
import traceback
from pathlib import Path

from tests.gui.fixtures.seed_data import make_seed_characters
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.helpers import GuiSession
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


def run_poc(reports_dir: Path, headless_driver: DesktopInputDriver | None = None) -> ScenarioResult:
    t0 = time.monotonic()
    actions = []
    shots = []
    tk_errors = []
    logs_excerpt = ""
    driver = headless_driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(reports_dir / "screenshots", capture_mode=("screen_grab" if driver._use_pyautogui else "auto"))

    with IsolatedGuiEnvironment(prefix="dnd_gui_poc_", language="it") as env:
        env.seed_characters(make_seed_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="poc_main", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 2-3. Foreground & initial screenshot
            win_mgr.focus_window(app)
            sess.assert_screen_contains(window_title_contains="Launcher", timeout=6.0)
            shot1 = sess.capture_screenshot("poc_01_launcher")

            # 4-5. Move mouse to Character Hub CTA and click
            hub_btn = sess.click_widget(cls="TButton", text_contains="Personaggi", timeout=6.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", min_diff_from=shot1, min_diff_ratio=0.05, timeout=6.0)

            # 6. Click search Entry and type "Aragorn" via desktop keyboard
            search_entry = sess.click_widget(cls="TEntry", timeout=6.0)
            sess.type_text("Aragorn")

            def _has_typed():
                ents = app.inspector.find_widgets(cls="TEntry", visible_only=True)
                return ents and ents[0].get("value") == "Aragorn"

            sess.wait_until(_has_typed, timeout=4.0, desc="Entry contains Aragorn")
            shot2 = sess.capture_screenshot("poc_02_char_hub_typed", highlight_rect=tuple(search_entry["rect"]))
            diff = screenshots.image_diff_ratio(shot1, shot2)
            sess.assert_no_tk_errors()

            return ScenarioResult(
                name="poc_launcher_flow",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Launcher window open (backend={driver.backend_name})",
                expected_result="Click Character Hub button, enter 'Aragorn' via keyboard, verify screen & input transition.",
                actual_result=f"Clicked hub at {hub_btn['rect']}, typed 'Aragorn', visual diff={diff:.3f}, 0 Tk errors.",
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Startup & Launcher Navigation"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "poc_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="poc_launcher_flow",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Launcher window (backend={driver.backend_name})",
                expected_result="Click Character Hub button, enter 'Aragorn' via keyboard, verify screen & input transition.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
