"""
Structured schemas and strict validators for AI-driven GUI exploration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


MIN_RESIZE_WIDTH = 640
MAX_RESIZE_WIDTH = 3840
MIN_RESIZE_HEIGHT = 480
MAX_RESIZE_HEIGHT = 2160

VALID_ACTION_TYPES = (
    "click",
    "double_click",
    "right_click",
    "drag",
    "scroll",
    "type_text",
    "press_key",
    "hotkey",
    "resize_window",
    "wait",
    "restart_app",
    "finish",
    "stop",
)

DEFECT_CATEGORIES = (
    "application_defect",
    "incorrect_behavior",
    "visual_rendering_problem",
    "unexpected_navigation",
    "input_failure",
    "infrastructure_failure",
)

FORBIDDEN_HOTKEYS = frozenset({
    ("alt", "tab"),
    ("ctrl", "alt", "delete"),
    ("ctrl", "alt", "del"),
    ("win",),
    ("lwin",),
    ("rwin",),
})


class BridgeError(RuntimeError):
    """Base error for Agent Bridge protocol failures."""


class BridgeTimeoutError(BridgeError):
    """Raised when a VisionDecisionProvider does not respond within timeout."""


class BridgeInvalidDecisionError(BridgeError):
    """Raised when decision payloads fail schema/safety validation repeatedly."""


class ExplorationInterruptedError(RuntimeError):
    """Raised when exploration is interrupted via STOP file or KeyboardInterrupt."""


@dataclass
class ExplorationGoal:
    objective: str
    subgoals: List[str] = field(default_factory=list)
    completed_subgoals: List[str] = field(default_factory=list)
    require_persistence_check: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "objective": self.objective,
            "subgoals": list(self.subgoals),
            "completed_subgoals": list(self.completed_subgoals),
            "require_persistence_check": bool(self.require_persistence_check),
        }


@dataclass
class ActionDecision:
    step: int
    action_type: str
    screen_name: str = ""
    reasoning: str = ""
    expected_transition: str = ""
    x: Optional[int] = None
    y: Optional[int] = None
    end_x: Optional[int] = None
    end_y: Optional[int] = None
    button: str = "left"
    clicks: int = 3
    text: str = ""
    clear_first: bool = True
    key: str = ""
    keys: List[str] = field(default_factory=list)
    width: Optional[int] = None
    height: Optional[int] = None
    duration_sec: float = 0.25
    target_label: str = ""
    confidence: float = 0.8
    completed_subgoals: List[str] = field(default_factory=list)
    suspected_defects: List[Dict[str, Any]] = field(default_factory=list)

    def signature(self) -> str:
        at = self.action_type
        if at in ("click", "double_click", "right_click"):
            return f"{at}:{(self.x or 0) // 24},{(self.y or 0) // 24}:{self.target_label[:24]}"
        if at == "drag":
            return f"drag:{(self.x or 0) // 24},{(self.y or 0) // 24}->{(self.end_x or 0) // 24},{(self.end_y or 0) // 24}"
        if at == "type_text":
            return f"type:{self.text[:24]}"
        if at == "press_key":
            return f"key:{self.key.lower()}"
        if at == "hotkey":
            return f"hotkey:{'+'.join(k.lower() for k in self.keys)}"
        if at == "resize_window":
            return f"resize:{self.width or 0}x{self.height or 0}"
        return at

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "action_type": self.action_type,
            "screen_name": self.screen_name,
            "reasoning": self.reasoning,
            "expected_transition": self.expected_transition,
            "x": self.x,
            "y": self.y,
            "end_x": self.end_x,
            "end_y": self.end_y,
            "button": self.button,
            "clicks": self.clicks,
            "text": self.text,
            "clear_first": self.clear_first,
            "key": self.key,
            "keys": list(self.keys),
            "width": self.width,
            "height": self.height,
            "duration_sec": self.duration_sec,
            "target_label": self.target_label,
            "confidence": self.confidence,
            "completed_subgoals": list(self.completed_subgoals),
            "suspected_defects": list(self.suspected_defects),
        }

    @classmethod
    def from_dict(
        cls,
        data: Dict[str, Any],
        *,
        expected_step: int,
        window_bounds: Optional[Tuple[int, int, int, int]] = None,
        min_resize: Tuple[int, int] = (MIN_RESIZE_WIDTH, MIN_RESIZE_HEIGHT),
        max_resize: Tuple[int, int] = (MAX_RESIZE_WIDTH, MAX_RESIZE_HEIGHT),
    ) -> "ActionDecision":
        if not isinstance(data, dict):
            raise ValueError("Decision payload must be a JSON object")

        raw_step = data.get("step", expected_step)
        try:
            step = int(raw_step)
        except Exception as exc:
            raise ValueError(f"Invalid step value {raw_step!r}") from exc
        if step != int(expected_step):
            raise ValueError(f"Step mismatch: expected step={expected_step}, got {step}")

        action_type = str(data.get("action_type") or "").strip().lower()
        if action_type not in VALID_ACTION_TYPES:
            raise ValueError(f"Unsupported action_type {action_type!r}; valid={VALID_ACTION_TYPES}")

        def _req_int(field_name: str) -> int:
            val = data.get(field_name)
            if val is None or isinstance(val, bool):
                raise ValueError(f"Action {action_type!r} requires integer `{field_name}`")
            try:
                return int(round(float(val)))
            except Exception as exc:
                raise ValueError(f"Invalid coordinate `{field_name}`={val!r}") from exc

        def _check_bounds(px: int, py: int, label: str) -> None:
            if window_bounds and len(window_bounds) == 4:
                min_x, min_y, max_x, max_y = window_bounds
                if max_x > min_x and max_y > min_y:
                    if not (min_x <= px < max_x and min_y <= py < max_y):
                        raise ValueError(
                            f"Target `{label}` ({px}, {py}) lies outside active app window bounds {window_bounds}"
                        )

        x = data.get("x")
        y = data.get("y")
        end_x = data.get("end_x")
        end_y = data.get("end_y")
        button = str(data.get("button") or "left").strip().lower()
        if button not in ("left", "right", "middle"):
            raise ValueError(f"Unsupported mouse button {button!r}")

        if action_type in ("click", "double_click", "right_click", "scroll"):
            x = _req_int("x")
            y = _req_int("y")
            _check_bounds(x, y, "xy")
            if action_type == "right_click":
                button = "right"
        elif action_type == "drag":
            x = _req_int("x")
            y = _req_int("y")
            end_x = _req_int("end_x")
            end_y = _req_int("end_y")
            _check_bounds(x, y, "start_xy")
            _check_bounds(end_x, end_y, "end_xy")
        elif x is not None or y is not None:
            x = _req_int("x")
            y = _req_int("y")
            _check_bounds(x, y, "xy")

        text = str(data.get("text") or "")
        if action_type == "type_text":
            if not text:
                raise ValueError("Action 'type_text' requires non-empty `text`")
            if len(text) > 500:
                raise ValueError(f"Action 'type_text' text too long ({len(text)} > 500 chars)")

        key = str(data.get("key") or "").strip()
        if action_type == "press_key" and not key:
            raise ValueError("Action 'press_key' requires non-empty `key`")

        keys = [str(k).strip() for k in (data.get("keys") or []) if str(k).strip()]
        if action_type == "hotkey":
            if not keys:
                raise ValueError("Action 'hotkey' requires non-empty `keys` list")
            combo = tuple(k.lower() for k in keys)
            if combo in FORBIDDEN_HOTKEYS:
                raise ValueError(f"Forbidden OS-escaping hotkey rejected: {keys}")

        width = data.get("width")
        height = data.get("height")
        if action_type == "resize_window":
            width = _req_int("width")
            height = _req_int("height")
            min_w, min_h = int(min_resize[0]), int(min_resize[1])
            max_w, max_h = int(max_resize[0]), int(max_resize[1])
            if not (min_w <= width <= max_w):
                raise ValueError(
                    f"Resize `width`={width} out of allowed range [{min_w}, {max_w}]"
                )
            if not (min_h <= height <= max_h):
                raise ValueError(
                    f"Resize `height`={height} out of allowed range [{min_h}, {max_h}]"
                )
        else:
            width = int(round(float(width))) if width is not None else None
            height = int(round(float(height))) if height is not None else None

        try:
            clicks = int(data.get("clicks", 3))
        except Exception as exc:
            raise ValueError("Invalid scroll `clicks` integer") from exc
        if abs(clicks) > 20:
            raise ValueError(f"Excessive scroll clicks={clicks} rejected")

        try:
            duration_sec = float(data.get("duration_sec", 0.25))
        except Exception as exc:
            raise ValueError("Invalid `duration_sec`") from exc
        duration_sec = max(0.05, min(5.0, duration_sec))

        raw_defects = data.get("suspected_defects") or []
        if not isinstance(raw_defects, list):
            raise ValueError("`suspected_defects` must be a list of objects")
        clean_defects: List[Dict[str, Any]] = []
        for item in raw_defects:
            if not isinstance(item, dict):
                raise ValueError("Each item in `suspected_defects` must be an object")
            cat = str(item.get("category") or "application_defect").strip().lower()
            if cat not in DEFECT_CATEGORIES:
                cat = "application_defect"
            clean_item = dict(item)
            clean_item["category"] = cat
            clean_defects.append(clean_item)

        try:
            conf = max(0.0, min(1.0, float(data.get("confidence", 0.8))))
        except Exception:
            conf = 0.8

        return cls(
            step=step,
            action_type=action_type,
            screen_name=str(data.get("screen_name") or ""),
            reasoning=str(data.get("reasoning") or ""),
            expected_transition=str(data.get("expected_transition") or ""),
            x=int(x) if x is not None else None,
            y=int(y) if y is not None else None,
            end_x=int(end_x) if end_x is not None else None,
            end_y=int(end_y) if end_y is not None else None,
            button=button,
            clicks=clicks,
            text=text,
            clear_first=bool(data.get("clear_first", True)),
            key=key,
            keys=keys,
            width=int(width) if width is not None else None,
            height=int(height) if height is not None else None,
            duration_sec=duration_sec,
            target_label=str(data.get("target_label") or ""),
            confidence=conf,
            completed_subgoals=[str(s) for s in (data.get("completed_subgoals") or []) if str(s).strip()],
            suspected_defects=clean_defects,
        )


@dataclass
class VisualObservation:
    step: int
    raw_screenshot_path: str
    grid_screenshot_path: str
    window_bounds: Tuple[int, int, int, int]
    image_size: Tuple[int, int]
    dhash: str
    window_titles: List[str]
    goal: Optional[Dict[str, Any]] = None
    memory_digest: Dict[str, Any] = field(default_factory=dict)
    previous_evaluation: Optional[Dict[str, Any]] = None
    validation_feedback: str = ""
    backend_name: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "raw_screenshot_path": self.raw_screenshot_path,
            "grid_screenshot_path": self.grid_screenshot_path,
            "window_bounds": list(self.window_bounds),
            "image_size": list(self.image_size),
            "dhash": self.dhash,
            "window_titles": list(self.window_titles),
            "backend_name": self.backend_name,
            "goal": self.goal,
            "memory_digest": self.memory_digest,
            "previous_evaluation": self.previous_evaluation,
            "validation_feedback": self.validation_feedback,
            "expected_decision_schema": {
                "step": self.step,
                "action_type": " | ".join(VALID_ACTION_TYPES),
                "screen_name": "Visual name of current screen",
                "target_label": "Visible control label clicked/typed",
                "x": "Absolute screen X inside window_bounds (matches grid top ruler)",
                "y": "Absolute screen Y inside window_bounds (matches grid left ruler)",
                "text": "Required for type_text (<=500 chars)",
                "key": "Required for press_key (e.g. escape, return, tab)",
                "keys": "Required for hotkey (e.g. ['ctrl', 'z'])",
                "width": f"Required integer for resize_window ({MIN_RESIZE_WIDTH}..{MAX_RESIZE_WIDTH})",
                "height": f"Required integer for resize_window ({MIN_RESIZE_HEIGHT}..{MAX_RESIZE_HEIGHT})",
                "expected_transition": "What should change visually after action",
                "reasoning": "Why this action advances the goal or tests coverage",
                "completed_subgoals": ["Optional list of verified subgoals completed"],
                "suspected_defects": [
                    {
                        "category": " | ".join(DEFECT_CATEGORIES),
                        "title": "Short defect summary",
                        "expected": "Expected behavior/layout",
                        "actual": "Observed defect",
                        "confidence": 0.9,
                    }
                ],
                "confidence": 0.9,
            },
        }


@dataclass
class StepEvaluation:
    step: int
    action_type: str
    screen_before: str
    screen_after_dhash: str
    diff_ratio: float
    window_titles_before: List[str]
    window_titles_after: List[str]
    transition_occurred: bool
    tk_errors: List[str]
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "action_type": self.action_type,
            "screen_before": self.screen_before,
            "screen_after_dhash": self.screen_after_dhash,
            "diff_ratio": round(self.diff_ratio, 4),
            "window_titles_before": list(self.window_titles_before),
            "window_titles_after": list(self.window_titles_after),
            "transition_occurred": self.transition_occurred,
            "tk_errors": list(self.tk_errors),
            "notes": self.notes,
        }


@dataclass
class DefectRecord:
    defect_id: str
    step: int
    category: str
    title: str
    expected_behavior: str
    actual_behavior: str
    actions_performed: List[Dict[str, Any]]
    before_screenshot: str
    after_screenshot: str
    annotated_screenshot: str
    log_excerpt: str
    reproduction_steps: List[str]
    confidence: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "defect_id": self.defect_id,
            "step": self.step,
            "category": self.category,
            "title": self.title,
            "expected_behavior": self.expected_behavior,
            "actual_behavior": self.actual_behavior,
            "actions_performed": list(self.actions_performed),
            "before_screenshot": self.before_screenshot,
            "after_screenshot": self.after_screenshot,
            "annotated_screenshot": self.annotated_screenshot,
            "log_excerpt": self.log_excerpt,
            "reproduction_steps": list(self.reproduction_steps),
            "confidence": round(float(self.confidence), 3),
        }
