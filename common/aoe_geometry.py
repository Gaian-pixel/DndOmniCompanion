"""
common/aoe_geometry.py — Reusable, provider-independent Area of Effect (AoE) geometry engine.

Design invariants:
- Pure Python: zero Tkinter, networking, or damage-calculation imports.
- All geometric calculations run in canonical world-feet (`feet_per_cell = 5.0`), never screen pixels,
  so AoE membership is strictly invariant to zoom level, pan offset, hex_size, and window resizing.
- Reuses `common.hex_utils` (`Hex`, `HexLayout`, `has_line_of_sight`, `_opaque_cell_set`, `hex_distance`)
  without introducing a parallel grid coordinate system.
- Boundary rules:
  * Grid modes (`"hex"`, `"square"`): cell-center inclusion within the shape (`EPS = 1e-7`), matching
    DMG p. 251 >=50% cell area coverage by central symmetry of squares and regular hexagons.
    A creature is affected iff any cell of its occupied footprint is inside the shape AND has
    unobstructed Line of Effect from the emitter cell.
  * Gridless mode (`"none"`, `"gridless"`): exact closed-form Euclidean distance from the creature's
    circular footprint center to the convex AoE shape. Positive-radius creatures require strictly
    positive overlap (`dist < radius_ft - 1e-6`), preventing tangential adjacent-lane false positives.
- Line of Effect vs Visibility (PHB p. 204):
  * Walls and closed/locked/undiscovered-secret doors provide Total Cover and block Line of Effect.
  * Open doors, Darkness, Fog of War, Invisible, and Blinded conditions do NOT exclude targets.
  * Allegiance never excludes targets (allies inside the area are included).
- Results are strictly deduplicated and deterministically ordered.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import math
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Type

from common.hex_utils import Hex, HexLayout, _opaque_cell_set, has_line_of_sight, hex_distance

FEET_PER_CELL = 5.0
GEOM_EPS = 1e-7
OVERLAP_EPS = 1e-6
_SQRT3 = math.sqrt(3.0)
_HEX_WORLD_FT_SIZE = FEET_PER_CELL / _SQRT3


@dataclass(frozen=True)
class CreatureSizeInfo:
    """Canonical footprint metadata for a D&D 5e creature size category."""

    key: str
    cell_span: int
    radius_ft: float


_CREATURE_SIZES: Dict[str, CreatureSizeInfo] = {
    "tiny": CreatureSizeInfo("tiny", 1, 1.25),
    "small": CreatureSizeInfo("small", 1, 2.5),
    "medium": CreatureSizeInfo("medium", 1, 2.5),
    "large": CreatureSizeInfo("large", 2, 5.0),
    "huge": CreatureSizeInfo("huge", 3, 7.5),
    "gargantuan": CreatureSizeInfo("gargantuan", 4, 10.0),
}


@dataclass
class AoEResult:
    """Deterministic output of an AoE geometry evaluation."""

    shape: str
    grid_type: str
    origin_coord: Tuple[float, float]
    origin_world_ft: Tuple[float, float]
    direction_deg: float
    length_ft: float
    width_ft: float
    affected_cells: List[Tuple[int, int]] = field(default_factory=list)
    world_polygon_ft: List[Tuple[float, float]] = field(default_factory=list)
    affected_entities: List[Any] = field(default_factory=list)
    affected_names: List[str] = field(default_factory=list)
    blocked_by_cover_names: List[str] = field(default_factory=list)


def normalize_grid_mode(grid_type: Optional[str]) -> str:
    """Normalize map grid mode to `'hex'`, `'square'`, or `'gridless'`."""
    g = str(grid_type or "hex").strip().lower()
    if g in ("none", "gridless"):
        return "gridless"
    if g == "square":
        return "square"
    return "hex"


def normalize_shape_name(shape: Optional[str]) -> str:
    """Normalize bilingual shape identifiers to canonical English keys."""
    s = str(shape or "").strip().lower()
    aliases = {
        "cone": "cone",
        "cono": "cone",
        "line": "line",
        "linea": "line",
        "sphere": "sphere",
        "sfera": "sphere",
        "cube": "cube",
        "cubo": "cube",
        "cylinder": "cylinder",
        "cilindro": "cylinder",
        "radius": "radius",
        "raggio": "radius",
        "emanation": "radius",
    }
    return aliases.get(s, s)


def _validate_finite(val: Any, name: str) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number, got {val!r}") from exc
    if not math.isfinite(num):
        raise ValueError(f"{name} must be finite, got {val!r}")
    return num


def validate_origin(origin: Sequence[Any]) -> Tuple[float, float]:
    """Validate a 2D map-space origin coordinate `(q, r)`."""
    if not isinstance(origin, (list, tuple)) or len(origin) < 2:
        raise ValueError(f"origin must be a 2-element sequence, got {origin!r}")
    return (_validate_finite(origin[0], "origin[0]"), _validate_finite(origin[1], "origin[1]"))


def normalize_creature_size(raw_size: Any) -> CreatureSizeInfo:
    """
    Resolve IT/EN size strings, integer cell spans (1..4), or visual token multipliers
    (`HexMapCanvas._TOKEN_SIZE_MAP`: 0.5, 0.8, 1.0, 1.8, 2.6, 3.5) to canonical footprint info.
    """
    if raw_size is None:
        return _CREATURE_SIZES["medium"]
    if isinstance(raw_size, bool):
        return _CREATURE_SIZES["medium"]
    if isinstance(raw_size, (int, float)):
        v = float(raw_size)
        if not math.isfinite(v) or v <= 0:
            return _CREATURE_SIZES["medium"]
        if v <= 0.6:
            return _CREATURE_SIZES["tiny"]
        if v <= 0.85:
            return _CREATURE_SIZES["small"]
        if v <= 1.35:
            return _CREATURE_SIZES["medium"]
        if v <= 2.2:
            return _CREATURE_SIZES["large"]
        if v <= 3.1:
            return _CREATURE_SIZES["huge"]
        return _CREATURE_SIZES["gargantuan"]

    s = str(raw_size).strip().lower()
    if not s:
        return _CREATURE_SIZES["medium"]
    if s in ("tiny", "minuscola", "minuscolo", "piccolissima", "piccolissimo"):
        return _CREATURE_SIZES["tiny"]
    if s in ("small", "piccola", "piccolo"):
        return _CREATURE_SIZES["small"]
    if s in ("medium", "media", "medio"):
        return _CREATURE_SIZES["medium"]
    if s in ("large", "grande"):
        return _CREATURE_SIZES["large"]
    if s in ("huge", "enorme"):
        return _CREATURE_SIZES["huge"]
    if s in ("gargantuan", "mastodontica", "mastodontico"):
        return _CREATURE_SIZES["gargantuan"]
    try:
        return normalize_creature_size(float(s))
    except ValueError:
        return _CREATURE_SIZES["medium"]


def get_canvas_world_px_per_foot(grid_type: Optional[str], hex_size: float = 30.0) -> float:
    """
    Exact conversion factor between canonical world-feet and `HexMapCanvas` unzoomed world pixels.
    - `"square"` / `"gridless"`: `SquareLayout(size=hex_size * 1.5)` represents `5.0 ft`.
    - `"hex"`: `HexLayout(size=hex_size)` has adjacent center distance `hex_size * sqrt(3)` = `5.0 ft`.
    """
    hs = max(1.0, float(hex_size or 30.0))
    mode = normalize_grid_mode(grid_type)
    if mode in ("square", "gridless"):
        return (hs * 1.5) / FEET_PER_CELL
    return (hs * _SQRT3) / FEET_PER_CELL


def get_world_feet_per_canvas_pixel(grid_type: Optional[str], hex_size: float = 30.0) -> float:
    """Inverse of `get_canvas_world_px_per_foot()`."""
    return 1.0 / get_canvas_world_px_per_foot(grid_type, hex_size=hex_size)


_HEX_WORLD_LAYOUT = HexLayout(_HEX_WORLD_FT_SIZE, (0.0, 0.0))


def map_coord_to_world_feet(
    coord: Sequence[Any],
    grid_type: Optional[str] = "hex",
    feet_per_cell: float = FEET_PER_CELL,
) -> Tuple[float, float]:
    """Convert map coordinate `(q, r)` (int or float) into canonical world-feet center `(x_ft, y_ft)`."""
    q, r = validate_origin(coord)
    fpc = _validate_finite(feet_per_cell, "feet_per_cell")
    if fpc <= 0:
        raise ValueError("feet_per_cell must be positive")
    mode = normalize_grid_mode(grid_type)
    if mode in ("square", "gridless"):
        return ((q + 0.5) * fpc, (r + 0.5) * fpc)
    scale = fpc / FEET_PER_CELL
    wx, wy = _HEX_WORLD_LAYOUT.hex_to_pixel(Hex(q, r))
    return (wx * scale, wy * scale)


def world_feet_to_map_coord(
    pt_ft: Sequence[Any],
    grid_type: Optional[str] = "hex",
    feet_per_cell: float = FEET_PER_CELL,
) -> Tuple[float, float]:
    """Convert canonical world-feet `(x_ft, y_ft)` back to map coordinate `(q, r)`."""
    x_ft, y_ft = validate_origin(pt_ft)
    fpc = _validate_finite(feet_per_cell, "feet_per_cell")
    if fpc <= 0:
        raise ValueError("feet_per_cell must be positive")
    mode = normalize_grid_mode(grid_type)
    if mode == "square":
        return (float(math.floor(x_ft / fpc)), float(math.floor(y_ft / fpc)))
    if mode == "gridless":
        return ((x_ft / fpc) - 0.5, (y_ft / fpc) - 0.5)
    scale = fpc / FEET_PER_CELL
    h = _HEX_WORLD_LAYOUT.pixel_to_hex((x_ft / scale, y_ft / scale))
    return (float(h.q), float(h.r))


def _extract_entity_attr(entity: Any, key: str, default: Any = None) -> Any:
    if isinstance(entity, dict):
        if key in entity:
            return entity.get(key, default)
        fs = entity.get("full_sheet")
        if isinstance(fs, dict) and key in fs:
            return fs.get(key, default)
        return default
    val = getattr(entity, key, None)
    if val is not None:
        return val
    fs = getattr(entity, "full_sheet", None)
    if isinstance(fs, dict) and key in fs:
        return fs.get(key, default)
    return default


def _extract_entity_name(entity: Any) -> str:
    nm = _extract_entity_attr(entity, "name", "")
    return str(nm or "")


def _extract_entity_position(entity: Any) -> Optional[Tuple[float, float]]:
    pos = _extract_entity_attr(entity, "position", None)
    if not isinstance(pos, (list, tuple)) or len(pos) < 2:
        return None
    try:
        return (float(pos[0]), float(pos[1]))
    except (TypeError, ValueError):
        return None


def _extract_entity_size(entity: Any) -> CreatureSizeInfo:
    if entity is None:
        return _CREATURE_SIZES["medium"]
    raw = _extract_entity_attr(entity, "size", None)
    if raw is None:
        raw = _extract_entity_attr(entity, "size_mult", "Medium")
    return normalize_creature_size(raw)


def get_entity_occupied_cells(
    anchor_pos: Sequence[Any],
    size: Any = "Medium",
    grid_type: Optional[str] = "hex",
    explicit_occupied: Optional[Iterable[Sequence[Any]]] = None,
) -> List[Tuple[int, int]]:
    """
    Return the deterministic list of occupied `(q, r)` cells for an entity.
    Honors explicit `occupied_cells` if provided; otherwise derives PHB footprints:
    - Square: `span x span` block anchored at top-left `(q, r)`.
    - Hex:
      * span 1 (Tiny/Small/Medium): 1 hex `(q, r)`.
      * span 2 (Large): 3-hex mutually adjacent triad `{(q,r), (q+1,r), (q,r+1)}`.
      * span 3 (Huge): 7-hex rosette (`hex_distance <= 1`).
      * span 4 (Gargantuan): 19-hex cluster (`hex_distance <= 2`).
    - Gridless: anchor cell rounded to int for fallback cell queries.
    """
    if explicit_occupied:
        out: List[Tuple[int, int]] = []
        seen: Set[Tuple[int, int]] = set()
        for c in explicit_occupied:
            if isinstance(c, (list, tuple)) and len(c) >= 2:
                key = (int(round(float(c[0]))), int(round(float(c[1]))))
                if key not in seen:
                    seen.add(key)
                    out.append(key)
        if out:
            return out

    aq_f, ar_f = validate_origin(anchor_pos)
    aq, ar = int(round(aq_f)), int(round(ar_f))
    info = size if isinstance(size, CreatureSizeInfo) else normalize_creature_size(size)
    mode = normalize_grid_mode(grid_type)

    if mode == "gridless" or info.cell_span <= 1:
        return [(aq, ar)]

    if mode == "square":
        return [(aq + dq, ar + dr) for dq in range(info.cell_span) for dr in range(info.cell_span)]

    # Hex grid multi-hex footprints
    if info.cell_span == 2:
        return [(aq, ar), (aq + 1, ar), (aq, ar + 1)]
    radius = 1 if info.cell_span == 3 else 2
    center = Hex(aq, ar)
    cells: List[Tuple[int, int]] = []
    for dq in range(-radius, radius + 1):
        for dr in range(-radius, radius + 1):
            h = Hex(aq + dq, ar + dr)
            if hex_distance(center, h) <= radius:
                cells.append((h.q, h.r))
    return sorted(cells)


def get_entity_footprint_center_world_ft(
    entity: Any,
    fallback_origin: Sequence[Any],
    grid_type: Optional[str] = "hex",
    feet_per_cell: float = FEET_PER_CELL,
) -> Tuple[float, float]:
    """Return the geometric center of an entity's occupied footprint in world-feet."""
    mode = normalize_grid_mode(grid_type)
    pos = _extract_entity_position(entity) if entity is not None else None
    anchor = pos if pos is not None else validate_origin(fallback_origin)
    if mode == "gridless":
        return map_coord_to_world_feet(anchor, grid_type=mode, feet_per_cell=feet_per_cell)
    size_info = _extract_entity_size(entity)
    explicit = _extract_entity_attr(entity, "occupied_cells", None) if entity is not None else None
    cells = get_entity_occupied_cells(anchor, size_info, grid_type=mode, explicit_occupied=explicit)
    pts = [map_coord_to_world_feet(c, grid_type=mode, feet_per_cell=feet_per_cell) for c in cells]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def resolve_direction_angle_deg(
    origin_world_ft: Tuple[float, float],
    direction_deg: Optional[float] = None,
    target_point: Optional[Sequence[Any]] = None,
    target_world_ft: Optional[Sequence[Any]] = None,
    grid_type: Optional[str] = "hex",
    feet_per_cell: float = FEET_PER_CELL,
) -> float:
    """Resolve and validate an AoE orientation angle in degrees `[0, 360)`."""
    if direction_deg is not None:
        ang = _validate_finite(direction_deg, "direction_deg")
        return ang % 360.0

    tgt_ft: Optional[Tuple[float, float]] = None
    if target_world_ft is not None:
        tgt_ft = validate_origin(target_world_ft)
    elif target_point is not None:
        tgt_ft = map_coord_to_world_feet(target_point, grid_type=grid_type, feet_per_cell=feet_per_cell)

    if tgt_ft is None:
        raise ValueError("AoE requires either direction_deg, target_world_ft, or target_point")

    dx = tgt_ft[0] - origin_world_ft[0]
    dy = tgt_ft[1] - origin_world_ft[1]
    if math.hypot(dx, dy) <= GEOM_EPS:
        raise ValueError("AoE direction vector is zero (target coincides with origin)")
    return math.degrees(math.atan2(dy, dx)) % 360.0


def dist_point_to_segment(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    """Exact Euclidean distance from point `(px, py)` to segment `AB`."""
    vx, vy = bx - ax, by - ay
    seg_len_sq = vx * vx + vy * vy
    if seg_len_sq <= 1e-18:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / seg_len_sq))
    cx = ax + t * vx
    cy = ay + t * vy
    return math.hypot(px - cx, py - cy)


def dist_point_to_cone(
    px: float,
    py: float,
    ox: float,
    oy: float,
    ux: float,
    uy: float,
    length_ft: float,
    half_angle_deg: float = 30.0,
) -> float:
    """Exact Euclidean distance from `(px, py)` to a closed circular sector (cone)."""
    vx, vy = px - ox, py - oy
    dist = math.hypot(vx, vy)
    if dist <= GEOM_EPS:
        return 0.0
    along = vx * ux + vy * uy
    cos_half = math.cos(math.radians(half_angle_deg))
    if dist <= length_ft + GEOM_EPS and (along / dist) >= cos_half - GEOM_EPS:
        return 0.0

    half_rad = math.radians(half_angle_deg)
    c, s = math.cos(half_rad), math.sin(half_rad)
    # Two radial edges rotated +/- half_angle_deg from unit direction (ux, uy)
    r1x, r1y = ux * c - uy * s, ux * s + uy * c
    r2x, r2y = ux * c + uy * s, -ux * s + uy * c
    d1 = dist_point_to_segment(px, py, ox, oy, ox + r1x * length_ft, oy + r1y * length_ft)
    d2 = dist_point_to_segment(px, py, ox, oy, ox + r2x * length_ft, oy + r2y * length_ft)
    # Circular arc boundary (only if point projects into angular span)
    d_arc = abs(dist - length_ft) if (along / dist) >= cos_half - GEOM_EPS else float("inf")
    return min(d1, d2, d_arc)


def dist_point_to_line_rect(
    px: float,
    py: float,
    ox: float,
    oy: float,
    ux: float,
    uy: float,
    length_ft: float,
    width_ft: float,
) -> float:
    """Exact Euclidean distance from `(px, py)` to an oriented rectangle `[0, length_ft] x [-width_ft/2, width_ft/2]`."""
    vx, vy = px - ox, py - oy
    along = vx * ux + vy * uy
    perp = -vx * uy + vy * ux
    half_w = width_ft * 0.5
    dx = 0.0
    if along < 0.0:
        dx = -along
    elif along > length_ft:
        dx = along - length_ft
    dy = max(0.0, abs(perp) - half_w)
    return math.hypot(dx, dy)


def segment_intersects_aabb(
    ax: float,
    ay: float,
    bx: float,
    by: float,
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
) -> bool:
    """Liang-Barsky 2D segment-vs-AABB intersection test for gridless total cover checks."""
    dx = bx - ax
    dy = by - ay
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, ax - min_x),
        (dx, max_x - ax),
        (-dy, ay - min_y),
        (dy, max_y - ay),
    ):
        if abs(p) <= 1e-12:
            if q < -GEOM_EPS:
                return False
        else:
            r = q / p
            if p < 0.0:
                if r > t1 + GEOM_EPS:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0 - GEOM_EPS:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1 + GEOM_EPS


def has_aoe_line_of_effect(
    origin_cell_or_pt: Sequence[Any],
    target_cell_or_pt: Sequence[Any],
    walls: Optional[Iterable[Any]] = None,
    doors: Optional[Iterable[Any]] = None,
    grid_type: Optional[str] = "hex",
    feet_per_cell: float = FEET_PER_CELL,
) -> bool:
    """
    Check PHB p. 204 Line of Effect between origin and target (total cover from walls/closed doors).
    Does NOT depend on darkness, Fog of War, invisibility, or blinded status.
    """
    wall_set = _opaque_cell_set(walls, doors)
    if not wall_set:
        return True
    mode = normalize_grid_mode(grid_type)
    if mode in ("hex", "square"):
        oh = Hex(int(round(float(origin_cell_or_pt[0]))), int(round(float(origin_cell_or_pt[1]))))
        th = Hex(int(round(float(target_cell_or_pt[0]))), int(round(float(target_cell_or_pt[1]))))
        return has_line_of_sight(oh, th, walls, doors=doors, grid_type=mode)

    # Gridless: continuous world-feet segment vs obstacle cell AABBs
    ax, ay = map_coord_to_world_feet(origin_cell_or_pt, grid_type="gridless", feet_per_cell=feet_per_cell)
    bx, by = map_coord_to_world_feet(target_cell_or_pt, grid_type="gridless", feet_per_cell=feet_per_cell)
    for wq, wr in wall_set:
        if segment_intersects_aabb(
            ax, ay, bx, by,
            wq * feet_per_cell, wr * feet_per_cell,
            (wq + 1) * feet_per_cell, (wr + 1) * feet_per_cell,
        ):
            return False
    return True


class BaseAoEShape(ABC):
    """Abstract base class for reusable, UI-independent AoE shapes."""

    shape_name: str = "base"

    @abstractmethod
    def contains_point(
        self,
        px: float,
        py: float,
        ox: float,
        oy: float,
        ux: float,
        uy: float,
    ) -> bool:
        """Return True iff world-feet point `(px, py)` lies inside the shape (origin excluded if directional)."""

    @abstractmethod
    def distance_to_point(
        self,
        px: float,
        py: float,
        ox: float,
        oy: float,
        ux: float,
        uy: float,
    ) -> float:
        """Return Euclidean distance in feet from `(px, py)` to the closed shape boundary (0 if inside)."""

    @abstractmethod
    def bounding_radius_ft(self) -> float:
        """Upper-bound search radius in feet from emit origin."""

    @abstractmethod
    def world_polygon_ft(
        self,
        ox: float,
        oy: float,
        ux: float,
        uy: float,
    ) -> List[Tuple[float, float]]:
        """Return deterministic polygon vertices in canonical world-feet for preview/rendering."""


class ConeAoE(BaseAoEShape):
    """PHB 2014 Cone (circular sector, default half-angle 30° => width equals distance from origin)."""

    shape_name = "cone"

    def __init__(self, length_ft: float, half_angle_deg: float = 30.0):
        l_ft = _validate_finite(length_ft, "length_ft")
        h_deg = _validate_finite(half_angle_deg, "half_angle_deg")
        if l_ft <= 0:
            raise ValueError(f"Cone length_ft must be > 0, got {length_ft!r}")
        if not (0.0 < h_deg < 90.0):
            raise ValueError(f"Cone half_angle_deg must be in (0, 90), got {half_angle_deg!r}")
        self.length_ft = l_ft
        self.half_angle_deg = h_deg
        self._cos_half = math.cos(math.radians(h_deg))

    def contains_point(self, px: float, py: float, ox: float, oy: float, ux: float, uy: float) -> bool:
        vx, vy = px - ox, py - oy
        dist = math.hypot(vx, vy)
        if dist <= GEOM_EPS or dist > self.length_ft + GEOM_EPS:
            return False
        along = vx * ux + vy * uy
        return along > GEOM_EPS and (along / dist) >= self._cos_half - GEOM_EPS

    def distance_to_point(self, px: float, py: float, ox: float, oy: float, ux: float, uy: float) -> float:
        return dist_point_to_cone(px, py, ox, oy, ux, uy, self.length_ft, self.half_angle_deg)

    def bounding_radius_ft(self) -> float:
        return self.length_ft

    def world_polygon_ft(self, ox: float, oy: float, ux: float, uy: float) -> List[Tuple[float, float]]:
        base_deg = math.degrees(math.atan2(uy, ux))
        steps = 24
        pts: List[Tuple[float, float]] = [(ox, oy)]
        for i in range(steps + 1):
            ang = math.radians(base_deg - self.half_angle_deg + (2.0 * self.half_angle_deg * i / steps))
            pts.append((ox + self.length_ft * math.cos(ang), oy + self.length_ft * math.sin(ang)))
        return pts


class LineAoE(BaseAoEShape):
    """PHB 2014 Line (oriented rectangle of length `length_ft` and full width `width_ft`)."""

    shape_name = "line"

    def __init__(self, length_ft: float, width_ft: float = 5.0):
        l_ft = _validate_finite(length_ft, "length_ft")
        w_ft = _validate_finite(width_ft, "width_ft")
        if l_ft <= 0:
            raise ValueError(f"Line length_ft must be > 0, got {length_ft!r}")
        if w_ft <= 0:
            raise ValueError(f"Line width_ft must be > 0, got {width_ft!r}")
        self.length_ft = l_ft
        self.width_ft = w_ft
        self._half_w = w_ft * 0.5

    def contains_point(self, px: float, py: float, ox: float, oy: float, ux: float, uy: float) -> bool:
        vx, vy = px - ox, py - oy
        along = vx * ux + vy * uy
        perp = abs(-vx * uy + vy * ux)
        return (GEOM_EPS < along <= self.length_ft + GEOM_EPS) and (perp <= self._half_w + GEOM_EPS)

    def distance_to_point(self, px: float, py: float, ox: float, oy: float, ux: float, uy: float) -> float:
        return dist_point_to_line_rect(px, py, ox, oy, ux, uy, self.length_ft, self.width_ft)

    def bounding_radius_ft(self) -> float:
        return math.hypot(self.length_ft, self._half_w)

    def world_polygon_ft(self, ox: float, oy: float, ux: float, uy: float) -> List[Tuple[float, float]]:
        vx, vy = -uy, ux
        hw = self._half_w
        return [
            (ox - vx * hw, oy - vy * hw),
            (ox + ux * self.length_ft - vx * hw, oy + uy * self.length_ft - vy * hw),
            (ox + ux * self.length_ft + vx * hw, oy + uy * self.length_ft + vy * hw),
            (ox + vx * hw, oy + vy * hw),
        ]


# Extensible architectural hooks for future spell/ability shapes (not wired into Dragonborn Breath Weapon)
class SphereAoE(BaseAoEShape):
    """Architectural extension hook for Sphere AoEs."""

    shape_name = "sphere"

    def __init__(self, length_ft: float, **kwargs: Any):
        raise NotImplementedError("SphereAoE integration is reserved for a future task")

    def contains_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def distance_to_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def bounding_radius_ft(self):
        raise NotImplementedError

    def world_polygon_ft(self, ox, oy, ux, uy):
        raise NotImplementedError


class CubeAoE(BaseAoEShape):
    """Architectural extension hook for Cube AoEs."""

    shape_name = "cube"

    def __init__(self, length_ft: float, **kwargs: Any):
        raise NotImplementedError("CubeAoE integration is reserved for a future task")

    def contains_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def distance_to_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def bounding_radius_ft(self):
        raise NotImplementedError

    def world_polygon_ft(self, ox, oy, ux, uy):
        raise NotImplementedError


class CylinderAoE(BaseAoEShape):
    """Architectural extension hook for Cylinder AoEs."""

    shape_name = "cylinder"

    def __init__(self, length_ft: float, **kwargs: Any):
        raise NotImplementedError("CylinderAoE integration is reserved for a future task")

    def contains_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def distance_to_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def bounding_radius_ft(self):
        raise NotImplementedError

    def world_polygon_ft(self, ox, oy, ux, uy):
        raise NotImplementedError


class RadiusAoE(BaseAoEShape):
    """Architectural extension hook for Radius/Emanation AoEs."""

    shape_name = "radius"

    def __init__(self, length_ft: float, **kwargs: Any):
        raise NotImplementedError("RadiusAoE integration is reserved for a future task")

    def contains_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def distance_to_point(self, px, py, ox, oy, ux, uy):
        raise NotImplementedError

    def bounding_radius_ft(self):
        raise NotImplementedError

    def world_polygon_ft(self, ox, oy, ux, uy):
        raise NotImplementedError


SHAPE_REGISTRY: Dict[str, Type[BaseAoEShape]] = {
    "cone": ConeAoE,
    "line": LineAoE,
    "sphere": SphereAoE,
    "cube": CubeAoE,
    "cylinder": CylinderAoE,
    "radius": RadiusAoE,
}


def register_aoe_shape(name: str, shape_cls: Type[BaseAoEShape]) -> None:
    """Register a custom `BaseAoEShape` subclass into `SHAPE_REGISTRY`."""
    key = normalize_shape_name(name)
    if not key:
        raise ValueError("Shape name cannot be empty")
    SHAPE_REGISTRY[key] = shape_cls


def _build_shape(
    shape: str,
    length_ft: float,
    width_ft: float = 5.0,
    cone_half_angle_deg: float = 30.0,
) -> BaseAoEShape:
    key = normalize_shape_name(shape)
    cls = SHAPE_REGISTRY.get(key)
    if cls is None:
        raise ValueError(f"Unsupported AoE shape: {shape!r}")
    if key == "cone":
        return cls(length_ft=length_ft, half_angle_deg=cone_half_angle_deg)
    if key == "line":
        return cls(length_ft=length_ft, width_ft=width_ft)
    return cls(length_ft=length_ft, width_ft=width_ft)


def _entity_identity_key(entity: Any) -> Any:
    nm = _extract_entity_name(entity)
    if nm:
        return ("name", nm)
    return ("obj", id(entity))


def evaluate_aoe(
    shape: str,
    origin: Sequence[Any],
    *,
    direction_deg: Optional[float] = None,
    target_point: Optional[Sequence[Any]] = None,
    target_world_ft: Optional[Sequence[Any]] = None,
    length_ft: float = 15.0,
    width_ft: float = 5.0,
    cone_half_angle_deg: float = 30.0,
    grid_type: Optional[str] = "hex",
    feet_per_cell: float = FEET_PER_CELL,
    candidates: Optional[Iterable[Any]] = None,
    walls: Optional[Iterable[Any]] = None,
    doors: Optional[Iterable[Any]] = None,
    origin_entity: Any = None,
    include_origin_entity: bool = False,
    candidate_filter: Optional[Callable[[Any], bool]] = None,
) -> AoEResult:
    """
    Evaluate an Area of Effect shape deterministically in canonical world-feet.

    Returns an `AoEResult` containing affected grid cells, world-feet polygon vertices,
    strictly deduplicated affected entities, and entities blocked solely by total cover.
    """
    origin_coord = validate_origin(origin)
    mode = normalize_grid_mode(grid_type)
    fpc = _validate_finite(feet_per_cell, "feet_per_cell")
    if fpc <= 0:
        raise ValueError("feet_per_cell must be positive")
    shape_key = normalize_shape_name(shape)
    shape_obj = _build_shape(shape_key, length_ft=length_ft, width_ft=width_ft, cone_half_angle_deg=cone_half_angle_deg)

    base_origin_ft = get_entity_footprint_center_world_ft(
        origin_entity,
        fallback_origin=origin_coord,
        grid_type=mode,
        feet_per_cell=fpc,
    )
    dir_deg = resolve_direction_angle_deg(
        base_origin_ft,
        direction_deg=direction_deg,
        target_point=target_point,
        target_world_ft=target_world_ft,
        grid_type=mode,
        feet_per_cell=fpc,
    )
    dir_rad = math.radians(dir_deg)
    ux, uy = math.cos(dir_rad), math.sin(dir_rad)

    # Shift emanation origin forward for Large/Huge/Gargantuan casters so AoE extends outside body
    caster_size = _extract_entity_size(origin_entity)
    emit_shift_ft = max(0.0, caster_size.radius_ft - 2.5) if origin_entity is not None else 0.0
    ox = base_origin_ft[0] + ux * emit_shift_ft
    oy = base_origin_ft[1] + uy * emit_shift_ft

    origin_cells: Set[Tuple[int, int]] = set()
    origin_anchor_int = (int(round(origin_coord[0])), int(round(origin_coord[1])))
    if mode != "gridless":
        if origin_entity is not None:
            o_pos = _extract_entity_position(origin_entity) or origin_coord
            o_explicit = _extract_entity_attr(origin_entity, "occupied_cells", None)
            origin_cells = set(get_entity_occupied_cells(o_pos, caster_size, grid_type=mode, explicit_occupied=o_explicit))
        else:
            origin_cells = {origin_anchor_int}

    poly_ft = shape_obj.world_polygon_ft(ox, oy, ux, uy)
    wall_set = _opaque_cell_set(walls, doors)

    affected_cells: List[Tuple[int, int]] = []
    affected_cell_set: Set[Tuple[int, int]] = set()
    unblocked_cell_set: Set[Tuple[int, int]] = set()

    if mode != "gridless":
        search_r_cells = int(math.ceil((shape_obj.bounding_radius_ft() + emit_shift_ft) / fpc)) + 2
        if mode == "square":
            cq0, cr0 = int(math.floor(ox / fpc)), int(math.floor(oy / fpc))
            for q in range(cq0 - search_r_cells, cq0 + search_r_cells + 1):
                for r in range(cr0 - search_r_cells, cr0 + search_r_cells + 1):
                    cell = (q, r)
                    if not include_origin_entity and cell in origin_cells:
                        continue
                    px, py = map_coord_to_world_feet(cell, grid_type=mode, feet_per_cell=fpc)
                    if shape_obj.contains_point(px, py, ox, oy, ux, uy):
                        affected_cells.append(cell)
                        affected_cell_set.add(cell)
        else:
            center_q_f, center_r_f = world_feet_to_map_coord((ox, oy), grid_type="hex", feet_per_cell=fpc)
            cq0, cr0 = int(round(center_q_f)), int(round(center_r_f))
            center_h = Hex(cq0, cr0)
            for dq in range(-search_r_cells, search_r_cells + 1):
                for dr in range(-search_r_cells, search_r_cells + 1):
                    h = Hex(cq0 + dq, cr0 + dr)
                    if hex_distance(center_h, h) > search_r_cells:
                        continue
                    cell = (h.q, h.r)
                    if not include_origin_entity and cell in origin_cells:
                        continue
                    px, py = map_coord_to_world_feet(cell, grid_type=mode, feet_per_cell=fpc)
                    if shape_obj.contains_point(px, py, ox, oy, ux, uy):
                        affected_cells.append(cell)
                        affected_cell_set.add(cell)
        affected_cells.sort()

        if wall_set:
            loe_origins = sorted(origin_cells) if origin_cells else [origin_anchor_int]
            for cell in affected_cells:
                if any(has_aoe_line_of_effect(lo, cell, walls, doors=doors, grid_type=mode, feet_per_cell=fpc) for lo in loe_origins):
                    unblocked_cell_set.add(cell)
        else:
            unblocked_cell_set = set(affected_cell_set)

    affected_entities: List[Any] = []
    affected_names: List[str] = []
    blocked_names: List[str] = []
    seen_entities: Set[Any] = set()
    origin_key = _entity_identity_key(origin_entity) if origin_entity is not None else None

    for cand in (candidates or ()):
        if cand is None:
            continue
        if candidate_filter is not None and not candidate_filter(cand):
            continue
        ckey = _entity_identity_key(cand)
        if ckey in seen_entities:
            continue
        if not include_origin_entity and (cand is origin_entity or (origin_key is not None and ckey == origin_key)):
            continue
        c_pos = _extract_entity_position(cand)
        if c_pos is None:
            continue
        seen_entities.add(ckey)
        c_size = _extract_entity_size(cand)

        if mode != "gridless":
            c_explicit = _extract_entity_attr(cand, "occupied_cells", None)
            c_cells = get_entity_occupied_cells(c_pos, c_size, grid_type=mode, explicit_occupied=c_explicit)
            hit_cells = [c for c in c_cells if c in affected_cell_set]
            if not hit_cells:
                continue
            if any(c in unblocked_cell_set for c in hit_cells):
                affected_entities.append(cand)
                nm = _extract_entity_name(cand)
                if nm:
                    affected_names.append(nm)
            else:
                nm = _extract_entity_name(cand)
                if nm:
                    blocked_names.append(nm)
        else:
            cx, cy = map_coord_to_world_feet(c_pos, grid_type="gridless", feet_per_cell=fpc)
            dist = shape_obj.distance_to_point(cx, cy, ox, oy, ux, uy)
            in_shape = (dist < c_size.radius_ft - OVERLAP_EPS) if c_size.radius_ft > 0 else (dist <= GEOM_EPS)
            if not in_shape:
                continue
            if has_aoe_line_of_effect(
                origin_coord,
                c_pos,
                walls,
                doors=doors,
                grid_type="gridless",
                feet_per_cell=fpc,
            ):
                affected_entities.append(cand)
                nm = _extract_entity_name(cand)
                if nm:
                    affected_names.append(nm)
            else:
                nm = _extract_entity_name(cand)
                if nm:
                    blocked_names.append(nm)

    return AoEResult(
        shape=shape_key,
        grid_type=mode,
        origin_coord=origin_coord,
        origin_world_ft=(ox, oy),
        direction_deg=dir_deg,
        length_ft=float(length_ft),
        width_ft=float(width_ft),
        affected_cells=affected_cells,
        world_polygon_ft=poly_ft,
        affected_entities=affected_entities,
        affected_names=affected_names,
        blocked_by_cover_names=blocked_names,
    )


def select_entities_in_aoe(**kwargs: Any) -> List[Any]:
    """Convenience wrapper returning strictly the affected entities list from `evaluate_aoe`."""
    return evaluate_aoe(**kwargs).affected_entities


_DAMAGE_TYPE_COLORS: Dict[str, str] = {
    "fuoco": "#F97316",
    "fire": "#F97316",
    "freddo": "#67E8F9",
    "cold": "#67E8F9",
    "fulmine": "#38BDF8",
    "lightning": "#38BDF8",
    "acido": "#84CC16",
    "acid": "#84CC16",
    "veleno": "#22C55E",
    "poison": "#22C55E",
}


def get_dragonborn_breath_aoe_spec(char_or_dict: Any) -> Dict[str, Any]:
    """
    Build the canonical AoE geometry spec for a Dragonborn's Breath Weapon (PHB p. 34)
    using `compute_dragonborn_breath_weapon_stats()`.
    - Line (Black, Blue, Brass, Bronze, Copper): 5 ft wide x 30 ft long.
    - Cone (Gold, Green, Red, Silver, White): 15 ft cone (60° aperture / 30° half-angle).
    """
    from common.character_schema import compute_dragonborn_breath_weapon_stats

    bw = compute_dragonborn_breath_weapon_stats(char_or_dict)
    shape = "line" if str(bw.get("area_shape", "")).lower() == "line" else "cone"
    color = _DAMAGE_TYPE_COLORS.get(str(bw.get("damage_type", "")).lower(), "#EF4444")
    return {
        "shape": shape,
        "length_ft": 30.0 if shape == "line" else 15.0,
        "width_ft": 5.0,
        "cone_half_angle_deg": 30.0,
        "color": color,
        "ancestry": bw["ancestry"],
        "ancestry_en": bw["ancestry_en"],
        "damage_type": bw["damage_type"],
        "damage_type_en": bw["damage_type_en"],
        "damage_dice": bw["damage_dice"],
        "save_ability": bw["save_ability"],
        "save_dc": bw["save_dc"],
        "area_it": bw["area_it"],
        "area_en": bw["area_en"],
    }
