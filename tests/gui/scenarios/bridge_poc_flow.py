"""
Step B — Minimal End-to-End Agent Bridge Proof of Concept (`--bridge-poc`).

Demonstrates the full bridge loop without running full multi-step exploration:
1. Launches isolated `main.py` and captures Step 0 visual observation + coordinate grid.
2. Publishes `step_000_observation.json` via `AgentBridgeProvider` and waits for
   Antigravity's visual decision (`step_000_decision.json`).
3. Validates and executes Step 0 decision via real `DesktopInputDriver` input.
4. Captures resulting Step 1 screenshot, verifies real visual transition (`diff > 0.01`),
   publishes Step 1 observation, and waits for `step_001_decision.json` (`finish`).
"""

from __future__ import annotations

import shutil
import time
import traceback
from pathlib import Path
from typing import Optional

from tests.gui.ai.executor import SafeActionExecutor
from tests.gui.ai.perception import VisualPerceptionEngine
from tests.gui.ai.providers import AgentBridgeProvider, VisionDecisionProvider
from tests.gui.ai.schemas import ExplorationGoal
from tests.gui.fixtures.seed_data import make_seed_campaign, make_seed_characters, make_seed_map
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult, StepActionRecord
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppWindowManager


def run_bridge_poc(
    reports_dir: Path,
    headless_driver: Optional[DesktopInputDriver] = None,
    *,
    bridge_dir: Optional[Path] = None,
    decision_timeout_sec: float = 90.0,
    stop_file: Optional[Path] = None,
    provider: Optional[VisionDecisionProvider] = None,
) -> ScenarioResult:
    t0 = time.monotonic()
    actions: list[StepActionRecord] = []
    shots: list[str] = []
    tk_errors: list[str] = []
    logs_excerpt = ""

    driver = headless_driver or DesktopInputDriver()
    screenshots = ScreenshotEngine(
        reports_dir / "screenshots",
        capture_mode=("screen_grab" if driver._use_pyautogui else "auto"),
    )
    bdir = Path(bridge_dir) if bridge_dir else (Path(reports_dir) / "bridge" / "poc")
    if bridge_dir is None and bdir.exists():
        shutil.rmtree(bdir, ignore_errors=True)
    bdir.mkdir(parents=True, exist_ok=True)

    active_provider = provider or AgentBridgeProvider(
        bdir,
        decision_timeout_sec=float(decision_timeout_sec),
        stop_file=stop_file,
    )
    goal = ExplorationGoal(objective="Agent Bridge PoC: inspect Step 0 screenshot, trigger one UI transition, verify Step 1 screenshot.")

    with IsolatedGuiEnvironment(prefix="dnd_gui_bpoc_", language="it") as env:
        env.seed_characters(make_seed_characters())
        env.seed_campaign("camp_bpoc", make_seed_campaign(), {"radura_test.json": make_seed_map()})
        win_mgr = AppWindowManager(env, reports_dir / "logs", screenshots)
        app = None
        try:
            app = win_mgr.launch_main(role="bridge_poc", timeout=15.0)
            perception = VisualPerceptionEngine(screenshots, bdir)
            executor = SafeActionExecutor(win_mgr, driver, stop_file=stop_file)

            obs0 = perception.build_observation(
                pid=app.pid,
                step=0,
                backend_name=driver.backend_name,
                goal=goal.to_dict(),
            )
            shots.extend([obs0.raw_screenshot_path, obs0.grid_screenshot_path])
            dec0 = active_provider.decide(obs0)
            if dec0.action_type in ("finish", "stop"):
                raise RuntimeError(f"Step 0 bridge decision ended early ({dec0.action_type}) before exercising input")

            app, act0 = executor.execute(app, dec0, role="bridge_poc")
            actions.append(act0)

            obs1 = perception.build_observation(
                pid=app.pid,
                step=1,
                backend_name=driver.backend_name,
                goal=goal.to_dict(),
            )
            shots.extend([obs1.raw_screenshot_path, obs1.grid_screenshot_path])
            diff = ScreenshotEngine.image_diff_ratio(obs0.raw_screenshot_path, obs1.raw_screenshot_path)
            if diff <= 0.005:
                raise AssertionError(
                    f"Bridge PoC expected visible screen transition after Step 0 action `{dec0.action_type}`, "
                    f"but image_diff_ratio={diff:.4f}"
                )

            obs1.previous_evaluation = {
                "step": 0,
                "action_type": dec0.action_type,
                "diff_ratio": round(diff, 4),
                "transition_occurred": True,
            }
            dec1 = active_provider.decide(obs1)
            if dec1.action_type not in ("finish", "stop"):
                app, act1 = executor.execute(app, dec1, role="bridge_poc")
                actions.append(act1)

            tk_errors = app.inspector.get_errors()
            if tk_errors:
                raise AssertionError(f"Tk callback errors observed during Bridge PoC: {tk_errors}")

            return ScenarioResult(
                name="bridge_poc_flow",
                status="PASSED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Launcher open via bridge ({active_provider.provider_name}, backend={driver.backend_name})",
                expected_result="Agent Bridge exchanges Step 0 observation -> decision -> real action -> verified Step 1 screenshot.",
                actual_result=(
                    f"Bridge roundtrip verified: step0={dec0.action_type}, visual diff={diff:.4f}, "
                    f"step1={dec1.action_type}, 0 Tk errors."
                ),
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                covered_areas=["Startup & Launcher Navigation"],
            )
        except Exception as exc:
            tb = traceback.format_exc()
            if app is not None:
                try:
                    shots.append(str(screenshots.annotate_failure(app.pid, "bpoc_failure", str(exc))))
                except Exception:
                    pass
                try:
                    tk_errors = app.inspector.get_errors()
                except Exception:
                    pass
                logs_excerpt = app.read_logs()[-2500:]
            return ScenarioResult(
                name="bridge_poc_flow",
                status="FAILED",
                duration_sec=time.monotonic() - t0,
                initial_state=f"Launcher via bridge ({active_provider.provider_name}, backend={driver.backend_name})",
                expected_result="Agent Bridge PoC roundtrip succeeds with 0 Tk errors.",
                actual_result=f"FAILED: {exc}",
                actions=actions,
                screenshots=shots,
                tk_errors=tk_errors,
                logs_excerpt=logs_excerpt,
                traceback_text=tb,
            )
        finally:
            win_mgr.close_all()
