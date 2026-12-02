"""
Regression Scenario — DEF-002: Character Hub Search Filter, Selection & Preview Rendering.

Deterministically validates the 9-step controlled fixture flow:
1. Open Character Hub with 3 controlled characters (Aldric Vanguard, Lyra Starweaver, Bram Ironshield).
2. Click Aldric Vanguard in Treeview and confirm full preview (header, badges, ATTRIBUTI, summary).
3. Type search query 'Lyra Starweaver' and measure immediate (+200ms) vs settled (+850ms) pixel
   paint & widget rebuild churn (`scroll_canvas` destruction storm on un-debounced `trace_add`).
4. Click filtered Lyra Starweaver row and verify full preview values.
5. Clear search via '✖', click Bram Ironshield, and verify full preview update.
"""

from __future__ import annotations

import re
import time
import traceback
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from tests.gui.fixtures.seed_data import make_regression_characters
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.helpers import GuiSession
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


def _collect_preview_metrics(
    app,
    screenshots: ScreenshotEngine,
    *,
    expected_name: str,
    shot_name: str,
    sess: GuiSession,
) -> Dict[str, object]:
    img, bounds = screenshots.capture_pid_window(app.pid, include_popups=True)
    shot_path = sess.capture_screenshot(shot_name)
    snap = app.inspector.snapshot()
    flat = app.inspector.flatten_widgets(snap, visible_only=False)

    ox, oy = int(bounds[0]), int(bounds[1])
    name_node = next((w for w in flat if w["cls"] == "Label" and w.get("text") == expected_name), None)
    attr_frame = next(
        (w for w in flat if w["cls"] == "Labelframe" and "ATTRIBUT" in str(w.get("text") or "").upper()),
        None,
    )
    canvases = [w["path"] for w in flat if w["cls"] == "Canvas"]

    max_canvas_seq = 0
    for cp in canvases:
        m = re.search(r"canvas(\d*)$", cp)
        if m:
            seq = int(m.group(1)) if m.group(1) else 1
            max_canvas_seq = max(max_canvas_seq, seq)

    name_std = 0.0
    if name_node and name_node.get("rect"):
        nx, ny, nw, nh = name_node["rect"]
        name_std = ScreenshotEngine.region_contrast_std(img, (nx - ox, ny - oy, max(120, nw), max(26, nh + 18)))

    attr_std = 0.0
    if attr_frame and attr_frame.get("rect"):
        ax, ay, aw, ah = attr_frame["rect"]
        attr_std = ScreenshotEngine.region_contrast_std(
            img,
            (ax - ox + 8, ay - oy + 18, max(20, aw - 16), max(20, ah - 24)),
        )

    visible_texts = [str(w.get("text") or "") for w in flat if w.get("visible") and w.get("text")]
    return {
        "shot": str(shot_path),
        "expected_name_present": name_node is not None and bool(name_node.get("mapped")),
        "name_std": round(name_std, 2),
        "attr_std": round(attr_std, 2),
        "max_canvas_seq": max_canvas_seq,
        "visible_texts": visible_texts,
        "bounds": bounds,
    }


def _find_tree_row_rect(app, name_substring: str) -> Optional[Tuple[int, int, int, int]]:
    trees = app.inspector.find_widgets(cls="Treeview", visible_only=True)
    for tr in trees:
        for it in tr.get("items") or []:
            vals = " ".join(str(v) for v in (it.get("values") or []))
            if name_substring.lower() in vals.lower() and it.get("rect"):
                r = it["rect"]
                return (int(r[0]), int(r[1]), int(r[2]), int(r[3]))
    return None


def _assert_preview_tokens(metrics: Dict[str, object], tokens: List[str], context: str) -> None:
    joined = "\n".join(metrics["visible_texts"])  # type: ignore[arg-type]
    missing = [tok for tok in tokens if tok not in joined]
    if missing:
        raise AssertionError(f"{context}: missing expected preview tokens {missing}")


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

    with IsolatedGuiEnvironment(prefix="dnd_gui_reg002_", language="it") as env:
        env.seed_characters(make_regression_characters())
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="reg_def002", timeout=15.0)
            sess = GuiSession(app, driver, screenshots, win_mgr, step_log=actions, shot_log=shots)

            # Step 1: Open Character Hub
            sess.click_widget(cls="TButton", text_contains="I Miei Personaggi", timeout=5.0)
            sess.assert_screen_contains(window_title_contains="Gestione Personaggi", text_contains="Aldric Vanguard", timeout=6.0)

            # Step 2-3: Click Aldric Vanguard & verify full preview
            aldric_rect = sess.wait_until(lambda: _find_tree_row_rect(app, "Aldric Vanguard"), timeout=5.0, desc="Aldric row")
            ax, ay = app.inspector.center_of(aldric_rect)
            sess.click_at(ax, ay)
            sess.wait(0.25)
            m_aldric = _collect_preview_metrics(
                app, screenshots, expected_name="Aldric Vanguard", shot_name="reg_def002_01_aldric_selected", sess=sess
            )
            _assert_preview_tokens(
                m_aldric,
                ["Aldric Vanguard", "HP: 38/38", "CA: 18", "30", "ft", "Iniz: +1", "18 (+4)", "16 (+3)", "3 Armi", "2 Incantesimi"],
                "Step 3 (Aldric selected)",
            )
            if m_aldric["name_std"] < 15.0 or m_aldric["attr_std"] < 15.0:
                raise AssertionError(f"Step 3 baseline preview failed to paint: {m_aldric}")

            # Step 4: Type 'Lyra Starweaver' in search box and measure immediate post-filter paint vs settled (+850ms)
            sess.click_widget(cls="TEntry", index=0, timeout=5.0)
            sess.type_text("Lyra Starweaver", interval=0.006)
            sess.wait_until(
                lambda: len((app.inspector.find_widgets(cls="Treeview", visible_only=True) or [{}])[0].get("items") or []) == 1,
                timeout=4.0,
                poll=0.02,
                desc="Treeview filtered to Lyra Starweaver",
            )
            m_search_200 = _collect_preview_metrics(
                app, screenshots, expected_name="Lyra Starweaver", shot_name="reg_def002_02_search_200ms", sess=sess
            )
            sess.wait(0.65)
            m_search_settled = _collect_preview_metrics(
                app, screenshots, expected_name="Lyra Starweaver", shot_name="reg_def002_03_search_settled_850ms", sess=sess
            )
            _assert_preview_tokens(
                m_search_settled,
                ["Lyra Starweaver", "HP: 27/27", "CA: 13", "Iniz: +3", "18 (+4)", "1 Armi", "4 Incantesimi", "1 Oggetti"],
                "Step 4b (Search settled @850ms)",
            )

            # Step 5-6: Click filtered row & verify full preview
            lyra_rect = sess.wait_until(lambda: _find_tree_row_rect(app, "Lyra Starweaver"), timeout=5.0, desc="Lyra filtered row")
            lx, ly = app.inspector.center_of(lyra_rect)
            sess.click_at(lx, ly)
            sess.wait(0.25)
            m_lyra_clicked = _collect_preview_metrics(
                app, screenshots, expected_name="Lyra Starweaver", shot_name="reg_def002_04_lyra_clicked", sess=sess
            )
            _assert_preview_tokens(
                m_lyra_clicked,
                ["Lyra Starweaver", "HP: 27/27", "CA: 13", "Iniz: +3", "18 (+4)", "4 Incantesimi"],
                "Step 6 (Filtered Lyra clicked)",
            )

            # Step 7-9: Clear search, wait for full list restore, click Bram Ironshield & verify preview updates
            sess.click_widget(cls="TButton", text_contains="✖", timeout=5.0)
            sess.wait(0.25)
            bram_rect = sess.wait_until(lambda: _find_tree_row_rect(app, "Bram Ironshield"), timeout=5.0, desc="Bram row after clear")
            bx, by = app.inspector.center_of(bram_rect)
            sess.click_at(bx, by)
            sess.wait(0.25)
            m_bram = _collect_preview_metrics(
                app, screenshots, expected_name="Bram Ironshield", shot_name="reg_def002_05_bram_reselected", sess=sess
            )
            _assert_preview_tokens(
                m_bram,
                ["Bram Ironshield", "HP: 24/24", "CA: 17", "25", "ft", "Iniz: +0", "16 (+3)", "2 Armi", "3 Incantesimi", "3 Oggetti"],
                "Step 9 (Bram selected after clear)",
            )

            sess.assert_no_tk_errors()

            # Check immediate post-filter render integrity & rebuild churn (DEF-002 root cause)
            reg_failures = []
            if float(m_search_200["name_std"]) < 15.0:
                reg_failures.append(f"name_px_std@200ms={m_search_200['name_std']} < 15.0 (blank preview header after search)")
            if float(m_search_200["attr_std"]) < 15.0:
                reg_failures.append(f"attr_px_std@200ms={m_search_200['attr_std']} < 15.0 (blank ATTRIBUTI grid after search)")
            if int(m_search_200["max_canvas_seq"]) > 12:
                reg_failures.append(f"canvas_rebuild_count={m_search_200['max_canvas_seq']} > 12 (un-debounced search rebuild storm)")

            if reg_failures:
                raise AssertionError(
                    "DEF-002 confirmed (prompt render flicker + rebuild storm during live typing; "
                    f"settled@850ms painted name_std={m_search_settled['name_std']} attr_std={m_search_settled['attr_std']}): "
                    + " | ".join(reg_failures)
                )

            return ScenarioResult(
                name="reg_def002_hub_preview",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Character Hub 3 controlled heroes (backend={driver.backend_name})",
                expected_result="Immediate & settled preview headers, badges, ATTRIBUTI, and counters remain populated across selection, search, and clear.",
                actual_result=(
                    f"All 9 steps passed; @200ms name_std={m_search_200['name_std']}, "
                    f"attr_std={m_search_200['attr_std']}, canvas_seq={m_search_200['max_canvas_seq']}."
                ),
                actions=actions,
                screenshots=shots,
                tk_errors=app.inspector.get_errors(),
                covered_areas=["Character Manager & 5-Step Wizard"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "reg_def002_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="reg_def002_hub_preview",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Character Hub 3 controlled heroes (backend={driver.backend_name})",
                expected_result="Immediate & settled preview headers, badges, ATTRIBUTI, and counters remain populated across selection, search, and clear.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
