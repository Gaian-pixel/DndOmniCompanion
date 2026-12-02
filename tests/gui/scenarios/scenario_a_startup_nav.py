"""
Scenario A — Application Startup, Navigation, Language Switch, Dialogs & Escape Shortcuts.
"""

from __future__ import annotations

import time
import traceback
from pathlib import Path

from tests.gui.fixtures.seed_data import make_seed_campaign, make_seed_characters, make_seed_map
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
    screenshots = ScreenshotEngine(reports_dir / "screenshots", capture_mode=("screen_grab" if driver._use_pyautogui else "auto"))

    with IsolatedGuiEnvironment(prefix="dnd_gui_sa_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign("campagna_test_a", make_seed_campaign(), {"radura_test.json": make_seed_map()})
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="sa_main", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 1. Launcher initial screen
            sess.assert_screen_contains(window_title_contains="Launcher", text_contains="Campagne", timeout=6.0)
            s_it = sess.capture_screenshot("sa_01_launcher_it")

            # 2. Switch language IT -> EN and back to IT via real clicks
            sess.click_widget(cls="TButton", text_contains="Italiano", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campaigns", min_diff_from=s_it, min_diff_ratio=0.02, timeout=6.0)
            s_en = sess.capture_screenshot("sa_02_launcher_en")

            sess.click_widget(cls="TButton", text_contains="English", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne", min_diff_from=s_en, min_diff_ratio=0.02, timeout=6.0)

            # 3. Navigate Campaign Library -> Back to Menu
            sess.click_widget(cls="TButton", text_contains="Campagne", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne Disponibili", timeout=6.0)
            sess.capture_screenshot("sa_03_campaign_library")
            sess.click_widget(cls="TButton", text_contains="Menu", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Launcher", timeout=6.0)

            # 4. Navigate Character Manager -> Wizard -> Back to Manager -> Back to Menu
            sess.click_widget(cls="TButton", text_contains="Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=6.0)
            sess.click_widget(cls="TButton", text_contains="Nuovo Personaggio", timeout=5.0)
            sess.assert_screen_contains(text_contains="Razza", timeout=6.0)
            sess.capture_screenshot("sa_04_wizard_step1")
            sess.click_widget(cls="TButton", text_contains="Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=6.0)
            sess.click_widget(cls="TButton", text_contains="Menu", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Launcher", timeout=6.0)

            # 5. Open Join Game modal LoginDialog -> close via Escape key -> verify clean state
            sess.click_widget(cls="TButton", text_contains="Unisciti a Partita", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Unisciti", timeout=6.0)
            sess.capture_screenshot("sa_05_login_modal")
            sess.press_key("escape")
            sess.wait_until(
                lambda: len(app.windows()) == 1 and "Launcher" in app.windows()[0]["title"],
                timeout=5.0,
                desc="LoginDialog closed via Escape",
            )

            sess.assert_no_unexpected_dialog()
            sess.assert_no_tk_errors()
            return ScenarioResult(
                name="scenario_a_startup_nav",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Main Launcher (backend={driver.backend_name})",
                expected_result="Navigate Launcher <-> Campaign Library, Character Hub <-> Wizard, IT/EN toggle, and Escape-close LoginDialog cleanly.",
                actual_result="All navigation transitions, IT<->EN toggle, and Escape dialog close passed with 0 Tk errors.",
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Startup & Launcher Navigation", "Bilingual Switch & Keyboard Shortcuts"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "sa_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="scenario_a_startup_nav",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Main Launcher (backend={driver.backend_name})",
                expected_result="Navigate Launcher <-> Campaign Library, Character Hub <-> Wizard, IT/EN toggle, and Escape-close LoginDialog.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
