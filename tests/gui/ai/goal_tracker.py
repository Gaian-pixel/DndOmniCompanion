"""
Natural-language objective tracking for goal-oriented AI GUI exploration.
"""

from __future__ import annotations

import re
from typing import List

from tests.gui.ai.schemas import ExplorationGoal


_DEFAULT_GENERAL_OBJECTIVE = (
    "Autonomously explore D&D OmniCompanion screens, secondary dialogs, forms, and visual controls, "
    "recovering from loops and reporting any rendering, functional, or input defects."
)


class GoalTracker:
    """Tracks testing objectives, derived subgoals, persistence requirements, and completion."""

    def __init__(self, objective: str = ""):
        clean = str(objective or "").strip() or _DEFAULT_GENERAL_OBJECTIVE
        low = clean.lower()
        need_persist = any(k in low for k in ("persist", "restart", "reopen", "riavvi", "riapr"))
        subgoals = self._derive_subgoals(clean)
        self.goal = ExplorationGoal(
            objective=clean,
            subgoals=subgoals,
            completed_subgoals=[],
            require_persistence_check=need_persist,
        )
        self.finished_by_agent: bool = False
        self.finish_reason: str = ""

    @staticmethod
    def _derive_subgoals(objective: str) -> List[str]:
        parts = [p.strip(" .") for p in re.split(r"[,;.]|\band\b|\bthen\b", objective) if len(p.strip()) >= 6]
        if len(parts) <= 1:
            return [objective.strip()]
        return parts[:8]

    def mark_completed(self, subgoals: List[str]) -> None:
        existing = {s.lower() for s in self.goal.completed_subgoals}
        for sg in subgoals:
            clean = str(sg).strip()
            if clean and clean.lower() not in existing:
                self.goal.completed_subgoals.append(clean)
                existing.add(clean.lower())

    def mark_finished(self, reason: str = "") -> None:
        self.finished_by_agent = True
        self.finish_reason = str(reason or "Completed objective")

    def to_dict(self) -> dict:
        d = self.goal.to_dict()
        d["finished_by_agent"] = self.finished_by_agent
        d["finish_reason"] = self.finish_reason
        return d
