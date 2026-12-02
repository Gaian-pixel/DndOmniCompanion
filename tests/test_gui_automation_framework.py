"""
Fast integration & framework self-test suite for `tests/gui/`.

Runs well within the 25s quality-gate budget while verifying:
- IsolatedGuiEnvironment temp directory & dynamic port isolation (zero data pollution)
- ScreenshotEngine image diffing, perceptual hashing & failure annotation
- TestRunReporter JSON/Markdown output & coverage summary
- Real end-to-end PoC execution (`main.py` -> Character Hub -> keyboard typing)
"""

from __future__ import annotations

import ctypes
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch
from PIL import Image

from tests.gui import runner as gui_runner
from tests.gui.fixtures.seed_data import make_seed_campaign, make_seed_characters, make_seed_map
from tests.gui.framework.desktop_driver import (
    DesktopInputDriver,
    HardwareBackendUnavailableError,
    HardwareProbeResult,
    _WIN32_INPUT,
    probe_hardware_desktop,
)
from tests.gui.framework.isolation import IsolatedGuiEnvironment
from tests.gui.framework.reporter import ScenarioResult, TestRunReporter
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.scenarios.poc_launcher_flow import run_poc


class TestGuiAutomationFramework(unittest.TestCase):
    def test_isolated_environment_seeding_and_cleanup(self):
        with IsolatedGuiEnvironment(prefix="dnd_unit_iso_", language="it") as env:
            self.assertGreater(env.tcp_port, 1024)
            self.assertGreater(env.udp_port, 1024)
            self.assertNotEqual(env.tcp_port, env.udp_port)
            chars = make_seed_characters()
            env.seed_characters(chars)
            env.seed_campaign("unit_camp", make_seed_campaign("Unit"), {"m.json": make_seed_map()})

            self.assertTrue(env.characters_path.exists())
            saved_chars = json.loads(env.characters_path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved_chars), 2)
            self.assertTrue((env.campaigns_dir / "unit_camp" / "campaign.json").exists())
            self.assertTrue((env.campaigns_dir / "unit_camp" / "maps" / "m.json").exists())

            sub_env = env.build_subprocess_env(diag_port=12345)
            self.assertEqual(sub_env["DND_MOCK_AUDIO"], "1")
            self.assertEqual(sub_env["DND_CHARACTERS_PATH"], str(env.characters_path))
            self.assertIn(str(env.bootstrap_dir), sub_env["PYTHONPATH"])
            root_path = env.root_dir
        self.assertFalse(root_path.exists())

    def test_screenshot_engine_metrics_and_annotation(self):
        with tempfile.TemporaryDirectory(prefix="dnd_unit_shot_") as td:
            td_path = Path(td)
            p1 = td_path / "a.png"
            p2 = td_path / "b.png"
            img1 = Image.new("RGB", (120, 80), (15, 20, 30))
            img2 = img1.copy()
            for x in range(10, 50):
                for y in range(10, 40):
                    img2.putpixel((x, y), (220, 180, 60))
            img1.save(p1)
            img2.save(p2)

            self.assertGreater(ScreenshotEngine.image_diff_ratio(p1, p2), 0.05)
            self.assertGreater(ScreenshotEngine.non_black_ratio(p2), 0.5)
            h1 = ScreenshotEngine.perceptual_hash(p1)
            h2 = ScreenshotEngine.perceptual_hash(p2)
            self.assertNotEqual(h1, h2)
            self.assertTrue(ScreenshotEngine.contains_dominant_color(p2, (220, 180, 60), tolerance=15)["matched"])

            ann = ScreenshotEngine.annotate_image_file(p2, "Sample highlight", highlight_rect=(10, 10, 40, 30))
            self.assertTrue(ann.exists())

    def test_reporter_outputs_json_and_markdown(self):
        with tempfile.TemporaryDirectory(prefix="dnd_unit_rep_") as td:
            rep = TestRunReporter(Path(td), run_name="unit_check")
            rep.add_result(
                ScenarioResult(
                    name="Synthetic Check",
                    status="PASSED",
                    duration_sec=1.25,
                    initial_state="Boot",
                    expected_result="Pass",
                    actual_result="Passed cleanly",
                    covered_areas=["Startup & Launcher Navigation"],
                )
            )
            paths = rep.write_reports()
            self.assertTrue(paths["json"].exists())
            self.assertTrue(paths["md"].exists())
            self.assertTrue((Path(td) / "latest_report.md").exists())
            summary = rep.summarize()
            self.assertEqual(summary["total"], 1)
            self.assertEqual(summary["passed"], 1)
            self.assertEqual(summary["failed"], 0)

    def test_real_gui_poc_end_to_end(self):
        with tempfile.TemporaryDirectory(prefix="dnd_unit_poc_") as td:
            res = run_poc(Path(td))
            self.assertEqual(res.status, "PASSED", msg=f"PoC failed: {res.actual_result}\n{res.traceback_text}")
            self.assertEqual(res.tk_errors, [])
            self.assertGreaterEqual(len(res.screenshots), 2)
            for shot in res.screenshots:
                self.assertTrue(os.path.exists(shot))

    def test_win32_input_struct_size_and_hardware_probe(self):
        expected_size = 40 if sys.maxsize > 2**32 else 28
        self.assertEqual(ctypes.sizeof(_WIN32_INPUT), expected_size)

        probe = probe_hardware_desktop()
        self.assertIsInstance(probe, HardwareProbeResult)
        self.assertTrue(probe.pyautogui_installed)
        self.assertIn("dpi=", probe.format_diagnostic())

        fake_fail = HardwareProbeResult(
            available=False,
            pyautogui_installed=True,
            window_station="WinSta0",
            thread_desktop="exebox-test",
            input_desktop="",
            reasons=["SetCursorPos failed (WinError 5)"],
        )
        with patch("tests.gui.framework.desktop_driver.probe_hardware_desktop", return_value=fake_fail):
            with self.assertRaises(HardwareBackendUnavailableError):
                DesktopInputDriver(backend="pyautogui")
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc = gui_runner.main(["--require-pyautogui", "--poc"])
            self.assertEqual(rc, 2)
            self.assertIn("WinError 5", err_buf.getvalue())

    def test_pyautogui_guards_and_unicode_routing(self):
        fake_ok = HardwareProbeResult(
            available=True,
            pyautogui_installed=True,
            window_station="WinSta0",
            thread_desktop="Default",
            input_desktop="Default",
            cursor_movable=True,
            send_input_ok=True,
            screen_grab_ok=True,
            dpi=96,
            screen_size=(1920, 1080),
        )
        with patch("tests.gui.framework.desktop_driver.probe_hardware_desktop", return_value=fake_ok), \
             patch("pyautogui.position", return_value=type("Pt", (), {"x": 100, "y": 100})()):
            drv = DesktopInputDriver(backend="pyautogui")
        self.assertEqual(drv.backend_name, "pyautogui")
        self.assertTrue(drv._use_pyautogui)

        with patch.object(DesktopInputDriver, "_verify_cursor_at", side_effect=RuntimeError("Hardware cursor verification failed")), \
             patch("pyautogui.moveTo"):
            with self.assertRaises(RuntimeError):
                drv.move_to(300, 300)

        with patch("tests.gui.framework.desktop_driver.ensure_pid_foreground", side_effect=RuntimeError("did not acquire foreground focus")):
            with self.assertRaises(RuntimeError):
                drv.press_key("escape", pid=9999)

        sent_vk = []
        sent_unicode = []
        with patch.object(drv, "_ensure_fg"), \
             patch("pyautogui.write", side_effect=lambda ch, interval=0: sent_vk.append(ch)), \
             patch.object(drv, "_send_unicode_char", side_effect=lambda ch: sent_unicode.append(ch)):
            drv.type_text("Ab1 À:@!", interval=0.0, pid=1234)
        self.assertEqual("".join(sent_vk), "Ab1 ")
        self.assertEqual("".join(sent_unicode), "À:@!")


if __name__ == "__main__":
    unittest.main()
