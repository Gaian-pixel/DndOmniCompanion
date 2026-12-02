"""
AI-Driven Autonomous GUI Testing Package (Developer Testing Harness Only).

Strictly isolated inside `tests/gui/ai/`. Production application modules
remain 100% Zero-AI.
"""

from tests.gui.ai.ai_explorer import AIDrivenExplorer, run_ai_exploration
from tests.gui.ai.ai_reporter import AIExplorationReporter
from tests.gui.ai.evaluator import ResultEvaluator
from tests.gui.ai.executor import SafeActionExecutor
from tests.gui.ai.goal_tracker import GoalTracker
from tests.gui.ai.memory import ExplorationMemory
from tests.gui.ai.perception import VisualPerceptionEngine, render_coordinate_grid
from tests.gui.ai.providers import AgentBridgeProvider, CallableDecisionProvider, VisionDecisionProvider, get_vision_provider
from tests.gui.ai.schemas import (
    DEFECT_CATEGORIES,
    FORBIDDEN_HOTKEYS,
    VALID_ACTION_TYPES,
    ActionDecision,
    BridgeError,
    BridgeInvalidDecisionError,
    BridgeTimeoutError,
    DefectRecord,
    ExplorationGoal,
    ExplorationInterruptedError,
    StepEvaluation,
    VisualObservation,
)

__all__ = [
    "DEFECT_CATEGORIES",
    "FORBIDDEN_HOTKEYS",
    "VALID_ACTION_TYPES",
    "AIDrivenExplorer",
    "AIExplorationReporter",
    "ActionDecision",
    "AgentBridgeProvider",
    "BridgeError",
    "BridgeInvalidDecisionError",
    "BridgeTimeoutError",
    "CallableDecisionProvider",
    "DefectRecord",
    "ExplorationGoal",
    "ExplorationInterruptedError",
    "ExplorationMemory",
    "GoalTracker",
    "ResultEvaluator",
    "SafeActionExecutor",
    "StepEvaluation",
    "VisionDecisionProvider",
    "VisualObservation",
    "VisualPerceptionEngine",
    "get_vision_provider",
    "render_coordinate_grid",
    "run_ai_exploration",
]
