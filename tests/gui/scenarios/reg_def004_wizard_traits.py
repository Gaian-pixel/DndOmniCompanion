"""
Regression Scenario — DEF-004: Wizard Race Double Colon & Trait Value Horizontal Clipping.

Deterministically validates Wizard Step 1 (Races) and Step 4 (Backgrounds) at default
820x760 in both Italian and English:
- Checks race heading labels for duplicated '::' separators across multiple races.
- Checks Ability Score Bonuses, Languages, Senses, and Resistances labels for clipping.
- Navigates to Step 4 via real Next Step clicks and checks Background formatting & wrapping.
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


def _inspect_visible_labels(app, tag: str) -> tuple[List[str], List[str]]:
    snap = app.inspector.snapshot()
    win_rect = snap["windows"][0]["rect"]
    container_bounds = (
        int(win_rect[0]),
        int(win_rect[1]),
        int(win_rect[0]) + int(win_rect[2]),
        int(win_rect[1]) + int(win_rect[3]),
    )
    flat = app.inspector.flatten_widgets(snap, visible_only=True)
    dbl_colons: List[str] = []
    clips: List[str] = []
    for w in flat:
        if w["cls"] not in ("Label", "TLabel"):
            continue
        txt = str(w.get("text") or "")
        if not txt.strip():
            continue
        if txt.startswith(("①", "②", "③", "④", "⑤")):
            continue
        if "::" in txt:
            dbl_colons.append(f"[{tag}] double colon in {txt!r}")
        chk = ScreenshotEngine.inspect_widget_clipping(w, container_bounds=container_bounds, tolerance_px=4)
        h_reasons = [r for r in chk["reasons"] if r.startswith(("width_clipped", "left_overflow", "right_overflow"))]
        if h_reasons:
            clips.append(f"[{tag}] clipped {txt[:36]!r}: {h_reasons}")
    return dbl_colons, clips


def _run_language_pass(lang: str, driver: DesktopInputDriver, screenshots: ScreenshotEngine, reports_dir: Path, actions: list, shots: list) -> List[str]:
    findings: List[str] = []
    with IsolatedGuiEnvironment(prefix=f"dnd_gui_reg004_{lang}_", language=lang) as env:
        env.seed_characters(make_regression_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role=f"reg_def004_{lang}", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            hub_btn = "I Miei Personaggi" if lang == "it" else "My Characters"
            wiz_btn = "Nuovo Personaggio" if lang == "it" else "New Character"
            next_btn = "Passo Successivo" if lang == "it" else "Next Step"
            next_race_btn = "Succ." if lang == "it" else "Next"

            sess.click_widget(cls="TButton", text_contains=hub_btn, timeout=5.0)
            sess.click_widget(cls="TButton", text_contains=wiz_btn, timeout=5.0)
            sess.assert_screen_contains(text_contains=next_btn, timeout=6.0)
            sess.wait(0.20)

            # Inspect 7 races (cycling with Succ./Next button covers Human, Elf, Dwarf, Halfling, Dragonborn, Gnome, Half-Elf)
            for race_idx in range(7):
                tag = f"{lang}_step1_race_{race_idx}"
                if race_idx in (0, 1, 6):
                    sess.capture_screenshot(f"reg_def004_{tag}")
                dcols, hclips = _inspect_visible_labels(app, tag)
                findings.extend(dcols)
                findings.extend(hclips)
                if race_idx < 6:
                    sess.click_widget(cls="TButton", text_contains=next_race_btn, timeout=5.0)
                    sess.wait(0.12)

            # Advance Step 1 -> 2 -> 3 -> 4 (Backgrounds)
            for _ in range(3):
                sess.click_widget(cls="TButton", text_contains=next_btn, timeout=5.0)
                sess.wait(0.18)

            sess.assert_screen_contains(text_contains="Background", timeout=5.0)
            sess.capture_screenshot(f"reg_def004_{lang}_step4_bg0")
            dcols_bg, hclips_bg = _inspect_visible_labels(app, f"{lang}_step4_bg0")
            findings.extend(dcols_bg)
            findings.extend(hclips_bg)

            # Test another Background via first Combobox in Step 4
            bg_cbs = app.inspector.find_widgets(cls="TCombobox", visible_only=True)
            if bg_cbs:
                sess.select_combobox_option(bg_cbs[0], steps_down=2)
                sess.wait(0.18)
                sess.capture_screenshot(f"reg_def004_{lang}_step4_bg2")
                dcols_bg2, hclips_bg2 = _inspect_visible_labels(app, f"{lang}_step4_bg2")
                findings.extend(dcols_bg2)
                findings.extend(hclips_bg2)

            sess.assert_no_tk_errors()
        except Exception as exc:
            try:
                shots.append(str(screenshots.annotate_failure(app.pid, f"reg_def004_{lang}_error", str(exc))))
            except Exception:
                pass
            raise
        finally:
            win_mgr.close_all()
    return findings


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
        all_findings: List[str] = []
        for lang in ("it", "en"):
            all_findings.extend(_run_language_pass(lang, driver, screenshots, reports_dir, actions, shots))

        if all_findings:
            raise AssertionError(
                f"DEF-004 confirmed ({len(all_findings)} formatting/clipping issue(s)): " + " ; ".join(all_findings[:10])
            )

        return ScenarioResult(
            name="reg_def004_wizard_traits",
            status="PASSED",
            duration_sec=time.monotonic() - t0,
            initial_state=f"Character Creation Wizard IT+EN Steps 1 & 4 at 820x760 (backend={driver.backend_name})",
            expected_result="Zero '::' double colons and zero horizontal label clipping across Step 1 Races and Step 4 Backgrounds in IT & EN.",
            actual_result="All inspected races and backgrounds rendered without double colons or horizontal clipping.",
            actions=actions,
            screenshots=shots,
            tk_errors=[],
            covered_areas=["Character Manager & 5-Step Wizard", "Bilingual Switch & Keyboard Shortcuts"],
        )
    except Exception as exc:
        return ScenarioResult(
            name="reg_def004_wizard_traits",
            status="FAILED",
            duration_sec=time.monotonic() - t0,
            initial_state=f"Character Creation Wizard IT+EN Steps 1 & 4 at 820x760 (backend={driver.backend_name})",
            expected_result="Zero '::' double colons and zero horizontal label clipping across Step 1 Races and Step 4 Backgrounds in IT & EN.",
            actual_result=f"FAILED: {exc}",
            actions=actions,
            screenshots=shots,
            traceback_text=traceback.format_exc(),
        )
