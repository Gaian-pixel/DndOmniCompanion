"""
Structured test execution reporter (JSON + Markdown reports with screenshots & logs).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class StepActionRecord:
    timestamp: str
    action: str
    details: str
    screenshot: Optional[str] = None


@dataclass
class ScenarioResult:
    name: str
    status: str  # PASSED | FAILED | SKIPPED
    duration_sec: float
    initial_state: str
    expected_result: str
    actual_result: str
    actions: List[StepActionRecord] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    tk_errors: List[str] = field(default_factory=list)
    logs_excerpt: str = ""
    traceback_text: str = ""
    covered_areas: List[str] = field(default_factory=list)


ALL_GUI_AREAS = [
    "Startup & Launcher Navigation",
    "Bilingual Switch & Keyboard Shortcuts",
    "Character Manager & 5-Step Wizard",
    "Character Sheet Editing & Deletion",
    "Campaign Library & Campaign Editor",
    "Tactical Battlemap Zoom/Pan/Grid/Ruler",
    "Token Drag-and-Drop, FoW, Weather & Context Menu",
    "Map Editor Window",
    "Combat Lifecycle, Initiative, Dice, HP & Conditions",
    "Multi-Client TCP Multiplayer Sync (1 Server + 2 Clients)",
    "Negative Inputs, Disconnection Recovery & Window Resize",
    "Autonomous Screenshot-Driven Exploration",
]


class TestRunReporter:
    """Collects scenario execution traces and writes JSON & Markdown reports."""

    def __init__(self, results_dir: Path, run_name: str = "gui_test_run"):
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.run_name = run_name
        self.started_at = datetime.now().isoformat(timespec="seconds")
        self._t0 = time.monotonic()
        self.scenarios: List[ScenarioResult] = []

    def add_result(self, res: ScenarioResult) -> None:
        self.scenarios.append(res)

    def summarize(self) -> Dict[str, Any]:
        total = len(self.scenarios)
        passed = sum(1 for s in self.scenarios if s.status == "PASSED")
        failed = sum(1 for s in self.scenarios if s.status == "FAILED")
        skipped = sum(1 for s in self.scenarios if s.status == "SKIPPED")
        duration = round(time.monotonic() - self._t0, 3)

        covered = sorted({a for s in self.scenarios if s.status == "PASSED" for a in s.covered_areas})
        not_covered = [a for a in ALL_GUI_AREAS if a not in covered]

        return {
            "run_name": self.run_name,
            "started_at": self.started_at,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
            "duration_sec": duration,
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "covered_areas": covered,
            "not_covered_areas": not_covered,
            "scenarios": [
                {
                    "name": s.name,
                    "status": s.status,
                    "duration_sec": round(s.duration_sec, 3),
                    "initial_state": s.initial_state,
                    "expected_result": s.expected_result,
                    "actual_result": s.actual_result,
                    "actions": [
                        {
                            "timestamp": a.timestamp,
                            "action": a.action,
                            "details": a.details,
                            "screenshot": a.screenshot,
                        }
                        for a in s.actions
                    ],
                    "screenshots": s.screenshots,
                    "tk_errors": s.tk_errors,
                    "logs_excerpt": s.logs_excerpt,
                    "traceback": s.traceback_text,
                    "covered_areas": s.covered_areas,
                }
                for s in self.scenarios
            ],
        }

    def write_reports(self) -> Dict[str, Path]:
        summary = self.summarize()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = self.results_dir / f"{self.run_name}_{ts}.json"
        md_path = self.results_dir / f"{self.run_name}_{ts}.md"
        named_latest_json = self.results_dir / f"{self.run_name}_latest.json"
        named_latest_md = self.results_dir / f"{self.run_name}_latest.md"
        latest_json = self.results_dir / "latest_report.json"
        latest_md = self.results_dir / "latest_report.md"

        json_txt = json.dumps(summary, indent=2, ensure_ascii=False)
        json_path.write_text(json_txt, encoding="utf-8")
        named_latest_json.write_text(json_txt, encoding="utf-8")
        latest_json.write_text(json_txt, encoding="utf-8")

        md_lines = [
            f"# Autonomous GUI Test Report — `{summary['run_name']}`",
            "",
            f"- **Started:** {summary['started_at']}",
            f"- **Finished:** {summary['finished_at']}",
            f"- **Duration:** {summary['duration_sec']}s",
            f"- **Summary:** Total `{summary['total']}` | Passed `{summary['passed']}` | Failed `{summary['failed']}` | Skipped `{summary['skipped']}`",
            "",
            "## Coverage Overview",
            f"- **Covered ({len(summary['covered_areas'])}):** {', '.join(summary['covered_areas']) or 'None'}",
            f"- **Not Covered ({len(summary['not_covered_areas'])}):** {', '.join(summary['not_covered_areas']) or 'None'}",
            "",
            "## Scenario Details",
            "",
        ]
        for s in summary["scenarios"]:
            md_lines.extend([
                f"### [{s['status']}] `{s['name']}` ({s['duration_sec']}s)",
                f"- **Initial State:** {s['initial_state']}",
                f"- **Expected:** {s['expected_result']}",
                f"- **Actual:** {s['actual_result']}",
                f"- **Screenshots ({len(s['screenshots'])}):** {', '.join(f'`{Path(p).name}`' for p in s['screenshots']) or 'None'}",
                "",
                "| Time | Action | Details | Screenshot |",
                "|---|---|---|---|",
            ])
            for act in s["actions"]:
                sc = f"`{Path(act['screenshot']).name}`" if act["screenshot"] else "—"
                md_lines.append(f"| {act['timestamp']} | {act['action']} | {act['details']} | {sc} |")
            if s["tk_errors"]:
                md_lines.extend(["", "**Tk Callback Errors:**", "```", "\n".join(s["tk_errors"]), "```"])
            if s["traceback"]:
                md_lines.extend(["", "**Failure Traceback:**", "```", s["traceback"], "```"])
            md_lines.append("")

        md_txt = "\n".join(md_lines)
        md_path.write_text(md_txt, encoding="utf-8")
        named_latest_md.write_text(md_txt, encoding="utf-8")
        latest_md.write_text(md_txt, encoding="utf-8")
        return {
            "json": json_path,
            "md": md_path,
            "named_latest_json": named_latest_json,
            "named_latest_md": named_latest_md,
            "latest_json": latest_json,
            "latest_md": latest_md,
        }
