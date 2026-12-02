"""
Post-action result evaluation and 6-category defect dossier builder.

Visual diffing and before/after screenshots remain primary; read-only
`AppInspector.get_errors()` and subprocess logs are consulted ONLY after each
action for exception diagnostics and defect classification.
"""

from __future__ import annotations

from typing import List, Optional

from tests.gui.ai.schemas import (
    DEFECT_CATEGORIES,
    ActionDecision,
    DefectRecord,
    StepEvaluation,
    VisualObservation,
)
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppProcess


class ResultEvaluator:
    """Evaluates each AI action step and creates reproducible DefectRecords."""

    def __init__(self, screenshots: ScreenshotEngine, min_transition_diff: float = 0.0025):
        self.screenshots = screenshots
        self.min_transition_diff = float(min_transition_diff)
        self._defect_seq = 0

    def _next_defect_id(self) -> str:
        self._defect_seq += 1
        return f"DEF-{self._defect_seq:03d}"

    def evaluate(
        self,
        *,
        app: AppProcess,
        obs_before: VisualObservation,
        decision: ActionDecision,
        after_raw_path: str,
        after_dhash: str,
        after_titles: List[str],
        action_history: List[dict],
        prev_error_count: int = 0,
    ) -> tuple[StepEvaluation, List[DefectRecord], int]:
        diff_ratio = ScreenshotEngine.image_diff_ratio(obs_before.raw_screenshot_path, after_raw_path)
        title_changed = list(obs_before.window_titles) != list(after_titles)
        visual_changed = diff_ratio >= self.min_transition_diff or obs_before.dhash != after_dhash

        all_tk_errors: List[str] = []
        try:
            all_tk_errors = app.inspector.get_errors()
        except Exception as exc:
            all_tk_errors = [f"inspector_unreachable: {exc}"]
        new_errors = all_tk_errors[prev_error_count:]

        at = decision.action_type
        if at in ("wait", "finish", "stop"):
            transition_ok = True
            note = f"Control action `{at}` executed cleanly"
        elif at == "resize_window":
            transition_ok = bool(after_titles) and not new_errors
            note = f"Window resized cleanly to {decision.width}x{decision.height} (diff={diff_ratio:.4f})"
        elif at == "restart_app":
            transition_ok = bool(after_titles) and not new_errors
            note = f"App restarted cleanly (titles={after_titles})"
        else:
            transition_ok = bool(visual_changed or title_changed) and not new_errors
            if new_errors:
                note = f"New Tk callback exception(s) detected: {len(new_errors)}"
            elif transition_ok:
                note = f"Transition observed (diff={diff_ratio:.4f}, title_changed={title_changed})"
            else:
                note = f"No visible response after `{at}` (diff={diff_ratio:.4f})"

        evaluation = StepEvaluation(
            step=decision.step,
            action_type=at,
            screen_before=decision.screen_name or (obs_before.window_titles[-1] if obs_before.window_titles else "Unknown"),
            screen_after_dhash=after_dhash,
            diff_ratio=diff_ratio,
            window_titles_before=list(obs_before.window_titles),
            window_titles_after=list(after_titles),
            transition_occurred=transition_ok,
            tk_errors=list(new_errors),
            notes=note,
        )

        defects: List[DefectRecord] = []
        logs_tail = app.read_logs()[-2000:]

        # 1. Explicit runtime Tk callback defects
        if new_errors:
            defects.append(
                self._build_defect(
                    step=decision.step,
                    category="application_defect",
                    title=f"Unhandled Tkinter exception during `{at}`",
                    expected=decision.expected_transition or "UI responds without unhandled callback exceptions.",
                    actual=" | ".join(err.splitlines()[-1] if err.splitlines() else err for err in new_errors),
                    before_path=obs_before.raw_screenshot_path,
                    after_path=after_raw_path,
                    rect=(decision.x - 18, decision.y - 18, 36, 36) if decision.x is not None and decision.y is not None else None,
                    action_history=action_history,
                    log_excerpt=logs_tail,
                    confidence=0.98,
                )
            )

        # 2. Agent-reported visual / functional / unexpected navigation / behavior defects
        for item in decision.suspected_defects:
            cat = str(item.get("category") or "application_defect").strip().lower()
            if cat not in DEFECT_CATEGORIES:
                cat = "application_defect"
            defects.append(
                self._build_defect(
                    step=decision.step,
                    category=cat,
                    title=str(item.get("title") or f"Visual agent defect at step {decision.step}"),
                    expected=str(item.get("expected") or decision.expected_transition or "Clean rendering and expected behavior."),
                    actual=str(item.get("actual") or "Visual defect observed on screenshot."),
                    before_path=obs_before.raw_screenshot_path,
                    after_path=after_raw_path,
                    rect=self._opt_rect(item.get("rect")),
                    action_history=action_history,
                    log_excerpt=logs_tail,
                    confidence=float(item.get("confidence", decision.confidence)),
                )
            )

        return evaluation, defects, len(all_tk_errors)

    @staticmethod
    def _opt_rect(raw) -> Optional[tuple[int, int, int, int]]:
        if isinstance(raw, (list, tuple)) and len(raw) == 4:
            try:
                return (int(raw[0]), int(raw[1]), int(raw[2]), int(raw[3]))
            except Exception:
                return None
        return None

    def _build_defect(
        self,
        *,
        step: int,
        category: str,
        title: str,
        expected: str,
        actual: str,
        before_path: str,
        after_path: str,
        rect: Optional[tuple[int, int, int, int]],
        action_history: List[dict],
        log_excerpt: str,
        confidence: float,
    ) -> DefectRecord:
        did = self._next_defect_id()
        ann_out = self.screenshots.output_dir / f"{did}_step_{step:03d}.png"
        annotated = ScreenshotEngine.annotate_image_file(
            after_path,
            f"[{did}][{category}] {title}",
            highlight_rect=rect,
            out_path=ann_out,
        )
        repro = [
            f"Step {a.get('step')}: {a.get('action')} -> {a.get('details')}"
            for a in action_history[-10:]
        ]
        return DefectRecord(
            defect_id=did,
            step=step,
            category=category,
            title=title,
            expected_behavior=expected,
            actual_behavior=actual,
            actions_performed=list(action_history[-10:]),
            before_screenshot=before_path,
            after_screenshot=after_path,
            annotated_screenshot=str(annotated),
            log_excerpt=log_excerpt,
            reproduction_steps=repro,
            confidence=confidence,
        )
