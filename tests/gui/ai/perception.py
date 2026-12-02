"""
Pure visual perception preprocessing for AI-driven GUI exploration.

Captures live screenshots and renders a coordinate-grid overlay PNG using
image geometry + OS window origin (`window_bounds`) so a multimodal agent can
reason strictly from pixels without relying on Tkinter widget introspection.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageDraw

from tests.gui.ai.schemas import VisualObservation
from tests.gui.framework.desktop_driver import get_pid_windows
from tests.gui.framework.screenshot_engine import ScreenshotEngine


def render_coordinate_grid(
    raw_path: Path,
    grid_path: Path,
    window_bounds: Tuple[int, int, int, int],
    step_px: int = 100,
) -> Path:
    """Render an annotated pixel-coordinate ruler overlay PNG over `raw_path`."""
    ox, oy, _, _ = (int(v) for v in window_bounds)
    with Image.open(raw_path) as im:
        base = im.convert("RGBA")

    w, h = base.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Minor 50px faint grid + major 100px labeled grid with screen coordinates
    minor = max(25, int(step_px) // 2)
    for px in range(0, w, minor):
        is_major = (px % step_px) == 0
        col = (245, 158, 11, 120) if is_major else (148, 163, 184, 48)
        draw.line([(px, 0), (px, h)], fill=col, width=1)
        if is_major and px >= 20:
            sx = ox + px
            lbl = str(sx)
            draw.rectangle([px + 2, 2, min(w - 2, px + 36), 16], fill=(15, 23, 42, 200))
            draw.text((px + 4, 3), lbl, fill=(254, 240, 138, 255))

    for py in range(0, h, minor):
        is_major = (py % step_px) == 0
        col = (245, 158, 11, 120) if is_major else (148, 163, 184, 48)
        draw.line([(0, py), (w, py)], fill=col, width=1)
        if is_major and py >= 20:
            sy = oy + py
            lbl = str(sy)
            draw.rectangle([2, py + 2, 38, min(h - 2, py + 16)], fill=(15, 23, 42, 200))
            draw.text((4, py + 3), lbl, fill=(254, 240, 138, 255))

    # Top-left badge showing screen origin
    draw.rectangle([2, 2, 92, 17], fill=(15, 23, 42, 215))
    draw.text((4, 4), f"({ox},{oy})", fill=(134, 239, 172, 255))

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    grid_path.parent.mkdir(parents=True, exist_ok=True)
    composed.save(grid_path, format="PNG")
    return grid_path


class VisualPerceptionEngine:
    """Captures raw and grid-annotated observations for the visual decision provider."""

    def __init__(self, screenshot_engine: ScreenshotEngine, output_dir: Path):
        self.screenshots = screenshot_engine
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def capture_step_images(
        self,
        pid: int,
        step: int,
        tag: str = "obs",
        include_popups: bool = True,
    ) -> Dict[str, object]:
        img, bounds = self.screenshots.capture_pid_window(pid, include_popups=include_popups)
        raw_path = self.output_dir / f"step_{int(step):03d}_{tag}_raw.png"
        grid_path = self.output_dir / f"step_{int(step):03d}_{tag}_grid.png"
        img.save(raw_path, format="PNG")
        render_coordinate_grid(raw_path, grid_path, bounds)
        dhash = ScreenshotEngine.perceptual_hash(raw_path)
        wins = get_pid_windows(pid, include_overlays=False)
        titles = [str(w.get("title") or "") for w in wins]
        return {
            "raw_path": str(raw_path),
            "grid_path": str(grid_path),
            "bounds": tuple(int(v) for v in bounds),
            "image_size": (int(img.width), int(img.height)),
            "dhash": dhash,
            "window_titles": titles,
        }

    def build_observation(
        self,
        *,
        pid: int,
        step: int,
        backend_name: str,
        goal: Optional[Dict[str, Any]] = None,
        memory_digest: Optional[Dict[str, Any]] = None,
        previous_evaluation: Optional[Dict[str, Any]] = None,
        validation_feedback: str = "",
    ) -> VisualObservation:
        cap = self.capture_step_images(pid=pid, step=step, tag="obs", include_popups=True)
        return VisualObservation(
            step=int(step),
            raw_screenshot_path=str(cap["raw_path"]),
            grid_screenshot_path=str(cap["grid_path"]),
            window_bounds=cap["bounds"],  # type: ignore[arg-type]
            image_size=cap["image_size"],  # type: ignore[arg-type]
            dhash=str(cap["dhash"]),
            window_titles=list(cap["window_titles"]),  # type: ignore[arg-type]
            goal=goal,
            memory_digest=dict(memory_digest or {}),
            previous_evaluation=previous_evaluation,
            validation_feedback=validation_feedback,
            backend_name=backend_name,
        )
