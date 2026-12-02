"""
Read-only diagnostic inspector querying live geometry and state from child GUI processes.

Never triggers `.invoke()`, `.event_generate()`, or any state-mutating method; strictly
provides screen bounding boxes, visible widget text/values, Tk callback errors, and
canvas coordinate transformations so the desktop input driver can target real elements
without hardcoded coordinates.
"""

from __future__ import annotations

import json
import socket
from typing import Any, List, Optional, Tuple


class AppInspector:
    """TCP client for the read-only in-process GUI test diagnostic endpoint."""

    def __init__(self, diag_port: int, host: str = "127.0.0.1"):
        self.host = host
        self.diag_port = int(diag_port)

    def _query(self, payload: dict, timeout: float = 8.0) -> dict:
        with socket.create_connection((self.host, self.diag_port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            chunks: List[bytes] = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if b"\n" in data:
                    break
            raw = b"".join(chunks).split(b"\n", 1)[0].decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {"ok": False, "error": "empty_reply"}

    def ping(self, timeout: float = 1.5) -> bool:
        try:
            res = self._query({"op": "ping"}, timeout=timeout)
            return bool(res.get("ok") and res.get("alive"))
        except Exception:
            return False

    def get_errors(self) -> List[str]:
        res = self._query({"op": "errors"})
        return list(res.get("errors") or [])

    def snapshot(self) -> dict:
        return self._query({"op": "snapshot"})

    def app_state(self) -> dict:
        return self._query({"op": "app_state"})

    def canvas_hex_screen_pos(self, q: int, r: int) -> Optional[Tuple[int, int]]:
        res = self._query({"op": "canvas_hex_pos", "q": int(q), "r": int(r)})
        canvases = res.get("canvases") or []
        if not canvases:
            return None
        xy = canvases[0].get("screen_xy")
        return (int(xy[0]), int(xy[1])) if xy else None

    @staticmethod
    def flatten_widgets(snapshot: dict, visible_only: bool = True) -> List[dict]:
        flat: List[dict] = []

        def _walk(win_meta: dict, node: dict) -> None:
            is_vis = bool(node.get("visible"))
            if (not visible_only) or is_vis:
                item = dict(node)
                item.pop("children", None)
                item["window_title"] = win_meta.get("title", "")
                item["window_hwnd"] = win_meta.get("hwnd", 0)
                item["window_is_root"] = bool(win_meta.get("is_root", False))
                flat.append(item)
            for ch in node.get("children") or []:
                _walk(win_meta, ch)

        for win in snapshot.get("windows") or []:
            if "tree" in win:
                _walk(win, win["tree"])
        return flat

    def find_widgets(
        self,
        *,
        cls: Optional[str] = None,
        text_contains: Optional[str] = None,
        window_title_contains: Optional[str] = None,
        visible_only: bool = True,
    ) -> List[dict]:
        snap = self.snapshot()
        widgets = self.flatten_widgets(snap, visible_only=visible_only)
        out: List[dict] = []
        for w in widgets:
            if cls and w.get("cls") != cls and w.get("py_cls") != cls:
                continue
            if text_contains is not None and text_contains.lower() not in str(w.get("text") or "").lower():
                continue
            if window_title_contains is not None and window_title_contains.lower() not in str(w.get("window_title") or "").lower():
                continue
            out.append(w)
        return out

    def find_widget(self, **kwargs: Any) -> Optional[dict]:
        matches = self.find_widgets(**kwargs)
        return matches[0] if matches else None

    @staticmethod
    def center_of(rect: List[int] | Tuple[int, int, int, int]) -> Tuple[int, int]:
        x, y, w, h = rect
        return int(x + w // 2), int(y + h // 2)
