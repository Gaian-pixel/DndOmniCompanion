"""Phase 8 TASK-056: CharacterSheet, Shop, Quest & Level-Up sync + multi-res GUI tests."""

import os
import shutil
import sys
import tempfile
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

os.environ["DND_MOCK_AUDIO"] = "1"

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from client.character_creation_wizard import CharacterCreationWizard
from client.character_manager import Character
from client.character_sheet_ui import CharacterSheetFrame
from client.client import ClientGUI
from client.progression_ui import LevelUpDialog
from client.sheet_panels.vitals_panel import VitalsPanel
from common.i18n import get_language, set_language
from common.protocol import make_game_state, make_quest_list_update
from common.ui_lifecycle import cancel_all_after_timers
from components.command_palette import ToastNotification
from server.dm_gui import DM_GUI
from server.network import broadcast


def _find_buttons(root_w):
    out = []
    for ch in root_w.winfo_children():
        if isinstance(ch, ttk.Button):
            out.append(ch)
        out.extend(_find_buttons(ch))
    return out


class TestTask056SheetShopQuestGui(unittest.TestCase):
    def setUp(self):
        self.orig_lang = get_language()
        self.orig_settings = os.environ.get("DND_SETTINGS_PATH")
        self.orig_chars = os.environ.get("DND_CHARACTERS_PATH")
        self.tmp_dir = tempfile.mkdtemp(prefix="phase8_t056_")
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

    def test_sheet_sync_notes_preservation_and_short_rest_close_safety(self):
        char = Character("Theron", "Guerriero")
        char.level = 3
        char.hp_max = 30
        char.hp_current = 12
        char.hit_dice_total = 3
        char.hit_dice_current = 3
        char.currency = {"MR": 0, "MA": 0, "ME": 0, "MO": 50, "MP": 0}
        char.notes = "Nota importante"

        sheet_host = tk.Toplevel(self.root)
        sheet_host.withdraw()
        sheet = CharacterSheetFrame(sheet_host, character=char, manager=None, is_connected=False)
        sheet.pack(fill=tk.BOTH, expand=True)
        self.root.update_idletasks()

        # Modify server-side gold & inventory item, then sync_resources_from_character
        char.currency["MO"] = 40
        char.inventory_grid[0] = {"name": "Pozione di Guarigione", "qty": 2, "weight": 0.5, "type": "Pozione"}
        sheet.sync_resources_from_character()
        self.assertEqual(sheet.currency_vars["MO"].get(), 40)
        self.assertEqual(sheet.initial_currency["MO"], 40)
        self.assertEqual(sheet.text_widgets["notes"].get("1.0", tk.END).strip(), "Nota importante")

        # Short Rest: spend 1 hit die, then close via WM_DELETE_WINDOW -> persists heal & releases grab!
        with patch("random.randint", return_value=6):
            VitalsPanel.short_rest(sheet)
            top = [w for w in sheet.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            roll_one_btn = next(b for b in _find_buttons(top) if "Tira 1 Dado" in str(b.cget("text")) or "Roll 1 Hit Die" in str(b.cget("text")))
            roll_one_btn.invoke()
            close_fn = top.protocol("WM_DELETE_WINDOW")
            sheet.tk.call(close_fn) if callable(close_fn) is False else close_fn()
            self.root.update_idletasks()

        self.assertEqual(char.hit_dice_current, 2)
        self.assertGreater(char.hp_current, 12)
        self.assertIsNone(self.root.grab_current())
        sheet_host.destroy()

    def test_loopback_shop_live_sync_stackable_buy_and_quest_refresh(self):
        dm = DM_GUI(self.root)
        cli_top = tk.Toplevel(self.root)
        cli_top.withdraw()
        cli = ClientGUI(cli_top)

        try:
            dm.server.game_state.shops = {
                "Emporio": {
                    "items": [
                        {"name": "Pozione di Guarigione", "price": 10, "stock": 5, "qty": 1, "weight": 0.5, "type": "Pozione"}
                    ]
                }
            }
            char = Character("Theron", "Guerriero")
            char.hp_max = 28
            char.hp_current = 28
            char.currency = {"MR": 0, "MA": 0, "ME": 0, "MO": 50, "MP": 0}
            char.inventory_grid[0] = {"name": "Pozione di Guarigione", "qty": 1, "weight": 0.5, "type": "Pozione"}
            cli.character_manager.characters = [char]
            cli.active_character = char
            cli.name = "Theron"

            srv_port = dm.server.port
            with patch("client.client.LoginDialog") as mock_dlg:
                mock_dlg.return_value.result = (f"127.0.0.1:{srv_port}", char)
                with patch.object(cli_top, "wait_window", lambda _w: None):
                    cli.connect_to_server()

            deadline = time.time() + 5.0
            while time.time() < deadline:
                self.root.update()
                if cli.is_connected and dm.server.game_state.find_player("Theron") and cli.game_state.get("shops"):
                    break
                time.sleep(0.03)
            self.assertTrue(cli.is_connected)

            # Open ShopDialog and buy a stackable potion
            shop_dlg = cli.open_shop_dialog()
            self.root.update_idletasks()
            self.assertEqual(shop_dlg.lbl_gold_badge.cget("text"), "💰 50 MO")
            rows = shop_dlg.tree.get_children()
            self.assertEqual(len(rows), 1)
            shop_dlg.tree.selection_set(rows[0])

            with patch("components.shop_ui.messagebox.askyesno", return_value=True):
                shop_dlg.buy_item()

            deadline = time.time() + 4.0
            while time.time() < deadline:
                self.root.update()
                if int(char.currency.get("MO", 50)) == 40 and "40 MO" in str(shop_dlg.lbl_gold_badge.cget("text")):
                    break
                time.sleep(0.03)

            self.assertEqual(int(char.currency["MO"]), 40)
            self.assertEqual(shop_dlg.lbl_gold_badge.cget("text"), "💰 40 MO")
            new_vals = shop_dlg.tree.item(shop_dlg.tree.get_children()[0], "values")
            self.assertEqual(str(new_vals[2]), "4")
            # Potion stacked in single slot (qty=2), NOT duplicated in multiple slots!
            potion_slots = [s for s in char.inventory_grid if isinstance(s, dict) and s.get("name") == "Pozione di Guarigione"]
            self.assertEqual(len(potion_slots), 1)
            self.assertEqual(int(potion_slots[0]["qty"]), 2)
            shop_dlg._on_close()
            self.assertIsNone(self.root.grab_current())

            # Live QuestLogDialog refresh when DM broadcasts QUEST_LIST_UPDATE / GAME_STATE
            q_dlg = cli.open_quest_dialog()
            self.root.update_idletasks()
            self.assertEqual(q_dlg.quest_listbox.size(), 0)
            dm.server.game_state.quests = [{"title": "Salva Phandalin", "description": "Trova la grotta.", "status": "active", "completed": False}]
            broadcast(dm.server.game_state, make_quest_list_update(dm.server.game_state.quests))
            broadcast(dm.server.game_state, make_game_state(dm.server.game_state.get_state_dict(is_dm=False)))

            deadline = time.time() + 4.0
            while time.time() < deadline:
                self.root.update()
                if q_dlg.quest_listbox.size() == 1:
                    break
                time.sleep(0.03)
            self.assertEqual(q_dlg.quest_listbox.size(), 1)
            self.assertIn("Salva Phandalin", q_dlg.quest_listbox.get(0))
            q_dlg._on_close()
            self.assertIsNone(self.root.grab_current())
        finally:
            try:
                cli.disconnect()
            except Exception:
                pass
            try:
                dm.server.stop()
            except Exception:
                pass
            cancel_all_after_timers(self.root)

    def test_wizard_and_levelup_fit_720p_viewport(self):
        wiz = CharacterCreationWizard(self.root, manager=None, on_complete_callback=lambda *a: None)
        wiz.update_idletasks()
        self.assertLessEqual(wiz.minsize()[0], 1024)
        self.assertLessEqual(wiz.minsize()[1], 680)
        try:
            wiz.grab_release()
        except Exception:
            pass
        wiz.destroy()

        c = Character("Aria", "Guerriero")
        c.level = 2
        lu = LevelUpDialog(self.root, c, lambda *a: None)
        lu.update_idletasks()
        self.assertLessEqual(lu.minsize()[0], 1024)
        self.assertLessEqual(lu.minsize()[1], 680)
        lu.destroy()


if __name__ == "__main__":
    unittest.main()
