"""
Provider-independent visual decision interface and Agent Bridge implementation.

`AgentBridgeProvider` connects the running interactive GUI test loop to an
external multimodal agent (Antigravity) over a shared filesystem directory with
no external AI API keys or paid SDK dependencies.
"""

from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from tests.gui.ai.schemas import (
    ActionDecision,
    BridgeInvalidDecisionError,
    BridgeTimeoutError,
    ExplorationInterruptedError,
    VisualObservation,
)


ValidatorFn = Callable[[Dict[str, Any], VisualObservation], ActionDecision]


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class VisionDecisionProvider(ABC):
    """Provider-independent interface accepting VisualObservation and returning ActionDecision."""

    provider_name: str = "abstract"
    requires_api_key: bool = False
    cost_note: str = ""

    @abstractmethod
    def decide(
        self,
        observation: VisualObservation,
        validator: Optional[ValidatorFn] = None,
    ) -> ActionDecision:
        """Analyze `observation` (primarily screenshots) and return a validated ActionDecision."""


class AgentBridgeProvider(VisionDecisionProvider):
    """
    File-based IPC bridge allowing an external multimodal agent (Antigravity)
    to visually inspect screenshots and write structured JSON interaction decisions.
    """

    provider_name = "agent-bridge"
    requires_api_key = False
    cost_note = (
        "Requires no external AI API key; execution uses the host agent's own "
        "conversation/runtime quota limits."
    )

    def __init__(
        self,
        bridge_dir: Path,
        *,
        decision_timeout_sec: float = 90.0,
        max_invalid_retries: int = 3,
        poll_interval_sec: float = 0.10,
        stop_file: Optional[Path] = None,
    ):
        self.bridge_dir = Path(bridge_dir).resolve()
        self.bridge_dir.mkdir(parents=True, exist_ok=True)
        self.decision_timeout_sec = float(decision_timeout_sec)
        self.max_invalid_retries = max(1, int(max_invalid_retries))
        self.poll_interval_sec = max(0.02, float(poll_interval_sec))
        self.stop_file = Path(stop_file).resolve() if stop_file else (self.bridge_dir / "STOP")
        self._write_manifest()

    def _write_manifest(self) -> None:
        manifest = {
            "provider": self.provider_name,
            "bridge_dir": str(self.bridge_dir),
            "stop_file": str(self.stop_file),
            "started_at": datetime.now().isoformat(timespec="seconds"),
            "protocol_version": 1,
        }
        _atomic_write_json(self.bridge_dir / "bridge_manifest.json", manifest)

    def check_interrupted(self) -> None:
        if self.stop_file.exists():
            raise ExplorationInterruptedError(f"Exploration stopped via STOP file: {self.stop_file}")

    def _read_decision_with_retry(self, decision_path: Path) -> Dict[str, Any]:
        last_exc: Optional[Exception] = None
        for _ in range(3):
            try:
                raw = decision_path.read_text(encoding="utf-8")
                if not raw.strip():
                    raise ValueError("Decision JSON file is empty")
                parsed = json.loads(raw)
                if not isinstance(parsed, dict):
                    raise ValueError("Decision JSON root must be an object")
                return parsed
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                last_exc = exc
                time.sleep(0.04)
        raise ValueError(f"Malformed or unreadable decision file {decision_path.name}: {last_exc}")

    def decide(
        self,
        observation: VisualObservation,
        validator: Optional[ValidatorFn] = None,
    ) -> ActionDecision:
        step = int(observation.step)
        obs_path = self.bridge_dir / f"step_{step:03d}_observation.json"
        decision_path = self.bridge_dir / f"step_{step:03d}_decision.json"
        ack_path = self.bridge_dir / f"step_{step:03d}_ack.json"
        err_path = self.bridge_dir / f"step_{step:03d}_error.json"

        def _default_validate(payload: Dict[str, Any], obs: VisualObservation) -> ActionDecision:
            return ActionDecision.from_dict(payload, expected_step=obs.step, window_bounds=obs.window_bounds)

        validate_fn = validator or _default_validate

        _atomic_write_json(obs_path, observation.to_dict())
        print(
            f"[AGENT-BRIDGE] READY step={step} dir={self.bridge_dir} "
            f"obs={obs_path.name} grid={Path(observation.grid_screenshot_path).name}",
            flush=True,
        )

        invalid_attempts = 0
        deadline = time.monotonic() + self.decision_timeout_sec
        try:
            while True:
                self.check_interrupted()
                if time.monotonic() > deadline:
                    raise BridgeTimeoutError(
                        f"Timed out after {self.decision_timeout_sec:.1f}s waiting for `{decision_path.name}` in {self.bridge_dir}"
                    )

                if decision_path.exists():
                    try:
                        payload = self._read_decision_with_retry(decision_path)
                        decision = validate_fn(payload, observation)
                        _atomic_write_json(
                            ack_path,
                            {
                                "step": step,
                                "status": "accepted",
                                "action_type": decision.action_type,
                                "accepted_at": datetime.now().isoformat(timespec="seconds"),
                            },
                        )
                        return decision
                    except Exception as exc:
                        invalid_attempts += 1
                        rej_path = self.bridge_dir / f"step_{step:03d}_rejected_{invalid_attempts}.json"
                        try:
                            os.replace(decision_path, rej_path)
                        except OSError:
                            try:
                                decision_path.unlink(missing_ok=True)
                            except OSError:
                                pass
                        msg = str(exc)
                        _atomic_write_json(
                            err_path,
                            {
                                "step": step,
                                "attempt": invalid_attempts,
                                "error": msg,
                                "rejected_file": rej_path.name,
                            },
                        )
                        if invalid_attempts >= self.max_invalid_retries:
                            raise BridgeInvalidDecisionError(
                                f"Decision validation failed {invalid_attempts} times at step {step}: {msg}"
                            ) from exc
                        observation.validation_feedback = (
                            f"Previous decision rejected (attempt {invalid_attempts}/{self.max_invalid_retries}): {msg}. "
                            f"Please write a corrected `{decision_path.name}`."
                        )
                        _atomic_write_json(obs_path, observation.to_dict())
                        print(
                            f"[AGENT-BRIDGE] INVALID step={step} attempt={invalid_attempts} reason={msg}",
                            flush=True,
                        )
                time.sleep(self.poll_interval_sec)
        except KeyboardInterrupt as exc:
            raise ExplorationInterruptedError("Interrupted by KeyboardInterrupt while waiting for bridge decision") from exc


class CallableDecisionProvider(VisionDecisionProvider):
    """Test-oriented decision provider delegating to an in-process callback."""

    provider_name = "callable"
    requires_api_key = False
    cost_note = "In-memory test callback provider."

    def __init__(self, fn: Callable[[VisualObservation], Dict[str, Any] | ActionDecision]):
        self._fn = fn

    def decide(
        self,
        observation: VisualObservation,
        validator: Optional[ValidatorFn] = None,
    ) -> ActionDecision:
        raw = self._fn(observation)
        if isinstance(raw, ActionDecision):
            payload = raw.to_dict()
        elif isinstance(raw, dict):
            payload = dict(raw)
        else:
            raise ValueError(f"CallableDecisionProvider callback returned unsupported type {type(raw).__name__}")
        if validator is not None:
            return validator(payload, observation)
        return ActionDecision.from_dict(payload, expected_step=observation.step, window_bounds=observation.window_bounds)


def get_vision_provider(provider_name: str = "agent-bridge", **kwargs: Any) -> VisionDecisionProvider:
    """Factory returning a registered VisionDecisionProvider (extensible for future VLM providers)."""
    key = str(provider_name or "agent-bridge").strip().lower()
    if key == "agent-bridge":
        return AgentBridgeProvider(
            bridge_dir=Path(kwargs["bridge_dir"]),
            decision_timeout_sec=float(kwargs.get("decision_timeout_sec", 90.0)),
            max_invalid_retries=int(kwargs.get("max_invalid_retries", 3)),
            stop_file=kwargs.get("stop_file"),
        )
    if key == "callable":
        return CallableDecisionProvider(kwargs["fn"])
    raise ValueError(
        f"Unsupported vision provider {provider_name!r}. Currently registered: ['agent-bridge', 'callable']. "
        "External HTTP/API providers can register cleanly by subclassing VisionDecisionProvider."
    )
