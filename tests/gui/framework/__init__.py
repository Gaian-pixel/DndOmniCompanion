"""Core framework modules for autonomous desktop GUI testing."""

from tests.gui.framework.isolation import IsolatedGuiEnvironment, find_free_tcp_port, find_free_udp_port
from tests.gui.framework.desktop_driver import (
    DesktopInputDriver,
    HardwareBackendUnavailableError,
    HardwareProbeResult,
    probe_hardware_desktop,
)
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.inspector import AppInspector
from tests.gui.framework.window_manager import AppProcess, AppWindowManager
from tests.gui.framework.reporter import TestRunReporter, ScenarioResult
from tests.gui.framework.helpers import GuiSession

__all__ = [
    "IsolatedGuiEnvironment",
    "find_free_tcp_port",
    "find_free_udp_port",
    "DesktopInputDriver",
    "HardwareBackendUnavailableError",
    "HardwareProbeResult",
    "probe_hardware_desktop",
    "ScreenshotEngine",
    "AppInspector",
    "AppProcess",
    "AppWindowManager",
    "TestRunReporter",
    "ScenarioResult",
    "GuiSession",
]
