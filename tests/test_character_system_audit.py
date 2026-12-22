"""
Deterministic functional audit and baseline defect characterization suite
for D&D OmniCompanion Character System (TASK-043).

Benchmark ruleset: D&D 5e 2014 Core Rules (PHB / DMG / MM / SRD 5.1) +
Xanathar's Guide to Everything (2017) + Tasha's Cauldron of Everything (2020) +
DM-configurable optional rules.

All filesystem writes are isolated to tempfile.TemporaryDirectory() via
DND_CHARACTERS_PATH / DND_SETTINGS_PATH and DND_MOCK_AUDIO=1.
"""

import os
import queue
import tempfile
import time
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("DND_MOCK_AUDIO", "1")

from client.character_creation_wizard import CharacterCreationWizardFrame
from client.character_manager import Character, CharacterManager
from client.character_sheet_ui import CharacterSheetFrame
from client.client import ClientGUI
from client.pdf_sheet_generator import generate_character_pdf, get_default_template_path
from client.progression_ui import LevelUpDialog
from client.sheet_panels.combat_panel import CombatPanel
from client.sheet_panels.inventory_panel import InventoryPanel
from client.sheet_panels.spells_panel import SpellsPanel
from client.sheet_panels.vitals_panel import VitalsPanel
from common.character_schema import (
    calculate_modifier,
    calculate_multiclass_spell_slots,
    calculate_pact_magic_slots,
    check_multiclass_prerequisites,
    compute_carried_weight_from_sheet,
    consume_spell_or_pact_slot,
    normalize_character_dict,
    recover_hit_dice_pools,
)
from common.feats_and_classes import (
    apply_half_feat_bonus,
    attune_item_short_rest,
    check_attunement_prerequisites,
    check_feat_prerequisites,
    check_spell_material_components,
    evaluate_armor_sleep,
    get_armor_nonproficiency_penalties,
    get_entity_speed_bonus_ft,
    get_jack_or_remarkable_bonus,
)
from common.game_state import GameState, Player
from common.i18n import get_distance_unit, get_language, set_distance_unit, set_language
from common.item_modifiers import (
    can_unattune_item,
    compute_effective_ac,
    detect_item_charges_defaults,
    get_effective_save_bonus_from_dict,
    lift_curse_on_inventory,
    recharge_item_dict,
    use_item_charge_dict,
)
from common.starter_equipment import apply_class_and_race_starter_kit
from common.subclass_and_race_rules import get_passive_observant_bonus
from server.rules.character import handle_update_full_sheet_request, handle_update_stats_request


def _pump_tk(root: tk.Misc, steps: int = 3) -> None:
    for _ in range(steps):
        try:
            root.update_idletasks()
            root.update()
        except tk.TclError:
            break


class _IsolatedEnvMixin:
    """Provides per-test isolated environment variables and language restoration."""

    def setUp(self):
        super().setUp()
        self._orig_lang = get_language()
        self._orig_dist_unit = get_distance_unit()
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = self._tmpdir.name
        self.chars_path = os.path.join(self.tmp_path, "characters.json")
        self.settings_path = os.path.join(self.tmp_path, "settings.json")
        self._env_patch = patch.dict(
            os.environ,
            {
                "DND_MOCK_AUDIO": "1",
                "DND_CHARACTERS_PATH": self.chars_path,
                "DND_SETTINGS_PATH": self.settings_path,
            },
        )
        self._env_patch.start()
        set_language("it")
        set_distance_unit("m")

    def tearDown(self):
        try:
            set_language(self._orig_lang)
            set_distance_unit(self._orig_dist_unit)
        finally:
            self._env_patch.stop()
            self._tmpdir.cleanup()
            super().tearDown()


class TestCharacterSystemAuditLifecycleAndCore(_IsolatedEnvMixin, unittest.TestCase):
    """Covers persistence lifecycle, PDF export, schema migration, ability/save/skill/AC/speed/death-save math."""

    def test_10_step_character_persistence_lifecycle_end_to_end(self):
        mgr = CharacterManager()
        completed = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root,
                    manager=mgr,
                    on_complete_callback=lambda c: completed.append(c),
                    is_embedded=True,
                )
                wiz.char_data.update(
                    {
                        "name": "Alden Lifecycle",
                        "race": "Elfo",
                        "subrace": "Elfo dei Boschi",
                        "origin_place": "Bosco Alto",
                        "char_class": "Paladino",
                        "attributes": {"FOR": 16, "DES": 12, "COS": 14, "INT": 8, "SAG": 10, "CAR": 14},
                        "background": "Nobile",
                        "alignment": "Legale Buono",
                        "campaign": "AuditCampaign",
                    }
                )
                wiz.finish_creation()
                _pump_tk(root, 2)
                wiz.destroy()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

        self.assertEqual(len(completed), 1)
        cid = completed[0].id

        # Step 4-6: Fresh CharacterManager reload from disk
        mgr2 = CharacterManager()
        reloaded = mgr2.get_character_by_id(cid)
        self.assertIsNotNone(reloaded)
        self.assertEqual(reloaded.name, "Alden Lifecycle")
        self.assertEqual(reloaded.race, "Elfo")
        self.assertEqual(reloaded.subrace, "Elfo dei Boschi")
        self.assertEqual(reloaded.origin_place, "Bosco Alto")
        # Wood Elf 35 ft converts cleanly to 10.5 m when UI language is Italian
        self.assertEqual(reloaded.speed_unit, "m")
        self.assertAlmostEqual(float(reloaded.speed), 10.5, places=2)
        self.assertEqual(reloaded.alignment, "Legale Buono")
        self.assertEqual(reloaded.campaign, "AuditCampaign")

        # Step 7-9: Mutate properties, save again, reload in third CharacterManager
        reloaded.hp_current = 9
        reloaded.temp_hp = 4
        reloaded.exp = 1200
        reloaded.currency = {"MP": 1, "MO": 42, "ME": 0, "MA": 5, "MR": 10}
        reloaded.death_saves = {"successes": 1, "failures": 1}
        reloaded.exhaustion_level = 1
        reloaded.has_inspiration = True
        reloaded.inventory_grid[0] = {
            "name": "Anello di Protezione",
            "qty": 1,
            "weight": 0.1,
            "type": "Oggetto Meraviglioso",
            "container": "equipped",
            "requires_attunement": True,
            "attuned": True,
            "bonus_ac": 1,
            "bonus_saves": 1,
        }
        reloaded.spellbook.append(
            {
                "name": "Benedizione",
                "level": 1,
                "school": "Ammaliamento",
                "casting_time": "1 azione",
                "range": "9 metri",
                "duration": "Concentrazione, 1 minuto",
                "components": "V, S, M",
                "prepared": True,
                "ritual": False,
            }
        )
        reloaded.notes = "Nota di audit persistita"
        mgr2.update_character(reloaded)
        mgr2.save_characters()

        mgr3 = CharacterManager()
        final_char = mgr3.get_character_by_id(cid)
        self.assertIsNotNone(final_char)
        self.assertEqual(final_char.hp_current, 9)
        self.assertEqual(final_char.temp_hp, 4)
        self.assertEqual(final_char.exp, 1200)
        self.assertEqual(final_char.currency["MO"], 42)
        self.assertEqual(final_char.death_saves, {"successes": 1, "failures": 1})
        self.assertEqual(final_char.exhaustion_level, 1)
        self.assertTrue(final_char.has_inspiration)
        self.assertEqual(final_char.inventory_grid[0]["name"], "Anello di Protezione")
        self.assertTrue(any(sp.get("name") == "Benedizione" for sp in final_char.spellbook))
        self.assertEqual(final_char.subrace, "Elfo dei Boschi")
        self.assertEqual(final_char.origin_place, "Bosco Alto")
        self.assertEqual(final_char.notes, "Nota di audit persistita")

    def test_json_export_import_extra_fields_and_pdf_generation(self):
        c = Character(name="Seraphina Export", char_class="Bardo", level=4, race="Mezzelfo")
        c.attributes = {"FOR": 10, "DES": 16, "COS": 14, "INT": 12, "SAG": 10, "CAR": 18}
        raw = c.to_dict()
        raw["custom_campaign_flag"] = {"guild": "Arpisti", "rank": 3}

        rebuilt = Character.from_dict(raw)
        self.assertIn("custom_campaign_flag", getattr(rebuilt, "_extra_fields", {}))
        roundtrip = rebuilt.to_dict()
        self.assertEqual(roundtrip["custom_campaign_flag"], {"guild": "Arpisti", "rank": 3})

        # Simulate fresh ID assignment on import
        imported_dict = dict(roundtrip)
        imported_dict["id"] = "deadbeef"
        imported_char = Character.from_dict(imported_dict)
        self.assertNotEqual(imported_char.id, c.id)
        self.assertEqual(imported_char.id, "deadbeef")

        pdf_out = os.path.join(self.tmp_path, "seraphina.pdf")
        tpl = get_default_template_path()
        self.assertTrue(os.path.exists(tpl))
        generated = generate_character_pdf(imported_char.to_dict(), pdf_out, template_path=tpl)
        self.assertTrue(os.path.exists(generated))

        from pypdf import PdfReader

        reader = PdfReader(generated)
        self.assertEqual(len(reader.pages), 3)

    def test_legacy_v050_schema_migration_and_defaults(self):
        legacy = {
            "name": "Vecchio Guerriero",
            "class_name": "Guerriero",
            "level": 3,
            "stats": {"STR": 16, "DEX": 12, "CON": 14, "INT": 9, "WIS": 11, "CHA": 10},
            "hp": 25,
            "max_hp": 28,
            "armor_class": 16,
            "gp": 50,
            "inventory": [{"name": "Torcia", "qty": 2, "weight": 1.0}],
            "spell_slots": {"1": [1, 2]},  # [current, max]
        }
        norm = normalize_character_dict(legacy)
        self.assertEqual(norm["char_class"], "Guerriero")
        self.assertEqual(norm["attributes"]["FOR"], 16)
        self.assertEqual(norm["hp_current"], 25)
        self.assertEqual(norm["hp_max"], 28)
        self.assertEqual(norm["ac"], 16)
        self.assertEqual(norm["currency"]["MO"], 50)
        self.assertEqual(len(norm["inventory_grid"]), 25)
        # TASK-047: legacy inventory list is migrated into authoritative inventory_grid with stable item_id
        self.assertEqual(norm["inventory"], [])
        self.assertEqual(norm["inventory_grid"][0]["name"], "Torcia")
        self.assertTrue(bool(norm["inventory_grid"][0].get("item_id")))
        self.assertEqual(norm["spell_slots"]["1"], {"max": 2, "current": 1})
        self.assertEqual(norm["saving_throw_proficiencies"], [])

    def test_ability_modifiers_and_effective_attribute_items(self):
        for score, expected in [(1, -5), (8, -1), (9, -1), (10, 0), (11, 0), (20, 5), (30, 10)]:
            self.assertEqual(calculate_modifier(score), expected)

        c = Character(name="GiantTest", char_class="Guerriero", level=10)
        c.attributes["FOR"] = 14
        c.inventory_grid[0] = {
            "name": "Cintura della Forza dei Giganti delle Colline",
            "qty": 1,
            "container": "equipped",
            "requires_attunement": True,
            "attuned": True,
        }
        c.inventory_grid[1] = {
            "name": "Tomo del Comando e dell'Influenza +2",
            "qty": 1,
            "container": "equipped",
            "requires_attunement": False,
            "bonus_stats": {"FOR": 2},
        }
        self.assertEqual(c.get_effective_attribute("FOR"), 23)
        self.assertEqual(c.get_modifier("FOR"), 6)

    def test_saving_throws_class_diamond_soul_slippery_mind_and_items(self):
        monk = Character(name="Monk14", char_class="Monaco", level=14)
        monk.attributes = {"FOR": 10, "DES": 18, "COS": 14, "INT": 8, "SAG": 16, "CAR": 10}
        monk.saving_throw_proficiencies = ["FOR", "DES"]
        monk.inventory_grid[0] = {
            "name": "Mantello di Protezione",
            "qty": 1,
            "container": "equipped",
            "requires_attunement": True,
            "attuned": True,
            "bonus_saves": 1,
        }
        # Diamond Soul grants all saves + PB(+5) + Cloak(+1); CAR mod 0 -> +6
        self.assertEqual(monk.get_proficiency_bonus(), 5)
        self.assertEqual(monk.get_effective_save_bonus("CAR"), 6)
        self.assertEqual(monk.get_effective_save_bonus("SAG"), 3 + 5 + 1)

        rogue = Character(name="Rogue15", char_class="Ladro", level=15)
        rogue.attributes["SAG"] = 12
        rogue.saving_throw_proficiencies = ["DES", "INT"]
        # Dict helper + normalize_character_dict handle Rogue Lv.15+ Slippery Mind -> 1 + 5 = 6
        self.assertEqual(get_effective_save_bonus_from_dict(rogue, "SAG"), 6)
        norm_rogue = normalize_character_dict(rogue.to_dict())
        self.assertIn("SAG", norm_rogue["saving_throw_proficiencies"])

    def test_skills_expertise_jack_of_all_trades_and_remarkable_athlete(self):
        bard = Character(name="Bard1", char_class="Bardo", level=5)
        self.assertEqual(get_jack_or_remarkable_bonus(bard, "Atletica"), 1)

        champ = Character(name="Champ7", char_class="Guerriero", subclass="Campione", level=7)
        # Remarkable Athlete applies to physical abilities (FOR/DES/COS/INIT): Lv.7 PB=+3 -> ceil(3/2)=2
        self.assertEqual(get_jack_or_remarkable_bonus(champ, "DES"), 2)
        self.assertEqual(get_jack_or_remarkable_bonus(champ, "INT"), 0)

        mgr = CharacterManager()
        bard.attributes = {"FOR": 10, "DES": 14, "COS": 12, "INT": 10, "SAG": 10, "CAR": 18}
        bard.skills = {"Persuasione": 2, "Atletica": 0}
        root = tk.Tk()
        root.withdraw()
        sheet = None
        try:
            sheet = CharacterSheetFrame(root, bard, mgr, is_connected=False)
            sheet.update_skill_modifiers()
            _pump_tk(root, 1)
            # Persuasione: CAR(+4) + 2*PB(+6) = +10; Atletica (Jack): FOR(0) + floor(3/2)=+1
            self.assertEqual(sheet.skill_mod_labels["Persuasione"].cget("text"), "+10")
            self.assertEqual(sheet.skill_mod_labels["Atletica"].cget("text"), "+1")
        finally:
            if sheet is not None:
                try:
                    sheet.destroy()
                except tk.TclError:
                    pass
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_ac_calculations_across_armors_unarmored_shields_and_feats(self):
        # 1. Medium Armor Master: Half Plate (15) + DEX max 3 (with DEX 16) + Shield(+2) = 20
        pal = Character(name="MAM", char_class="Paladino", level=5)
        pal.attributes["DES"] = 16
        pal.feats = ["Maestro delle Armature Medie"]
        pal.inventory_grid[0] = {"name": "Mezza Armatura", "type": "Armatura", "ac_base": 15, "container": "equipped"}
        pal.inventory_grid[1] = {"name": "Scudo", "type": "Scudo", "ac_base": 2, "container": "equipped"}
        self.assertEqual(compute_effective_ac(pal), 20)

        # 2. Monk Unarmored (10 + DEX + WIS = 16 without shield; loses WIS bonus when wielding Shield -> 10 + 3 + 2 = 15)
        monk = Character(name="MonkAC", char_class="Monaco", level=4)
        monk.attributes.update({"DES": 16, "SAG": 16})
        self.assertEqual(compute_effective_ac(monk), 16)
        monk.inventory_grid[0] = {"name": "Scudo", "type": "Scudo", "ac_base": 2, "container": "equipped"}
        self.assertEqual(compute_effective_ac(monk), 15)

        # 3. Draconic Sorcerer (13 + DEX) + Dual Wielder (+1 when two weapons equipped) + Bracers (+2 unarmored no shield)
        sorc = Character(name="Drac", char_class="Stregone", subclass="Discendenza Draconica", level=4)
        sorc.attributes["DES"] = 16
        sorc.feats = ["Combattente a Due Armi"]
        sorc.inventory_grid[0] = {"name": "Pugnale 1", "type": "Arma", "container": "equipped"}
        sorc.inventory_grid[1] = {"name": "Pugnale 2", "type": "Arma", "container": "equipped"}
        sorc.inventory_grid[2] = {
            "name": "Bracciali della Difesa",
            "type": "Oggetto Meraviglioso",
            "container": "equipped",
            "requires_attunement": True,
            "attuned": True,
            "bonus_ac": 2,
        }
        self.assertEqual(compute_effective_ac(sorc), 19)

        # 4. Defense Fighting Style (+1 while wearing armor via features string)
        fig = Character(name="Def", char_class="Guerriero", level=2)
        fig.attributes["DES"] = 10
        fig.features = "Stile di Combattimento: Difesa"
        fig.inventory_grid[0] = {"name": "Cotta di Maglia", "type": "Armatura", "ac_base": 16, "container": "equipped"}
        self.assertEqual(compute_effective_ac(fig), 17)

    def test_speed_modifiers_heavy_armor_str_dwarf_exemption_and_exhaustion(self):
        # Weak Human in Plate (15 STR req) -> -10 ft
        hum = Character(name="WeakPlate", race="Umano", char_class="Chierico", level=1)
        hum.speed_unit = "ft"
        hum.speed = 30
        hum.attributes["FOR"] = 10
        hum.inventory_grid[0] = {
            "name": "Armatura a Piastre",
            "type": "Armatura",
            "category": "heavy",
            "ac_base": 18,
            "str_req": 15,
            "weight": 10.0,
            "container": "equipped",
        }
        pen_info = get_armor_nonproficiency_penalties(hum)
        self.assertEqual(pen_info["str_speed_penalty"], 10)
        self.assertEqual(hum.get_effective_speed(), 20)

        # Dwarf in Plate with FOR 8 -> exempt from STR penalty (PHB p.20), keeps 25 ft
        dwf = Character(name="DwarfPlate", race="Nano", char_class="Chierico", level=1)
        dwf.speed_unit = "ft"
        dwf.speed = 25
        dwf.attributes["FOR"] = 8
        dwf.inventory_grid[0] = dict(hum.inventory_grid[0])
        self.assertEqual(dwf.get_effective_speed(), 25)

        # Barbarian Lv.5 Fast Movement (+10) + Mobile (+10) = 50; Exhaustion 2 halves to 25; Exhaustion 5 = 0
        barb = Character(name="FastBarb", race="Umano", char_class="Barbaro", level=5)
        barb.speed_unit = "ft"
        barb.speed = 30
        barb.feats = ["Mobilità"]
        self.assertEqual(get_entity_speed_bonus_ft(barb), 20)
        self.assertEqual(barb.get_effective_speed(), 50)
        barb.exhaustion_level = 2
        self.assertEqual(barb.get_effective_speed(), 25)
        barb.exhaustion_level = 5
        self.assertEqual(barb.get_effective_speed(), 0)

        # Passive Perception with Observant (+5)
        obs = Character(name="Obs", char_class="Ranger", level=5)
        obs.attributes["SAG"] = 14
        obs.skills = {"Percezione": 1}
        obs.feats = ["Osservatore"]
        self.assertEqual(get_passive_observant_bonus(obs, "Percezione"), 5)
        self.assertEqual(10 + 2 + 3 + 5, 20)

    def test_death_saving_throws_nat1_halfling_luck_and_nat20(self):
        half = Character(name="LuckyHalf", race="Halfling", char_class="Ladro", level=2)
        half.hp_max = 15
        half.hp_current = 0
        half.conditions = ["Incosciente"]
        fake_sheet = SimpleNamespace(
            character=half,
            is_connected=False,
            network=None,
            hp_cur_var=SimpleNamespace(set=MagicMock()),
            update_death_saves_ui=MagicMock(),
            manager=None,
            roll_callback=MagicMock(),
        )
        # Halfling Luck rerolls Nat-1 -> rolls 12 -> +1 success
        with patch("client.sheet_panels.vitals_panel.random.randint", side_effect=[1, 12]):
            VitalsPanel.roll_death_save(fake_sheet)
        self.assertEqual(half.death_saves, {"successes": 1, "failures": 0})

        # Non-Halfling Nat-1 counts as 2 failures; second roll 5 reaches 3 failures -> Morto
        hum = Character(name="Unlucky", race="Umano", char_class="Guerriero", level=1)
        hum.hp_max = 12
        hum.hp_current = 0
        fake_sheet.character = hum
        with patch("client.sheet_panels.vitals_panel.random.randint", side_effect=[1, 5]):
            VitalsPanel.roll_death_save(fake_sheet)
            VitalsPanel.roll_death_save(fake_sheet)
        self.assertEqual(hum.death_saves["failures"], 3)
        self.assertIn("Morto", hum.conditions)

        # Nat-20 wakes up at 1 HP, clears Unconscious and resets death saves
        hum.death_saves = {"successes": 1, "failures": 2}
        hum.conditions = ["Incosciente", "Stabilizzato"]
        with patch("client.sheet_panels.vitals_panel.random.randint", return_value=20):
            VitalsPanel.roll_death_save(fake_sheet)
        self.assertEqual(hum.hp_current, 1)
        self.assertEqual(hum.death_saves, {"successes": 0, "failures": 0})
        self.assertNotIn("Incosciente", hum.conditions)


class TestCharacterSystemAuditProgressionInventoryMagicMultiplayer(_IsolatedEnvMixin, unittest.TestCase):
    """Covers progression, multiclassing, containers/attunement/charges, spellcasting, class resources, and multiplayer sync."""

    def test_multiclass_prerequisites_asi_class_level_gating_and_half_feats(self):
        fighter = Character(name="MCPrep", char_class="Guerriero", level=3)
        fighter.attributes = {"FOR": 14, "DES": 10, "COS": 14, "INT": 10, "SAG": 10, "CAR": 10}
        ok_fail, _ = check_multiclass_prerequisites(fighter, "Mago")
        self.assertFalse(ok_fail)

        fighter.attributes["INT"] = 13
        ok_pass, _ = check_multiclass_prerequisites(fighter, "Mago")
        self.assertTrue(ok_pass)

        # Fighter 3 -> Wizard 1 (total 4, no class reaches ASI level 4) -> no ASI; Fighter 4 -> ASI unlocks
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                dlg_no_asi = LevelUpDialog(root, fighter, lambda: None)
                dlg_no_asi.withdraw()
                dlg_no_asi.target_class_var.set("Mago")
                dlg_no_asi._on_multiclass_selected()
                self.assertFalse(dlg_no_asi.has_asi)
                dlg_no_asi.apply()
                self.assertEqual(fighter.level, 4)
                self.assertEqual(fighter.classes, {"Guerriero": 3, "Mago": 1})

                dlg_asi = LevelUpDialog(root, fighter, lambda: None)
                dlg_asi.withdraw()
                dlg_asi.target_class_var.set("Guerriero")
                dlg_asi._on_multiclass_selected()
                self.assertTrue(dlg_asi.has_asi)
                dlg_asi.apply()
                self.assertEqual(fighter.classes, {"Guerriero": 4, "Mago": 1})
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

        # Standalone Feat prereq + Half-feat Resilient (COS) + retroactive HP
        wiz = Character(name="ResWiz", char_class="Mago", level=4)
        wiz.hp_max = 18
        wiz.hp_current = 18
        wiz.attributes["COS"] = 13
        ok_heavy, _ = check_feat_prerequisites(wiz, "Maestro delle Armature Pesanti (Heavy Armor Master)")
        self.assertFalse(ok_heavy)
        res = apply_half_feat_bonus(wiz, "Resiliente", "COS")
        self.assertEqual(res["new_val"], 14)
        self.assertIn("COS", wiz.saving_throw_proficiencies)
        self.assertEqual(wiz.hp_max, 22)

    def test_multiclass_spell_slots_pact_isolation_and_hit_dice_pools(self):
        # Wizard 3 / Cleric 2 -> Effective Caster Level 5 (4/3/2)
        slots_5 = calculate_multiclass_spell_slots({"Mago": 3, "Chierico": 2})
        self.assertEqual((slots_5["1"]["max"], slots_5["2"]["max"], slots_5["3"]["max"]), (4, 3, 2))

        # Warlock 3 / Sorcerer 2 -> Caster Level 2 (3 lv1 slots) + separate Pact Magic (2 lv2 slots)
        slots_mix = calculate_multiclass_spell_slots({"Warlock": 3, "Stregone": 2})
        self.assertEqual(slots_mix["1"]["max"], 3)
        self.assertEqual(slots_mix["2"]["max"], 0)
        self.assertEqual(calculate_pact_magic_slots({"Warlock": 3}), {"max": 2, "current": 2, "level": 2})

        # Multi-die pool recovery (largest first)
        entity = {
            "classes": {"Guerriero": 3, "Mago": 3},
            "level": 6,
            "hit_dice_total": 6,
            "hit_dice_current": 0,
            "hit_dice_pools": {
                "d10": {"total": 3, "current": 0},
                "d6": {"total": 3, "current": 0},
            },
        }
        # Total = 6 HD -> recovers max(1, 6//2) = 3 HD (all 3 d10s recovered first)
        recovered = recover_hit_dice_pools(entity)
        self.assertEqual(recovered, 3)
        self.assertEqual(entity["hit_dice_pools"]["d10"]["current"], 3)
        self.assertEqual(entity["hit_dice_pools"]["d6"]["current"], 0)

    def test_inventory_containers_coin_weight_consumables_and_unpack(self):
        c = Character(name="PackTest", char_class="Guerriero", level=1)
        c.attributes["FOR"] = 10
        c.currency = {"MP": 0, "MO": 100, "ME": 0, "MA": 0, "MR": 0}  # 100 coins = 2.0 lb
        c.inventory_grid[0] = {"name": "Monete d'Oro", "qty": 100, "weight": 0.02, "_coins_synced": True, "container": "backpack"}
        c.inventory_grid[1] = {"name": "Borsa Conservante", "type": "Oggetto Meraviglioso", "qty": 1, "weight": 15.0, "container": "backpack"}
        c.inventory_grid[2] = {"name": "Spadone Pesante", "qty": 1, "weight": 300.0, "container": "bag_of_holding"}
        c.inventory_grid[3] = {"name": "Pozione di Guarigione", "type": "Consumabile", "qty": 2, "weight": 0.5, "container": "backpack"}
        c.inventory_grid[4] = {"name": "Zaino da Esploratore", "type": "Equipaggiamento", "qty": 1, "weight": 59.0, "container": "backpack"}

        # Bag of holding contents ignore carried character weight; _coins_synced prevents coin double weigh
        carried = compute_carried_weight_from_sheet(c.to_dict())
        self.assertAlmostEqual(carried, 2.0 + 15.0 + 1.0 + 59.0, places=2)
        self.assertEqual(InventoryPanel.get_estimated_gold_value({"MP": 1, "MO": 2, "MA": 15, "MR": 50}), 14.0)

        mgr = CharacterManager()
        c.hp_max = 20
        c.hp_current = 5
        root = tk.Tk()
        root.withdraw()
        sheet = None
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"), patch(
                "common.messagebox.messagebox.askyesno", return_value=True
            ), patch("random.randint", return_value=2):
                sheet = CharacterSheetFrame(root, c, mgr, is_connected=False)
                # 2d4+2 with randint->2 equals 6 -> 5 + 6 = 11
                sheet.spend_consumable(3)
                self.assertEqual(c.inventory_grid[3]["qty"], 1)
                self.assertEqual(c.hp_current, 11)

                sheet.unpack_starter_pack(4)
                names = [it.get("name") for it in c.inventory_grid if isinstance(it, dict)]
                self.assertIn("Sacco a Pelo", names)
                self.assertIn("Torce", names)
        finally:
            if sheet is not None:
                try:
                    sheet.destroy()
                except tk.TclError:
                    pass
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_attunement_limits_prerequisites_duplication_and_cursed_unattune(self):
        rogue13 = Character(name="Thief13", char_class="Ladro", subclass="Furfante", level=13)
        holy_avenger = {
            "name": "Vendicatore Sacro",
            "requires_attunement": True,
            "attuned_class": "Paladino",
            "container": "equipped",
        }
        # Thief Lv.13 Use Magic Device bypasses class/spell/race prereq (PHB p.97)
        ok_thief, _ = check_attunement_prerequisites(rogue13, holy_avenger)
        self.assertTrue(ok_thief)

        fig = Character(name="Fig", char_class="Guerriero", level=5)
        ok_fig, _ = check_attunement_prerequisites(fig, holy_avenger)
        self.assertFalse(ok_fig)

        # Cursed item blocks unattuning until Remove Curse is cast
        cursed = {
            "name": "Armatura della Vulnerabilità",
            "requires_attunement": True,
            "attuned": True,
            "cursed": True,
            "container": "equipped",
        }
        fig.inventory_grid[0] = cursed
        can_unattune, _ = can_unattune_item(cursed)
        self.assertFalse(can_unattune)
        lifted = lift_curse_on_inventory(fig)
        self.assertEqual(lifted, ["Armatura della Vulnerabilità"])
        can_after, _ = can_unattune_item(fig.inventory_grid[0])
        self.assertTrue(can_after)

        # Duplicate item rejection on short rest attunement
        item_a = {"name": "Anello di Protezione", "requires_attunement": True, "attuned": True, "container": "equipped"}
        item_dup = {"name": "Anello di Protezione", "requires_attunement": True, "attuned": False, "container": "backpack"}
        fig.inventory_grid[1] = item_a
        fig.inventory_grid[2] = item_dup
        ok_dup, _ = attune_item_short_rest(fig, 2)
        self.assertFalse(ok_dup)

    def test_magic_item_charges_expenditure_zero_destruction_and_dawn_recharge(self):
        wand = {"name": "Bacchetta dei Dardi Incantati", "type": "Bacchetta"}
        ch_info = detect_item_charges_defaults(wand)
        self.assertEqual((ch_info["charges_current"], ch_info["charges_max"]), (7, 7))
        wand["charges_current"] = ch_info["charges_current"]
        wand["charges_max"] = ch_info["charges_max"]

        # Spend down to 1, then hit 0 with mocked d20=1 -> destroyed
        ok1, msg1 = use_item_charge_dict(wand, 6)
        self.assertTrue(ok1)
        self.assertEqual(wand["charges_current"], 1)
        self.assertIn("1/7", msg1)
        with patch("common.dice.roll_dice", return_value={"total": 1}):
            ok2, msg2 = use_item_charge_dict(wand, 1)
        self.assertTrue(ok2)
        self.assertTrue(wand.get("magic_destroyed"))
        self.assertIn("1d20 = 1", msg2)

        # Dawn recharge restores another non-destroyed wand
        wand2 = {
            "name": "Bacchetta di Palle di Fuoco",
            "type": "Bacchetta",
            "charges_current": 1,
            "charges_max": 7,
            "recharge_dice": "1d6+1",
        }
        with patch("common.dice.roll_dice", return_value={"total": 5}):
            res_msg = recharge_item_dict(wand2)
        self.assertIsNotNone(res_msg)
        self.assertEqual(wand2["charges_current"], 6)

    def test_spellcasting_prepared_caps_rituals_scaling_materials_and_spell_points(self):
        pal_cleric = Character(
            name="PalCleric",
            char_class="Paladino 4 / Chierico 2",
            level=6,
        )
        pal_cleric.classes = {"Paladino": 4, "Chierico": 2}
        pal_cleric.attributes.update({"SAG": 16, "CAR": 14})
        # Pal 4 (4//2 + 2 = 4) + Cleric 2 (2 + 3 = 5) = 9 prepared cap
        self.assertEqual(SpellsPanel.get_max_prepared_spells(pal_cleric), 9)

        # Scaling checks
        self.assertEqual(SpellsPanel.scale_cantrip_formula("1d10", 5), "2d10")
        self.assertEqual(SpellsPanel.scale_cantrip_formula("1d10", 17), "4d10")
        self.assertEqual(SpellsPanel.scale_spell_formula_for_upcast("8d6", 3, 5, "Palla di Fuoco"), "10d6")

        # Costly/consumed physical material checks + DMG Spell Points Lv.6+ once/long rest limit
        wiz = Character(name="SPWiz", char_class="Mago", level=11)
        wiz.attributes["INT"] = 20
        wiz.spell_points_max = 64
        wiz.spell_points_current = 64
        wiz.inventory_grid[0] = {"name": "Diamante Puro", "qty": 1, "value_gp": 100.0}
        sp_mat = {"name": "Incantesimo Costoso", "level": 1, "material": "un diamante del valore di almeno 100 mo consumato"}
        ok_mat, consumed, need_gp, _ = check_spell_material_components(wiz, sp_mat)
        self.assertTrue(ok_mat)
        self.assertTrue(consumed)
        self.assertEqual(need_gp, 100)
        SpellsPanel.consume_material_component(wiz, sp_mat, need_gp)
        self.assertIsNone(wiz.inventory_grid[0])

        lvl6_sp = {"name": "Catena di Fulmini", "level": 6, "ritual": False}
        ok_6a, _, _ = SpellsPanel.execute_spell_resource_cost(wiz, lvl6_sp, 6, use_spell_points=True)
        self.assertTrue(ok_6a)
        ok_6b, _, err_6b = SpellsPanel.execute_spell_resource_cost(wiz, lvl6_sp, 6, use_spell_points=True)
        self.assertFalse(ok_6b)
        self.assertIn("DMG p. 288", err_6b)

    def test_class_resources_short_vs_long_rest_and_wild_shape_carryover(self):
        druid = Character(name="DruidWS", char_class="Druido", level=4)
        druid.hp_max = 28
        druid.hp_current = 20
        druid.ac = 14
        druid.speed = 30
        ok_ws, _ = druid.enter_wild_shape("Orso Bruno", beast_hp=34, beast_ac=11, beast_speed=40, beast_attributes={"FOR": 19})
        self.assertTrue(ok_ws)
        self.assertEqual((druid.hp_current, druid.ac, druid.speed, druid.attributes["FOR"]), (34, 11, 40, 19))

        # Revert with 12 excess damage -> original HP 20 - 12 = 8
        ok_rev, _ = druid.revert_wild_shape(excess_damage=12)
        self.assertTrue(ok_rev)
        self.assertEqual((druid.hp_current, druid.hp_max, druid.ac), (8, 28, 14))

        # Armor sleep check (XGtE p.77: limits HD recovery to 0.25 and blocks exhaustion recovery)
        pal = Character(name="HeavySleep", char_class="Paladino", level=8)
        pal.hp_max = 60
        pal.hp_current = 40
        pal.exhaustion_level = 2
        pal.sleeping_in_armor = True
        pal.inventory_grid[0] = {
            "name": "Armatura a Piastre",
            "type": "Armatura",
            "category": "heavy",
            "ac_base": 18,
            "container": "equipped",
        }
        info_sleep = evaluate_armor_sleep(pal)
        self.assertTrue(info_sleep["penalized"])
        self.assertAlmostEqual(info_sleep["hd_fraction"], 0.25, places=2)
        self.assertTrue(info_sleep["blocks_exhaustion_recovery"])

    def test_server_update_full_sheet_authority_and_reconnect_grace(self):
        gs = GameState(queue.Queue())
        p = Player("Thorin", MagicMock(), ("127.0.0.1", 5000))
        p.role = "Player"
        p.hp = 12
        p.max_hp = 30
        p.ac = 17
        p.full_sheet = {
            "name": "Thorin",
            "char_class": "Guerriero",
            "level": 3,
            "hp_current": 12,
            "hp_max": 30,
            "ac": 17,
            "starting_kit_applied": True,
            "inventory_grid": [{"name": "Zaino", "qty": 1}] + [None] * 24,
        }
        gs.players.append(p)

        # Non-DM spoofing max_hp / level jump via UPDATE_STATS + UPDATE_FULL_SHEET is blocked
        with patch("server.rules.character.send_message"), patch("server.rules.character.broadcast"):
            handle_update_stats_request({"hp": 12, "max_hp": 999}, p, gs)
            self.assertEqual(p.max_hp, 30)

            handle_update_full_sheet_request(
                {
                    "name": "Thorin",
                    "char_class": "Guerriero",
                    "level": 10,
                    "hp_current": 12,
                    "hp_max": 99,
                },
                p,
                gs,
            )
            self.assertEqual(p.full_sheet["level"], 3)
            self.assertEqual(p.full_sheet["hp_max"], 30)

            # Reconnect grace window preserves server state over stale joining client snapshot
            p._preserve_state_on_join = True
            p._preserve_join_until = time.monotonic() + 5.0
            handle_update_full_sheet_request(
                {"name": "Thorin", "char_class": "Guerriero", "level": 3, "hp_current": 30, "hp_max": 30},
                p,
                gs,
            )
            self.assertEqual(p.hp, 12)
            self.assertEqual(p.full_sheet["hp_current"], 12)

    def test_client_game_state_sync_preserves_initiative_and_persists_sheet(self):
        hero = Character(name="ElaraSync", char_class="Mago", level=5)
        hero.hp_max = 28
        hero.hp_current = 28
        hero.initiative = 3
        c = SimpleNamespace(
            name="ElaraSync",
            is_connected=True,
            is_dm=False,
            active_character=hero,
            players_data={},
            _pending_dm_loot=[],
            _asset_cache={},
            _is_my_turn=False,
            _action_surge_used_this_turn=False,
            combat_active=False,
            schedule_save_characters=MagicMock(),
            update_hero_summary_card=MagicMock(),
            update_action_economy_ui=MagicMock(),
            update_player_listbox=MagicMock(),
            redraw_map_and_players=MagicMock(),
            show_toast=MagicMock(),
            log_to_chat=MagicMock(),
            handle_dm_whisper_sync=None,
            network=SimpleNamespace(send=MagicMock()),
        )
        payload = {
            "combat_active": False,
            "players": [
                {
                    "name": "ElaraSync",
                    "position": [1, 1],
                    "hp": 14,
                    "max_hp": 28,
                    "temp_hp": 5,
                    "ac": 19,
                    "initiative": 18,
                    "conditions": [],
                    "active_effects": [],
                    "death_saves": {"successes": 0, "failures": 0},
                    "full_sheet": {"ac": 19, "exp": 7100, "spell_slots": {"1": {"max": 4, "current": 2}}},
                }
            ],
            "map": None,
        }
        ClientGUI.handle_game_state(c, payload)
        self.assertEqual(hero.hp_current, 14)
        self.assertEqual(hero.temp_hp, 5)
        self.assertEqual(hero.exp, 7100)
        # AUD-006b: Authoritative server AC must propagate to active_character.ac
        self.assertEqual(hero.ac, 19)
        # Turn roll initiative (18) must not overwrite permanent sheet initiative modifier (3)
        self.assertEqual(hero.initiative, 3)


class TestCharacterSystemAuditBaselineCharacterization(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic baseline characterization of confirmed defects/discrepancies AUD-001..AUD-010
    on unmodified production code (TASK-043 does NOT fix production code).
    """

    def test_audit_baseline_creation_and_resource_discrepancies(self):
        # AUD-001 (RESOLVED in TASK-044; previously dropped subrace & origin_place and skipped +1 Hill Dwarf Lv.2 HP -> 18)
        # + AUD-007 (OPEN): Wizard still writes trinket into both inventory and inventory_grid
        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.char_data.update(
                    {
                        "name": "GimliAudit",
                        "race": "Nano",
                        "subrace": "Nano delle Colline",
                        "origin_place": "Montagne",
                        "char_class": "Chierico",
                        "attributes": {"FOR": 14, "DES": 10, "COS": 13, "INT": 8, "SAG": 15, "CAR": 10},
                        "background": "Accolito",
                        "trinket": "Una chiave d'argento",
                    }
                )
                wiz.finish_creation()
                dwarf = created[0]
                self.assertEqual(dwarf.subrace, "Nano delle Colline")
                self.assertEqual(dwarf.origin_place, "Montagne")
                # AUD-007 (RESOLVED in TASK-047; previously wizard appended starter trinket to both legacy inventory and inventory_grid)
                self.assertEqual(dwarf.inventory, [])
                trinket_matches = [
                    it for it in dwarf.inventory_grid
                    if isinstance(it, dict) and "chiave d'argento" in str(it.get("name", "")).lower()
                ]
                self.assertEqual(len(trinket_matches), 1)
                self.assertTrue(bool(trinket_matches[0].get("item_id")))

                dlg = LevelUpDialog(root, dwarf, lambda: None)
                dlg.withdraw()
                dlg.apply()
                # Lv.1 = 8+2+1 = 11; Lv.2 Hill Dwarf = 11 + 5 + 2 + 1 = 19
                self.assertEqual(dwarf.hp_max, 19)
                wiz.destroy()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

        # AUD-008 (RESOLVED in TASK-048; previously direct starter kit gave Warlock spell_slots['1']
        # instead of pact_slots, and gave Wood Elf High Elf's 'Luce (Razza)')
        warlock = Character(name="WarlockKit", race="Umano", char_class="Warlock", level=1)
        apply_class_and_race_starter_kit(warlock)
        self.assertEqual(warlock.spell_slots["1"], {"max": 0, "current": 0})
        self.assertEqual(warlock.pact_slots, {"max": 1, "current": 1, "level": 1})

        wood_elf = Character(name="WoodElfKit", race="Elfo", char_class="Guerriero", level=1)
        wood_elf.subrace = "Elfo dei Boschi"
        apply_class_and_race_starter_kit(wood_elf)
        self.assertFalse(any("luce" in str(sp.get("name", "")).lower() for sp in wood_elf.spellbook))

        # AUD-002 (RESOLVED in TASK-044; previously mutated max -> 1 and retained slot after long_rest)
        sorc = Character(name="FlexSorc", char_class="Stregone", level=3)
        sorc.spell_slots["1"] = {"max": 0, "current": 0}
        sorc.sorcery_points_max = 3
        sorc.sorcery_points_current = 3
        ok_conv, _ = sorc.convert_sorcery_points_to_slot(1)
        self.assertTrue(ok_conv)
        self.assertEqual(sorc.spell_slots["1"], {"max": 0, "current": 1})
        self.assertEqual(sorc.flexible_casting_slots.get("1"), 1)
        sorc.long_rest()
        self.assertEqual(sorc.spell_slots["1"], {"max": 0, "current": 0})
        self.assertEqual(sorc.flexible_casting_slots, {})

        # AUD-004 + AUD-005 (RESOLVED in TASK-045; previously non-Barbarian got rage_max/rage_current=3 on long_rest
        # and Cleric could invoke arcane_recovery({1: 2}) -> True)
        cleric = Character(name="ClrAudit", char_class="Chierico", level=5)
        self.assertEqual(cleric.class_resources.get("rage_max"), 0)
        self.assertEqual(cleric.class_resources.get("rage_current"), 0)
        cleric.spell_slots["1"] = {"max": 4, "current": 1}
        ok_ar, _ = cleric.arcane_recovery({1: 2})
        self.assertFalse(ok_ar)
        self.assertEqual(cleric.spell_slots["1"]["current"], 1)
        self.assertFalse(cleric.arcane_recovery_used)
        cleric.long_rest()
        self.assertEqual(cleric.class_resources.get("rage_max"), 0)
        self.assertEqual(cleric.class_resources.get("rage_current"), 0)

        # AUD-010f: Character.get_effective_save_bonus omits Rogue Lv.15 Slippery Mind when SAG not in profs
        rogue_direct = Character(name="RogueDirect", char_class="Ladro", level=15)
        rogue_direct.attributes["SAG"] = 10
        rogue_direct.saving_throw_proficiencies = ["DES", "INT"]
        self.assertEqual(rogue_direct.get_effective_save_bonus("SAG"), 0)

        # AUD-010g: check_spell_material_components reads curr['gp']/curr['pp'] instead of Italian MO/MP
        cleric_mo = Character(name="ClericMO", char_class="Chierico", level=5)
        cleric_mo.currency["MO"] = 200
        ok_mat_mo, _, gp_req, _ = check_spell_material_components(
            cleric_mo, {"name": "Revivify", "material": "diamanti per un valore di 200 mo consumati"}
        )
        self.assertFalse(ok_mat_mo)
        self.assertEqual(gp_req, 200)

    def test_audit_baseline_equipment_weapon_sync_and_short_rest_discrepancies(self):
        # AUD-003 (RESOLVED in TASK-044; previously hardcoded proficient=True on Wizard holding Spadone -> (2, 2))
        wiz = Character(name="WizSword", char_class="Mago", level=1)
        wiz.attributes["FOR"] = 10
        wiz.inventory_grid[0] = {"name": "Spadone", "type": "Arma", "damage": "2d6 tagliente", "qty": 1, "container": "equipped"}
        wiz.sync_weapons_from_inventory()
        spadone = next(w for w in wiz.weapons if w.get("name") == "Spadone")
        self.assertFalse(spadone["proficient"])
        txc_total, _, prof_b, _, _ = CombatPanel.calculate_weapon_txc(wiz, spadone)
        self.assertEqual((txc_total, prof_b), (0, 0))

        # AUD-009a (2014 PHB Errata p. 147): carrying/holding a two-handed weapon with a wielded Shield
        # still grants +2 Shield AC; the Two-Handed property applies ONLY when attacking with the weapon.
        barb = Character(name="2HShield", char_class="Barbaro", level=1)
        barb.attributes.update({"FOR": 18, "DES": 10, "COS": 16})  # Unarmored = 13
        barb.inventory_grid[0] = {"name": "Ascia Bipenne", "type": "Arma", "qty": 1, "container": "equipped"}
        barb.inventory_grid[1] = {"name": "Scudo", "type": "Scudo", "ac_base": 2, "qty": 1, "container": "equipped"}
        self.assertEqual(compute_effective_ac(barb), 15)
        from common.item_modifiers import validate_weapon_attack_hand_occupancy
        ok_2h, reason_2h = validate_weapon_attack_hand_occupancy(barb, "Ascia Bipenne")
        self.assertFalse(ok_2h)
        self.assertTrue(bool(reason_2h))

        # AUD-009b (RESOLVED in TASK-047; previously Character.from_dict injected 2 fallback weapons on weapons=[])
        monk_reloaded = Character.from_dict({"name": "MonkEmpty", "char_class": "Monaco", "level": 1, "weapons": []})
        self.assertEqual(len(monk_reloaded.weapons), 0)

        # AUD-010a: Short rest hit die clamps healing to >= 1 even when roll + CON <= 0
        sick = Character(name="SickWiz", char_class="Mago", level=2)
        sick.hp_max = 10
        sick.hp_current = 2
        sick.attributes["COS"] = 4  # -3 modifier
        sick.hit_dice_current = 2
        with patch("random.randint", return_value=1):
            res_hd = sick.spend_hit_die_single()
        self.assertEqual(res_hd["healed"], 1)
        self.assertEqual(sick.hp_current, 3)

        # AUD-010b: Bare multiclass dict without saving_throw_proficiencies leaves []
        mc_norm = normalize_character_dict(
            {"name": "MCBare", "char_class": "Mago 1 / Guerriero 1", "classes": {"Mago": 1, "Guerriero": 1}}
        )
        self.assertEqual(mc_norm["saving_throw_proficiencies"], [])


class TestTask044CriticalMechanicsRegressions(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic regression tests for TASK-044 critical fixes:
    - AUD-001: Subrace & origin_place persistence and Hill Dwarf Dwarven Toughness HP progression.
    - AUD-002: Temporary spell slots from Flexible Casting cleared on Long Rest.
    - AUD-003: Accurate weapon proficiency calculation across class, race, feat, custom, and reload.
    """

    def test_aud001_hill_dwarf_progression_levels_1_to_5_with_reloads(self):
        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.char_data.update(
                    {
                        "name": "Bruggan Hill",
                        "race": "Nano",
                        "subrace": "Nano delle Colline",
                        "origin_place": "Mithral Hall",
                        "char_class": "Chierico",
                        "attributes": {"FOR": 14, "DES": 10, "COS": 13, "INT": 8, "SAG": 15, "CAR": 10},
                        "background": "Accolito",
                    }
                )
                wiz.finish_creation()
                wiz.destroy()

                dwarf_lv1 = created[0]
                cid = dwarf_lv1.id
                # Level 1: Cleric d8 (8) + CON 15 (+2) + Dwarven Toughness (+1) = 11 (must not double-apply)
                self.assertEqual(dwarf_lv1.subrace, "Nano delle Colline")
                self.assertEqual(dwarf_lv1.origin_place, "Mithral Hall")
                self.assertEqual(dwarf_lv1.attributes["COS"], 15)
                self.assertEqual(dwarf_lv1.hp_max, 11)

                # Reload from disk before leveling to Lv.2
                mgr2 = CharacterManager()
                d2 = mgr2.get_character_by_id(cid)
                self.assertEqual(d2.subrace, "Nano delle Colline")
                self.assertEqual(d2.origin_place, "Mithral Hall")
                dlg2 = LevelUpDialog(root, d2, lambda: None)
                dlg2.withdraw()
                dlg2.hp_choice.set("media")
                dlg2.apply()
                self.assertEqual(d2.level, 2)
                self.assertEqual(d2.hp_max, 19)  # 11 + 5 (avg d8) + 2 (CON) + 1 (Hill Dwarf)
                mgr2.update_character(d2)

                # Reload and progress through Lv.3, Lv.4 (+2 SAG ASI so CON stays 15), Lv.5
                expected_hps = {3: 27, 4: 35, 5: 43}
                for target_lvl in (3, 4, 5):
                    mgr_n = CharacterManager()
                    dn = mgr_n.get_character_by_id(cid)
                    self.assertEqual(dn.subrace, "Nano delle Colline")
                    self.assertEqual(dn.origin_place, "Mithral Hall")
                    dlg = LevelUpDialog(root, dn, lambda: None)
                    dlg.withdraw()
                    dlg.hp_choice.set("media")
                    if target_lvl == 4:
                        dlg.asi_choice_var.set("single")
                        dlg.asi_single_stat.set("SAG")
                    dlg.apply()
                    self.assertEqual(dn.level, target_lvl)
                    self.assertEqual(dn.hp_max, expected_hps[target_lvl])
                    mgr_n.update_character(dn)

                # Final fresh reload verifies Lv.5 state survived disk round-trip
                final_d = CharacterManager().get_character_by_id(cid)
                self.assertEqual(final_d.level, 5)
                self.assertEqual(final_d.hp_max, 43)
                self.assertEqual(final_d.subrace, "Nano delle Colline")
                self.assertEqual(final_d.origin_place, "Mithral Hall")
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_aud001_hill_dwarf_con_asi_and_mountain_dwarf_and_legacy_no_subrace(self):
        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                # 1. Hill Dwarf raising COS from 15 (+2) to 16 (+3) at Lv.4 -> retro +4 HP + Lv.4/Lv.5 progression
                hd = Character(name="HillConASI", race="Nano", char_class="Chierico", level=3)
                hd.subrace = "Nano delle Colline"
                hd.attributes["COS"] = 15
                hd.hp_max = 27
                hd.hp_current = 27
                dlg4 = LevelUpDialog(root, hd, lambda: None)
                dlg4.withdraw()
                dlg4.hp_choice.set("media")
                dlg4.asi_choice_var.set("dual")
                dlg4.asi_dual_stat1.set("COS")
                dlg4.asi_dual_stat2.set("SAG")
                dlg4.apply()
                # Lv.4: 27 + (5 + 2 + 1) + 4 retro = 39
                self.assertEqual(hd.attributes["COS"], 16)
                self.assertEqual(hd.hp_max, 39)
                dlg5 = LevelUpDialog(root, hd, lambda: None)
                dlg5.withdraw()
                dlg5.hp_choice.set("media")
                dlg5.apply()
                # Lv.5: 39 + (5 + 3 + 1) = 48
                self.assertEqual(hd.hp_max, 48)

                # 2. Mountain Dwarf created via Wizard must NOT get Dwarven Toughness despite RACES['Nano']['desc'] preview
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.char_data.update(
                    {
                        "name": "Durin Mountain",
                        "race": "Nano",
                        "subrace": "Nano delle Montagne",
                        "origin_place": "Erebor",
                        "char_class": "Guerriero",
                        "attributes": {"FOR": 14, "DES": 10, "COS": 12, "INT": 8, "SAG": 10, "CAR": 10},
                        "background": "Soldato",
                    }
                )
                wiz.finish_creation()
                wiz.destroy()
                mtn = created[0]
                self.assertEqual(mtn.subrace, "Nano delle Montagne")
                self.assertEqual(mtn.origin_place, "Erebor")
                self.assertEqual(mtn.attributes["COS"], 14)  # 12 + 2 racial
                self.assertEqual(mtn.hp_max, 12)  # d10 (10) + CON (+2), NO +1 Hill Dwarf bonus
                dlg_m = LevelUpDialog(root, mtn, lambda: None)
                dlg_m.withdraw()
                dlg_m.hp_choice.set("media")
                dlg_m.apply()
                self.assertEqual(mtn.hp_max, 20)  # 12 + 6 (avg d10) + 2 (CON), NO +1

                # 3. Legacy character JSON without explicit subrace field and no Dwarven Toughness feature
                from common.races_data import RACES
                legacy_plain = Character.from_dict(
                    {
                        "name": "LegacyDwarfPlain",
                        "race": "Nano",
                        "char_class": "Chierico",
                        "level": 1,
                        "attributes": {"FOR": 14, "DES": 10, "COS": 14, "INT": 10, "SAG": 14, "CAR": 10},
                        "hp_max": 10,
                        "hp_current": 10,
                        "features": "Tratti razziali:\n" + RACES["Nano"]["desc"],
                        "starting_kit_applied": True,
                    }
                )
                self.assertEqual(legacy_plain.subrace, "")
                self.assertEqual(legacy_plain.origin_place, "")
                dlg_lp = LevelUpDialog(root, legacy_plain, lambda: None)
                dlg_lp.withdraw()
                dlg_lp.hp_choice.set("media")
                dlg_lp.apply()
                self.assertEqual(legacy_plain.hp_max, 17)  # 10 + 5 + 2 (catalog preview must not trigger bonus)

                # 4. Legacy character without subrace field but explicit Dwarven Toughness trait/feature
                legacy_dt = Character.from_dict(
                    {
                        "name": "LegacyHillTrait",
                        "race": "Nano",
                        "char_class": "Chierico",
                        "level": 1,
                        "attributes": {"FOR": 14, "DES": 10, "COS": 14, "INT": 10, "SAG": 14, "CAR": 10},
                        "hp_max": 11,
                        "hp_current": 11,
                        "features": "Tenacia Nanica: +1 PF massimo per livello.",
                        "starting_kit_applied": True,
                    }
                )
                dlg_ld = LevelUpDialog(root, legacy_dt, lambda: None)
                dlg_ld.withdraw()
                dlg_ld.hp_choice.set("media")
                dlg_ld.apply()
                self.assertEqual(legacy_dt.hp_max, 19)  # 11 + 5 + 2 + 1
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_aud002_flexible_casting_consume_reload_and_long_rest(self):
        # 1. Create temporary slot above permanent max, consume via SpellsPanel, then long_rest
        sorc = Character(name="LyraSorcerer", char_class="Stregone", level=5)
        sorc.spell_slots["1"] = {"max": 4, "current": 4}
        sorc.spell_slots["2"] = {"max": 3, "current": 3}
        sorc.spell_slots["3"] = {"max": 2, "current": 1}
        sorc.sorcery_points_max = 5
        sorc.sorcery_points_current = 5

        ok, _ = sorc.convert_sorcery_points_to_slot(1)
        self.assertTrue(ok)
        self.assertEqual(sorc.sorcery_points_current, 3)
        self.assertEqual(sorc.spell_slots["1"], {"max": 4, "current": 5})
        self.assertEqual(sorc.flexible_casting_slots, {"1": 1})

        # Consume 1st-level slot (should consume temporary slot first)
        ok_cast, _, err_cast = SpellsPanel.execute_spell_resource_cost(
            sorc, {"name": "Dardo Incantato", "level": 1, "ritual": False}, 1
        )
        self.assertTrue(ok_cast, err_cast)
        self.assertEqual(sorc.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(sorc.flexible_casting_slots, {})

        # Long rest restores permanent slots and SP with no inflated max
        sorc.long_rest()
        self.assertEqual(sorc.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(sorc.spell_slots["3"], {"max": 2, "current": 2})
        self.assertEqual(sorc.sorcery_points_current, 5)
        self.assertEqual(sorc.flexible_casting_slots, {})

        # 2. Multiple temporary slots across levels, save/reload persistence, then long_rest clears all temp
        mgr = CharacterManager()
        sorc.spell_slots["1"] = {"max": 4, "current": 2}
        sorc.spell_slots["2"] = {"max": 3, "current": 0}
        sorc.sorcery_points_max = 7
        sorc.sorcery_points_current = 7
        self.assertTrue(sorc.convert_sorcery_points_to_slot(1)[0])  # -2 SP -> 5 SP
        self.assertTrue(sorc.convert_sorcery_points_to_slot(1)[0])  # -2 SP -> 3 SP
        self.assertTrue(sorc.convert_sorcery_points_to_slot(2)[0])  # -3 SP -> 0 SP
        self.assertEqual(sorc.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(sorc.spell_slots["2"], {"max": 3, "current": 1})
        self.assertEqual(sorc.flexible_casting_slots, {"1": 2, "2": 1})

        mgr.add_character(sorc)
        reloaded = CharacterManager().get_character_by_id(sorc.id)
        self.assertEqual(reloaded.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(reloaded.spell_slots["2"], {"max": 3, "current": 1})
        self.assertEqual(reloaded.flexible_casting_slots, {"1": 2, "2": 1})
        self.assertEqual(reloaded.sorcery_points_current, 0)

        # Consume via consume_spell_or_pact_slot
        ok_c, _ = consume_spell_or_pact_slot(reloaded, 2, prefer_pact=False)
        self.assertTrue(ok_c)
        self.assertEqual(reloaded.spell_slots["2"], {"max": 3, "current": 0})
        self.assertEqual(reloaded.flexible_casting_slots, {"1": 2})

        reloaded.long_rest()
        self.assertEqual(reloaded.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(reloaded.spell_slots["2"], {"max": 3, "current": 3})
        self.assertEqual(reloaded.flexible_casting_slots, {})
        self.assertEqual(reloaded.sorcery_points_current, 7)

        # 3. Legitimate permanent slot modification (e.g. custom boon max=5 on Lv.3 Sorcerer) is preserved
        boon_sorc = Character(name="BoonSorc", char_class="Stregone", level=3)
        boon_sorc.spell_slots["1"] = {"max": 5, "current": 5}
        boon_sorc.sorcery_points_max = 3
        boon_sorc.sorcery_points_current = 3
        self.assertTrue(boon_sorc.convert_sorcery_points_to_slot(1)[0])
        self.assertEqual(boon_sorc.spell_slots["1"], {"max": 5, "current": 6})
        boon_sorc.long_rest()
        self.assertEqual(boon_sorc.spell_slots["1"], {"max": 5, "current": 5})

    def test_aud002_flexible_casting_multiclass_and_warlock_pact_independence(self):
        # Sorcerer 3 / Wizard 2 (Effective Caster Lv.5: 4/3/2)
        mc = Character(name="SorcWiz", char_class="Stregone 3 / Mago 2", level=5)
        mc.classes = {"Stregone": 3, "Mago": 2}
        mc.spell_slots = calculate_multiclass_spell_slots(mc.classes)
        mc.sorcery_points_max = 3
        mc.sorcery_points_current = 3
        self.assertTrue(mc.convert_sorcery_points_to_slot(2)[0])
        self.assertEqual(mc.spell_slots["2"], {"max": 3, "current": 4})
        self.assertEqual(mc.flexible_casting_slots, {"2": 1})
        mc.long_rest()
        self.assertEqual(mc.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(mc.spell_slots["2"], {"max": 3, "current": 3})
        self.assertEqual(mc.spell_slots["3"], {"max": 2, "current": 2})
        self.assertEqual(mc.flexible_casting_slots, {})

        # Sorcerer 3 / Warlock 2 (Caster Lv.3: 4/2 + Pact 2x Lv.1)
        sw = Character(name="Coffeelock", char_class="Stregone 3 / Warlock 2", level=5)
        sw.classes = {"Stregone": 3, "Warlock": 2}
        sw.spell_slots = calculate_multiclass_spell_slots(sw.classes)
        sw.pact_slots = {"max": 2, "current": 0, "level": 1}
        sw.sorcery_points_max = 3
        sw.sorcery_points_current = 3
        self.assertTrue(sw.convert_sorcery_points_to_slot(1)[0])
        # Short rest restores ONLY pact slots; temp slot remains until long rest
        sw.short_rest(hd_to_spend=0)
        self.assertEqual(sw.pact_slots, {"max": 2, "current": 2, "level": 1})
        self.assertEqual(sw.spell_slots["1"], {"max": 4, "current": 5})
        self.assertEqual(sw.flexible_casting_slots, {"1": 1})
        # Long rest removes temp slot and preserves pact & multiclass permanent slots
        sw.pact_slots["current"] = 1
        sw.long_rest()
        self.assertEqual(sw.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(sw.spell_slots["2"], {"max": 2, "current": 2})
        self.assertEqual(sw.pact_slots, {"max": 2, "current": 2, "level": 1})
        self.assertEqual(sw.flexible_casting_slots, {})

    def test_aud002_sheet_save_preserves_temp_slot_and_rollback(self):
        sorc = Character(name="SheetTempSorc", char_class="Stregone", level=3)
        sorc.spell_slots["1"] = {"max": 4, "current": 4}
        sorc.sorcery_points_max = 3
        sorc.sorcery_points_current = 3
        self.assertTrue(sorc.convert_sorcery_points_to_slot(1)[0])  # 5/4 temp slot; 1 SP left (too low for Quickened 2 SP)
        # Metamagic failure must roll back BOTH slot current AND flexible_casting_slots
        ok_m, _, _ = SpellsPanel.execute_spell_resource_cost(
            sorc, {"name": "Dardo Incantato", "level": 1, "ritual": False}, 1, metamagic_key="quickened"
        )
        self.assertFalse(ok_m)
        self.assertEqual(sorc.spell_slots["1"], {"max": 4, "current": 5})
        self.assertEqual(sorc.flexible_casting_slots, {"1": 1})

        # CharacterSheetFrame.save_character() must not clamp current=5 down to max=4
        mgr = CharacterManager()
        root = tk.Tk()
        root.withdraw()
        sheet = None
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                sheet = CharacterSheetFrame(root, sorc, mgr, is_connected=False)
                self.assertEqual(sheet.slot_vars["1"]["max"].get(), 4)
                self.assertEqual(sheet.slot_vars["1"]["current"].get(), 5)
                sheet.save_character(close_after=False)
                self.assertEqual(sorc.spell_slots["1"], {"max": 4, "current": 5})
                self.assertEqual(sorc.flexible_casting_slots, {"1": 1})
        finally:
            if sheet is not None:
                try:
                    sheet.destroy()
                except tk.TclError:
                    pass
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_aud003_weapon_proficiency_sources_and_reload_consistency(self):
        # 1. Fighter using Greatsword -> proficient (+FOR 3 + PB 2 = +5)
        fighter = Character(name="FigGS", race="Umano", char_class="Guerriero", level=1)
        fighter.attributes["FOR"] = 16
        fighter.inventory_grid[0] = {"name": "Spadone", "type": "Arma", "damage_dice": "2d6", "container": "equipped"}
        fighter.sync_weapons_from_inventory()
        w_f = next(w for w in fighter.weapons if w["name"] == "Spadone")
        self.assertTrue(w_f["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(fighter, w_f)[0], 5)

        # 2. Wizard using Greatsword vs Dagger/Quarterstaff
        wiz = Character(name="WizMix", race="Umano", char_class="Mago", level=1)
        wiz.attributes.update({"FOR": 10, "DES": 14})
        wiz.inventory_grid[0] = {"name": "Spadone", "type": "Arma", "damage_dice": "2d6", "container": "equipped"}
        wiz.inventory_grid[1] = {"name": "Pugnale", "type": "Arma", "damage_dice": "1d4", "container": "equipped"}
        wiz.inventory_grid[2] = {"name": "Bastone Ferrato", "type": "Arma", "damage_dice": "1d6", "container": "equipped"}
        wiz.sync_weapons_from_inventory()
        w_gs = next(w for w in wiz.weapons if w["name"] == "Spadone")
        w_dag = next(w for w in wiz.weapons if w["name"] == "Pugnale")
        w_qs = next(w for w in wiz.weapons if w["name"] == "Bastone Ferrato")
        self.assertFalse(w_gs["proficient"])
        self.assertEqual((CombatPanel.calculate_weapon_txc(wiz, w_gs)[0], CombatPanel.calculate_weapon_txc(wiz, w_gs)[2]), (0, 0))
        self.assertTrue(w_dag["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(wiz, w_dag)[0], 4)  # DES +2 + PB +2
        self.assertTrue(w_qs["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(wiz, w_qs)[0], 2)  # FOR +0 + PB +2

        # 3. Rogue using Rapier & Shortbow (proficient) vs Greatsword (not proficient)
        rogue = Character(name="RogMix", race="Umano", char_class="Ladro", level=1)
        rogue.attributes.update({"FOR": 10, "DES": 16})
        rogue.inventory_grid[0] = {"name": "Stocco", "type": "Arma", "damage_dice": "1d8", "container": "equipped"}
        rogue.inventory_grid[1] = {"name": "Arco Corto", "type": "Arma", "damage_dice": "1d6", "container": "equipped"}
        rogue.inventory_grid[2] = {"name": "Spadone", "type": "Arma", "damage_dice": "2d6", "container": "equipped"}
        rogue.sync_weapons_from_inventory()
        self.assertTrue(next(w for w in rogue.weapons if w["name"] == "Stocco")["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(rogue, next(w for w in rogue.weapons if w["name"] == "Stocco"))[0], 5)
        self.assertTrue(next(w for w in rogue.weapons if w["name"] == "Arco Corto")["proficient"])
        self.assertFalse(next(w for w in rogue.weapons if w["name"] == "Spadone")["proficient"])

        # 4. Racial weapon proficiencies (Dwarf, High Elf) and Half-Elf exclusion
        dwf_wiz = Character(name="DwarfWiz", race="Nano", char_class="Mago", level=1)
        dwf_wiz.attributes["FOR"] = 14
        dwf_wiz.inventory_grid[0] = {"name": "Martello da Guerra", "type": "Arma", "container": "equipped"}
        dwf_wiz.inventory_grid[1] = {"name": "Spadone", "type": "Arma", "container": "equipped"}
        dwf_wiz.sync_weapons_from_inventory()
        self.assertTrue(next(w for w in dwf_wiz.weapons if w["name"] == "Martello da Guerra")["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(dwf_wiz, next(w for w in dwf_wiz.weapons if w["name"] == "Martello da Guerra"))[0], 4)
        self.assertFalse(next(w for w in dwf_wiz.weapons if w["name"] == "Spadone")["proficient"])

        elf_wiz = Character(name="ElfWiz", race="Elfo", char_class="Mago", level=1)
        elf_wiz.subrace = "Alto Elfo"
        elf_wiz.attributes.update({"FOR": 12, "DES": 16})
        elf_wiz.inventory_grid[0] = {"name": "Spada Lunga", "type": "Arma", "container": "equipped"}
        elf_wiz.inventory_grid[1] = {"name": "Arco Lungo", "type": "Arma", "container": "equipped"}
        elf_wiz.sync_weapons_from_inventory()
        self.assertTrue(next(w for w in elf_wiz.weapons if w["name"] == "Spada Lunga")["proficient"])
        self.assertTrue(next(w for w in elf_wiz.weapons if w["name"] == "Arco Lungo")["proficient"])

        half_elf_wiz = Character(name="HalfElfWiz", race="Mezzelfo", char_class="Mago", level=1)
        half_elf_wiz.inventory_grid[0] = {"name": "Spada Lunga", "type": "Arma", "container": "equipped"}
        half_elf_wiz.sync_weapons_from_inventory()
        self.assertFalse(next(w for w in half_elf_wiz.weapons if w["name"] == "Spada Lunga")["proficient"])

        # 5. Feat-granted proficiency: Weapon Master grants, GWM & PAM do NOT grant
        wiz_gwm = Character(name="WizGWM", race="Umano", char_class="Mago", level=4)
        wiz_gwm.feats = ["Maestro d'Armi Possenti (Great Weapon Master)", "Maestro delle Armi su Asta (Polearm Master)"]
        wiz_gwm.inventory_grid[0] = {"name": "Spadone", "type": "Arma", "container": "equipped"}
        wiz_gwm.inventory_grid[1] = {"name": "Alabarda", "type": "Arma", "container": "equipped"}
        wiz_gwm.sync_weapons_from_inventory()
        self.assertFalse(next(w for w in wiz_gwm.weapons if w["name"] == "Spadone")["proficient"])
        self.assertFalse(next(w for w in wiz_gwm.weapons if w["name"] == "Alabarda")["proficient"])

        wiz_wm = Character(name="WizWM", race="Umano", char_class="Mago", level=4)
        wiz_wm.feats = ["Maestro d'Armi (Spadone)"]
        wiz_wm.inventory_grid[0] = {"name": "Spadone", "type": "Arma", "container": "equipped"}
        wiz_wm.inventory_grid[1] = {"name": "Alabarda", "type": "Arma", "container": "equipped"}
        wiz_wm.sync_weapons_from_inventory()
        w_wm_gs = next(w for w in wiz_wm.weapons if w["name"] == "Spadone")
        self.assertTrue(w_wm_gs["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(wiz_wm, w_wm_gs)[2], 2)
        self.assertFalse(next(w for w in wiz_wm.weapons if w["name"] == "Alabarda")["proficient"])

        # 6. Custom proficiency list + equip/unequip + save/reload consistency
        wiz_custom = Character(name="WizCustom", race="Umano", char_class="Mago", level=1)
        wiz_custom.attributes["FOR"] = 12
        wiz_custom.weapon_proficiencies = ["Spadone"]
        wiz_custom.inventory_grid[0] = {"name": "Spadone", "type": "Arma", "container": "equipped"}
        wiz_custom.inventory_grid[1] = {"name": "Alabarda", "type": "Arma", "container": "backpack"}
        wiz_custom.sync_weapons_from_inventory()
        mgr = CharacterManager()
        mgr.add_character(wiz_custom)
        reloaded = CharacterManager().get_character_by_id(wiz_custom.id)
        re_gs = next(w for w in reloaded.weapons if w["name"] == "Spadone")
        re_ha = next(w for w in reloaded.weapons if w["name"] == "Alabarda")
        self.assertTrue(re_gs["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(reloaded, re_gs)[0], 3)  # FOR +1 + PB +2
        self.assertFalse(re_ha["proficient"])
        self.assertEqual(CombatPanel.calculate_weapon_txc(reloaded, re_ha)[0], 1)  # FOR +1 + 0

        # Unequip -> re-equip stays consistent
        reloaded.inventory_grid[0]["container"] = "backpack"
        reloaded.sync_weapons_from_inventory()
        reloaded.inventory_grid[0]["container"] = "equipped"
        reloaded.sync_weapons_from_inventory()
        self.assertTrue(next(w for w in reloaded.weapons if w["name"] == "Spadone")["proficient"])
        self.assertFalse(next(w for w in reloaded.weapons if w["name"] == "Alabarda")["proficient"])


class TestTask045ResourceAndRecoveryRegressions(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic regression tests for TASK-045 fixes:
    - AUD-004: Barbarian Rage strictly restricted to Barbarian levels (or explicit alt feature).
    - AUD-005: Arcane Recovery strictly restricted to Wizard; Natural Recovery strictly restricted
      to Circle of the Land Druid Lv.2+ and kept explicitly distinct.
    """

    def test_aud004_non_barbarians_never_receive_rage_and_wizard_creation(self):
        # Direct construction, reload, and long rest
        for cls_name in ("Chierico", "Mago"):
            ch = Character(name=f"NoRage_{cls_name}", char_class=cls_name, level=5)
            self.assertEqual(ch.class_resources.get("rage_max"), 0, cls_name)
            self.assertEqual(ch.class_resources.get("rage_current"), 0, cls_name)
            ch.long_rest()
            self.assertEqual(ch.class_resources.get("rage_max"), 0, cls_name)
            self.assertEqual(ch.class_resources.get("rage_current"), 0, cls_name)

            mgr = CharacterManager()
            mgr.add_character(ch)
            reloaded = CharacterManager().get_character_by_id(ch.id)
            self.assertEqual(reloaded.class_resources.get("rage_max"), 0, cls_name)
            self.assertEqual(reloaded.class_resources.get("rage_current"), 0, cls_name)
            reloaded.long_rest()
            self.assertEqual(reloaded.class_resources.get("rage_max"), 0, cls_name)
            self.assertEqual(reloaded.class_resources.get("rage_current"), 0, cls_name)

        # Wizard-created character has 0/0 Rage
        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.char_data.update(
                    {
                        "name": "WizNoRage",
                        "campaign": "Test",
                        "race": "Umano",
                        "subrace": "",
                        "char_class": "Mago",
                        "background": "Saggio",
                        "alignment": "NB",
                        "base_stats": {"FOR": 8, "DES": 14, "COS": 12, "INT": 15, "SAG": 13, "CAR": 10},
                        "skills": ["Arcano", "Storia"],
                    }
                )
                wiz.finish_creation()
                wiz.destroy()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0].class_resources.get("rage_max"), 0)
        self.assertEqual(created[0].class_resources.get("rage_current"), 0)

        # Legacy polluted non-Barbarian JSON sanitized to 0/0
        polluted = normalize_character_dict(
            {
                "name": "LegacyCleric",
                "char_class": "Chierico",
                "level": 5,
                "class_resources": {"second_wind": True, "action_surge": True, "rage_max": 2, "rage_current": 2},
            }
        )
        self.assertEqual(polluted["class_resources"]["rage_max"], 0)
        self.assertEqual(polluted["class_resources"]["rage_current"], 0)

    def test_aud004_explicit_rage_feature_vs_false_positive_keywords(self):
        # False-positive substrings containing "ira" must NOT grant Rage
        from server.rules.class_abilities import handle_class_feature_request

        fp_dict = normalize_character_dict(
            {
                "name": "BardIspirazione",
                "char_class": "Bardo",
                "level": 3,
                "features": "Ispirazione Bardica; Ritirare dadi; Mira precisa; Spirale arcana.",
                "class_resources": {"rage_max": 2, "rage_current": 2},
            }
        )
        self.assertEqual(fp_dict["class_resources"]["rage_max"], 0)
        self.assertEqual(fp_dict["class_resources"]["rage_current"], 0)

        gs = GameState(queue.Queue())
        fp_player = Player("BardIspirazione", MagicMock(), ("127.0.0.1", 5000))
        fp_player.full_sheet = fp_dict
        gs.players = [fp_player]
        with patch("server.rules.class_abilities.send_message") as mock_send:
            handle_class_feature_request({"feature": "rage"}, fp_player, gs)
        self.assertFalse(getattr(fp_player, "is_raging", False))
        self.assertTrue(mock_send.called)
        self.assertEqual(mock_send.call_args[0][1].get("type"), "ERROR_REPLY")

        # Explicit alternative Rage feature IS preserved
        alt = normalize_character_dict(
            {
                "name": "AltRageHero",
                "char_class": "Guerriero",
                "level": 3,
                "custom_resources": [{"name": "Ira Barbarica", "current": 1, "max": 2, "reset_on": "long"}],
                "class_resources": {"rage_max": 2, "rage_current": 1},
            }
        )
        self.assertEqual(alt["class_resources"]["rage_max"], 2)
        self.assertEqual(alt["class_resources"]["rage_current"], 1)

        alt_ch = Character.from_dict(alt)
        alt_ch.long_rest()
        self.assertEqual(alt_ch.class_resources["rage_max"], 2)
        self.assertEqual(alt_ch.class_resources["rage_current"], 2)

    def test_aud004_barbarian_tiers_multiclass_and_lifecycle(self):
        expected_tiers = {1: 2, 3: 3, 6: 4, 12: 5, 17: 6, 20: 99}
        for lvl, exp_max in expected_tiers.items():
            b = Character(name=f"Barb{lvl}", char_class="Barbaro", level=lvl)
            b.long_rest()
            self.assertEqual(b.class_resources["rage_max"], exp_max, f"Lv.{lvl}")
            self.assertEqual(b.class_resources["rage_current"], exp_max, f"Lv.{lvl}")

        # Multiclass uses Barbarian class level, not total level
        mc_bf = Character.from_dict(
            {"name": "Barb2Ftr5", "char_class": "Barbaro 2 / Guerriero 5", "classes": {"Barbaro": 2, "Guerriero": 5}, "level": 7}
        )
        mc_bf.long_rest()
        self.assertEqual((mc_bf.class_resources["rage_max"], mc_bf.class_resources["rage_current"]), (2, 2))

        mc_bc = Character.from_dict(
            {"name": "Barb3Clr5", "char_class": "Barbaro 3 / Chierico 5", "classes": {"Barbaro": 3, "Chierico": 5}, "level": 8}
        )
        mc_bc.long_rest()
        self.assertEqual((mc_bc.class_resources["rage_max"], mc_bc.class_resources["rage_current"]), (3, 3))

        # Fighter 5 multiclassing into Barbarian 1 gains 2/2 Rage
        ftr = Character(name="FtrIntoBarb", char_class="Guerriero", level=5)
        ftr.attributes["FOR"] = 15
        self.assertEqual(ftr.class_resources["rage_max"], 0)
        ok_mc, msg_mc = ftr.add_class_level("Barbaro", 1)
        self.assertTrue(ok_mc, msg_mc)
        self.assertEqual((ftr.class_resources["rage_max"], ftr.class_resources["rage_current"]), (2, 2))

        # Full save/reload, short rest, tier upgrade delta preservation, and long rest lifecycle
        barb6 = Character(name="BarbLifecycle", char_class="Barbaro", level=6)
        barb6.long_rest()
        self.assertEqual((barb6.class_resources["rage_max"], barb6.class_resources["rage_current"]), (4, 4))
        barb6.class_resources["rage_current"] = 2
        mgr = CharacterManager()
        mgr.add_character(barb6)
        rel = CharacterManager().get_character_by_id(barb6.id)
        self.assertEqual((rel.class_resources["rage_max"], rel.class_resources["rage_current"]), (4, 2))
        rel.short_rest(0)
        self.assertEqual((rel.class_resources["rage_max"], rel.class_resources["rage_current"]), (4, 2))

        # Tier upgrade from Lv.5 (2/3, 1 spent) -> Lv.6 (3/4, preserves 1 spent + adds +1 delta)
        upgraded = normalize_character_dict(
            {
                "name": "BarbUpgrade",
                "char_class": "Barbaro",
                "classes": {"Barbaro": 6},
                "level": 6,
                "class_resources": {"rage_max": 3, "rage_current": 2},
            }
        )
        self.assertEqual((upgraded["class_resources"]["rage_max"], upgraded["class_resources"]["rage_current"]), (4, 3))

        rel.long_rest()
        self.assertEqual((rel.class_resources["rage_max"], rel.class_resources["rage_current"]), (4, 4))
        mgr.update_character(rel)
        rel2 = CharacterManager().get_character_by_id(barb6.id)
        self.assertEqual((rel2.class_resources["rage_max"], rel2.class_resources["rage_current"]), (4, 4))

        # ClientGUI._get_class_feature_counts() never fabricates rage_cur=2 for non-Barbarians
        dummy_gui = SimpleNamespace(active_character=Character(name="WizHUD", char_class="Mago", level=5))
        counts = ClientGUI._get_class_feature_counts(dummy_gui)
        self.assertEqual((counts["rage_max"], counts["rage_cur"]), (0, 0))

    def test_aud005_arcane_and_natural_recovery_restrictions_and_multiclass(self):
        from common.classes_data import CLASSES
        from server.rules.class_abilities import handle_class_feature_request

        # Cleric Lv.5 denied both
        cleric = Character(name="ClrDeny", char_class="Chierico", level=5)
        cleric.spell_slots["1"] = {"max": 4, "current": 1}
        self.assertFalse(cleric.arcane_recovery({1: 1})[0])
        self.assertFalse(cleric.natural_recovery({1: 1})[0])
        self.assertEqual(cleric.spell_slots["1"]["current"], 1)

        # Wizard Lv.1: budget ceil(1/2) = 1
        wiz1 = Character(name="Wiz1", char_class="Mago", level=1)
        wiz1.spell_slots["1"] = {"max": 2, "current": 0}
        self.assertFalse(wiz1.natural_recovery({1: 1})[0])
        self.assertFalse(wiz1.arcane_recovery({1: 2})[0])
        self.assertTrue(wiz1.arcane_recovery({1: 1})[0])
        self.assertEqual(wiz1.spell_slots["1"]["current"], 1)
        self.assertTrue(wiz1.arcane_recovery_used)
        # Repeat denied
        self.assertFalse(wiz1.arcane_recovery({1: 1})[0])

        # Wizard Lv.5: budget ceil(5/2) = 3; no 6th level; cannot exceed missing
        wiz5 = Character(name="Wiz5", char_class="Mago", level=5)
        wiz5.spell_slots["1"] = {"max": 4, "current": 3}
        wiz5.spell_slots["2"] = {"max": 3, "current": 1}
        wiz5.spell_slots["3"] = {"max": 2, "current": 0}
        wiz5.spell_slots["6"] = {"max": 1, "current": 0}
        self.assertFalse(wiz5.arcane_recovery({3: 1, 1: 1})[0])
        self.assertFalse(wiz5.arcane_recovery({6: 1})[0])
        self.assertFalse(wiz5.arcane_recovery({1: 2})[0])  # only 1 missing at Lv.1
        self.assertTrue(wiz5.arcane_recovery({2: 1, 1: 1})[0])
        self.assertEqual(wiz5.spell_slots["1"]["current"], 4)
        self.assertEqual(wiz5.spell_slots["2"]["current"], 2)

        # Wizard 2 / Cleric 5: budget ceil(2/2) = 1
        mc_wc = Character.from_dict(
            {
                "name": "Wiz2Clr5",
                "char_class": "Mago 2 / Chierico 5",
                "classes": {"Mago": 2, "Chierico": 5},
                "level": 7,
                "spell_slots": {"1": {"max": 4, "current": 1}, "2": {"max": 3, "current": 1}},
            }
        )
        self.assertFalse(mc_wc.arcane_recovery({2: 1})[0])
        self.assertTrue(mc_wc.arcane_recovery({1: 1})[0])
        self.assertEqual(mc_wc.spell_slots["1"]["current"], 2)

        # Land Druid Lv.1 fails (< 2); Lv.2 budget = 1; Lv.5 budget = 3; arcane_recovery fails
        land1 = Character(name="Land1", char_class="Druido", level=1)
        land1.subclass = "Circolo della Terra"
        land1.spell_slots["1"] = {"max": 2, "current": 0}
        self.assertFalse(land1.natural_recovery({1: 1})[0])
        self.assertFalse(land1.arcane_recovery({1: 1})[0])

        land2 = Character(name="Land2", char_class="Druido", level=2)
        land2.subclass = "Circolo della Terra"
        land2.spell_slots["1"] = {"max": 3, "current": 1}
        self.assertFalse(land2.natural_recovery({1: 2})[0])
        self.assertTrue(land2.natural_recovery({1: 1})[0])
        self.assertEqual(land2.spell_slots["1"]["current"], 2)
        self.assertTrue(land2.natural_recovery_used)
        self.assertFalse(land2.natural_recovery({1: 1})[0])

        land5 = Character(name="Land5", char_class="Druido", level=5)
        land5.subclass = "Circolo della Terra"
        land5.spell_slots["1"] = {"max": 4, "current": 2}
        land5.spell_slots["2"] = {"max": 3, "current": 1}
        self.assertFalse(land5.arcane_recovery({1: 1})[0])
        self.assertTrue(land5.natural_recovery({2: 1, 1: 1})[0])
        self.assertEqual((land5.spell_slots["1"]["current"], land5.spell_slots["2"]["current"]), (3, 2))

        # Moon Druid Lv.4 with full CLASSES["Druido"]["desc"] catalog preview denied locally AND on server
        moon = Character(name="Moon4", char_class="Druido", level=4)
        moon.subclass = "Circolo della Luna"
        moon.features = f"Tratti classe:\n{CLASSES['Druido']['desc']}"
        moon.spell_slots["1"] = {"max": 4, "current": 0}
        self.assertFalse(moon.natural_recovery({1: 1})[0])
        self.assertFalse(moon.arcane_recovery({1: 1})[0])

        gs = GameState(queue.Queue())
        moon_p = Player("Moon4", MagicMock(), ("127.0.0.1", 5000))
        moon_p.full_sheet = moon.to_dict()
        gs.players = [moon_p]
        with patch("server.rules.class_abilities.send_message") as mock_send:
            handle_class_feature_request({"feature": "natural_recovery"}, moon_p, gs)
        self.assertEqual(moon_p.full_sheet["spell_slots"]["1"]["current"], 0)
        self.assertTrue(mock_send.called)
        self.assertEqual(mock_send.call_args[0][1].get("type"), "ERROR_REPLY")

        # Land Druid 3 / Cleric 4: budget ceil(3/2) = 2
        mc_lc = Character.from_dict(
            {
                "name": "Land3Clr4",
                "char_class": "Druido 3 / Chierico 4",
                "classes": {"Druido": 3, "Chierico": 4},
                "subclass": "Circolo della Terra",
                "level": 7,
                "spell_slots": {"1": {"max": 4, "current": 2}, "2": {"max": 3, "current": 1}, "3": {"max": 3, "current": 1}},
            }
        )
        self.assertFalse(mc_lc.natural_recovery({3: 1})[0])
        self.assertTrue(mc_lc.natural_recovery({2: 1})[0])
        self.assertEqual(mc_lc.spell_slots["2"]["current"], 2)

    def test_aud005_pact_magic_isolation_flexible_slots_and_persistence(self):
        # Warlock Lv.5 denied both
        war = Character(name="War5", char_class="Warlock", level=5)
        war.pact_slots = {"max": 2, "current": 0, "level": 3}
        self.assertFalse(war.arcane_recovery({1: 1})[0])
        self.assertFalse(war.natural_recovery({1: 1})[0])
        self.assertEqual(war.pact_slots["current"], 0)

        # Wizard 2 / Warlock 3: recovers standard slot only, never Pact Magic; preserves flexible_casting_slots
        mc_ww = Character.from_dict(
            {
                "name": "Wiz2War3",
                "char_class": "Mago 2 / Warlock 3",
                "classes": {"Mago": 2, "Warlock": 3},
                "level": 5,
                "spell_slots": {"1": {"max": 3, "current": 1}, "2": {"max": 0, "current": 1}},
                "flexible_casting_slots": {"2": 1},
                "pact_slots": {"max": 2, "current": 0, "level": 2},
            }
        )
        self.assertFalse(mc_ww.arcane_recovery({2: 1})[0])
        self.assertTrue(mc_ww.arcane_recovery({1: 1})[0])
        self.assertEqual(mc_ww.spell_slots["1"]["current"], 2)
        self.assertEqual(mc_ww.spell_slots["2"]["current"], 1)  # temp flex slot preserved
        self.assertEqual(mc_ww.pact_slots["current"], 0)  # pact slot untouched

        # Save/reload preserves arcane_recovery_used & natural_recovery_used; long_rest resets both
        land = Character(name="LandPersist", char_class="Druido", level=4)
        land.subclass = "Circolo della Terra"
        land.spell_slots["1"] = {"max": 4, "current": 1}
        self.assertTrue(land.natural_recovery({1: 1})[0])
        mgr = CharacterManager()
        mgr.add_character(mc_ww)
        mgr.add_character(land)

        rel_ww = CharacterManager().get_character_by_id(mc_ww.id)
        rel_land = CharacterManager().get_character_by_id(land.id)
        self.assertTrue(rel_ww.arcane_recovery_used)
        self.assertTrue(rel_land.natural_recovery_used)
        self.assertFalse(rel_ww.arcane_recovery({1: 1})[0])
        self.assertFalse(rel_land.natural_recovery({1: 1})[0])

        # Server handle_update_full_sheet_request preserves used flags across reconnect / same-level sync
        gs = GameState(queue.Queue())
        p_srv = Player("Wiz2War3", MagicMock(), ("127.0.0.1", 5000))
        p_srv.full_sheet = rel_ww.to_dict()
        p_srv.full_sheet["arcane_recovery_used"] = True
        p_srv.full_sheet["natural_recovery_used"] = True
        gs.players = [p_srv]
        stale_sheet = rel_ww.to_dict()
        stale_sheet["arcane_recovery_used"] = False
        stale_sheet["natural_recovery_used"] = False
        handle_update_full_sheet_request({"sheet": stale_sheet}, p_srv, gs)
        self.assertTrue(p_srv.full_sheet.get("arcane_recovery_used"))
        self.assertTrue(p_srv.full_sheet.get("natural_recovery_used"))

        # Long rest resets both flags
        rel_ww.long_rest()
        rel_land.long_rest()
        self.assertFalse(rel_ww.arcane_recovery_used)
        self.assertFalse(rel_land.natural_recovery_used)


class TestTask046MultiplayerIdentityAndAcSyncRegressions(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic unit, protocol, and real loopback TCP multiplayer E2E regression tests for TASK-046:
    - AUD-006a: Connected session identity stability, ownership enforcement, and DM delegation.
    - AUD-006b: Authoritative DM AC synchronization across GAME_STATE, PLAYER_STATS_UPDATE,
      CharacterSheetFrame, stale client saves, malformed payloads, and reconnect.
    """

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

    def test_aud006a_character_selection_offline_connected_ownership_and_dm_delegation(self):
        mgr = CharacterManager()
        aragorn = Character(name="Aragorn", race="Umano", char_class="Guerriero", level=3)
        elara = Character(name="Elara", race="Elfo", char_class="Mago", level=3)
        mgr.add_character(aragorn)
        mgr.add_character(elara)

        root = tk.Tk()
        root.withdraw()
        top = tk.Toplevel(root)
        top.withdraw()
        cli = None
        try:
            with patch("client.client.VoiceClient", return_value=MagicMock()), patch.object(
                ClientGUI, "process_queue", return_value=None
            ):
                cli = ClientGUI(top, initial_character=aragorn)
                sent_msgs = []
                cli.network = SimpleNamespace(
                    connect=MagicMock(),
                    disconnect=MagicMock(),
                    send=lambda m: sent_msgs.append(m),
                )

                # 1. Offline switching works normally
                self.assertTrue(cli.set_active_character_from_manager(elara))
                self.assertEqual(cli.name, "Elara")
                self.assertIs(cli.active_character, elara)
                cli.active_character_var.set("Aragorn")
                cli.on_active_character_changed()
                self.assertEqual(cli.name, "Aragorn")
                self.assertEqual(cli.active_character.name, "Aragorn")

                # 2. Immediately after connection (before first GAME_STATE): identity locked
                cli.perform_connect("127.0.0.1:5000", aragorn, async_connect=False)
                self.assertTrue(cli.is_connected)
                self.assertEqual(cli.session_player_name, "Aragorn")
                self.assertEqual(tuple(cli.active_character_combo["values"]), ("Aragorn",))

                sent_msgs.clear()
                with patch.object(cli, "show_toast") as mock_toast, patch.object(cli, "log_to_chat") as mock_log:
                    res_sw = cli.set_active_character_from_manager(elara)
                self.assertFalse(res_sw)
                self.assertEqual(cli.name, "Aragorn")
                self.assertEqual(cli.session_player_name, "Aragorn")
                self.assertEqual(cli.active_character.name, "Aragorn")
                self.assertEqual(cli.active_character_var.get(), "Aragorn")
                self.assertEqual(sent_msgs, [])
                self.assertTrue(mock_toast.called or mock_log.called)

                # Combo switch to another player's character is rejected with ownership feedback
                cli.players_data = {
                    "Aragorn": {"name": "Aragorn", "position": [0, 0], "hp": 25, "max_hp": 25, "ac": 16, "is_party_member": True},
                    "Elara": {"name": "Elara", "position": [1, 0], "hp": 18, "max_hp": 18, "ac": 12, "is_party_member": True, "owner": None},
                }
                cli.active_character_var.set("Elara")
                with patch.object(cli, "show_toast") as mock_toast2, patch.object(cli, "log_to_chat") as mock_log2:
                    cli.on_active_character_changed()
                self.assertEqual(cli.name, "Aragorn")
                self.assertEqual(cli.active_character.name, "Aragorn")
                self.assertEqual(cli.active_character_var.get(), "Aragorn")
                self.assertTrue(mock_toast2.called or mock_log2.called)

                # Server rejects spoofed non-DM UPDATE_FULL_SHEET with mismatched name
                gs = GameState(queue.Queue())
                p_a = Player("Aragorn", ("127.0.0.1", 5001), MagicMock())
                p_a.role = "Player"
                p_a.full_sheet = aragorn.to_dict()
                p_b = Player("Elara", ("127.0.0.1", 5002), MagicMock())
                p_b.role = "Player"
                p_b.full_sheet = elara.to_dict()
                gs.players = [p_a, p_b]
                with patch("server.rules.character.send_message") as mock_srv_send, patch("server.rules.character.broadcast"):
                    handle_update_full_sheet_request({"character": elara.to_dict()}, p_a, gs)
                self.assertTrue(mock_srv_send.called)
                self.assertEqual(mock_srv_send.call_args[0][1].get("type"), "ERROR_REPLY")
                self.assertEqual(p_a.full_sheet["name"], "Aragorn")
                self.assertEqual(p_b.full_sheet["name"], "Elara")

                # 3. DM delegates ownership of secondary entity "Boromir" to "Aragorn"
                delegated_state = {
                    "combat_active": False,
                    "players": [
                        {"name": "Aragorn", "position": [0, 0], "hp": 25, "max_hp": 25, "ac": 16, "is_party_member": True},
                        {"name": "Boromir", "position": [2, 0], "hp": 30, "max_hp": 30, "ac": 17, "is_party_member": True, "owner": "Aragorn"},
                        {"name": "Elara", "position": [1, 0], "hp": 18, "max_hp": 18, "ac": 12, "is_party_member": True, "owner": None},
                    ],
                    "map": None,
                }
                cli.handle_game_state(delegated_state)
                self.assertEqual(list(cli.active_character_combo["values"]), ["Aragorn", "Boromir"])
                cli.active_character_var.set("Boromir")
                cli.on_active_character_changed()
                self.assertEqual(cli.name, "Aragorn")
                self.assertEqual(cli.session_player_name, "Aragorn")
                self.assertEqual(cli.controlled_entity_name, "Boromir")
                self.assertEqual(cli.map_canvas.player_name, "Boromir")
                self.assertEqual(cli.active_character.name, "Aragorn")
                # Must not pollute CharacterManager with phantom "Boromir"
                self.assertIsNone(CharacterManager().get_character_by_name("Boromir"))

                # Subsequent GAME_STATE preserves both owned entities
                cli.handle_game_state(delegated_state)
                self.assertEqual(list(cli.active_character_combo["values"]), ["Aragorn", "Boromir"])

                # Revoking ownership snaps focus back to "Aragorn"
                revoked_state = {
                    "combat_active": False,
                    "players": [
                        {"name": "Aragorn", "position": [0, 0], "hp": 25, "max_hp": 25, "ac": 16, "is_party_member": True},
                        {"name": "Boromir", "position": [2, 0], "hp": 30, "max_hp": 30, "ac": 17, "is_party_member": True, "owner": None},
                    ],
                    "map": None,
                }
                cli.handle_game_state(revoked_state)
                self.assertEqual(list(cli.active_character_combo["values"]), ["Aragorn"])
                self.assertEqual(cli.active_character_var.get(), "Aragorn")
                self.assertEqual(cli.name, "Aragorn")

                # 4. Disconnect restores offline switching; reconnect re-locks
                cli.disconnect()
                cli.handle_disconnection(silent=True)
                self.assertFalse(cli.is_connected)
                self.assertIsNone(cli.session_player_name)
                self.assertTrue(cli.set_active_character_from_manager(elara))
                self.assertEqual(cli.name, "Elara")
                cli.reconnect_to_server()
                self.assertTrue(cli.is_connected)
                self.assertEqual(cli.session_player_name, "Elara")
                self.assertFalse(cli.set_active_character_from_manager(aragorn))
                self.assertEqual(cli.name, "Elara")
        finally:
            if cli is not None:
                self._close_client_gui(cli, top)
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_aud006b_authoritative_ac_sync_sheet_preservation_and_malformed_guards(self):
        hero = Character(name="TankDM", race="Umano", char_class="Guerriero", level=4)
        hero.attributes.update({"FOR": 16, "DES": 12, "COS": 14, "INT": 10, "SAG": 10, "CAR": 10})
        hero.subrace = ""
        hero.origin_place = "Neverwinter"
        hero.initiative = 1
        hero.ac = 16
        hero.alignment = "LB"
        hero.notes = "Appunti originali"
        hero.inventory_grid[0] = {
            "name": "Cotta di Maglia",
            "type": "Armatura",
            "category": "heavy",
            "ac_base": 16,
            "container": "equipped",
        }
        mgr = CharacterManager()
        mgr.add_character(hero)

        root = tk.Tk()
        root.withdraw()
        top = tk.Toplevel(root)
        top.withdraw()
        cli = None
        try:
            with patch("client.client.VoiceClient", return_value=MagicMock()), patch.object(
                ClientGUI, "process_queue", return_value=None
            ):
                cli = ClientGUI(top, initial_character=hero)
                cli.is_connected = True
                cli.session_player_name = "TankDM"
                cli.session_character_id = hero.id
                cli.network = SimpleNamespace(connect=MagicMock(), disconnect=MagicMock(), send=MagicMock())

                cli.show_stats_overlay()
                sheet = cli.stats_sheet_frame
                sheet.is_connected = True
                # Local unsaved edits must not be overwritten by AC sync
                sheet.alignment_var.set("CB")
                if "notes" in sheet.text_widgets:
                    sheet.text_widgets["notes"].config(state=tk.NORMAL)
                    sheet.text_widgets["notes"].delete("1.0", tk.END)
                    sheet.text_widgets["notes"].insert("1.0", "Bozza locale non salvata")

                # Repeated DM AC overrides (16 -> 19 -> 14)
                for new_ac in (19, 14):
                    cli.handle_game_state(
                        {
                            "combat_active": False,
                            "players": [
                                {
                                    "name": "TankDM",
                                    "position": [0, 0],
                                    "hp": 36,
                                    "max_hp": 36,
                                    "ac": new_ac,
                                    "initiative": 17,
                                    "is_party_member": True,
                                    "full_sheet": {
                                        "ac": new_ac,
                                        "armor_class": new_ac,
                                        "origin_place": "Neverwinter",
                                    },
                                }
                            ],
                            "map": None,
                        }
                    )
                    self.assertEqual(hero.ac, new_ac)
                    self.assertIn(str(new_ac), str(cli.hero_ac_badge.cget("text")))
                    self.assertEqual(int(sheet.ac_var.get()), new_ac)
                    if hasattr(sheet, "vs_ac_lbl"):
                        self.assertIn(str(new_ac), str(sheet.vs_ac_lbl.cget("text")))
                    self.assertEqual(hero.initiative, 1)
                    self.assertEqual(hero.origin_place, "Neverwinter")
                    self.assertEqual(sheet.alignment_var.get(), "CB")
                    if "notes" in sheet.text_widgets:
                        self.assertEqual(sheet.text_widgets["notes"].get("1.0", tk.END).strip(), "Bozza locale non salvata")

                # Opening a fresh connected CharacterSheetFrame must keep DM AC override (14)
                top2 = tk.Toplevel(root)
                top2.withdraw()
                try:
                    fresh_sheet = CharacterSheetFrame(top2, hero, mgr, is_connected=True)
                    self.assertEqual(hero.ac, 14)
                    self.assertEqual(int(fresh_sheet.ac_var.get()), 14)
                finally:
                    top2.destroy()

                # Malformed AC payloads in GAME_STATE and PLAYER_STATS_UPDATE are ignored
                for bad_ac in (None, "", "abc", True, False, 0, -5, 999, float("nan")):
                    cli.handle_game_state(
                        {
                            "combat_active": False,
                            "players": [
                                {
                                    "name": "TankDM",
                                    "hp": 36,
                                    "max_hp": 36,
                                    "ac": bad_ac,
                                    "is_party_member": True,
                                    "full_sheet": {"ac": bad_ac},
                                }
                            ],
                            "map": None,
                        }
                    )
                    self.assertEqual(hero.ac, 14, f"Bad GAME_STATE ac={bad_ac!r}")

                    cli.handle_player_stats_update(
                        {"name": "TankDM", "hp": 36, "max_hp": 36, "initiative": 1, "conditions": [], "ac": bad_ac}
                    )
                    self.assertEqual(hero.ac, 14, f"Bad PLAYER_STATS_UPDATE ac={bad_ac!r}")

                # Valid targeted PLAYER_STATS_UPDATE with ac updates active_character and sheet
                cli.handle_player_stats_update(
                    {"name": "TankDM", "hp": 36, "max_hp": 36, "initiative": 1, "conditions": [], "ac": 21}
                )
                self.assertEqual(hero.ac, 21)
                self.assertEqual(int(sheet.ac_var.get()), 21)

                # Server authority: stale client UPDATE_FULL_SHEET must not clobber DM AC override (up or down)
                gs = GameState(queue.Queue())
                p_tank = Player("TankDM", ("127.0.0.1", 5000), MagicMock())
                p_tank.role = "Player"
                p_tank.ac = 19
                p_tank.full_sheet = hero.to_dict()
                p_tank.full_sheet["ac"] = 19
                p_tank.full_sheet["armor_class"] = 19
                gs.players = [p_tank]
                stale = hero.to_dict()
                stale["ac"] = 16
                with patch("server.rules.character.broadcast"), patch("server.rules.character.send_message"):
                    handle_update_full_sheet_request({"character": stale}, p_tank, gs)
                self.assertEqual(p_tank.ac, 19)
                self.assertEqual(p_tank.full_sheet["ac"], 19)

                # DM lowers AC to 13 -> stale client sending 16 must stay 13
                p_tank.ac = 13
                p_tank.full_sheet["ac"] = 13
                with patch("server.rules.character.broadcast"), patch("server.rules.character.send_message"):
                    handle_update_full_sheet_request({"character": stale}, p_tank, gs)
                self.assertEqual(p_tank.ac, 13)
                self.assertEqual(p_tank.full_sheet["ac"], 13)

                # Legitimate equipment change (unequipping Chain Mail) recalculates AC -> 11 (10 + DES +1)
                unequipped = hero.to_dict()
                unequipped["inventory_grid"][0]["container"] = "backpack"
                with patch("server.rules.character.broadcast"), patch("server.rules.character.send_message"):
                    handle_update_full_sheet_request({"character": unequipped}, p_tank, gs)
                self.assertEqual(p_tank.ac, 11)
        finally:
            if cli is not None:
                self._close_client_gui(cli, top)
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_task044_task045_fields_consistency_across_stale_sync_reconnect_and_dm(self):
        from server.dm_campaign_session_mixin import DMCampaignSessionMixin

        hero = Character(name="FlexBarb", race="Nano", char_class="Barbaro 3 / Stregone 3", level=6)
        hero.classes = {"Barbaro": 3, "Stregone": 3}
        hero.subrace = "Nano delle Colline"
        hero.origin_place = "Adbar"
        hero.spell_slots["1"] = {"max": 4, "current": 5}
        hero.flexible_casting_slots = {"1": 1}
        hero.sorcery_points_max = 3
        hero.sorcery_points_current = 1
        hero.class_resources = {"second_wind": False, "action_surge": False, "rage_max": 3, "rage_current": 2}
        hero.arcane_recovery_used = True
        hero.natural_recovery_used = True
        hero.ac = 18
        mgr = CharacterManager()
        mgr.add_character(hero)

        gs = GameState(queue.Queue())
        p_srv = Player("FlexBarb", ("127.0.0.1", 5000), MagicMock())
        p_srv.role = "Player"
        p_srv.is_party_member = True
        p_srv.ac = 18
        p_srv.full_sheet = hero.to_dict()
        gs.players = [p_srv]

        stale = hero.to_dict()
        stale.update(
            {
                "subrace": "",
                "origin_place": "",
                "ac": 12,
                "sorcery_points_current": 3,
                "flexible_casting_slots": {},
                "arcane_recovery_used": False,
                "natural_recovery_used": False,
            }
        )
        stale["spell_slots"]["1"] = {"max": 4, "current": 4}
        stale["class_resources"]["rage_current"] = 3

        with patch("server.rules.character.broadcast"), patch("server.rules.character.send_message"):
            handle_update_full_sheet_request({"character": stale}, p_srv, gs)

        self.assertEqual(p_srv.ac, 18)
        self.assertEqual(p_srv.full_sheet["subrace"], "Nano delle Colline")
        self.assertEqual(p_srv.full_sheet["origin_place"], "Adbar")
        self.assertEqual(p_srv.full_sheet["sorcery_points_current"], 1)
        self.assertEqual(p_srv.full_sheet["flexible_casting_slots"], {"1": 1})
        self.assertEqual(p_srv.full_sheet["spell_slots"]["1"]["current"], 5)
        self.assertEqual(p_srv.full_sheet["class_resources"]["rage_max"], 3)
        self.assertEqual(p_srv.full_sheet["class_resources"]["rage_current"], 2)
        self.assertTrue(p_srv.full_sheet["arcane_recovery_used"])
        self.assertTrue(p_srv.full_sheet["natural_recovery_used"])

        # Reconnect grace window preserves everything as well
        p_srv._preserve_server_state_on_join = True
        p_srv._preserve_stats_on_join = True
        p_srv._preserve_join_until = time.monotonic() + 5.0
        with patch("server.rules.character.broadcast"), patch("server.rules.character.send_message"):
            handle_update_full_sheet_request({"character": stale}, p_srv, gs)
        self.assertEqual(p_srv.ac, 18)
        self.assertEqual(p_srv.full_sheet["sorcery_points_current"], 1)
        self.assertEqual(p_srv.full_sheet["flexible_casting_slots"], {"1": 1})
        self.assertTrue(p_srv.full_sheet["arcane_recovery_used"])
        self.assertTrue(p_srv.full_sheet["natural_recovery_used"])

        # DM local party sync + reload preserves all fields and AC
        dummy_dm = SimpleNamespace(server=SimpleNamespace(game_state=gs))
        self.assertEqual(DMCampaignSessionMixin.sync_local_party_characters_to_manager(dummy_dm), 1)
        reloaded = CharacterManager().get_character_by_id(hero.id)
        self.assertEqual(reloaded.ac, 18)
        self.assertEqual(reloaded.subrace, "Nano delle Colline")
        self.assertEqual(reloaded.origin_place, "Adbar")
        self.assertEqual(reloaded.flexible_casting_slots, {"1": 1})
        self.assertEqual(reloaded.sorcery_points_current, 1)
        self.assertEqual(reloaded.class_resources["rage_max"], 3)
        self.assertEqual(reloaded.class_resources["rage_current"], 2)
        self.assertTrue(reloaded.arcane_recovery_used)
        self.assertTrue(reloaded.natural_recovery_used)

    def test_multiplayer_e2e_two_clients_dm_ac_switch_block_and_reconnect(self):
        import threading
        from common.protocol import make_game_state
        from server.dm_dialogs import DMPlayerSheetViewer
        from server.network import Server, broadcast

        char_a = Character(name="ThorinE2E", race="Nano", char_class="Guerriero 2 / Stregone 2", level=4)
        char_a.classes = {"Guerriero": 2, "Stregone": 2}
        char_a.subrace = "Nano delle Colline"
        char_a.origin_place = "Citadel Adbar"
        char_a.hp_max = 36
        char_a.hp_current = 30
        char_a.attributes.update({"FOR": 16, "DES": 12, "COS": 14, "INT": 10, "SAG": 12, "CAR": 14})
        char_a.inventory_grid[0] = {
            "name": "Cotta di Maglia",
            "type": "Armatura",
            "category": "heavy",
            "ac_base": 16,
            "container": "equipped",
        }
        char_a.ac = 16
        char_a.spell_slots["1"] = {"max": 3, "current": 4}
        char_a.flexible_casting_slots = {"1": 1}
        char_a.sorcery_points_max = 2
        char_a.sorcery_points_current = 0
        char_a.arcane_recovery_used = True
        char_a.natural_recovery_used = False

        char_b = Character(name="LyraE2E", race="Elfo", char_class="Mago", level=4)
        char_b.subrace = "Alto Elfo"
        char_b.hp_max = 22
        char_b.hp_current = 22
        char_b.attributes.update({"FOR": 8, "DES": 14, "COS": 12, "INT": 16, "SAG": 12, "CAR": 10})
        char_b.ac = 12

        mgr = CharacterManager()
        mgr.add_character(char_a)
        mgr.add_character(char_b)

        server_q = queue.Queue()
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
                srv = Server("127.0.0.1", 0, server_q, session_password="E2EPin")
                srv_thread = threading.Thread(target=srv.start, daemon=True)
                srv_thread.start()
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and (not srv.running or srv.server_socket is None):
                    time.sleep(0.02)
                self.assertTrue(srv.running and srv.server_socket is not None)
                port = srv.server_socket.getsockname()[1]

                with patch.object(ClientGUI, "process_queue", return_value=None):
                    cli_a = ClientGUI(top_a, initial_character=char_a, session_password="E2EPin")
                    cli_b = ClientGUI(top_b, initial_character=char_b, session_password="E2EPin")

                # 1-2. Player A and Player B connect with distinct identities
                cli_a.perform_connect(f"127.0.0.1:{port}", char_a, password="E2EPin", async_connect=False)
                cli_b.perform_connect(f"127.0.0.1:{port}", char_b, password="E2EPin", async_connect=False)
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline:
                    self._pump_clients([cli_a, cli_b], 0.03)
                    srv_a = srv.game_state.find_player("ThorinE2E")
                    srv_b = srv.game_state.find_player("LyraE2E")
                    if srv_a and srv_b and srv_a.full_sheet and srv_b.full_sheet:
                        break
                self.assertIsNotNone(srv_a)
                self.assertIsNotNone(srv_b)
                self.assertEqual(srv_a.ac, 16)
                self.assertEqual(srv_b.ac, 12)

                # Open Character Sheet on Client A to verify live widget updates
                cli_a.show_stats_overlay()
                sheet_a = cli_a.stats_sheet_frame
                sheet_a.is_connected = True

                # 3. DM changes Character A's AC from 16 -> 20
                dummy_viewer = SimpleNamespace(
                    sheet=srv_a.full_sheet,
                    game_state=srv.game_state,
                    player_name="ThorinE2E",
                    _refresh_tabletop_labels=lambda: None,
                    on_change_callback=lambda _msg=None: broadcast(
                        srv.game_state, make_game_state(srv.game_state.get_state_dict(is_dm=False))
                    ),
                )
                dummy_viewer._commit_tabletop_change = lambda log_msg=None: DMPlayerSheetViewer._commit_tabletop_change(
                    dummy_viewer, log_msg
                )
                DMPlayerSheetViewer._apply_ac(dummy_viewer, 20)

                # 4-5. Player A receives AC 20; Player B remains AC 12
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and cli_a.active_character.ac != 20:
                    self._pump_clients([cli_a, cli_b], 0.03)
                self.assertEqual(srv_a.ac, 20)
                self.assertEqual(cli_a.active_character.ac, 20)
                self.assertEqual(int(sheet_a.ac_var.get()), 20)
                self.assertEqual(cli_b.active_character.ac, 12)

                # 6-7. Player A attempts to switch locally to Character B -> blocked
                char_b_copy = Character.from_dict(char_b.to_dict())
                with patch.object(cli_a, "show_toast") as mock_toast:
                    sw_ok = cli_a.set_active_character_from_manager(char_b_copy)
                self.assertFalse(sw_ok)
                self.assertTrue(mock_toast.called)
                self.assertEqual(cli_a.name, "ThorinE2E")
                self.assertEqual(cli_a.session_player_name, "ThorinE2E")
                self.assertEqual(cli_a.active_character.name, "ThorinE2E")
                cli_a.active_character_var.set("LyraE2E")
                cli_a.on_active_character_changed()
                self.assertEqual(cli_a.name, "ThorinE2E")
                self.assertEqual(cli_a.active_character_var.get(), "ThorinE2E")
                self.assertEqual(srv_b.ac, 12)
                self.assertEqual(srv_b.full_sheet["name"], "LyraE2E")

                # 8-9. Player A disconnects and reconnects
                cli_a.disconnect()
                cli_a.handle_disconnection(silent=True)
                self.assertFalse(cli_a.is_connected)
                cli_a.perform_connect(f"127.0.0.1:{port}", char_a, password="E2EPin", async_connect=False)
                self._pump_clients([cli_a, cli_b], 0.25)

                # 10-12. Identity, AC 20, and TASK-044/TASK-045 resources remain consistent
                self.assertEqual(cli_a.name, "ThorinE2E")
                self.assertEqual(cli_a.session_player_name, "ThorinE2E")
                self.assertEqual(srv_a.ac, 20)
                self.assertEqual(cli_a.active_character.ac, 20)
                self.assertEqual(srv_a.full_sheet["subrace"], "Nano delle Colline")
                self.assertEqual(srv_a.full_sheet["origin_place"], "Citadel Adbar")
                self.assertEqual(srv_a.full_sheet["flexible_casting_slots"], {"1": 1})
                self.assertEqual(srv_a.full_sheet["spell_slots"]["1"]["current"], 4)
                self.assertEqual(srv_a.full_sheet["sorcery_points_current"], 0)
                self.assertTrue(srv_a.full_sheet["arcane_recovery_used"])
                self.assertFalse(srv_a.full_sheet["natural_recovery_used"])
                self.assertEqual(cli_a.active_character.flexible_casting_slots, {"1": 1})
                self.assertEqual(cli_a.active_character.subrace, "Nano delle Colline")
                self.assertTrue(cli_a.active_character.arcane_recovery_used)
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


class TestTask047InventoryAndEquipmentConsistencyRegressions(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic regression tests for TASK-047 fixes:
    - AUD-007: Single authoritative inventory_grid with stable item_id (no duplicate starter trinket).
    - AUD-009b: Explicit empty weapons=[] preservation, legacy fallback, and inventory weapon reconciliation.
    - AUD-009a: D&D 5e 2014 Errata p. 147 Two-Handed + Versatile + Shield hand-occupancy validation at attack time.
    """

    def test_aud007_single_authoritative_trinket_hub_counts_containers_duplicates_and_legacy(self):
        from client.character_manager_ui import CharacterManagerFrame

        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.char_data.update(
                    {
                        "name": "TrinketOwner",
                        "race": "Nano",
                        "subrace": "Nano delle Colline",
                        "origin_place": "Montagne",
                        "char_class": "Chierico",
                        "attributes": {"FOR": 14, "DES": 10, "COS": 13, "INT": 8, "SAG": 15, "CAR": 10},
                        "background": "Accolito",
                        "trinket": "Una chiave d'argento",
                    }
                )
                wiz.finish_creation()
                wiz.destroy()

            ch = created[0]
            # 1. Starter trinket exists solely in inventory_grid (not duplicated in legacy inventory)
            self.assertEqual(ch.inventory, [])
            trinkets = [
                it for it in ch.inventory_grid
                if isinstance(it, dict) and it.get("type") == "Cimelio"
            ]
            self.assertEqual(len(trinkets), 1)
            trinket_id = trinkets[0].get("item_id")
            self.assertTrue(isinstance(trinket_id, str) and trinket_id.startswith("itm_"))

            # 2. All dict items in inventory_grid have unique item_ids
            grid_items = [it for it in ch.inventory_grid if isinstance(it, dict) and int(it.get("qty", 1) or 0) > 0]
            item_ids = [it.get("item_id") for it in grid_items]
            self.assertTrue(all(bool(i) for i in item_ids))
            self.assertEqual(len(item_ids), len(set(item_ids)))

            # 3. Character Hub item count matches authoritative grid count (no double counting)
            hub = CharacterManagerFrame(root, manager=mgr, on_select_callback=lambda *_: None)
            hub.render_character_details(ch)
            _pump_tk(root, 2)
            expected_items = len(grid_items)
            summary_txt = hub._detail_widgets["summary_lbl"].cget("text")
            self.assertIn(f"{expected_items}", summary_txt)
            # Re-verify after adding a legacy mirror entry manually and checking hub does not double count
            ch_legacy_dup = Character.from_dict({
                **ch.to_dict(),
                "inventory": [dict(trinkets[0])],
            })
            self.assertEqual(ch_legacy_dup.inventory, [])
            trinkets_after = [
                it for it in ch_legacy_dup.inventory_grid
                if isinstance(it, dict) and it.get("type") == "Cimelio"
            ]
            self.assertEqual(len(trinkets_after), 1)
            hub.destroy()

            # 4. Reload preserves item_id, qty, container assignment
            trinkets[0]["container"] = "bag_of_holding"
            trinkets[0]["qty"] = 1
            mgr.update_character(ch)
            reloaded = CharacterManager().get_character_by_id(ch.id)
            rel_trinket = next(it for it in reloaded.inventory_grid if isinstance(it, dict) and it.get("item_id") == trinket_id)
            self.assertEqual(rel_trinket["container"], "bag_of_holding")
            self.assertEqual(rel_trinket["qty"], 1)
            self.assertEqual(reloaded.inventory, [])

            # 5. Two legitimate separate items sharing the exact same display name are preserved (not name-deduplicated)
            reloaded.inventory_grid[18] = {"name": "Pugnale", "type": "Arma", "qty": 1, "damage_dice": "1d4", "container": "backpack"}
            reloaded.inventory_grid[19] = {"name": "Pugnale", "type": "Arma", "qty": 1, "damage_dice": "1d4", "container": "backpack"}
            reloaded.inventory_grid[20] = {"name": "Torcia", "type": "Oggetto", "qty": 5, "container": "backpack"}
            reloaded.inventory_grid[21] = {"name": "Torcia", "type": "Oggetto", "qty": 3, "container": "mount"}
            mgr2 = CharacterManager()
            mgr2.update_character(reloaded)
            reloaded2 = CharacterManager().get_character_by_id(ch.id)
            daggers = [it for it in reloaded2.inventory_grid if isinstance(it, dict) and it.get("name") == "Pugnale"]
            torches = [it for it in reloaded2.inventory_grid if isinstance(it, dict) and it.get("name") == "Torcia"]
            self.assertEqual(len(daggers), 2)
            self.assertNotEqual(daggers[0]["item_id"], daggers[1]["item_id"])
            self.assertEqual(len(torches), 2)
            self.assertEqual(sum(int(t["qty"]) for t in torches), 8)

            # 6. Legacy character loading: string inventory & list inventory with unmatched items migrate cleanly
            leg_str = Character.from_dict({
                "name": "LegacyStr",
                "char_class": "Guerriero",
                "level": 2,
                "inventory": "Corda di canapa, Lanterna schermata",
                "inventory_grid": [None] * 25,
            })
            self.assertEqual(leg_str.inventory, [])
            self.assertTrue(any(isinstance(it, dict) and "Corda di canapa" in str(it.get("desc", "")) for it in leg_str.inventory_grid))

            leg_list = Character.from_dict({
                "name": "LegacyList",
                "char_class": "Ladro",
                "level": 2,
                "inventory": [
                    {"name": "Anello d'ottone", "type": "Tesoro", "qty": 1},
                    {"name": "Anello d'ottone", "type": "Tesoro", "qty": 2},
                ],
                "inventory_grid": [None] * 25,
            })
            self.assertEqual(leg_list.inventory, [])
            rings = [it for it in leg_list.inventory_grid if isinstance(it, dict) and it.get("name") == "Anello d'ottone"]
            self.assertEqual(len(rings), 2)
            self.assertNotEqual(rings[0]["item_id"], rings[1]["item_id"])

            # 7. Historical AUD-007 trinket mirror (no item_id in either) collapses to 1
            hist_dup = normalize_character_dict({
                "name": "HistDup",
                "char_class": "Chierico",
                "level": 1,
                "trinket": "Una chiave d'argento",
                "inventory": [{"name": "Cimelio: Una chiave d'argento...", "type": "Cimelio", "desc": "Una chiave d'argento", "qty": 1}],
                "inventory_grid": [{"name": "Cimelio: Una chiave d'argento...", "type": "Cimelio", "desc": "Una chiave d'argento", "qty": 1}] + [None] * 24,
            })
            self.assertEqual(hist_dup["inventory"], [])
            hist_trinkets = [it for it in hist_dup["inventory_grid"] if isinstance(it, dict) and it.get("type") == "Cimelio"]
            self.assertEqual(len(hist_trinkets), 1)
            self.assertTrue(bool(hist_trinkets[0].get("item_id")))

            # 8. Legitimate non-matching item sharing name/type/qty with a different item_id is NOT collapsed
            diff_id = normalize_character_dict({
                "name": "DiffId",
                "char_class": "Chierico",
                "level": 1,
                "trinket": "Una chiave d'argento",
                "inventory": [{"item_id": "itm_customlegacy1", "name": "Cimelio: Una chiave d'argento...", "type": "Cimelio", "desc": "Una chiave d'argento", "qty": 1}],
                "inventory_grid": [{"item_id": "itm_customgrid001", "name": "Cimelio: Una chiave d'argento...", "type": "Cimelio", "desc": "Una chiave d'argento", "qty": 1}] + [None] * 24,
            })
            self.assertEqual(diff_id["inventory"], [])
            diff_trinkets = [it for it in diff_id["inventory_grid"] if isinstance(it, dict) and it.get("type") == "Cimelio"]
            self.assertEqual(len(diff_trinkets), 2)
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_aud009b_weapon_empty_preservation_legacy_fallback_and_inventory_reconciliation(self):
        # 1. Explicit empty weapons=[] preserved across from_dict and save/reload
        monk = Character.from_dict({"name": "MonkEmpty", "char_class": "Monaco", "level": 1, "weapons": []})
        self.assertEqual(monk.weapons, [])
        mgr = CharacterManager()
        mgr.add_character(monk)
        reloaded = CharacterManager().get_character_by_id(monk.id)
        self.assertEqual(reloaded.weapons, [])

        # 2. starting_kit_applied=True with empty weapons stays empty
        kit_done = Character.from_dict({
            "name": "KitEmpty", "char_class": "Guerriero", "level": 3,
            "starting_kit_applied": True, "weapons": [], "inventory_grid": [None] * 25,
        })
        self.assertEqual(kit_done.weapons, [])

        # 3. starting_kit_applied=False without explicit weapons field uses legacy fallback
        legacy_no_kit = Character.from_dict({
            "name": "LegacyNoKit", "char_class": "Guerriero", "level": 3,
            "starting_kit_applied": False, "inventory_grid": [None] * 25,
        })
        self.assertEqual(len(legacy_no_kit.weapons), 2)

        # 4. New character stub (like tests/test_new_features.py) without weapons still gets fallback
        stub = Character(name="StubFig")
        stub.char_class = "Guerriero"
        stub_d = stub.to_dict()
        self.assertNotIn("weapons", stub_d)
        stub_reloaded = Character.from_dict(stub_d)
        self.assertGreaterEqual(len(stub_reloaded.weapons), 1)

        # 5. Explicitly setting weapons = [] on a Character marks it explicit and persists empty
        explicit_ch = Character(name="ExpClear", char_class="Guerriero", level=2)
        explicit_ch.weapons = []
        self.assertEqual(explicit_ch.to_dict().get("weapons"), [])
        self.assertEqual(Character.from_dict(explicit_ch.to_dict()).weapons, [])

        # 6. Inventory reconciliation: add, custom rename, proficient_override, grip, manual weapon, qty=0, remove
        hero = Character(name="ReconcileHero", race="Umano", char_class="Guerriero", level=3)
        hero.starting_kit_applied = True
        hero.weapons = [
            {"name": "Pugno / Disarmato", "type": "Mischia", "ability": "FOR", "damage_dice": "1d1", "damage_type": "Contundente", "proficient": True, "synced_from_inventory": False}
        ]
        hero.inventory_grid[0] = {
            "item_id": "itm_sword0000001",
            "name": "Spada Lunga",
            "type": "Arma",
            "damage_dice": "1d8",
            "damage_type": "Tagliente",
            "qty": 1,
            "container": "equipped",
        }
        hero.sync_weapons_from_inventory()
        hero.sync_weapons_from_inventory()  # repeated sync must not duplicate
        self.assertEqual(len(hero.weapons), 2)
        sw = next(w for w in hero.weapons if w.get("source_item_id") == "itm_sword0000001")
        self.assertTrue(sw["synced_from_inventory"])
        self.assertTrue(sw["proficient"])  # TASK-044 Fighter proficient in Spada Lunga

        # Customize name, proficient_override, grip, bonus; re-sync preserves them
        sw["name"] = "Spada del Padre"
        sw["proficient_override"] = False
        sw["proficient"] = False
        sw["grip"] = "2h"
        hero.sync_weapons_from_inventory()
        sw_after = next(w for w in hero.weapons if w.get("source_item_id") == "itm_sword0000001")
        self.assertEqual(sw_after["name"], "Spada del Padre")
        self.assertFalse(sw_after["proficient"])
        self.assertEqual(sw_after["grip"], "2h")

        # Setting qty = 0 removes synced weapon, preserves manual weapon
        hero.inventory_grid[0]["qty"] = 0
        hero.sync_weapons_from_inventory()
        self.assertEqual(len(hero.weapons), 1)
        self.assertEqual(hero.weapons[0]["name"], "Pugno / Disarmato")

        # Adding back + removing slot completely removes synced weapon again
        hero.inventory_grid[0]["qty"] = 1
        hero.sync_weapons_from_inventory()
        self.assertEqual(len(hero.weapons), 2)
        hero.inventory_grid[0] = None
        hero.sync_weapons_from_inventory()
        self.assertEqual(len(hero.weapons), 1)
        self.assertEqual(hero.weapons[0]["name"], "Pugno / Disarmato")

        # Two separate inventory weapons sharing the exact same display name map to 2 separate weapon rows
        hero.inventory_grid[0] = {"item_id": "itm_dag000000001", "name": "Pugnale", "type": "Arma", "damage_dice": "1d4", "qty": 1, "container": "equipped"}
        hero.inventory_grid[1] = {"item_id": "itm_dag000000002", "name": "Pugnale", "type": "Arma", "damage_dice": "1d4", "qty": 1, "container": "backpack"}
        hero.sync_weapons_from_inventory()
        daggers = [w for w in hero.weapons if w.get("name") == "Pugnale"]
        self.assertEqual(len(daggers), 2)
        self.assertNotEqual(daggers[0]["source_item_id"], daggers[1]["source_item_id"])
        hero.inventory_grid[0] = None
        hero.sync_weapons_from_inventory()
        daggers_after = [w for w in hero.weapons if w.get("name") == "Pugnale"]
        self.assertEqual(len(daggers_after), 1)
        self.assertEqual(daggers_after[0]["source_item_id"], "itm_dag000000002")

        # TASK-044 Wizard proficiency still enforced after sync
        wiz = Character(name="WizReconcile", race="Umano", char_class="Mago", level=1)
        wiz.starting_kit_applied = True
        wiz.inventory_grid[0] = {"item_id": "itm_gs0000000001", "name": "Spadone", "type": "Arma", "damage_dice": "2d6", "qty": 1, "container": "equipped"}
        wiz.sync_weapons_from_inventory()
        self.assertFalse(wiz.weapons[0]["proficient"])

    def test_aud009a_two_handed_versatile_shield_rules_switching_and_dm_ac_compatibility(self):
        from common.item_modifiers import (
            get_weapon_effective_grip_and_dice,
            validate_weapon_attack_hand_occupancy,
        )
        from server.rules.combat import handle_attack_request

        # 1. Shield alone -> +2 AC, 1H attack allowed, off-hand TWF rejected
        fig = Character(name="HandCheck", race="Umano", char_class="Guerriero", level=3)
        fig.attributes.update({"FOR": 16, "DES": 14, "COS": 14})
        fig.inventory_grid[0] = {"name": "Scudo", "type": "Scudo", "ac_base": 2, "qty": 1, "container": "equipped"}
        fig.inventory_grid[1] = {"name": "Spada Lunga", "type": "Arma", "damage_dice": "1d8", "qty": 1, "container": "equipped"}
        fig.inventory_grid[2] = {"name": "Spadone", "type": "Arma", "damage_dice": "2d6", "qty": 1, "container": "backpack"}
        self.assertEqual(compute_effective_ac(fig), 14)  # 10 + DES 2 + Shield 2
        self.assertTrue(validate_weapon_attack_hand_occupancy(fig, {"name": "Spada Lunga", "grip": "1h"})[0])
        self.assertFalse(validate_weapon_attack_hand_occupancy(fig, {"name": "Spada Lunga", "grip": "2h"})[0])
        self.assertFalse(validate_weapon_attack_hand_occupancy(fig, {"name": "Spada Lunga", "grip": "1h"}, is_offhand=True)[0])

        # 2. Shield AND two-handed weapon both equipped/carried -> Shield AC preserved (Errata p. 147), 2H attack rejected
        fig.inventory_grid[2]["container"] = "equipped"
        self.assertEqual(compute_effective_ac(fig), 14)
        ok_gs, reason_gs = validate_weapon_attack_hand_occupancy(fig, {"name": "Spadone"})
        self.assertFalse(ok_gs)
        self.assertIn("scudo", reason_gs.lower())

        # 3. Unequipping Shield allows 2H attack & Versatile 2H dice upgrade (1d8 -> 1d10), AC drops by 2
        fig.inventory_grid[0]["container"] = "backpack"
        self.assertEqual(compute_effective_ac(fig), 12)
        self.assertTrue(validate_weapon_attack_hand_occupancy(fig, {"name": "Spadone"})[0])
        self.assertTrue(validate_weapon_attack_hand_occupancy(fig, {"name": "Spada Lunga", "grip": "2h"})[0])
        self.assertEqual(get_weapon_effective_grip_and_dice(fig, {"name": "Spada Lunga", "damage_dice": "1d8", "grip": "1h"}), ("1h", "1d8"))
        self.assertEqual(get_weapon_effective_grip_and_dice(fig, {"name": "Spada Lunga", "damage_dice": "1d8", "grip": "2h"}), ("2h", "1d10"))

        # 4. Reload preserves equipment state and hand occupancy
        mgr = CharacterManager()
        fig.inventory_grid[0]["container"] = "equipped"
        mgr.add_character(fig)
        reloaded = CharacterManager().get_character_by_id(fig.id)
        self.assertEqual(compute_effective_ac(reloaded), 14)
        self.assertFalse(validate_weapon_attack_hand_occupancy(reloaded, {"name": "Spadone"})[0])

        # 5. Server-side handle_attack_request rejects 2H attack while wielding Shield WITHOUT spending action
        gs = GameState(queue.Queue())
        sent = []

        class _ConnStub:
            pass

        attacker = Player("HandCheck", conn=_ConnStub())
        attacker.hp = 28
        attacker.max_hp = 28
        attacker.q = 0
        attacker.r = 0
        attacker.full_sheet = reloaded.to_dict()
        attacker.full_sheet["ac"] = 19  # DM-authoritative AC override (TASK-046)
        attacker.ac = 19
        attacker.has_acted_this_turn = False
        target = Player("Orc")
        target.hp = 15
        target.max_hp = 15
        target.ac = 13
        target.q = 1
        target.r = 0
        target.is_npc = True
        gs.players.extend([attacker, target])
        with patch("server.rules.combat.send_message", side_effect=lambda conn, msg: sent.append(msg)):
            handle_attack_request(
                {"target_name": "Orc", "weapon_name": "Spadone", "is_spell": False},
                attacker,
                gs,
            )
        self.assertFalse(attacker.has_acted_this_turn)
        self.assertTrue(any(m.get("type") == "ERROR_REPLY" for m in sent))
        # DM-authoritative AC 19 stays intact
        self.assertEqual(attacker.ac, 19)


class TestTask048RacialSpellsAndPactMagicRegressions(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic regression tests for TASK-048 fixes:
    - AUD-008a: Feature-based racial spell assignment across Elf/Gnome subraces, Half-Elf variants,
      Tiefling bloodlines, Dragonborn, exotic catalog races, Tasha Custom Origins, dedup & reload.
    - AUD-008b: Warlock Pact Magic isolated in pact_slots across starter kit, Wizard, scaling,
      multiclassing, Flexible Casting, Arcane Recovery, Short/Long Rest, reload & reconnect.
    """

    def test_aud008a_racial_spell_feature_resolution_subraces_tce_dedup_and_persistence(self):
        from common.races_data import RACES
        from common.starter_equipment import (
            RACE_STARTING_SPELLS,
            resolve_character_racial_features,
            resolve_racial_starting_spells,
        )

        # Generic broad keys removed from RACE_STARTING_SPELLS
        self.assertNotIn("Elfo", RACE_STARTING_SPELLS)
        self.assertNotIn("Gnomo", RACE_STARTING_SPELLS)

        # Authoritative racial_features separation in RACES
        self.assertNotIn("high_elf_cantrip", RACES["Elfo"].get("racial_features", []))
        self.assertIn("high_elf_cantrip", RACES["Elfo"]["subraces"]["Alto Elfo"].get("racial_features", []))
        self.assertNotIn("drow_magic", RACES["Elfo"].get("racial_features", []))
        self.assertIn("drow_magic", RACES["Elfo"]["subraces"]["Elfo Oscuro (Drow)"].get("racial_features", []))
        self.assertNotIn("natural_illusionist", RACES["Gnomo"].get("racial_features", []))
        self.assertIn("natural_illusionist", RACES["Gnomo"]["subraces"]["Gnomo delle Foreste"].get("racial_features", []))

        def _make_and_apply(race, subrace="", char_class="Guerriero", features="", traits=None, tasha=False):
            ch = Character(name=f"R_{race}_{subrace}", race=race, char_class=char_class, level=1)
            ch.subrace = subrace
            ch.features = features
            ch.traits = list(traits or [])
            if tasha:
                ch.tasha_origin = True
            apply_class_and_race_starter_kit(ch)
            return ch

        def _racial_spells(ch):
            return [sp for sp in ch.spellbook if isinstance(sp, dict) and sp.get("origin") == "racial"]

        def _spell_names(ch):
            return [sp.get("name") for sp in ch.spellbook if isinstance(sp, dict)]

        # Elves (IT/EN + combined strings + generic w/ catalog preview + variants)
        high_elf_cases = [("Elfo", "Alto Elfo"), ("Elf", "High Elf"), ("High Elf", "")]
        for r_name, sub_name in high_elf_cases:
            c = _make_and_apply(r_name, sub_name)
            r_sp = _racial_spells(c)
            self.assertEqual([s["name"] for s in r_sp], ["Luce (Razza)"], (r_name, sub_name))
            self.assertEqual(r_sp[0]["racial_feature"], "high_elf_cantrip")
            self.assertEqual(r_sp[0]["spellcasting_ability"], "INT")
            self.assertEqual(r_sp[0]["level"], 0)

        for r_name, sub_name in [("Elfo", "Elfo dei Boschi"), ("Elf", "Wood Elf"), ("Wood Elf", "")]:
            c = _make_and_apply(r_name, sub_name)
            self.assertEqual(_racial_spells(c), [], (r_name, sub_name))
            self.assertNotIn("Luce (Razza)", _spell_names(c))

        for r_name, sub_name in [("Elfo", "Elfo Oscuro (Drow)"), ("Elf", "Drow"), ("Drow", "")]:
            c = _make_and_apply(r_name, sub_name)
            r_sp = _racial_spells(c)
            self.assertEqual([s["name"] for s in r_sp], ["Luci Danzanti (Razza)"], (r_name, sub_name))
            self.assertEqual(r_sp[0]["racial_feature"], "drow_magic")
            self.assertEqual(r_sp[0]["spellcasting_ability"], "CAR")
            self.assertNotIn("Luce (Razza)", _spell_names(c))

        # Generic Elf/Gnome without subrace (even carrying full catalog preview desc) MUST NOT grant subrace cantrips
        gen_elf = _make_and_apply("Elfo", "", features=RACES["Elfo"]["desc"])
        self.assertEqual(_racial_spells(gen_elf), [])
        gen_elf_en = _make_and_apply("Elf", "")
        self.assertEqual(_racial_spells(gen_elf_en), [])
        for other_elf in ("Eladrin", "Shadar-kai"):
            c_oe = _make_and_apply(other_elf, "")
            self.assertEqual(_racial_spells(c_oe), [], other_elf)

        # Half-Elf variants
        he_std = _make_and_apply("Mezzelfo", "")
        self.assertEqual(_racial_spells(he_std), [])
        he_wood = _make_and_apply("Mezzelfo", "Variante Elfo dei Boschi")
        self.assertEqual(_racial_spells(he_wood), [])
        he_high = _make_and_apply("Mezzelfo", "Variante Alto Elfo")
        self.assertEqual([s["name"] for s in _racial_spells(he_high)], ["Luce (Razza)"])
        self.assertEqual(_racial_spells(he_high)[0]["racial_feature"], "high_elf_cantrip")
        he_high_trait = _make_and_apply("Half-Elf", "", traits=["High Elf Cantrip"])
        self.assertEqual([s["name"] for s in _racial_spells(he_high_trait)], ["Luce (Razza)"])
        he_drow = _make_and_apply("Mezzelfo", "Variante Drow")
        self.assertEqual([s["name"] for s in _racial_spells(he_drow)], ["Luci Danzanti (Razza)"])
        self.assertEqual(_racial_spells(he_drow)[0]["racial_feature"], "drow_magic")

        # Gnomes (IT/EN + combined strings + generic w/ catalog preview)
        for r_name, sub_name in [("Gnomo", "Gnomo delle Foreste"), ("Gnome", "Forest Gnome"), ("Forest Gnome", "")]:
            c = _make_and_apply(r_name, sub_name)
            r_sp = _racial_spells(c)
            self.assertEqual([s["name"] for s in r_sp], ["Illusione Minore (Razza)"], (r_name, sub_name))
            self.assertEqual(r_sp[0]["racial_feature"], "natural_illusionist")
            self.assertEqual(r_sp[0]["spellcasting_ability"], "INT")

        for r_name, sub_name in [("Gnomo", "Gnomo delle Rocce"), ("Gnome", "Rock Gnome"), ("Rock Gnome", "")]:
            c = _make_and_apply(r_name, sub_name)
            self.assertEqual(_racial_spells(c), [], (r_name, sub_name))
            self.assertNotIn("Illusione Minore (Razza)", _spell_names(c))

        for r_name, sub_name in [("Gnomo", "Gnomo del Profondo (Svirfneblin)"), ("Gnome", "Deep Gnome"), ("Svirfneblin", "")]:
            c = _make_and_apply(r_name, sub_name)
            self.assertEqual(_racial_spells(c), [], (r_name, sub_name))

        gen_gnome = _make_and_apply("Gnomo", "", features=RACES["Gnomo"]["desc"])
        self.assertEqual(_racial_spells(gen_gnome), [])
        gen_gnome_en = _make_and_apply("Gnome", "")
        self.assertEqual(_racial_spells(gen_gnome_en), [])

        # Tiefling base & bloodlines
        for sub_name, expected_name, expected_feat in [
            ("", "Taumaturgia (Razza)", "infernal_legacy"),
            ("Stirpe di Asmodeus", "Taumaturgia (Razza)", "infernal_legacy"),
            ("Stirpe di Zariel", "Taumaturgia (Razza)", "infernal_legacy"),
            ("Stirpe di Levistus", "Raggio di Gelo (Razza)", "levistus_legacy"),
            ("Stirpe di Mephistopheles", "Mano Magica (Razza)", "mephistopheles_legacy"),
            ("Stirpe di Mefistofele", "Mano Magica (Razza)", "mephistopheles_legacy"),
        ]:
            c = _make_and_apply("Tiefling", sub_name)
            r_sp = _racial_spells(c)
            self.assertEqual([s["name"] for s in r_sp], [expected_name], sub_name)
            self.assertEqual(r_sp[0]["racial_feature"], expected_feat, sub_name)
            self.assertEqual(r_sp[0]["spellcasting_ability"], "CAR", sub_name)

        # Dragonborn (IT/EN) — TASK-049: Breath Weapon is a racial combat ability, NOT a spellbook cantrip
        from common.starter_equipment import resolve_racial_combat_abilities
        for r_name in ("Draconide", "Dragonborn"):
            c = _make_and_apply(r_name, "")
            self.assertIn("breath_weapon", resolve_character_racial_features(c), r_name)
            self.assertEqual(_racial_spells(c), [], r_name)
            combat_abs = resolve_racial_combat_abilities(c)
            self.assertEqual(len(combat_abs), 1, r_name)
            self.assertEqual(combat_abs[0]["feature_type"], "racial_combat_ability", r_name)
            self.assertEqual(combat_abs[0]["racial_feature"], "breath_weapon", r_name)

        # Supported 2014 exotic catalog spell-granting races
        exotic_expected = [
            ("Aasimar", "Luce (Razza)", "aasimar_light", "CAR"),
            ("Genasi del Fuoco", "Produrre Fiamma (Razza)", "fire_genasi_magic", "COS"),
            ("Fire Genasi", "Produrre Fiamma (Razza)", "fire_genasi_magic", "COS"),
            ("Genasi dell'Acqua", "Modellare Acqua (Razza)", "water_genasi_magic", "COS"),
            ("Water Genasi", "Modellare Acqua (Razza)", "water_genasi_magic", "COS"),
            ("Yuan-ti Purosangue", "Spruzzo Velenoso (Razza)", "yuanti_innate_spellcasting", "CAR"),
            ("Yuan-ti Pureblood", "Spruzzo Velenoso (Razza)", "yuanti_innate_spellcasting", "CAR"),
            ("Fata", "Artificio Druidico (Razza)", "fairy_magic", "CAR"),
            ("Fairy", "Artificio Druidico (Razza)", "fairy_magic", "CAR"),
        ]
        for r_name, exp_spell, exp_feat, exp_ab in exotic_expected:
            c = _make_and_apply(r_name, "")
            r_sp = _racial_spells(c)
            self.assertEqual([s["name"] for s in r_sp], [exp_spell], r_name)
            self.assertEqual(r_sp[0]["racial_feature"], exp_feat, r_name)
            self.assertEqual(r_sp[0]["spellcasting_ability"], exp_ab, r_name)

        # Non-spell races
        for r_name in ("Umano", "Human", "Nano", "Halfling", "Mezzorco", "Half-Orc"):
            c = _make_and_apply(r_name, "")
            self.assertEqual(_racial_spells(c), [], r_name)

        # Tasha Custom Origin preserves racial spells without duplication & Sorcerer class 'Luce' stays separate
        he_sorc = Character(name="HighElfSorcTCE", race="Elfo", char_class="Stregone", level=1)
        he_sorc.subrace = "Alto Elfo"
        he_sorc.tasha_origin = True
        he_sorc.spellbook = [
            {"name": "Incantesimo Manuale", "level": 1, "time": "1 Azione", "range": "9m", "desc": "Scelta manuale."}
        ]
        apply_class_and_race_starter_kit(he_sorc)
        # Re-apply starter kit + repeated normalization must NOT duplicate items, gold, or spells
        inv_count_once = sum(1 for it in he_sorc.inventory_grid if isinstance(it, dict))
        gold_once = he_sorc.currency["MO"]
        apply_class_and_race_starter_kit(he_sorc)
        self.assertEqual(sum(1 for it in he_sorc.inventory_grid if isinstance(it, dict)), inv_count_once)
        self.assertEqual(he_sorc.currency["MO"], gold_once)
        self.assertEqual([s["name"] for s in he_sorc.spellbook].count("Luce (Razza)"), 1)
        self.assertEqual([s["name"] for s in he_sorc.spellbook].count("Luce"), 1)
        self.assertIn("Incantesimo Manuale", _spell_names(he_sorc))

        # Deduplication by (origin, racial_feature, level) even when display name differs
        he_custom_label = Character(name="DedupLabel", race="Elfo", char_class="Guerriero", level=1)
        he_custom_label.subrace = "Alto Elfo"
        he_custom_label.spellbook = [
            {"name": "Luce Elfico Custom", "level": 0, "origin": "racial", "racial_feature": "high_elf_cantrip"}
        ]
        apply_class_and_race_starter_kit(he_custom_label)
        self.assertEqual(len(_racial_spells(he_custom_label)), 1)
        self.assertEqual(he_custom_label.spellbook[0]["name"], "Luce Elfico Custom")

        # Save/reload + repeated normalize preserves provenance without stripping legacy spells
        mgr = CharacterManager()
        mgr.add_character(he_sorc)
        reloaded = CharacterManager().get_character_by_id(he_sorc.id)
        rel_racial = _racial_spells(reloaded)
        self.assertEqual(len(rel_racial), 1)
        self.assertEqual(rel_racial[0]["name"], "Luce (Razza)")
        self.assertEqual(rel_racial[0]["racial_feature"], "high_elf_cantrip")
        self.assertIn("Incantesimo Manuale", _spell_names(reloaded))
        self.assertIn("Luce", _spell_names(reloaded))
        norm2 = normalize_character_dict(normalize_character_dict(reloaded.to_dict()))
        self.assertEqual(len([s for s in norm2["spellbook"] if s.get("origin") == "racial"]), 1)

        # Older JSON with legacy spell preserved untouched during normalize/from_dict
        legacy_json = {
            "name": "LegacyWoodElf",
            "race": "Elfo",
            "subrace": "Elfo dei Boschi",
            "char_class": "Guerriero",
            "level": 3,
            "starting_kit_applied": True,
            "spellbook": [{"name": "Vecchio Incantesimo Salvato", "level": 0}],
        }
        leg_ch = Character.from_dict(legacy_json)
        self.assertIn("Vecchio Incantesimo Salvato", _spell_names(leg_ch))
        self.assertEqual(resolve_racial_starting_spells(leg_ch), [])
        self.assertNotIn("high_elf_cantrip", resolve_character_racial_features(leg_ch))

        # Wizard GUI end-to-end with Wood Elf + TCE Custom Origin vs High Elf + TCE (and English race string)
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz1 = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz1.char_data.update({
                    "name": "SilvanTCE",
                    "race": "Elfo",
                    "subrace": "Elfo dei Boschi",
                    "char_class": "Ranger",
                    "tasha_origin": True,
                    "tasha_mode": "+2/+1",
                    "tasha_stats": ["DES", "SAG", "COS"],
                    "attributes": {"FOR": 10, "DES": 14, "COS": 13, "INT": 10, "SAG": 14, "CAR": 10},
                })
                wiz1.finish_creation()
                wiz1.destroy()

                wiz2 = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz2.char_data.update({
                    "name": "AelarEN",
                    "race": "Elf",
                    "subrace": "High Elf",
                    "char_class": "Guerriero",
                    "tasha_origin": True,
                    "tasha_mode": "+2/+1",
                    "tasha_stats": ["DES", "INT", "COS"],
                    "attributes": {"FOR": 10, "DES": 14, "COS": 13, "INT": 14, "SAG": 10, "CAR": 10},
                })
                wiz2.finish_creation()
                wiz2.destroy()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass
        self.assertEqual(len(created), 2)
        self.assertEqual(_racial_spells(created[0]), [])
        self.assertEqual([s["name"] for s in _racial_spells(created[1])], ["Luce (Razza)"])

    def test_aud008b_warlock_pact_magic_scaling_multiclass_rests_flexible_casting_and_reconnect(self):
        # 1. Pure Warlock Lv.1 starter kit puts slot ONLY in pact_slots, zero standard spell_slots
        w1 = Character(name="War1", race="Umano", char_class="Warlock", level=1)
        apply_class_and_race_starter_kit(w1)
        self.assertEqual(w1.pact_slots, {"max": 1, "current": 1, "level": 1})
        self.assertTrue(all(v == {"max": 0, "current": 0} for v in w1.spell_slots.values()))
        # Repeated starter kit call must be idempotent and never reset spent pact slot
        w1.pact_slots["current"] = 0
        inv_len = sum(1 for it in w1.inventory_grid if isinstance(it, dict))
        mo_val = w1.currency["MO"]
        apply_class_and_race_starter_kit(w1)
        self.assertEqual(w1.pact_slots, {"max": 1, "current": 0, "level": 1})
        self.assertTrue(all(v == {"max": 0, "current": 0} for v in w1.spell_slots.values()))
        self.assertEqual(sum(1 for it in w1.inventory_grid if isinstance(it, dict)), inv_len)
        self.assertEqual(w1.currency["MO"], mo_val)

        # 2. Pure Warlock scaling Lv.1 -> 2 -> 5 -> 11 -> 17 (starter kit, add_class_level, normalize)
        expected_scaling = {
            1: (1, 1),
            2: (2, 1),
            5: (2, 3),
            11: (3, 5),
            17: (4, 5),
        }
        w_scale = Character(name="WarScale", race="Umano", char_class="Warlock", level=1)
        w_scale.attributes["CAR"] = 16
        w_scale.starting_kit_applied = True
        w_scale.classes = {"Warlock": 1}
        apply_class_and_race_starter_kit(w_scale)
        self.assertEqual((w_scale.pact_slots["max"], w_scale.pact_slots["level"]), expected_scaling[1])
        prev_lvl = 1
        for tgt_lvl in (2, 5, 11, 17):
            ok_add, msg_add = w_scale.add_class_level("Warlock", tgt_lvl - prev_lvl)
            self.assertTrue(ok_add, msg_add)
            prev_lvl = tgt_lvl
            exp_max, exp_sl = expected_scaling[tgt_lvl]
            self.assertEqual(w_scale.pact_slots["max"], exp_max, tgt_lvl)
            self.assertEqual(w_scale.pact_slots["level"], exp_sl, tgt_lvl)
            self.assertTrue(all(v["max"] == 0 for v in w_scale.spell_slots.values()), tgt_lvl)

        # normalize_character_dict must also upgrade pact slot level when slot count stays 2 (Lv.2 -> Lv.5)
        norm_w5 = normalize_character_dict({
            "name": "WarNorm5",
            "char_class": "Warlock",
            "classes": {"Warlock": 5},
            "level": 5,
            "pact_slots": {"max": 2, "current": 1, "level": 1},
        })
        self.assertEqual(norm_w5["pact_slots"], {"max": 2, "current": 1, "level": 3})

        # 3. Wizard 3 / Warlock 2 multiclass: Arcane Recovery & standard slots isolated from Pact Magic
        ww = Character(name="WizWar", race="Umano", char_class="Mago 3 / Warlock 2", level=5)
        ww.classes = {"Mago": 3, "Warlock": 2}
        ww.attributes.update({"INT": 16, "CAR": 16})
        ww.starting_kit_applied = True
        ww.spell_slots = calculate_multiclass_spell_slots(ww.classes)
        ww.pact_slots = calculate_pact_magic_slots(ww.classes)
        apply_class_and_race_starter_kit(ww)
        self.assertEqual(ww.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(ww.spell_slots["2"], {"max": 2, "current": 2})
        self.assertEqual(ww.pact_slots, {"max": 2, "current": 2, "level": 1})
        ww.pact_slots["current"] = 0
        ww.spell_slots["1"]["current"] = 2
        ok_ar, _ = ww.arcane_recovery({1: 2})
        self.assertTrue(ok_ar)
        self.assertEqual(ww.spell_slots["1"]["current"], 4)
        self.assertEqual(ww.pact_slots["current"], 0)  # Arcane Recovery never restores Pact slots
        ww.spell_slots["1"]["current"] = 1
        ww.short_rest(hd_to_spend=0)
        self.assertEqual(ww.pact_slots["current"], 2)
        self.assertEqual(ww.spell_slots["1"]["current"], 1)  # Short Rest never restores Wizard slots

        # 4. Sorcerer 3 / Warlock 2: Pact consumption, Pact->SP conversion, Flexible Casting temp slot, Short/Long Rest
        sw = Character(name="SorcWar", race="Umano", char_class="Stregone 3 / Warlock 2", level=5)
        sw.classes = {"Stregone": 3, "Warlock": 2}
        sw.attributes["CAR"] = 16
        sw.spell_slots = calculate_multiclass_spell_slots(sw.classes)
        sw.pact_slots = calculate_pact_magic_slots(sw.classes)
        sw.sorcery_points_max = 3
        sw.sorcery_points_current = 3
        ok_use, _ = consume_spell_or_pact_slot(sw, 1, prefer_pact=True)
        self.assertTrue(ok_use)
        self.assertEqual(sw.pact_slots["current"], 1)
        self.assertEqual(sw.spell_slots["1"]["current"], 4)
        # Convert remaining Pact slot to SP when standard slot of that level is 0
        sw.spell_slots["1"]["current"] = 0
        sw.sorcery_points_current = 2
        ok_p2sp, _ = sw.convert_slot_to_sorcery_points(1)
        self.assertTrue(ok_p2sp)
        self.assertEqual(sw.pact_slots, {"max": 2, "current": 0, "level": 1})
        self.assertEqual(sw.sorcery_points_current, 3)
        # Create temporary slot via Flexible Casting -> stays in flexible_casting_slots, NOT pact_slots
        ok_sp2s, _ = sw.convert_sorcery_points_to_slot(1)
        self.assertTrue(ok_sp2s)
        self.assertEqual(sw.spell_slots["1"], {"max": 4, "current": 1})
        self.assertEqual(sw.flexible_casting_slots, {"1": 1})
        self.assertEqual(sw.pact_slots, {"max": 2, "current": 0, "level": 1})
        # Short rest restores ONLY Pact slots; temporary slot stays intact
        sw.short_rest(hd_to_spend=0)
        self.assertEqual(sw.pact_slots, {"max": 2, "current": 2, "level": 1})
        self.assertEqual(sw.spell_slots["1"], {"max": 4, "current": 1})
        self.assertEqual(sw.flexible_casting_slots, {"1": 1})
        # Long rest clears temporary slot and restores permanent standard & Pact maxes
        sw.pact_slots["current"] = 1
        sw.long_rest()
        self.assertEqual(sw.flexible_casting_slots, {})
        self.assertEqual(sw.spell_slots["1"], {"max": 4, "current": 4})
        self.assertEqual(sw.spell_slots["2"], {"max": 2, "current": 2})
        self.assertEqual(sw.pact_slots, {"max": 2, "current": 2, "level": 1})

        # 5. Cleric 2 / Warlock 3: independent consumption, rests, save/reload
        cw = Character(name="ClrWar", race="Umano", char_class="Chierico 2 / Warlock 3", level=5)
        cw.classes = {"Chierico": 2, "Warlock": 3}
        cw.attributes.update({"SAG": 16, "CAR": 16})
        cw.starting_kit_applied = True
        cw.spell_slots = calculate_multiclass_spell_slots(cw.classes)
        cw.pact_slots = calculate_pact_magic_slots(cw.classes)
        self.assertEqual(cw.spell_slots["1"], {"max": 3, "current": 3})
        self.assertEqual(cw.pact_slots, {"max": 2, "current": 2, "level": 2})
        consume_spell_or_pact_slot(cw, 1, prefer_pact=False)
        self.assertEqual(cw.spell_slots["1"]["current"], 2)
        self.assertEqual(cw.pact_slots["current"], 2)
        consume_spell_or_pact_slot(cw, 2, prefer_pact=True)
        self.assertEqual(cw.pact_slots["current"], 1)
        mgr = CharacterManager()
        mgr.add_character(cw)
        reloaded = CharacterManager().get_character_by_id(cw.id)
        self.assertEqual(reloaded.spell_slots["1"], {"max": 3, "current": 2})
        self.assertEqual(reloaded.pact_slots, {"max": 2, "current": 1, "level": 2})
        reloaded.short_rest(hd_to_spend=0)
        self.assertEqual(reloaded.pact_slots, {"max": 2, "current": 2, "level": 2})
        self.assertEqual(reloaded.spell_slots["1"], {"max": 3, "current": 2})
        reloaded.long_rest()
        self.assertEqual(reloaded.spell_slots["1"], {"max": 3, "current": 3})

        # 6. Server-side first join starter kit, level-up validation, and reconnect grace preservation
        gs = GameState(queue.Queue())
        p = Player("SrvWarlock")
        p.hp = 10
        p.max_hp = 10
        gs.players.append(p)
        handle_update_full_sheet_request(
            {
                "character": {
                    "name": "SrvWarlock",
                    "race": "Elfo",
                    "subrace": "Elfo dei Boschi",
                    "char_class": "Warlock",
                    "level": 1,
                    "attributes": {"FOR": 8, "DES": 14, "COS": 14, "INT": 10, "SAG": 10, "CAR": 16},
                    "hp_current": 10,
                    "hp_max": 10,
                }
            },
            p,
            gs,
        )
        self.assertEqual(p.full_sheet["pact_slots"], {"max": 1, "current": 1, "level": 1})
        self.assertEqual(p.pact_slots_max, 1)
        self.assertEqual(p.pact_slots_current, 1)
        self.assertTrue(all(v["max"] == 0 for v in p.full_sheet["spell_slots"].values()))
        self.assertFalse(any("luce" in str(sp.get("name", "")).lower() for sp in p.full_sheet["spellbook"]))

        # Spend pact slot on server; simulate client level-up attempting to spoof standard spell_slots
        p.full_sheet["pact_slots"]["current"] = 0
        p.pact_slots_current = 0
        lvl2_payload = dict(p.full_sheet)
        lvl2_payload["level"] = 2
        lvl2_payload["classes"] = {"Warlock": 2}
        lvl2_payload["hp_max"] = 17
        lvl2_payload["hp_current"] = 17
        lvl2_payload["pact_slots"] = {"max": 9, "current": 9, "level": 5}
        lvl2_payload["spell_slots"] = {str(i): {"max": (3 if i == 1 else 0), "current": (3 if i == 1 else 0)} for i in range(1, 10)}
        handle_update_full_sheet_request({"character": lvl2_payload}, p, gs)
        self.assertEqual(p.full_sheet["pact_slots"], {"max": 2, "current": 1, "level": 1})
        self.assertTrue(all(v["max"] == 0 for v in p.full_sheet["spell_slots"].values()))

        # Reconnect grace window preserves server pact_slots & zero standard slots
        p._preserve_server_state_on_join = True
        p._preserve_join_until = time.monotonic() + 5.0
        p.full_sheet["pact_slots"]["current"] = 0
        p.pact_slots_current = 0
        stale_join = dict(p.full_sheet)
        stale_join["pact_slots"] = {"max": 2, "current": 2, "level": 1}
        stale_join["spell_slots"] = {str(i): {"max": (2 if i == 1 else 0), "current": (2 if i == 1 else 0)} for i in range(1, 10)}
        handle_update_full_sheet_request({"character": stale_join}, p, gs)
        self.assertEqual(p.full_sheet["pact_slots"], {"max": 2, "current": 0, "level": 1})
        self.assertEqual(p.pact_slots_current, 0)
        self.assertTrue(all(v["max"] == 0 for v in p.full_sheet["spell_slots"].values()))


class TestTask049RacialFeatureRulesValidationRegressions(_IsolatedEnvMixin, unittest.TestCase):
    """
    Deterministic regression tests for TASK-049 follow-up audit fixes:
    - High Elf racial Wizard cantrip selection (restricted to supported Wizard cantrips, INT ability,
      persistence, coexistence with class/manual cantrips, backward compatibility with Light default).
    - Dragonborn Breath Weapon typed as racial combat ability (10 PHB draconic ancestries,
      DC = 8 + CON_mod + PB, 2d6/3d6/4d6/5d6 scaling at Lv 1/6/11/16, 1/short or long rest,
      complete spell slot / Flexible Casting independence, and multiplayer execution/sync).
    """

    def test_high_elf_wizard_cantrip_selection_validation_int_ability_persistence_and_legacy_compat(self):
        from common.starter_equipment import (
            get_supported_wizard_cantrips,
            resolve_character_racial_features,
            resolve_racial_starting_spells,
            validate_high_elf_cantrip_choice,
        )

        # 1. Supported Wizard cantrip catalog is populated and excludes non-Wizard cantrips / leveled spells
        wiz_cantrips = get_supported_wizard_cantrips()
        self.assertGreaterEqual(len(wiz_cantrips), 14)
        for bad_choice in (
            "Eldritch Blast",
            "Deflagrazione Occulta",
            "Sacred Flame",
            "Fiamma Sacra",
            "Thaumaturgy",
            "Taumaturgia",
            "Vicious Mockery",
            "Beffa Crudele",
            "Guidance",
            "Guida",
            "Druidcraft",
            "Artificio Druidico",
            "Magic Missile",
            "Dardo Incantato",
        ):
            ok_bad, _ = validate_high_elf_cantrip_choice(bad_choice)
            self.assertFalse(ok_bad, bad_choice)

        for good_choice in ("Raggio di Gelo", "Fire Bolt", "Mano Magica", "Prestidigitazione", "Luce"):
            ok_good, norm_good = validate_high_elf_cantrip_choice(good_choice)
            self.assertTrue(ok_good, good_choice)
            self.assertTrue(bool(norm_good), good_choice)

        # 2. Selection via Wizard GUI persists high_elf_cantrip and grants chosen cantrip (NOT forced Light)
        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.current_step = 0
                wiz.show_step()
                wiz.race_var.set("Elfo")
                wiz.subrace_var.set("Alto Elfo")
                self.assertTrue(hasattr(wiz, "high_elf_cantrip_var"))
                wiz.high_elf_cantrip_var.set("Raggio di Gelo")
                wiz.char_data.update({
                    "name": "FaelarChoice",
                    "race": "Elfo",
                    "subrace": "Alto Elfo",
                    "high_elf_cantrip": "Raggio di Gelo",
                    "char_class": "Chierico",
                    "attributes": {"FOR": 10, "DES": 12, "COS": 12, "INT": 13, "SAG": 16, "CAR": 10},
                })
                wiz.finish_creation()
                wiz.destroy()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

        he = created[0]
        self.assertEqual(he.high_elf_cantrip, "Raggio di Gelo")
        r_sp = [s for s in he.spellbook if isinstance(s, dict) and s.get("origin") == "racial"]
        self.assertEqual(len(r_sp), 1)
        self.assertEqual(r_sp[0]["name"], "Raggio di Gelo (Razza)")
        self.assertEqual(r_sp[0]["racial_feature"], "high_elf_cantrip")
        self.assertEqual(r_sp[0]["spellcasting_ability"], "INT")
        self.assertFalse(any(s.get("name") == "Luce (Razza)" for s in he.spellbook))

        # 3. Intelligence (INT) is used for racial cantrip DC & attack bonus even on a Cleric (high SAG) / Sorcerer (high CAR)
        he.attributes["INT"] = 14  # +2
        he.attributes["SAG"] = 18  # +4
        he.attributes["CAR"] = 18  # +4
        he.level = 1  # PB +2
        class_stats = SpellsPanel.calculate_spell_stats(he)
        racial_stats = SpellsPanel.calculate_spell_stats(he, spell=r_sp[0])
        self.assertEqual((class_stats["ability"], class_stats["dc"], class_stats["attack_bonus"]), ("SAG", 14, 6))
        self.assertEqual((racial_stats["ability"], racial_stats["dc"], racial_stats["attack_bonus"]), ("INT", 12, 4))

        # 4. set_high_elf_cantrip() rejects invalid cantrips and replaces ONLY racial cantrip (keeps class/manual)
        ok_bad_set, _ = he.set_high_elf_cantrip("Deflagrazione Occulta")
        self.assertFalse(ok_bad_set)
        self.assertEqual(he.high_elf_cantrip, "Raggio di Gelo")

        he.spellbook.append({"name": "Dardo di Fuoco", "level": 0, "time": "1 Azione", "range": "36m", "desc": "Classe."})
        ok_fb, _ = he.set_high_elf_cantrip("Fire Bolt")
        self.assertTrue(ok_fb)
        self.assertEqual(he.high_elf_cantrip, "Dardo di Fuoco")
        r_after = [s for s in he.spellbook if isinstance(s, dict) and s.get("origin") == "racial"]
        self.assertEqual([s["name"] for s in r_after], ["Dardo di Fuoco (Razza)"])
        self.assertTrue(any(s.get("name") == "Dardo di Fuoco" and s.get("origin") != "racial" for s in he.spellbook))

        # Non-High-Elf cannot call set_high_elf_cantrip()
        wood_elf = Character(name="WoodNoCantrip", race="Elfo", char_class="Guerriero", level=1)
        wood_elf.subrace = "Elfo dei Boschi"
        self.assertFalse(wood_elf.set_high_elf_cantrip("Fire Bolt")[0])

        # 5. Persistence, reload, repeated kit/normalize idempotency & legacy Light preservation
        mgr.add_character(he)
        reloaded = CharacterManager().get_character_by_id(he.id)
        self.assertEqual(reloaded.high_elf_cantrip, "Dardo di Fuoco")
        apply_class_and_race_starter_kit(reloaded)
        self.assertEqual(len([s for s in reloaded.spellbook if s.get("origin") == "racial"]), 1)
        self.assertEqual(len([s for s in reloaded.spellbook if s.get("name") == "Dardo di Fuoco"]), 1)

        # Existing High Elf without high_elf_cantrip field defaults to Luce (Razza) without breaking
        leg_he = Character.from_dict({
            "name": "LegacyLightHE",
            "race": "Elfo",
            "subrace": "Alto Elfo",
            "char_class": "Guerriero",
            "level": 3,
            "starting_kit_applied": True,
            "spellbook": [{"name": "Luce (Razza)", "level": 0, "origin": "racial", "racial_feature": "high_elf_cantrip", "spellcasting_ability": "INT"}],
        })
        self.assertEqual(len([s for s in leg_he.spellbook if s.get("origin") == "racial"]), 1)
        self.assertEqual(leg_he.spellbook[0]["name"], "Luce (Razza)")

        # Legacy Elf without subrace but with explicit non-preview 'Trucchetto Elfico' trait resolves high_elf_cantrip
        leg_trait_he = Character.from_dict({
            "name": "LegacyTraitHE",
            "race": "Elfo",
            "subrace": "",
            "char_class": "Guerriero",
            "level": 1,
            "features": "Trucchetto Elfico: conosci un trucchetto da mago.",
        })
        self.assertIn("high_elf_cantrip", resolve_character_racial_features(leg_trait_he))
        self.assertEqual(resolve_racial_starting_spells(leg_trait_he)[0]["name"], "Luce (Razza)")

    def test_dragonborn_breath_weapon_combat_ability_ancestries_scaling_rests_slots_and_multiplayer(self):
        from common.character_schema import (
            DRACONIC_ANCESTRY_TABLE,
            compute_dragonborn_breath_weapon_stats,
            normalize_draconic_ancestry,
        )
        from common.starter_equipment import (
            RACE_STARTING_SPELLS,
            RACIAL_COMBAT_ABILITY_GRANTS,
            RACIAL_SPELL_FEATURE_GRANTS,
        )
        from server.rules.class_abilities import handle_class_feature_request
        from server.rules.combat import handle_short_rest_request

        # 1. Semantic typing: Breath Weapon is NOT in spell registries or spellbook
        self.assertNotIn("breath_weapon", RACIAL_SPELL_FEATURE_GRANTS)
        self.assertNotIn("Draconide", RACE_STARTING_SPELLS)
        self.assertNotIn("Dragonborn", RACE_STARTING_SPELLS)
        self.assertIn("breath_weapon", RACIAL_COMBAT_ABILITY_GRANTS)
        self.assertEqual(RACIAL_COMBAT_ABILITY_GRANTS["breath_weapon"]["feature_type"], "racial_combat_ability")

        # 2. All 10 PHB Draconic Ancestries verified
        expected_10 = {
            "Nero": ("Acido", "line", "DES"),
            "Blu": ("Fulmine", "line", "DES"),
            "Ottone": ("Fuoco", "line", "DES"),
            "Bronzo": ("Fulmine", "line", "DES"),
            "Rame": ("Acido", "line", "DES"),
            "Oro": ("Fuoco", "cone", "DES"),
            "Verde": ("Veleno", "cone", "COS"),
            "Rosso": ("Fuoco", "cone", "DES"),
            "Argento": ("Freddo", "cone", "COS"),
            "Bianco": ("Freddo", "cone", "COS"),
        }
        self.assertEqual(len(DRACONIC_ANCESTRY_TABLE), 10)
        for drag, (exp_dmg, exp_shape, exp_save) in expected_10.items():
            entry = DRACONIC_ANCESTRY_TABLE[drag]
            self.assertEqual((entry["damage_type"], entry["area_shape"], entry["save_ability"]), (exp_dmg, exp_shape, exp_save), drag)
        self.assertEqual(normalize_draconic_ancestry("Gold"), "Oro")
        self.assertEqual(normalize_draconic_ancestry("Silver Dragon"), "Argento")

        # 3. Wizard Step 1 Draconic Ancestry selection & resistance + no Breath Weapon in spellbook
        mgr = CharacterManager()
        created = []
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("common.messagebox.messagebox.showinfo"), patch(
                "common.messagebox.messagebox.showwarning"
            ), patch("common.messagebox.messagebox.showerror"):
                wiz = CharacterCreationWizardFrame(
                    root, manager=mgr, on_complete_callback=lambda ch: created.append(ch), is_embedded=True
                )
                wiz.current_step = 0
                wiz.show_step()
                wiz.race_var.set("Draconide")
                self.assertTrue(hasattr(wiz, "draconic_ancestry_var"))
                wiz.draconic_ancestry_var.set("Argento")
                wiz.char_data.update({
                    "name": "BalasarSilver",
                    "race": "Draconide",
                    "draconic_ancestry": "Argento",
                    "char_class": "Stregone",
                    "attributes": {"FOR": 14, "DES": 10, "COS": 14, "INT": 8, "SAG": 10, "CAR": 16},
                })
                wiz.finish_creation()
                wiz.destroy()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

        db = created[0]
        self.assertEqual(db.draconic_ancestry, "Argento")
        self.assertIn("Freddo", db.damage_resistances)
        self.assertFalse(any("soffio" in str(s.get("name", "")).lower() for s in db.spellbook))
        bw_res = [r for r in db.custom_resources if r.get("name") == "Arma a Soffio"]
        self.assertEqual(len(bw_res), 1)
        self.assertEqual((bw_res[0]["current"], bw_res[0]["max"], bw_res[0]["reset_on"]), (1, 1, "short"))

        # 4. Exact DC = 8 + CON_mod + PB (independent of CHA/INT/spell focus) & scaling at Lv 1, 5, 6, 10, 11, 15, 16, 20
        db.attributes["COS"] = 16  # +3
        db.attributes["CAR"] = 20  # +5 (must NOT affect Breath Weapon DC)
        db.inventory_grid[0] = {
            "name": "Grimorio Arcano +3",
            "type": "Oggetto Magico",
            "container": "equipped",
            "attuned": True,
            "requires_attunement": True,
            "bonus_spell_dc": 3,
        }
        expected_prog = [
            (1, 2, "2d6", 13),
            (5, 3, "2d6", 14),
            (6, 3, "3d6", 14),
            (10, 4, "3d6", 15),
            (11, 4, "4d6", 15),
            (15, 5, "4d6", 16),
            (16, 5, "5d6", 16),
            (20, 6, "5d6", 17),
        ]
        for lvl, exp_pb, exp_dice, exp_dc in expected_prog:
            db.level = lvl
            db.classes = {"Stregone": lvl}
            stats = compute_dragonborn_breath_weapon_stats(db)
            self.assertEqual(stats["damage_dice"], exp_dice, lvl)
            self.assertEqual(stats["save_dc"], exp_dc, lvl)
            self.assertEqual(stats["save_ability"], "COS", lvl)
            self.assertEqual(stats["damage_type"], "Freddo", lvl)
            self.assertEqual(stats["area_shape"], "cone", lvl)

        # 5. Spell slot, Pact Magic & Flexible Casting independence + Short/Long Rest recovery + reload
        db.level = 6
        db.classes = {"Stregone": 6}
        db.spell_slots["1"] = {"max": 4, "current": 2}
        db.flexible_casting_slots = {"1": 1}
        db.pact_slots = {"max": 2, "current": 1, "level": 1}
        db.sorcery_points_max = 6
        db.sorcery_points_current = 4
        with patch("random.randint", return_value=4):
            bw_use = db.use_breath_weapon()
        self.assertTrue(bw_use["ok"])
        self.assertEqual(bw_use["total"], 12)  # 3d6 * 4
        self.assertEqual(bw_use["save_dc"], 14)
        self.assertEqual(db.spell_slots["1"], {"max": 4, "current": 2})
        self.assertEqual(db.flexible_casting_slots, {"1": 1})
        self.assertEqual(db.pact_slots, {"max": 2, "current": 1, "level": 1})
        self.assertEqual(db.sorcery_points_current, 4)
        # Second attempt before rest fails
        self.assertFalse(db.use_breath_weapon()["ok"])
        # Save/reload preserves spent state (0/1)
        mgr.add_character(db)
        reloaded = CharacterManager().get_character_by_id(db.id)
        rel_bw = next(r for r in reloaded.custom_resources if r.get("name") == "Arma a Soffio")
        self.assertEqual(rel_bw["current"], 0)
        # Short rest restores Breath Weapon (0 -> 1) without touching spell slots
        reloaded.short_rest(hd_to_spend=0)
        self.assertEqual(next(r for r in reloaded.custom_resources if r.get("name") == "Arma a Soffio")["current"], 1)
        self.assertEqual(reloaded.spell_slots["1"], {"max": 4, "current": 2})
        # Spend again, Long Rest restores (0 -> 1)
        self.assertTrue(reloaded.use_breath_weapon()["ok"])
        reloaded.long_rest()
        self.assertEqual(next(r for r in reloaded.custom_resources if r.get("name") == "Arma a Soffio")["current"], 1)

        # 6. Legacy migration strips 'Arma a Soffio (Razza)' out of spellbook while preserving real spells
        leg_db = Character.from_dict({
            "name": "LegacyDB",
            "race": "Draconide",
            "char_class": "Guerriero",
            "level": 6,
            "attributes": {"FOR": 16, "DES": 10, "COS": 14, "INT": 10, "SAG": 10, "CAR": 10},
            "starting_kit_applied": True,
            "spellbook": [
                {"name": "Arma a Soffio (Razza)", "level": 0, "origin": "racial", "racial_feature": "breath_weapon"},
                {"name": "Dardo Incantato", "level": 1},
            ],
        })
        self.assertEqual([s["name"] for s in leg_db.spellbook], ["Dardo Incantato"])
        self.assertTrue(any(r.get("name") == "Arma a Soffio" for r in leg_db.custom_resources))

        # 7. Multiplayer server execution, action economy, saving throw fail/half, stale sync & reconnect preservation
        gs = GameState(queue.Queue())
        gs.combat_active = True
        sent = []
        class _Conn:
            pass
        actor = Player("BalasarSrv", conn=_Conn())
        actor.hp = 40
        actor.max_hp = 40
        actor.full_sheet = reloaded.to_dict()
        actor.full_sheet["name"] = "BalasarSrv"
        actor.full_sheet["draconic_ancestry"] = "Rosso"  # Fuoco, 15ft cone, DES save
        actor.full_sheet["high_elf_cantrip"] = ""
        actor.full_sheet["attributes"]["COS"] = 14  # +2; Lv.6 PB +3 -> DC 13, 3d6
        for r in actor.full_sheet["custom_resources"]:
            if r.get("name") == "Arma a Soffio":
                r["current"] = 1
        goblin_fail = Player("GobFail")
        goblin_fail.hp = 20
        goblin_fail.max_hp = 20
        goblin_fail.full_sheet = {"attributes": {"DES": 10}}
        goblin_save = Player("GobSave")
        goblin_save.hp = 20
        goblin_save.max_hp = 20
        goblin_save.full_sheet = {"attributes": {"DES": 14}}
        gs.players.extend([actor, goblin_fail, goblin_save])
        gs.turn_order = ["BalasarSrv", "GobFail", "GobSave"]
        gs.turn_index = 0

        with patch("server.rules.class_abilities.send_message", side_effect=lambda c, m: sent.append(m)), \
             patch("server.rules.class_abilities.broadcast"), \
             patch("random.randint", side_effect=[4, 4, 4, 5, 18]):
            handle_class_feature_request(
                {"feature": "breath_weapon", "targets": ["GobFail", "GobSave"]},
                actor,
                gs,
            )
        self.assertTrue(actor.has_acted_this_turn)
        self.assertEqual(next(r for r in actor.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 0)
        self.assertEqual(goblin_fail.hp, 8)   # 20 - 12 full damage
        self.assertEqual(goblin_save.hp, 14)  # 20 - 6 half damage

        # Stale client sheet cannot restore spent Breath Weapon or clear draconic_ancestry
        stale_sheet = dict(actor.full_sheet)
        stale_sheet["draconic_ancestry"] = ""
        stale_sheet["custom_resources"] = [{"name": "Arma a Soffio", "current": 1, "max": 1, "reset_on": "short"}]
        handle_update_full_sheet_request({"character": stale_sheet}, actor, gs)
        self.assertEqual(actor.full_sheet["draconic_ancestry"], "Rosso")
        self.assertEqual(next(r for r in actor.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 0)

        # Server Short Rest restores Breath Weapon (0 -> 1)
        gs.combat_active = False
        with patch("server.rules.combat.broadcast"), patch("server.rules.combat.send_message"):
            handle_short_rest_request({"hd_spent": 0, "hp_recovered": 0}, actor, gs)
        self.assertEqual(next(r for r in actor.full_sheet["custom_resources"] if r.get("name") == "Arma a Soffio")["current"], 1)


class TestTask050AoETargetingAndBreathWeaponRegressions(unittest.TestCase):
    """TASK-050 regression anchor inside the character system audit suite."""

    def test_dragonborn_aoe_spec_and_server_target_spoof_blocked(self):
        from common.aoe_geometry import evaluate_aoe, get_dragonborn_breath_aoe_spec
        from server.rules.class_abilities import handle_class_feature_request

        line_spec = get_dragonborn_breath_aoe_spec({"race": "Draconide", "draconic_ancestry": "Nero"})
        cone_spec = get_dragonborn_breath_aoe_spec({"race": "Draconide", "draconic_ancestry": "Argento"})
        self.assertEqual((line_spec["shape"], line_spec["length_ft"], line_spec["width_ft"]), ("line", 30.0, 5.0))
        self.assertEqual((cone_spec["shape"], cone_spec["length_ft"]), ("cone", 15.0))

        gs = GameState(queue.Queue())
        gs.combat_active = True
        gs.create_map("T050Audit", cols=10, rows=8, grid_type="hex")
        actor = Player("DbAudit", conn=object())
        actor.position = [1, 3]
        actor.hp = 30
        actor.max_hp = 30
        actor.full_sheet = {
            "name": "DbAudit",
            "race": "Draconide",
            "draconic_ancestry": "Argento",
            "char_class": "Guerriero",
            "level": 11,
            "attributes": {"FOR": 14, "DES": 10, "COS": 16, "INT": 10, "SAG": 10, "CAR": 10},
            "custom_resources": [{"name": "Arma a Soffio", "current": 1, "max": 1, "reset_on": "short", "origin": "racial", "racial_feature": "breath_weapon"}],
        }
        in_cone = Player("InCone")
        in_cone.position = [2, 3]
        in_cone.hp = 30
        in_cone.max_hp = 30
        in_cone.full_sheet = {"attributes": {"COS": 10}}

        out_cone = Player("OutCone")
        out_cone.position = [0, 3]
        out_cone.hp = 30
        out_cone.max_hp = 30
        out_cone.full_sheet = {"attributes": {"COS": 10}}

        gs.players.extend([actor, in_cone, out_cone])
        gs.turn_order = ["DbAudit", "InCone", "OutCone"]
        gs.turn_index = 0

        res = evaluate_aoe(shape="cone", origin=actor.position, target_point=[3, 3], length_ft=15.0, grid_type="hex", candidates=[actor, in_cone, out_cone], origin_entity=actor)
        self.assertEqual(res.affected_names, ["InCone"])

        with patch("server.rules.class_abilities.send_message"), \
             patch("server.rules.class_abilities.broadcast"), \
             patch("random.randint", side_effect=[3, 3, 3, 3, 4]):  # Lv.11 -> 4d6 = 12, InCone fails COS save
            handle_class_feature_request(
                {"feature": "breath_weapon", "origin": [1, 3], "target_point": [3, 3], "area_shape": "cone", "targets": ["OutCone"]},
                actor,
                gs,
            )
        self.assertEqual(in_cone.hp, 18)
        self.assertEqual(out_cone.hp, 30)


if __name__ == "__main__":
    unittest.main()
