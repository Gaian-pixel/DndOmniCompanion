"""
Safe action execution layer translating validated ActionDecisions into real
DesktopInputDriver interactions without bypassing the UI or modifying real data.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from tests.gui.ai.schemas import ActionDecision, ExplorationInterruptedError
from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.reporter import StepActionRecord
from tests.gui.framework.window_manager import AppProcess, AppWindowManager


class SafeActionExecutor:
    """Executes validated ActionDecisions via real desktop mouse & keyboard input."""

    def __init__(
        self,
        win_mgr: AppWindowManager,
        driver: DesktopInputDriver,
        *,
        stop_file: Optional[Path] = None,
    ):
        self.win_mgr = win_mgr
        self.driver = driver
        self.stop_file = Path(stop_file) if stop_file else None

    def check_interrupted(self) -> None:
        if self.stop_file and self.stop_file.exists():
            raise ExplorationInterruptedError(f"Execution stopped via STOP file: {self.stop_file}")

    def execute(
        self,
        app: AppProcess,
        decision: ActionDecision,
        *,
        role: str = "ai_app",
    ) -> tuple[AppProcess, StepActionRecord]:
        """Execute `decision` on `app`, returning `(active_app, action_record)`."""
        self.check_interrupted()
        self.driver.bind_pid(app.pid)
        at = decision.action_type
        ts = time.strftime("%H:%M:%S")

        if at == "click":
            assert decision.x is not None and decision.y is not None
            self.driver.click(decision.x, decision.y, button=decision.button, pid=app.pid)
            detail = f"{decision.button} ({decision.x}, {decision.y}) [{decision.target_label}]"
        elif at == "double_click":
            assert decision.x is not None and decision.y is not None
            self.driver.double_click(decision.x, decision.y, pid=app.pid)
            detail = f"({decision.x}, {decision.y}) [{decision.target_label}]"
        elif at == "right_click":
            assert decision.x is not None and decision.y is not None
            self.driver.right_click(decision.x, decision.y, pid=app.pid)
            detail = f"({decision.x}, {decision.y}) [{decision.target_label}]"
        elif at == "drag":
            assert decision.x is not None and decision.y is not None
            assert decision.end_x is not None and decision.end_y is not None
            self.driver.drag(
                (decision.x, decision.y),
                (decision.end_x, decision.end_y),
                button=decision.button,
                pid=app.pid,
            )
            detail = f"{decision.button} ({decision.x},{decision.y})->({decision.end_x},{decision.end_y})"
        elif at == "scroll":
            assert decision.x is not None and decision.y is not None
            self.driver.scroll(decision.clicks, x=decision.x, y=decision.y, pid=app.pid)
            detail = f"clicks={decision.clicks} at=({decision.x},{decision.y})"
        elif at == "type_text":
            if decision.x is not None and decision.y is not None:
                self.driver.click(decision.x, decision.y, button="left", pid=app.pid)
                time.sleep(0.06)
            if decision.clear_first:
                self.driver.hotkey("ctrl", "a", pid=app.pid)
                self.driver.press_key("backspace", pid=app.pid)
            self.driver.type_text(decision.text, pid=app.pid)
            detail = f"text={decision.text!r} clear={decision.clear_first}"
        elif at == "press_key":
            self.driver.press_key(decision.key, pid=app.pid)
            detail = f"key={decision.key!r}"
        elif at == "hotkey":
            self.driver.hotkey(*decision.keys, pid=app.pid)
            detail = f"hotkey={'+'.join(decision.keys)}"
        elif at == "resize_window":
            assert decision.width is not None and decision.height is not None
            res = self.win_mgr.resize_window(app, decision.width, decision.height)
            aw, ah = res["actual_size"]
            detail = f"requested={decision.width}x{decision.height} actual={aw}x{ah} rect={tuple(res['rect'])}"
        elif at == "wait":
            time.sleep(decision.duration_sec)
            detail = f"wait={decision.duration_sec:.2f}s"
        elif at == "restart_app":
            self.win_mgr.close_app(app)
            app = self.win_mgr.launch_main(role=f"{role}_restarted", timeout=15.0)
            self.driver.bind_pid(app.pid)
            detail = f"restarted isolated app (new_pid={app.pid})"
        elif at in ("finish", "stop"):
            detail = f"{at}: {decision.reasoning[:80]}"
        else:
            raise ValueError(f"Unhandled action_type {at!r}")

        # Let UI animations & async message queues settle before next perception pass
        time.sleep(0.20)
        return app, StepActionRecord(timestamp=ts, action=f"ai_{at}", details=detail)
