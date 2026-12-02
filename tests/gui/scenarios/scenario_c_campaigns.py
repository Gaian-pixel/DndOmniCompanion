"""
Scenario C — Campaign Management via Real Desktop Inputs:
1. Open Campaign Library -> click `+ Nuova Campagna`.
2. Switch Notebook tab to `Generale & Note DM`, edit Title (`Cronache di Phandalin`),
   Level (`1-5`), and Weather combobox.
3. Click `Salva`, dismiss confirmation dialog, return `← Campagne`.
4. Verify `Cronache di Phandalin` appears in Treeview & isolated campaigns dir.
5. Reopen it in Campaign Editor and confirm persisted data matches.
"""

from __future__ import annotations

import json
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

    with IsolatedGuiEnvironment(prefix="dnd_gui_sc_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign("campagna_seed", make_seed_campaign(), {"radura_test.json": make_seed_map()})
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="sc_main", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 1. Launcher -> Campaign Library -> + Nuova Campagna
            sess.click_widget(cls="TButton", text_contains="Campagne", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne Disponibili", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Nuova Campagna", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Editor Campagna", timeout=6.0)

            # 2. Switch to "Generale" tab & edit campaign fields
            sess.click_notebook_tab("Generale", timeout=5.0)
            sess.wait(0.15)
            title_ent = sess.click_widget(cls="TEntry", index=0, timeout=5.0)
            sess.clear_and_type("Cronache di Phandalin")

            sess.click_widget(cls="TEntry", index=2, timeout=5.0)
            sess.clear_and_type("1-5")

            # Change Weather combobox
            cmb = sess.click_widget(cls="TCombobox", index=0, timeout=5.0)
            sess.select_combobox_option(cmb, steps_down=1)
            sess.capture_screenshot("sc_01_campaign_editor_general", highlight_rect=tuple(title_ent["rect"]))

            # Switch back to Flusso Campagna tab to verify tab navigation, then Save
            sess.click_notebook_tab("Flusso", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Salva", index=0, timeout=5.0)

            # Dismiss "OK" confirmation popup if shown
            sess.wait(0.3)
            if len(app.windows()) > 1:
                ok_btn = app.inspector.find_widgets(cls="TButton", text_contains="OK")
                if ok_btn:
                    ox, oy = app.inspector.center_of(ok_btn[0]["rect"])
                    sess.click_at(ox, oy)
                    sess.wait_until(lambda: len(app.windows()) == 1, timeout=4.0, desc="Save dialog closed")

            # 3. Return to Campaign Library & verify listing + isolated JSON on disk
            sess.click_widget(cls="TButton", text_contains="Campagne", index=0, timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne Disponibili", timeout=6.0)

            def _find_phandalin_row():
                for tr in app.inspector.find_widgets(cls="Treeview", visible_only=True):
                    for it in tr.get("items") or []:
                        if "cronache di phandalin" in " ".join(it.get("values") or []).lower() and it.get("rect"):
                            return it
                return None

            row = sess.wait_until(_find_phandalin_row, timeout=6.0, desc="Cronache di Phandalin row in Library")
            sess.capture_screenshot("sc_02_campaign_listed", highlight_rect=tuple(row["rect"]))

            manifests = list(env.campaigns_dir.glob("*/campaign.json"))
            assert any(
                json.loads(p.read_text(encoding="utf-8")).get("name") == "Cronache di Phandalin"
                for p in manifests
            ), f"Saved campaign manifest not found in {env.campaigns_dir}"

            # 4. Select & reopen in Campaign Editor -> verify persisted fields
            rx, ry = app.inspector.center_of(row["rect"])
            sess.click_at(rx, ry)
            sess.click_widget(cls="TButton", text_contains="Modifica", timeout=5.0)
            sess.click_notebook_tab("Generale", timeout=5.0)
            sess.wait(0.15)
            ents = app.inspector.find_widgets(cls="TEntry", visible_only=True)
            assert ents[0].get("value") == "Cronache di Phandalin", f"Unexpected reopened title: {ents[0].get('value')}"
            assert ents[2].get("value") == "1-5", f"Unexpected reopened level: {ents[2].get('value')}"
            sess.capture_screenshot("sc_03_campaign_reopened")
            sess.assert_no_tk_errors()

            return ScenarioResult(
                name="scenario_c_campaigns",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Campaign Library (backend={driver.backend_name})",
                expected_result="Create, edit, save, list, and reopen 'Cronache di Phandalin' inside isolated campaigns dir.",
                actual_result=f"Campaign persisted & verified across reopen ({len(manifests)} isolated manifests), 0 Tk errors.",
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Campaign Library & Campaign Editor"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "sc_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="scenario_c_campaigns",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state="Campaign Library",
                expected_result="Create, edit, save, and reopen campaign consistently.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
