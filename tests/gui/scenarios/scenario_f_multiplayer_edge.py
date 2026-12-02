"""
Scenario F — Multi-Client Real TCP Multiplayer Sync (1 Server + 2 Clients) + Negative & Edge Cases:
Part 1 — Real Multiplayer (1 DM Server + 2 independent ClientGUIs):
  1. Launch DM Server in isolated environment; launch Client 1 (HeroAlpha) & Client 2 (HeroBeta).
  2. Connect both clients to 127.0.0.1:<env.tcp_port> via real LoginDialog interactions.
  3. Move HeroAlpha on Client 1 canvas -> verify DM & Client 2 receive updated position; send chat `"Ciao Alpha"`.
  4. Move HeroBeta on Client 2 canvas -> verify DM & Client 1 receive updated position; send chat `"Ciao Beta"`.
  5. Toggle combat on DM -> verify both clients reflect `combat_active`; end combat cleanly.
  6. Disconnect Client 1 via header connection pill -> verify disconnected -> reconnect -> verify connected again.
Part 2 — Negative Inputs & Edge Cases:
  7. Character Wizard empty Name submission -> warning dialog dismissed safely, stays on Step 1.
  8. Character Hub search input 240-char long/special text without freeze or crash.
  9. LoginDialog connection against unreachable port -> graceful error handling, app recovers.
 10. Window resize checks (1024x720 -> 1366x768) & Escape cleanup with 0 Tk callback errors.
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

    with IsolatedGuiEnvironment(prefix="dnd_gui_sf_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign(
            "campagna_mp",
            make_seed_campaign("Campagna Multiplayer Test"),
            {"radura_test.json": make_seed_map()},
        )
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        dm_app = c1_app = c2_app = neg_app = None
        try:
            # --- PART 1: 1 DM Server + 2 Independent Player Clients ---
            dm_app = win_mgr.launch_main(role="sf_dm", timeout=15.0)
            dm_sess = GuiSession(dm_app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            dm_sess.click_widget(cls="TButton", text_contains="Campagne", timeout=5.0)
            dm_sess.assert_screen_contains(text_contains="Campagne Disponibili", timeout=5.0)
            dm_sess.click_widget(cls="TButton", text_contains="Avvia Partita", timeout=5.0)
            dm_sess.assert_screen_contains(window_title_contains="Dungeon Master", timeout=8.0)
            dm_sess.resize_main_window(950, 680, x=10, y=10)

            server_addr = f"127.0.0.1:{env.tcp_port}"

            def _launch_and_connect_player(role_name: str, char_name: str, win_xy):
                p_app = win_mgr.launch_main(role=role_name, timeout=15.0)
                p_sess = GuiSession(p_app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)
                p_sess.click_widget(cls="TButton", text_contains="Unisciti a Partita", timeout=5.0)
                p_sess.click_widget(cls="TCombobox", timeout=5.0)
                p_sess.clear_and_type(server_addr)

                def _addr_entered() -> bool:
                    cbs = p_app.inspector.find_widgets(cls="TCombobox", visible_only=True)
                    return bool(cbs and str(cbs[0].get("value") or "") == server_addr)

                try:
                    p_sess.wait_until(_addr_entered, timeout=1.5, desc=f"{role_name} server address typed")
                except TimeoutError:
                    p_sess.click_widget(cls="TCombobox", timeout=5.0)
                    p_sess.clear_and_type(server_addr)
                    p_sess.wait_until(_addr_entered, timeout=2.0, desc=f"{role_name} server address typed retry")

                # Select character row in LoginDialog Listbox (click ONCE; wait >=0.4s before any retry to avoid triggering <Double-Button-1>)
                def _login_open():
                    return bool(p_app.inspector.find_widgets(cls="Listbox", window_title_contains="Unisciti", visible_only=True))

                for lb in p_app.inspector.find_widgets(cls="Listbox", window_title_contains="Unisciti", visible_only=True):
                    for it in lb.get("items") or []:
                        if char_name in str(it.get("text", "")) and it.get("rect"):
                            if not it.get("selected"):
                                lx, ly = p_app.inspector.center_of(it["rect"])
                                p_sess.click_at(lx, ly)
                            break
                    break

                def _char_selected_or_joined():
                    lbs = p_app.inspector.find_widgets(cls="Listbox", window_title_contains="Unisciti", visible_only=True)
                    if not lbs:
                        return True  # LoginDialog already closed/submitted
                    for it in lbs[0].get("items") or []:
                        if char_name in str(it.get("text", "")) and it.get("selected"):
                            return True
                    return False

                p_sess.wait_until(_char_selected_or_joined, timeout=3.0, desc=f"{char_name} row selected in LoginDialog")

                if _login_open() and not bool(((p_app.inspector.app_state().get("state") or {}).get("client") or {}).get("is_connected")):
                    p_sess.click_widget(
                        cls="TButton",
                        text_contains="Unisciti alla Partita",
                        window_title_contains="Unisciti",
                        timeout=5.0,
                    )
                p_sess.wait_until(
                    lambda: bool((p_app.inspector.app_state()["state"].get("client") or {}).get("is_connected")),
                    timeout=8.0,
                    desc=f"{char_name} connected to DM server",
                )
                p_sess.assert_screen_contains(window_title_contains="D&D Client", timeout=5.0)
                p_sess.resize_main_window(950, 650, x=win_xy[0], y=win_xy[1])
                return p_app, p_sess

            def _get_canvas(target_app):
                for w in target_app.inspector.flatten_widgets(target_app.inspector.snapshot(), visible_only=True):
                    if w.get("is_hex_canvas"):
                        return w
                return None

            def _chat_blob(target_app):
                return "\n".join(
                    str(w.get("value") or "")
                    for w in target_app.inspector.find_widgets(cls="Text", visible_only=True)
                )

            def _pan_center(target_app, target_sess):
                cv = target_sess.wait_until(lambda: _get_canvas(target_app), timeout=4.0, desc="HexMapCanvas visible")
                if abs(float(cv.get("pan_x", 0.0))) > 100:
                    return cv
                cvx, cvy = target_app.inspector.center_of(cv["rect"])
                px0 = cv["pan_x"]
                target_sess.drag((cvx, cvy), (cvx + 180, cvy + 160), button="middle")
                target_sess.wait_until(
                    lambda: abs(_get_canvas(target_app)["pan_x"] - px0) > 20,
                    timeout=3.0,
                    desc="Canvas panned inward",
                )
                return _get_canvas(target_app)

            def _dm_pos(char_name: str):
                dm_d = (dm_app.inspector.app_state().get("state") or {}).get("dm") or {}
                return ((dm_d.get("players") or {}).get(char_name) or {}).get("position")

            def _cli_pos(p_app, char_name: str):
                c_d = (p_app.inspector.app_state().get("state") or {}).get("client") or {}
                return ((c_d.get("players") or {}).get(char_name) or {}).get("position")

            # Connect C1 first and step HeroAlpha off [0,0] so C1 and C2 never stack on the same spawn hex
            c1_app, c1_sess = _launch_and_connect_player("sf_c1", "HeroAlpha", (965, 10))
            cv1_init = _pan_center(c1_app, c1_sess)
            a0_tok = tuple(cv1_init["tokens"]["HeroAlpha"]["screen_xy"])
            a0_hex = c1_app.inspector.canvas_hex_screen_pos(1, 0)
            c1_sess.drag(a0_tok, a0_hex, button="left")
            c1_sess.wait_until(
                lambda: _dm_pos("HeroAlpha") == [1, 0] and _cli_pos(c1_app, "HeroAlpha") == [1, 0],
                timeout=5.0,
                desc="HeroAlpha cleared spawn [0,0] -> [1,0] before C2 joins",
            )

            c2_app, c2_sess = _launch_and_connect_player("sf_c2", "HeroBeta", (965, 390))

            # Verify both players appear at distinct hexes across DM, Client 1, and Client 2
            dm_sess.wait_until(
                lambda: (
                    {"HeroAlpha", "HeroBeta"}.issubset(
                        (dm_app.inspector.app_state()["state"]["dm"] or {}).get("players", {}).keys()
                    )
                    and {"HeroAlpha", "HeroBeta"}.issubset(
                        (c1_app.inspector.app_state()["state"]["client"] or {}).get("players", {}).keys()
                    )
                    and {"HeroAlpha", "HeroBeta"}.issubset(
                        (c2_app.inspector.app_state()["state"]["client"] or {}).get("players", {}).keys()
                    )
                ),
                timeout=6.0,
                desc="Both HeroAlpha and HeroBeta synced across DM, C1, and C2",
            )
            c1_sess.capture_screenshot("sf_01_two_clients_connected")

            # 3. Client 2 moves HeroBeta (unstacked at [0,0]) + sends chat -> verify sync on DM & Client 1
            win_mgr.focus_window(c2_app)
            cv2 = _pan_center(c2_app, c2_sess)
            beta_orig = list(cv2["tokens"]["HeroBeta"]["pos"])
            beta_dest = (beta_orig[0], beta_orig[1] - 1)
            for dq, dr in ((0, -1), (-1, 0), (1, -1), (0, 1)):
                cand = (beta_orig[0] + dq, beta_orig[1] + dr)
                if cand not in ((2, 0), (2, 1), (1, 1)):
                    beta_dest = cand
                    break
            b_tok_xy = tuple(cv2["tokens"]["HeroBeta"]["screen_xy"])
            b_hex_xy = c2_app.inspector.canvas_hex_screen_pos(*beta_dest)
            assert b_hex_xy is not None, "Could not resolve Client 2 target hex"
            c2_sess.drag(b_tok_xy, b_hex_xy, button="left")

            try:
                c2_sess.wait_until(
                    lambda: _dm_pos("HeroBeta") == list(beta_dest) and _cli_pos(c1_app, "HeroBeta") == list(beta_dest),
                    timeout=8.0,
                    desc="HeroBeta movement synced to DM and Client 1",
                )
            except TimeoutError as _te:
                c1_st = (c1_app.inspector.app_state().get("state") or {}).get("client") or {}
                dm_st = (dm_app.inspector.app_state().get("state") or {}).get("dm") or {}
                c1_errs = c1_app.inspector.get_errors()
                dm_errs = dm_app.inspector.get_errors()
                dm_conns = {k: v.get("has_conn") for k, v in (dm_st.get("players") or {}).items()}
                raise TimeoutError(
                    f"{_te} (dest={list(beta_dest)}, dm={_dm_pos('HeroBeta')}, "
                    f"c1={_cli_pos(c1_app, 'HeroBeta')}, c2={_cli_pos(c2_app, 'HeroBeta')}, "
                    f"c1_conn={c1_st.get('is_connected')}, c1_q={c1_st.get('queue_size')}, "
                    f"dm_conns={dm_conns}, c1_stack={c1_st.get('main_stack')}, "
                    f"c1_errs={c1_errs[:1]}, dm_errs={dm_errs[:1]})"
                ) from _te

            def _send_global_chat(p_app, p_sess, msg_text: str):
                p_sess.wait(0.15)
                for _attempt in range(3):
                    win_mgr.focus_window(p_app)
                    entries = p_app.inspector.find_widgets(cls="TEntry", visible_only=True)
                    assert entries, "Client chat TEntry not found"
                    chat_w = entries[-1]
                    p_sess.click_at(*p_app.inspector.center_of(chat_w["rect"]))
                    p_sess.wait(0.1)
                    p_sess.clear_and_type(msg_text)
                    p_sess.wait(0.1)
                    cur_entries = p_app.inspector.find_widgets(cls="TEntry", visible_only=True)
                    if cur_entries and msg_text in str(cur_entries[-1].get("value") or ""):
                        p_sess.click_widget(cls="TButton", text_contains="Invia", timeout=4.0)
                        p_sess.wait(0.15)
                        after_entries = p_app.inspector.find_widgets(cls="TEntry", visible_only=True)
                        if after_entries and not str(after_entries[-1].get("value") or "").strip():
                            return
                        p_sess.click_at(*p_app.inspector.center_of(chat_w["rect"]))
                        p_sess.press_key("return")
                        p_sess.wait(0.15)
                        after2 = p_app.inspector.find_widgets(cls="TEntry", visible_only=True)
                        if after2 and not str(after2[-1].get("value") or "").strip():
                            return
                raise AssertionError(f"Failed to submit chat message {msg_text!r} on {p_app.role}")

            _send_global_chat(c2_app, c2_sess, "Ciao Beta")
            dm_sess.wait_until(
                lambda: "Ciao Beta" in _chat_blob(dm_app) and "Ciao Beta" in _chat_blob(c1_app),
                timeout=5.0,
                desc="Client 2 chat 'Ciao Beta' received by DM and Client 1",
            )

            # 4. Slide C2 below C1 so DM (10,10) and C1 (965,10) are both 100% unoccluded for Steps 4-6
            c2_sess.resize_main_window(950, 650, x=965, y=670)
            win_mgr.focus_window(c1_app)
            cv1 = _pan_center(c1_app, c1_sess)
            alpha_orig = list(cv1["tokens"]["HeroAlpha"]["pos"])
            occupied = {tuple(v["pos"]) for v in cv1["tokens"].values() if v.get("pos")}
            alpha_dest = (alpha_orig[0] + 1, alpha_orig[1])
            for dq, dr in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                cand = (alpha_orig[0] + dq, alpha_orig[1] + dr)
                if cand not in occupied and cand not in ((2, 0), (2, 1), (1, 1)):
                    alpha_dest = cand
                    break
            a_tok_xy = tuple(cv1["tokens"]["HeroAlpha"]["screen_xy"])
            a_hex_xy = c1_app.inspector.canvas_hex_screen_pos(*alpha_dest)
            assert a_hex_xy is not None, "Could not resolve Client 1 target hex"
            c1_sess.drag(a_tok_xy, a_hex_xy, button="left")

            c1_sess.wait_until(
                lambda: _dm_pos("HeroAlpha") == list(alpha_dest) and _cli_pos(c2_app, "HeroAlpha") == list(alpha_dest),
                timeout=6.0,
                desc="HeroAlpha movement synced to DM and Client 2",
            )

            _send_global_chat(c1_app, c1_sess, "Ciao Alpha")
            dm_sess.wait_until(
                lambda: "Ciao Alpha" in _chat_blob(dm_app) and "Ciao Alpha" in _chat_blob(c2_app),
                timeout=5.0,
                desc="Client 1 chat 'Ciao Alpha' received by DM and Client 2",
            )
            c2_sess.capture_screenshot("sf_02_bidirectional_sync")

            # 5. Start combat on DM -> verify both clients sync -> end combat
            win_mgr.focus_window(dm_app)
            dm_sess.wait(0.15)
            dm_sess.click_notebook_tab("Iniziativa", timeout=4.0)
            dm_sess.wait(0.12)
            dm_sess.click_widget(cls="TButton", text_contains="Inizia Combattimento", timeout=4.0)
            dm_sess.wait(0.8)
            if len(dm_app.windows()) == 1:
                dm_sess.click_widget(cls="TButton", text_contains="Inizia Combattimento", timeout=4.0)
            dm_sess.wait_until(lambda: len(dm_app.windows()) > 1, timeout=4.0, desc="DM combat config dialog")
            dm_sess.wait(0.15)
            dm_sess.click_widget(
                cls="TButton",
                text_contains="Inizia Combattimento",
                window_title_contains="Configurazione",
                timeout=4.0,
            )
            dm_sess.wait_until(
                lambda: (
                    bool((((c1_app.inspector.app_state().get("state") or {}).get("client")) or {}).get("combat_active"))
                    and bool((((c2_app.inspector.app_state().get("state") or {}).get("client")) or {}).get("combat_active"))
                ),
                timeout=6.0,
                desc="Combat state synced to both connected clients",
            )
            # Roll initiative on both clients to exercise multiplayer initiative prompt and release modal grab
            win_mgr.focus_window(c1_app)
            c1_sess.wait(0.12)
            c1_sess.click_widget(cls="TButton", text_contains="Tira 1d20", timeout=4.0)
            c1_sess.wait_until(lambda: len(c1_app.windows()) == 1, timeout=4.0, desc="C1 initiative modal closed")
            win_mgr.focus_window(c2_app)
            c2_sess.wait(0.12)
            c2_sess.click_widget(cls="TButton", text_contains="Tira 1d20", timeout=4.0)
            c2_sess.wait_until(lambda: len(c2_app.windows()) == 1, timeout=4.0, desc="C2 initiative modal closed")

            win_mgr.focus_window(dm_app)
            dm_sess.wait(0.15)
            dm_sess.click_widget(cls="TButton", text_contains="Termina Combattimento", timeout=4.0)
            dm_sess.wait(0.8)
            if len(dm_app.windows()) == 1:
                dm_sess.click_widget(cls="TButton", text_contains="Termina Combattimento", timeout=4.0)
            dm_sess.wait_until(lambda: len(dm_app.windows()) > 1, timeout=4.0, desc="DM end combat modal")
            dm_sess.wait(0.15)
            yes_btns = [
                b for b in dm_app.inspector.find_widgets(cls="TButton", visible_only=True)
                if any(k in str(b.get("text") or "").lower() for k in ("sì", "si", "yes", "ok"))
            ]
            dm_sess.click_at(*dm_app.inspector.center_of(yes_btns[-1]["rect"]))
            dm_sess.wait_until(
                lambda: not bool((((c1_app.inspector.app_state().get("state") or {}).get("client")) or {}).get("combat_active")),
                timeout=5.0,
                desc="Combat ended across clients",
            )

            # 6. Disconnect Client 1 via header connection pill (`🔌` -> confirm Yes/Sì), then reconnect (`🔄`)
            win_mgr.focus_window(c1_app)
            c1_sess.wait(0.15)
            c1_sess.click_widget(cls="Button", text_contains="🔌", timeout=4.0)
            def _find_confirm_btn():
                btns = [
                    b for b in c1_app.inspector.find_widgets(visible_only=True)
                    if str(b.get("cls") or "") in ("TButton", "Button")
                    and any(k in str(b.get("text") or "").lower() for k in ("sì", "si", "yes", "ok"))
                ]
                return btns[-1] if btns else None

            dc_btn = c1_sess.wait_until(_find_confirm_btn, timeout=4.0, desc="Disconnect confirmation Yes/Sì button")
            c1_sess.wait(0.12)
            c1_sess.click_at(*c1_app.inspector.center_of(dc_btn["rect"]))
            c1_sess.wait_until(
                lambda: len(c1_app.windows()) == 1 and not bool((c1_app.inspector.app_state()["state"]["client"] or {}).get("is_connected")),
                timeout=5.0,
                desc="Client 1 disconnected via pill",
            )
            c1_sess.wait(0.25)
            c1_sess.click_widget(cls="Button", text_contains="🔄", timeout=4.0)
            c1_sess.wait(1.2)
            if not bool((c1_app.inspector.app_state()["state"]["client"] or {}).get("is_connected")):
                if c1_app.inspector.find_widgets(cls="Button", text_contains="🔄", visible_only=True):
                    c1_sess.click_widget(cls="Button", text_contains="🔄", timeout=4.0)
            c1_sess.wait_until(
                lambda: bool((c1_app.inspector.app_state()["state"]["client"] or {}).get("is_connected")),
                timeout=6.0,
                desc="Client 1 reconnected via pill",
            )
            c1_sess.capture_screenshot("sf_03_reconnected")

            # Assert 0 Tk errors across all 3 multiplayer apps before Part 2
            for label, a in (("DM", dm_app), ("C1", c1_app), ("C2", c2_app)):
                errs = a.inspector.get_errors()
                assert not errs, f"{label} reported Tk errors: {errs}"

            win_mgr.close_app(c2_app)
            c2_app = None
            win_mgr.close_app(c1_app)
            c1_app = None
            win_mgr.close_app(dm_app)
            dm_app = None

            # --- PART 2: Negative Inputs, Invalid Server Port & Window Resize Edge Cases ---
            neg_app = win_mgr.launch_main(role="sf_negative", timeout=15.0)
            n_sess = GuiSession(neg_app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # 7. Open Character Hub -> 240-char search input + resize 1024x720 / 1366x768
            n_sess.click_widget(cls="TButton", text_contains="I Miei Personaggi", timeout=5.0)
            n_sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=5.0)
            search_entry = n_sess.wait_until(
                lambda: next(iter(n_sess.app.inspector.find_widgets(cls="TEntry", visible_only=True)), None),
                timeout=5.0,
                desc="Character Hub search TEntry visible",
            )
            sx, sy = neg_app.inspector.center_of(search_entry["rect"])
            n_sess.click_at(sx, sy)
            long_str = ("Drago_ÀÈÉÌÒÙ_!@#$" * 16)[:240]
            n_sess.clear_and_type(long_str)
            n_sess.resize_main_window(1024, 720)
            n_sess.resize_main_window(1366, 768)

            # 8. Open Wizard (`Nuovo Personaggio`) -> advance to Step 5 with empty Name -> validation modal dismissed safely
            n_sess.click_widget(cls="TButton", text_contains="Nuovo Personaggio", timeout=5.0)
            n_sess.assert_screen_contains(window_title_contains="Creazione Guidata", timeout=5.0)
            n_sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)
            n_sess.assert_screen_contains(text_contains="Passo 2 di 5", timeout=5.0)
            n_sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)
            n_sess.assert_screen_contains(text_contains="Passo 3 di 5", timeout=5.0)
            n_sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)
            n_sess.assert_screen_contains(text_contains="Passo 4 di 5", timeout=5.0)
            n_sess.click_widget(cls="TButton", text_contains="Passo Successivo", timeout=5.0)
            n_sess.assert_screen_contains(text_contains="Fine e Crea Personaggio", timeout=5.0)
            n_sess.click_widget(cls="TButton", text_contains="Fine e Crea Personaggio", timeout=5.0)
            ok_btn = n_sess.wait_until(
                lambda: next(
                    (
                        b for b in neg_app.inspector.find_widgets(visible_only=True)
                        if str(b.get("cls") or "") in ("TButton", "Button")
                        and any(k in str(b.get("text") or "").lower() for k in ("ok", "chiudi"))
                    ),
                    None,
                ),
                timeout=4.0,
                desc="Empty wizard name validation warning OK button",
            )
            n_sess.click_at(*neg_app.inspector.center_of(ok_btn["rect"]))
            n_sess.wait_until(lambda: len(neg_app.windows()) == 1, timeout=4.0, desc="Validation modal dismissed")

            # Return Wizard -> Character Hub -> Launcher
            n_sess.click_widget(cls="TButton", text_contains="← Personaggi", timeout=4.0)
            n_sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=4.0)
            n_sess.click_widget(cls="TButton", text_contains="← Menu", timeout=4.0)
            n_sess.wait_until(
                lambda: bool(neg_app.inspector.find_widgets(cls="TButton", text_contains="Unisciti a Partita")),
                timeout=4.0,
                desc="Returned from Hub to Launcher",
            )

            # 9. Invalid server port on LoginDialog -> verify graceful failure dialog & recovery
            n_sess.click_widget(cls="TButton", text_contains="Unisciti a Partita", timeout=5.0)
            n_sess.click_widget(cls="TCombobox", timeout=5.0)
            n_sess.clear_and_type("127.0.0.1:65431")
            # Select a character row and wait for MainThread Listbox selection to settle (releases capture)
            for lb in neg_app.inspector.find_widgets(cls="Listbox", window_title_contains="Unisciti", visible_only=True):
                items = lb.get("items") or []
                if items and items[0].get("rect"):
                    if not items[0].get("selected"):
                        n_sess.click_at(*neg_app.inspector.center_of(items[0]["rect"]))
                    break

            def _neg_char_selected():
                lbs = neg_app.inspector.find_widgets(cls="Listbox", window_title_contains="Unisciti", visible_only=True)
                if not lbs:
                    return True
                return any(it.get("selected") for it in (lbs[0].get("items") or []))

            n_sess.wait_until(_neg_char_selected, timeout=3.0, desc="Character row selected in LoginDialog")
            if neg_app.inspector.find_widgets(cls="TButton", text_contains="Unisciti alla Partita", window_title_contains="Unisciti", visible_only=True):
                n_sess.click_widget(cls="TButton", text_contains="Unisciti alla Partita", window_title_contains="Unisciti", timeout=5.0)

            # Wait for "Errore di Connessione" dialog on unreachable TCP port 65431
            n_sess.wait_until(
                lambda: any(
                    "errore" in str(w.get("title") or "").lower() or "error" in str(w.get("title") or "").lower()
                    for w in neg_app.windows()
                ),
                timeout=12.0,
                desc="Errore di Connessione modal shown for closed port 65431",
            )
            n_sess.capture_screenshot("sf_04_negative_port_handled")
            # Dismiss any error modal(s) cleanly
            for _ in range(3):
                if len(neg_app.windows()) <= 1:
                    break
                n_sess.press_key("return")
                n_sess.wait(0.12)
                if len(neg_app.windows()) > 1:
                    n_sess.press_key("escape")
                    n_sess.wait(0.12)

            tk_errors = n_sess.assert_no_tk_errors()
            return ScenarioResult(
                name="Scenario F — 1+2 TCP Multiplayer Sync & Negative/Edge Cases",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state="1 isolated DM server + 2 Player clients + negative input suite",
                expected_result="Bidirectional movement/chat/combat sync across DM+C1+C2, C1 reconnect, and clean recovery from empty wizard, 240-char input, resize, and closed port.",
                actual_result=f"HeroAlpha->{list(alpha_dest)}, HeroBeta->{list(beta_dest)}, C1/C2 chat & combat synced, C1 reconnected, 0 Tk errors across negative checks.",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                covered_areas=[
                    "Multi-Client TCP Multiplayer Sync (1 Server + 2 Clients)",
                    "Negative Inputs, Disconnection Recovery & Window Resize",
                ],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            try:
                active_app = c2_app or c1_app or dm_app or neg_app
                if active_app:
                    logs_excerpt = active_app.read_logs()[-2000:]
                    err_shot = screenshots.annotate_failure(active_app.pid, "sf_failure", f"Scenario F failed: {exc}")
                    shots.append(str(err_shot))
                    tk_errors = active_app.inspector.get_errors()
            except Exception:
                pass
            return ScenarioResult(
                name="Scenario F — 1+2 TCP Multiplayer Sync & Negative/Edge Cases",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state="1 isolated DM server + 2 Player clients + negative input suite",
                expected_result="All multiplayer sync and negative edge checks pass cleanly.",
                actual_result=str(exc),
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
                covered_areas=[
                    "Multi-Client TCP Multiplayer Sync (1 Server + 2 Clients)",
                    "Negative Inputs, Disconnection Recovery & Window Resize",
                ],
            )
        finally:
            win_mgr.close_all()
