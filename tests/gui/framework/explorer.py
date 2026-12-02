"""
Deterministic Screenshot-Driven Autonomous GUI Explorer (Zero AI).

Uses perceptual hashes (64-bit dHash), screenshot pixel diff ratios, and the
read-only Tkinter widget graph to explore screens, tabs, buttons, and inputs
without repeating visited paths in tight loops.
"""

from __future__ import annotations

import hashlib
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from tests.gui.fixtures.seed_data import make_seed_campaign, make_seed_characters, make_seed_map
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.helpers import GuiSession
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


_AVOID_LABELS = ("esci", "exit", "quit", "elimina", "delete", "rimuovi", "uninstall")
_BACK_LABELS = ("indietro", "back", "annulla", "cancel", "chiudi", "close", "menu principale")
_PRIORITY_KEYWORDS = (
    "campagn",
    "personagg",
    "nuovo",
    "avvia",
    "iniziat",
    "bestiar",
    "mondo",
    "audio",
    "lingua",
    "griglia",
    "srd",
    "unisciti",
    "avanti",
    "modifica",
    "scheda",
)


@dataclass
class ExplorationHistory:
    visited_states: Set[str] = field(default_factory=set)
    action_counts: Dict[Tuple[str, str], int] = field(default_factory=dict)
    transitions: List[Tuple[str, str, str, float]] = field(default_factory=list)
    unchanged_streak: int = 0

    def record_action(self, state_fp: str, action_sig: str) -> None:
        key = (state_fp, action_sig)
        self.action_counts[key] = self.action_counts.get(key, 0) + 1

    def count_for(self, state_fp: str, action_sig: str) -> int:
        return self.action_counts.get((state_fp, action_sig), 0)


class AutonomousGuiExplorer:
    """Deterministic novelty-guided desktop UI explorer."""

    def __init__(self, session: GuiSession):
        self.sess = session
        self.history = ExplorationHistory()

    @staticmethod
    def _state_fingerprint(snap: Dict[str, Any], dhash: str | int) -> str:
        wins = snap.get("windows") or []
        top_win = wins[-1] if wins else {}
        title = str(top_win.get("title") or "")
        labels: List[str] = []
        stack = [top_win.get("tree")]
        while stack and len(labels) < 40:
            node = stack.pop()
            if not isinstance(node, dict):
                continue
            if node.get("visible"):
                cls = str(node.get("cls") or "")
                txt = str(node.get("text") or "").strip()[:24]
                if cls in ("TButton", "Button", "TNotebook", "TEntry", "TCombobox") and txt:
                    labels.append(f"{cls}:{txt}")
                for t in node.get("tabs") or []:
                    if t.get("selected"):
                        labels.append(f"TabSel:{t.get('text','')}")
            stack.extend(reversed(node.get("children") or []))
        hash_int = int(dhash, 16) if isinstance(dhash, str) else int(dhash)
        sig_raw = f"{title}|{len(wins)}|{','.join(sorted(labels))}|{hash_int >> 4}"
        return hashlib.sha1(sig_raw.encode("utf-8", errors="replace")).hexdigest()[:12]

    @staticmethod
    def _widget_sig(kind: str, label: str, rect: List[int]) -> str:
        clean = " ".join(label.split())[:36]
        return f"{kind}:{clean}@{rect[0]//16},{rect[1]//16}"

    def _collect_candidates(self, snap: Dict[str, Any], state_fp: str) -> List[Tuple[int, str, str, List[int]]]:
        """Return list of `(score, kind, label, rect)` sorted descending by priority."""
        wins = snap.get("windows") or []
        if not wins:
            return []
        target_win = wins[-1]
        win_count = len(wins)
        nodes = self.sess.app.inspector.flatten_widgets({"windows": [target_win]}, visible_only=True)
        candidates: List[Tuple[int, str, str, List[int]]] = []

        for w in nodes:
            cls = str(w.get("cls") or "")
            st = str(w.get("state") or "").lower()
            if "disabled" in st:
                continue
            rect = w.get("rect")
            if not rect or len(rect) != 4 or rect[2] < 8 or rect[3] < 8:
                continue

            if cls == "TNotebook":
                for tab in w.get("tabs") or []:
                    if tab.get("selected"):
                        continue
                    t_txt = str(tab.get("text") or "")
                    t_rect = tab.get("rect") or rect
                    sig = self._widget_sig("tab", t_txt, t_rect)
                    seen = self.history.count_for(state_fp, sig)
                    score = (85 if seen == 0 else -40 * seen)
                    candidates.append((score, "tab", t_txt, t_rect))
                continue

            if cls in ("TButton", "Button"):
                txt = str(w.get("text") or "").strip()
                low = txt.lower()
                if any(bad in low for bad in _AVOID_LABELS):
                    continue
                sig = self._widget_sig("button", txt or cls, rect)
                seen = self.history.count_for(state_fp, sig)
                score = 95 if seen == 0 else -45 * seen
                if any(p in low for p in _PRIORITY_KEYWORDS):
                    score += 20
                if any(b in low for b in _BACK_LABELS):
                    # Prefer forward navigation first; use back buttons if secondary modal or exhausted
                    score += (15 if win_count > 1 else -30)
                if not txt:
                    score -= 10
                candidates.append((score, "button", txt or "<icon_btn>", rect))

            elif cls == "TEntry":
                val = str(w.get("value") or "")
                sig = self._widget_sig("entry", "input", rect)
                seen = self.history.count_for(state_fp, sig)
                score = (55 if seen == 0 else -60 * seen) + (10 if not val else 0)
                candidates.append((score, "entry", "input_field", rect))

        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates

    def run(self, max_steps: int = 15) -> Dict[str, Any]:
        explored_windows: Set[str] = set()
        executed = 0
        prev_shot: Optional[Path] = None

        for step in range(max_steps):
            self.sess.wait(0.08)
            snap = self.sess.app.inspector.snapshot()
            wins = snap.get("windows") or []
            if wins:
                explored_windows.add(str(wins[-1].get("title") or "App"))

            shot = self.sess.capture_screenshot(f"exp_{step:02d}")
            dhash = ScreenshotEngine.perceptual_hash(shot)
            state_fp = self._state_fingerprint(snap, dhash)
            self.history.visited_states.add(state_fp)

            errs = self.sess.app.inspector.get_errors()
            assert not errs, f"Tk callback errors observed at exploration step {step}: {errs}"

            if prev_shot is not None:
                diff = ScreenshotEngine.image_diff_ratio(prev_shot, shot)
                if diff < 0.001:
                    self.history.unchanged_streak += 1
                else:
                    self.history.unchanged_streak = 0
            prev_shot = shot

            # Escape recovery if modal stays stuck with no visual change
            if len(wins) > 1 and self.history.unchanged_streak >= 2:
                self.sess.press_key("escape")
                self.sess.wait(0.15)
                self.history.unchanged_streak = 0
                executed += 1
                continue

            cands = self._collect_candidates(snap, state_fp)
            if not cands or cands[0][0] < -20:
                if len(wins) > 1:
                    self.sess.press_key("escape")
                else:
                    # Navigate back or exit current sub-screen via Escape
                    self.sess.press_key("escape")
                self.sess.wait(0.15)
                executed += 1
                continue

            _score, kind, label, rect = cands[0]
            sig = self._widget_sig(kind, label, rect)
            self.history.record_action(state_fp, sig)

            cx, cy = self.sess.app.inspector.center_of(rect)
            self.sess.click_at(cx, cy)
            if kind == "entry":
                self.sess.clear_and_type("Goblin")
                self.sess.press_key("return")

            self.sess.wait(0.18)
            # Recover gracefully if the app unexpectedly opened an info modal blocking flow
            after_snap = self.sess.app.inspector.snapshot()
            after_shot = self.sess.capture_screenshot(f"exp_{step:02d}_after", marker_xy=(cx, cy))
            after_hash = ScreenshotEngine.perceptual_hash(after_shot)
            after_fp = self._state_fingerprint(after_snap, after_hash)
            step_diff = ScreenshotEngine.image_diff_ratio(shot, after_shot)
            self.history.transitions.append((state_fp, f"{kind}:{label}", after_fp, round(step_diff, 4)))
            executed += 1

        # Final sweep: check zero Tk errors
        errs_final = self.sess.assert_no_tk_errors()
        return {
            "steps_executed": executed,
            "unique_states": len(self.history.visited_states),
            "windows_visited": sorted(explored_windows),
            "transitions": len(self.history.transitions),
            "tk_errors": errs_final,
        }


def run_autonomous_exploration(
    reports_dir: Path,
    max_steps: int = 15,
    driver: DesktopInputDriver | None = None,
) -> ScenarioResult:
    t0 = time.monotonic()
    actions: List[dict] = []
    shots: List[str] = []
    tk_errors: List[str] = []
    logs_excerpt = ""
    drv = driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(reports_dir / "screenshots", capture_mode=("screen_grab" if drv._use_pyautogui else "auto"))

    with IsolatedGuiEnvironment(prefix="dnd_gui_exp_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign(
            "campagna_exp",
            make_seed_campaign("Campagna Explore"),
            {"radura_test.json": make_seed_map()},
        )
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="exp_app", timeout=15.0)
            sess = GuiSession(app, drv, screenshots, win_mgr, step_log=actions, shot_log=shots)
            explorer = AutonomousGuiExplorer(sess)
            summary = explorer.run(max_steps=max_steps)
            tk_errors = summary["tk_errors"]
            return ScenarioResult(
                name=f"Autonomous Exploration ({summary['steps_executed']} steps)",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state="Isolated Launcher with seeded characters and campaign",
                expected_result="Explore screens/controls via screenshots without infinite loops or Tk errors.",
                actual_result=(
                    f"Executed {summary['steps_executed']} steps across {summary['unique_states']} unique states; "
                    f"windows={summary['windows_visited']}"
                ),
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                covered_areas=["Autonomous Screenshot-Driven Exploration"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            try:
                if app:
                    logs_excerpt = app.read_logs()[-2000:]
                    err_shot = screenshots.annotate_failure(app.pid, "exp_failure", f"Exploration failed: {exc}")
                    shots.append(str(err_shot))
                    tk_errors = app.inspector.get_errors()
            except Exception:
                pass
            return ScenarioResult(
                name=f"Autonomous Exploration ({max_steps} steps)",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state="Isolated Launcher",
                expected_result="Zero Tk errors during autonomous exploration.",
                actual_result=str(exc),
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
                covered_areas=["Autonomous Screenshot-Driven Exploration"],
            )
        finally:
            win_mgr.close_all()
