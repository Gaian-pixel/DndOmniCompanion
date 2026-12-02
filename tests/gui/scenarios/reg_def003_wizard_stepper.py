"""
Regression Scenario — DEF-003: Character Creation Wizard Stepper Clipping Across Resolutions.

Deterministically validates the Wizard top stepper bar in both IT and EN across
four window sizes: 820x760, 1024x768, 1366x768, and 1920x1080:
- All 5 stepper pills are mapped and visible inside window bounds.
- No stepper pill is compressed below its requested width (tolerance 4px).
- Active step pill is visually distinguishable by background color.
- Next/Previous navigation remains accessible and transitions active highlight cleanly.
"""

from __future__ import annotations

import time
import traceback
from pathlib import Path
from typing import List

from tests.gui.fixtures.seed_data import make_regression_characters
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.helpers import GuiSession
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


RESOLUTIONS = [
    (820, 760),
    (1024, 768),
    (1366, 768),
    (1920, 1080),
]

PILL_PREFIXES = ("①", "②", "③", "④", "⑤")


def _check_wizard_resolutions(lang: str, driver: DesktopInputDriver, screenshots: ScreenshotEngine, reports_dir: Path, actions: list, shots: list) -> List[str]:
    failures: List[str] = []
    with IsolatedGuiEnvironment(prefix=f"dnd_gui_reg003_{lang}_", language=lang) as env:
        env.seed_characters(make_regression_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role=f"reg_def003_{lang}", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            hub_btn = "I Miei Personaggi" if lang == "it" else "My Characters"
            wiz_btn = "Nuovo Personaggio" if lang == "it" else "New Character"
            next_btn = "Passo Successivo" if lang == "it" else "Next Step"
            prev_btn = "Passo Precedente" if lang == "it" else "Previous Step"

            sess.click_widget(cls="TButton", text_contains=hub_btn, timeout=5.0)
            sess.click_widget(cls="TButton", text_contains=wiz_btn, timeout=5.0)
            sess.assert_screen_contains(text_contains=next_btn, timeout=6.0)

            for w_px, h_px in RESOLUTIONS:
                sess.resize_main_window(w_px, h_px, x=20, y=20)
                sess.wait(0.25)
                sess.capture_screenshot(f"reg_def003_{lang}_{w_px}x{h_px}")

                snap = app.inspector.snapshot()
                win_rect = snap["windows"][0]["rect"]
                container_bounds = (
                    int(win_rect[0]),
                    int(win_rect[1]),
                    int(win_rect[0]) + int(win_rect[2]),
                    int(win_rect[1]) + int(win_rect[3]),
                )
                flat = app.inspector.flatten_widgets(snap, visible_only=False)
                pills = [
                    w for w in flat
                    if w["cls"] == "Label" and any(str(w.get("text") or "").startswith(p) for p in PILL_PREFIXES)
                ]
                if len(pills) != 5:
                    failures.append(f"[{lang} {w_px}x{h_px}] expected 5 pills, found {len(pills)}")
                    continue

                # Verify active step pill (Step 1) is visually distinct from Step 2..5
                active_bg = str(pills[0].get("bg") or "").lower()
                other_bgs = {str(p.get("bg") or "").lower() for p in pills[1:]}
                if not active_bg or active_bg in other_bgs:
                    failures.append(f"[{lang} {w_px}x{h_px}] active pill bg={active_bg!r} not distinct from inactive={other_bgs}")

                # Verify navigation button accessible inside window
                nav_btns = [w for w in flat if w["cls"] == "TButton" and next_btn.lower() in str(w.get("text") or "").lower()]
                if not nav_btns or not nav_btns[0].get("visible"):
                    failures.append(f"[{lang} {w_px}x{h_px}] navigation button {next_btn!r} not visible")

                # Inspect each pill for unmapped / horizontal clipping
                for idx, pill in enumerate(pills, start=1):
                    chk = ScreenshotEngine.inspect_widget_clipping(pill, container_bounds=container_bounds, tolerance_px=4)
                    if chk["clipped"]:
                        failures.append(
                            f"[{lang} {w_px}x{h_px}] Pill {idx} ({str(pill.get('text'))[:24]!r}) clipped: {chk['reasons']}"
                        )

            # Also test Next -> Step 2 active pill highlight -> Previous on default 820x760
            sess.resize_main_window(820, 760, x=20, y=20)
            sess.wait(0.15)
            sess.click_widget(cls="TButton", text_contains=next_btn, timeout=5.0)
            sess.wait(0.20)
            snap2 = app.inspector.snapshot()
            pills2 = [
                w for w in app.inspector.flatten_widgets(snap2, visible_only=False)
                if w["cls"] == "Label" and any(str(w.get("text") or "").startswith(p) for p in PILL_PREFIXES)
            ]
            if len(pills2) == 5 and str(pills2[1].get("bg") or "").lower() == str(pills2[2].get("bg") or "").lower():
                failures.append(f"[{lang} 820x760] Step 2 active pill did not highlight on Next Step")
            sess.click_widget(cls="TButton", text_contains=prev_btn, timeout=5.0)
            sess.assert_no_tk_errors()
        except Exception as exc:
            try:
                shots.append(str(screenshots.annotate_failure(app.pid, f"reg_def003_{lang}_error", str(exc))))
            except Exception:
                pass
            raise
        finally:
            win_mgr.close_all()
    return failures


def run_scenario(reports_dir: Path, headless_driver: DesktopInputDriver | None = None) -> ScenarioResult:
    t0 = time.monotonic()
    actions = []
    shots = []
    driver = headless_driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(
        reports_dir / "screenshots",
        capture_mode=("screen_grab" if driver._use_pyautogui else "auto"),
    )

    try:
        all_failures: List[str] = []
        for lang in ("it", "en"):
            all_failures.extend(_check_wizard_resolutions(lang, driver, screenshots, reports_dir, actions, shots))

        if all_failures:
            raise AssertionError("DEF-003 confirmed: Wizard stepper clipping detected -> " + " ; ".join(all_failures))

        return ScenarioResult(
            name="reg_def003_wizard_stepper",
            status="PASSED",
            duration_sec=time.monotonic() - t0,
            initial_state=f"Character Creation Wizard IT+EN across {len(RESOLUTIONS)} resolutions (backend={driver.backend_name})",
            expected_result="All 5 stepper pills unclipped and mapped across 820x760, 1024x768, 1366x768, 1920x1080 in IT and EN.",
            actual_result="All 5 stepper pills visible without horizontal clipping across all 4 resolutions in both IT and EN.",
            actions=actions,
            screenshots=shots,
            tk_errors=[],
            covered_areas=["Character Manager & 5-Step Wizard", "Negative Inputs, Disconnection Recovery & Window Resize"],
        )
    except Exception as exc:
        return ScenarioResult(
            name="reg_def003_wizard_stepper",
            status="FAILED",
            duration_sec=time.monotonic() - t0,
            initial_state=f"Character Creation Wizard IT+EN across {len(RESOLUTIONS)} resolutions (backend={driver.backend_name})",
            expected_result="All 5 stepper pills unclipped and mapped across 820x760, 1024x768, 1366x768, 1920x1080 in IT and EN.",
            actual_result=f"FAILED: {exc}",
            actions=actions,
            screenshots=shots,
            traceback_text=traceback.format_exc(),
        )
