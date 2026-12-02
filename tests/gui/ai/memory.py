"""
Persistent exploration memory, loop detection, and navigation tracking for AI GUI exploration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Set

from tests.gui.ai.schemas import ActionDecision, DefectRecord, StepEvaluation


@dataclass
class ExplorationMemory:
    """Maintains visited screens, tested controls, transitions, unexpected dialogs, and loop state."""

    visited_screens: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    tested_controls: Set[str] = field(default_factory=set)
    completed_interactions: List[Dict[str, Any]] = field(default_factory=list)
    failed_interactions: List[Dict[str, Any]] = field(default_factory=list)
    navigation_paths: List[Dict[str, Any]] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    unexpected_dialogs: List[Dict[str, Any]] = field(default_factory=list)
    defects: List[DefectRecord] = field(default_factory=list)
    screen_action_counts: Dict[str, int] = field(default_factory=dict)
    unchanged_streak: int = 0
    _known_titles: Set[str] = field(default_factory=set)

    def record_screen(self, screen_key: str, *, dhash: str, titles: List[str], screenshot_path: str) -> None:
        entry = self.visited_screens.get(screen_key)
        if entry is None:
            self.visited_screens[screen_key] = {
                "screen": screen_key,
                "first_dhash": dhash,
                "last_dhash": dhash,
                "visit_count": 1,
                "window_titles": list(titles),
            }
        else:
            entry["visit_count"] += 1
            entry["last_dhash"] = dhash
            entry["window_titles"] = list(titles)

        if screenshot_path and screenshot_path not in self.screenshots:
            self.screenshots.append(screenshot_path)
        for t in titles:
            self._known_titles.add(t)

    def record_step(
        self,
        *,
        screen_key: str,
        decision: ActionDecision,
        evaluation: StepEvaluation,
        after_screenshot: str,
    ) -> None:
        sig = decision.signature()
        self.tested_controls.add(f"{screen_key}::{sig}")
        combo_key = f"{screen_key}::{sig}"
        self.screen_action_counts[combo_key] = self.screen_action_counts.get(combo_key, 0) + 1

        if after_screenshot and after_screenshot not in self.screenshots:
            self.screenshots.append(after_screenshot)

        rec = {
            "step": decision.step,
            "screen": screen_key,
            "action": decision.action_type,
            "target": decision.target_label,
            "signature": sig,
            "diff_ratio": round(evaluation.diff_ratio, 4),
            "transition_occurred": evaluation.transition_occurred,
            "notes": evaluation.notes,
        }
        if evaluation.transition_occurred and not evaluation.tk_errors:
            self.completed_interactions.append(rec)
            self.unchanged_streak = 0
        else:
            if decision.action_type not in ("wait", "finish", "stop"):
                self.failed_interactions.append(rec)
                self.unchanged_streak += 1

        self.navigation_paths.append(
            {
                "step": decision.step,
                "from_screen": screen_key,
                "action": f"{decision.action_type}:{decision.target_label or sig}",
                "to_titles": list(evaluation.window_titles_after),
                "diff_ratio": round(evaluation.diff_ratio, 4),
            }
        )

        # Flag new modal/error dialogs that were not present prior to step
        for title in evaluation.window_titles_after:
            if title not in evaluation.window_titles_before:
                t_low = title.lower()
                if any(k in t_low for k in ("errore", "error", "avviso", "warning", "attenzione")):
                    self.unexpected_dialogs.append(
                        {"step": decision.step, "title": title, "screenshot": after_screenshot}
                    )

    def loop_warning(self) -> str:
        repeats = [k for k, v in self.screen_action_counts.items() if v >= 2]
        if self.unchanged_streak >= 2:
            return (
                f"Stagnation detected ({self.unchanged_streak} unchanged transitions in a row). "
                "Prefer Escape, Back button, or an untested control."
            )
        if repeats:
            return (
                f"Repeated interactions detected ({', '.join(repeats[-3:])}). "
                "Avoid loops: try an unvisited area, modal, or Back navigation."
            )
        return ""

    def to_digest(self) -> Dict[str, Any]:
        return {
            "visited_screen_count": len(self.visited_screens),
            "visited_screens": list(self.visited_screens.keys())[-12:],
            "tested_controls_count": len(self.tested_controls),
            "completed_count": len(self.completed_interactions),
            "failed_count": len(self.failed_interactions),
            "recent_actions": self.navigation_paths[-6:],
            "failed_interactions_tail": self.failed_interactions[-4:],
            "unexpected_dialogs": self.unexpected_dialogs[-4:],
            "defect_count": len(self.defects),
            "unchanged_streak": self.unchanged_streak,
            "loop_warning": self.loop_warning(),
        }
