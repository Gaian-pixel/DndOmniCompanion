"""
Application process & window lifecycle management for isolated desktop GUI testing.
"""

from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from tests.gui.framework.desktop_driver import get_pid_windows, is_windows
from tests.gui.framework.inspector import AppInspector
from tests.gui.framework.isolation import IsolatedGuiEnvironment, REPO_ROOT, find_free_tcp_port
from tests.gui.framework.screenshot_engine import ScreenshotEngine


@dataclass
class AppProcess:
    role: str
    proc: subprocess.Popen
    diag_port: int
    inspector: AppInspector
    log_path: Path
    extra: Dict[str, str] = field(default_factory=dict)

    @property
    def pid(self) -> int:
        return int(self.proc.pid)

    def is_running(self) -> bool:
        return self.proc.poll() is None

    def windows(self) -> List[dict]:
        return get_pid_windows(self.pid)

    def read_logs(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return ""


class AppWindowManager:
    """Spawns, waits for readiness, focuses, inspects, and cleanly tears down app processes."""

    def __init__(
        self,
        env_mgr: IsolatedGuiEnvironment,
        logs_dir: Path,
        screenshot_engine: ScreenshotEngine,
    ):
        self.env_mgr = env_mgr
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.screenshot_engine = screenshot_engine
        self.processes: List[AppProcess] = []
        self._log_handles: List[object] = []

    def launch_main(
        self,
        role: str = "app",
        extra_env: Optional[Dict[str, str]] = None,
        timeout: float = 15.0,
    ) -> AppProcess:
        """Launch `main.py` as an isolated real desktop subprocess and wait for GUI readiness."""
        diag_port = find_free_tcp_port()
        env = self.env_mgr.build_subprocess_env(diag_port=diag_port, extra_env=extra_env)
        log_path = self.logs_dir / f"{role}_{diag_port}.log"
        log_f = open(log_path, "w", encoding="utf-8", errors="replace")
        self._log_handles.append(log_f)

        proc = subprocess.Popen(
            [sys.executable, "-X", "utf8", str(REPO_ROOT / "main.py")],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=log_f,
            stderr=subprocess.STDOUT,
        )
        app = AppProcess(
            role=role,
            proc=proc,
            diag_port=diag_port,
            inspector=AppInspector(diag_port),
            log_path=log_path,
        )
        self.processes.append(app)
        if hasattr(self.screenshot_engine, "register_pid_diag_port"):
            self.screenshot_engine.register_pid_diag_port(app.pid, diag_port)
        self.wait_for_ready(app, timeout=timeout)
        return app

    def wait_for_ready(self, app: AppProcess, timeout: float = 15.0) -> None:
        deadline = time.monotonic() + float(timeout)
        last_err = ""
        while time.monotonic() < deadline:
            if not app.is_running():
                raise RuntimeError(
                    f"Application `{app.role}` exited early (code={app.proc.returncode}).\nLogs:\n{app.read_logs()}"
                )
            if app.inspector.ping(timeout=0.5):
                wins = app.windows()
                if wins:
                    try:
                        img, _ = self.screenshot_engine.capture_pid_window(app.pid, include_popups=False)
                        if self.screenshot_engine.non_black_ratio(img) > 0.05:
                            self.focus_window(app)
                            return
                    except Exception as exc:
                        last_err = str(exc)
            time.sleep(0.1)
        raise TimeoutError(
            f"Timed out waiting for GUI readiness on `{app.role}` ({timeout}s). last_err={last_err}\nLogs:\n{app.read_logs()}"
        )

    def focus_window(self, app: AppProcess, hwnd: Optional[int] = None) -> None:
        if not is_windows():
            return
        u32 = __import__("ctypes").windll.user32
        k32 = __import__("ctypes").windll.kernel32
        wins = get_pid_windows(app.pid, include_overlays=False)
        if not wins:
            return
        target = int(hwnd or wins[0]["hwnd"])
        if u32.IsIconic(target):
            u32.ShowWindow(target, 9)  # SW_RESTORE
        fg = int(u32.GetForegroundWindow() or 0)
        fg_tid = int(u32.GetWindowThreadProcessId(fg, None) or 0) if fg else 0
        tgt_tid = int(u32.GetWindowThreadProcessId(target, None) or 0)
        me_tid = int(k32.GetCurrentThreadId())
        att_fg = bool(fg_tid and fg_tid != me_tid and u32.AttachThreadInput(me_tid, fg_tid, True))
        att_tgt = bool(tgt_tid and tgt_tid != me_tid and tgt_tid != fg_tid and u32.AttachThreadInput(me_tid, tgt_tid, True))
        try:
            try:
                u32.AllowSetForegroundWindow(int(app.pid))
            except Exception:
                pass
            u32.BringWindowToTop(target)
            u32.SetForegroundWindow(target)
        finally:
            if att_tgt:
                u32.AttachThreadInput(me_tid, tgt_tid, False)
            if att_fg:
                u32.AttachThreadInput(me_tid, fg_tid, False)
        u32.PostMessageW(target, 0x0006, 1, 0)  # WM_ACTIVATE
        u32.PostMessageW(target, 0x0086, 1, 0)  # WM_NCACTIVATE

    def resize_window(
        self,
        app: AppProcess,
        width: int,
        height: int,
        *,
        x: Optional[int] = None,
        y: Optional[int] = None,
        min_size: tuple[int, int] = (640, 480),
        max_size: tuple[int, int] = (3840, 2160),
        tolerance_px: int = 24,
        timeout: float = 4.0,
    ) -> dict:
        """Resize the active application window in-process via native Win32 API and verify geometry."""
        req_w = int(width)
        req_h = int(height)
        if not (int(min_size[0]) <= req_w <= int(max_size[0])):
            raise ValueError(f"Resize width {req_w} out of bounds [{min_size[0]}, {max_size[0]}]")
        if not (int(min_size[1]) <= req_h <= int(max_size[1])):
            raise ValueError(f"Resize height {req_h} out of bounds [{min_size[1]}, {max_size[1]}]")
        if not app.is_running():
            raise RuntimeError(f"Cannot resize stopped application `{app.role}`")
        if not is_windows():
            raise RuntimeError("Native Win32 window resize is only supported on Windows")

        app.inspector.ping(timeout=3.0)
        wins = [w for w in get_pid_windows(app.pid, include_overlays=False) if "TkTopLevel" in str(w.get("class_name") or "")]
        if not wins:
            wins = get_pid_windows(app.pid, include_overlays=False)
        if not wins:
            raise RuntimeError(f"No visible window found for pid={app.pid} to resize")

        target_w = max(wins, key=lambda w: w["size"][0] * w["size"][1])
        hwnd = int(target_w["hwnd"])
        import ctypes
        import ctypes.wintypes as wt
        u32 = ctypes.windll.user32

        if u32.IsIconic(hwnd) or (hasattr(u32, "IsZoomed") and u32.IsZoomed(hwnd)):
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
            time.sleep(0.08)

        self.focus_window(app, hwnd=hwnd)
        sw = int(u32.GetSystemMetrics(0) or 1920)
        sh = int(u32.GetSystemMetrics(1) or 1080)
        wx = int(target_w["rect"][0]) if x is None else int(x)
        wy = int(target_w["rect"][1]) if y is None else int(y)
        if x is None:
            wx = max(0, min(wx, max(0, sw - req_w)))
        if y is None:
            wy = max(0, min(wy, max(0, sh - req_h)))

        class _MINMAXINFO(ctypes.Structure):
            _fields_ = [
                ("ptReserved", wt.POINT),
                ("ptMaxSize", wt.POINT),
                ("ptMaxPosition", wt.POINT),
                ("ptMinTrackSize", wt.POINT),
                ("ptMaxTrackSize", wt.POINT),
            ]

        mmi = _MINMAXINFO()
        mmi.ptMaxSize.x = sw
        mmi.ptMaxSize.y = sh
        mmi.ptMinTrackSize.x = 0
        mmi.ptMinTrackSize.y = 0
        mmi.ptMaxTrackSize.x = max(sw, req_w)
        mmi.ptMaxTrackSize.y = max(sh, req_h)
        try:
            u32.SendMessageW(hwnd, 0x0024, 0, ctypes.byref(mmi))  # WM_GETMINMAXINFO
        except Exception:
            pass

        # SWP_NOZORDER (0x0004) | SWP_FRAMECHANGED (0x0020)
        u32.SetWindowPos(hwnd, 0, wx, wy, req_w, req_h, 0x0004 | 0x0020)

        exp_w = min(req_w, sw) if req_w >= sw else req_w
        exp_h = min(req_h, sh) if req_h >= sh else req_h
        if mmi.ptMinTrackSize.x > 0:
            exp_w = max(exp_w, int(mmi.ptMinTrackSize.x))
        if mmi.ptMinTrackSize.y > 0:
            exp_h = max(exp_h, int(mmi.ptMinTrackSize.y))
        deadline = time.monotonic() + max(0.5, float(timeout))
        prev_size: Optional[tuple[int, int]] = None
        last_win = target_w
        retried = False
        while time.monotonic() < deadline:
            time.sleep(0.10)
            app.inspector.ping(timeout=1.5)
            cur_wins = [w for w in get_pid_windows(app.pid, include_overlays=False) if int(w.get("hwnd", 0)) == hwnd]
            if not cur_wins:
                continue
            last_win = cur_wins[0]
            cw, ch = int(last_win["size"][0]), int(last_win["size"][1])
            crect = wt.RECT()
            clw, clh = cw, ch
            if u32.GetClientRect(hwnd, ctypes.byref(crect)):
                clw = int(crect.right - crect.left)
                clh = int(crect.bottom - crect.top)
            outer_ok = abs(cw - exp_w) <= tolerance_px and abs(ch - exp_h) <= tolerance_px
            # Windows minsize() clamps outer GetWindowRect to (client_min + non-client borders/title/menubar)
            client_ok = abs(clw - exp_w) <= tolerance_px and abs(clh - exp_h) <= tolerance_px
            size_ok = outer_ok or client_ok
            if size_ok and prev_size == (cw, ch):
                return {
                    "hwnd": hwnd,
                    "requested_size": (req_w, req_h),
                    "actual_size": (cw, ch),
                    "client_size": (clw, clh),
                    "rect": list(last_win["rect"]),
                }
            if not size_ok and not retried and time.monotonic() > (deadline - float(timeout) * 0.55):
                retried = True
                u32.SetWindowPos(hwnd, 0, wx, wy, req_w, req_h, 0x0004 | 0x0020)
            prev_size = (cw, ch)

        cw, ch = int(last_win["size"][0]), int(last_win["size"][1])
        raise RuntimeError(
            f"Window resize verification failed for hwnd={hwnd}: requested=({req_w},{req_h}) "
            f"expected=({exp_w},{exp_h}) actual=({cw},{ch}) rect={last_win.get('rect')}"
        )

    def close_app(self, app: AppProcess, timeout: float = 4.0) -> None:
        if not app.is_running():
            return
        if is_windows():
            u32 = __import__("ctypes").windll.user32
            for w in reversed(app.windows()):
                try:
                    u32.PostMessageW(w["hwnd"], 0x0010, 0, 0)  # WM_CLOSE
                except Exception:
                    pass
        deadline = time.monotonic() + float(timeout)
        while time.monotonic() < deadline:
            if not app.is_running():
                return
            time.sleep(0.08)
        try:
            app.proc.terminate()
            app.proc.wait(timeout=2.5)
        except Exception:
            try:
                app.proc.kill()
            except Exception:
                pass

    def close_all(self) -> None:
        for app in reversed(self.processes):
            self.close_app(app)
        self.processes.clear()
        for fh in self._log_handles:
            try:
                fh.close()
            except Exception:
                pass
        self._log_handles.clear()
