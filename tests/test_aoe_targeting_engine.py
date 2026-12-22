"""
TASK-050 — Deterministic regression tests for:
  1. Reusable AoE geometry engine (`common.aoe_geometry`) across hex, square, and gridless modes.
  2. Multi-cell creature footprints (Tiny..Gargantuan), boundary precision, total cover vs darkness.
  3. HexMapCanvas live preview, zoom/pan/resize invariance, cancel safety & non-DM FoW secrecy.
  4. All 10 PHB 2014 Dragonborn ancestries (Line 5x30 ft & Cone 15 ft), saves, damage modifiers,
     action economy, resource consumption, cover bonuses, and anti-spoofing server authority.
  5. Real multiplayer TCP loopback E2E workflow (Server + DM + 2 independent ClientGUI players).
"""

from __future__ import annotations

import os
import queue
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from common.character_schema import DRACONIC_ANCESTRY_TABLE, compute_dragonborn_breath_weapon_stats
from common.game_state import GameState, Player
from common.protocol import make_class_feature_request
from common.starter_equipment import apply_class_and_race_starter_kit


class _DummyConn:
    """Minimal mock connection capturing server packets."""

    def __init__(self):
        self.sent = []

    def sendall(self, data):
        pass

    def close(self):
        pass


class _Entity:
    """Lightweight candidate entity for pure geometry unit tests."""

    def __init__(self, name: str, pos, size="Medium", occupied_cells=None, **extra):
        self.name = name
        self.position = list(pos)
        self.size = size
        if occupied_cells is not None:
            self.occupied_cells = list(occupied_cells)
        for k, v in extra.items():
            setattr(self, k, v)


def _make_dragonborn_player(name: str, ancestry: str, level: int = 1, con: int = 14, pos=(0, 0), size="Medium", conn=None):
    p = Player(name, conn=conn)
    p.position = list(pos)
    p.size = size
    p.hp = 40
    p.max_hp = 40
    p.is_party_member = True
    sheet = {
        "name": name,
        "race": "Draconide",
        "subrace": ancestry,
        "draconic_ancestry": ancestry,
        "char_class": "Guerriero",
        "level": level,
        "attributes": {"FOR": 14, "DES": 12, "COS": con, "INT": 10, "SAG": 10, "CAR": 12},
        "custom_resources": [
            {
                "name": "Arma a Soffio",
                "current": 1,
                "max": 1,
                "reset_on": "short",
                "origin": "racial",
                "racial_feature": "breath_weapon",
            }
        ],
    }
    p.full_sheet = sheet
    return p


class TestAoEGeometryEngine(unittest.TestCase):
    """Pure deterministic unit tests for common.aoe_geometry."""

    def test_shape_registry_and_validation_errors(self):
        from common.aoe_geometry import (
            ConeAoE,
            LineAoE,
            SHAPE_REGISTRY,
            evaluate_aoe,
            register_aoe_shape,
        )

        self.assertIn("cone", SHAPE_REGISTRY)
        self.assertIn("line", SHAPE_REGISTRY)
        for future_shape in ("sphere", "cube", "cylinder", "radius"):
            self.assertIn(future_shape, SHAPE_REGISTRY)

        # Validation rejects NaN, inf, zero direction vector, non-positive dims, unknown shape
        with self.assertRaises(ValueError):
            evaluate_aoe(shape="cone", origin=(float("nan"), 0), direction_deg=0.0, length_ft=15.0)
        with self.assertRaises(ValueError):
            evaluate_aoe(shape="line", origin=(0, 0), target_point=(0, 0), length_ft=30.0, width_ft=5.0)
        with self.assertRaises(ValueError):
            evaluate_aoe(shape="cone", origin=(0, 0), direction_deg=0.0, length_ft=0.0)
        with self.assertRaises(ValueError):
            evaluate_aoe(shape="line", origin=(0, 0), direction_deg=0.0, length_ft=30.0, width_ft=-1.0)
        with self.assertRaises(ValueError):
            evaluate_aoe(shape="dodecahedron", origin=(0, 0), direction_deg=0.0, length_ft=15.0)
        with self.assertRaises(ValueError):
            ConeAoE(length_ft=15.0, half_angle_deg=95.0)
        with self.assertRaises(ValueError):
            LineAoE(length_ft=float("inf"), width_ft=5.0)

        # Extensibility hook works cleanly without altering core functions
        class _RingHook(ConeAoE):
            shape_name = "test_hook_ring"

        register_aoe_shape("test_hook_ring", _RingHook)
        try:
            self.assertIn("test_hook_ring", SHAPE_REGISTRY)
        finally:
            SHAPE_REGISTRY.pop("test_hook_ring", None)

    def test_square_cone_and_line_boundaries_and_orientations(self):
        from common.aoe_geometry import evaluate_aoe

        # Cardinal East (0 deg): 15ft cone covers (1,0), (2,-1), (2,0), (2,1), (3,0), excludes (4,0) and origin (0,0)
        res_c0 = evaluate_aoe(shape="cone", origin=(0, 0), direction_deg=0.0, length_ft=15.0, grid_type="square")
        self.assertIn((1, 0), res_c0.affected_cells)
        self.assertIn((2, -1), res_c0.affected_cells)
        self.assertIn((2, 0), res_c0.affected_cells)
        self.assertIn((2, 1), res_c0.affected_cells)
        self.assertIn((3, 0), res_c0.affected_cells)
        self.assertNotIn((0, 0), res_c0.affected_cells)
        self.assertNotIn((4, 0), res_c0.affected_cells)
        self.assertNotIn((1, 2), res_c0.affected_cells)

        # Verify 8+ orientations produce valid deterministic non-empty results
        for deg in (0, 30, 45, 60, 90, 135, 180, 225, 270, 315, 18.435, 37.0):
            rc = evaluate_aoe(shape="cone", origin=(0, 0), direction_deg=deg, length_ft=15.0, grid_type="square")
            rl = evaluate_aoe(shape="line", origin=(0, 0), direction_deg=deg, length_ft=30.0, width_ft=5.0, grid_type="square")
            self.assertTrue(rc.affected_cells, f"Empty square cone at {deg}")
            self.assertTrue(rl.affected_cells, f"Empty square line at {deg}")
            self.assertNotIn((0, 0), rc.affected_cells)
            self.assertNotIn((0, 0), rl.affected_cells)

        # Cardinal South (90 deg): 5x30 ft line hits exactly (0,1)..(0,6) and NOT (0,7) or side lanes (+/-1, *)
        res_l90 = evaluate_aoe(shape="line", origin=(0, 0), target_point=(0, 4), length_ft=30.0, width_ft=5.0, grid_type="square")
        self.assertEqual(sorted(res_l90.affected_cells), [(0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0, 6)])

        # Diagonal NE (45 deg): cells (1,1),(2,2),(3,3),(4,4) are within 30 ft (hypot(4,4)*5 = 28.28 <= 30)
        # (5,5) is 35.36 ft > 30 ft -> excluded
        res_l45 = evaluate_aoe(shape="line", origin=(0, 0), target_point=(3, 3), length_ft=30.0, width_ft=5.0, grid_type="square")
        self.assertIn((1, 1), res_l45.affected_cells)
        self.assertIn((4, 4), res_l45.affected_cells)
        self.assertNotIn((5, 5), res_l45.affected_cells)

    def test_hex_cone_and_line_orientations_and_exact_symmetry(self):
        from common.aoe_geometry import evaluate_aoe

        # Hex 6-direction symmetry: direction along (1,0) -> exact 6 cells in 30ft line
        res_line = evaluate_aoe(shape="line", origin=(0, 0), target_point=(3, 0), length_ft=30.0, width_ft=5.0, grid_type="hex")
        self.assertEqual(sorted(res_line.affected_cells), [(1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0)])

        # 15ft cone along all 6 hex principal directions has identical cell count (7 cells)
        counts = []
        for dq, dr in ((1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)):
            rc = evaluate_aoe(shape="cone", origin=(0, 0), target_point=(dq, dr), length_ft=15.0, grid_type="hex")
            self.assertIn((dq, dr), rc.affected_cells)
            self.assertNotIn((0, 0), rc.affected_cells)
            counts.append(len(rc.affected_cells))
        self.assertEqual(len(set(counts)), 1, f"Hex cone should be symmetric across 6 directions, got {counts}")
        self.assertEqual(counts[0], 7)

        # Non-cardinal angle 0 deg on hex grid works deterministically
        rc0 = evaluate_aoe(shape="cone", origin=(0, 0), direction_deg=0.0, length_ft=15.0, grid_type="hex")
        self.assertGreater(len(rc0.affected_cells), 0)

    def test_gridless_continuous_intersection_and_tangent_exclusion(self):
        from common.aoe_geometry import evaluate_aoe

        caster = _Entity("Dragon", (0.0, 0.0))
        # Adjacent lane at y=1.0 cell (+5.0 ft) merely kisses the 5ft-wide line edge -> must NOT be hit
        tangent = _Entity("TangentBystander", (2.0, 1.0))
        # Fractional offset y=0.6 cell (+3.0 ft) genuinely overlaps the 5ft line (dist=3.0, half_w=2.5, r=2.5 -> 0.5 < 2.5)
        clipper = _Entity("EdgeClipper", (2.0, 0.6))
        # Beyond 30 ft + radius: caster center 2.5ft + 30ft = 32.5ft; center at q=6.5 (35.0ft) just kisses edge -> excluded
        far_tangent = _Entity("FarTangent", (6.5, 0.0))
        # Fractional q=6.4 (34.5ft): disk [32.0, 37.0] overlaps beam edge at 32.5 -> included
        far_hit = _Entity("FarClipper", (6.4, 0.0))
        # Exact center inside line
        inline = _Entity("Inline", (4.0, 0.0))

        res = evaluate_aoe(
            shape="line",
            origin=(0.0, 0.0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="none",
            candidates=[caster, tangent, clipper, far_tangent, far_hit, inline],
            origin_entity=caster,
        )
        self.assertEqual(set(res.affected_names), {"EdgeClipper", "FarClipper", "Inline"})
        self.assertNotIn("TangentBystander", res.affected_names)
        self.assertNotIn("FarTangent", res.affected_names)
        self.assertNotIn("Dragon", res.affected_names)

        # Cone on gridless with ally inclusion (allegiance never excludes)
        ally = _Entity("AllyPaladin", (2.0, 0.4), is_party_member=True)
        behind = _Entity("Behind", (-1.0, 0.0))
        res_cone = evaluate_aoe(
            shape="cone",
            origin=(0.0, 0.0),
            direction_deg=0.0,
            length_ft=15.0,
            grid_type="gridless",
            candidates=[caster, ally, behind],
            origin_entity=caster,
        )
        self.assertEqual(res_cone.affected_names, ["AllyPaladin"])

    def test_multicell_footprints_deduplication_and_caster_reach(self):
        from common.aoe_geometry import evaluate_aoe, get_entity_occupied_cells

        self.assertEqual(len(get_entity_occupied_cells((2, 2), "Tiny", "square")), 1)
        self.assertEqual(len(get_entity_occupied_cells((2, 2), "Medium", "square")), 1)
        self.assertEqual(len(get_entity_occupied_cells((2, 2), "Large", "square")), 4)
        self.assertEqual(len(get_entity_occupied_cells((2, 2), "Huge", "square")), 9)
        self.assertEqual(len(get_entity_occupied_cells((2, 2), "Gargantuan", "square")), 16)

        self.assertEqual(len(get_entity_occupied_cells((0, 0), "Large", "hex")), 3)
        self.assertEqual(len(get_entity_occupied_cells((0, 0), "Huge", "hex")), 7)
        self.assertEqual(len(get_entity_occupied_cells((0, 0), "Gargantuan", "hex")), 19)

        # Large 2x2 Ogre anchored at (3, -1) occupies {(3,-1),(4,-1),(3,0),(4,0)}
        # Eastward 5x30 ft line hits ONLY row r=0 ((3,0),(4,0)), NOT anchor (3,-1), and must report Ogre ONCE
        ogre = _Entity("Ogre", (3, -1), size="Large")
        res_sq = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="square",
            candidates=[ogre, ogre],  # duplicate candidate input too
        )
        self.assertEqual(res_sq.affected_names, ["Ogre"])

        # Huge 3x3 Dragon caster anchored at (0,0) shifts emit origin forward so breath reaches past its body
        huge_caster = _Entity("HugeDragon", (0, 0), size="Huge")
        far_target = _Entity("FarKnight", (8, 1), size="Medium")
        res_huge = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="square",
            candidates=[huge_caster, far_target],
            origin_entity=huge_caster,
        )
        self.assertIn("FarKnight", res_huge.affected_names)
        self.assertNotIn("HugeDragon", res_huge.affected_names)

        # Multi-hex Large creature hit via non-anchor hex (1, 0) -> anchor (0, 1)
        hex_beast = _Entity("HexBeast", (0, 1), size="Large")  # occupies (0,1),(1,1),(0,2)
        res_hx = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            target_point=(1, 0),
            length_ft=30.0,
            width_ft=5.0,
            grid_type="hex",
            candidates=[hex_beast],
        )
        self.assertEqual(res_hx.affected_names, [])  # (0,1),(1,1),(0,2) all off line r=0
        hex_beast2 = _Entity("HexBeastHit", (1, -1), size="Large")  # occupies (1,-1),(2,-1),(1,0) -> hits (1,0)!
        res_hx2 = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            target_point=(1, 0),
            length_ft=30.0,
            width_ft=5.0,
            grid_type="hex",
            candidates=[hex_beast2],
        )
        self.assertEqual(res_hx2.affected_names, ["HexBeastHit"])

    def test_total_cover_walls_doors_vs_unseen_and_darkness(self):
        from common.aoe_geometry import evaluate_aoe

        caster = _Entity("Caster", (0, 0))
        in_front = _Entity("FrontGob", (1, 0))
        behind_wall = _Entity("WallGob", (3, 0))
        behind_closed_door = _Entity("DoorGob", (4, 0))
        in_darkness = _Entity("ShadowGob", (2, 0), is_hidden=True, conditions=["Invisibile"])

        # Wall at (2, 0) blocks (3, 0) & (4, 0) on square grid, does NOT block (1, 0)
        res_wall = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="square",
            walls=[[2, 0]],
            candidates=[caster, in_front, behind_wall, behind_closed_door],
            origin_entity=caster,
        )
        self.assertEqual(res_wall.affected_names, ["FrontGob"])
        self.assertEqual(set(res_wall.blocked_by_cover_names), {"WallGob", "DoorGob"})

        # Closed door at (3, 0) blocks (4, 0); opening the door lets the breath hit (4, 0)
        closed_door = [{"q": 3, "r": 0, "state": "closed"}]
        res_cd = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="square",
            doors=closed_door,
            candidates=[caster, in_front, behind_closed_door],
            origin_entity=caster,
        )
        self.assertEqual(res_cd.affected_names, ["FrontGob"])
        self.assertIn("DoorGob", res_cd.blocked_by_cover_names)

        open_door = [{"q": 3, "r": 0, "state": "open"}]
        res_od = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="square",
            doors=open_door,
            candidates=[caster, in_front, behind_closed_door],
            origin_entity=caster,
        )
        self.assertEqual(set(res_od.affected_names), {"FrontGob", "DoorGob"})

        # Invisible/darkness target is STILL hit when there is no total cover
        res_dark = evaluate_aoe(
            shape="line",
            origin=(0, 0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="square",
            candidates=[caster, in_darkness],
            origin_entity=caster,
        )
        self.assertEqual(res_dark.affected_names, ["ShadowGob"])

        # Gridless Liang-Barsky wall blocking
        res_gl_wall = evaluate_aoe(
            shape="line",
            origin=(0.0, 0.0),
            direction_deg=0.0,
            length_ft=30.0,
            width_ft=5.0,
            grid_type="none",
            walls=[[2, 0]],
            candidates=[caster, in_front, behind_wall],
            origin_entity=caster,
        )
        self.assertEqual(res_gl_wall.affected_names, ["FrontGob"])
        self.assertEqual(res_gl_wall.blocked_by_cover_names, ["WallGob"])


class TestHexMapCanvasAoEPreview(unittest.TestCase):
    """Canvas coordinate invariance, live preview, cancel safety & FoW secrecy."""

    def test_zoom_pan_resize_invariance_and_fow_secrecy(self):
        from components.ui_components import HexMapCanvas

        root = tk.Tk()
        root.withdraw()
        try:
            canvas = HexMapCanvas(root, width=640, height=480)
            canvas.pack(fill=tk.BOTH, expand=True)
            for grid_type in ("hex", "square", "none"):
                map_data = {
                    "name": f"Map-{grid_type}",
                    "grid_type": grid_type,
                    "hex_size": 30,
                    "hexes": [[q, r] for q in range(-2, 10) for r in range(-4, 6)],
                    "walls": [[2, 1]],
                    "doors": [],
                    "fow_enabled": True,
                    "fow_revealed": [[q, r] for q in range(0, 6) for r in range(-2, 3)],
                }
                players_data = {
                    "Hero": {"name": "Hero", "position": [0, 0], "size": "Medium", "is_party_member": True, "vision_radius": 6},
                    "VisibleGob": {"name": "VisibleGob", "position": [2, 0], "size": "Medium", "hp": 10, "max_hp": 10},
                    "SecretGMGob": {"name": "SecretGMGob", "position": [1, 0], "layer": "gm", "hp": 10, "max_hp": 10},
                    "HiddenGob": {"name": "HiddenGob", "position": [3, 0], "is_hidden": True, "hp": 10, "max_hp": 10},
                    "BehindWall": {"name": "BehindWall", "position": [4, 1], "hp": 10, "max_hp": 10},
                }
                canvas.is_dm = False
                canvas.update_data(map_data, players_data, player_name="Hero")
                canvas.aoe_preview_params = {
                    "engine": "tactical_aoe",
                    "type": "line",
                    "shape": "line",
                    "origin": [0, 0],
                    "origin_entity_name": "Hero",
                    "length_ft": 30.0,
                    "width_ft": 5.0,
                    "color": "#38BDF8",
                    "label": "Arma a Soffio (Blu)",
                    "save_label": "TS DES CD 13",
                    "cancel_on_right_click": True,
                }

                from common.aoe_geometry import map_coord_to_world_feet
                aim_ft = map_coord_to_world_feet((4, 0), grid_type=grid_type)

                # Baseline preview at zoom=1.0, 640x480
                root.geometry("640x480")
                canvas.zoom_level = 1.0
                canvas.pan_offset_x, canvas.pan_offset_y = 120.0, 180.0
                canvas.redraw()
                res_base = canvas.evaluate_active_aoe_preview(hover_world_ft=aim_ft)
                self.assertIn("VisibleGob", res_base.affected_names)
                self.assertNotIn("SecretGMGob", res_base.affected_names, "Must NOT leak GM-layer token in player preview")
                self.assertNotIn("HiddenGob", res_base.affected_names, "Must NOT leak hidden token in player preview")

                # Vary zoom, pan, and canvas size -> exact same affected set!
                for z, px, py, geom in ((0.35, 10.0, 10.0, "640x480"), (2.8, -320.0, 40.0, "1280x720"), (1.45, 500.0, -250.0, "1600x900")):
                    root.geometry(geom)
                    canvas.zoom_level = z
                    canvas.pan_offset_x, canvas.pan_offset_y = px, py
                    canvas.redraw()
                    res_z = canvas.evaluate_active_aoe_preview(hover_world_ft=aim_ft)
                    self.assertEqual(res_z.affected_names, res_base.affected_names, f"Grid {grid_type} zoom {z} mismatch")
                    self.assertEqual(res_z.affected_cells, res_base.affected_cells, f"Grid {grid_type} zoom {z} cells mismatch")

                # Preview items are tagged separately and ESC clears them cleanly
                canvas._draw_aoe_preview(hover_world_ft=aim_ft)
                self.assertGreater(len(canvas.find_withtag("aoe_preview")), 0)
                canvas._on_escape_press()
                self.assertIsNone(canvas.aoe_preview_params)
                self.assertEqual(len(canvas.find_withtag("aoe_preview")), 0)
        finally:
            if root.winfo_exists():
                root.destroy()


class TestDragonbornBreathWeaponAllAncestries(unittest.TestCase):
    """Combat integration tests across all 10 PHB 2014 Dragonborn ancestries & server authority."""

    def test_all_ten_ancestries_geometry_damage_save_resistance_cover_and_antispoof(self):
        from server.rules.class_abilities import handle_class_feature_request

        for anc_it, info in DRACONIC_ANCESTRY_TABLE.items():
            gs = GameState(queue.Queue())
            gs.combat_active = True
            gs.create_map("Arena", cols=12, rows=10, grid_type="square")
            conn = _DummyConn()
            actor = _make_dragonborn_player("Balasar", anc_it, level=6, con=16, pos=(0, 3), conn=conn)
            # Lv.6 PB=+3, CON 16 (+3) -> DC 14, 3d6
            bw = compute_dragonborn_breath_weapon_stats(actor)
            self.assertEqual(bw["save_dc"], 14)
            self.assertEqual(bw["damage_dice"], "3d6")
            self.assertEqual(bw["area_shape"], info["area_shape"])
            self.assertEqual(bw["save_ability"], info["save_ability"])

            # Target at (5, 3) (25ft east): hit by 30ft Line, OUT of 15ft Cone
            far_line_tgt = Player("FarLine")
            far_line_tgt.position = [5, 3]
            far_line_tgt.hp = 30
            far_line_tgt.max_hp = 30
            far_line_tgt.full_sheet = {"attributes": {"DES": 10, "COS": 10}}

            # Target at (2, 2) (10ft E, 5ft N): hit by 15ft Cone, OUT of 5ft-wide Line
            wide_cone_tgt = Player("WideCone")
            wide_cone_tgt.position = [2, 2]
            wide_cone_tgt.hp = 30
            wide_cone_tgt.max_hp = 30
            wide_cone_tgt.full_sheet = {"attributes": {"DES": 10, "COS": 10}}

            # Target directly east at (2, 3) (10ft): hit by BOTH; give it matching immunity on save-test run
            close_tgt = Player("CloseRes")
            close_tgt.position = [2, 3]
            close_tgt.hp = 30
            close_tgt.max_hp = 30
            close_tgt.damage_resistances = [info["damage_type"]]
            close_tgt.full_sheet = {"attributes": {"DES": 10, "COS": 10}}

            # Spoofed bystander completely behind caster at (0, 0)
            spoof_tgt = Player("SpoofSafe")
            spoof_tgt.position = [0, 0]
            spoof_tgt.hp = 30
            spoof_tgt.max_hp = 30
            spoof_tgt.full_sheet = {"attributes": {"DES": 10, "COS": 10}}

            gs.players.extend([actor, far_line_tgt, wide_cone_tgt, close_tgt, spoof_tgt])
            gs.turn_order = ["Balasar", "FarLine", "WideCone", "CloseRes", "SpoofSafe"]
            gs.turn_index = 0

            # Spoofed targets list MUST be ignored; server computes geometry authoritatively
            with patch("server.rules.class_abilities.send_message", side_effect=lambda c, m: c.sent.append(m)), \
                 patch("server.rules.class_abilities.broadcast"), \
                 patch("random.randint", side_effect=[4, 4, 4, 5, 5, 5, 5]):  # raw=12, all saves fail
                handle_class_feature_request(
                    {
                        "feature": "breath_weapon",
                        "origin": [0, 3],
                        "direction_deg": 0.0,
                        "area_shape": info["area_shape"],
                        "targets": ["SpoofSafe"],  # spoof attempt!
                    },
                    actor,
                    gs,
                )

            self.assertEqual(spoof_tgt.hp, 30, f"{anc_it}: spoofed target must never take damage")
            self.assertEqual(close_tgt.hp, 24, f"{anc_it}: resistance must halve 12 -> 6")
            if info["area_shape"] == "line":
                self.assertEqual(far_line_tgt.hp, 18, f"{anc_it} line must hit (5,3) for 12")
                self.assertEqual(wide_cone_tgt.hp, 30, f"{anc_it} line must miss (2,2)")
            else:
                self.assertEqual(wide_cone_tgt.hp, 18, f"{anc_it} cone must hit (2,2) for 12")
                self.assertEqual(far_line_tgt.hp, 30, f"{anc_it} cone must miss (5,3)")
            self.assertTrue(actor.has_acted_this_turn)
            res_bw = next(r for r in actor.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")
            self.assertEqual(res_bw["current"], 0)
            self.assertEqual(actor.full_sheet.get("spell_slots", {}), {})

    def test_immunity_vulnerability_temp_hp_half_cover_and_invalid_request_no_spend(self):
        from server.rules.class_abilities import handle_class_feature_request

        gs = GameState(queue.Queue())
        gs.combat_active = True
        gs.create_map("CoverArena", cols=10, rows=8, grid_type="square")
        gs.current_map["half_cover"] = [[1, 3]]  # +2 on DEX saves (not CON)

        conn = _DummyConn()
        actor = _make_dragonborn_player("RedDB", "Rosso", level=1, con=14, pos=(0, 3), conn=conn)
        # Lv.1 PB=+2, CON 14 (+2) -> DC 12, 2d6
        # With half cover at (1,3), target at (2,3) DES+0 +2 cover = +2; d20=10 -> 12 >= 12 (SAVE!)
        cover_tgt = Player("CoverGob")
        cover_tgt.position = [2, 3]
        cover_tgt.hp = 20
        cover_tgt.max_hp = 20
        cover_tgt.temp_hp = 3
        cover_tgt.full_sheet = {"attributes": {"DES": 10}}

        imm_tgt = Player("FireImm")
        imm_tgt.position = [1, 3]
        imm_tgt.hp = 20
        imm_tgt.max_hp = 20
        imm_tgt.damage_immunities = ["Fire"]
        imm_tgt.full_sheet = {"attributes": {"DES": 10}}

        vul_tgt = Player("FireVul")
        vul_tgt.position = [2, 2]
        vul_tgt.hp = 30
        vul_tgt.max_hp = 30
        vul_tgt.damage_vulnerabilities = ["Fuoco"]
        vul_tgt.full_sheet = {"attributes": {"DES": 10}}

        gs.players.extend([actor, cover_tgt, imm_tgt, vul_tgt])
        gs.turn_order = ["RedDB", "CoverGob", "FireImm", "FireVul"]
        gs.turn_index = 0

        # Invalid shape mismatch ("line" for Red Dragonborn) -> rejected, 0 spend!
        with patch("server.rules.class_abilities.send_message", side_effect=lambda c, m: c.sent.append(m)), \
             patch("server.rules.class_abilities.broadcast"):
            handle_class_feature_request(
                {"feature": "breath_weapon", "origin": [0, 3], "direction_deg": 0.0, "area_shape": "line"},
                actor,
                gs,
            )
        self.assertFalse(actor.has_acted_this_turn)
        self.assertEqual(actor.full_sheet["custom_resources"][0]["current"], 1)
        self.assertEqual(conn.sent[-1]["type"], "ERROR_REPLY")

        # Spoofed origin -> rejected, 0 spend!
        with patch("server.rules.class_abilities.send_message", side_effect=lambda c, m: c.sent.append(m)), \
             patch("server.rules.class_abilities.broadcast"):
            handle_class_feature_request(
                {"feature": "breath_weapon", "origin": [5, 5], "direction_deg": 0.0, "area_shape": "cone"},
                actor,
                gs,
            )
        self.assertFalse(actor.has_acted_this_turn)
        self.assertEqual(actor.full_sheet["custom_resources"][0]["current"], 1)

        # Valid execution: raw = 5+5 = 10; cover_tgt saves (10+2>=12) -> 5 dmg (3 temp_hp + 2 hp = 18);
        # imm_tgt -> 0 dmg (20); vul_tgt fails (5<12) -> 20 dmg (10)
        with patch("server.rules.class_abilities.send_message", side_effect=lambda c, m: c.sent.append(m)), \
             patch("server.rules.class_abilities.broadcast"), \
             patch("random.randint", side_effect=[5, 5, 10, 5, 5]):
            handle_class_feature_request(
                {"feature": "breath_weapon", "origin": [0, 3], "direction_deg": 0.0, "area_shape": "cone"},
                actor,
                gs,
            )
        self.assertEqual(cover_tgt.temp_hp, 0)
        self.assertEqual(cover_tgt.hp, 18)
        self.assertEqual(imm_tgt.hp, 20)
        self.assertEqual(vul_tgt.hp, 10)
        self.assertTrue(actor.has_acted_this_turn)
        self.assertEqual(actor.full_sheet["custom_resources"][0]["current"], 0)

    def test_optional_tool_breath_weapon_delegates_authoritatively(self):
        from server.dm_optional_tools import handle_optional_rule_action_request

        gs = GameState(queue.Queue())
        gs.combat_active = True
        gs.create_map("OptArena", cols=8, rows=8, grid_type="square")
        conn = _DummyConn()
        wiz = Player("NotDragon", conn=conn)
        wiz.position = [0, 0]
        wiz.full_sheet = {"name": "NotDragon", "race": "Umano", "char_class": "Mago", "level": 3, "attributes": {"COS": 12}}
        gs.players.append(wiz)

        with patch("server.rules.class_abilities.send_message", side_effect=lambda c, m: c.sent.append(m)), \
             patch("server.dm_optional_tools.send_message", side_effect=lambda c, m: c.sent.append(m)), \
             patch("server.rules.class_abilities.broadcast"):
            handle_optional_rule_action_request({"action": "racial_trait", "trait": "breath_weapon"}, wiz, gs)
        self.assertTrue(any(m.get("type") == "ERROR_REPLY" for m in conn.sent))
        self.assertFalse(wiz.has_acted_this_turn)


class TestBreathWeaponMultiplayerE2E(unittest.TestCase):
    """Real TCP loopback E2E: 1 Server + DM state + 2 independent ClientGUI players."""

    def _close_client_gui(self, cli, win):
        try:
            with patch("client.client.messagebox.askokcancel", return_value=True):
                if getattr(cli, "master", None) and cli.master.winfo_exists():
                    cli.on_closing()
                else:
                    cli.disconnect()
        except Exception:
            try:
                cli.disconnect()
            except Exception:
                pass
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass

    def _pump_clients(self, clients, duration_s=0.05):
        end = time.monotonic() + duration_s
        while time.monotonic() < end:
            for cli in clients:
                try:
                    cli.process_queue()
                except Exception:
                    pass
                try:
                    if cli.master.winfo_exists():
                        cli.master.update_idletasks()
                except Exception:
                    pass
            time.sleep(0.01)

    def test_real_tcp_preview_cancel_confirm_broadcast_and_reconnect_idempotency(self):
        from client.character_manager import Character, CharacterManager
        from client.client import ClientGUI
        from common.hex_utils import Hex
        from common.network_utils import broadcast
        from common.protocol import make_game_state
        from server.network import Server

        with tempfile.TemporaryDirectory(prefix="dnd_t050_mp_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text("[]", encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")

            with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_SETTINGS_PATH": settings_p, "DND_CHARACTERS_PATH": chars_p}):
                db_char = Character(name="BalasarMP", race="Draconide", char_class="Guerriero", level=1)
                db_char.subrace = "Blu"
                db_char.draconic_ancestry = "Blu"
                db_char.attributes.update({"FOR": 16, "DES": 10, "COS": 14, "INT": 10, "SAG": 10, "CAR": 10})
                db_char.hp_max = 12
                db_char.hp_current = 12
                apply_class_and_race_starter_kit(db_char)

                ally_char = Character(name="AllyMP", race="Umano", char_class="Guerriero", level=1)
                ally_char.attributes.update({"FOR": 14, "DES": 10, "COS": 14, "INT": 10, "SAG": 10, "CAR": 10})
                ally_char.hp_max = 24
                ally_char.hp_current = 24

                mgr = CharacterManager()
                mgr.add_character(db_char)
                mgr.add_character(ally_char)

                gui_q = queue.Queue()
                root = tk.Tk()
                root.withdraw()
                top_a = tk.Toplevel(root)
                top_a.withdraw()
                top_b = tk.Toplevel(root)
                top_b.withdraw()
                cli_a = None
                cli_b = None
                srv = None
                srv_thread = None

                try:
                    with patch("server.network.VoiceServer", return_value=MagicMock()), patch(
                        "client.client.VoiceClient", return_value=MagicMock()
                    ):
                        srv = Server("127.0.0.1", 0, gui_q)
                        gs = srv.game_state
                        gs.create_map("MultiplayerArena", cols=12, rows=10, grid_type="square")
                        gs.current_map["walls"] = [[3, 4]]

                        srv_thread = threading.Thread(target=srv.start, daemon=True)
                        srv_thread.start()
                        deadline = time.monotonic() + 3.0
                        while time.monotonic() < deadline and (not srv.running or srv.server_socket is None):
                            time.sleep(0.02)
                        self.assertTrue(srv.running and srv.server_socket is not None)
                        port = srv.server_socket.getsockname()[1]

                        with patch.object(ClientGUI, "process_queue", return_value=None):
                            cli_a = ClientGUI(top_a, initial_character=db_char)
                            cli_b = ClientGUI(top_b, initial_character=ally_char)

                        cli_a.perform_connect(f"127.0.0.1:{port}", db_char, async_connect=False)
                        cli_b.perform_connect(f"127.0.0.1:{port}", ally_char, async_connect=False)

                        deadline = time.monotonic() + 3.0
                        while time.monotonic() < deadline:
                            self._pump_clients([cli_a, cli_b], 0.03)
                            p_a = gs.find_player("BalasarMP")
                            p_b = gs.find_player("AllyMP")
                            if p_a is not None and p_b is not None and p_a.full_sheet and p_b.full_sheet:
                                break
                        self.assertIsNotNone(p_a)
                        self.assertIsNotNone(p_b)

                        p_a.position = [1, 4]
                        p_b.position = [2, 4]  # Ally in line path -> MUST be hit (no friendly-fire exclusion)
                        p_b.hp = 24
                        p_b.max_hp = 24
                        gob_wall = Player("BehindWallMP")
                        gob_wall.position = [4, 4]  # Behind wall at [3,4]
                        gob_wall.hp = 20
                        gob_wall.max_hp = 20
                        gs.players.append(gob_wall)
                        gs.combat_active = True
                        gs.turn_order = ["BalasarMP", "AllyMP", "BehindWallMP"]
                        gs.turn_index = 0
                        broadcast(gs, make_game_state(gs.get_state_dict()))

                        deadline = time.monotonic() + 3.0
                        while time.monotonic() < deadline:
                            self._pump_clients([cli_a, cli_b], 0.03)
                            if "BalasarMP" in cli_a.players_data and "AllyMP" in cli_b.players_data:
                                break
                        self.assertIn("BalasarMP", cli_a.players_data)
                        self.assertIn("AllyMP", cli_b.players_data)

                        # 1. Start targeting -> preview -> rotate -> cancel (0 resource spent)
                        self.assertTrue(cli_a.start_breath_weapon_targeting())
                        self.assertTrue(cli_a.aoe_mode)
                        self.assertEqual(cli_a.map_canvas.aoe_preview_params["shape"], "line")
                        cli_a.map_canvas._draw_aoe_preview(hover_hex=Hex(5, 4))
                        self.assertIn("AllyMP", cli_a.map_canvas._last_aoe_preview_result.affected_names)
                        # Rotate North -> AllyMP no longer in line
                        cli_a.map_canvas._draw_aoe_preview(hover_hex=Hex(1, 1))
                        self.assertNotIn("AllyMP", cli_a.map_canvas._last_aoe_preview_result.affected_names)
                        # Cancel safely via ESC
                        cli_a._on_key_escape(None)
                        self.assertFalse(cli_a.aoe_mode)
                        self.assertIsNone(cli_a.map_canvas.aoe_preview_params)
                        self.assertEqual(next(r for r in p_a.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 1)
                        self.assertFalse(p_a.has_acted_this_turn)

                        # 2. Start targeting again -> confirm East (click [5, 4])
                        self.assertTrue(cli_a.start_breath_weapon_targeting())
                        cli_a.map_canvas._draw_aoe_preview(hover_hex=Hex(5, 4))
                        with patch("random.randint", side_effect=[4, 4, 3]):  # 8 lightning dmg, Ally fails DES save -> 16 HP
                            cli_a.on_hex_click(Hex(5, 4))
                            deadline = time.monotonic() + 3.0
                            while time.monotonic() < deadline:
                                self._pump_clients([cli_a, cli_b], 0.03)
                                bw_cur = next(r for r in p_a.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"]
                                if p_b.hp == 16 and bw_cur == 0:
                                    break

                        self.assertEqual(p_b.hp, 16)
                        self.assertEqual(gob_wall.hp, 20, "Wall at [3,4] must shield BehindWallMP")
                        self.assertTrue(p_a.has_acted_this_turn)
                        self.assertEqual(next(r for r in p_a.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 0)

                        # Both clients receive consistent authoritative state
                        deadline = time.monotonic() + 3.0
                        while time.monotonic() < deadline:
                            self._pump_clients([cli_a, cli_b], 0.03)
                            if cli_b.players_data.get("AllyMP", {}).get("hp") == 16 and cli_a.players_data.get("AllyMP", {}).get("hp") == 16:
                                break
                        self.assertEqual(cli_b.players_data.get("AllyMP", {}).get("hp"), 16)
                        self.assertEqual(cli_a.players_data.get("AllyMP", {}).get("hp"), 16)

                        # 3. Duplicate resend & disconnect/reconnect do NOT re-apply damage or restore resource
                        cli_a.network.send(make_class_feature_request("breath_weapon", origin=[1, 4], direction_deg=0.0, area_shape="line"))
                        self._pump_clients([cli_a, cli_b], 0.15)
                        self.assertEqual(p_b.hp, 16)
                        self.assertEqual(next(r for r in p_a.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 0)

                        cli_a.disconnect()
                        cli_a.handle_disconnection(silent=True)
                        self.assertFalse(cli_a.is_connected)
                        cli_a.perform_connect(f"127.0.0.1:{port}", db_char, async_connect=False)
                        self._pump_clients([cli_a, cli_b], 0.25)
                        self.assertEqual(p_b.hp, 16)
                        self.assertEqual(next(r for r in p_a.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 0)
                finally:
                    if cli_a is not None:
                        self._close_client_gui(cli_a, top_a)
                    if cli_b is not None:
                        self._close_client_gui(cli_b, top_b)
                    if srv is not None:
                        try:
                            srv.stop()
                        except Exception:
                            pass
                    if srv_thread is not None:
                        srv_thread.join(timeout=2.0)
                    try:
                        root.destroy()
                    except tk.TclError:
                        pass


if __name__ == "__main__":
    unittest.main()
