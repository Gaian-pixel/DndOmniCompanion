"""
Fast unit & wiring tests for the TASK-039 visual regression helpers and runner registry.
"""

from __future__ import annotations

import json
import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

from tests.gui import runner as gui_runner
from tests.gui.fixtures.seed_data import make_regression_characters
from tests.gui.framework.reporter import ScenarioResult, TestRunReporter
from tests.gui.framework.screenshot_engine import ScreenshotEngine


class TestGuiVisualRegressions(unittest.TestCase):
    def test_region_contrast_std_distinguishes_blank_vs_painted(self):
        with tempfile.TemporaryDirectory(prefix="dnd_reg_px_") as td:
            p = Path(td) / "sample.png"
            img = Image.new("RGB", (200, 120), (20, 22, 28))
            for x in range(30, 90):
                for y in range(20, 50):
                    if (x + y) % 3 == 0:
                        img.putpixel((x, y), (225, 190, 90))
            img.save(p)

            blank_std = ScreenshotEngine.region_contrast_std(p, (110, 20, 70, 40))
            painted_std = ScreenshotEngine.region_contrast_std(p, (25, 15, 70, 40))
            self.assertLess(blank_std, 5.0)
            self.assertGreater(painted_std, 30.0)

    def test_inspect_widget_clipping_tolerates_antialiasing_and_catches_overflow(self):
        clean_node = {
            "mapped": True,
            "rect": [100, 50, 198, 28],
            "req_size": [200, 28],
        }
        self.assertFalse(ScreenshotEngine.inspect_widget_clipping(clean_node, (0, 0, 800, 600), tolerance_px=4)["clipped"])

        compressed_node = {
            "mapped": True,
            "rect": [100, 50, 150, 28],
            "req_size": [240, 28],
        }
        res_comp = ScreenshotEngine.inspect_widget_clipping(compressed_node, (0, 0, 800, 600), tolerance_px=4)
        self.assertTrue(res_comp["clipped"])
        self.assertTrue(any("width_clipped" in r for r in res_comp["reasons"]))

        unmapped_node = {
            "mapped": False,
            "rect": [0, 0, 1, 1],
            "req_size": [240, 28],
        }
        res_unm = ScreenshotEngine.inspect_widget_clipping(unmapped_node, (0, 0, 800, 600), tolerance_px=4)
        self.assertTrue(res_unm["clipped"])
        self.assertTrue(any("unmapped" in r for r in res_unm["reasons"]))

    def test_regression_fixture_and_runner_registry(self):
        chars = make_regression_characters()
        self.assertEqual([c["name"] for c in chars], ["Aldric Vanguard", "Lyra Starweaver", "Bram Ironshield"])
        for c in chars:
            self.assertEqual(set(c["attributes"].keys()), {"FOR", "DES", "COS", "INT", "SAG", "CAR"})

        reg = gui_runner.get_scenario_registry()
        for key in (
            "reg_def001_hub_title",
            "reg_def002_hub_preview",
            "reg_def003_wizard_stepper",
            "reg_def004_wizard_traits",
        ):
            self.assertIn(key, reg)

    def test_reporter_writes_named_latest_snapshot(self):
        with tempfile.TemporaryDirectory(prefix="dnd_reg_rep_") as td:
            rep = TestRunReporter(Path(td), run_name="regressions")
            rep.add_result(
                ScenarioResult(
                    name="reg_def001_hub_title",
                    status="FAILED",
                    duration_sec=1.0,
                    initial_state="Launcher",
                    expected_result="Single prefix",
                    actual_result="Duplicated prefix",
                )
            )
            paths = rep.write_reports()
            self.assertTrue(paths["named_latest_md"].exists())
            self.assertTrue(paths["named_latest_json"].exists())
            self.assertEqual(paths["named_latest_md"].name, "regressions_latest.md")

    def test_def001_character_manager_dialog_single_prefix_it_and_en(self):
        from client.character_manager import CharacterManager
        from client.character_manager_ui import CharacterManagerDialog
        from common.i18n import get_language, set_language

        with tempfile.TemporaryDirectory(prefix="dnd_reg_u1_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text(json.dumps(make_regression_characters()), encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")
            prev_lang = get_language()
            root = tk.Tk()
            root.withdraw()
            try:
                with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                    mgr = CharacterManager()
                    for lang, expected in (
                        ("it", "D&D OmniCompanion • Gestione Personaggi"),
                        ("en", "D&D OmniCompanion • Character Manager"),
                    ):
                        set_language(lang)
                        dlg = CharacterManagerDialog(root, manager=mgr)
                        dlg.withdraw()
                        try:
                            self.assertEqual(dlg.title(), expected)
                            self.assertEqual(dlg.title().count("D&D OmniCompanion"), 1)
                        finally:
                            try:
                                dlg.grab_release()
                            except Exception:
                                pass
                            dlg.destroy()
            finally:
                set_language(prev_lang)
                if root.winfo_exists():
                    root.destroy()

    def test_def002_search_debounce_and_in_place_preview_reuse(self):
        from client.character_manager import CharacterManager
        from client.character_manager_ui import CharacterManagerFrame

        with tempfile.TemporaryDirectory(prefix="dnd_reg_u2_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text(json.dumps(make_regression_characters()), encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")
            root = tk.Tk()
            root.withdraw()
            try:
                with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                    mgr = CharacterManager()
                    frame = CharacterManagerFrame(root, manager=mgr, is_embedded=True)
                    frame.pack(fill=tk.BOTH, expand=True)
                    root.update_idletasks()
                    try:
                        first_canvas_id = frame._detail_widgets["scroll_canvas"].winfo_id()
                        filter_calls = 0
                        orig_apply = frame.apply_filter

                        def _counted_apply():
                            nonlocal filter_calls
                            filter_calls += 1
                            return orig_apply()

                        with patch.object(frame, "apply_filter", side_effect=_counted_apply):
                            for prefix in ("L", "Ly", "Lyr", "Lyra", "Lyra ", "Lyra S", "Lyra St", "Lyra Sta", "Lyra Star", "Lyra Starw"):
                                frame.search_var.set(prefix)
                            self.assertEqual(filter_calls, 0, "Burst typing should debounce instead of rebuilding synchronously")
                            self.assertIsNotNone(frame._search_debounce_job)

                            frame._run_debounced_filter()
                            self.assertEqual(filter_calls, 1)

                        self.assertEqual(frame.selected_character.name, "Lyra Starweaver")
                        self.assertEqual(frame._detail_widgets["scroll_canvas"].winfo_id(), first_canvas_id)

                        # Calling render_character_details again for unchanged character reuses everything
                        frame.render_character_details(frame.selected_character)
                        self.assertEqual(frame._detail_widgets["scroll_canvas"].winfo_id(), first_canvas_id)

                        frame.clear_search()
                        self.assertEqual(len(frame.filtered_characters), 3)
                    finally:
                        frame.destroy()
            finally:
                if root.winfo_exists():
                    root.destroy()

    def test_def003_def004_wizard_grid_stepper_and_zero_double_colons(self):
        from client.character_creation_wizard import CharacterCreationWizardFrame
        from client.character_manager import CharacterManager
        from common.i18n import get_language, set_language

        with tempfile.TemporaryDirectory(prefix="dnd_reg_u34_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text("[]", encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")
            prev_lang = get_language()
            root = tk.Tk()
            root.withdraw()
            try:
                with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                    mgr = CharacterManager()
                    for lang in ("it", "en"):
                        set_language(lang)
                        wiz = CharacterCreationWizardFrame(
                            root, mgr, on_complete_callback=lambda _c: None, is_embedded=True
                        )
                        try:
                            self.assertEqual(len(wiz.step_pill_labels), 5)
                            for pill in wiz.step_pill_labels:
                                self.assertEqual(pill.winfo_manager(), "grid")

                            from client.character_creation_wizard import RACES, translate_race
                            for r_key in RACES.keys():
                                wiz.race_var.set(translate_race(r_key))
                                root.update_idletasks()
                                labels = []
                                stack = list(wiz.container.winfo_children())
                                while stack:
                                    w = stack.pop()
                                    if w.winfo_class() in ("Label", "TLabel"):
                                        labels.append(str(w.cget("text") or ""))
                                    stack.extend(w.winfo_children())
                                for txt in labels:
                                    self.assertNotIn("::", txt, f"Found double colon in {lang} race={r_key}: {txt!r}")
                        finally:
                            wiz.destroy()
            finally:
                set_language(prev_lang)
                if root.winfo_exists():
                    root.destroy()

    def test_obs001_initial_stepper_rendering_without_configure_event(self):
        from client.character_creation_wizard import CharacterCreationWizardFrame
        from client.character_manager import CharacterManager
        from common.i18n import get_language, set_language
        from common.theme import ACCENT_GOLD

        with tempfile.TemporaryDirectory(prefix="dnd_obs001_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text("[]", encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")
            prev_lang = get_language()
            root = tk.Tk()
            root.withdraw()
            root.geometry("820x760")
            try:
                with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                    mgr = CharacterManager()
                    for lang in ("it", "en"):
                        set_language(lang)
                        wiz = CharacterCreationWizardFrame(
                            root,
                            mgr,
                            on_complete_callback=lambda _c: None,
                            on_close_callback=lambda: None,
                            is_embedded=True,
                            back_btn_key="wizard_btn_back_to_manager",
                        )
                        try:
                            cancel_req = int(wiz.cancel_btn.winfo_reqwidth() or 0)
                            if cancel_req <= 20:
                                cancel_req = 108
                            max_slot_w = ((820 - 42 - (cancel_req + 18)) // 5)
                            for idx, pill in enumerate(wiz.step_pill_labels):
                                font_str = str(pill.cget("font") or "")
                                wrap = int(pill.cget("wraplength") or 0)
                                self.assertIn("8 bold", font_str, f"[{lang}] Pill {idx} not initialized at 8pt: {font_str!r}")
                                self.assertGreaterEqual(wrap, 80)
                                self.assertLessEqual(wrap, 122)
                                self.assertLessEqual(
                                    int(pill.winfo_reqwidth()),
                                    max_slot_w + 2,
                                    f"[{lang}] Pill {idx} reqwidth={pill.winfo_reqwidth()} exceeds slot={max_slot_w}",
                                )
                            self.assertEqual(str(wiz.step_pill_labels[0].cget("bg")).lower(), str(ACCENT_GOLD).lower())
                            for idx in range(1, 5):
                                self.assertNotEqual(str(wiz.step_pill_labels[idx].cget("bg")).lower(), str(ACCENT_GOLD).lower())
                        finally:
                            wiz.destroy()
            finally:
                set_language(prev_lang)
                if root.winfo_exists():
                    root.destroy()

    def test_obs002_initial_language_label_wrapping_without_scroll(self):
        from client.character_creation_wizard import CharacterCreationWizardFrame, RACES, translate_race
        from client.character_manager import CharacterManager
        from common.i18n import get_language, set_language

        def _find_pair_by_prefix(container, prefix):
            stack = list(container.winfo_children())
            while stack:
                w = stack.pop()
                children = w.winfo_children()
                if len(children) >= 2 and children[0].winfo_class() == "TLabel" and children[1].winfo_class() == "TLabel":
                    k_txt = str(children[0].cget("text") or "")
                    if prefix.lower() in k_txt.lower():
                        return children[0], children[1]
                stack.extend(children)
            return None, None

        with tempfile.TemporaryDirectory(prefix="dnd_obs002_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text("[]", encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")
            prev_lang = get_language()
            root = tk.Tk()
            root.withdraw()
            root.geometry("820x760")
            try:
                with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                    mgr = CharacterManager()
                    for lang in ("it", "en"):
                        set_language(lang)
                        wiz = CharacterCreationWizardFrame(
                            root,
                            mgr,
                            on_complete_callback=lambda _c: None,
                            on_close_callback=lambda: None,
                            is_embedded=True,
                        )
                        try:
                            for r_key in RACES.keys():
                                wiz.race_var.set(translate_race(r_key))
                                root.update_idletasks()
                                k_lbl, v_lbl = _find_pair_by_prefix(wiz.container, "Linguaggi:" if lang == "it" else "Languages:")
                                self.assertIsNotNone(v_lbl, f"Languages value label missing for {lang} {r_key}")
                                wrap = int(v_lbl.cget("wraplength") or 0)
                                kw = int(k_lbl.winfo_reqwidth() or 0)
                                self.assertGreaterEqual(wrap, 96)
                                self.assertLessEqual(
                                    kw + wrap + 14,
                                    (742 // 2) - 12,
                                    f"[{lang} {r_key}] lang wrap={wrap} + kw={kw} risks overflow at 820x760",
                                )
                        finally:
                            wiz.destroy()
            finally:
                set_language(prev_lang)
                if root.winfo_exists():
                    root.destroy()

    def test_obs003_obs004_obs005_responsive_hub_role_badge_and_en_localization(self):
        from client.character_creation_wizard import CharacterCreationWizardFrame
        from client.character_manager import CharacterManager
        from client.character_manager_ui import CharacterManagerFrame
        from common.i18n import get_language, set_language

        with tempfile.TemporaryDirectory(prefix="dnd_obs345_") as td:
            chars_p = str(Path(td) / "chars.json")
            settings_p = str(Path(td) / "settings.json")
            Path(chars_p).write_text(json.dumps(make_regression_characters()), encoding="utf-8")
            Path(settings_p).write_text("{}", encoding="utf-8")
            prev_lang = get_language()
            try:
                root = tk.Tk()
                root.withdraw()
                root.geometry("900x620")
                try:
                    with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                        mgr = CharacterManager()
                        set_language("it")
                        hub = CharacterManagerFrame(root, manager=mgr, is_embedded=True)
                        hub.pack(fill=tk.BOTH, expand=True)
                        try:
                            for tree_w, min_camp in ((420, 120), (490, 145), (660, 190)):
                                hub._sync_tree_columns(type("_Ev", (), {"width": tree_w})())
                                self.assertGreaterEqual(int(hub.tree.column("campaign", "width")), min_camp)
                                self.assertGreaterEqual(int(hub.tree.column("name", "width")), 108)
                                self.assertGreaterEqual(int(hub.tree.column("class_lvl", "width")), 92)
                                self.assertGreaterEqual(int(hub.tree.column("race", "width")), 68)

                            set_language("en")
                            root.update_idletasks()
                            self.assertEqual(hub.tree.heading("name", "text"), "Name")
                            self.assertEqual(hub.tree.heading("race", "text"), "Race")
                            self.assertEqual(hub.tree.heading("campaign", "text"), "Campaign")
                            w_txt = hub._detail_widgets
                            self.assertIn("Weapons", w_txt["summary_lbl"].cget("text"))
                            self.assertIn("Spells", w_txt["summary_lbl"].cget("text"))
                            self.assertIn("Items", w_txt["summary_lbl"].cget("text"))
                            self.assertIn("Campaign:", w_txt["camp_lbl"].cget("text"))
                            self.assertIn("AC:", w_txt["badge_lbls"]["ac"].cget("text"))
                            self.assertIn("Init:", w_txt["badge_lbls"]["init"].cget("text"))
                        finally:
                            hub.destroy()
                finally:
                    if root.winfo_exists():
                        root.destroy()

                root_wiz = tk.Tk()
                root_wiz.withdraw()
                root_wiz.geometry("820x760")
                try:
                    with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                        mgr_wiz = CharacterManager()
                        set_language("en")
                        wiz = CharacterCreationWizardFrame(
                            root_wiz, mgr_wiz, on_complete_callback=lambda _c: None, is_embedded=True
                        )
                        try:
                            # Step 1 EN checks: Custom Origins & Medium size
                            s1_texts = []
                            stack = list(wiz.container.winfo_children())
                            while stack:
                                w = stack.pop()
                                if w.winfo_class() in ("Label", "TLabel", "TCheckbutton"):
                                    s1_texts.append(str(w.cget("text") or ""))
                                stack.extend(w.winfo_children())
                            joined_s1 = " | ".join(s1_texts)
                            self.assertIn("Custom Origins (TCE)", joined_s1)
                            self.assertIn("Medium", joined_s1)
                            self.assertNotIn("Origini Personalizzate", joined_s1)

                            # Step 2 EN checks: translated categories, subclass prompt, wrapped role badge
                            wiz.current_step = 1
                            wiz.show_step()
                            root_wiz.update_idletasks()
                            btn_texts = []
                            lbls = []
                            stack = list(wiz.container.winfo_children())
                            while stack:
                                w = stack.pop()
                                if w.winfo_class() == "TButton":
                                    btn_texts.append(str(w.cget("text") or ""))
                                elif w.winfo_class() == "TLabel":
                                    lbls.append(w)
                                stack.extend(w.winfo_children())
                            for exp_cat in ("All", "Martial", "Spellcasters", "Hybrid", "Specialists"):
                                self.assertTrue(any(exp_cat in b for b in btn_texts), f"Missing EN category button {exp_cat} in {btn_texts}")
                            role_lbls = [w for w in lbls if str(w.cget("style") or "") == "BadgeBlue.TLabel"]
                            self.assertEqual(len(role_lbls), 1)
                            role_wrap = int(role_lbls[0].cget("wraplength") or 0)
                            sel_frame = role_lbls[0].master
                            sel_left_w = int(sel_frame.winfo_children()[0].winfo_reqwidth() or 0)
                            self.assertGreaterEqual(role_wrap, 160)
                            self.assertLessEqual(sel_left_w + role_wrap + 48, 774)
                        finally:
                            wiz.destroy()
                finally:
                    if root_wiz.winfo_exists():
                        root_wiz.destroy()

                root_wide = tk.Tk()
                root_wide.withdraw()
                root_wide.geometry("1024x768")
                try:
                    with patch.dict(os.environ, {"DND_MOCK_AUDIO": "1", "DND_CHARACTERS_PATH": chars_p, "DND_SETTINGS_PATH": settings_p}):
                        mgr_wide = CharacterManager()
                        set_language("en")
                        wiz_wide = CharacterCreationWizardFrame(
                            root_wide, mgr_wide, on_complete_callback=lambda _c: None, is_embedded=True
                        )
                        try:
                            wiz_wide.current_step = 1
                            wiz_wide.show_step()
                            root_wide.update_idletasks()
                            wide_badges = []
                            st = list(wiz_wide.container.winfo_children())
                            while st:
                                w = st.pop()
                                if w.winfo_class() == "TLabel" and str(w.cget("style") or "") == "BadgeBlue.TLabel":
                                    wide_badges.append(w)
                                st.extend(w.winfo_children())
                            self.assertEqual(len(wide_badges), 1)
                            self.assertGreater(int(wide_badges[0].cget("wraplength") or 0), role_wrap)
                        finally:
                            wiz_wide.destroy()
                finally:
                    if root_wide.winfo_exists():
                        root_wide.destroy()
            finally:
                set_language(prev_lang)


if __name__ == "__main__":
    unittest.main()
