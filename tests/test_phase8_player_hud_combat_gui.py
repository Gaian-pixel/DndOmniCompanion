"""Phase 8 TASK-055: Player live turn HUD, combat prompt queue & loopback TCP GUI tests."""

import os
import shutil
import sys
import tempfile
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import MagicMock, patch

os.environ["DND_MOCK_AUDIO"] = "1"

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from client.character_manager import Character
from client.client import ClientGUI
from common.hex_utils import Hex
from common.i18n import get_language, set_language
from common.network_utils import send_message
from common.protocol import (
    make_prompt_reaction,
    make_prompt_save,
)
from common.ui_lifecycle import cancel_all_after_timers
from components.command_palette import ToastNotification
from server.dm_gui import DM_GUI


def _walk_widgets(widget):
    out = [widget]
    for ch in widget.winfo_children():
        out.extend(_walk_widgets(ch))
    return out


class TestTask055PlayerHudCombatGui(unittest.TestCase):
    def setUp(self):
        self.orig_lang = get_language()
        self.orig_settings = os.environ.get("DND_SETTINGS_PATH")
        self.orig_chars = os.environ.get("DND_CHARACTERS_PATH")
        self.tmp_dir = tempfile.mkdtemp(prefix="phase8_t055_")
        os.environ["DND_SETTINGS_PATH"] = os.path.join(self.tmp_dir, "settings.json")
        os.environ["DND_CHARACTERS_PATH"] = os.path.join(self.tmp_dir, "characters.json")
        set_language("it")

        self.root = tk.Tk()
        self.root.withdraw()
        self.cli_top = tk.Toplevel(self.root)
        self.cli_top.withdraw()

        self.dm = DM_GUI(self.root)
        self.cli = ClientGUI(self.cli_top)
        self.root.update_idletasks()

    def tearDown(self):
        set_language(self.orig_lang)
        ToastNotification._active_toasts.clear()
        for obj in (self.cli, self.dm):
            try:
                if hasattr(obj, "disconnect"):
                    obj.disconnect()
            except Exception:
                pass
            try:
                if hasattr(obj, "server") and obj.server:
                    obj.server.stop()
            except Exception:
                pass
        cancel_all_after_timers(self.root)
        try:
            self.root.destroy()
        except Exception:
            pass
        for env_k, orig in (("DND_SETTINGS_PATH", self.orig_settings), ("DND_CHARACTERS_PATH", self.orig_chars)):
            if orig is None:
                os.environ.pop(env_k, None)
            else:
                os.environ[env_k] = orig
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _connect_loopback(self, hero_name="Lyra", cls_name="Mago", level=5):
        char = Character(hero_name, cls_name)
        char.level = level
        char.hp_max = 32
        char.hp_current = 32
        char.ac = 13
        char.initiative = 3
        char.spell_slots = {"1": {"current": 4, "max": 4}, "2": {"current": 3, "max": 3}}
        self.cli.character_manager.characters = [char]
        self.cli.active_character = char
        self.cli.name = hero_name

        srv_port = getattr(getattr(self.dm, "server", None), "port", 5555)
        with patch("client.client.LoginDialog") as mock_dlg:
            inst = mock_dlg.return_value
            inst.result = (f"127.0.0.1:{srv_port}", char)
            with patch.object(self.cli_top, "wait_window", lambda _w: None):
                self.cli.connect_to_server()

        deadline = time.time() + 5.0
        while time.time() < deadline:
            self.root.update()
            if self.cli.is_connected and self.dm.server.game_state.find_player(hero_name):
                break
            time.sleep(0.03)
        self.assertTrue(self.cli.is_connected)
        self.assertIsNotNone(self.dm.server.game_state.find_player(hero_name))
        return char

    def _pump(self, seconds=0.25):
        end_t = time.time() + seconds
        while time.time() < end_t:
            self.root.update()
            time.sleep(0.02)

    def test_hero_card_multires_pill_reflow_and_live_en_switch(self):
        self._connect_loopback()
        self.cli_top.deiconify()
        for geom in ("1024x720+0+0", "1366x768+0+0"):
            self.cli_top.geometry(geom)
            self.cli.right_notebook.select(1)
            self.cli_top.update_idletasks()
            self.cli_top.update()
            row_w = self.cli.hero_quick_row.winfo_width()
            self.assertGreater(row_w, 250)
            for btn_attr in ("hero_companion_btn", "hero_light_btn", "hero_elevation_btn", "hero_backpack_btn"):
                btn = getattr(self.cli, btn_attr)
                self.assertTrue(btn.winfo_ismapped(), f"{btn_attr} must stay visible at {geom}")
                self.assertLessEqual(btn.winfo_x() + btn.winfo_width(), row_w + 4)

        # Live IT -> EN HUD switch
        set_language("en")
        self.cli.refresh_ui_language()
        self.cli_top.update_idletasks()
        self.assertIn("Grapple", str(self.cli.btn_grapple.cget("text")))
        self.assertIn("Shove", str(self.cli.btn_shove.cget("text")))
        self.assertIn("Target:", str(self.cli.lbl_target_hud.cget("text")))
        self.cli_top.withdraw()

    def test_overlay_autohide_escape_error_pin_secrecy_and_distant_loot(self):
        self._connect_loopback()

        # 1. Docked stats overlay hides automatically when entering attack targeting mode, and Esc cancels targeting
        self.cli.show_stats_overlay()
        self.cli_top.update_idletasks()
        self.assertTrue(self.cli.stats_overlay_visible)
        self.cli.on_attack_action("Pugnale", 5, "1d4+3", "Perforante")
        self.assertFalse(self.cli.stats_overlay_visible)
        self.assertTrue(self.cli.attack_targeting_mode)
        self.assertEqual(self.cli._on_key_escape(None), "break")
        self.assertFalse(self.cli.attack_targeting_mode)

        # 2. _on_server_error_reply: "spingere" must NOT trigger PIN auth reset; actual PIN error MUST
        self.cli.session_password = "4321"
        with patch("client.client.messagebox.showerror") as mock_err:
            self.cli._on_server_error_reply({"text": "Non puoi spingere un bersaglio fuori portata!"})
            self.assertEqual(self.cli.session_password, "4321")
            mock_err.assert_not_called()

            self.cli._on_server_error_reply({"text": "PIN di sessione errato, riprova."})
            self.assertEqual(self.cli.session_password, "")
            mock_err.assert_called_once()

        # 3. Non-DM GM/hidden token secrecy in target helpers and attack_targeting_mode
        self.cli.players_data = {
            "Lyra": {"name": "Lyra", "position": [0, 0], "is_party_member": True},
            "SegretoGM": {"name": "SegretoGM", "position": [2, 2], "layer": "gm", "is_hidden": True},
            "Goblin": {"name": "Goblin", "position": [1, 0], "is_party_member": False},
        }
        names = self.cli.get_player_names()
        self.assertIn("Goblin", names)
        self.assertNotIn("SegretoGM", names)

        self.cli.attack_targeting_mode = True
        self.cli.attack_params = {"weapon_name": "Bastone", "hit_bonus": 4, "damage_formula": "1d6"}
        self.cli.on_hex_click(Hex(2, 2))  # Click over hidden GM entity -> ignored as no target
        self.assertTrue(self.cli.attack_targeting_mode)
        self.cli.attack_targeting_mode = False

        # 4. Distant loot/door (>1 hex) triggers click-to-move instead of remote popup
        self.cli.local_map_data = {
            "grid_type": "hex",
            "doors": [{"q": 4, "r": 0, "state": "closed"}],
            "loots": [{"q": 3, "r": 1, "gold": 50}, {"q": 1, "r": 0, "gold": 10}],
        }
        self.cli.request_move = MagicMock()
        with patch("client.client.messagebox.askyesno", return_value=False) as mock_loot_q:
            self.cli.on_hex_click(Hex(3, 1))  # Dist > 1 from [0, 0]
            self.cli.request_move.assert_called_once()
            mock_loot_q.assert_not_called()

            self.cli.request_move.reset_mock()
            self.cli.on_hex_click(Hex(4, 0))  # Distant closed door -> walk toward it
            self.cli.request_move.assert_called_once()

            self.cli.request_move.reset_mock()
            self.cli.on_hex_click(Hex(1, 0))  # Adjacent loot (dist == 1) -> prompts pickup
            self.cli.request_move.assert_not_called()
            mock_loot_q.assert_called_once()

    def test_loopback_fifo_queued_prompts_and_closing_auto_roll(self):
        char = self._connect_loopback(hero_name="Lyra", cls_name="Mago", level=5)
        gs = self.dm.server.game_state
        p_srv = gs.find_player("Lyra")
        self.assertIsNotNone(p_srv)

        # Register pending save on server so SAVE_RESULT triggers server processing cleanly
        gs.pending_saves = getattr(gs, "pending_saves", {})

        # Send 4 concurrent server prompts over real TCP: Shield reaction, second duplicate Shield reaction, Save, Initiative, Long Rest Vote
        send_message(p_srv.conn, make_prompt_reaction("SHIELD_SPELL", "Orco", "Lyra", {"hit_roll": 16, "current_ac": 13}))
        send_message(p_srv.conn, make_prompt_reaction("SHIELD_SPELL", "Orco2", "Lyra", {"hit_roll": 17, "current_ac": 13}))
        send_message(p_srv.conn, make_prompt_save("DES", 14, "2d6", True, "Trappola", "Fuoco"))
        send_message(p_srv.conn, {"type": "REQUEST_INITIATIVE", "data": {}})
        send_message(p_srv.conn, {"type": "PROMPT_LONG_REST_VOTE", "data": {"initiator": "DM"}})
        self._pump(0.35)

        # Only ONE prompt modal is active at a time (Shield #1), rest queued
        active_1 = self.cli._active_combat_prompt
        self.assertIsNotNone(active_1)
        self.assertIn("Scudo", str(active_1.title()))
        self.assertEqual(len(self.cli._combat_prompt_queue), 4)

        # Accept Shield #1 -> consumes 1st-level slot once, marks reaction_spent, auto-declines queued Shield #2 without extra slot spend, advances directly to Save!
        btns_1 = [w for w in _walk_widgets(active_1) if isinstance(w, ttk.Button)]
        shield_btn = next(b for b in btns_1 if "Scudo" in str(b.cget("text")))
        shield_btn.invoke()
        self.root.update_idletasks()
        self.assertEqual(char.spell_slots["1"]["current"], 3)
        self.assertTrue(self.cli.reaction_spent)

        # Queue must now be showing Save (Shield #2 was auto-declined cleanly)
        active_2 = self.cli._active_combat_prompt
        self.assertIsNotNone(active_2)
        self.assertIn("Tiro Salvezza", str(active_2.title()))

        # Simulate closing Save via X (WM_DELETE_WINDOW) -> auto-rolls mandatory save and advances to Initiative!
        with patch("client.client.ClientGUI.show_toast"):
            save_handler = active_2.protocol("WM_DELETE_WINDOW")
            self.cli_top.tk.call(save_handler) if callable(save_handler) is False else save_handler()
        self.root.update_idletasks()
        active_3 = self.cli._active_combat_prompt
        self.assertIsNotNone(active_3)
        self.assertIn("Iniziativa", str(active_3.title()))

        # Simulate closing Initiative via X (WM_DELETE_WINDOW) -> auto-rolls and sends initiative over TCP, advances to Long Rest Vote
        init_handler = active_3.protocol("WM_DELETE_WINDOW")
        with patch("random.randint", return_value=14):
            self.cli_top.tk.call(init_handler) if callable(init_handler) is False else init_handler()
        self.root.update_idletasks()
        active_4 = self.cli._active_combat_prompt
        self.assertIsNotNone(active_4)
        self.assertIn("Riposo Lungo", str(active_4.title()))

        # Decline Long Rest vote -> queue empties cleanly
        btns_4 = [w for w in _walk_widgets(active_4) if isinstance(w, ttk.Button)]
        no_btn = next(b for b in btns_4 if "Rifiuta" in str(b.cget("text")))
        no_btn.invoke()
        self._pump(0.3)

        self.assertIsNone(self.cli._active_combat_prompt)
        self.assertEqual(len(self.cli._combat_prompt_queue), 0)
        # Server received the auto-rolled initiative (14 + mod=3 = 17) over real TCP!
        self.assertEqual(p_srv.initiative, 14 + char.get_initiative_bonus())


if __name__ == "__main__":
    unittest.main()
