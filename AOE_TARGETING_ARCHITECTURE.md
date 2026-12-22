# AoE Targeting Architecture (TASK-050)

This document defines the reusable, provider-independent Area of Effect (AoE) geometry engine (`common/aoe_geometry.py`), its multi-grid coordinate representation, boundary inclusion rules, Total Cover / Line-of-Effect semantics, interactive VTT preview integration, and server-authoritative execution model (with Dragonborn Breath Weapon as the first integrated combat ability).

---

## 1. Architecture Overview

```mermaid
flowchart LR
    UI["ClientGUI / DM_GUI\n(start_*_breath_weapon_targeting)"] --> Canvas["HexMapCanvas Preview\n(components/ui_components.py)"]
    Canvas -->|"world-feet only\n(FoW-filtered visible tokens)"| Engine["common/aoe_geometry.py\n(evaluate_aoe)"]
    UI -->|"Minimal intent:\nactor_name, origin,\ndirection_deg, target_point,\narea_shape"| Server["server/rules/class_abilities.py\n(handle_class_feature_request)"]
    Server -->|"Ignores client targets;\nuses authoritative map &\nPlayer positions"| Engine
    Server -->|"Saves, Resistance/Immunity/Vuln,\nTemp HP, Resource & Action"| State["GameState + Broadcast\n(PLAYER_STATS_UPDATE,\nCHAT_BROADCAST, GAME_STATE)"]
```

- **Pure Python & Provider-Independent**: `common/aoe_geometry.py` has zero Tkinter, networking, or damage-calculation imports.
- **No Parallel Coordinate System**: Reuses `common/hex_utils.py` (`Hex`, `HexLayout`, `has_line_of_sight`, `_opaque_cell_set`, `hex_distance`) without modifying any legacy `hex_utils` function signatures or behavior.
- **Extensible Shape Registry**: `BaseAoEShape` ABC + `SHAPE_REGISTRY` + `register_aoe_shape()`.
  - **Implemented shapes**: `ConeAoE` (`"cone"`/`"cono"`), `LineAoE` (`"line"`/`"linea"`).
  - **Architectural extension hooks**: `SphereAoE`, `CubeAoE`, `CylinderAoE`, `RadiusAoE` (registered in `SHAPE_REGISTRY`, reserved for future spell integrations).

---

## 2. Canonical Coordinate System & Zoom/Resize Invariance

All AoE calculations operate strictly in **canonical world-feet (`feet_per_cell = 5.0`)**, never screen pixels:

| Grid Mode | Map → World-Feet Mapping (`map_coord_to_world_feet`) | Canvas Conversion (`get_canvas_world_px_per_foot`) |
|---|---|---|
| `"square"` | `((q + 0.5) * 5.0, (r + 0.5) * 5.0)` ft | `(hex_size * 1.5) / 5.0` px/ft (matches `SquareLayout(size=hex_size * 1.5)`) |
| `"none"` / `"gridless"` | `((q + 0.5) * 5.0, (r + 0.5) * 5.0)` ft (supports fractional floats) | `(hex_size * 1.5) / 5.0` px/ft |
| `"hex"` | `HexLayout(size = 5.0 / sqrt(3), origin=(0, 0)).hex_to_pixel(Hex(q, r))` (adjacent centers exact `5.0 ft`) | `(hex_size * sqrt(3)) / 5.0` px/ft (matches `HexLayout(size=hex_size)`) |

`HexMapCanvas` converts pointer coordinates via `screen_to_world_feet()` (inverting `pan_offset` and `zoom_level`) before calling `evaluate_aoe()`, and projects polygon vertices back with `world_feet_to_screen()`. Target membership is therefore 100% invariant to `zoom_level`, `pan_offset`, `hex_size`, and window resizing.

---

## 3. Token Size & Multi-Cell Footprints

`normalize_creature_size()` maps IT/EN strings, integer spans (`1..4`), and `HexMapCanvas._TOKEN_SIZE_MAP` multipliers (`0.5, 0.8, 1.0, 1.8, 2.6, 3.5`) into canonical `CreatureSizeInfo`:

| Size | `cell_span` | `radius_ft` | Square Footprint (anchor top-left `[q,r]`) | Hex Footprint |
|---|---|---|---|---|
| Tiny (`Minuscola`) | 1 | 1.25 | `1×1` | 1 hex |
| Small (`Piccola`) | 1 | 2.5 | `1×1` | 1 hex |
| Medium (`Media`) | 1 | 2.5 | `1×1` | 1 hex |
| Large (`Grande`) | 2 | 5.0 | `2×2` (4 cells) | 3-hex triad `(q,r),(q+1,r),(q,r+1)` |
| Huge (`Enorme`) | 3 | 7.5 | `3×3` (9 cells) | 7-hex rosette (`hex_distance <= 1`) |
| Gargantuan (`Mastodontica`) | 4 | 10.0 | `4×4` (16 cells) | 19-hex cluster (`hex_distance <= 2`) |

- Explicit `occupied_cells` on an entity override derived footprints when present.
- For creature-emanated AoEs, the emission origin shifts forward along the unit direction vector by `max(0.0, caster_radius_ft - 2.5)` so Large/Huge/Gargantuan creatures still project the full AoE length beyond their body.
- Origin entity cells are excluded by default (`include_origin_entity=False`, PHB p. 204).

---

## 4. Boundary Inclusion, Cover & Allegiance Rules

- **Cone (`ConeAoE`)**: Circular sector of length `L` and half-angle `30.0°` (`60°` aperture; chord width equals distance from origin, matching PHB p. 204 and 6-fold hex symmetry).
- **Line (`LineAoE`)**: Oriented rectangle extending `0 < along <= L` and `|perp| <= W / 2`.
- **Grid Boundary Rule (`"hex"`, `"square"`)**: Cell included iff its world-feet center lies within the shape (`GEOM_EPS = 1e-7` inclusive). By central symmetry of squares and regular hexagons, this equals DMG p. 251 `>= 50%` cell area coverage. A creature is hit iff at least one cell of its occupied footprint is inside the shape **and** has unobstructed Line of Effect.
- **Gridless Boundary Rule (`"none"` / `"gridless"`)**: Exact closed-form Euclidean distance `dist` from creature center to the convex shape. Positive-radius creatures require strictly positive 2D overlap (`dist < radius_ft - 1e-6`), preventing tangential adjacent-lane false positives. Point queries (`radius_ft == 0`) use `dist <= 1e-7`.
- **Line of Effect vs Visibility (PHB p. 204)**:
  - Walls and closed/locked/undiscovered-secret doors provide Total Cover and block Line of Effect (`has_line_of_sight` on grid modes; Liang-Barsky 2D segment-vs-obstacle-AABB on gridless).
  - Open doors, Darkness, Fog of War, Blinded, and Invisible conditions **do not** exclude targets.
  - Half cover (`+2`) and three-quarters cover (`+5`) apply to `DES` saving throws only (not `COS`).
- **Allegiance**: Allies inside the area are **never** automatically excluded.
- **Deduplication**: Output `affected_entities` and `affected_names` are strictly deduplicated.

---

## 5. Dragonborn Breath Weapon Integration (PHB 2014 p. 34)

`get_dragonborn_breath_aoe_spec()` derives all geometry from `DRACONIC_ANCESTRY_TABLE`:

- **Line (`5 ft × 30 ft`)**: `Nero` (Acido/DES), `Blu` (Fulmine/DES), `Ottone` (Fuoco/DES), `Bronzo` (Fulmine/DES), `Rame` (Acido/DES).
- **Cone (`15 ft`, 60° aperture)**: `Oro` (Fuoco/DES), `Verde` (Veleno/COS), `Rosso` (Fuoco/DES), `Argento` (Freddo/COS), `Bianco` (Freddo/COS).
- Preserves `DC = 8 + CON_mod + PB`, `2d6 / 3d6 / 4d6 / 5d6` at Lv. 1 / 6 / 11 / 16, `1 Azione`, `1/Short or Long Rest` `"Arma a Soffio"` resource, and zero spell-slot interaction.

---

## 6. Server Authority & Non-DM Secrecy

- **Client Preview Secrecy**: `HexMapCanvas.evaluate_active_aoe_preview()` filters candidates through `_is_token_visible_to_viewer()`, so aiming into Fog of War or over GM-layer/hidden NPCs never leaks hidden positions.
- **Server-Authoritative Execution**: `server/rules/class_abilities.py:handle_class_feature_request("breath_weapon")`:
  1. Verifies actor ownership (`_resolve_actor`), `"breath_weapon"` racial feature, combat turn/incapacitated/surprised checks, action availability, and resource availability (`current >= 1`) **before** spending anything.
  2. In VTT mode (`current_map` present or any geometric parameter provided), validates `area_shape` matches ancestry, verifies client `origin` matches authoritative `actor.position` (`dist <= 1e-2`), validates direction, and **ignores any client-supplied `targets` / `target_name`**.
  3. Recomputes affected creatures via `evaluate_aoe()` with elevation check, Line of Effect, cover bonuses (`DES` saves only), immunities/resistances/vulnerabilities (including implicit racial resistances), and Temp HP absorption.
  4. Invalid requests fail with `ERROR_REPLY` without consuming the resource or action.
  5. `server/dm_optional_tools.py` delegates `racial_trait: breath_weapon` directly to `handle_class_feature_request()` so legacy calls cannot bypass authority.
  6. Preserves a mapless theater-of-the-mind fallback exclusively when `game_state.current_map is None` and no geometric keys are passed (TASK-049 compatibility).

---

## 7. Known Limitations

- Other AoE spells (`Fireball`, `Lightning Bolt`, `Burning Hands`, etc.) still use the existing `CREATE_AOE_REQUEST` / `hex_utils` cell-set flow and are intentionally out of scope for TASK-050.
- `HexMapCanvas` visually centers multi-cell (`Large`/`Huge`/`Gargantuan`) tokens on their anchor coordinate `[q, r]` with a scaled circle radius while `aoe_geometry.py` evaluates their full multi-cell PHB footprint (`2×2`/`3×3`/`4×4` on square; triad/rosette/cluster on hex).
- Free-standing thin wall segments between two adjacent cells are not yet represented in `current_map["walls"]` (walls are cell-based `[q, r]`).
