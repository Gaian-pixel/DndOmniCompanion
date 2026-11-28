"""Phase 8 TASK-057: DM Tabletop Studio, EncounterBuilder, Hybrid Reactions & MapEditor GUI tests."""

import os
import queue
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

os.environ["DND_MOCK_AUDIO"] = "1"

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.game_state import GameState, Player
from common.i18n import get_language, set_language
from common.ui_lifecycle import cancel_all_after_timers
from components.command_palette import ToastNotification
from server.campaign_editor_ui import CampaignEditorDialog
from server.compendium_ui import CompendiumDialog
from server.dm_gui import DM_GUI
from server.encounter_builder_ui import EncounterBuilderDialog
from server.rules.combat import handle_attack_request


class TestTask057DmStudioEditorGui(unittest.TestCase):
    def setUp(self):
        self.orig_lang = get_language()
        self.orig_settings = os.environ.get("DND_SETTINGS_PATH")
        self.orig_chars = os.environ.get("DND_CHARACTERS_PATH")
        self.tmp_dir = tempfile.mkdtemp(prefix="phase8_t057_")
        os.environ["DND_SETTINGS_PATH"] = os.path.join(self.tmp_dir, "settings.json")
        os.environ["DND_CHARACTERS_PATH"] = os.path.join(self.tmp_dir, "characters.json")
        set_language("it")

        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        set_language(self.orig_lang)
        ToastNotification._active_toasts.clear()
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

    def test_dm_studio_720p_fit_listbox_selection_and_monster_cast(self):
        dm = DM_GUI(self.root)
        try:
            self.root.deiconify()
            for geom in ("1024x720+0+0", "1366x768+0+0"):
                self.root.geometry(geom)
                dm.right_notebook.select(1)  # Tab Iniziativa & PG
                self.root.update_idletasks()
                self.root.update()
                self.assertTrue(dm.spawn_grid.winfo_ismapped(), f"spawn_grid must stay mapped at {geom}")
                self.assertLessEqual(dm.tab_combat.winfo_reqheight(), 680)

            # Multi-selection preservation + CR=0 not promoted to CR=1
            gs = dm.server.game_state
            p1 = Player("Eroe1")
            p1.is_party_member = True
            p1.hp, p1.max_hp = 20, 20
            p1.full_sheet = {"level": 1}
            m1 = Player("Coboldo")
            m1.hp, m1.max_hp = 5, 5
            m1.full_sheet = {"cr": 0, "spell_slots": {"1": {"current": 2, "max": 2, "spells": ["Dardo Incantato"]}}}
            m2 = Player("Goblin")
            m2.hp, m2.max_hp = 7, 7
            m2.full_sheet = {"cr": "1/4"}
            gs.add_player(p1)
            gs.add_player(m1)
            gs.add_player(m2)
            dm.update_player_list()
            self.root.update_idletasks()

            # Select both Coboldo and Goblin
            idx_m1 = dm._listbox_player_names.index("Coboldo")
            idx_m2 = dm._listbox_player_names.index("Goblin")
            dm.player_listbox.selection_clear(0, tk.END)
            dm.player_listbox.selection_set(idx_m1)
            dm.player_listbox.selection_set(idx_m2)

            dm.update_player_list()
            new_sel = [dm._listbox_player_names[i] for i in dm.player_listbox.curselection()]
            self.assertEqual(set(new_sel), {"Coboldo", "Goblin"})
            # Difficulty badge should NOT treat Coboldo cr=0 as cr=1 (cr=0 is 10 XP + cr=1/4 50 XP * 1.5 = 90 XP)
            self.assertNotIn("75000", str(dm.lbl_encounter_diff.cget("text")))

            # cast_monster_spell_gui calls on_player_selected() with no TypeError
            dm.player_listbox.selection_clear(0, tk.END)
            dm.player_listbox.selection_set(dm._listbox_player_names.index("Coboldo"))
            dm.on_player_selected()
            with patch("server.dm_monster_engine.cast_monster_spell", return_value=(True, "OK")):
                dm.cast_monster_spell_gui("Coboldo", "Dardo Incantato", slot_level=1)

            # roll_npc_action with active map target delegates to handle_attack_request
            dm.map_canvas.current_target_name = "Eroe1"
            with patch("server.rules.combat.handle_attack_request") as mock_atk:
                dm.roll_npc_action("Goblin", {"name": "Scimitarra", "attack_bonus": 4, "damage_dice": "1d6+2", "desc": "Melee Weapon Attack"})
                mock_atk.assert_called_once()
                call_payload = mock_atk.call_args[0][0]
                self.assertEqual(call_payload["target_name"], "Eroe1")
                self.assertEqual(call_payload["hit_bonus"], 4)

            # Without map target, logs roll fallback
            dm.map_canvas.current_target_name = None
            with patch("common.dice.roll_dice", return_value={"rolls": [12], "total": 16, "is_crit": False, "is_fumble": False}):
                dm.roll_npc_action("Goblin", {"name": "Scimitarra", "attack_bonus": 4, "damage_dice": "1d6+2", "desc": ""})

            # Modeless singleton MapEditorWindow fits 720p
            ed1 = dm.open_map_editor()
            ed2 = dm.open_map_editor()
            self.assertIs(ed1, ed2)
            self.assertIsNone(self.root.grab_current())
            self.assertLessEqual(ed1.minsize()[0], 960)
            self.assertLessEqual(ed1.minsize()[1], 640)
            ed1.destroy()
        finally:
            self.root.withdraw()
            try:
                dm.server.stop()
            except Exception:
                pass
            cancel_all_after_timers(self.root)

    def test_encounter_builder_low_xp_and_hybrid_defense_reaction(self):
        gs = GameState(queue.Queue())
        gs.set_automation_mode("hybrid")
        for i in range(4):
            h = Player(f"Hero{i}")
            h.is_party_member = True
            h.hp, h.max_hp = 12, 12
            h.ac = 13
            h.position = [0, 0]
            h.full_sheet = {
                "level": 1,
                "spell_slots": {"1": {"current": 2, "max": 2}},
                "spellbook": [{"name": "Scudo (Shield)", "level": 1}],
            }
            gs.add_player(h)

        # EncounterBuilderDialog with 1x 25 XP Kobold (CR 1/8) must NOT interpret 25 as CR 25 (75000 XP)!
        eb = EncounterBuilderDialog(self.root, gs)
        eb.on_monster_imported({"name": "Kobold", "xp": 25, "hit_points": 5, "armor_class": 12, "challenge_rating": "1/8"}, "Mostri")
        diff_txt = str(eb.lbl_difficulty.cget("text"))
        self.assertIn("25 XP", diff_txt)
        self.assertIn("Facile", diff_txt)
        eb.destroy()

        # Hybrid mode attack hit (even with auto_apply_damage=False) must still emit SHIELD_SPELL reaction prompt!
        gob = Player("GoblinAtk")
        gob.hp, gob.max_hp = 7, 7
        gob.position = [1, 0]
        gs.add_player(gob)

        hero0 = gs.find_player("Hero0")
        hero0.conn = MagicMock()
        sent_pkts = []
        with patch("server.rules.combat.random.randint", return_value=15), \
             patch("server.rules.combat.roll_dice", return_value={"rolls": [3], "total": 3, "is_crit": False, "is_fumble": False}), \
             patch("server.rules.reaction_magic.send_message", side_effect=lambda _c, pkt: sent_pkts.append(pkt)):
            handle_attack_request(
                {"target_name": "Hero0", "weapon_name": "Dagger", "hit_bonus": 0, "damage_formula": "1d4", "damage_type": "Perforante"},
                gob,
                gs,
            )
        self.assertTrue(any(p.get("type") == "PROMPT_REACTION" and p["data"]["reaction_type"] == "SHIELD_SPELL" for p in sent_pkts))

    def test_campaign_editor_and_compendium_fit_720p(self):
        ce = CampaignEditorDialog(self.root, campaign=None, game_state=None)
        self.assertLessEqual(ce.minsize()[0], 960)
        self.assertLessEqual(ce.minsize()[1], 640)
        try:
            ce.grab_release()
        except Exception:
            pass
        ce.destroy()

        comp = CompendiumDialog(self.root)
        self.assertLessEqual(comp.minsize()[0], 960)
        self.assertLessEqual(comp.minsize()[1], 640)
        comp.destroy()


if __name__ == "__main__":
    unittest.main()
