"""
Cross-platform Desktop Input Driver with PyAutoGUI primary backend and Win32 OS-message
backend for sandboxed/non-interactive Windows desktops (e.g. WindowStation restrictions
where SendInput/SetCursorPos return ERROR_ACCESS_DENIED).
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import importlib.util
import os
import time
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Tuple


# Win32 constants
WM_ACTIVATE = 0x0006
WM_NCACTIVATE = 0x0086
WM_SETFOCUS = 0x0007
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_MOUSEWHEEL = 0x020A

MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MK_SHIFT = 0x0004
MK_CONTROL = 0x0008
MK_MBUTTON = 0x0010

GW_HWNDNEXT = 2
GW_CHILD = 5

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_MOVE = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
UOI_NAME = 2
DESKTOP_READOBJECTS = 0x0001
SW_RESTORE = 9
HWND_TOP = 0
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002

if not hasattr(wt, "ULONG_PTR"):
    wt.ULONG_PTR = ctypes.c_size_t


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", wt.ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", wt.ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wt.DWORD),
        ("wParamL", wt.WORD),
        ("wParamH", wt.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _WIN32_INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wt.DWORD),
        ("u", _INPUT_UNION),
    ]


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("flags", wt.DWORD),
        ("hwndActive", wt.HWND),
        ("hwndFocus", wt.HWND),
        ("hwndCapture", wt.HWND),
        ("hwndMenuOwner", wt.HWND),
        ("hwndMoveSize", wt.HWND),
        ("hwndCaret", wt.HWND),
        ("rcCaret", wt.RECT),
    ]


class HardwareBackendUnavailableError(RuntimeError):
    """Raised when explicit PyAutoGUI hardware backend is required but unavailable."""


@dataclass
class HardwareProbeResult:
    available: bool
    pyautogui_installed: bool
    window_station: str = ""
    thread_desktop: str = ""
    input_desktop: str = ""
    cursor_movable: bool = False
    send_input_ok: bool = False
    screen_grab_ok: bool = False
    dpi: int = 96
    screen_size: Tuple[int, int] = (0, 0)
    reasons: List[str] = field(default_factory=list)

    def format_diagnostic(self) -> str:
        lines = [
            f"available={self.available}",
            f"pyautogui_installed={self.pyautogui_installed}",
            f"window_station={self.window_station!r} thread_desktop={self.thread_desktop!r} input_desktop={self.input_desktop!r}",
            f"cursor_movable={self.cursor_movable} send_input_ok={self.send_input_ok} screen_grab_ok={self.screen_grab_ok}",
            f"dpi={self.dpi} screen_size={self.screen_size}",
        ]
        if self.reasons:
            lines.append("reasons: " + "; ".join(self.reasons))
        return "\n".join(lines)

VK_MAP = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "menu": 0x12,
    "escape": 0x1B,
    "esc": 0x1B,
    "space": 0x20,
    "prior": 0x21,
    "pageup": 0x21,
    "next": 0x22,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "delete": 0x2E,
    "del": 0x2E,
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
}

_IGNORED_WIN_CLASSES = frozenset({
    "UAC_InputIndicatorOverlayWnd",
    "UAC Input Indicator",
    "SysShadow",
    "IME",
    "MSCTFIME UI",
})


def is_windows() -> bool:
    return os.name == "nt"


def get_pid_windows(pid: Optional[int] = None, include_overlays: bool = False) -> List[dict]:
    """Return visible top-level OS windows (top-to-bottom Z-order), optionally filtered by PID."""
    if not is_windows():
        return []
    u32 = ctypes.windll.user32
    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    wins: List[dict] = []

    def _cb(hwnd, _lparam):
        if not u32.IsWindowVisible(hwnd):
            return True
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if pid is not None and int(p.value) != int(pid):
            return True
        cls_buf = ctypes.create_unicode_buffer(128)
        u32.GetClassNameW(hwnd, cls_buf, 128)
        if cls_buf.value in _IGNORED_WIN_CLASSES:
            return True
        rect = wt.RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = int(rect.right - rect.left)
        h = int(rect.bottom - rect.top)
        if w <= 1 or h <= 1:
            return True
        title_buf = ctypes.create_unicode_buffer(512)
        u32.GetWindowTextW(hwnd, title_buf, 512)
        if not include_overlays and cls_buf.value != "#32768":
            style = int(u32.GetWindowLongW(hwnd, -16))
            if (style & 0x80000000) != 0 and (style & 0x00C00000) == 0:
                return True
        wins.append({
            "hwnd": int(hwnd),
            "pid": int(p.value),
            "class_name": cls_buf.value,
            "title": title_buf.value,
            "rect": (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)),
            "size": (w, h),
        })
        return True

    u32.EnumWindows(WNDENUMPROC(_cb), 0)
    return wins


def _deepest_child_at(root_hwnd: int, sx: int, sy: int) -> int:
    u32 = ctypes.windll.user32
    cur = int(root_hwnd)
    visited = {cur}
    while True:
        found = None
        child = u32.GetWindow(cur, GW_CHILD)
        while child:
            if u32.IsWindowVisible(child):
                rect = wt.RECT()
                u32.GetWindowRect(child, ctypes.byref(rect))
                if rect.left <= sx < rect.right and rect.top <= sy < rect.bottom:
                    found = int(child)
                    break
            child = u32.GetWindow(child, GW_HWNDNEXT)
        if not found or found in visited:
            break
        visited.add(found)
        cur = found
    return cur


def _user_obj_name(handle: int) -> str:
    if not is_windows() or not handle:
        return ""
    u32 = ctypes.windll.user32
    buf = ctypes.create_unicode_buffer(256)
    needed = wt.DWORD()
    if u32.GetUserObjectInformationW(handle, UOI_NAME, buf, ctypes.sizeof(buf), ctypes.byref(needed)):
        return str(buf.value or "")
    return ""


def enable_system_dpi_awareness() -> int:
    """Align runner process DPI awareness with PyAutoGUI & child test subprocesses."""
    if not is_windows():
        return 96
    u32 = ctypes.windll.user32
    try:
        if hasattr(u32, "SetProcessDpiAwarenessContext"):
            u32.SetProcessDpiAwarenessContext(ctypes.c_ssize_t(-2))
        else:
            u32.SetProcessDPIAware()
    except Exception:
        pass
    try:
        if hasattr(u32, "GetDpiForSystem"):
            return int(u32.GetDpiForSystem() or 96)
    except Exception:
        pass
    return 96


def ensure_pid_foreground(
    pid: int,
    hwnd: Optional[int] = None,
    point_xy: Optional[Tuple[int, int]] = None,
    timeout: float = 0.8,
) -> int:
    """Ensure `pid` owns the foreground window and (if `point_xy` given) is unoccluded there."""
    if not is_windows():
        return 0
    u32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    target_pid = int(pid)
    wins = get_pid_windows(target_pid, include_overlays=False)
    if not wins:
        raise RuntimeError(f"No visible top-level windows found for PID {target_pid}")

    def _pid_of_hwnd(h: int) -> int:
        if not h:
            return 0
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        return int(p.value)

    def _root_hwnd_at(x: int, y: int) -> Tuple[int, int]:
        pt = wt.POINT(int(x), int(y))
        wh = int(u32.WindowFromPoint(pt) or 0)
        if not wh:
            return 0, 0
        root_h = int(u32.GetAncestor(wh, 2) or wh)  # GA_ROOT = 2
        return root_h, _pid_of_hwnd(root_h)

    fg = int(u32.GetForegroundWindow() or 0)
    fg_pid = _pid_of_hwnd(fg)

    chosen = 0
    if hwnd and _pid_of_hwnd(int(hwnd)) == target_pid:
        chosen = int(hwnd)
    elif point_xy is not None:
        px, py = int(point_xy[0]), int(point_xy[1])
        for w in wins:
            l, t, r, b = w["rect"]
            if l <= px < r and t <= py < b:
                chosen = int(w["hwnd"])
                break
    if not chosen:
        chosen = int(wins[0]["hwnd"])

    has_popup_menu = any(w.get("class_name") == "#32768" for w in wins)
    tgt_tid = int(u32.GetWindowThreadProcessId(chosen, None) or 0)

    def _focus_in_chosen(target_h: int) -> bool:
        if has_popup_menu:
            return True
        gti = _GUITHREADINFO(cbSize=ctypes.sizeof(_GUITHREADINFO))
        if not tgt_tid or not u32.GetGUIThreadInfo(tgt_tid, ctypes.byref(gti)):
            return True
        if gti.hwndMenuOwner:
            return True
        f_h = int(gti.hwndFocus or 0)
        return bool(f_h and int(u32.GetAncestor(f_h, 2) or f_h) == int(target_h))

    if fg_pid == target_pid:
        if point_xy is None:
            if has_popup_menu or (fg == chosen and _focus_in_chosen(chosen)):
                return fg
        else:
            _at_h, at_pid = _root_hwnd_at(point_xy[0], point_xy[1])
            if at_pid == target_pid:
                return fg

    if u32.IsIconic(chosen):
        u32.ShowWindow(chosen, SW_RESTORE)

    fg_tid = int(u32.GetWindowThreadProcessId(fg, None) or 0) if fg else 0
    me_tid = int(k32.GetCurrentThreadId())
    attached_fg = False
    attached_tgt = False
    try:
        if fg_tid and fg_tid != me_tid:
            attached_fg = bool(u32.AttachThreadInput(me_tid, fg_tid, True))
        if tgt_tid and tgt_tid != me_tid and tgt_tid != fg_tid:
            attached_tgt = bool(u32.AttachThreadInput(me_tid, tgt_tid, True))
        try:
            u32.AllowSetForegroundWindow(target_pid)
        except Exception:
            pass
        u32.BringWindowToTop(chosen)
        u32.SetWindowPos(chosen, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        u32.SetForegroundWindow(chosen)
        u32.SetActiveWindow(chosen)
        if point_xy is None and not has_popup_menu and not _focus_in_chosen(chosen):
            u32.SetFocus(chosen)
    finally:
        if attached_tgt:
            u32.AttachThreadInput(me_tid, tgt_tid, False)
        if attached_fg:
            u32.AttachThreadInput(me_tid, fg_tid, False)

    u32.PostMessageW(chosen, WM_ACTIVATE, 1, 0)
    u32.PostMessageW(chosen, WM_NCACTIVATE, 1, 0)

    deadline = time.monotonic() + float(timeout)
    while time.monotonic() < deadline:
        cur_fg = int(u32.GetForegroundWindow() or 0)
        if _pid_of_hwnd(cur_fg) == target_pid:
            if point_xy is None:
                return cur_fg
            occ_h, occ_pid = _root_hwnd_at(point_xy[0], point_xy[1])
            if occ_pid == target_pid:
                return cur_fg
            u32.SetWindowPos(chosen, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        time.sleep(0.03)

    cur_fg = int(u32.GetForegroundWindow() or 0)
    cur_fg_pid = _pid_of_hwnd(cur_fg)
    if cur_fg_pid != target_pid:
        buf = ctypes.create_unicode_buffer(256)
        if cur_fg:
            u32.GetWindowTextW(cur_fg, buf, 256)
        raise RuntimeError(
            f"Target PID {target_pid} did not acquire foreground focus "
            f"(foreground hwnd={cur_fg} pid={cur_fg_pid} title={buf.value!r})"
        )
    if point_xy is not None:
        occ_h, occ_pid = _root_hwnd_at(point_xy[0], point_xy[1])
        if occ_pid != target_pid:
            buf = ctypes.create_unicode_buffer(256)
            if occ_h:
                u32.GetWindowTextW(occ_h, buf, 256)
            raise RuntimeError(
                f"Target point {point_xy} for PID {target_pid} is occluded by "
                f"hwnd={occ_h} pid={occ_pid} title={buf.value!r}"
            )
    return cur_fg


def probe_hardware_desktop() -> HardwareProbeResult:
    """Strictly verify desktop station, cursor movement, SendInput, and ImageGrab readiness."""
    has_pag = importlib.util.find_spec("pyautogui") is not None
    dpi = enable_system_dpi_awareness()
    if not is_windows():
        screen_size = (0, 0)
        grab_ok = False
        if has_pag:
            try:
                import pyautogui
                sz = pyautogui.size()
                screen_size = (int(sz.width), int(sz.height))
                im = pyautogui.screenshot(region=(0, 0, 16, 16))
                grab_ok = im is not None
            except Exception:
                grab_ok = False
        reasons = [] if (has_pag and grab_ok) else ["PyAutoGUI or screen capture unavailable"]
        return HardwareProbeResult(
            available=bool(has_pag and grab_ok),
            pyautogui_installed=has_pag,
            window_station="posix",
            thread_desktop="default",
            input_desktop="default",
            cursor_movable=has_pag,
            send_input_ok=has_pag,
            screen_grab_ok=grab_ok,
            dpi=dpi,
            screen_size=screen_size,
            reasons=reasons,
        )

    u32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    reasons: List[str] = []
    if not has_pag:
        reasons.append("PyAutoGUI package is not installed")

    ws_h = int(u32.GetProcessWindowStation() or 0)
    td_h = int(u32.GetThreadDesktop(k32.GetCurrentThreadId()) or 0)
    ws_name = _user_obj_name(ws_h)
    td_name = _user_obj_name(td_h)

    in_desk_h = int(u32.OpenInputDesktop(0, False, DESKTOP_READOBJECTS) or 0)
    in_name = ""
    if in_desk_h:
        try:
            in_name = _user_obj_name(in_desk_h)
        finally:
            u32.CloseDesktop(in_desk_h)
    else:
        reasons.append(f"OpenInputDesktop failed (WinError {k32.GetLastError()})")

    if in_name and td_name and in_name.lower() != td_name.lower():
        reasons.append(f"ThreadDesktop {td_name!r} != InputDesktop {in_name!r}")
    elif not in_name:
        reasons.append(f"No interactive input desktop bound (WindowStation={ws_name!r}, ThreadDesktop={td_name!r})")

    sw = int(u32.GetSystemMetrics(0) or 1920)
    sh = int(u32.GetSystemMetrics(1) or 1080)
    screen_size = (sw, sh)

    cursor_movable = False
    pt0 = wt.POINT()
    if not u32.GetCursorPos(ctypes.byref(pt0)):
        reasons.append(f"GetCursorPos failed (WinError {k32.GetLastError()})")
    else:
        dx = -5 if pt0.x >= sw - 20 else 5
        dy = -4 if pt0.y >= sh - 20 else 4
        tx = max(16, min(sw - 16, int(pt0.x) + dx))
        ty = max(16, min(sh - 16, int(pt0.y) + dy))
        if tx == int(pt0.x):
            tx = max(16, int(pt0.x) - 5)
        if not u32.SetCursorPos(tx, ty):
            reasons.append(f"SetCursorPos failed (WinError {k32.GetLastError()})")
        else:
            pt1 = wt.POINT()
            u32.GetCursorPos(ctypes.byref(pt1))
            if (int(pt1.x), int(pt1.y)) != (int(pt0.x), int(pt0.y)) and abs(int(pt1.x) - tx) <= 2 and abs(int(pt1.y) - ty) <= 2:
                cursor_movable = True
            else:
                reasons.append(
                    f"SetCursorPos did not displace hardware cursor (start=({pt0.x},{pt0.y}), target=({tx},{ty}), got=({pt1.x},{pt1.y}))"
                )
            u32.SetCursorPos(int(pt0.x), int(pt0.y))

    send_input_ok = False
    noop_mouse = _WIN32_INPUT(
        type=INPUT_MOUSE,
        u=_INPUT_UNION(mi=_MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_MOVE, time=0, dwExtraInfo=0)),
    )
    k32.SetLastError(0)
    sent = int(u32.SendInput(1, ctypes.byref(noop_mouse), ctypes.sizeof(_WIN32_INPUT)))
    if sent == 1:
        send_input_ok = True
    else:
        reasons.append(f"SendInput(MOUSE) failed (sent={sent}, WinError {k32.GetLastError()})")

    screen_grab_ok = False
    try:
        from PIL import ImageGrab
        grab = ImageGrab.grab(bbox=(0, 0, min(32, sw), min(32, sh)), all_screens=True)
        if grab is not None and grab.size[0] > 0 and grab.size[1] > 0:
            screen_grab_ok = True
        else:
            reasons.append("PIL.ImageGrab.grab returned an empty image")
    except Exception as exc:
        reasons.append(f"PIL.ImageGrab.grab failed: {type(exc).__name__}: {exc}")

    available = bool(
        has_pag
        and cursor_movable
        and send_input_ok
        and screen_grab_ok
        and bool(in_name)
        and (in_name.lower() == td_name.lower())
    )
    return HardwareProbeResult(
        available=available,
        pyautogui_installed=has_pag,
        window_station=ws_name,
        thread_desktop=td_name,
        input_desktop=in_name,
        cursor_movable=cursor_movable,
        send_input_ok=send_input_ok,
        screen_grab_ok=screen_grab_ok,
        dpi=dpi,
        screen_size=screen_size,
        reasons=reasons,
    )


def _probe_interactive_desktop() -> bool:
    """Return True if PyAutoGUI hardware SendInput/SetCursorPos/ImageGrab work on the active desktop."""
    return probe_hardware_desktop().available


class DesktopInputDriver:
    """
    Drives desktop mouse and keyboard interactions.

    Supports explicit backend selection (`auto`, `pyautogui`, `win32`).
    In `pyautogui` mode, hardware probe, window foreground enforcement, cursor
    displacement, and Unicode SendInput checks are strictly enforced with zero
    silent Win32-message fallback.
    """

    def __init__(
        self,
        target_pid: Optional[int] = None,
        prefer_pyautogui: bool = True,
        backend: Optional[str] = None,
    ):
        self.target_pid = target_pid
        mode = (backend or ("auto" if prefer_pyautogui else "win32")).strip().lower()
        if mode not in ("auto", "pyautogui", "win32"):
            raise ValueError(f"Unsupported backend {mode!r}; expected 'auto', 'pyautogui', or 'win32'")
        self.requested_backend = mode
        self.hardware_probe: Optional[HardwareProbeResult] = None
        if mode in ("auto", "pyautogui"):
            self.hardware_probe = probe_hardware_desktop()

        if mode == "pyautogui" and not (self.hardware_probe and self.hardware_probe.available):
            diag = self.hardware_probe.format_diagnostic() if self.hardware_probe else "Hardware probe failed"
            raise HardwareBackendUnavailableError(
                "PyAutoGUI hardware desktop input requested (`--require-pyautogui` / `--backend pyautogui`) "
                f"but the active desktop session does not permit real hardware input/capture:\n{diag}"
            )

        self._use_pyautogui = (mode == "pyautogui") or (
            mode == "auto" and bool(self.hardware_probe and self.hardware_probe.available)
        )
        self.backend_name = "pyautogui" if self._use_pyautogui else "win32_os_messages"
        self.cursor_x: int = 0
        self.cursor_y: int = 0
        self.last_action: Optional[dict] = None
        self._last_focus_hwnd: Optional[int] = None
        if self._use_pyautogui:
            import pyautogui
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.02
            try:
                pos = pyautogui.position()
                self.cursor_x, self.cursor_y = int(pos.x), int(pos.y)
            except Exception:
                pass

    def bind_pid(self, pid: int) -> None:
        new_pid = int(pid)
        if self.target_pid != new_pid:
            self.target_pid = new_pid
            self._last_focus_hwnd = None

    # ------------------------------------------------------------------
    # Target window/child resolution (Win32)
    # ------------------------------------------------------------------
    def _resolve_target_at(self, sx: int, sy: int, pid: Optional[int] = None) -> Tuple[int, int, int, int]:
        u32 = ctypes.windll.user32
        search_pid = pid if pid is not None else self.target_pid
        wins = get_pid_windows(search_pid)
        top_hwnd = 0
        for w in wins:
            l, t, r, b = w["rect"]
            if l <= sx < r and t <= sy < b:
                top_hwnd = w["hwnd"]
                break
        if not top_hwnd and wins:
            top_hwnd = wins[0]["hwnd"]
        if not top_hwnd:
            return 0, 0, 0, 0
        target_hwnd = _deepest_child_at(top_hwnd, sx, sy)
        pt = wt.POINT(int(sx), int(sy))
        u32.ScreenToClient(target_hwnd, ctypes.byref(pt))
        return top_hwnd, target_hwnd, int(pt.x), int(pt.y)

    def _resolve_focus_hwnd(self, pid: Optional[int] = None) -> Tuple[int, int]:
        u32 = ctypes.windll.user32
        search_pid = pid if pid is not None else self.target_pid
        wins = get_pid_windows(search_pid)
        if not wins:
            return 0, 0
        top_hwnd = wins[0]["hwnd"]
        if self._last_focus_hwnd and u32.IsWindow(self._last_focus_hwnd) and u32.IsWindowVisible(self._last_focus_hwnd):
            return top_hwnd, self._last_focus_hwnd
        return top_hwnd, top_hwnd

    @staticmethod
    def _lparam_xy(x: int, y: int) -> int:
        return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)

    @staticmethod
    def _mod_flags(modifiers: Iterable[str]) -> Tuple[int, List[int]]:
        mk = 0
        vks: List[int] = []
        for m in modifiers:
            ml = str(m).lower()
            if ml in ("shift",):
                mk |= MK_SHIFT
                vks.extend([0x10, 0xA0])
            elif ml in ("ctrl", "control"):
                mk |= MK_CONTROL
                vks.extend([0x11, 0xA2])
            elif ml in ("alt", "menu"):
                vks.extend([0x12, 0xA4])
        return mk, vks

    def _with_thread_kb(self, top_hwnd: int, fn) -> None:
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        tid_target = u32.GetWindowThreadProcessId(top_hwnd, None)
        tid_me = k32.GetCurrentThreadId()
        attached = False
        if tid_target and tid_target != tid_me:
            attached = bool(u32.AttachThreadInput(tid_me, tid_target, True))
        try:
            u32.PostMessageW(top_hwnd, WM_ACTIVATE, 1, 0)
            u32.PostMessageW(top_hwnd, WM_NCACTIVATE, 1, 0)
            kb = (ctypes.c_ubyte * 256)()
            u32.GetKeyboardState(kb)
            fn(u32, kb)
        finally:
            if attached:
                u32.AttachThreadInput(tid_me, tid_target, False)

    # ------------------------------------------------------------------
    # Hardware focus, cursor verification & Unicode helpers
    # ------------------------------------------------------------------
    def _ensure_fg(
        self,
        pid: Optional[int] = None,
        point_xy: Optional[Tuple[int, int]] = None,
    ) -> None:
        search_pid = pid if pid is not None else self.target_pid
        if search_pid is not None and is_windows():
            ensure_pid_foreground(int(search_pid), point_xy=point_xy)

    @staticmethod
    def _verify_cursor_at(x: int, y: int, tolerance: int = 4) -> Tuple[int, int]:
        if not is_windows():
            import pyautogui
            pos = pyautogui.position()
            return int(pos.x), int(pos.y)
        pt = wt.POINT()
        if not ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            err = ctypes.windll.kernel32.GetLastError()
            raise RuntimeError(f"Hardware GetCursorPos failed after move_to({x}, {y}) (WinError {err})")
        gx, gy = int(pt.x), int(pt.y)
        if abs(gx - int(x)) > int(tolerance) or abs(gy - int(y)) > int(tolerance):
            raise RuntimeError(f"Hardware cursor verification failed: expected ({x}, {y}), actual ({gx}, {gy})")
        return gx, gy

    @staticmethod
    def _send_unicode_char(ch: str) -> None:
        if not is_windows():
            import pyautogui
            pyautogui.write(ch)
            return
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        utf16 = ch.encode("utf-16-le")
        code_units = [
            int.from_bytes(utf16[i : i + 2], "little")
            for i in range(0, len(utf16), 2)
        ]
        events: List[_WIN32_INPUT] = []
        for unit in code_units:
            events.append(
                _WIN32_INPUT(
                    type=INPUT_KEYBOARD,
                    u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=unit, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0)),
                )
            )
            events.append(
                _WIN32_INPUT(
                    type=INPUT_KEYBOARD,
                    u=_INPUT_UNION(
                        ki=_KEYBDINPUT(wVk=0, wScan=unit, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
                    ),
                )
            )
        arr = (_WIN32_INPUT * len(events))(*events)
        k32.SetLastError(0)
        sent = int(u32.SendInput(len(events), arr, ctypes.sizeof(_WIN32_INPUT)))
        if sent != len(events):
            raise RuntimeError(
                f"Hardware SendInput(KEYEVENTF_UNICODE) failed for {ch!r}: sent={sent}/{len(events)} (WinError {k32.GetLastError()})"
            )

    # ------------------------------------------------------------------
    # Mouse operations
    # ------------------------------------------------------------------
    def move_to(self, x: int, y: int, duration: float = 0.08, steps: int = 6, pid: Optional[int] = None) -> None:
        x, y = int(round(x)), int(round(y))
        self.last_action = {"type": "move", "x": x, "y": y}
        if self._use_pyautogui:
            import pyautogui
            pyautogui.moveTo(x, y, duration=duration)
            gx, gy = self._verify_cursor_at(x, y)
            self.cursor_x, self.cursor_y = gx, gy
            return

        start_x, start_y = self.cursor_x, self.cursor_y
        if start_x == 0 and start_y == 0:
            start_x, start_y = x, y
        steps = max(1, int(steps))
        sleep_step = max(0.0, float(duration) / steps)
        for i in range(1, steps + 1):
            ix = int(round(start_x + (x - start_x) * (i / steps)))
            iy = int(round(start_y + (y - start_y) * (i / steps)))
            top_h, tgt_h, cx, cy = self._resolve_target_at(ix, iy, pid=pid)
            if tgt_h:
                ctypes.windll.user32.PostMessageW(tgt_h, WM_MOUSEMOVE, 0, self._lparam_xy(cx, cy))
            if sleep_step > 0:
                time.sleep(sleep_step)
        self.cursor_x, self.cursor_y = x, y

    def click(
        self,
        x: int,
        y: int,
        button: str = "left",
        modifiers: Iterable[str] = (),
        pid: Optional[int] = None,
    ) -> None:
        x, y = int(round(x)), int(round(y))
        btn = str(button).lower()
        self.move_to(
            x,
            y,
            duration=(0.05 if self._use_pyautogui else 0.0),
            steps=(3 if self._use_pyautogui else 1),
            pid=pid,
        )
        self.last_action = {"type": f"click_{btn}", "x": x, "y": y, "modifiers": list(modifiers)}

        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid, point_xy=(x, y))
            mods = list(modifiers)
            for m in mods:
                pyautogui.keyDown(m)
            try:
                pyautogui.click(x=x, y=y, button=btn)
            finally:
                for m in reversed(mods):
                    pyautogui.keyUp(m)
            self.cursor_x, self.cursor_y = self._verify_cursor_at(x, y)
            return

        top_h, tgt_h, cx, cy = self._resolve_target_at(x, y, pid=pid)
        if not tgt_h:
            raise RuntimeError(f"No target window/widget found at ({x}, {y}) for PID {pid or self.target_pid}")
        self._last_focus_hwnd = tgt_h
        search_pid = pid if pid is not None else self.target_pid
        wins_before = {w["hwnd"] for w in get_pid_windows(search_pid)}
        lp = self._lparam_xy(cx, cy)
        mk_mods, mod_vks = self._mod_flags(modifiers)

        if btn == "right":
            down_msg, up_msg, vk_btn, mk_btn = WM_RBUTTONDOWN, WM_RBUTTONUP, 0x02, MK_RBUTTON
        elif btn == "middle":
            down_msg, up_msg, vk_btn, mk_btn = WM_MBUTTONDOWN, WM_MBUTTONUP, 0x04, MK_MBUTTON
        else:
            down_msg, up_msg, vk_btn, mk_btn = WM_LBUTTONDOWN, WM_LBUTTONUP, 0x01, MK_LBUTTON

        def _do(u32, kb):
            for mv in mod_vks:
                kb[mv] = 0x80
            u32.SetKeyboardState(kb)
            u32.PostMessageW(tgt_h, WM_MOUSEMOVE, mk_mods, lp)
            time.sleep(0.025)
            kb[vk_btn] = 0x80
            u32.SetKeyboardState(kb)
            u32.PostMessageW(tgt_h, down_msg, mk_btn | mk_mods, lp)
            time.sleep(0.035)
            # Re-assert pointer hover at `lp` right before button-up in FIFO queue order
            # so any Tk idle UpdateMousePosition (`GetCursorPos`) cannot clear `ttk` hover state.
            u32.PostMessageW(tgt_h, WM_MOUSEMOVE, mk_btn | mk_mods, lp)
            kb[vk_btn] = 0x00
            for mv in mod_vks:
                kb[mv] = 0x00
            u32.SetKeyboardState(kb)
            u32.PostMessageW(tgt_h, up_msg, mk_mods, lp)
            time.sleep(0.035)
            wins_after = {w["hwnd"] for w in get_pid_windows(search_pid)}
            if not (wins_after - wins_before) and u32.IsWindowVisible(tgt_h):
                u32.SetActiveWindow(top_h)
                u32.SetFocus(tgt_h)

        self._with_thread_kb(top_h, _do)
        time.sleep(0.03)

    def double_click(self, x: int, y: int, pid: Optional[int] = None) -> None:
        x, y = int(round(x)), int(round(y))
        self.move_to(
            x,
            y,
            duration=(0.05 if self._use_pyautogui else 0.0),
            steps=(3 if self._use_pyautogui else 1),
            pid=pid,
        )
        self.last_action = {"type": "double_click", "x": x, "y": y}

        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid, point_xy=(x, y))
            pyautogui.doubleClick(x=x, y=y)
            self.cursor_x, self.cursor_y = self._verify_cursor_at(x, y)
            return

        top_h, tgt_h, cx, cy = self._resolve_target_at(x, y, pid=pid)
        if not tgt_h:
            raise RuntimeError(f"No target window/widget found at ({x}, {y}) for PID {pid or self.target_pid}")
        self._last_focus_hwnd = tgt_h
        lp = self._lparam_xy(cx, cy)

        def _do(u32, kb):
            u32.PostMessageW(tgt_h, WM_MOUSEMOVE, 0, lp)
            time.sleep(0.020)
            for click_idx in range(2):
                kb[0x01] = 0x80
                u32.SetKeyboardState(kb)
                u32.PostMessageW(tgt_h, WM_LBUTTONDOWN, MK_LBUTTON, lp)
                time.sleep(0.020)
                kb[0x01] = 0x00
                u32.SetKeyboardState(kb)
                u32.PostMessageW(tgt_h, WM_LBUTTONUP, 0, lp)
                if click_idx == 0:
                    time.sleep(0.035)

        self._with_thread_kb(top_h, _do)
        time.sleep(0.07)

    def right_click(self, x: int, y: int, modifiers: Iterable[str] = (), pid: Optional[int] = None) -> None:
        self.click(x, y, button="right", modifiers=modifiers, pid=pid)

    def middle_click(self, x: int, y: int, pid: Optional[int] = None) -> None:
        self.click(x, y, button="middle", pid=pid)

    def drag(
        self,
        start_xy: Tuple[int, int],
        end_xy: Tuple[int, int],
        button: str = "left",
        modifiers: Iterable[str] = (),
        steps: int = 10,
        duration: float = 0.22,
        pid: Optional[int] = None,
    ) -> None:
        sx, sy = int(round(start_xy[0])), int(round(start_xy[1]))
        ex, ey = int(round(end_xy[0])), int(round(end_xy[1]))
        btn = str(button).lower()
        self.move_to(sx, sy, duration=0.05, steps=3, pid=pid)
        self.last_action = {"type": f"drag_{btn}", "start": (sx, sy), "end": (ex, ey), "modifiers": list(modifiers)}

        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid, point_xy=(sx, sy))
            mods = list(modifiers)
            for m in mods:
                pyautogui.keyDown(m)
            try:
                pyautogui.mouseDown(x=sx, y=sy, button=btn)
                pyautogui.moveTo(ex, ey, duration=duration)
                pyautogui.mouseUp(x=ex, y=ey, button=btn)
            finally:
                for m in reversed(mods):
                    pyautogui.keyUp(m)
            self.cursor_x, self.cursor_y = self._verify_cursor_at(ex, ey)
            return

        top_h, press_hwnd, cx0, cy0 = self._resolve_target_at(sx, sy, pid=pid)
        if not press_hwnd:
            raise RuntimeError(f"No drag target at ({sx}, {sy}) for PID {pid or self.target_pid}")
        self._last_focus_hwnd = press_hwnd
        mk_mods, mod_vks = self._mod_flags(modifiers)

        if btn == "right":
            down_msg, up_msg, vk_btn, mk_btn = WM_RBUTTONDOWN, WM_RBUTTONUP, 0x02, MK_RBUTTON
        elif btn == "middle":
            down_msg, up_msg, vk_btn, mk_btn = WM_MBUTTONDOWN, WM_MBUTTONUP, 0x04, MK_MBUTTON
        else:
            down_msg, up_msg, vk_btn, mk_btn = WM_LBUTTONDOWN, WM_LBUTTONUP, 0x01, MK_LBUTTON

        # Convert end coordinates into the SAME press_hwnd coordinate space (matching Win32 capture)
        end_pt = wt.POINT(ex, ey)
        ctypes.windll.user32.ScreenToClient(press_hwnd, ctypes.byref(end_pt))
        cx1, cy1 = int(end_pt.x), int(end_pt.y)
        steps = max(2, int(steps))
        step_sleep = max(0.01, float(duration) / steps)

        def _do(u32, kb):
            for mv in mod_vks:
                kb[mv] = 0x80
            kb[vk_btn] = 0x80
            u32.SetKeyboardState(kb)
            u32.PostMessageW(press_hwnd, down_msg, mk_btn | mk_mods, self._lparam_xy(cx0, cy0))
            time.sleep(0.04)
            for i in range(1, steps + 1):
                mx = int(round(cx0 + (cx1 - cx0) * (i / steps)))
                my = int(round(cy0 + (cy1 - cy0) * (i / steps)))
                u32.PostMessageW(press_hwnd, WM_MOUSEMOVE, mk_btn | mk_mods, self._lparam_xy(mx, my))
                time.sleep(step_sleep)
            kb[vk_btn] = 0x00
            for mv in mod_vks:
                kb[mv] = 0x00
            u32.SetKeyboardState(kb)
            u32.PostMessageW(press_hwnd, up_msg, mk_mods, self._lparam_xy(cx1, cy1))

        self._with_thread_kb(top_h, _do)
        self.cursor_x, self.cursor_y = ex, ey
        time.sleep(0.07)

    def scroll(self, clicks: int, x: Optional[int] = None, y: Optional[int] = None, pid: Optional[int] = None) -> None:
        if x is None or y is None:
            x, y = self.cursor_x, self.cursor_y
        x, y = int(round(x)), int(round(y))
        self.last_action = {"type": "scroll", "x": x, "y": y, "clicks": clicks}

        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid, point_xy=(x, y))
            pyautogui.moveTo(x, y, duration=0.03)
            self.cursor_x, self.cursor_y = self._verify_cursor_at(x, y)
            pyautogui.scroll(int(clicks) * 120)
            return

        top_h, tgt_h, _, _ = self._resolve_target_at(x, y, pid=pid)
        if not tgt_h:
            raise RuntimeError(f"No scroll target at ({x}, {y})")
        delta = int(clicks) * 120
        wp = ((delta & 0xFFFF) << 16)
        lp = self._lparam_xy(x, y)  # WM_MOUSEWHEEL expects screen coords in lParam
        ctypes.windll.user32.PostMessageW(tgt_h, WM_MOUSEWHEEL, wp, lp)
        self.cursor_x, self.cursor_y = x, y
        time.sleep(0.06)

    # ------------------------------------------------------------------
    # Keyboard operations
    # ------------------------------------------------------------------
    def _lookup_vk(self, key: str) -> Tuple[int, bool]:
        kl = str(key).lower()
        if kl in VK_MAP:
            return VK_MAP[kl], False
        if len(key) == 1:
            scan = ctypes.windll.user32.VkKeyScanW(ord(key))
            if scan != -1:
                return scan & 0xFF, bool(scan & 0x100)
        raise ValueError(f"Unsupported key name: {key!r}")

    def press_key(self, key: str, pid: Optional[int] = None) -> None:
        self.last_action = {"type": "press_key", "key": key}
        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid)
            pyautogui.press(key)
            return

        top_h, focus_h = self._resolve_focus_hwnd(pid=pid)
        if not focus_h:
            raise RuntimeError("No target window available for key press")
        vk, need_shift = self._lookup_vk(key)

        def _do(u32, kb):
            if need_shift:
                kb[0x10] = 0x80; kb[0xA0] = 0x80; u32.SetKeyboardState(kb)
            sc = u32.MapVirtualKeyW(vk, 0)
            lp_d = 1 | (sc << 16)
            lp_u = lp_d | (3 << 30)
            tgt = focus_h or u32.GetFocus()
            u32.PostMessageW(tgt, WM_KEYDOWN, vk, lp_d)
            time.sleep(0.025)
            u32.PostMessageW(tgt, WM_KEYUP, vk, lp_u)
            if need_shift:
                kb[0x10] = 0x00; kb[0xA0] = 0x00; u32.SetKeyboardState(kb)

        self._with_thread_kb(top_h, _do)
        time.sleep(0.05)

    def hotkey(self, *keys: str, pid: Optional[int] = None) -> None:
        self.last_action = {"type": "hotkey", "keys": list(keys)}
        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid)
            pyautogui.hotkey(*keys)
            return

        if not keys:
            return
        top_h, focus_h = self._resolve_focus_hwnd(pid=pid)
        if not focus_h:
            raise RuntimeError("No target window available for hotkey")
        mods = [k.lower() for k in keys[:-1]]
        main_key = keys[-1]
        vk_main, need_shift = self._lookup_vk(main_key)
        all_mods = list(mods) + (["shift"] if need_shift and "shift" not in mods else [])
        _, mod_vks = self._mod_flags(all_mods)

        def _do(u32, kb):
            tgt = focus_h or u32.GetFocus()
            for mv in mod_vks:
                kb[mv] = 0x80
            u32.SetKeyboardState(kb)
            for m in all_mods:
                mvk = VK_MAP.get(m, 0)
                if mvk:
                    msc = u32.MapVirtualKeyW(mvk, 0)
                    u32.PostMessageW(tgt, WM_KEYDOWN, mvk, 1 | (msc << 16))
            sc = u32.MapVirtualKeyW(vk_main, 0)
            u32.PostMessageW(tgt, WM_KEYDOWN, vk_main, 1 | (sc << 16))
            time.sleep(0.03)
            u32.PostMessageW(tgt, WM_KEYUP, vk_main, 1 | (sc << 16) | (3 << 30))
            for m in reversed(all_mods):
                mvk = VK_MAP.get(m, 0)
                if mvk:
                    msc = u32.MapVirtualKeyW(mvk, 0)
                    u32.PostMessageW(tgt, WM_KEYUP, mvk, 1 | (msc << 16) | (3 << 30))
            for mv in mod_vks:
                kb[mv] = 0x00
            u32.SetKeyboardState(kb)

        self._with_thread_kb(top_h, _do)
        time.sleep(0.06)

    def type_text(self, text: str, interval: float = 0.015, pid: Optional[int] = None) -> None:
        self.last_action = {"type": "type_text", "length": len(text)}
        if self._use_pyautogui:
            import pyautogui
            self._ensure_fg(pid=pid)
            u32 = ctypes.windll.user32 if is_windows() else None
            for ch in text:
                use_vk = False
                if ch.isascii() and (ch.isalnum() or ch == " "):
                    if u32 is None:
                        use_vk = True
                    else:
                        scan = u32.VkKeyScanW(ord(ch))
                        use_vk = (scan != -1) and (((scan >> 8) & 0x06) == 0)
                if use_vk:
                    pyautogui.write(ch, interval=0)
                else:
                    # Layout-independent Unicode SendInput for accented chars & symbols (Italian QWERTY `:`, `@`, `#`, etc.)
                    self._send_unicode_char(ch)
                if interval > 0:
                    time.sleep(interval)
            return

        top_h, focus_h = self._resolve_focus_hwnd(pid=pid)
        if not focus_h:
            raise RuntimeError("No target window available for text typing")

        def _do(u32, kb):
            tgt = focus_h or u32.GetFocus()
            for ch in text:
                scan = u32.VkKeyScanW(ord(ch))
                shift_state = (scan >> 8) & 0xFF if scan != -1 else -1
                if ch.isascii() and scan != -1 and shift_state in (0, 1):
                    vk = scan & 0xFF
                    need_shift = (shift_state == 1)
                    if need_shift:
                        kb[0x10] = 0x80; kb[0xA0] = 0x80; u32.SetKeyboardState(kb)
                    sc = u32.MapVirtualKeyW(vk, 0)
                    u32.PostMessageW(tgt, WM_KEYDOWN, vk, 1 | (sc << 16))
                    time.sleep(0.01)
                    u32.PostMessageW(tgt, WM_KEYUP, vk, 1 | (sc << 16) | (3 << 30))
                    if need_shift:
                        kb[0x10] = 0x00; kb[0xA0] = 0x00; u32.SetKeyboardState(kb)
                else:
                    # Unicode or AltGr punctuation fallback via WM_CHAR
                    u32.PostMessageW(tgt, WM_CHAR, ord(ch), 1)
                if interval > 0:
                    time.sleep(interval)

        self._with_thread_kb(top_h, _do)
        time.sleep(0.05)
