"""Phase 8 TASK-054: Real Tkinter canvas interactions, CommandPalette & 3D dice ergonomics tests."""

import os
import queue
import sys
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ["DND_MOCK_AUDIO"] = "1"

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.game_state import GameState, Player
from common.hex_utils import Hex
from common.i18n import get_language, set_language
from components.command_palette import CommandPaletteDialog, ToastNotification
from components.dice_3d_canvas import Dice3DOverlay, play_dice_bounce_sound
from components.ui_components import HexMapCanvas
from server.rules.movement import handle_move_request


def _make_canvas(root, width=800, height=600, is_dm=False):
    canvas = HexMapCanvas(root, width=width, height=height)
    canvas.pack(fill=tk.BOTH, expand=True)
    canvas.is_dm = is_dm
    canvas.player_name = "Eroe" if not is_dm else "DM"
    root.geometry(f"{width}x{height}+0+0")
    root.update_idletasks()
    root.update()
    map_data = {
        "name": "Sala Test",
        "grid_type": "hex",
        "hex_size": 30,
        "origin_offset": [100, 100],
        "hexes": [[q, r] for q in range(6) for r in range(6)],
        "walls": [],
        "doors": [{"q": 1, "r": 1, "state": "closed", "name": "Porta Est"}],
        "loots": [{"q": 2, "r": 1, "gold": 15, "items": []}],
        "fow_enabled": False,
        "fow_revealed": [],
    }
    players_data = {
        "Eroe": {"name": "Eroe", "position": [0, 0], "hp": 24, "hp_max": 24, "is_party_member": True},
        "Goblin": {"name": "Goblin", "position": [2, 2], "hp": 7, "hp_max": 7, "is_party_member": False},
    }
    canvas.update_data(map_data, players_data, player_name=canvas.player_name, combat_active=True, combat_order=["Eroe", "Goblin"])
    root.update_idletasks()
    return canvas


def _hex_screen_xy(canvas, q, r):
    wx, wy = canvas.hex_layout.hex_to_pixel(Hex(q, r))
    return int(wx * canvas.zoom_level + canvas.pan_offset_x), int(wy * canvas.zoom_level + canvas.pan_offset_y)


class TestTask054CanvasHudInteractions(unittest.TestCase):
    def setUp(self):
        self.orig_lang = get_language()
        set_language("it")
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        set_language(self.orig_lang)
        ToastNotification._active_toasts.clear()
        try:
            for after_id in self.root.tk.call("after", "info"):
                try:
                    self.root.after_cancel(after_id)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_drag_deadzone_and_same_hex_server_noop(self):
        canvas = _make_canvas(self.root, is_dm=False)
        drops = []
        canvas.on_hex_click_callback = lambda hx: None
        canvas.on_token_drop_callback = lambda name, q, r: drops.append((name, q, r))

        sx, sy = _hex_screen_xy(canvas, 0, 0)
        canvas._on_canvas_click(SimpleNamespace(x=sx, y=sy, state=0))
        # Micro jitter (< 6px) should not trigger drop callback
        canvas._on_canvas_drag(SimpleNamespace(x=sx + 2, y=sy + 2, state=0))
        self.assertEqual(canvas.find_withtag("ghost_token"), ())
        canvas._on_canvas_release(SimpleNamespace(x=sx + 2, y=sy + 2, state=0))
        self.assertEqual(drops, [])

        # Real drag (>= 6px) to [1, 0] drops cleanly
        tx, ty = _hex_screen_xy(canvas, 1, 0)
        canvas._on_canvas_click(SimpleNamespace(x=sx, y=sy, state=0))
        canvas._on_canvas_drag(SimpleNamespace(x=tx, y=ty, state=0))
        self.assertTrue(len(canvas.find_withtag("ghost_path")) > 0)
        canvas._on_canvas_release(SimpleNamespace(x=tx, y=ty, state=0))
        self.assertEqual(drops, [("Eroe", 1, 0)])

        # Server handle_move_request to same hex is a silent no-op without consuming speed
        gs = GameState(queue.Queue())
        gs.current_map = {"grid_type": "hex", "walls": [], "scale_type": "tactical"}
        hero = Player("Eroe")
        hero.hp = 30
        hero.max_hp = 30
        hero.is_party_member = True
        hero.position = [1, 2]
        hero.movement_spent_this_turn = 1
        gs.add_player(hero)
        handle_move_request({"to": [1, 2]}, hero, gs)
        self.assertEqual(hero.position, [1, 2])
        self.assertEqual(hero.movement_spent_this_turn, 1)

    def test_modifier_clicks_and_non_dm_cover_gate(self):
        canvas = _make_canvas(self.root, is_dm=False)
        hex_clicks = []
        pings = []
        rclicks = []
        cover_calls = []
        canvas.on_hex_click_callback = lambda hx: hex_clicks.append((hx.q, hx.r))
        canvas.set_on_ping_callback(lambda hx: pings.append((hx.q, hx.r)))
        canvas.set_on_hex_right_click_callback(lambda ev, hx, tok: rclicks.append((hx.q, hx.r, tok)))
        canvas.set_on_cover_toggle_callback(lambda q, r, ct: cover_calls.append((q, r, ct)))

        # Shift+Click on enemy toggles target on then off
        gx, gy = _hex_screen_xy(canvas, 2, 2)
        canvas._on_canvas_click(SimpleNamespace(x=gx, y=gy, state=0x0001))
        self.assertEqual(canvas.current_target_name, "Goblin")
        canvas._on_canvas_click(SimpleNamespace(x=gx, y=gy, state=0x0001))
        self.assertIsNone(canvas.current_target_name)

        # Ctrl+Click selects token into selected_tokens instead of drawing
        canvas._on_canvas_click(SimpleNamespace(x=gx, y=gy, state=0x0004))
        self.assertIn("Goblin", canvas.selected_tokens)
        canvas._on_canvas_click(SimpleNamespace(x=gx, y=gy, state=0x0004))
        self.assertNotIn("Goblin", canvas.selected_tokens)

        # Shift+Click on empty hex without drag sends ping
        ex, ey = _hex_screen_xy(canvas, 3, 3)
        canvas._on_canvas_click(SimpleNamespace(x=ex, y=ey, state=0x0001))
        canvas._on_canvas_release(SimpleNamespace(x=ex, y=ey, state=0x0001))
        self.assertEqual(pings, [(3, 3)])

        # Alt+RightClick on non-DM does NOT paint local cover and does NOT pop context menu
        canvas._on_half_cover_toggle(SimpleNamespace(x=ex, y=ey, state=0x0008))
        canvas._on_ruler_end(SimpleNamespace(x=ex, y=ey, state=0x0008))
        self.assertEqual(canvas.map_data.get("half_cover", []), [])
        self.assertEqual(cover_calls, [])
        self.assertEqual(rclicks, [])

    def test_escape_double_click_center_view_aoe_preview_and_weather_passthrough(self):
        canvas = _make_canvas(self.root, is_dm=False)
        dbl = []
        hex_clicks = []
        canvas.on_token_double_click_callback = lambda name: dbl.append(name)
        canvas.on_hex_click_callback = lambda hx: hex_clicks.append((hx.q, hx.r))

        # Escape when idle yields None so parent overlays/fullscreen can close
        self.assertIsNone(canvas._on_escape_press())
        # Escape when tool is active yields "break" and clears mode
        canvas.toggle_pan_mode(True)
        self.assertEqual(canvas._on_escape_press(), "break")
        self.assertFalse(canvas.pan_mode)

        # Double-click on token triggers inspect callback and resets drag state
        hx, hy = _hex_screen_xy(canvas, 0, 0)
        canvas._on_canvas_click(SimpleNamespace(x=hx, y=hy, state=0))
        canvas._on_token_double_click(SimpleNamespace(x=hx, y=hy, state=0))
        self.assertEqual(dbl, ["Eroe"])
        self.assertIsNone(canvas.dragging_token_name)

        # Weather badge click passes through to hex underneath
        wb = canvas._weather_badge_bbox
        self.assertIsNotNone(wb)
        wx_c = int((wb[0] + wb[2]) / 2)
        wy_c = int((wb[1] + wb[3]) / 2)
        canvas._on_canvas_click(SimpleNamespace(x=wx_c, y=wy_c, state=0))
        self.assertTrue(len(hex_clicks) >= 1)

        # Door hover shows hand2 cursor
        dx, dy = _hex_screen_xy(canvas, 1, 1)
        canvas._on_mouse_motion(SimpleNamespace(x=dx, y=dy))
        self.assertEqual(canvas.cget("cursor"), "hand2")

        # AoE cube preview draws aoe_preview polygons and Escape clears them
        canvas.aoe_preview_params = {"type": "cubo", "size": 2, "color": "blue"}
        canvas._draw_aoe_preview(Hex(3, 3))
        self.assertTrue(len(canvas.find_withtag("aoe_preview")) > 0)
        self.assertEqual(canvas._on_escape_press(), "break")
        self.assertEqual(canvas.find_withtag("aoe_preview"), ())

        # center_view() centers onto far hex bounds [10..12, 10..12]
        far_map = dict(canvas.map_data)
        far_map["hexes"] = [[10, 10], [12, 12]]
        canvas.update_data(far_map, canvas.players_data, player_name="Eroe")
        canvas.center_view()
        mid_wx, mid_wy = canvas.hex_layout.hex_to_pixel(Hex(11, 11))
        screen_mid_x = mid_wx * canvas.zoom_level + canvas.pan_offset_x
        screen_mid_y = mid_wy * canvas.zoom_level + canvas.pan_offset_y
        cw = max(canvas.winfo_width(), int(canvas.cget("width")))
        ch = max(canvas.winfo_height(), int(canvas.cget("height")))
        self.assertLess(abs(screen_mid_x - cw / 2.0), 40.0)
        self.assertLess(abs(screen_mid_y - ch / 2.0), 40.0)

    def test_command_palette_fow_navigation_and_bilingual_pan(self):
        canvas = _make_canvas(self.root, is_dm=False)
        fog_map = dict(canvas.map_data)
        fog_map["fow_enabled"] = True
        fog_map["fow_revealed"] = [[2, 2]]  # Explored previously, NOT currently visible
        canvas.fow_enabled = True
        canvas.visible_hexes = {(0, 0), (1, 0)}
        canvas.update_data(fog_map, canvas.players_data, player_name="Eroe")
        canvas.visible_hexes = {(0, 0), (1, 0)}

        actions = []
        cp = CommandPaletteDialog(self.root, map_canvas=canvas, on_action=lambda t, p: actions.append((t, p)), is_dm=False)
        self.root.update_idletasks()
        token_names = [r["payload"] for r in cp._results if r["type"] == "TOKEN"]
        self.assertIn("Eroe", token_names)
        self.assertNotIn("Goblin", token_names)

        # Single-step arrow down advances by 1
        cp._on_arrow_down()
        self.assertEqual(cp.results_listbox.curselection(), (1,))

        # Bilingual EN check: "pan" still matches toggle_pan
        cp.destroy()
        set_language("en")
        cp_en = CommandPaletteDialog(self.root, map_canvas=canvas, on_action=lambda t, p: actions.append((t, p)), is_dm=False)
        cp_en._perform_search("pan")
        self.assertTrue(any(r.get("payload") == "toggle_pan" for r in cp_en._results))
        cp_en._on_enter()
        self.assertIn(("action", "toggle_pan"), actions)

    def test_3d_dice_mock_audio_and_compact_lifted_banner(self):
        with patch("winsound.PlaySound") as mock_play:
            play_dice_bounce_sound()
        mock_play.assert_not_called()

        canvas = _make_canvas(self.root, width=800, height=600, is_dm=False)
        ov = Dice3DOverlay(canvas, sound_enabled=False)
        ov.banner_info = {"player": "Eroe", "reason": "Tiro", "formula": "1d20", "total": 20, "rolls": [20], "other_rolls": [], "modifier": 0, "is_crit": True, "is_fumble": False}
        ov._render_result_banner(800, 600)
        bbox = canvas.bbox("banner")
        self.assertIsNotNone(bbox)
        # Banner sits cleanly above the bottom-left HUD toolbar (y = ch - 52 = 548)
        self.assertLessEqual(bbox[3], 550)


if __name__ == "__main__":
    unittest.main()
