# AI-Driven Autonomous GUI Testing (`tests/gui/ai/`)

> Developer-only visual QA system built strictly inside `tests/gui/`. Zero AI/LLM/RAG code or dependencies touch the production application (`main.py`, `client/`, `server/`, `common/`, `components/`).

## 1. Architecture Overview

| Module | Responsibility |
|---|---|
| `schemas.py` | Strict `ActionDecision`, `VisualObservation`, `StepEvaluation`, `DefectRecord`, and `ExplorationGoal` dataclasses with schema validation, window-bounds clamping, and OS-hotkey safety guards (`FORBIDDEN_HOTKEYS`). |
| `perception.py` | Captures raw + ruler-grid composited screenshots (`step_NNN_obs_raw.png`, `step_NNN_obs_grid.png`), active window titles, bounds, and 64-bit `dHash`. |
| `providers.py` | `VisionDecisionProvider` abstraction + `AgentBridgeProvider` (shared-folder JSON/PNG IPC for Antigravity) + `CallableDecisionProvider` (in-memory tests). Requires **no external AI API keys**; host-agent runtime/quota limits still apply when Antigravity inspects screenshots. |
| `executor.py` | Translates validated `ActionDecision`s into real OS inputs via `DesktopInputDriver` (PyAutoGUI on interactive Windows desktop, Win32 fallback in isolated sessions) and supports safe `restart_app` persistence checks. |
| `memory.py` | `ExplorationMemory` tracks visited screens, tested controls, navigation paths, unexpected error dialogs, and loop/stagnation warnings. |
| `goal_tracker.py` | `GoalTracker` parses natural-language testing objectives into subgoals and tracks persistence check triggers. |
| `evaluator.py` | Evaluates before/after screenshots (`image_diff_ratio`, `dHash`, title changes) and post-action read-only `AppInspector.get_errors()` / log tails; builds 6-category `DefectRecord` dossiers with annotated PNGs. |
| `ai_reporter.py` | Generates standalone Markdown & JSON dossiers (`tests/gui/reports/results/ai_explore_latest.{md,json}`). |
| `ai_explorer.py` | Closed-loop orchestrator (`AIDrivenExplorer` / `run_ai_exploration`) running inside `IsolatedGuiEnvironment`. |

## 2. CLI Commands

Run with `C:\Users\gaian\AppData\Local\Python\pythoncore-3.14-64\python.exe -X utf8`:

```powershell
# 1. Verify real physical PyAutoGUI hardware input & screen capture on unlocked Windows desktop
python -X utf8 -m tests.gui.runner --require-pyautogui --verify-hardware

# 2. Validate Agent Bridge visual roundtrip PoC
python -X utf8 -m tests.gui.runner --bridge-poc --bridge-dir tests/gui/reports/bridge/live_poc --decision-timeout 90

# 3. AI-driven visual exploration (auto/sandbox or interactive --require-pyautogui)
python -X utf8 -m tests.gui.runner --ai-explore --steps 12 --goal "Explore Launcher, Character Hub, Wizard, and Campaign Editor; report visual rendering defects."

# Interactive desktop hardware mode:
python -X utf8 -m tests.gui.runner --require-pyautogui --ai-explore --steps 12 --goal "Explore UI on unlocked desktop"
```

## 3. Agent Bridge Protocol (`AgentBridgeProvider`)

For each step `N`:
1. Runner writes `step_NNN_obs_raw.png`, `step_NNN_obs_grid.png` (with absolute screen pixel ruler matching `window_bounds`), and `step_NNN_observation.json`.
2. External vision agent inspects `step_NNN_obs_grid.png`, chooses an action inside `window_bounds`, and writes `step_NNN_decision.json` matching `expected_decision_schema`.
3. Invalid decisions are moved to `step_NNN_rejected_<attempt>.json`, `step_NNN_error.json` + `validation_feedback` are written, and the agent can retry up to `max_invalid_retries` (default 3) before `BridgeInvalidDecisionError`.
4. Valid decisions produce `step_NNN_ack.json` and execute cleanly through `SafeActionExecutor`.
5. Creating `STOP` inside `--bridge-dir` (or the `--stop-file` path) cleanly halts exploration with `ExplorationInterruptedError` and writes an `INTERRUPTED` dossier.
6. Deterministic `--all` and `--explore` remain completely independent and unaffected.
