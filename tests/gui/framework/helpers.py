"""
Reusable high-level desktop interaction helpers bound to an application process.

Wraps DesktopInputDriver + ScreenshotEngine + AppInspector + AppWindowManager
without hardcoding screen coordinates.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

from tests.gui.framework.desktop_driver import DesktopInputDriver
from tests.gui.framework.reporter import StepActionRecord
from tests.gui.framework.screenshot_engine import ScreenshotEngine
from tests.gui.framework.window_manager import AppProcess, AppWindowManager


class GuiSession:
    """High-level real-input test session operating on an AppProcess."""

    def __init__(
        self,
        app: AppProcess,
        driver: DesktopInputDriver,
        screenshots: ScreenshotEngine,
        win_mgr: AppWindowManager,
        step_log: Optional[List[StepActionRecord]] = None,
        shot_log: Optional[List[str]] = None,
    ):
        self.app = app
        self.driver = driver
        self.screenshots = screenshots
        self.win_mgr = win_mgr
        self.step_log = step_log if step_log is not None else []
        self.shot_log = shot_log if shot_log is not None else []
        self.driver.bind_pid(app.pid)

    def _record(self, action: str, details: str, shot_path: Optional[Path] = None) -> None:
        sp = str(shot_path) if shot_path else None
        if sp and sp not in self.shot_log:
            self.shot_log.append(sp)
        self.step_log.append(
            StepActionRecord(
                timestamp=datetime.now().strftime("%H:%M:%S"),
                action=action,
                details=details,
                screenshot=sp,
            )
        )

    def capture_screenshot(
        self,
        name: str,
        marker_xy: Optional[Tuple[int, int]] = None,
        highlight_rect: Optional[Tuple[int, int, int, int]] = None,
    ) -> Path:
        path = self.screenshots.save_screenshot(
            self.app.pid,
            name=name,
            marker_xy=marker_xy,
            highlight_rect=highlight_rect,
        )
        self._record("capture_screenshot", name, shot_path=path)
        return path

    def wait(self, seconds: float) -> None:
        import time
        time.sleep(float(seconds))

    def wait_until(self, condition: Callable[[], object], timeout: float = 10.0, poll: float = 0.08, desc: str = "condition"):
        import time
        deadline = time.monotonic() + float(timeout)
        while time.monotonic() < deadline:
            val = condition()
            if val:
                return val
            time.sleep(poll)
        shot = self.screenshots.annotate_failure(self.app.pid, f"timeout_{desc}", f"Timeout waiting for {desc}")
        self._record("timeout", desc, shot_path=shot)
        raise TimeoutError(f"Timed out after {timeout}s waiting for {desc}")

    def click_at(self, x: int, y: int, button: str = "left", modifiers: Iterable[str] = ()) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.click(x, y, button=button, modifiers=modifiers, pid=self.app.pid)
        self._record(f"click_{button}", f"({x}, {y}) mods={list(modifiers)}")

    def double_click_at(self, x: int, y: int) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.double_click(x, y, pid=self.app.pid)
        self._record("double_click", f"({x}, {y})")

    def right_click_at(self, x: int, y: int, modifiers: Iterable[str] = ()) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.right_click(x, y, modifiers=modifiers, pid=self.app.pid)
        self._record("right_click", f"({x}, {y}) mods={list(modifiers)}")

    def middle_click_at(self, x: int, y: int) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.middle_click(x, y, pid=self.app.pid)
        self._record("middle_click", f"({x}, {y})")

    def drag(
        self,
        start_xy: Tuple[int, int],
        end_xy: Tuple[int, int],
        button: str = "left",
        modifiers: Iterable[str] = (),
        steps: int = 10,
        duration: float = 0.22,
    ) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.drag(start_xy, end_xy, button=button, modifiers=modifiers, steps=steps, duration=duration, pid=self.app.pid)
        self._record(f"drag_{button}", f"{start_xy} -> {end_xy} mods={list(modifiers)}")

    def scroll(self, clicks: int, x: Optional[int] = None, y: Optional[int] = None) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.scroll(clicks, x=x, y=y, pid=self.app.pid)
        self._record("scroll", f"clicks={clicks} at=({x}, {y})")

    def type_text(self, text: str, interval: float = 0.015) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.type_text(text, interval=interval, pid=self.app.pid)
        self._record("type_text", repr(text))

    def clear_and_type(self, text: str) -> None:
        self.hotkey("ctrl", "a")
        self.press_key("backspace")
        self.type_text(text)

    def _activate(self) -> None:
        self.driver.bind_pid(self.app.pid)

    def select_popup_menu_item(self, steps_down: int = 1, timeout: float = 3.0) -> None:
        """Navigate an open Win32 popup menu (`#32768`) using arrow keys + Enter."""
        self._activate()
        from tests.gui.framework.desktop_driver import get_pid_windows
        menu_win = self.wait_until(
            lambda: next((w for w in get_pid_windows(self.app.pid) if w["class_name"] == "#32768"), None),
            timeout=timeout,
            desc="popup menu #32768",
        )
        if self.driver._use_pyautogui:
            for _ in range(max(1, int(steps_down))):
                self.driver.press_key("down", pid=self.app.pid)
                self.wait(0.05)
            self.driver.press_key("enter", pid=self.app.pid)
            self.wait(0.12)
        else:
            import ctypes
            mh = menu_win["hwnd"]
            u32 = ctypes.windll.user32
            for _ in range(max(1, int(steps_down))):
                u32.PostMessageW(mh, 0x0100, 0x28, 1)  # VK_DOWN
                self.wait(0.05)
                u32.PostMessageW(mh, 0x0101, 0x28, 1 | (3 << 30))
                self.wait(0.05)
            u32.PostMessageW(mh, 0x0100, 0x0D, 1)  # VK_RETURN
            self.wait(0.05)
            u32.PostMessageW(mh, 0x0101, 0x0D, 1 | (3 << 30))
            self.wait(0.12)
        self._record("select_popup_menu", f"steps_down={steps_down}")

    def dismiss_popup_menu(self, timeout: float = 2.0) -> None:
        from tests.gui.framework.desktop_driver import get_pid_windows
        menu_win = next((w for w in get_pid_windows(self.app.pid) if w["class_name"] == "#32768"), None)
        if menu_win:
            if self.driver._use_pyautogui:
                self.driver.press_key("escape", pid=self.app.pid)
            else:
                import ctypes
                mh = menu_win["hwnd"]
                u32 = ctypes.windll.user32
                u32.PostMessageW(mh, 0x0100, 0x1B, 1)  # VK_ESCAPE
                self.wait(0.04)
                u32.PostMessageW(mh, 0x0101, 0x1B, 1 | (3 << 30))
            self.wait_until(
                lambda: not any(w["class_name"] == "#32768" for w in get_pid_windows(self.app.pid)),
                timeout=timeout,
                desc="popup menu closed",
            )
            self._record("dismiss_popup_menu", "Escape on #32768")

    def click_menubar_item(self, top_index: int, item_steps_down: int) -> None:
        """Open a top-level native Win32 menubar cascade (`top_index`) and select an entry."""
        self._activate()
        from tests.gui.framework.desktop_driver import get_pid_windows

        wins = get_pid_windows(self.app.pid)
        main_w = max(wins, key=lambda w: w["size"][0] * w["size"][1])
        hwnd = main_w["hwnd"]

        if self.driver._use_pyautogui:
            self.win_mgr.focus_window(self.app, hwnd=hwnd)
            self.wait(0.08)
            self.driver.press_key("f10", pid=self.app.pid)
            self.wait(0.08)
            for _ in range(max(0, int(top_index))):
                self.driver.press_key("right", pid=self.app.pid)
                self.wait(0.05)
            self.driver.press_key("down", pid=self.app.pid)
            self.wait_until(
                lambda: next((w for w in get_pid_windows(self.app.pid) if w["class_name"] == "#32768"), None),
                timeout=4.0,
                desc="menubar dropdown #32768",
            )
            for _ in range(max(0, int(item_steps_down))):
                self.driver.press_key("down", pid=self.app.pid)
                self.wait(0.05)
            self.driver.press_key("enter", pid=self.app.pid)
            self.wait(0.15)
        else:
            import ctypes
            u32 = ctypes.windll.user32
            u32.SendMessageW(hwnd, 0x0006, 1, 0)  # WM_ACTIVATE
            u32.PostMessageW(hwnd, 0x0112, 0xF100, 0)  # WM_SYSCOMMAND SC_KEYMENU (focuses item 0)
            self.wait(0.08)
            for _ in range(max(0, int(top_index))):
                u32.PostMessageW(hwnd, 0x0100, 0x27, 1)  # VK_RIGHT
                self.wait(0.04)
                u32.PostMessageW(hwnd, 0x0101, 0x27, 1 | (3 << 30))
                self.wait(0.05)
            u32.PostMessageW(hwnd, 0x0100, 0x28, 1)  # VK_DOWN opens dropdown with item 0 highlighted
            self.wait(0.04)
            u32.PostMessageW(hwnd, 0x0101, 0x28, 1 | (3 << 30))

            menu_win = self.wait_until(
                lambda: next((w for w in get_pid_windows(self.app.pid) if w["class_name"] == "#32768"), None),
                timeout=4.0,
                desc="menubar dropdown #32768",
            )
            mh = menu_win["hwnd"]
            for _ in range(max(0, int(item_steps_down))):
                u32.PostMessageW(mh, 0x0100, 0x28, 1)  # VK_DOWN
                self.wait(0.04)
                u32.PostMessageW(mh, 0x0101, 0x28, 1 | (3 << 30))
                self.wait(0.04)
            u32.PostMessageW(mh, 0x0100, 0x0D, 1)  # VK_RETURN
            self.wait(0.04)
            u32.PostMessageW(mh, 0x0101, 0x0D, 1 | (3 << 30))
            self.wait(0.15)
        self._record("click_menubar_item", f"top={top_index} down={item_steps_down}")

    def close_toplevel(self, hwnd: int) -> None:
        """Close a specific Toplevel window via Alt+F4 in hardware mode or WM_CLOSE in Win32 mode."""
        self._activate()
        if self.driver._use_pyautogui:
            self.win_mgr.focus_window(self.app, hwnd=int(hwnd))
            self.wait(0.08)
            self.driver.hotkey("alt", "f4", pid=self.app.pid)
        else:
            import ctypes
            ctypes.windll.user32.PostMessageW(int(hwnd), 0x0010, 0, 0)
        self._record("close_toplevel", f"hwnd={hwnd}")

    def press_key(self, key: str) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.press_key(key, pid=self.app.pid)
        self._record("press_key", key)

    def hotkey(self, *keys: str) -> None:
        self.driver.bind_pid(self.app.pid)
        self.driver.hotkey(*keys, pid=self.app.pid)
        self._record("hotkey", "+".join(keys))

    def click_widget(
        self,
        *,
        cls: Optional[str] = None,
        text_contains: Optional[str] = None,
        window_title_contains: Optional[str] = None,
        index: int = 0,
        timeout: float = 6.0,
        button: str = "left",
        settle_delay: float = 0.08,
    ) -> dict:
        import time as _time
        last_rect = {"val": None}

        def _find_settled():
            ms = self.app.inspector.find_widgets(
                cls=cls,
                text_contains=text_contains,
                window_title_contains=window_title_contains,
                visible_only=True,
            )
            if len(ms) <= index:
                last_rect["val"] = None
                return None
            w = ms[index]
            cur_r = tuple(w.get("rect") or ())
            if cur_r == last_rect["val"] and len(cur_r) == 4 and cur_r[2] > 1 and cur_r[3] > 1:
                return w
            last_rect["val"] = cur_r
            _time.sleep(settle_delay)
            return None

        widget = self.wait_until(_find_settled, timeout=timeout, desc=f"widget cls={cls} text={text_contains}")
        cx, cy = self.app.inspector.center_of(widget["rect"])
        self.click_at(cx, cy, button=button)
        self._record("click_widget", f"cls={widget.get('cls')} text={widget.get('text')!r} at ({cx},{cy})")
        return widget

    def click_notebook_tab(
        self,
        tab_text_contains: str,
        window_title_contains: Optional[str] = None,
        timeout: float = 6.0,
        settle_delay: float = 0.08,
    ) -> dict:
        import time as _time
        last_rect = {"val": None}

        def _find_tab():
            nbs = self.app.inspector.find_widgets(cls="TNotebook", window_title_contains=window_title_contains)
            for nb in nbs:
                for tab in nb.get("tabs") or []:
                    if tab_text_contains.lower() in str(tab.get("text") or "").lower():
                        cur_r = tuple(tab.get("rect") or ())
                        if cur_r == last_rect["val"] and len(cur_r) == 4 and cur_r[2] > 1 and cur_r[3] > 1:
                            return tab
                        last_rect["val"] = cur_r
                        _time.sleep(settle_delay)
                        return None
            last_rect["val"] = None
            return None

        tab = self.wait_until(_find_tab, timeout=timeout, desc=f"notebook tab {tab_text_contains!r}")
        cx, cy = self.app.inspector.center_of(tab["rect"])
        self.click_at(cx, cy)

        def _is_tab_selected() -> bool:
            nbs = self.app.inspector.find_widgets(cls="TNotebook", window_title_contains=window_title_contains)
            for nb in nbs:
                for t in nb.get("tabs") or []:
                    if tab_text_contains.lower() in str(t.get("text") or "").lower() and t.get("selected"):
                        return True
            return False

        sel_deadline = _time.monotonic() + 0.35
        while _time.monotonic() < sel_deadline:
            if _is_tab_selected():
                break
            _time.sleep(0.05)
        else:
            last_rect["val"] = None
            tab = self.wait_until(_find_tab, timeout=2.0, desc=f"notebook tab retry {tab_text_contains!r}")
            cx, cy = self.app.inspector.center_of(tab["rect"])
            self.click_at(cx, cy)

        self._record("click_notebook_tab", f"{tab.get('text')!r} at ({cx},{cy})")
        return tab

    def select_combobox_option(self, combo_widget: dict, steps_down: int = 1) -> None:
        cx, cy = self.app.inspector.center_of(combo_widget["rect"])
        self.click_at(cx, cy)
        self.wait(0.1)
        for _ in range(max(0, int(steps_down))):
            self.press_key("down")
            self.wait(0.05)
        self.press_key("return")
        self._record("select_combobox", f"steps_down={steps_down}")

    def assert_screen_contains(
        self,
        *,
        text_contains: Optional[str] = None,
        window_title_contains: Optional[str] = None,
        min_diff_from: Optional[Path] = None,
        min_diff_ratio: float = 0.005,
        timeout: float = 6.0,
    ) -> dict:
        if text_contains is not None or window_title_contains is not None:
            def _check():
                if window_title_contains:
                    wins = self.app.windows()
                    if any(window_title_contains.lower() in w["title"].lower() for w in wins):
                        if text_contains is None:
                            return wins[0]
                if text_contains is not None:
                    ws = self.app.inspector.find_widgets(
                        text_contains=text_contains,
                        window_title_contains=window_title_contains,
                        visible_only=True,
                    )
                    if ws:
                        return ws[0]
                return None

            res = self.wait_until(_check, timeout=timeout, desc=f"screen contains text={text_contains!r} title={window_title_contains!r}")
        else:
            res = {}

        if min_diff_from is not None:
            cur_img, _ = self.screenshots.capture_pid_window(self.app.pid)
            ratio = self.screenshots.image_diff_ratio(min_diff_from, cur_img)
            if ratio < float(min_diff_ratio):
                raise AssertionError(f"Visual screen diff {ratio:.4f} < required {min_diff_ratio:.4f}")
        return res

    def assert_no_unexpected_dialog(self, allowed_titles: Iterable[str] = ()) -> None:
        wins = self.app.windows()
        allowed = [a.lower() for a in allowed_titles]
        unexpected = []
        for w in wins:
            t_low = w["title"].lower()
            if "d&d omnicompanion" in t_low or "dungeon master" in t_low or "player" in t_low or "giocatore" in t_low:
                continue
            if any(a in t_low for a in allowed):
                continue
            unexpected.append(w["title"])
        if unexpected:
            shot = self.screenshots.annotate_failure(self.app.pid, "unexpected_dialog", f"Unexpected dialogs: {unexpected}")
            self._record("unexpected_dialog", str(unexpected), shot_path=shot)
            raise AssertionError(f"Unexpected dialog windows present: {unexpected}")

    def assert_no_tk_errors(self) -> None:
        errs = self.app.inspector.get_errors()
        if errs:
            shot = self.screenshots.annotate_failure(self.app.pid, "tk_callback_error", errs[-1][:100])
            self._record("tk_error", errs[-1][:200], shot_path=shot)
            raise AssertionError("Unhandled Tkinter callback exceptions:\n" + "\n---\n".join(errs))

    def resize_main_window(
        self,
        width: int,
        height: int,
        x: Optional[int] = None,
        y: Optional[int] = None,
    ) -> dict:
        self._activate()
        res = self.win_mgr.resize_window(self.app, width, height, x=x, y=y)
        aw, ah = res["actual_size"]
        ax, ay = res["rect"][0], res["rect"][1]
        self._record("resize_window", f"req={width}x{height} actual={aw}x{ah}@{ax},{ay}")
        return res
