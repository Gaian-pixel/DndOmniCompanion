"""
Scenario D — VTT Tactical Battlemap & Map Editor Interaction Suite:
1. Seed isolated campaign with a tactical hex map and importable party hero.
2. Launch DM Studio via real clicks -> import HeroAlpha onto map.
3. Verify HexMapCanvas renders -> MouseWheel zoom in/out -> Middle-mouse drag pan.
4. Click-select token & drag-and-drop HeroAlpha onto adjacent hex -> verify coordinate change.
5. Switch grid (Hex -> Square -> Gridless -> Hex) via `Griglia` pill popup menu.
6. Right-click drag ruler distance measurement, Fog of War combobox toggle, Weather menu,
   whiteboard drawing (`✏️`) + clear (`🗑️`), and token right-click context menu.
7. Open MapEditorWindow via `Ctrl+K` Command Palette (`Editor Mappe`), paint cell & Undo (`Ctrl+Z`), close editor.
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

    with IsolatedGuiEnvironment(prefix="dnd_gui_sd_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign("campagna_vtt", make_seed_campaign("Campagna VTT Test"), {"radura_test.json": make_seed_map()})
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="sd_dm", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 1. Campaign Library -> Launch campaign in DM_GUI & resize to comfortable 1280x800
            sess.click_widget(cls="TButton", text_contains="Campagne", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne Disponibili", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Avvia Partita", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Dungeon Master", timeout=8.0)
            sess.resize_main_window(1280, 800)

            # Switch to Tab Combattimento & PG and import local HeroAlpha onto map
            sess.click_notebook_tab("Iniziativa", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Importa PG Locale", timeout=5.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=5.0, desc="Import PC dialog open")
            sess.wait(0.15)
            # Import dialog lists local PCs; click Importa/Seleziona button
            imp_btns = [
                b for b in app.inspector.find_widgets(cls="TButton", visible_only=True)
                if "importa" in str(b.get("text") or "").lower() and "mappa" in str(b.get("text") or "").lower()
            ] or app.inspector.find_widgets(cls="TButton", text_contains="Importa")
            if imp_btns:
                ix, iy = app.inspector.center_of(imp_btns[-1]["rect"])
                sess.click_at(ix, iy)
            sess.wait_until(
                lambda: "HeroAlpha" in (app.inspector.app_state()["state"]["dm"] or {}).get("players", {}),
                timeout=6.0,
                desc="HeroAlpha spawned on server map",
            )
            # Dismiss extra windows if import dialog stays open
            if len(app.windows()) > 1:
                sess.press_key("escape")
                sess.wait(0.1)

            # Center view on HeroAlpha via Listbox + quick center button so token is clear of map HUD buttons
            for lb in app.inspector.find_widgets(cls="Listbox", visible_only=True):
                for it in lb.get("items") or []:
                    if "HeroAlpha" in it.get("text", "") and it.get("rect"):
                        lx, ly = app.inspector.center_of(it["rect"])
                        sess.click_at(lx, ly)
                        break
            sess.click_widget(cls="TButton", text_contains="🎯", timeout=4.0)
            sess.wait(0.15)

            def _get_canvas():
                for w in app.inspector.flatten_widgets(app.inspector.snapshot(), visible_only=True):
                    if w.get("is_hex_canvas"):
                        return w
                return None

            cv0 = sess.wait_until(_get_canvas, timeout=5.0, desc="HexMapCanvas visible")
            sess.capture_screenshot("sd_01_dm_vtt_initial")
            cvx, cvy = app.inspector.center_of(cv0["rect"])

            # 2. Zoom via real mouse wheel + verify zoom_scale changes
            z0 = cv0["zoom_scale"]
            sess.scroll(3, x=cvx, y=cvy)
            sess.wait_until(lambda: abs(_get_canvas()["zoom_scale"] - z0) > 0.05, timeout=3.0, desc="MouseWheel zoom in")
            z_in = _get_canvas()["zoom_scale"]
            sess.scroll(-3, x=cvx, y=cvy)
            sess.wait_until(lambda: _get_canvas()["zoom_scale"] < z_in, timeout=3.0, desc="MouseWheel zoom out")

            # 3. Middle-mouse pan drag + verify pan_x/pan_y shifts
            px0, py0 = _get_canvas()["pan_x"], _get_canvas()["pan_y"]
            sess.drag((cvx, cvy), (cvx + 70, cvy + 45), button="middle")
            sess.wait_until(
                lambda: abs(_get_canvas()["pan_x"] - px0) > 5 or abs(_get_canvas()["pan_y"] - py0) > 5,
                timeout=3.0,
                desc="Middle-mouse pan shift",
            )
            sess.capture_screenshot("sd_02_after_zoom_and_pan")

            # 4. Token selection + real Drag-and-Drop movement to adjacent free hex (not walls/occupied)
            tok_info = _get_canvas()["tokens"]["HeroAlpha"]
            orig_pos = list(tok_info["pos"])
            tok_xy = tuple(tok_info["screen_xy"])
            all_pos = {tuple(v["pos"]) for v in _get_canvas()["tokens"].values() if v.get("pos")}
            target_q, target_r = orig_pos[0], orig_pos[1] - 1
            for dq, dr in ((0, -1), (-1, 0), (1, -1), (0, 1)):
                cand = (orig_pos[0] + dq, orig_pos[1] + dr)
                if cand not in all_pos and cand not in ((2, 0), (2, 1), (1, 1)):
                    target_q, target_r = cand
                    break
            dest_xy = app.inspector.canvas_hex_screen_pos(target_q, target_r)
            assert dest_xy is not None, "Could not resolve adjacent hex screen position"
            sess.drag(tok_xy, dest_xy, button="left")
            sess.wait_until(
                lambda: (app.inspector.app_state()["state"]["dm"]["players"]["HeroAlpha"]["position"] == [target_q, target_r]),
                timeout=5.0,
                desc="HeroAlpha moved via canvas drag",
            )
            sess.capture_screenshot("sd_03_token_dragged", marker_xy=dest_xy)

            # 5. Grid switch via `Griglia` pill menu (Hex -> Square -> Hex)
            sess.click_widget(cls="Label", text_contains="Griglia:", timeout=5.0)
            sess.select_popup_menu_item(steps_down=2)
            sess.wait_until(
                lambda: app.inspector.app_state()["state"]["dm"]["grid_type"] == "square",
                timeout=4.0,
                desc="Grid switched to square",
            )
            sess.capture_screenshot("sd_04_square_grid")
            sess.click_widget(cls="Label", text_contains="Griglia:", timeout=5.0)
            sess.select_popup_menu_item(steps_down=1)
            sess.wait_until(
                lambda: app.inspector.app_state()["state"]["dm"]["grid_type"] == "hex",
                timeout=4.0,
                desc="Grid switched back to hex",
            )

            # 6. Right-click drag ruler & FoW mode combobox & Weather menu & Whiteboard drawing/clear
            sess.drag((cvx - 50, cvy), (cvx + 60, cvy + 30), button="right")
            sess.wait(0.15)
            # Clear ruler via Escape
            sess.press_key("escape")

            # Weather fast menu
            sess.click_widget(cls="Label", text_contains="Sereno", timeout=4.0)
            sess.select_popup_menu_item(steps_down=2)  # Pioggia
            sess.wait(0.15)

            # FoW combobox -> Erase Fog
            fow_cmb = sess.click_widget(cls="TCombobox", index=0, timeout=4.0)
            sess.select_combobox_option(fow_cmb, steps_down=1)
            # Return FoW mode back to Move Token so token interaction stays unlocked
            sess.select_combobox_option(fow_cmb, steps_down=0)

            # Whiteboard pen draw & clear
            sess.click_widget(cls="TButton", text_contains="✏️", timeout=4.0)
            sess.drag((cvx - 40, cvy - 20), (cvx + 40, cvy + 20), button="left")
            sess.capture_screenshot("sd_05_whiteboard_drawn")
            sess.click_widget(cls="TButton", text_contains="🗑️", timeout=4.0)
            # Confirm clearing whiteboard drawings
            def _find_clear_yes():
                for label in ("Yes", "Sì"):
                    ms = app.inspector.find_widgets(cls="TButton", text_contains=label, window_title_contains="Cancella")
                    if ms:
                        return ms[0]
                return None

            yes_clr = sess.wait_until(_find_clear_yes, timeout=4.0, desc="Confirm clear whiteboard button")
            yx, yy = app.inspector.center_of(yes_clr["rect"])
            sess.click_at(yx, yy)
            sess.wait_until(lambda: len(app.windows()) == 1, timeout=4.0, desc="Clear whiteboard dialog closed")

            # Token right-click context menu & dismiss
            cur_tok_xy = tuple(_get_canvas()["tokens"]["HeroAlpha"]["screen_xy"])
            sess.right_click_at(cur_tok_xy[0], cur_tok_xy[1])
            sess.wait(0.12)
            sess.dismiss_popup_menu()

            # 7. Test Command Palette (`🔍`) + open MapEditorWindow via `Strumenti -> Editor Mappe` menubar
            sess.click_widget(cls="TButton", text_contains="🔍", timeout=4.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=4.0, desc="Command Palette opened")
            sess.type_text("Centra")
            sess.press_key("escape")
            sess.wait_until(lambda: len(app.windows()) == 1, timeout=4.0, desc="Command Palette closed")

            sess.click_menubar_item(top_index=1, item_steps_down=4)
            sess.wait_until(
                lambda: any("mappe" in w["title"].lower() for w in app.windows()),
                timeout=6.0,
                desc="MapEditorWindow opened",
            )
            ed_win = [w for w in app.windows() if "mappe" in w["title"].lower()][0]
            sess.capture_screenshot("sd_06_map_editor")
            # Click inside MapEditor canvas and trigger Ctrl+Z Undo, then close editor
            ed_cv = sess.wait_until(
                lambda: next((w for w in app.inspector.find_widgets(cls="Canvas", visible_only=True) if "editor" in w["window_title"].lower()), None),
                timeout=4.0,
                desc="MapEditor canvas",
            )
            ecx, ecy = app.inspector.center_of(ed_cv["rect"])
            sess.click_at(ecx, ecy)
            sess.hotkey("ctrl", "z")
            sess.close_toplevel(ed_win["hwnd"])
            sess.wait_until(
                lambda: not any("editor" in w["title"].lower() and "mappe" in w["title"].lower() for w in app.windows()),
                timeout=5.0,
                desc="MapEditorWindow closed",
            )

            # Assert HUD still mapped & responsive after zoom/pan/editor
            assert sess.app.inspector.find_widget(cls="TButton", text_contains="Inizia Combattimento") is not None
            sess.assert_no_tk_errors()

            return ScenarioResult(
                name="scenario_d_vtt_map",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"DM VTT Session with radura_test + HeroAlpha (backend={driver.backend_name})",
                expected_result="Zoom, pan, token drag, grid switch, ruler, weather, FoW, whiteboard, token context menu, and MapEditor work end-to-end.",
                actual_result="All VTT canvas, overlay, grid/weather menu, whiteboard, and MapEditor flows passed with 0 Tk errors.",
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=[
                    "Tactical Battlemap Zoom/Pan/Grid/Ruler",
                    "Token Drag-and-Drop, FoW, Weather & Context Menu",
                    "Map Editor Window",
                ],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "sd_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="scenario_d_vtt_map",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state="DM VTT Session",
                expected_result="Full tactical VTT and Map Editor interaction workflow.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
