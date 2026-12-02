"""
Central CLI runner for D&D OmniCompanion autonomous desktop GUI testing.

Usage examples:
  python -X utf8 -m tests.gui.runner --poc
  python -X utf8 -m tests.gui.runner --scenario startup_nav
  python -X utf8 -m tests.gui.runner --all
  python -X utf8 -m tests.gui.runner --explore --steps 20
  python -X utf8 -m tests.gui.runner --require-pyautogui --verify-hardware
  python -X utf8 -m tests.gui.runner --bridge-poc --bridge-dir tests/gui/reports/bridge/live_poc
  python -X utf8 -m tests.gui.runner --ai-explore --steps 8 --goal "Explore Character Creation Wizard"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.gui.framework.desktop_driver import DesktopInputDriver, HardwareBackendUnavailableError
from tests.gui.framework.reporter import ScenarioResult, TestRunReporter
from tests.gui.scenarios.poc_launcher_flow import run_poc


REPORTS_DIR = Path(__file__).resolve().parent / "reports"


def get_scenario_registry() -> Dict[str, Callable[[Path, DesktopInputDriver | None], ScenarioResult]]:
    reg: Dict[str, Callable[[Path, DesktopInputDriver | None], ScenarioResult]] = {
        "poc": run_poc,
    }
    optional_imports = [
        ("verify_hardware", "tests.gui.scenarios.verify_pyautogui_hardware", "run_scenario"),
        ("bridge_poc", "tests.gui.scenarios.bridge_poc_flow", "run_bridge_poc"),
        ("startup_nav", "tests.gui.scenarios.scenario_a_startup_nav", "run_scenario"),
        ("characters", "tests.gui.scenarios.scenario_b_characters", "run_scenario"),
        ("campaigns", "tests.gui.scenarios.scenario_c_campaigns", "run_scenario"),
        ("vtt_map", "tests.gui.scenarios.scenario_d_vtt_map", "run_scenario"),
        ("combat", "tests.gui.scenarios.scenario_e_combat_mechanics", "run_scenario"),
        ("multiplayer_edge", "tests.gui.scenarios.scenario_f_multiplayer_edge", "run_scenario"),
        ("reg_def001_hub_title", "tests.gui.scenarios.reg_def001_hub_title", "run_scenario"),
        ("reg_def002_hub_preview", "tests.gui.scenarios.reg_def002_hub_preview", "run_scenario"),
        ("reg_def003_wizard_stepper", "tests.gui.scenarios.reg_def003_wizard_stepper", "run_scenario"),
        ("reg_def004_wizard_traits", "tests.gui.scenarios.reg_def004_wizard_traits", "run_scenario"),
    ]
    for key, mod_name, fn_name in optional_imports:
        try:
            mod = __import__(mod_name, fromlist=[fn_name])
            reg[key] = getattr(mod, fn_name)
        except ImportError:
            pass
    return reg


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="D&D OmniCompanion Autonomous GUI Test Runner")
    parser.add_argument("--poc", action="store_true", help="Run Phase 1 Proof of Concept scenario")
    parser.add_argument("--scenario", action="append", default=[], help="Run named scenario(s)")
    parser.add_argument("--all", action="store_true", help="Run all registered functional/E2E scenarios")
    parser.add_argument("--regressions", action="store_true", help="Run visual defect regression scenarios (DEF-001..DEF-004)")
    parser.add_argument("--explore", action="store_true", help="Run deterministic screenshot-driven exploration")
    parser.add_argument("--ai-explore", action="store_true", help="Run AI-driven visual exploration via VisionDecisionProvider")
    parser.add_argument("--bridge-poc", action="store_true", help="Run minimal Agent Bridge visual roundtrip PoC")
    parser.add_argument("--steps", type=int, default=15, help="Max exploration steps for --explore / --ai-explore")
    parser.add_argument("--goal", type=str, default="", help="Natural-language testing objective for --ai-explore")
    parser.add_argument("--ai-provider", choices=["agent-bridge"], default="agent-bridge", help="Vision decision provider")
    parser.add_argument("--bridge-dir", type=str, default="", help="Shared filesystem directory for Agent Bridge IPC")
    parser.add_argument("--decision-timeout", type=float, default=90.0, help="Seconds to wait per AI step decision")
    parser.add_argument("--stop-file", type=str, default="", help="Optional path to STOP file for immediate halt")
    parser.add_argument(
        "--backend",
        choices=["auto", "pyautogui", "win32"],
        default="auto",
        help="Desktop input backend selection (auto, pyautogui, or win32)",
    )
    parser.add_argument(
        "--require-pyautogui",
        action="store_true",
        help="Fail immediately with diagnostics if real PyAutoGUI hardware input/capture is unavailable",
    )
    parser.add_argument(
        "--verify-hardware",
        action="store_true",
        help="Run the interactive PyAutoGUI hardware verification scenario (implies --require-pyautogui)",
    )
    args = parser.parse_args(argv)

    registry = get_scenario_registry()
    selected: List[str] = []
    if args.verify_hardware:
        selected.append("verify_hardware")
    if args.bridge_poc:
        selected.append("bridge_poc")
    if args.poc:
        selected.append("poc")
    for s in args.scenario:
        if s not in registry:
            print(f"Unknown scenario {s!r}. Available: {sorted(registry.keys())}")
            return 2
        selected.append(s)
    if args.all:
        selected = [
            k
            for k in registry.keys()
            if k not in ("poc", "verify_hardware", "bridge_poc") and not k.startswith("reg_")
        ]
        if not selected:
            selected = ["poc"]
    if args.regressions:
        selected.extend(k for k in registry.keys() if k.startswith("reg_") and k not in selected)
    if not selected and not args.explore and not args.ai_explore:
        selected = ["poc"]

    backend_mode = "pyautogui" if (args.require_pyautogui or args.verify_hardware) else args.backend
    try:
        driver = DesktopInputDriver(backend=backend_mode)
    except HardwareBackendUnavailableError as exc:
        print(f"[GUI-RUNNER] ERROR: PyAutoGUI hardware backend unavailable:\n{exc}", file=sys.stderr)
        return 2

    run_label = "gui_suite"
    if args.ai_explore and not selected:
        run_label = "ai_explore"
    elif args.explore and not selected:
        run_label = "explore"
    elif args.regressions and not args.all and not args.scenario:
        run_label = "regressions"
    elif args.bridge_poc and not selected[1:]:
        run_label = "bridge_poc"

    reporter = TestRunReporter(REPORTS_DIR / "results", run_name=run_label)
    bridge_path = Path(args.bridge_dir) if args.bridge_dir else None
    stop_path = Path(args.stop_file) if args.stop_file else None

    print(f"[GUI-RUNNER] Input backend: {driver.backend_name}")
    for sc_name in selected:
        print(f"[GUI-RUNNER] Running scenario `{sc_name}`...")
        if sc_name == "bridge_poc":
            from tests.gui.scenarios.bridge_poc_flow import run_bridge_poc
            res = run_bridge_poc(
                REPORTS_DIR,
                driver,
                bridge_dir=bridge_path,
                decision_timeout_sec=float(args.decision_timeout),
                stop_file=stop_path,
            )
        else:
            res = registry[sc_name](REPORTS_DIR, driver)
        reporter.add_result(res)
        print(f"[GUI-RUNNER]   -> {res.status} ({res.duration_sec:.2f}s): {res.actual_result}")

    if args.explore:
        from tests.gui.framework.explorer import run_autonomous_exploration
        print(f"[GUI-RUNNER] Running autonomous exploration ({args.steps} steps)...")
        exp_res = run_autonomous_exploration(REPORTS_DIR, max_steps=int(args.steps), driver=driver)
        reporter.add_result(exp_res)
        print(f"[GUI-RUNNER]   -> {exp_res.status} ({exp_res.duration_sec:.2f}s): {exp_res.actual_result}")

    if args.ai_explore:
        from tests.gui.ai.ai_explorer import run_ai_exploration
        print(f"[GUI-RUNNER] Running AI-driven visual exploration ({args.steps} steps, provider={args.ai_provider})...")
        ai_res = run_ai_exploration(
            REPORTS_DIR,
            max_steps=int(args.steps),
            driver=driver,
            goal_text=args.goal,
            provider_name=args.ai_provider,
            bridge_dir=bridge_path,
            decision_timeout_sec=float(args.decision_timeout),
            stop_file=stop_path,
        )
        reporter.add_result(ai_res)
        print(f"[GUI-RUNNER]   -> {ai_res.status} ({ai_res.duration_sec:.2f}s): {ai_res.actual_result}")

    paths = reporter.write_reports()
    summary = reporter.summarize()
    print(
        f"[GUI-RUNNER] SUMMARY total={summary['total']} passed={summary['passed']} "
        f"failed={summary['failed']} skipped={summary['skipped']} duration={summary['duration_sec']}s"
    )
    print(f"[GUI-RUNNER] Report: {paths['md']}")
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
