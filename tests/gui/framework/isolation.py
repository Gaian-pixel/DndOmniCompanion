"""
Isolated execution environment for autonomous desktop GUI tests.

Guarantees that real user data (`client_data/`, `campaigns/`, `manuals/`) is never read
or mutated by test subprocesses, allocates ephemeral TCP/UDP ports, and injects a
read-only diagnostic endpoint into child Tkinter processes without modifying production
repository files.
"""

from __future__ import annotations

import os
import shutil
import socket
import tempfile
from pathlib import Path
from typing import Dict, Optional


REPO_ROOT = Path(__file__).resolve().parents[3]


def find_free_tcp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def find_free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


_SITECUSTOMIZE_CODE = r'''"""Test-only bootstrap injected via PYTHONPATH for isolated GUI test subprocesses."""

from __future__ import annotations

import importlib.abc
import json
import os
import queue
import socket
import sys
import threading
import time
import traceback


_WRITABLE_DIR = os.environ.get("DND_GUI_TEST_WRITABLE_DIR", "")
_TCP_PORT = int(os.environ.get("DND_GUI_TEST_TCP_PORT", "0") or 0)
_UDP_PORT = int(os.environ.get("DND_GUI_TEST_UDP_PORT", "0") or 0)
_DIAG_PORT = int(os.environ.get("DND_GUI_TEST_DIAG_PORT", "0") or 0)

if os.name == "nt" and os.environ.get("DND_GUI_TEST_DPI_AWARE", "1") == "1":
    try:
        import ctypes as _ct_dpi
        if hasattr(_ct_dpi.windll.user32, "SetProcessDpiAwarenessContext"):
            _ct_dpi.windll.user32.SetProcessDpiAwarenessContext(_ct_dpi.c_ssize_t(-2))
        else:
            _ct_dpi.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

_roots = []
_tk_errors = []
_diag_queue = queue.Queue()
_diag_started = False


def _patch_file_utils(mod):
    if _WRITABLE_DIR:
        wdir = os.path.abspath(_WRITABLE_DIR)
        mod.get_writable_dir = lambda: wdir


def _patch_campaign(mod):
    if _WRITABLE_DIR:
        cdir = os.path.join(os.path.abspath(_WRITABLE_DIR), "campaigns")
        os.makedirs(cdir, exist_ok=True)
        mod.DEFAULT_CAMPAIGNS_DIR = cdir
        if hasattr(mod, "get_available_campaigns"):
            mod.get_available_campaigns.__defaults__ = (cdir,)
        if hasattr(mod, "create_sample_starter_campaign"):
            mod.create_sample_starter_campaign.__defaults__ = (None,)


def _patch_campaign_editor_ui(mod):
    if _WRITABLE_DIR:
        cdir = os.path.join(os.path.abspath(_WRITABLE_DIR), "campaigns")
        os.makedirs(cdir, exist_ok=True)
        mod.DEFAULT_CAMPAIGNS_DIR = cdir


def _patch_server_network(mod):
    if _TCP_PORT > 0 and not getattr(mod, "_dnd_gui_test_patched", False):
        orig_init = mod.Server.__init__

        def _wrapped_init(self, host, port, gui_queue, session_password=""):
            if int(port or 0) == 5000:
                port = _TCP_PORT
                host = "127.0.0.1"
            return orig_init(self, host, port, gui_queue, session_password=session_password)

        mod.Server.__init__ = _wrapped_init
        mod._dnd_gui_test_patched = True


def _patch_voice_server(mod):
    if _UDP_PORT > 0 and not getattr(mod, "_dnd_gui_test_patched", False):
        orig_init = mod.VoiceServer.__init__

        def _wrapped_init(self, host="0.0.0.0", port=53912):
            if int(port or 0) == 53912:
                port = _UDP_PORT
                host = "127.0.0.1"
            return orig_init(self, host, port)

        mod.VoiceServer.__init__ = _wrapped_init
        mod._dnd_gui_test_patched = True


def _patch_voice_client(mod):
    if _UDP_PORT > 0 and not getattr(mod, "_dnd_gui_test_patched", False):
        orig_init = mod.VoiceClient.__init__

        def _wrapped_init(self, host="127.0.0.1", port=53912):
            if int(port or 0) == 53912:
                port = _UDP_PORT
            return orig_init(self, host, port)

        mod.VoiceClient.__init__ = _wrapped_init
        mod._dnd_gui_test_patched = True


def _patch_dm_gui(mod):
    if _WRITABLE_DIR and not getattr(mod, "_dnd_gui_test_patched", False):
        orig_resolve = getattr(mod.DM_GUI, "_resolve_autosave_path", None)
        if orig_resolve is not None:
            def _isolated_autosave(self):
                return os.path.join(os.path.abspath(_WRITABLE_DIR), "client_data", "dm_session_autosave.json")
            mod.DM_GUI._resolve_autosave_path = _isolated_autosave
        mod._dnd_gui_test_patched = True


def _collect_live_dm_client_objects():
    """Find live DM_GUI / ClientGUI / top frame instances attached to roots (read-only inspection)."""
    objs = {"dm": None, "client": None, "frames": []}
    for r in list(_roots):
        try:
            if not r.winfo_exists():
                continue
        except Exception:
            continue
        # Search bound callbacks/children attributes cleanly via child widget refs where set
        for attr_root in (r,):
            d = getattr(attr_root, "__dict__", {})
            for v in d.values():
                cname = type(v).__name__
                if cname == "DM_GUI":
                    objs["dm"] = v
                elif cname == "ClientGUI":
                    objs["client"] = v
    # Also inspect tk_vars / command targets? Better: wrap DM_GUI.__init__ / ClientGUI.__init__ on import to hold weakrefs!
    return objs


_APP_REFS = {"dm": None, "client": None, "dialogs": []}


def _patch_track_init(mod, cls_name, role_key):
    cls = getattr(mod, cls_name, None)
    if cls is None or getattr(mod, f"_dnd_track_{cls_name}", False):
        return
    orig_init = cls.__init__

    def _wrapped(self, *args, **kwargs):
        res = orig_init(self, *args, **kwargs)
        _APP_REFS[role_key] = self
        return res

    cls.__init__ = _wrapped
    setattr(mod, f"_dnd_track_{cls_name}", True)


def _safe_hwnd(widget):
    try:
        wid = int(widget.winfo_id())
        import ctypes
        parent = int(ctypes.windll.user32.GetParent(wid) or 0)
        return parent or wid
    except Exception:
        try:
            return int(widget.winfo_id())
        except Exception:
            return 0


def _read_widget_node(w, is_top: bool = False):
    cls = ""
    py_cls = type(w).__name__
    try:
        cls = w.winfo_class()
    except Exception:
        pass
    try:
        mapped = bool(w.winfo_ismapped())
    except Exception:
        mapped = False
    try:
        rx, ry = int(w.winfo_rootx()), int(w.winfo_rooty())
        rw, rh = int(w.winfo_width()), int(w.winfo_height())
    except Exception:
        rx = ry = rw = rh = 0
    try:
        req_w, req_h = int(w.winfo_reqwidth()), int(w.winfo_reqheight())
    except Exception:
        req_w = req_h = 0

    text_val = ""
    if cls not in ("Entry", "TEntry", "Combobox", "TCombobox", "Spinbox", "TSpinbox", "Text"):
        for opt in ("text", "label"):
            try:
                val = w.cget(opt)
                if val is not None:
                    text_val = str(val)
                    break
            except Exception:
                pass

    bg_val = ""
    fg_val = ""
    for opt in ("bg", "background"):
        try:
            v = w.cget(opt)
            if v:
                bg_val = str(v)
                break
        except Exception:
            pass
    for opt in ("fg", "foreground"):
        try:
            v = w.cget(opt)
            if v:
                fg_val = str(v)
                break
        except Exception:
            pass

    if not is_top and not mapped:
        return {
            "path": str(w),
            "cls": cls,
            "py_cls": py_cls,
            "text": text_val,
            "value": None,
            "state": "",
            "bg": bg_val,
            "fg": fg_val,
            "mapped": False,
            "visible": False,
            "rect": [rx, ry, rw, rh],
            "req_size": [req_w, req_h],
            "children": [],
        }

    val_str = None
    try:
        if cls in ("Entry", "TEntry", "Combobox", "TCombobox", "Spinbox", "TSpinbox"):
            val_str = str(w.get())
        elif cls == "Text":
            val_str = str(w.get("1.0", "end-1c"))
    except Exception:
        pass

    state_str = ""
    try:
        st = w.cget("state")
        state_str = str(st)
    except Exception:
        pass

    node = {
        "path": str(w),
        "cls": cls,
        "py_cls": py_cls,
        "text": text_val,
        "value": val_str,
        "state": state_str,
        "bg": bg_val,
        "fg": fg_val,
        "mapped": mapped,
        "visible": bool(mapped and rw > 1 and rh > 1),
        "rect": [rx, ry, rw, rh],
        "req_size": [req_w, req_h],
    }

    # Special read-only enrichments for interactive containers
    if cls == "TNotebook":
        tabs = []
        try:
            cur_idx = int(w.index("current"))
        except Exception:
            cur_idx = -1
        try:
            count = int(w.index("end"))
        except Exception:
            count = 0
        # Scan x across top tab bar (~y=10) via Tk `identify tab x y`
        tab_bounds = {}
        try:
            max_w = max(2, rw)
            for sx in range(4, max_w, 6):
                ident = w.tk.call(w._w, "identify", "tab", sx, 12)
                if ident != "":
                    ti = int(ident)
                    if ti not in tab_bounds:
                        tab_bounds[ti] = [sx, sx]
                    else:
                        tab_bounds[ti][1] = sx
        except Exception:
            pass
        for ti in range(count):
            t_txt = ""
            try:
                t_txt = str(w.tab(ti, "text"))
            except Exception:
                pass
            b = tab_bounds.get(ti)
            if b:
                t_rect = [rx + b[0], ry + 2, max(12, b[1] - b[0] + 6), 24]
            else:
                t_rect = [rx + 4 + ti * 80, ry + 2, 76, 24]
            tabs.append({"index": ti, "text": t_txt, "selected": (ti == cur_idx), "rect": t_rect})
        node["tabs"] = tabs

    elif cls == "Treeview":
        items = []
        try:
            sel = set(w.selection())
        except Exception:
            sel = set()
        try:
            for iid in list(w.get_children())[:100]:
                try:
                    bb = w.bbox(iid)
                except Exception:
                    bb = ()
                vals = []
                try:
                    vals = [str(v) for v in (w.item(iid, "values") or ())]
                except Exception:
                    pass
                txt = ""
                try:
                    txt = str(w.item(iid, "text") or "")
                except Exception:
                    pass
                item_rect = [rx + int(bb[0]), ry + int(bb[1]), int(bb[2]), int(bb[3])] if bb and len(bb) == 4 else None
                items.append({"iid": str(iid), "text": txt, "values": vals, "selected": (iid in sel), "rect": item_rect})
        except Exception:
            pass
        node["items"] = items

    elif cls == "Listbox":
        items = []
        try:
            sel = set(w.curselection())
        except Exception:
            sel = set()
        try:
            cnt = int(w.size())
            for i in range(min(cnt, 100)):
                bb = w.bbox(i)
                item_rect = [rx + int(bb[0]), ry + int(bb[1]), int(bb[2]), int(bb[3])] if bb and len(bb) == 4 else None
                items.append({"index": i, "text": str(w.get(i)), "selected": (i in sel), "rect": item_rect})
        except Exception:
            pass
        node["items"] = items

    elif hasattr(w, "_token_screen_geometry") and hasattr(w, "hex_layout"):
        node["is_hex_canvas"] = True
        try:
            from common.hex_utils import Hex
            zl = float(getattr(w, "zoom_level", 1.0))
            px_off = float(getattr(w, "pan_offset_x", 0.0))
            py_off = float(getattr(w, "pan_offset_y", 0.0))
            cur_map = getattr(w, "current_map", None) or {}
            node["grid_type"] = cur_map.get("grid_type", getattr(getattr(w, "hex_layout", None), "grid_type", "hex"))
            node["zoom_scale"] = zl
            node["pan_x"] = px_off
            node["pan_y"] = py_off
            node["current_target_name"] = getattr(w, "current_target_name", None)
            toks = {}
            for tname, tinfo in (getattr(w, "players_data", None) or {}).items():
                pos = tinfo.get("position")
                if pos and len(pos) >= 2 and getattr(w, "hex_layout", None):
                    sx, _sy, tok_y, _rad, _sm, _el = w._token_screen_geometry(tinfo)
                    toks[tname] = {
                        "pos": list(pos),
                        "screen_xy": [int(round(rx + sx)), int(round(ry + tok_y))],
                        "hp": tinfo.get("hp"),
                        "max_hp": tinfo.get("max_hp"),
                        "conditions": list(tinfo.get("conditions") or []),
                    }
            node["tokens"] = toks
            sample_hexes = {}
            for h_obj in list(getattr(w, "hexes", []) or [])[:40]:
                try:
                    cx, cy = w.hex_layout.hex_to_pixel(h_obj)
                    sx = cx * zl + px_off
                    sy = cy * zl + py_off
                    if 4 <= sx < rw - 4 and 4 <= sy < rh - 4:
                        sample_hexes[f"{h_obj.q},{h_obj.r}"] = [int(round(rx + sx)), int(round(ry + sy))]
                except Exception:
                    pass
            node["sample_hexes"] = sample_hexes
        except Exception:
            pass

    children_out = []
    try:
        import tkinter as tk
        for ch in w.winfo_children():
            if isinstance(ch, tk.Toplevel):
                continue
            children_out.append(_read_widget_node(ch))
    except Exception:
        pass
    node["children"] = children_out
    return node


def _handle_diag_op(cmd):
    op = cmd.get("op", "ping")
    if op == "ping":
        alive = any(bool(r.winfo_exists()) for r in _roots) if _roots else False
        return {"ok": True, "alive": alive, "errors": list(_tk_errors)}

    if op == "errors":
        return {"ok": True, "errors": list(_tk_errors)}

    if op == "snapshot":
        import tkinter as tk
        windows = []
        seen_wins = set()
        def _collect_toplevels(parent, out_list):
            try:
                for ch in parent.winfo_children():
                    if isinstance(ch, tk.Toplevel):
                        try:
                            if ch.winfo_exists() and str(ch) not in seen_wins and not bool(ch.overrideredirect()):
                                seen_wins.add(str(ch))
                                out_list.append(ch)
                        except Exception:
                            pass
                    _collect_toplevels(ch, out_list)
            except Exception:
                pass
        for r in list(_roots):
            try:
                if not r.winfo_exists():
                    continue
            except Exception:
                continue
            win_list = [r]
            seen_wins.add(str(r))
            _collect_toplevels(r, win_list)
            for w in win_list:
                try:
                    title = str(w.title())
                    st = str(w.state())
                    rx, ry = int(w.winfo_rootx()), int(w.winfo_rooty())
                    rw, rh = int(w.winfo_width()), int(w.winfo_height())
                    windows.append({
                        "path": str(w),
                        "is_root": (w is r),
                        "title": title,
                        "state": st,
                        "hwnd": _safe_hwnd(w),
                        "rect": [rx, ry, rw, rh],
                        "tree": _read_widget_node(w, is_top=True),
                    })
                except Exception as exc:
                    windows.append({"error": str(exc)})
        return {"ok": True, "windows": windows, "errors": list(_tk_errors)}

    if op == "capture_png":
        import ctypes
        import ctypes.wintypes as wt
        from PIL import Image

        out_path = str(cmd.get("out_path") or "")
        if not out_path:
            return {"ok": False, "error": "missing_out_path"}
        include_popups = bool(cmd.get("include_popups", True))
        my_pid = os.getpid()
        u32 = ctypes.windll.user32
        g32 = ctypes.windll.gdi32
        ignored_cls = {"SysShadow", "IME", "MSCTFIME UI", "tooltips_class32", "UAC_InputIndicatorOverlayWnd"}
        wins = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def _enum_cb(hwnd, _lp):
            if not u32.IsWindowVisible(hwnd):
                return True
            p = wt.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if int(p.value) != my_pid:
                return True
            cbuf = ctypes.create_unicode_buffer(128)
            u32.GetClassNameW(hwnd, cbuf, 128)
            cls_name = cbuf.value
            if cls_name in ignored_cls:
                return True
            rc = wt.RECT()
            u32.GetWindowRect(hwnd, ctypes.byref(rc))
            ww = int(rc.right - rc.left)
            wh = int(rc.bottom - rc.top)
            if ww <= 1 or wh <= 1:
                return True
            if cls_name != "#32768":
                style = int(u32.GetWindowLongW(hwnd, -16))
                if (style & 0x80000000) != 0 and (style & 0x00C00000) == 0:
                    return True
            wins.append({"hwnd": int(hwnd), "rect": (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)), "size": (ww, wh)})
            return True

        u32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
        if not wins:
            return {"ok": False, "error": "no_visible_windows"}
        if not include_popups:
            wins = [max(wins, key=lambda w: w["size"][0] * w["size"][1])]

        min_x = min(w["rect"][0] for w in wins)
        min_y = min(w["rect"][1] for w in wins)
        max_x = max(w["rect"][2] for w in wins)
        max_y = max(w["rect"][3] for w in wins)
        comp = Image.new("RGB", (max(1, max_x - min_x), max(1, max_y - min_y)), (15, 17, 23))

        class _BMIH(ctypes.Structure):
            _fields_ = [
                ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
            ]

        for w in reversed(wins):
            hwnd = w["hwnd"]
            ww, wh = w["size"]
            hdc_win = u32.GetWindowDC(hwnd)
            if not hdc_win:
                continue
            hdc_mem = g32.CreateCompatibleDC(hdc_win)
            hbmp = g32.CreateCompatibleBitmap(hdc_win, ww, wh)
            old = g32.SelectObject(hdc_mem, hbmp)
            try:
                u32.PrintWindow(hwnd, hdc_mem, 2)
                bmi = _BMIH()
                bmi.biSize = ctypes.sizeof(_BMIH)
                bmi.biWidth = ww
                bmi.biHeight = -wh
                bmi.biPlanes = 1
                bmi.biBitCount = 32
                bmi.biCompression = 0
                buf = ctypes.create_string_buffer(ww * wh * 4)
                g32.GetDIBits(hdc_mem, hbmp, 0, wh, buf, ctypes.byref(bmi), 0)
                sub = Image.frombuffer("RGBA", (ww, wh), buf, "raw", "BGRA", 0, 1).convert("RGB")
                comp.paste(sub, (w["rect"][0] - min_x, w["rect"][1] - min_y))
            finally:
                g32.SelectObject(hdc_mem, old)
                g32.DeleteObject(hbmp)
                g32.DeleteDC(hdc_mem)
                u32.ReleaseDC(hwnd, hdc_win)

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        comp.save(out_path, format="PNG")
        return {"ok": True, "bounds": [min_x, min_y, max_x, max_y]}

    if op == "canvas_hex_pos":
        q = int(cmd.get("q", 0))
        r_coord = int(cmd.get("r", 0))
        matches = []
        def _find_canvases(w):
            if hasattr(w, "_token_screen_geometry") and hasattr(w, "hex_layout") and getattr(w, "hex_layout", None):
                try:
                    if w.winfo_ismapped():
                        from common.hex_utils import Hex
                        zl = float(getattr(w, "zoom_level", 1.0))
                        px_off = float(getattr(w, "pan_offset_x", 0.0))
                        py_off = float(getattr(w, "pan_offset_y", 0.0))
                        rx, ry = int(w.winfo_rootx()), int(w.winfo_rooty())
                        cx, cy = w.hex_layout.hex_to_pixel(Hex(q, r_coord))
                        sx = cx * zl + px_off
                        sy = cy * zl + py_off
                        matches.append({
                            "path": str(w),
                            "screen_xy": [int(round(rx + sx)), int(round(ry + sy))],
                            "local_xy": [int(round(sx)), int(round(sy))],
                            "zoom_scale": zl,
                            "pan_x": px_off,
                            "pan_y": py_off,
                        })
                except Exception:
                    pass
            try:
                for ch in w.winfo_children():
                    _find_canvases(ch)
            except Exception:
                pass
        for root_w in list(_roots):
            _find_canvases(root_w)
        return {"ok": True, "canvases": matches}

    if op == "app_state":
        out = {"dm": None, "client": None, "errors": list(_tk_errors)}
        dm = _APP_REFS.get("dm")
        if dm is not None:
            try:
                gs = dm.server.game_state
                with gs.lock:
                    cur_p = gs.get_current_turn_player()
                    cmap = gs.current_map or {}
                    out["dm"] = {
                        "combat_active": bool(gs.combat_active),
                        "round_number": int(gs.round_number),
                        "turn_index": int(gs.turn_index),
                        "current_turn": cur_p.name if cur_p else None,
                        "grid_type": cmap.get("grid_type", "hex"),
                        "fow_enabled": bool(cmap.get("fow_enabled", False)),
                        "weather": getattr(gs, "weather", ""),
                        "active_aoes": list(getattr(gs, "active_aoes", []) or []),
                        "players": {
                            p.name: {
                                "hp": p.hp,
                                "max_hp": p.max_hp,
                                "position": list(p.position) if p.position else None,
                                "conditions": list(p.conditions or []),
                                "initiative": p.initiative,
                                "is_party_member": bool(getattr(p, "is_party_member", False)),
                                "has_conn": getattr(p, "conn", None) is not None,
                            }
                            for p in gs.players
                        },
                        "chat_tail": [str(x) for x in (getattr(dm, "chat_history", None) or [])[-12:]],
                    }
            except Exception as exc:
                out["dm_error"] = str(exc)

        cli = _APP_REFS.get("client")
        if cli is not None:
            try:
                ac = getattr(cli, "active_character", None)
                mt_stack = []
                try:
                    mt = threading.main_thread()
                    fr = sys._current_frames().get(mt.ident)
                    if fr is not None:
                        mt_stack = traceback.format_stack(fr)[-3:]
                except Exception:
                    pass
                out["client"] = {
                    "name": getattr(cli, "name", None),
                    "is_connected": bool(getattr(cli, "is_connected", False)),
                    "queue_size": int(cli.gui_queue.qsize()) if getattr(cli, "gui_queue", None) is not None else -1,
                    "main_stack": mt_stack,
                    "combat_active": bool(getattr(cli, "combat_active", False)),
                    "round_number": int(getattr(cli, "round_number", 0) or 0),
                    "current_turn": getattr(cli, "current_turn_player", None),
                    "my_turn": bool(getattr(cli, "my_turn", False)),
                    "active_char_name": getattr(ac, "name", None) if ac else None,
                    "players": {
                        pn: {
                            "hp": pd.get("hp"),
                            "max_hp": pd.get("max_hp"),
                            "position": list(pd.get("position")) if pd.get("position") else None,
                            "conditions": list(pd.get("conditions") or []),
                        }
                        for pn, pd in (getattr(cli, "players_data", None) or {}).items()
                    },
                    "grid_type": (getattr(cli, "local_map_data", None) or {}).get("grid_type", "hex"),
                    "weather": getattr(cli, "current_weather", ""),
                }
            except Exception as exc:
                out["client_error"] = str(exc)
        return {"ok": True, "state": out}

    return {"ok": False, "error": f"Unknown diag op: {op}"}


def _start_diag_server_once():
    global _diag_started
    if _diag_started or _DIAG_PORT <= 0:
        return
    _diag_started = True

    def _serve():
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", _DIAG_PORT))
        srv.listen(16)

        def _handle_conn(conn):
            try:
                conn.settimeout(7.0)
                buf = b""
                while b"\n" not in buf and len(buf) < 65536:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                line = buf.split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
                cmd = json.loads(line) if line else {"op": "ping"}
                if cmd.get("op") in ("app_state", "errors"):
                    resp = _handle_diag_op(cmd)
                else:
                    ev = threading.Event()
                    box = {}
                    _diag_queue.put((cmd, ev, box))
                    if not ev.wait(timeout=6.0):
                        resp = {"ok": False, "error": "tk_main_thread_timeout"}
                    else:
                        resp = box.get("resp", {"ok": False, "error": "empty_diag_response"})
                conn.sendall((json.dumps(resp, ensure_ascii=False) + "\n").encode("utf-8"))
            except Exception as exc:
                try:
                    conn.sendall((json.dumps({"ok": False, "error": str(exc)}) + "\n").encode("utf-8"))
                except Exception:
                    pass
            finally:
                try:
                    conn.close()
                except Exception:
                    pass

        while True:
            try:
                conn, _ = srv.accept()
            except Exception:
                break
            threading.Thread(target=_handle_conn, args=(conn,), daemon=True).start()

    threading.Thread(target=_serve, daemon=True, name="GuiTestDiagServer").start()


def _pump_diag_on_root(root):
    try:
        if not root.winfo_exists():
            return
    except Exception:
        return
    while True:
        try:
            cmd, ev, box = _diag_queue.get_nowait()
        except queue.Empty:
            break
        try:
            box["resp"] = _handle_diag_op(cmd)
        except Exception as exc:
            box["resp"] = {"ok": False, "error": str(exc), "trace": traceback.format_exc()}
        finally:
            ev.set()
    try:
        if root.winfo_exists():
            root.after(20, lambda: _pump_diag_on_root(root))
    except Exception:
        pass


def _patch_tkinter(mod):
    if getattr(mod, "_dnd_gui_test_patched", False):
        return
    orig_tk_init = mod.Tk.__init__

    def _wrapped_tk_init(self, *args, **kwargs):
        orig_tk_init(self, *args, **kwargs)
        _roots.append(self)

        def _report_exc(exc, val, tb):
            txt = "".join(traceback.format_exception(exc, val, tb))
            _tk_errors.append(txt)
            sys.__stderr__.write(txt)

        self.report_callback_exception = _report_exc
        _start_diag_server_once()
        self.after(20, lambda: _pump_diag_on_root(self))

    mod.Tk.__init__ = _wrapped_tk_init
    mod._dnd_gui_test_patched = True


def _patch_filedialog(mod):
    resp_file = os.environ.get("DND_GUI_TEST_FILEDIALOG_RESPONSE", "")
    if not resp_file:
        return

    def _next_path(*_a, **_kw):
        if os.path.isfile(resp_file):
            try:
                val = open(resp_file, "r", encoding="utf-8").read().strip()
                if val:
                    return val
            except Exception:
                pass
        return ""

    mod.askopenfilename = _next_path
    mod.asksaveasfilename = _next_path
    mod.askdirectory = _next_path


class _PostImportHook(importlib.abc.MetaPathFinder):
    _HOOKS = {
        "common.file_utils": _patch_file_utils,
        "common.campaign": _patch_campaign,
        "server.campaign_editor_ui": _patch_campaign_editor_ui,
        "server.network": _patch_server_network,
        "server.voice_server": _patch_voice_server,
        "client.voice_client": _patch_voice_client,
        "server.dm_gui": lambda m: (_patch_dm_gui(m), _patch_track_init(m, "DM_GUI", "dm")),
        "client.client": lambda m: _patch_track_init(m, "ClientGUI", "client"),
        "tkinter": _patch_tkinter,
        "tkinter.filedialog": _patch_filedialog,
    }

    def __init__(self):
        self._in_hook = False

    def find_spec(self, fullname, path, target=None):
        if self._in_hook or fullname not in self._HOOKS:
            return None
        self._in_hook = True
        try:
            import importlib.util
            spec = importlib.util.find_spec(fullname)
            if spec and spec.loader and not getattr(spec.loader, "_dnd_wrapped", False):
                orig_exec = spec.loader.exec_module

                def _exec(module, _orig=orig_exec, _fn=self._HOOKS[fullname]):
                    _orig(module)
                    try:
                        _fn(module)
                    except Exception:
                        traceback.print_exc()

                spec.loader.exec_module = _exec
                spec.loader._dnd_wrapped = True
            return spec
        finally:
            self._in_hook = False


import sys as _sys
_sys.meta_path.insert(0, _PostImportHook())
'''


class IsolatedGuiEnvironment:
    """Manages an isolated temporary workspace and ports for GUI test subprocesses."""

    def __init__(self, prefix: str = "dnd_gui_test_", language: str = "it"):
        self.prefix = prefix
        self.language = language
        self.root_dir: Optional[Path] = None
        self.writable_dir: Optional[Path] = None
        self.client_data_dir: Optional[Path] = None
        self.campaigns_dir: Optional[Path] = None
        self.bootstrap_dir: Optional[Path] = None
        self.settings_path: Optional[Path] = None
        self.characters_path: Optional[Path] = None
        self.tcp_port: int = 0
        self.udp_port: int = 0

    def __enter__(self) -> "IsolatedGuiEnvironment":
        self.root_dir = Path(tempfile.mkdtemp(prefix=self.prefix)).resolve()
        self.writable_dir = self.root_dir / "writable"
        self.client_data_dir = self.writable_dir / "client_data"
        self.campaigns_dir = self.writable_dir / "campaigns"
        self.bootstrap_dir = self.root_dir / "_bootstrap"
        self.client_data_dir.mkdir(parents=True, exist_ok=True)
        self.campaigns_dir.mkdir(parents=True, exist_ok=True)
        self.bootstrap_dir.mkdir(parents=True, exist_ok=True)

        self.settings_path = self.client_data_dir / "settings.json"
        self.characters_path = self.client_data_dir / "characters.json"
        self.settings_path.write_text(
            f'{{"language": "{self.language}", "distance_unit": "imperial", '
            f'"last_server_ip": "127.0.0.1", "recent_servers": ["127.0.0.1"]}}',
            encoding="utf-8",
        )
        self.characters_path.write_text("[]", encoding="utf-8")

        site_file = self.bootstrap_dir / "sitecustomize.py"
        site_file.write_text(_SITECUSTOMIZE_CODE, encoding="utf-8")

        self.tcp_port = find_free_tcp_port()
        self.udp_port = find_free_udp_port()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.root_dir and self.root_dir.exists():
            shutil.rmtree(self.root_dir, ignore_errors=True)

    def build_subprocess_env(
        self,
        diag_port: int,
        extra_env: Optional[Dict[str, str]] = None,
    ) -> Dict[str, str]:
        assert self.writable_dir and self.bootstrap_dir and self.settings_path and self.characters_path
        env = dict(os.environ)
        existing_pp = env.get("PYTHONPATH", "")
        pp_parts = [str(self.bootstrap_dir), str(REPO_ROOT)]
        if existing_pp:
            pp_parts.append(existing_pp)
        env["PYTHONPATH"] = os.pathsep.join(pp_parts)
        env["DND_MOCK_AUDIO"] = "1"
        env["DND_SETTINGS_PATH"] = str(self.settings_path)
        env["DND_CHARACTERS_PATH"] = str(self.characters_path)
        env["DND_AUTOSAVE_PATH"] = str(self.client_data_dir / "dm_session_autosave.json")
        env["DND_GUI_TEST_WRITABLE_DIR"] = str(self.writable_dir)
        env["DND_GUI_TEST_TCP_PORT"] = str(self.tcp_port)
        env["DND_GUI_TEST_UDP_PORT"] = str(self.udp_port)
        env["DND_GUI_TEST_DIAG_PORT"] = str(diag_port)
        env.setdefault("DND_GUI_TEST_DPI_AWARE", "1")
        if extra_env:
            env.update(extra_env)
        return env

    def seed_characters(self, characters_list: list) -> None:
        import json
        assert self.characters_path is not None
        self.characters_path.write_text(
            json.dumps(characters_list, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def seed_campaign(self, slug: str, campaign_dict: dict, maps: Optional[Dict[str, dict]] = None) -> Path:
        import json
        assert self.campaigns_dir is not None
        camp_dir = self.campaigns_dir / slug
        camp_dir.mkdir(parents=True, exist_ok=True)
        (camp_dir / "campaign.json").write_text(
            json.dumps(campaign_dict, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        if maps:
            maps_dir = camp_dir / "maps"
            maps_dir.mkdir(parents=True, exist_ok=True)
            for fname, mdata in maps.items():
                (maps_dir / fname).write_text(
                    json.dumps(mdata, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
        return camp_dir
