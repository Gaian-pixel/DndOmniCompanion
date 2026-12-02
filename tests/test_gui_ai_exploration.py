"""
Fast automated unit & integration tests for `tests/gui/ai/` (`--ai-explore`).

Covers:
- ActionDecision schema, window-bounds safety clamping, and forbidden hotkey guards
- AgentBridgeProvider IPC roundtrip, invalid decision retry recovery, timeout, and STOP halt
- ExplorationMemory stagnation/loop detection & GoalTracker subgoal/persistence parsing
- ResultEvaluator 6-category defect generation & annotated PNG dossiers
- End-to-end isolated `run_ai_exploration()` with CallableDecisionProvider and `restart_app`
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from PIL import Image

from tests.gui.ai.ai_explorer import run_ai_exploration
from tests.gui.ai.evaluator import ResultEvaluator
from tests.gui.ai.goal_tracker import GoalTracker
from tests.gui.ai.memory import ExplorationMemory
from tests.gui.ai.providers import AgentBridgeProvider, CallableDecisionProvider
from tests.gui.ai.schemas import (
    ActionDecision,
    BridgeTimeoutError,
    ExplorationInterruptedError,
    VisualObservation,
)
from tests.gui.framework.screenshot_engine import ScreenshotEngine


class TestGuiAiExploration(unittest.TestCase):
    def test_action_decision_schema_and_safety_bounds(self):
        bounds = (100, 100, 900, 700)

        ok_click = ActionDecision.from_dict(
            {"step": 0, "action_type": "click", "x": 250, "y": 300, "target_label": "Btn"},
            expected_step=0,
            window_bounds=bounds,
        )
        self.assertEqual(ok_click.action_type, "click")
        self.assertEqual((ok_click.x, ok_click.y), (250, 300))

        ok_type = ActionDecision.from_dict(
            {"step": 1, "action_type": "type_text", "text": "Hero", "x": 200, "y": 200},
            expected_step=1,
            window_bounds=bounds,
        )
        self.assertEqual(ok_type.text, "Hero")

        ok_hotkey = ActionDecision.from_dict(
            {"step": 2, "action_type": "hotkey", "keys": ["ctrl", "z"]},
            expected_step=2,
            window_bounds=bounds,
        )
        self.assertEqual(ok_hotkey.keys, ["ctrl", "z"])

        for act in ("restart_app", "finish"):
            d = ActionDecision.from_dict({"step": 3, "action_type": act}, expected_step=3, window_bounds=bounds)
            self.assertEqual(d.action_type, act)

        with self.assertRaises(ValueError):
            ActionDecision.from_dict({"step": 1, "action_type": "wait"}, expected_step=0, window_bounds=bounds)

        with self.assertRaises(ValueError):
            ActionDecision.from_dict({"step": 0, "action_type": "nuke_desktop"}, expected_step=0, window_bounds=bounds)

        with self.assertRaises(ValueError):
            ActionDecision.from_dict(
                {"step": 0, "action_type": "click", "x": 950, "y": 300},
                expected_step=0,
                window_bounds=bounds,
            )

        with self.assertRaises(ValueError):
            ActionDecision.from_dict({"step": 0, "action_type": "type_text", "text": ""}, expected_step=0)

        with self.assertRaises(ValueError):
            ActionDecision.from_dict({"step": 0, "action_type": "type_text", "text": "x" * 501}, expected_step=0)

        with self.assertRaises(ValueError):
            ActionDecision.from_dict(
                {"step": 0, "action_type": "scroll", "x": 200, "y": 200, "clicks": 35},
                expected_step=0,
                window_bounds=bounds,
            )

        for combo in (["alt", "tab"], ["win"], ["ctrl", "alt", "delete"]):
            with self.assertRaises(ValueError):
                ActionDecision.from_dict({"step": 0, "action_type": "hotkey", "keys": combo}, expected_step=0)

    def test_agent_bridge_provider_roundtrip_recovery_timeout_and_stop(self):
        with tempfile.TemporaryDirectory(prefix="dnd_ai_bridge_") as td:
            bdir = Path(td)
            provider = AgentBridgeProvider(bdir, decision_timeout_sec=5.0, max_invalid_retries=3, poll_interval_sec=0.02)
            obs = VisualObservation(
                step=0,
                raw_screenshot_path=str(bdir / "raw.png"),
                grid_screenshot_path=str(bdir / "grid.png"),
                window_bounds=(100, 100, 800, 600),
                image_size=(700, 500),
                dhash="0000000000000000",
                window_titles=["Launcher"],
            )

            obs_file = bdir / "step_000_observation.json"
            dec_file = bdir / "step_000_decision.json"
            rej_file = bdir / "step_000_rejected_1.json"

            def _responder():
                deadline = time.monotonic() + 3.0
                while not obs_file.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                dec_file.write_text(
                    json.dumps({"step": 0, "action_type": "click", "x": 9999, "y": 9999}),
                    encoding="utf-8",
                )
                while not rej_file.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                dec_file.write_text(
                    json.dumps({"step": 0, "action_type": "click", "x": 250, "y": 250, "target_label": "Recovered"}),
                    encoding="utf-8",
                )

            t = threading.Thread(target=_responder, daemon=True)
            t.start()
            decision = provider.decide(obs)
            t.join(timeout=2.0)

            self.assertEqual(decision.action_type, "click")
            self.assertEqual((decision.x, decision.y), (250, 250))
            self.assertTrue(rej_file.exists())
            self.assertTrue((bdir / "step_000_error.json").exists())
            self.assertTrue((bdir / "step_000_ack.json").exists())
            updated_obs = json.loads(obs_file.read_text(encoding="utf-8"))
            self.assertIn("outside active app window bounds", updated_obs["validation_feedback"])

            # Timeout test
            timeout_provider = AgentBridgeProvider(bdir / "tmo", decision_timeout_sec=0.20, poll_interval_sec=0.02)
            with self.assertRaises(BridgeTimeoutError):
                timeout_provider.decide(obs)

            # STOP file interruption test
            stop_dir = bdir / "stop_case"
            stop_provider = AgentBridgeProvider(stop_dir, decision_timeout_sec=2.0, poll_interval_sec=0.02)
            (stop_dir / "STOP").write_text("halt", encoding="utf-8")
            with self.assertRaises(ExplorationInterruptedError):
                stop_provider.decide(obs)

    def test_exploration_memory_and_goal_tracker(self):
        gt = GoalTracker("Create a hero, then restart app and verify persistence")
        self.assertTrue(gt.goal.require_persistence_check)
        self.assertGreaterEqual(len(gt.goal.subgoals), 2)
        gt.mark_completed(["Create a hero"])
        self.assertEqual(gt.goal.completed_subgoals, ["Create a hero"])

        mem = ExplorationMemory()
        mem.record_screen("Launcher", dhash="aaaa", titles=["Launcher"], screenshot_path="s0.png")

        d = ActionDecision(step=0, action_type="click", x=200, y=200, target_label="SameBtn")
        from tests.gui.ai.schemas import StepEvaluation

        ev_fail = StepEvaluation(
            step=0,
            action_type="click",
            screen_before="Launcher",
            screen_after_dhash="aaaa",
            diff_ratio=0.0,
            window_titles_before=["Launcher"],
            window_titles_after=["Launcher"],
            transition_occurred=False,
            tk_errors=[],
        )
        mem.record_step(screen_key="Launcher", decision=d, evaluation=ev_fail, after_screenshot="s1.png")
        mem.record_step(screen_key="Launcher", decision=d, evaluation=ev_fail, after_screenshot="s2.png")
        self.assertIn("Stagnation detected", mem.loop_warning())

        ev_err_dlg = StepEvaluation(
            step=2,
            action_type="click",
            screen_before="Launcher",
            screen_after_dhash="bbbb",
            diff_ratio=0.35,
            window_titles_before=["Launcher"],
            window_titles_after=["Launcher", "Errore Salvataggio"],
            transition_occurred=True,
            tk_errors=[],
        )
        mem.record_step(screen_key="Launcher", decision=d, evaluation=ev_err_dlg, after_screenshot="s3.png")
        self.assertEqual(len(mem.unexpected_dialogs), 1)
        self.assertEqual(mem.unexpected_dialogs[0]["title"], "Errore Salvataggio")

    def test_result_evaluator_defects_and_annotation(self):
        with tempfile.TemporaryDirectory(prefix="dnd_ai_eval_") as td:
            td_path = Path(td)
            before = td_path / "before.png"
            after = td_path / "after.png"
            Image.new("RGB", (200, 120), (20, 24, 32)).save(before)
            img_after = Image.new("RGB", (200, 120), (20, 24, 32))
            for px in range(20, 80):
                for py in range(20, 70):
                    img_after.putpixel((px, py), (210, 170, 50))
            img_after.save(after)

            se = ScreenshotEngine(td_path / "shots")
            ev = ResultEvaluator(se)
            fake_app = SimpleNamespace(
                inspector=SimpleNamespace(get_errors=lambda: ["ValueError: callback crash"]),
                read_logs=lambda: "Traceback (most recent call last): fake log tail",
            )
            obs = VisualObservation(
                step=0,
                raw_screenshot_path=str(before),
                grid_screenshot_path=str(before),
                window_bounds=(0, 0, 200, 120),
                image_size=(200, 120),
                dhash="0000000000000000",
                window_titles=["Launcher"],
            )
            dec = ActionDecision(
                step=0,
                action_type="click",
                x=45,
                y=45,
                target_label="BuggyBtn",
                suspected_defects=[
                    {
                        "category": "visual_rendering_problem",
                        "title": "Clipped button label",
                        "expected": "Full text visible",
                        "actual": "Label truncated",
                        "rect": [10, 10, 60, 30],
                        "confidence": 0.9,
                    }
                ],
            )
            step_eval, defects, err_count = ev.evaluate(
                app=fake_app,
                obs_before=obs,
                decision=dec,
                after_raw_path=str(after),
                after_dhash="1111111111111111",
                after_titles=["Launcher"],
                action_history=[{"step": 0, "action": "ai_click", "details": "(45, 45)"}],
                prev_error_count=0,
            )
            self.assertEqual(err_count, 1)
            self.assertFalse(step_eval.transition_occurred)
            self.assertEqual(len(defects), 2)
            self.assertEqual({d.category for d in defects}, {"application_defect", "visual_rendering_problem"})
            for d in defects:
                self.assertTrue(os.path.exists(d.annotated_screenshot))

    def test_live_run_ai_exploration_callable_provider_with_restart(self):
        with tempfile.TemporaryDirectory(prefix="dnd_ai_live_") as td:
            td_path = Path(td)

            def _decide(obs: VisualObservation):
                if obs.step == 0:
                    return {
                        "step": 0,
                        "action_type": "wait",
                        "screen_name": "Launcher",
                        "duration_sec": 0.05,
                        "reasoning": "Record baseline visual check before restart.",
                        "completed_subgoals": ["Inspect Launcher"],
                        "suspected_defects": [
                            {
                                "category": "visual_rendering_problem",
                                "title": "Synthetic QA probe defect",
                                "expected": "Clean baseline",
                                "actual": "Verified defect reporting pipeline",
                                "confidence": 0.85,
                            }
                        ],
                    }
                if obs.step == 1:
                    return {
                        "step": 1,
                        "action_type": "restart_app",
                        "screen_name": "Launcher",
                        "reasoning": "Exercise restart_app persistence lifecycle.",
                        "completed_subgoals": ["restart app"],
                    }
                return {
                    "step": 2,
                    "action_type": "finish",
                    "screen_name": "Launcher (Restarted)",
                    "reasoning": "App restarted cleanly with zero Tk errors.",
                    "completed_subgoals": ["finish"],
                }

            res = run_ai_exploration(
                td_path,
                max_steps=4,
                goal_text="Inspect Launcher, restart app, and finish",
                provider=CallableDecisionProvider(_decide),
            )
            self.assertEqual(res.status, "PASSED", msg=f"Failed: {res.actual_result}\n{res.traceback_text}")
            self.assertEqual(res.tk_errors, [])
            latest_json = td_path / "results" / "ai_explore_latest.json"
            self.assertTrue(latest_json.exists())
            payload = json.loads(latest_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["steps_executed"], 3)
            self.assertEqual(payload["summary"]["defects_reported"], 1)
            self.assertTrue(payload["goal"]["finished_by_agent"])

    def test_resize_window_action_schema_and_bounds_validation(self):
        bounds = (100, 100, 920, 860)
        ok_resize = ActionDecision.from_dict(
            {"step": 0, "action_type": "resize_window", "width": 1024, "height": 768, "reasoning": "Inspect 1024x768"},
            expected_step=0,
            window_bounds=bounds,
        )
        self.assertEqual(ok_resize.action_type, "resize_window")
        self.assertEqual((ok_resize.width, ok_resize.height), (1024, 768))
        self.assertEqual(ok_resize.signature(), "resize:1024x768")

        for bad_payload in (
            {"step": 0, "action_type": "resize_window", "width": 1024},
            {"step": 0, "action_type": "resize_window", "width": 320, "height": 768},
            {"step": 0, "action_type": "resize_window", "width": 1024, "height": 200},
            {"step": 0, "action_type": "resize_window", "width": 9999, "height": 768},
            {"step": 0, "action_type": "resize_window", "width": "abc", "height": 768},
        ):
            with self.assertRaises(ValueError):
                ActionDecision.from_dict(bad_payload, expected_step=0, window_bounds=bounds)

        # Ensure click bounds remain strictly enforced
        with self.assertRaises(ValueError):
            ActionDecision.from_dict(
                {"step": 0, "action_type": "click", "x": 1200, "y": 400},
                expected_step=0,
                window_bounds=bounds,
            )

    def test_live_resize_window_execution_and_post_resize_geometry(self):
        from tests.gui.ai.executor import SafeActionExecutor
        from tests.gui.ai.perception import VisualPerceptionEngine
        from tests.gui.framework.desktop_driver import DesktopInputDriver
        from tests.gui.framework.isolation import IsolatedGuiEnvironment
        from tests.gui.framework.window_manager import AppWindowManager

        with tempfile.TemporaryDirectory(prefix="dnd_ai_resize_") as td:
            td_path = Path(td)
            drv = DesktopInputDriver(backend="win32")
            se = ScreenshotEngine(td_path / "shots", capture_mode="auto")
            with IsolatedGuiEnvironment(prefix="dnd_ai_rsz_", language="it") as env:
                win_mgr = AppWindowManager(env, td_path / "logs", se)
                perception = VisualPerceptionEngine(se, td_path / "bridge")
                executor = SafeActionExecutor(win_mgr, drv)
                app = None
                try:
                    app = win_mgr.launch_main(role="resize_unit", timeout=15.0)
                    for step_idx, (tw, th) in enumerate(((1024, 768), (1280, 720))):
                        dec = ActionDecision.from_dict(
                            {"step": step_idx, "action_type": "resize_window", "width": tw, "height": th},
                            expected_step=step_idx,
                        )
                        app, rec = executor.execute(app, dec, role="resize_unit")
                        self.assertEqual(rec.action, "ai_resize_window")
                        obs = perception.build_observation(
                            pid=app.pid,
                            step=step_idx + 1,
                            backend_name=drv.backend_name,
                            goal={},
                            memory_digest={},
                        )
                        bw = obs.window_bounds[2] - obs.window_bounds[0]
                        bh = obs.window_bounds[3] - obs.window_bounds[1]
                        self.assertLessEqual(abs(bw - tw), 24, f"Expected width~{tw}, got {bw} ({obs.window_bounds})")
                        self.assertLessEqual(abs(bh - th), 24, f"Expected height~{th}, got {bh} ({obs.window_bounds})")
                        self.assertLessEqual(abs(obs.image_size[0] - tw), 24)
                        self.assertLessEqual(abs(obs.image_size[1] - th), 24)
                finally:
                    win_mgr.close_all()


if __name__ == "__main__":
    unittest.main()
