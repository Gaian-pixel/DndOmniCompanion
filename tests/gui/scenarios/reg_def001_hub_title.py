"""
Regression Scenario — DEF-001: Character Hub Duplicated Window Title Prefix.

Deterministically verifies across Italian and English sessions:
1. Opening Character Hub from the main Launcher.
2. Navigating back to Launcher and reopening Character Hub.
3. Toggling language IT -> EN and opening Character Manager.
Asserts the window title displays 'D&D OmniCompanion • ...' exactly once.
"""

from __future__ import annotations

import time
import traceback
from pathlib import Path

from tests.gui.fixtures.seed_data import make_regression_characters
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.helpers import GuiSession
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


def run_scenario(reports_dir: Path, headless_driver: DesktopInputDriver | None = None) -> ScenarioResult:
    t0 = time.monotonic()
    actions = []
    shots = []
    tk_errors = []
    logs_excerpt = ""
    driver = headless_driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(
        reports_dir / "screenshots",
        capture_mode=("screen_grab" if driver._use_pyautogui else "auto"),
    )

    with IsolatedGuiEnvironment(prefix="dnd_gui_reg001_", language="it") as env:
        env.seed_characters(make_regression_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="reg_def001", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 1. Open Character Hub in Italian
            sess.assert_screen_contains(window_title_contains="Launcher", text_contains="I Miei Personaggi", timeout=6.0)
            sess.click_widget(cls="TButton", text_contains="I Miei Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=6.0)
            sess.wait(0.20)
            title_it_open = app.windows()[0]["title"]
            sess.capture_screenshot("reg_def001_01_hub_it_open")

            # 2. Return to Launcher and reopen Character Hub
            sess.click_widget(cls="TButton", text_contains="Menu", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Launcher", timeout=6.0)
            sess.click_widget(cls="TButton", text_contains="I Miei Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=6.0)
            sess.wait(0.20)
            title_it_reopen = app.windows()[0]["title"]
            sess.capture_screenshot("reg_def001_02_hub_it_reopen")

            # 3. Return to Launcher, switch IT -> EN, and open Character Manager
            sess.click_widget(cls="TButton", text_contains="Menu", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Launcher", text_contains="Italiano", timeout=6.0)
            sess.click_widget(cls="TButton", text_contains="Italiano", timeout=5.0)
            sess.assert_screen_contains(text_contains="My Characters", timeout=6.0)
            sess.click_widget(cls="TButton", text_contains="My Characters", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Character Manager", timeout=6.0)
            sess.wait(0.20)
            title_en_open = app.windows()[0]["title"]
            sess.capture_screenshot("reg_def001_03_hub_en_open")

            sess.assert_no_tk_errors()

            failures = []
            if title_it_open != "D&D OmniCompanion • Gestione Personaggi":
                failures.append(f"IT initial open title={title_it_open!r} (expected 'D&D OmniCompanion • Gestione Personaggi')")
            if title_it_reopen != "D&D OmniCompanion • Gestione Personaggi":
                failures.append(f"IT reopen title={title_it_reopen!r} (expected 'D&D OmniCompanion • Gestione Personaggi')")
            if title_en_open != "D&D OmniCompanion • Character Manager":
                failures.append(f"EN open title={title_en_open!r} (expected 'D&D OmniCompanion • Character Manager')")

            if failures:
                raise AssertionError("DEF-001 confirmed: duplicated app prefix in Hub title: " + " | ".join(failures))

            return ScenarioResult(
                name="reg_def001_hub_title",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Main Launcher IT+EN (backend={driver.backend_name})",
                expected_result="Window title displays 'D&D OmniCompanion • ...' prefix once on initial open, reopen, and EN switch.",
                actual_result=f"Verified clean single prefix titles IT={title_it_open!r}, EN={title_en_open!r}.",
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Startup & Launcher Navigation"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "reg_def001_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="reg_def001_hub_title",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Main Launcher IT+EN (backend={driver.backend_name})",
                expected_result="Window title displays 'D&D OmniCompanion • ...' prefix once on initial open, reopen, and EN switch.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
