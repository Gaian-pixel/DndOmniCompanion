"""
Hardware PyAutoGUI Desktop Verification Scenario (`--require-pyautogui --verify-hardware`).

Verifies on an unlocked interactive desktop session that:
1. Application window focus & foreground ownership succeed cleanly.
2. Physical mouse cursor displacement (`SetCursorPos` / `GetCursorPos`) reaches targets.
3. Hardware mouse clicks & Escape/language switches drive real transitions & modals.
4. Hardware keyboard typing (ASCII + Italian accents + layout symbols) reaches focus TEntry.
5. `ImageGrab.grab()` desktop capture reflects the live unoccluded window vs PrintWindow.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional

from tests.gui.fixtures.seed_data import make_seed_characters
from tests.gui.framework.desktop_driver import (
    DesktopInputDriver,
    HardwareBackendUnavailableError,
    is_windows,
)
from tests.gui.framework.helpers import GuiSession
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


def _get_cursor_xy() -> tuple[int, int]:
    if not is_windows():
        import pyautogui
        pos = pyautogui.position()
        return int(pos.x), int(pos.y)
    pt = wt.POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
        err = ctypes.windll.kernel32.GetLastError()
        raise RuntimeError(f"GetCursorPos failed (WinError {err})")
    return int(pt.x), int(pt.y)


def _get_fg_hwnd_and_pid() -> tuple[int, int]:
    if not is_windows():
        return 0, 0
    u32 = ctypes.windll.user32
    fg = int(u32.GetForegroundWindow() or 0)
    if not fg:
        return 0, 0
    p = wt.DWORD()
    u32.GetWindowThreadProcessId(fg, ctypes.byref(p))
    return fg, int(p.value)


def run_scenario(reports_dir: Path, headless_driver: Optional[DesktopInputDriver] = None) -> ScenarioResult:
    t0 = time.monotonic()
    actions = []
    shots = []
    tk_errors = []
    logs_excerpt = ""
    driver = headless_driver or DesktopInputDriver(backend="pyautogui")
    if driver.backend_name != "pyautogui":
        raise HardwareBackendUnavailableError(
            f"`verify_pyautogui_hardware` requires backend='pyautogui', got {driver.backend_name!r}"
        )

    screenshots = ScreenshotEngine(reports_dir / "screenshots", capture_mode="screen_grab")
    results_dir = Path(reports_dir) / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    telemetry_path = results_dir / "hardware_verification_latest.json"

    telemetry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "backend": driver.backend_name,
        "capture_mode": screenshots.capture_mode,
        "desktop_probe": {
            "window_station": driver.hardware_probe.window_station if driver.hardware_probe else "",
            "thread_desktop": driver.hardware_probe.thread_desktop if driver.hardware_probe else "",
            "input_desktop": driver.hardware_probe.input_desktop if driver.hardware_probe else "",
            "dpi": driver.hardware_probe.dpi if driver.hardware_probe else 96,
            "screen_size": list(driver.hardware_probe.screen_size) if driver.hardware_probe else [0, 0],
        },
        "status": "FAILED",
    }

    with IsolatedGuiEnvironment(prefix="dnd_gui_vhw_", language="it") as env:
        env.seed_characters(make_seed_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="vhw_main", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # Position away from (0,0) top-left failsafe corner and assert foreground PID
            sess.resize_main_window(900, 620, x=120, y=90)
            win_mgr.focus_window(app)
            sess.wait(0.15)
            fg_hwnd, fg_pid = _get_fg_hwnd_and_pid()
            assert fg_pid == app.pid, f"Expected foreground PID {app.pid}, got hwnd={fg_hwnd} pid={fg_pid}"
            telemetry["foreground_hwnd"] = fg_hwnd
            telemetry["app_pid"] = app.pid

            # 2. Verify actual OS mouse cursor displacement
            c0 = _get_cursor_xy()
            driver.move_to(280, 260, duration=0.10, pid=app.pid)
            c1 = _get_cursor_xy()
            assert abs(c1[0] - 280) <= 3 and abs(c1[1] - 260) <= 3, f"Cursor 1 mismatch: {c1}"
            driver.move_to(520, 420, duration=0.10, pid=app.pid)
            c2 = _get_cursor_xy()
            assert abs(c2[0] - 520) <= 3 and abs(c2[1] - 420) <= 3, f"Cursor 2 mismatch: {c2}"
            assert abs(c2[0] - c1[0]) >= 120, f"Insufficient cursor movement: {c1} -> {c2}"
            telemetry["cursor_points"] = {"initial": list(c0), "p1": list(c1), "p2": list(c2)}

            # 3. Verify live desktop ImageGrab screenshot matches PrintWindow render
            shot1 = sess.capture_screenshot("vhw_01_launcher")
            assert screenshots.last_capture_method == "desktop_screen_grab", (
                f"Expected desktop_screen_grab, got {screenshots.last_capture_method!r}"
            )
            nbr = screenshots.non_black_ratio(shot1)
            assert nbr > 0.20, f"Desktop screenshot unexpectedly dark (non_black_ratio={nbr:.3f})"
            pw_ref = screenshots.capture_print_window_reference(app.pid, include_popups=False)
            vs_pw_diff = screenshots.image_diff_ratio(shot1, pw_ref)
            assert vs_pw_diff < 0.12, f"Desktop capture diverges from window render (diff={vs_pw_diff:.3f})"
            telemetry["capture_method"] = screenshots.last_capture_method
            telemetry["non_black_ratio"] = round(nbr, 4)
            telemetry["vs_printwindow_diff"] = round(vs_pw_diff, 4)

            # 4. Real clicks & Escape modal focus + IT <-> EN switch
            sess.click_widget(cls="TButton", text_contains="Unisciti a Partita", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Unisciti", timeout=5.0)
            sess.wait(0.22)
            m_hwnd, m_pid = _get_fg_hwnd_and_pid()
            assert m_pid == app.pid, f"LoginDialog did not hold foreground PID {app.pid}: got {m_pid} ({m_hwnd})"
            sess.capture_screenshot("vhw_02_login_modal")
            sess.press_key("escape")
            sess.wait_until(
                lambda: len(app.windows()) == 1 and "Launcher" in app.windows()[0]["title"],
                timeout=5.0,
                desc="LoginDialog closed via Escape",
            )

            sess.click_widget(cls="TButton", text_contains="Italiano", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campaigns", timeout=5.0)
            sess.click_widget(cls="TButton", text_contains="English", timeout=5.0)
            sess.assert_screen_contains(text_contains="Campagne", timeout=5.0)

            # 5. Navigate to Character Hub and verify ASCII + Italian accented + symbol keyboard input
            sess.click_widget(cls="TButton", text_contains="I Miei Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", timeout=5.0)
            search_ent = sess.click_widget(cls="TEntry", index=0, timeout=5.0)
            expected_txt = "Eroe_ÀÈÉÌÒÙ_127.0.0.1:5000_@#!"
            sess.clear_and_type(expected_txt)

            def _typed_matches():
                ents = app.inspector.find_widgets(cls="TEntry", visible_only=True)
                return ents and ents[0].get("value") == expected_txt

            sess.wait_until(_typed_matches, timeout=5.0, desc="Hardware Unicode keyboard input received")
            shot3 = sess.capture_screenshot("vhw_03_unicode_typed", highlight_rect=tuple(search_ent["rect"]))
            sess.assert_no_tk_errors()

            telemetry["typed_value"] = expected_txt
            telemetry["screenshots"] = list(shots)
            telemetry["status"] = "PASSED"
            telemetry_path.write_text(json.dumps(telemetry, indent=2, ensure_ascii=False), encoding="utf-8")

            return ScenarioResult(
                name="verify_pyautogui_hardware",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Interactive desktop Launcher (backend={driver.backend_name}, dpi={telemetry['desktop_probe']['dpi']})",
                expected_result="Hardware cursor, foreground focus, clicks, Unicode typing, and desktop ImageGrab screenshot all succeed.",
                actual_result=(
                    f"Cursor moved {c1}->{c2}, capture={screenshots.last_capture_method} (diff={vs_pw_diff:.4f}), "
                    f"typed={expected_txt!r}, 0 Tk errors ({Path(shot3).name})."
                ),
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Startup & Launcher Navigation"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            telemetry["error"] = str(exc)
            telemetry["traceback"] = tb
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "vhw_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            telemetry["screenshots"] = list(shots)
            telemetry_path.write_text(json.dumps(telemetry, indent=2, ensure_ascii=False), encoding="utf-8")
            return ScenarioResult(
                name="verify_pyautogui_hardware",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Interactive desktop Launcher (backend={driver.backend_name})",
                expected_result="PyAutoGUI hardware desktop verification succeeds cleanly.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
