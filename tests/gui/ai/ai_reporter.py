"""
Structured JSON + Markdown reporter for AI-driven visual exploration & defect dossiers.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from tests.gui.ai.memory import ExplorationMemory
from tests.gui.ai.schemas import DefectRecord


class AIExplorationReporter:
    """Writes standalone AI exploration dossiers (`ai_explore_*.{json,md}` and `ai_explore_latest.*`)."""

    def __init__(self, results_dir: Path):
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)

    def write(
        self,
        *,
        status: str,
        duration_sec: float,
        provider_name: str,
        backend_name: str,
        goal: Dict[str, Any],
        memory: ExplorationMemory,
        steps_trace: List[Dict[str, Any]],
        error_text: str = "",
    ) -> Dict[str, Path]:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = self.results_dir / f"ai_explore_{ts}.json"
        md_path = self.results_dir / f"ai_explore_{ts}.md"
        latest_json = self.results_dir / "ai_explore_latest.json"
        latest_md = self.results_dir / "ai_explore_latest.md"

        payload = {
            "status": status,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "duration_sec": round(float(duration_sec), 3),
            "provider": provider_name,
            "backend": backend_name,
            "goal": goal,
            "summary": {
                "steps_executed": len(steps_trace),
                "unique_screens": len(memory.visited_screens),
                "tested_controls": len(memory.tested_controls),
                "completed_interactions": len(memory.completed_interactions),
                "failed_interactions": len(memory.failed_interactions),
                "unexpected_dialogs": len(memory.unexpected_dialogs),
                "defects_reported": len(memory.defects),
            },
            "visited_screens": list(memory.visited_screens.values()),
            "navigation_paths": memory.navigation_paths,
            "unexpected_dialogs": memory.unexpected_dialogs,
            "defects": [d.to_dict() for d in memory.defects],
            "steps": steps_trace,
            "error": error_text,
        }
        txt = json.dumps(payload, indent=2, ensure_ascii=False)
        json_path.write_text(txt, encoding="utf-8")
        latest_json.write_text(txt, encoding="utf-8")

        md = self._format_markdown(payload, memory.defects)
        md_path.write_text(md, encoding="utf-8")
        latest_md.write_text(md, encoding="utf-8")
        return {"json": json_path, "md": md_path, "latest_json": latest_json, "latest_md": latest_md}

    @staticmethod
    def _format_markdown(payload: Dict[str, Any], defects: List[DefectRecord]) -> str:
        s = payload["summary"]
        g = payload["goal"]
        lines = [
            "# AI-Driven Autonomous GUI Exploration Report",
            "",
            f"- **Status:** `{payload['status']}` ({payload['duration_sec']}s)",
            f"- **Provider:** `{payload['provider']}` | **Input Backend:** `{payload['backend']}`",
            f"- **Objective:** {g.get('objective', '')}",
            f"- **Completed Subgoals:** {', '.join(g.get('completed_subgoals') or []) or 'None'}",
            f"- **Coverage:** Steps `{s['steps_executed']}` | Screens `{s['unique_screens']}` | "
            f"Controls `{s['tested_controls']}` | Defects `{s['defects_reported']}` | Unexpected Dialogs `{s['unexpected_dialogs']}`",
            "",
            "## Exploration Steps",
            "",
            "| Step | Screen | Action | Target | Diff | Transition | Notes |",
            "|---|---|---|---|---|---|---|",
        ]
        for st in payload["steps"]:
            ev = st.get("evaluation") or {}
            dec = st.get("decision") or {}
            lines.append(
                f"| {st.get('step')} | {dec.get('screen_name') or ev.get('screen_before', '')} | "
                f"`{dec.get('action_type')}` | {dec.get('target_label', '')} | "
                f"{ev.get('diff_ratio', 0.0)} | {ev.get('transition_occurred')} | {ev.get('notes', '')} |"
            )

        lines.extend(["", f"## Suspected Defects ({len(defects)})", ""])
        if not defects:
            lines.append("None reported.")
        else:
            for d in defects:
                lines.extend([
                    f"### [{d.defect_id}] `{d.category}` — {d.title} (step {d.step}, confidence={d.confidence:.2f})",
                    f"- **Expected:** {d.expected_behavior}",
                    f"- **Actual:** {d.actual_behavior}",
                    f"- **Before PNG:** `{Path(d.before_screenshot).name}` | **After PNG:** `{Path(d.after_screenshot).name}` | **Annotated PNG:** `{Path(d.annotated_screenshot).name}`",
                    "- **Reproduction Steps:**",
                    *[f"  - {r}" for r in d.reproduction_steps],
                    "",
                ])
        if payload.get("error"):
            lines.extend(["## Error", "", f"```text\n{payload['error']}\n```", ""])
        return "\n".join(lines)
