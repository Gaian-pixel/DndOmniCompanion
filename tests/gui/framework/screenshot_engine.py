"""
Screenshot capture, composition, visual diffing, and diagnostic annotation engine.

Supports PyAutoGUI/ImageGrab on interactive desktops and Win32 PrintWindow
(`PW_RENDERFULLCONTENT=2`) composition across Z-ordered PID windows so screenshots are
100% reliable even when `BitBlt`/`ImageGrab` is restricted by a sandboxed WindowStation.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw

from tests.gui.framework.desktop_driver import ensure_pid_foreground, get_pid_windows, is_windows


PW_RENDERFULLCONTENT = 2


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD),
        ("biWidth", wt.LONG),
        ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


def _capture_hwnd_image(hwnd: int) -> Optional[Image.Image]:
    if not is_windows() or not hwnd:
        return None
    u32 = ctypes.windll.user32
    g32 = ctypes.windll.gdi32
    rect = wt.RECT()
    if not u32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    w = int(rect.right - rect.left)
    h = int(rect.bottom - rect.top)
    if w <= 1 or h <= 1:
        return None

    hdc_win = u32.GetWindowDC(hwnd)
    if not hdc_win:
        return None
    hdc_mem = g32.CreateCompatibleDC(hdc_win)
    hbmp = g32.CreateCompatibleBitmap(hdc_win, w, h)
    old = g32.SelectObject(hdc_mem, hbmp)
    try:
        u32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT)
        bmi = _BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h  # top-down DIB
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0
        buf = ctypes.create_string_buffer(w * h * 4)
        g32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), 0)
        return Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    finally:
        g32.SelectObject(hdc_mem, old)
        g32.DeleteObject(hbmp)
        g32.DeleteDC(hdc_mem)
        u32.ReleaseDC(hwnd, hdc_win)


class ScreenshotEngine:
    """Captures, stores, compares, and annotates application screenshots."""

    def __init__(self, output_dir: Path, capture_mode: str = "auto"):
        mode = str(capture_mode or "auto").strip().lower()
        if mode not in ("auto", "screen_grab", "print_window"):
            raise ValueError(f"Unsupported capture_mode {capture_mode!r}; expected 'auto', 'screen_grab', or 'print_window'")
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.capture_mode = mode
        self.last_capture_method: str = "none"
        self.counter = 0
        self._pid_diag_ports: Dict[int, int] = {}
        self._screen_grab_ok: Optional[bool] = None

    def register_pid_diag_port(self, pid: int, diag_port: int) -> None:
        """Associate a child PID with its in-process diag port for lock-free MainThread captures."""
        self._pid_diag_ports[int(pid)] = int(diag_port)

    def _can_screen_grab(self) -> bool:
        if self._screen_grab_ok is not None:
            return self._screen_grab_ok
        try:
            from PIL import ImageGrab
            im = ImageGrab.grab(bbox=(0, 0, 16, 16), all_screens=True)
            self._screen_grab_ok = bool(im is not None and im.size[0] > 0)
        except Exception:
            self._screen_grab_ok = False
        return self._screen_grab_ok

    @staticmethod
    def _foreground_pid() -> int:
        if not is_windows():
            return 0
        u32 = ctypes.windll.user32
        fg = int(u32.GetForegroundWindow() or 0)
        if not fg:
            return 0
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(fg, ctypes.byref(p))
        return int(p.value)

    @staticmethod
    def _capture_desktop_bbox(bbox: Tuple[int, int, int, int]) -> Image.Image:
        from PIL import ImageGrab
        l, t, r, b = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
        if is_windows():
            u32 = ctypes.windll.user32
            vl = int(u32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
            vt = int(u32.GetSystemMetrics(77))  # SM_YVIRTUALSCREEN
            vw = int(u32.GetSystemMetrics(78) or u32.GetSystemMetrics(0) or 1920)
            vh = int(u32.GetSystemMetrics(79) or u32.GetSystemMetrics(1) or 1080)
            l = max(vl, l)
            t = max(vt, t)
            r = min(vl + vw, r)
            b = min(vt + vh, b)
        r = max(l + 1, r)
        b = max(t + 1, b)
        return ImageGrab.grab(bbox=(l, t, r, b), all_screens=True).convert("RGB")

    def capture_print_window_reference(self, pid: int, include_popups: bool = True) -> Image.Image:
        """Capture window contents via Win32 PrintWindow / MainThread op for screen-grab verification."""
        prev_method = self.last_capture_method
        try:
            img, _ = self._capture_print_window(pid, include_popups=include_popups)
            return img
        finally:
            self.last_capture_method = prev_method

    def _capture_print_window(self, pid: int, include_popups: bool = True) -> Tuple[Image.Image, Tuple[int, int, int, int]]:
        diag_port = self._pid_diag_ports.get(int(pid))
        if diag_port and is_windows():
            import os
            import uuid
            from tests.gui.framework.inspector import AppInspector

            tmp_png = self.output_dir / f"_tmp_cap_{pid}_{uuid.uuid4().hex[:8]}.png"
            try:
                res = AppInspector(diag_port)._query(
                    {"op": "capture_png", "out_path": str(tmp_png), "include_popups": bool(include_popups)},
                    timeout=3.0,
                )
                if res.get("ok") and tmp_png.exists():
                    with Image.open(tmp_png) as im:
                        loaded = im.convert("RGB")
                    try:
                        os.unlink(tmp_png)
                    except OSError:
                        pass
                    b = res.get("bounds") or [0, 0, loaded.width, loaded.height]
                    self.last_capture_method = "win32_print_window"
                    return loaded, (int(b[0]), int(b[1]), int(b[2]), int(b[3]))
            except Exception:
                try:
                    if tmp_png.exists():
                        os.unlink(tmp_png)
                except OSError:
                    pass

        wins = get_pid_windows(pid, include_overlays=False)
        if not wins:
            raise RuntimeError(f"No visible windows found for PID {pid}")
        if not include_popups:
            wins = [wins[0]]

        min_x = min(w["rect"][0] for w in wins)
        min_y = min(w["rect"][1] for w in wins)
        max_x = max(w["rect"][2] for w in wins)
        max_y = max(w["rect"][3] for w in wins)
        canvas_w = max(1, max_x - min_x)
        canvas_h = max(1, max_y - min_y)

        composite = Image.new("RGB", (canvas_w, canvas_h), (15, 17, 23))
        u32 = ctypes.windll.user32 if is_windows() else None
        for w in reversed(wins):
            if u32 is not None and w.get("class_name") != "#32768":
                try:
                    u32.BringWindowToTop(int(w["hwnd"]))
                except Exception:
                    pass
            sub_img = _capture_hwnd_image(w["hwnd"])
            if sub_img is not None:
                composite.paste(sub_img, (w["rect"][0] - min_x, w["rect"][1] - min_y))
        self.last_capture_method = "win32_print_window"
        return composite, (min_x, min_y, max_x, max_y)

    def capture_pid_window(self, pid: int, include_popups: bool = True) -> Tuple[Image.Image, Tuple[int, int, int, int]]:
        """Capture visible windows for `pid` using real desktop screen-grab or Win32 PrintWindow."""
        wins = get_pid_windows(pid, include_overlays=False)
        if wins:
            target_wins = wins if include_popups else [wins[0]]
            bbox = (
                min(w["rect"][0] for w in target_wins),
                min(w["rect"][1] for w in target_wins),
                max(w["rect"][2] for w in target_wins),
                max(w["rect"][3] for w in target_wins),
            )
            if self.capture_mode == "screen_grab":
                if is_windows():
                    ensure_pid_foreground(pid)
                img = self._capture_desktop_bbox(bbox)
                self.last_capture_method = "desktop_screen_grab"
                return img, bbox
            if (
                self.capture_mode == "auto"
                and is_windows()
                and self._foreground_pid() == int(pid)
                and self._can_screen_grab()
            ):
                try:
                    img = self._capture_desktop_bbox(bbox)
                    self.last_capture_method = "desktop_screen_grab"
                    return img, bbox
                except Exception:
                    pass
        elif self.capture_mode == "screen_grab":
            raise RuntimeError(f"No visible windows found for PID {pid}")

        return self._capture_print_window(pid, include_popups=include_popups)

    def capture_region(self, pid: int, bbox: Tuple[int, int, int, int]) -> Image.Image:
        """Capture a specific screen rectangle `[left, top, right, bottom]` within a PID's window."""
        full, (min_x, min_y, _, _) = self.capture_pid_window(pid, include_popups=True)
        crop_box = (
            max(0, int(bbox[0]) - min_x),
            max(0, int(bbox[1]) - min_y),
            min(full.width, int(bbox[2]) - min_x),
            min(full.height, int(bbox[3]) - min_y),
        )
        return full.crop(crop_box)

    def save_screenshot(
        self,
        pid: int,
        name: str,
        marker_xy: Optional[Tuple[int, int]] = None,
        highlight_rect: Optional[Tuple[int, int, int, int]] = None,
        highlight_color: str = "#2ECC71",
    ) -> Path:
        self.counter += 1
        img, (ox, oy, _, _) = self.capture_pid_window(pid, include_popups=True)
        if marker_xy or highlight_rect:
            draw = ImageDraw.Draw(img)
            if highlight_rect:
                x, y, w, h = highlight_rect
                draw.rectangle([x - ox, y - oy, x + w - ox, y + h - oy], outline=highlight_color, width=3)
            if marker_xy:
                mx, my = marker_xy[0] - ox, marker_xy[1] - oy
                draw.ellipse([mx - 7, my - 7, mx + 7, my + 7], outline="#F59E0B", width=2)
                draw.line([mx - 10, my, mx + 10, my], fill="#F59E0B", width=1)
                draw.line([mx, my - 10, mx, my + 10], fill="#F59E0B", width=1)

        safe_name = "".join(c if (c.isalnum() or c in "-_") else "_" for c in name).strip("_") or "shot"
        ts = datetime.now().strftime("%H%M%S")
        out_path = self.output_dir / f"{self.counter:03d}_{ts}_{safe_name}.png"
        img.save(out_path, format="PNG")
        return out_path

    @staticmethod
    def _draw_failure_overlay(
        img: Image.Image,
        label: str,
        rect: Optional[Tuple[int, int, int, int]] = None,
        offset_xy: Tuple[int, int] = (0, 0),
    ) -> Image.Image:
        out = img.copy()
        draw = ImageDraw.Draw(out)
        ox, oy = offset_xy
        if rect:
            x, y, w, h = rect
            draw.rectangle([x - ox, y - oy, x + w - ox, y + h - oy], outline="#EF4444", width=4)
        draw.rectangle([0, 0, out.width, 26], fill="#7F1D1D")
        draw.text((8, 6), f"FAIL: {label[:120]}", fill="#FFFFFF")
        return out

    @classmethod
    def annotate_image_file(
        cls,
        path_or_img,
        label: str,
        highlight_rect: Optional[Tuple[int, int, int, int]] = None,
        out_path: Optional[Path] = None,
    ) -> Path:
        """Annotate an existing PNG or PIL image with a failure banner and optional highlight box."""
        img = Image.open(path_or_img).convert("RGB") if not isinstance(path_or_img, Image.Image) else path_or_img.convert("RGB")
        out = cls._draw_failure_overlay(img, label, rect=highlight_rect, offset_xy=(0, 0))
        dest = Path(out_path) if out_path else (
            Path(path_or_img).with_name(f"{Path(path_or_img).stem}_FAIL.png")
            if not isinstance(path_or_img, Image.Image)
            else Path("failure_annotated.png")
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        out.save(dest, format="PNG")
        return dest

    def annotate_failure(
        self,
        pid: int,
        name: str,
        label: str,
        rect: Optional[Tuple[int, int, int, int]] = None,
    ) -> Path:
        """Save a failure screenshot with a red annotation box and caption banner."""
        self.counter += 1
        img, (ox, oy, _, _) = self.capture_pid_window(pid, include_popups=True)
        out = self._draw_failure_overlay(img, label, rect=rect, offset_xy=(ox, oy))
        safe_name = "".join(c if (c.isalnum() or c in "-_") else "_" for c in name).strip("_") or "fail"
        out_path = self.output_dir / f"{self.counter:03d}_FAIL_{safe_name}.png"
        out.save(out_path, format="PNG")
        return out_path

    @staticmethod
    def image_diff_ratio(path_or_img_a, path_or_img_b, threshold: int = 12) -> float:
        """Compute fraction of pixels differing by more than `threshold` RGB units."""
        img_a = Image.open(path_or_img_a).convert("RGB") if not isinstance(path_or_img_a, Image.Image) else path_or_img_a.convert("RGB")
        img_b = Image.open(path_or_img_b).convert("RGB") if not isinstance(path_or_img_b, Image.Image) else path_or_img_b.convert("RGB")
        if img_a.size != img_b.size:
            return 1.0
        arr_a = np.asarray(img_a, dtype=np.int16)
        arr_b = np.asarray(img_b, dtype=np.int16)
        diff = np.abs(arr_a - arr_b).max(axis=2) > int(threshold)
        return float(np.mean(diff))

    @staticmethod
    def non_black_ratio(path_or_img) -> float:
        img = Image.open(path_or_img).convert("RGB") if not isinstance(path_or_img, Image.Image) else path_or_img.convert("RGB")
        arr = np.asarray(img, dtype=np.uint8)
        return float(np.mean(arr.max(axis=2) > 8))

    @staticmethod
    def perceptual_hash(path_or_img, size: int = 8) -> str:
        """Compute a compact 64-bit difference hash (dHash) for screen state deduplication."""
        img = Image.open(path_or_img).convert("L") if not isinstance(path_or_img, Image.Image) else path_or_img.convert("L")
        small = img.resize((size + 1, size), Image.Resampling.BILINEAR)
        arr = np.asarray(small, dtype=np.int16)
        bits = (arr[:, 1:] > arr[:, :-1]).flatten()
        val = 0
        for b in bits:
            val = (val << 1) | int(bool(b))
        return f"{val:016x}"

    @staticmethod
    def contains_dominant_color(
        path_or_img,
        target_rgb: Tuple[int, int, int],
        tolerance: int = 28,
        min_pixels: int = 10,
    ) -> Dict[str, object]:
        img = Image.open(path_or_img).convert("RGB") if not isinstance(path_or_img, Image.Image) else path_or_img.convert("RGB")
        arr = np.asarray(img, dtype=np.int16)
        t = np.array(target_rgb, dtype=np.int16)
        mask = np.abs(arr - t).max(axis=2) <= int(tolerance)
        cnt = int(np.sum(mask))
        return {"matched": cnt >= int(min_pixels), "pixel_count": cnt}

    @staticmethod
    def region_contrast_std(
        path_or_img,
        rect_xywh: Tuple[int, int, int, int],
    ) -> float:
        """Return pixel intensity std-dev inside `(x, y, w, h)` (0.0 for flat/blank regions)."""
        img = Image.open(path_or_img).convert("RGB") if not isinstance(path_or_img, Image.Image) else path_or_img.convert("RGB")
        x, y, w, h = (int(v) for v in rect_xywh)
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(img.width, x + max(0, w))
        y1 = min(img.height, y + max(0, h))
        if x1 <= x0 or y1 <= y0:
            return 0.0
        arr = np.asarray(img.crop((x0, y0, x1, y1)), dtype=np.float32)
        return float(arr.std()) if arr.size else 0.0

    @staticmethod
    def inspect_widget_clipping(
        node: dict,
        container_bounds: Optional[Tuple[int, int, int, int]] = None,
        tolerance_px: int = 4,
    ) -> Dict[str, object]:
        """
        Check whether a widget node is unmapped, compressed below requested geometry,
        or overflowing a `(left, top, right, bottom)` container boundary.
        """
        rx, ry, aw, ah = (int(v) for v in (node.get("rect") or [0, 0, 0, 0]))
        rw, rh = (int(v) for v in (node.get("req_size") or [0, 0]))
        mapped = bool(node.get("mapped", False))
        reasons = []
        if not mapped or aw <= 1 or ah <= 1:
            reasons.append(f"unmapped_or_collapsed(mapped={mapped}, size={aw}x{ah})")
        if rw > 0 and aw < (rw - int(tolerance_px)):
            reasons.append(f"width_clipped({aw} < req {rw})")
        if rh > 0 and ah < (rh - int(tolerance_px)):
            reasons.append(f"height_clipped({ah} < req {rh})")
        if container_bounds and len(container_bounds) == 4 and mapped and aw > 1:
            cl, ct, cr, cb = (int(v) for v in container_bounds)
            if rx < cl - int(tolerance_px):
                reasons.append(f"left_overflow({rx} < {cl})")
            if ry < ct - int(tolerance_px):
                reasons.append(f"top_overflow({ry} < {ct})")
            if (rx + aw) > (cr + int(tolerance_px)):
                reasons.append(f"right_overflow({rx + aw} > {cr})")
            if (ry + ah) > (cb + int(tolerance_px)):
                reasons.append(f"bottom_overflow({ry + ah} > {cb})")
        return {
            "clipped": bool(reasons),
            "reasons": reasons,
            "actual_size": [aw, ah],
            "req_size": [rw, rh],
            "mapped": mapped,
        }
