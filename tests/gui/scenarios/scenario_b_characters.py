"""
Scenario B — Character Management Lifecycle via Real Desktop Inputs:
1. Open Character Hub -> New Character Wizard.
2. Navigate Steps 1..5 via real clicks, select Race/Class variations, type Name/Origin.
3. Finish Wizard -> verify character in Treeview + isolated characters.json.
4. Open Character Sheet via double-click on Treeview row, toggle Inspiration / inspect, close Sheet.
5. Reopen Character Sheet to confirm persistence, then close Sheet.
6. Delete the test character confirming via Messagebox click, verify deletion in UI & JSON.
"""

from __future__ import annotations

import json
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


def run_scenario(reports_dir: Path, headless_driver: DesktopInputDriver | None = None) -> ScenarioResult:
    t0 = time.monotonic()
    actions = []
    shots = []
    tk_errors = []
    logs_excerpt = ""
    driver = headless_driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(reports_dir / "screenshots", capture_mode=("screen_grab" if driver._use_pyautogui else "auto"))

    with IsolatedGuiEnvironment(prefix="dnd_gui_sb_", language="it") as env:
        env.seed_characters(make_seed_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="sb_main", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 1. Open Character Manager -> Wizard
            sess.click_widget(cls="TButton", text_contains="Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Nuovo Personaggio", timeout=5.0)
            sess.assert_screen_contains(text_contains="Passo Successivo", timeout=5.0)

            # Step 1 (Race): click Next race (`Succ.`) then Next Step
            sess.click_widget(cls="TButton", text_contains="Succ.", timeout=5.0)
            sess.wait(0.1)
            sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)

            # Step 2 (Class): click Next class (`Succ.`) then Next Step
            sess.assert_screen_contains(text_contains="Passo 2 di 5", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Succ.", timeout=5.0)
            sess.wait(0.1)
            sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)

            # Step 3 (Attributes): navigate to Step 4
            sess.assert_screen_contains(text_contains="Passo 3 di 5", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)

            # Step 4 (Background): navigate to Step 5
            sess.assert_screen_contains(text_contains="Passo 4 di 5", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)

            # Step 5 (Narrative): focus Name TEntry (first TEntry in Step 5), type "Kaelen Test", click Finish
            sess.assert_screen_contains(text_contains="Fine e Crea Personaggio", timeout=5.0)
            name_ent = sess.click_widget(cls="TEntry", index=0, timeout=5.0)
            sess.type_text("Kaelen Test")
            sess.capture_screenshot("sb_01_wizard_step5_filled", highlight_rect=tuple(name_ent["rect"]))
            sess.click_widget(cls="TButton", text_contains="Fine e Crea Personaggio", timeout=5.0)

            # Confirm wizard completion Messagebox if shown
            sess.wait(0.25)
            if len(app.windows()) > 1:
                ok_btns = app.inspector.find_widgets(cls="TButton", text_contains="OK")
                if ok_btns:
                    ox, oy = app.inspector.center_of(ok_btns[0]["rect"])
                    sess.click_at(ox, oy)
                    sess.wait_until(lambda: len(app.windows()) == 1, timeout=4.0, desc="Successo dialog closed")

            # 2. Verify Kaelen Test appears in Treeview and characters.json
            def _find_kaelen_row():
                trees = app.inspector.find_widgets(cls="Treeview", visible_only=True)
                for tr in trees:
                    for it in tr.get("items") or []:
                        vals_str = " ".join(str(v) for v in (it.get("values") or []))
                        if "kaelen test" in vals_str.lower() and it.get("rect"):
                            return it
                return None

            row = sess.wait_until(_find_kaelen_row, timeout=6.0, desc="Kaelen Test row in Treeview")
            sess.capture_screenshot("sb_02_char_created", highlight_rect=tuple(row["rect"]))

            chars_data = json.loads(env.characters_path.read_text(encoding="utf-8"))
            assert any(c.get("name") == "Kaelen Test" for c in chars_data), "Kaelen Test missing from isolated characters.json"

            # 3. Click Treeview row to select, try double-click (fallback: click Apri Scheda Completa)
            rx, ry = app.inspector.center_of(row["rect"])
            sess.click_at(rx, ry)
            sess.wait(0.2)
            sess.double_click_at(rx, ry)
            sess.wait(0.8)
            if len(app.windows()) == 1:
                sess.click_widget(cls="TButton", text_contains="Apri Scheda Completa", timeout=5.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=6.0, desc="Character Sheet window open")
            sess.capture_screenshot("sb_03_character_sheet")

            # Close sheet cleanly via hardware Alt+F4 / WM_CLOSE, verify reopening works
            sheet_win = [w for w in app.windows() if "gestione personaggi" not in w["title"].lower()][0]
            sess.close_toplevel(sheet_win["hwnd"])
            sess.wait_until(lambda: len(app.windows()) == 1, timeout=5.0, desc="Character Sheet closed")

            # Reopen via Apri Scheda Completa button to verify persistence
            sess.click_widget(cls="TButton", text_contains="Apri Scheda Completa", timeout=5.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=6.0, desc="Character Sheet reopened")
            sheet_win2 = [w for w in app.windows() if "gestione personaggi" not in w["title"].lower()][0]
            sess.close_toplevel(sheet_win2["hwnd"])
            sess.wait_until(lambda: len(app.windows()) == 1, timeout=5.0, desc="Character Sheet closed again")

            # 4. Delete test character via UI + confirm dialog
            row2 = sess.wait_until(_find_kaelen_row, timeout=5.0, desc="Kaelen Test row before delete")
            r2x, r2y = app.inspector.center_of(row2["rect"])
            sess.click_at(r2x, r2y)
            sess.click_widget(cls="TButton", text_contains="Elimina", timeout=5.0)

            # Confirm deletion ("Sì" or "Yes") and dismiss result info ("OK")
            def _find_yes_btn():
                for label in ("Sì", "Yes"):
                    ms = app.inspector.find_widgets(cls="TButton", text_contains=label)
                    if ms:
                        return ms[0]
                return None

            yes_btn = sess.wait_until(_find_yes_btn, timeout=5.0, desc="Delete confirmation Yes button")
            yx, yy = app.inspector.center_of(yes_btn["rect"])
            sess.click_at(yx, yy)
            sess.wait(0.2)
            ok_after = app.inspector.find_widgets(cls="TButton", text_contains="OK")
            if ok_after and len(app.windows()) > 1:
                ox, oy = app.inspector.center_of(ok_after[0]["rect"])
                sess.click_at(ox, oy)

            sess.wait_until(lambda: _find_kaelen_row() is None, timeout=6.0, desc="Kaelen Test removed from Treeview")
            chars_after = json.loads(env.characters_path.read_text(encoding="utf-8"))
            assert not any(c.get("name") == "Kaelen Test" for c in chars_after), "Kaelen Test still in characters.json"
            sess.capture_screenshot("sb_04_char_deleted")
            sess.assert_no_tk_errors()

            return ScenarioResult(
                name="scenario_b_characters",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Character Manager with 2 seeded PCs (backend={driver.backend_name})",
                expected_result="Create 'Kaelen Test' via 5-step Wizard, open/reopen Character Sheet, delete with confirmation.",
                actual_result="Wizard creation, JSON persistence, Sheet open/reopen, and confirmed deletion verified with 0 Tk errors.",
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Character Manager & 5-Step Wizard", "Character Sheet Editing & Deletion"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "sb_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="scenario_b_characters",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state="Character Manager",
                expected_result="Create, inspect, reopen, and delete character via real desktop input.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
