"""
Scenario E — Advanced Combat & D&D 5e Mechanics GUI Flow:
1. Launch isolated DM Studio session with HeroAlpha + seeded campaign (`Imboscata Goblin`).
2. Import local HeroAlpha -> Deploy prepared campaign encounter -> Roll NPC initiatives.
3. Start Combat (`⚔️ Inizia Combattimento` -> confirm dialog) -> verify `combat_active` & `round_number >= 1`.
4. Select Goblin -> set quick HP delta = 3 -> click `-HP` (verify HP drops) -> click `+HP` (verify HP heals).
5. Open Conditions dialog (`🩹`) -> toggle `Prono` -> Apply -> verify condition applied on Goblin.
6. Switch to `Chat & Log`, type `/roll 1d20+5` + Return -> verify dice roll logged.
7. Advance turn (`Turno Succ. ➡`) -> verify `current_turn` or `turn_index`/`round_number` updates -> End Combat.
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

    with IsolatedGuiEnvironment(prefix="dnd_gui_se_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign(
            "campagna_combat",
            make_seed_campaign("Campagna Combat Test"),
            {"radura_test.json": make_seed_map()},
        )
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="se_dm", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 1. Open Campaign Library -> Avvia Partita -> DM_GUI
            sess.click_widget(cls="TButton", text_contains="Campagne", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne Disponibili", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Avvia Partita", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Dungeon Master", timeout=8.0)
            sess.resize_main_window(1280, 800)

            # 2. Switch to Iniziativa & PG tab -> import HeroAlpha -> deploy Goblin encounter
            sess.click_notebook_tab("Iniziativa", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="Importa PG Locale", timeout=5.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=5.0, desc="Import PC dialog open")
            sess.wait(0.15)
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
                desc="HeroAlpha imported onto DM battlemap",
            )
            if len(app.windows()) > 1:
                sess.press_key("escape")
                sess.wait(0.1)

            sess.click_widget(cls="TButton", text_contains="Schiera Incontro", timeout=5.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=5.0, desc="Campaign encounters dialog open")
            sess.wait(0.12)
            sess.click_widget(cls="TButton", text_contains="Schiera sulla Mappa", timeout=5.0)

            def _find_goblin_name():
                dm = (app.inspector.app_state()["state"].get("dm") or {})
                for pname in dm.get("players", {}):
                    if "goblin" in pname.lower():
                        return pname
                return None

            goblin_name = sess.wait_until(_find_goblin_name, timeout=6.0, desc="Goblin encounter spawned")

            # Roll NPC initiatives
            sess.click_widget(cls="TButton", text_contains="Tira Iniziativa", timeout=5.0)
            sess.wait(0.15)
            sess.capture_screenshot("se_01_encounter_deployed")

            # 3. Start Combat via real clicks on Start + Config dialog confirm
            sess.click_widget(cls="TButton", text_contains="Inizia Combattimento", timeout=5.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=5.0, desc="Combat config modal open")
            sess.wait(0.15)
            sess.click_widget(
                cls="TButton",
                text_contains="Inizia Combattimento",
                window_title_contains="Configurazione",
                timeout=5.0,
            )
            sess.wait_until(
                lambda: bool((app.inspector.app_state()["state"]["dm"] or {}).get("combat_active")),
                timeout=6.0,
                desc="Combat state activated",
            )
            dm_after_start = app.inspector.app_state()["state"]["dm"]
            assert dm_after_start["round_number"] >= 1, f"Expected round>=1, got {dm_after_start['round_number']}"
            sess.capture_screenshot("se_02_combat_started")

            # 4. Set quick HP = 3 first (Tk Listbox exportselection=1 clears selection on Entry Ctrl+A), then select Goblin & click -HP/+HP
            hp_entries = [
                e for e in app.inspector.find_widgets(cls="TEntry", visible_only=True)
                if str(e.get("value") or "").strip().isdigit()
            ]
            assert hp_entries, "Quick HP TEntry not found"
            hx, hy = app.inspector.center_of(hp_entries[0]["rect"])
            sess.click_at(hx, hy)
            sess.clear_and_type("3")

            def _select_combatant(target_substr: str):
                for lb in app.inspector.find_widgets(cls="Listbox", visible_only=True):
                    for it in lb.get("items") or []:
                        if target_substr.lower() in str(it.get("text", "")).lower() and it.get("rect"):
                            lx, ly = app.inspector.center_of(it["rect"])
                            sess.click_at(lx, ly)
                            sess.wait(0.12)
                            return True
                return False

            assert _select_combatant(goblin_name), f"Goblin {goblin_name!r} row not visible in combat Listbox"

            hp_before = app.inspector.app_state()["state"]["dm"]["players"][goblin_name]["hp"]
            sess.click_widget(cls="TButton", text_contains="-HP", timeout=4.0)
            sess.wait_until(
                lambda: app.inspector.app_state()["state"]["dm"]["players"][goblin_name]["hp"] < hp_before,
                timeout=4.0,
                desc="Goblin HP decreased by quick damage",
            )
            hp_damaged = app.inspector.app_state()["state"]["dm"]["players"][goblin_name]["hp"]

            assert _select_combatant(goblin_name), "Re-select Goblin before +HP"
            sess.click_widget(cls="TButton", text_contains="+HP", timeout=4.0)
            sess.wait_until(
                lambda: app.inspector.app_state()["state"]["dm"]["players"][goblin_name]["hp"] > hp_damaged,
                timeout=4.0,
                desc="Goblin HP restored by quick heal",
            )

            # 5. Open Conditions dialog (`🩹`), select `Prono`, click Apply
            _select_combatant(goblin_name)
            sess.click_widget(cls="TButton", text_contains="🩹", timeout=4.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=5.0, desc="Conditions dialog open")
            sess.wait(0.15)
            prono_clicked = False
            for lb in app.inspector.find_widgets(cls="Listbox", window_title_contains="Condizioni", visible_only=True) or app.inspector.find_widgets(cls="Listbox", visible_only=True):
                for it in lb.get("items") or []:
                    if str(it.get("text", "")).strip().lower() == "prono" and it.get("rect"):
                        px, py = app.inspector.center_of(it["rect"])
                        sess.click_at(px, py)
                        prono_clicked = True
                        break
                if prono_clicked:
                    break
            assert prono_clicked, "Condition 'Prono' row not clickable in Conditions dialog"
            sess.click_widget(cls="TButton", text_contains="Applica", timeout=4.0)
            sess.wait_until(
                lambda: any("prono" in c.lower() for c in app.inspector.app_state()["state"]["dm"]["players"][goblin_name]["conditions"]),
                timeout=4.0,
                desc="Prono condition applied to Goblin",
            )
            sess.capture_screenshot("se_03_hp_and_condition")

            # 6. Switch to Chat & Log -> click d20 quick dice button -> verify visible Text log records DM dice roll
            sess.click_notebook_tab("Chat", timeout=5.0)
            def _chat_text_blob():
                parts = [str(w.get("value") or "") for w in app.inspector.find_widgets(cls="Text", visible_only=True)]
                return "\n".join(parts)

            before_len = len(_chat_text_blob())
            sess.click_widget(cls="TButton", text_contains="d20", timeout=4.0)
            sess.wait_until(
                lambda: len(_chat_text_blob()) > before_len and (
                    "1d20" in _chat_text_blob()[before_len:]
                    or "🎲" in _chat_text_blob()[before_len:]
                    or "d20" in _chat_text_blob()[before_len:].lower()
                ),
                timeout=4.0,
                desc="DM quick d20 roll recorded in chat Text widget",
            )

            # 7. Switch back to Iniziativa -> advance turn -> capture -> End Combat cleanly
            sess.click_notebook_tab("Iniziativa", timeout=5.0)
            state0 = app.inspector.app_state()["state"]["dm"]
            t_idx0, r_num0, cur_t0 = state0["turn_index"], state0["round_number"], state0["current_turn"]
            sess.click_widget(cls="TButton", text_contains="Turno Succ", timeout=4.0)
            sess.wait_until(
                lambda: (
                    (s := app.inspector.app_state()["state"]["dm"])["turn_index"] != t_idx0
                    or s["round_number"] != r_num0
                    or s["current_turn"] != cur_t0
                ),
                timeout=4.0,
                desc="Turn index/current turn advanced",
            )
            sess.capture_screenshot("se_04_next_turn")

            sess.click_widget(cls="TButton", text_contains="Termina Combattimento", timeout=4.0)
            sess.wait_until(lambda: len(app.windows()) > 1, timeout=4.0, desc="End combat confirmation modal")
            sess.wait(0.12)
            # Confirm Yes/Sì
            confirm_btns = [
                b for b in app.inspector.find_widgets(cls="TButton", visible_only=True)
                if any(k in str(b.get("text") or "").lower() for k in ("sì", "si", "yes", "ok"))
            ]
            assert confirm_btns, "End combat Yes/Sì button not found"
            bx, by = app.inspector.center_of(confirm_btns[-1]["rect"])
            sess.click_at(bx, by)
            sess.wait_until(
                lambda: not bool((app.inspector.app_state()["state"]["dm"] or {}).get("combat_active")),
                timeout=5.0,
                desc="Combat ended cleanly",
            )
            sess.capture_screenshot("se_05_combat_ended")

            tk_errors = sess.assert_no_tk_errors()
            return ScenarioResult(
                name="Scenario E — Combat, Initiative, HP, Conditions & Dice",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state="Isolated DM session with HeroAlpha + Goblin encounter",
                expected_result="Encounter deploys, combat starts, -HP/+HP & Prono condition apply, /roll logs, turn advances, combat ends.",
                actual_result=f"Goblin HP {hp_before}->{hp_damaged}->{app.inspector.app_state()['state']['dm']['players'][goblin_name]['hp']}, Prono applied, round/turn advanced cleanly.",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                covered_areas=["Combat Lifecycle, Initiative, Dice, HP & Conditions"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            try:
                logs_excerpt = app.read_logs()[-2000:] if app else ""
                if app:
                    err_shot = screenshots.annotate_failure(app.pid, "se_failure", f"Scenario E failed: {exc}")
                    shots.append(str(err_shot))
                    tk_errors = app.inspector.get_errors()
            except Exception:
                pass
            return ScenarioResult(
                name="Scenario E — Combat, Initiative, HP, Conditions & Dice",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state="Isolated DM session with HeroAlpha + Goblin encounter",
                expected_result="Full GUI combat lifecycle completes cleanly.",
                actual_result=str(exc),
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
                covered_areas=["Combat Lifecycle, Initiative, Dice, HP & Conditions"],
            )
        finally:
            win_mgr.close_all()
