"""
Orchestrator for AI-driven visual GUI exploration (`--ai-explore`).

Keeps deterministic exploration (`tests/gui/framework/explorer.py`) completely
separate. Runs an isolated closed loop:
Capture screenshot -> Visual perception -> Provider decision -> Validation ->
DesktopInputDriver execution -> After screenshot -> Visual/Log evaluation -> Memory.
"""

from __future__ import annotations

import shutil
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

from tests.gui.ai.ai_reporter import AIExplorationReporter
from tests.gui.ai.evaluator import ResultEvaluator
from tests.gui.ai.executor import SafeActionExecutor
from tests.gui.ai.goal_tracker import GoalTracker
from tests.gui.ai.memory import ExplorationMemory
from tests.gui.ai.perception import VisualPerceptionEngine
from tests.gui.ai.providers import VisionDecisionProvider, get_vision_provider
from tests.gui.ai.schemas import ExplorationInterruptedError
from tests.gui.fixtures.seed_data import make_seed_campaign, make_seed_characters, make_seed_map
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult, StepActionRecord
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


class AIDrivenExplorer:
    """Closed-loop visual autonomous GUI explorer powered by VisionDecisionProvider."""

    def __init__(
        self,
        *,
        win_mgr: AppWindowManager,
        driver: DesktopInputDriver,
        screenshots: ScreenshotEngine,
        perception: VisualPerceptionEngine,
        provider: VisionDecisionProvider,
        executor: SafeActionExecutor,
        evaluator: ResultEvaluator,
        memory: ExplorationMemory,
        goal_tracker: GoalTracker,
    ):
        self.win_mgr = win_mgr
        self.driver = driver
        self.screenshots = screenshots
        self.perception = perception
        self.provider = provider
        self.executor = executor
        self.evaluator = evaluator
        self.memory = memory
        self.goal_tracker = goal_tracker
        self.actions: List[StepActionRecord] = []
        self.action_dicts: List[dict] = []
        self.steps_trace: List[Dict[str, Any]] = []

    def run(self, initial_app, max_steps: int = 12) -> tuple[Any, Dict[str, Any]]:
        app = initial_app
        prev_eval_dict: Optional[Dict[str, Any]] = None
        seen_err_count = 0

        for step in range(max(1, int(max_steps))):
            self.executor.check_interrupted()

            obs = self.perception.build_observation(
                pid=app.pid,
                step=step,
                backend_name=self.driver.backend_name,
                goal=self.goal_tracker.to_dict(),
                memory_digest=self.memory.to_digest(),
                previous_evaluation=prev_eval_dict,
            )
            screen_key = obs.window_titles[-1] if obs.window_titles else f"dhash:{obs.dhash[:8]}"
            self.memory.record_screen(
                screen_key,
                dhash=obs.dhash,
                titles=obs.window_titles,
                screenshot_path=obs.raw_screenshot_path,
            )

            decision = self.provider.decide(obs)
            self.goal_tracker.mark_completed(decision.completed_subgoals)
            if decision.screen_name:
                screen_key = decision.screen_name
                self.memory.record_screen(
                    screen_key,
                    dhash=obs.dhash,
                    titles=obs.window_titles,
                    screenshot_path=obs.raw_screenshot_path,
                )

            app, act_rec = self.executor.execute(app, decision, role="ai_explore")
            self.actions.append(act_rec)
            self.action_dicts.append({"step": step, "action": act_rec.action, "details": act_rec.details})

            if decision.action_type == "restart_app":
                seen_err_count = 0

            after_cap = self.perception.capture_step_images(pid=app.pid, step=step, tag="after", include_popups=True)
            evaluation, step_defects, seen_err_count = self.evaluator.evaluate(
                app=app,
                obs_before=obs,
                decision=decision,
                after_raw_path=str(after_cap["raw_path"]),
                after_dhash=str(after_cap["dhash"]),
                after_titles=list(after_cap["window_titles"]),  # type: ignore[arg-type]
                action_history=self.action_dicts,
                prev_error_count=seen_err_count,
            )

            self.memory.record_step(
                screen_key=screen_key,
                decision=decision,
                evaluation=evaluation,
                after_screenshot=str(after_cap["raw_path"]),
            )
            self.memory.defects.extend(step_defects)

            prev_eval_dict = evaluation.to_dict()
            self.steps_trace.append(
                {
                    "step": step,
                    "observation_grid": obs.grid_screenshot_path,
                    "decision": decision.to_dict(),
                    "evaluation": prev_eval_dict,
                    "defect_ids": [d.defect_id for d in step_defects],
                }
            )

            if decision.action_type in ("finish", "stop"):
                self.goal_tracker.mark_finished(decision.reasoning or f"Stopped on `{decision.action_type}`")
                break

        return app, {
            "steps_executed": len(self.steps_trace),
            "unique_screens": len(self.memory.visited_screens),
            "defects": len(self.memory.defects),
            "tk_errors": app.inspector.get_errors() if app.is_running() else [],
        }


def run_ai_exploration(
    reports_dir: Path,
    *,
    max_steps: int = 12,
    driver: Optional[DesktopInputDriver] = None,
    goal_text: str = "",
    provider_name: str = "agent-bridge",
    bridge_dir: Optional[Path] = None,
    decision_timeout_sec: float = 90.0,
    stop_file: Optional[Path] = None,
    provider: Optional[VisionDecisionProvider] = None,
) -> ScenarioResult:
    t0 = time.monotonic()
    drv = driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(
        reports_dir / "screenshots",
        capture_mode=("screen_grab" if drv._use_pyautogui else "auto"),
    )
    bdir = Path(bridge_dir) if bridge_dir else (Path(reports_dir) / "bridge" / "ai_explore")
    if bridge_dir is None and bdir.exists():
        shutil.rmtree(bdir, ignore_errors=True)
    bdir.mkdir(parents=True, exist_ok=True)

    active_provider = provider or get_vision_provider(
        provider_name,
        bridge_dir=bdir,
        decision_timeout_sec=float(decision_timeout_sec),
        stop_file=stop_file,
    )
    memory = ExplorationMemory()
    goal_tracker = GoalTracker(goal_text)
    reporter = AIExplorationReporter(Path(reports_dir) / "results")
    explorer: Optional[AIDrivenExplorer] = None
    tk_errors: List[str] = []
    logs_excerpt = ""

    with IsolatedGuiEnvironment(prefix="dnd_gui_ai_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign(
            "campagna_ai_explore",
            make_seed_campaign("Campagna AI Explore"),
            {"radura_test.json": make_seed_map()},
        )
        win_mgr = AppWindowManager(env, Path(reports_dir) / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="ai_explore", timeout=15.0)
            perception = VisualPerceptionEngine(screenshots, bdir)
            executor = SafeActionExecutor(win_mgr, drv, stop_file=stop_file)
            evaluator = ResultEvaluator(screenshots)
            explorer = AIDrivenExplorer(
                win_mgr=win_mgr,
                driver=drv,
                screenshots=screenshots,
                perception=perception,
                provider=active_provider,
                executor=executor,
                evaluator=evaluator,
                memory=memory,
                goal_tracker=goal_tracker,
            )
            app, summary = explorer.run(app, max_steps=max_steps)
            tk_errors = summary["tk_errors"]
            report_paths = reporter.write(
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                provider_name=active_provider.provider_name,
                backend_name=drv.backend_name,
                goal=goal_tracker.to_dict(),
                memory=memory,
                steps_trace=explorer.steps_trace,
            )
            return ScenarioResult(
                name=f"AI Visual Exploration ({summary['steps_executed']} steps)",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Isolated Launcher (provider={active_provider.provider_name}, backend={drv.backend_name})",
                expected_result=goal_tracker.goal.objective,
                actual_result=(
                    f"Executed {summary['steps_executed']} steps across {summary['unique_screens']} screens; "
                    f"defects={summary['defects']}; dossier={report_paths['latest_md'].name}"
                ),
                actions=explorer.actions,
                screenshots=list(memory.screenshots),
                tk_errors=tk_errors,
                covered_areas=["Autonomous Screenshot-Driven Exploration"],
            )
        except ExplorationInterruptedError as exc:
            report_paths = reporter.write(
                status="INTERRUPTED",
                duration_sec=time.monotonic() - t0,
                provider_name=active_provider.provider_name,
                backend_name=drv.backend_name,
                goal=goal_tracker.to_dict(),
                memory=memory,
                steps_trace=explorer.steps_trace if explorer else [],
                error_text=str(exc),
            )
            return ScenarioResult(
                name=f"AI Visual Exploration ({len(explorer.steps_trace) if explorer else 0} steps)",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Isolated Launcher (provider={active_provider.provider_name})",
                expected_result=goal_tracker.goal.objective,
                actual_result=f"INTERRUPTED: {exc} (dossier={report_paths['latest_md'].name})",
                actions=explorer.actions if explorer else [],
                screenshots=list(memory.screenshots),
                tk_errors=tk_errors,
                covered_areas=[],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None and app.is_running():
                try:
                    memory.screenshots.append(str(screenshots.annotate_failure(app.pid, "ai_exp_fail", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2000:]
            reporter.write(
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                provider_name=active_provider.provider_name,
                backend_name=drv.backend_name,
                goal=goal_tracker.to_dict(),
                memory=memory,
                steps_trace=explorer.steps_trace if explorer else [],
                error_text=tb,
            )
            return ScenarioResult(
                name="AI Visual Exploration",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Isolated Launcher (provider={active_provider.provider_name})",
                expected_result=goal_tracker.goal.objective,
                actual_result=str(exc),
                actions=explorer.actions if explorer else [],
                screenshots=list(memory.screenshots),
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
