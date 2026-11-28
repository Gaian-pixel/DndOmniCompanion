# server/campaign_editor_ui.py
"""
Modulo UI per la creazione, modifica e selezione delle Campagne in D&D OmniCompanion.
Supporta l'organizzazione completa di metadati, scene/mappe, incontri preparati,
missioni, PNG, handouts ed equipaggiamento iniziale.
"""

import json
import os
import shutil
import tkinter as tk
from tkinter import ttk, scrolledtext, simpledialog, filedialog
from typing import Optional, Callable, Dict, Any, List

from common.i18n import _t
from common.theme import (
    apply_modern_window_style, BG_COLOR, SURFACE_COLOR, SURFACE_COLOR_ALT,
    BORDER_COLOR, BORDER_GOLD, ACCENT_GOLD, ACCENT_RED,
    TEXT_COLOR, TEXT_MUTED,
    FONT_HEADER, FONT_MAIN, FONT_BOLD, FONT_SMALL, FONT_BADGE
)
from common.messagebox import messagebox
from common.campaign import Campaign, get_available_campaigns, DEFAULT_CAMPAIGNS_DIR, slugify
from common.game_state import GameState, Player
from common.protocol import make_player_joined, make_handout_broadcast, make_chat_broadcast, make_game_state
from common.network_utils import broadcast
from common.srd_offline import (
    extract_and_normalize_attributes,
    normalize_ac_value,
    normalize_speed_value,
)


class CampaignEncounterDialog(tk.Toplevel):
    """Finestra di creazione/modifica di un singolo incontro della campagna."""
    def __init__(self, master, encounter_data: Optional[Dict[str, Any]] = None, on_save_callback: Optional[Callable] = None):
        super().__init__(master)
        self.encounter_data = encounter_data or {
            "name": "Nuovo Incontro",
            "act": "Atto 1",
            "description": "",
            "monsters": []
        }
        self.on_save_callback = on_save_callback
        self.monsters = [m.copy() for m in self.encounter_data.get("monsters", [])]
        
        self.title(f"{_t('app_title')} • {_t('camp_enc_dlg_title', default='Editor Incontro Campagna')}")
        self.minsize(620, 500)
        self.transient(master)
        self.grab_set()
        apply_modern_window_style(self)
        self.configure(bg=BG_COLOR)
        
        self.setup_ui()
        self.bind("<F11>", self.toggle_fullscreen, add="+")
        self.bind("<Escape>", self.exit_fullscreen, add="+")
        
    def setup_ui(self):
        container = tk.Frame(self, bg=BG_COLOR, padx=15, pady=12)
        container.pack(fill=tk.BOTH, expand=True)
        
        # Header Info
        header_card = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=10)
        header_card.pack(fill=tk.X, pady=(0, 10))
        
        row1 = tk.Frame(header_card, bg=SURFACE_COLOR)
        row1.pack(fill=tk.X, pady=(0, 6))
        
        tk.Label(row1, text=_t("camp_enc_name_lbl", default="Nome Incontro:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT, padx=(0, 6))
        self.ent_name = ttk.Entry(row1, font=FONT_MAIN)
        self.ent_name.insert(0, self.encounter_data.get("name", "Nuovo Incontro"))
        self.ent_name.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 15))
        
        tk.Label(row1, text=_t("camp_enc_act_lbl", default="Atto / Capitolo:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT, padx=(0, 6))
        self.ent_act = ttk.Entry(row1, font=FONT_MAIN, width=16)
        self.ent_act.insert(0, self.encounter_data.get("act", "Atto 1"))
        self.ent_act.pack(side=tk.LEFT)
        
        row2 = tk.Frame(header_card, bg=SURFACE_COLOR)
        row2.pack(fill=tk.X)
        tk.Label(row2, text=_t("camp_enc_desc_lbl", default="Descrizione / Note Tattiche:"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        self.txt_desc = tk.Text(row2, height=3, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL,
                                relief="flat", highlightbackground=BORDER_COLOR, highlightthickness=1, wrap=tk.WORD)
        self.txt_desc.insert("1.0", self.encounter_data.get("description", ""))
        self.txt_desc.pack(fill=tk.X, pady=(3, 0))
        
        # Monster List Section
        monster_card = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=10)
        monster_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        m_top = tk.Frame(monster_card, bg=SURFACE_COLOR)
        m_top.pack(fill=tk.X, pady=(0, 6))
        tk.Label(m_top, text=_t("camp_enc_monsters_title", default="👾 Mostri & PNG dell'Incontro"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT)
        
        btn_comp = ttk.Button(m_top, text=_t("camp_enc_btn_comp", default="+ Compendio SRD"), command=self.add_from_compendium, style="Primary.TButton")
        btn_comp.pack(side=tk.RIGHT, padx=(4, 0))
        btn_manual = ttk.Button(m_top, text=_t("camp_enc_btn_manual", default="+ Mostro Manuale"), command=self.add_monster_manual)
        btn_manual.pack(side=tk.RIGHT)
        
        tree_frame = tk.Frame(monster_card, bg=SURFACE_COLOR)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        cols = ("Nome", "Quantità", "HP", "Iniziativa", "XP")
        self.tree_monsters = ttk.Treeview(tree_frame, columns=cols, show="headings", height=6)
        for c in cols:
            self.tree_monsters.heading(c, text=c)
        self.tree_monsters.column("Nome", width=220)
        self.tree_monsters.column("Quantità", width=70, anchor="center")
        self.tree_monsters.column("HP", width=70, anchor="center")
        self.tree_monsters.column("Iniziativa", width=80, anchor="center")
        self.tree_monsters.column("XP", width=70, anchor="center")
        
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_monsters.yview)
        self.tree_monsters.configure(yscrollcommand=sb.set)
        self.tree_monsters.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        
        m_ctrl = tk.Frame(monster_card, bg=SURFACE_COLOR)
        m_ctrl.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(m_ctrl, text=_t("camp_enc_btn_plus_qty", default="+1 Quantità"), command=lambda: self.adjust_qty(1)).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(m_ctrl, text=_t("camp_enc_btn_minus_qty", default="-1 Quantità"), command=lambda: self.adjust_qty(-1)).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(m_ctrl, text=_t("camp_enc_btn_remove", default="🗑️ Rimuovi Mostro"), command=self.remove_monster).pack(side=tk.LEFT, padx=(0, 4))
        
        self.lbl_summary = tk.Label(m_ctrl, text="Totale mostri: 0", font=FONT_SMALL, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_summary.pack(side=tk.RIGHT)
        
        # Bottom Buttons
        bottom_row = tk.Frame(container, bg=BG_COLOR)
        bottom_row.pack(fill=tk.X)
        ttk.Button(bottom_row, text=_t("camp_enc_btn_save", default="💾 Salva Incontro"), command=self.save_encounter, style="Gold.TButton").pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bottom_row, text=_t("btn_cancel", default="Annulla"), command=self.destroy).pack(side=tk.RIGHT)
        
        self.refresh_monsters_list()

    def refresh_monsters_list(self):
        for item in self.tree_monsters.get_children():
            self.tree_monsters.delete(item)
        tot_count = 0
        tot_xp = 0
        for idx, m in enumerate(self.monsters):
            cnt = int(m.get("qty", m.get("count", m.get("quantity", 1))) or 1)
            xp = m.get("xp", 50)
            tot_count += cnt
            tot_xp += xp * cnt
            self.tree_monsters.insert("", tk.END, iid=str(idx), values=(
                m.get("name", "Mostro"),
                str(cnt),
                str(m.get("hp", 10)),
                str(m.get("initiative", 0)),
                str(xp)
            ))
        self.lbl_summary.config(text=f"Mostri: {tot_count} | XP Totali: {tot_xp}")

    def adjust_qty(self, delta: int):
        sel = self.tree_monsters.selection()
        if not sel: return
        idx = int(sel[0])
        curr_q = int(self.monsters[idx].get("qty", self.monsters[idx].get("count", 1)) or 1)
        new_q = max(1, curr_q + delta)
        self.monsters[idx]["count"] = new_q
        self.monsters[idx]["qty"] = new_q
        self.refresh_monsters_list()

    def remove_monster(self):
        sel = self.tree_monsters.selection()
        if not sel: return
        idx = int(sel[0])
        self.monsters.pop(idx)
        self.refresh_monsters_list()

    def add_monster_manual(self):
        try:
            from server.dm_dialogs import CustomNPCDialog
            def on_saved(monster_sheet):
                name = monster_sheet.get("name", "Mostro")
                hp = monster_sheet.get("hp", 15)
                init = monster_sheet.get("initiative", 0)
                xp = monster_sheet.get("xp", 50)
                ac = monster_sheet.get("ac", 10)
                raw_count = monster_sheet.get("import_quantity") or monster_sheet.get("count") or 1
                try: count_val = max(1, int(raw_count))
                except (ValueError, TypeError): count_val = 1
                self.monsters.append({
                    "name": name,
                    "count": count_val,
                    "qty": count_val,
                    "hp": hp,
                    "initiative": init,
                    "xp": xp,
                    "ac": ac,
                    "attributes": monster_sheet.get("attributes", {}),
                    "strength": monster_sheet.get("strength", 10),
                    "dexterity": monster_sheet.get("dexterity", 10),
                    "constitution": monster_sheet.get("constitution", 10),
                    "intelligence": monster_sheet.get("intelligence", 10),
                    "wisdom": monster_sheet.get("wisdom", 10),
                    "charisma": monster_sheet.get("charisma", 10),
                    "sheet": monster_sheet
                })
                self.refresh_monsters_list()

            CustomNPCDialog(master=self, on_save_callback=on_saved)
        except Exception:
            name = simpledialog.askstring("Nuovo Mostro", "Nome del mostro/avversario:", parent=self)
            if not name or not name.strip(): return
            hp = simpledialog.askinteger("Punti Ferita", "HP massimi:", initialvalue=15, minvalue=1, parent=self) or 15
            init = simpledialog.askinteger("Iniziativa", "Bonus iniziativa (Des):", initialvalue=0, parent=self) or 0
            xp = simpledialog.askinteger("XP", "Punti Esperienza (XP):", initialvalue=50, minvalue=0, parent=self) or 50
            self.monsters.append({
                "name": name.strip(),
                "count": 1,
                "hp": hp,
                "initiative": init,
                "xp": xp
            })
            self.refresh_monsters_list()

    def add_from_compendium(self):
        try:
            from server.compendium_ui import CompendiumDialog
            def on_imported(item_data, category):
                name = item_data.get("name", "Mostro")
                hp = item_data.get("hit_points", item_data.get("hp", 15))
                # Calcolo des mod per iniziativa
                dex = item_data.get("dexterity") or item_data.get("attributes", {}).get("DES", 10)
                init_mod = item_data.get("initiative", (dex - 10) // 2)
                xp = item_data.get("xp", 50)
                raw_count = item_data.get("import_quantity") or item_data.get("count") or 1
                try: count_val = max(1, int(raw_count))
                except (ValueError, TypeError): count_val = 1
                self.monsters.append({
                    "name": name,
                    "count": count_val,
                    "qty": count_val,
                    "hp": hp,
                    "initiative": init_mod,
                    "xp": xp,
                    "ac": item_data.get("ac") or item_data.get("armor_class", 10),
                    "attributes": item_data.get("attributes", {}),
                    "strength": item_data.get("strength") or item_data.get("attributes", {}).get("FOR", 10),
                    "dexterity": item_data.get("dexterity") or item_data.get("attributes", {}).get("DES", 10),
                    "constitution": item_data.get("constitution") or item_data.get("attributes", {}).get("COS", 10),
                    "intelligence": item_data.get("intelligence") or item_data.get("attributes", {}).get("INT", 10),
                    "wisdom": item_data.get("wisdom") or item_data.get("attributes", {}).get("SAG", 10),
                    "charisma": item_data.get("charisma") or item_data.get("attributes", {}).get("CAR", 10),
                    "sheet": item_data
                })
                self.refresh_monsters_list()
                
            dlg = CompendiumDialog(self, on_import_callback=on_imported, is_dm=True, initial_category="Mostri", action_label="➕ Aggiungi all'Incontro", monsters_only=True)
            dlg.grab_set()
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire il compendio: {e}", parent=self)

    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not getattr(self, "is_fullscreen", False)
        try:
            self.attributes("-fullscreen", self.is_fullscreen)
        except Exception:
            pass

    def exit_fullscreen(self, event=None):
        if getattr(self, "is_fullscreen", False):
            self.is_fullscreen = False
            try:
                self.attributes("-fullscreen", False)
            except Exception:
                pass

    def save_encounter(self):
        name = self.ent_name.get().strip()
        if not name:
            messagebox.showwarning("Attenzione", "Inserisci un nome per l'incontro.", parent=self)
            return
        self.encounter_data["name"] = name
        self.encounter_data["act"] = self.ent_act.get().strip() or "Atto 1"
        self.encounter_data["description"] = self.txt_desc.get("1.0", tk.END).strip()
        for m in self.monsters:
            q_val = max(1, int(m.get("qty", m.get("count", m.get("quantity", 1))) or 1))
            m["count"] = q_val
            m["qty"] = q_val
        self.encounter_data["monsters"] = self.monsters
        if self.on_save_callback:
            self.on_save_callback(self.encounter_data)
        self.destroy()


class CampaignEditorFrame(tk.Frame):
    """Frame autonomo per la preparazione in anticipo di una campagna."""
    def __init__(
        self,
        master,
        campaign: Optional[Campaign] = None,
        game_state: Optional[GameState] = None,
        on_save_callback: Optional[Callable] = None,
        on_close_callback: Optional[Callable] = None,
        on_launch_callback: Optional[Callable[[Campaign], None]] = None,
        back_button_text: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(master, bg=BG_COLOR, **kwargs)
        self.campaign = campaign or Campaign(name="Nuova Campagna Avventura")
        if not self.campaign.starter_kit:
            from common.starter_equipment import DEFAULT_CAMPAIGN_STARTER_KIT
            self.campaign.starter_kit = [item.copy() for item in DEFAULT_CAMPAIGN_STARTER_KIT]
        self.game_state = game_state
        self.on_save_callback = on_save_callback
        self.on_close_callback = on_close_callback
        self.on_launch_callback = on_launch_callback
        self.back_button_text = back_button_text
        self.is_fullscreen = False
        self._clean_snapshot = None

        self.setup_ui()

    def _capture_editor_snapshot(self) -> str:
        """Restituisce una fotografia canonica dello stato corrente dell'editor per il dirty check."""
        studio_graph: Dict[str, Any] = {}
        if getattr(self, "studio_frame", None):
            try:
                g = getattr(self.studio_frame, "graph", None)
                if g is not None:
                    studio_graph = g.to_dict()
            except Exception:
                pass

        state = {
            "title": self.ent_title.get().strip() if hasattr(self, "ent_title") else self.campaign.name,
            "folder": os.path.abspath(self.ent_folder_path.get().strip()) if (hasattr(self, "ent_folder_path") and self.ent_folder_path.get().strip()) else (self.campaign.folder_path or ""),
            "level": self.ent_level.get().strip() if hasattr(self, "ent_level") else self.campaign.level_range,
            "weather": self.combo_weather.get() if hasattr(self, "combo_weather") else self.campaign.start_weather,
            "year": self.sp_year.get() if hasattr(self, "sp_year") else "",
            "month": self.sp_month.get() if hasattr(self, "sp_month") else "",
            "day": self.sp_day.get() if hasattr(self, "sp_day") else "",
            "hour": self.sp_hour.get() if hasattr(self, "sp_hour") else "",
            "synopsis": self.txt_synopsis.get("1.0", tk.END).strip() if hasattr(self, "txt_synopsis") else (self.campaign.description or ""),
            "dm_notes": self.txt_dm_notes.get("1.0", tk.END).strip() if hasattr(self, "txt_dm_notes") else (self.campaign.dm_notes or ""),
            "studio_graph": studio_graph,
            "flow_graph": getattr(self.campaign, "flow_graph", {}),
            "scenes": getattr(self.campaign, "scenes", []),
            "encounters": getattr(self.campaign, "encounters", []),
            "quests": getattr(self.campaign, "quests", []),
            "npcs": getattr(self.campaign, "npcs", []),
            "factions": getattr(self.campaign, "factions", []),
            "handouts": getattr(self.campaign, "handouts", []),
            "starter_kit": getattr(self.campaign, "starter_kit", []),
        }
        return json.dumps(state, sort_keys=True, ensure_ascii=False, default=str)

    def _mark_clean(self):
        try:
            self._clean_snapshot = self._capture_editor_snapshot()
        except Exception:
            self._clean_snapshot = None

    def _has_unsaved_changes(self) -> bool:
        if self._clean_snapshot is None:
            return False
        try:
            return self._capture_editor_snapshot() != self._clean_snapshot
        except Exception:
            return False

    def close_editor(self):
        if self._has_unsaved_changes():
            c_name = (self.ent_title.get().strip() if hasattr(self, "ent_title") else "") or self.campaign.name
            res = messagebox.askyesnocancel(
                _t("camp_ed_unsaved_title", default="Modifiche non salvate"),
                _t("camp_ed_unsaved_prompt", default="Ci sono modifiche non salvate nella campagna '{name}'.\nVuoi salvarle prima di uscire?").format(name=c_name),
                parent=self,
            )
            if res is None:
                return
            if res is True:
                if not self.save_campaign(silent=True):
                    return
        if self.on_close_callback:
            self.on_close_callback()
        else:
            self.destroy()

    def title(self, text):
        top = self.winfo_toplevel()
        if hasattr(top, "title"):
            top.title(text)

    def setup_ui(self):
        container = tk.Frame(self, bg=BG_COLOR, padx=16, pady=14)
        container.pack(fill=tk.BOTH, expand=True)
        
        # --- TOP HEADER & ACTIONS BAR (Barra Strutturata con Gruppi Logici) ---
        top_bar = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=8)
        top_bar.pack(fill=tk.X, pady=(0, 10))
        
        # Navigazione a sinistra
        back_label = self.back_button_text or (
            _t("btn_back_to_menu", default="← Menu") if self.on_close_callback else _t("btn_close", default="✕ Chiudi")
        )
        ttk.Button(
            top_bar,
            text=back_label,
            command=self.close_editor,
            style="Dark.TButton"
        ).pack(side=tk.LEFT, padx=(0, 10))
        tk.Frame(top_bar, bg=BORDER_COLOR, width=1).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10), pady=2)

        title_box = tk.Frame(top_bar, bg=SURFACE_COLOR)
        title_box.pack(side=tk.LEFT)
        title_row = tk.Frame(title_box, bg=SURFACE_COLOR)
        title_row.pack(anchor="w")
        tk.Label(title_row, text=_t("camp_ed_title", default="🏰 Editor Campagna"), font=("Georgia", 14, "bold"), bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        self.lbl_active_camp_badge = tk.Label(
            title_row,
            text=f"📜 {self.campaign.name}",
            font=FONT_BADGE,
            bg=SURFACE_COLOR_ALT,
            fg=TEXT_COLOR,
            padx=8,
            pady=2,
            highlightbackground=BORDER_GOLD,
            highlightthickness=1
        )
        self.lbl_active_camp_badge.pack(side=tk.LEFT, padx=(10, 0))
        tk.Label(title_box, text=_t("camp_ed_subtitle", default="Flusso visuale, scene, incontri tattici, missioni, PNG e segreti"), 
                 font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", pady=(1, 0))
        
        actions_box = tk.Frame(top_bar, bg=SURFACE_COLOR)
        actions_box.pack(side=tk.RIGHT)
        
        # Gruppo 1: Operazioni File Campagna
        ttk.Button(actions_box, text=_t("camp_ed_btn_load", default="📂 Carica..."), command=self.load_campaign_dialog, style="Gold.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(actions_box, text=_t("camp_ed_btn_save", default="💾 Salva"), command=self.save_campaign, style="Success.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(actions_box, text=_t("camp_ed_btn_save_as", default="📁 Salva con Nome..."), command=self.save_campaign_as, style="Dark.TButton").pack(side=tk.LEFT, padx=3)

        tk.Frame(actions_box, bg=BORDER_COLOR, width=1).pack(side=tk.LEFT, fill=tk.Y, padx=6, pady=2)

        # Gruppo 2: Strumenti, Compendio & Sessione Live
        ttk.Button(actions_box, text=_t("camp_ed_btn_compendium", default="📖 Compendio 5e"), command=self.open_global_compendium, style="Info.TButton").pack(side=tk.LEFT, padx=3)
        
        if self.game_state:
            ttk.Button(actions_box, text=_t("camp_ed_btn_apply", default="⚡ Applica al Gioco"), command=self.apply_to_running_game, style="Primary.TButton").pack(side=tk.LEFT, padx=3)
        elif self.on_launch_callback:
            self.btn_launch_session = ttk.Button(
                actions_box,
                text=_t("camp_ed_btn_launch", default="🚀 Avvia Sessione"),
                command=self.launch_campaign_session,
                style="Gold.TButton"
            )
            self.btn_launch_session.pack(side=tk.LEFT, padx=3)
        
        self.btn_fs = ttk.Button(actions_box, text="⛶", width=3, command=self.toggle_fullscreen, style="Tool.TButton")
        self.btn_fs.pack(side=tk.LEFT, padx=(4, 0))
        
        # --- NOTEBOOK TABS (Modalità Studio Gerarchica Unificata: 2 schede principali) ---
        self.notebook = ttk.Notebook(container)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # TAB 1: STUDIO GERARCHICO (Flusso Scene -> Sotto-flussi, Mappe, Incontri, Quest, PNG & Fazioni, Handouts)
        tab_studio = ttk.Frame(self.notebook, padding=4)
        self.notebook.add(tab_studio, text=_t("camp_tab_studio", default="🧭 Flusso Campagna"))
        self.build_tab_studio(tab_studio)
        
        # TAB 2: GENERALE & METADATI
        tab_general = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab_general, text=_t("camp_tab_general", default="📜 Generale & Note DM"))
        self.build_tab_general(tab_general)
        self._mark_clean()

    def build_tab_studio(self, parent):
        from server.campaign_studio_ui import CampaignStudioFrame
        self.studio_frame = CampaignStudioFrame(
            parent,
            campaign=self.campaign,
            on_change_callback=self._on_studio_changed,
            on_inspect_callback=self._on_studio_inspect_entity,
        )
        self.studio_frame.pack(fill=tk.BOTH, expand=True)

        # Popola il drawer collassabile unificato dentro lo Studio con tutte le entità di campagna
        self.build_tab_scenes(self.studio_frame.tab_scenes_frame)
        self.build_tab_encounters(self.studio_frame.tab_encounters_frame)
        self.build_tab_quests(self.studio_frame.tab_quests_frame)
        self.build_tab_npcs(self.studio_frame.tab_npcs_factions_frame)
        self.build_tab_handouts(self.studio_frame.tab_handouts_frame)

    def _on_studio_changed(self):
        try:
            if hasattr(self, "tree_scenes"):
                self.refresh_scenes()
            if hasattr(self, "tree_enc"):
                self.refresh_encounters()
            if hasattr(self, "tree_quests"):
                self.refresh_quests()
            if hasattr(self, "tree_npcs"):
                self.refresh_npcs()
            if hasattr(self, "tree_factions"):
                self.refresh_factions()
            if hasattr(self, "tree_handouts"):
                self.refresh_handouts()
            if hasattr(self, "txt_dm_notes"):
                try:
                    focused = self.focus_get()
                except Exception:
                    focused = None
                if focused is not self.txt_dm_notes:
                    self._sync_dm_notes_bidirectional()
        except Exception:
            pass

    def _on_dm_notes_edited(self, _event=None) -> None:
        """Allinea le note DM digitate manualmente prima che lo Studio rigeneri il blocco segreti."""
        if not hasattr(self, "txt_dm_notes"):
            return
        cur_txt = self.txt_dm_notes.get("1.0", tk.END).strip()
        self.campaign.dm_notes = cur_txt
        self._last_synced_dm_notes = cur_txt

    def _sync_dm_notes_bidirectional(self) -> None:
        """Unisce eventuali note manuali non ancora salvate in txt_dm_notes con i segreti generati dallo Studio."""
        if not hasattr(self, "txt_dm_notes"):
            return
        from common.campaign_script import merge_dm_notes_sections
        widget_txt = self.txt_dm_notes.get("1.0", tk.END).strip()
        last_synced = getattr(self, "_last_synced_dm_notes", widget_txt)
        camp_txt = (self.campaign.dm_notes or "").strip()
        if widget_txt != last_synced:
            merged = merge_dm_notes_sections(widget_txt, camp_txt)
        else:
            merged = camp_txt
        self.campaign.dm_notes = merged
        if widget_txt != merged:
            self.txt_dm_notes.delete("1.0", tk.END)
            self.txt_dm_notes.insert("1.0", merged)
        self._last_synced_dm_notes = merged

    def _on_studio_inspect_entity(self, node_type: str, node: Any):
        """Apre il pannello o editor avanzato appropriato per il nodo selezionato nello Studio."""
        title = getattr(node, "title", "") or ""
        if node_type == "scene":
            self.assign_map_to_scene_name(title)
        elif node_type == "encounter":
            self.edit_encounter_by_name(title)
        elif node_type == "npc":
            self.edit_npc_by_name(title)
        elif node_type == "quest":
            self.studio_frame.open_entity_tab("quests")
            for idx, q in enumerate(self.campaign.quests):
                if q.get("title", "").lower() == title.lower():
                    self.tree_quests.selection_set(str(idx))
                    self.edit_quest_dialog()
                    return
        elif node_type == "lore":
            self.studio_frame.open_entity_tab("handouts")
            for idx, h in enumerate(self.campaign.handouts):
                if h.get("title", "").lower() == title.lower():
                    self.tree_handouts.selection_set(str(idx))
                    self.view_handout()
                    return

    def _sync_macro_after_scene_list_change(self):
        """Riallinea il flusso macro di Livello 1 dopo modifiche dalla tabella Scene."""
        from common.campaign_script import ensure_hierarchical_campaign_flows
        macro_graph = ensure_hierarchical_campaign_flows(self.campaign)
        self.campaign.flow_graph = macro_graph.to_dict()
        if hasattr(self, "studio_frame") and self.studio_frame and self.studio_frame.active_scene_name is None:
            self.studio_frame._load_active_level_into_views(sync_campaign=False)
        self.refresh_scenes()

    # -------------------------------------------------------------
    # TAB 1: GENERALE
    # -------------------------------------------------------------
    def build_tab_general(self, parent):
        grid_frame = tk.Frame(parent, bg=BG_COLOR)
        grid_frame.pack(fill=tk.BOTH, expand=True)
        grid_frame.columnconfigure(0, weight=1)
        grid_frame.columnconfigure(1, weight=1)
        grid_frame.rowconfigure(0, weight=1)
        
        # Colonna Sinistra: Metadati e Calendario
        col_left = tk.Frame(grid_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=14, pady=12)
        col_left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        
        tk.Label(col_left, text=_t("camp_gen_info_title", default="Informazioni Campagna"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", pady=(0, 10))
        
        # Nome
        tk.Label(col_left, text=_t("camp_gen_title_lbl", default="Titolo Campagna:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w")
        self.ent_title = ttk.Entry(col_left, font=FONT_MAIN)
        self.ent_title.insert(0, self.campaign.name)
        self.ent_title.pack(fill=tk.X, pady=(2, 10))
        self.ent_title.bind("<KeyRelease>", self._on_title_changed)

        # Cartella di Salvataggio Campagna (Percorso Personalizzato)
        tk.Label(col_left, text=_t("camp_gen_folder_lbl", default="Cartella di Salvataggio (Percorso Personalizzato):"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w")
        folder_row = tk.Frame(col_left, bg=SURFACE_COLOR)
        folder_row.pack(fill=tk.X, pady=(2, 10))

        self.ent_folder_path = ttk.Entry(folder_row, font=FONT_MAIN)
        init_folder = self.campaign.folder_path or os.path.join(DEFAULT_CAMPAIGNS_DIR, slugify(self.campaign.name))
        self.ent_folder_path.insert(0, os.path.abspath(init_folder))
        self.ent_folder_path.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.ent_folder_path.bind("<KeyRelease>", self._on_folder_path_typed)

        self.is_custom_folder_path = bool(self.campaign.folder_path and not os.path.abspath(self.campaign.folder_path).startswith(os.path.abspath(DEFAULT_CAMPAIGNS_DIR)))

        ttk.Button(folder_row, text=_t("btn_browse", default="📁 Sfoglia..."), command=self.browse_campaign_folder).pack(side=tk.RIGHT)
        
        # Livello e Meteo
        row_lv = tk.Frame(col_left, bg=SURFACE_COLOR)
        row_lv.pack(fill=tk.X, pady=(0, 10))
        
        sub_lv = tk.Frame(row_lv, bg=SURFACE_COLOR)
        sub_lv.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        tk.Label(sub_lv, text=_t("camp_gen_level_lbl", default="Livello Consigliato:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w")
        self.ent_level = ttk.Entry(sub_lv, font=FONT_MAIN)
        self.ent_level.insert(0, self.campaign.level_range)
        self.ent_level.pack(fill=tk.X, pady=(2, 0))
        
        sub_wt = tk.Frame(row_lv, bg=SURFACE_COLOR)
        sub_wt.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))
        tk.Label(sub_wt, text=_t("camp_gen_weather_lbl", default="Meteo Iniziale:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w")
        self.combo_weather = ttk.Combobox(sub_wt, values=["Sereno", "Pioggia", "Tempesta", "Neve", "Nebbia", "Oscurità"], state="readonly")
        self.combo_weather.set(self.campaign.start_weather)
        self.combo_weather.pack(fill=tk.X, pady=(2, 0))
        
        # Calendario Iniziale
        cal_frame = tk.Frame(col_left, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=8)
        cal_frame.pack(fill=tk.X, pady=(0, 12))
        
        cal_header = tk.Frame(cal_frame, bg=SURFACE_COLOR_ALT)
        cal_header.pack(fill=tk.X, pady=(0, 4))
        tk.Label(cal_header, text=_t("camp_gen_env_title", default="📅 Data & Ora di Partenza"), font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        
        r_cal = tk.Frame(cal_frame, bg=SURFACE_COLOR_ALT)
        r_cal.pack(fill=tk.X)
        
        tk.Label(r_cal, text=_t("camp_gen_year_lbl", default="Anno:"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL).pack(side=tk.LEFT)
        self.sp_year = ttk.Spinbox(r_cal, from_=1, to=3000, width=6, font=FONT_MAIN, command=self._update_date_preview)
        self.sp_year.set(self.campaign.start_date.get("year", 1492))
        self.sp_year.pack(side=tk.LEFT, padx=(3, 8))
        self.sp_year.bind("<KeyRelease>", lambda e: self._update_date_preview())
        
        tk.Label(r_cal, text=_t("camp_gen_month_lbl", default="Mese:"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL).pack(side=tk.LEFT)
        self.sp_month = ttk.Spinbox(r_cal, from_=1, to=12, width=4, font=FONT_MAIN, command=self._update_date_preview)
        self.sp_month.set(self.campaign.start_date.get("month", 1))
        self.sp_month.pack(side=tk.LEFT, padx=(3, 8))
        self.sp_month.bind("<KeyRelease>", lambda e: self._update_date_preview())
        
        tk.Label(r_cal, text=_t("camp_gen_day_lbl", default="Giorno:"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL).pack(side=tk.LEFT)
        self.sp_day = ttk.Spinbox(r_cal, from_=1, to=30, width=4, font=FONT_MAIN, command=self._update_date_preview)
        self.sp_day.set(self.campaign.start_date.get("day", 1))
        self.sp_day.pack(side=tk.LEFT, padx=(3, 8))
        self.sp_day.bind("<KeyRelease>", lambda e: self._update_date_preview())
        
        tk.Label(r_cal, text=_t("camp_gen_time_lbl", default="Ora:"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL).pack(side=tk.LEFT)
        self.sp_hour = ttk.Spinbox(r_cal, from_=0, to=23, width=4, font=FONT_MAIN, command=self._update_date_preview)
        self.sp_hour.set(self.campaign.start_date.get("hour", 8))
        self.sp_hour.pack(side=tk.LEFT, padx=(3, 0))
        self.sp_hour.bind("<KeyRelease>", lambda e: self._update_date_preview())
        
        # Badge anteprima Harptos
        self.lbl_date_preview = tk.Label(
            cal_frame,
            text="",
            font=FONT_BADGE,
            bg=SURFACE_COLOR,
            fg=ACCENT_GOLD,
            padx=8,
            pady=3,
            relief="solid",
            borderwidth=1,
            highlightbackground=BORDER_COLOR
        )
        self.lbl_date_preview.pack(fill=tk.X, pady=(6, 0))
        self._update_date_preview()
        
        # Starter Kit Campagna
        kit_frame = tk.Frame(col_left, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=8)
        kit_frame.pack(fill=tk.X, pady=(0, 10))
        
        kit_hdr = tk.Frame(kit_frame, bg=SURFACE_COLOR_ALT)
        kit_hdr.pack(fill=tk.X)
        tk.Label(kit_hdr, text=_t("camp_gen_starter_kit_title", default="🎒 Equipaggiamento Iniziale del Party"), font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).pack(side=tk.LEFT)
        self.lbl_kit_count = tk.Label(kit_hdr, text=self._get_kit_summary_text(), font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD)
        self.lbl_kit_count.pack(side=tk.RIGHT)
        
        tk.Label(
            kit_frame,
            text="Oggetti assegnati automaticamente ai PG al loro primo ingresso in questa campagna.",
            font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED
        ).pack(anchor="w", pady=(2, 6))
        
        kit_btn_box = tk.Frame(kit_frame, bg=SURFACE_COLOR_ALT)
        kit_btn_box.pack(fill=tk.X)
        ttk.Button(kit_btn_box, text=_t("camp_gen_btn_edit_item", default="✏️ Modifica Kit Iniziale..."), command=self.edit_starter_kit, style="Gold.TButton").pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(kit_btn_box, text=_t("camp_gen_btn_add_item", default="📖 Da Compendio..."), command=self.add_starter_kit_from_compendium, style="Primary.TButton").pack(side=tk.RIGHT)
        
        # Sinossi / Descrizione pubblica
        tk.Label(col_left, text=_t("camp_gen_synopsis_lbl", default="Descrizione / Sinossi per i Giocatori:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w", pady=(5, 0))
        self.txt_synopsis = scrolledtext.ScrolledText(col_left, height=6, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL,
                                                     relief="flat", highlightbackground=BORDER_COLOR, highlightthickness=1, wrap=tk.WORD)
        self.txt_synopsis.insert("1.0", self.campaign.description)
        self.txt_synopsis.pack(fill=tk.BOTH, expand=True, pady=(2, 0))
        
        # Colonna Destra: Note Segrete DM
        col_right = tk.Frame(grid_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=14, pady=12)
        col_right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        
        tk.Label(col_right, text=_t("camp_gen_dm_notes_lbl", default="🔒 Note Segrete & Canovaccio del DM"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=ACCENT_RED).pack(anchor="w")
        tk.Label(col_right, text="Colpi di scena, segreti dei PNG, CD prove e indizi nascosti (invisibili ai PG)", 
                 font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", pady=(0, 8))
        
        self.txt_dm_notes = scrolledtext.ScrolledText(col_right, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_MAIN,
                                                     relief="flat", highlightbackground=BORDER_COLOR, highlightthickness=1, wrap=tk.WORD)
        self.txt_dm_notes.insert("1.0", self.campaign.dm_notes)
        self.txt_dm_notes.pack(fill=tk.BOTH, expand=True)
        self._last_synced_dm_notes = (self.campaign.dm_notes or "").strip()
        self.txt_dm_notes.bind("<KeyRelease>", self._on_dm_notes_edited, add="+")
        self.txt_dm_notes.bind("<FocusOut>", self._on_dm_notes_edited, add="+")

    def _update_date_preview(self, *args):
        try:
            y = int(self.sp_year.get())
        except (ValueError, AttributeError):
            y = 1492
        try:
            m = int(self.sp_month.get())
        except (ValueError, AttributeError):
            m = 1
        try:
            d = int(self.sp_day.get())
        except (ValueError, AttributeError):
            d = 1
        try:
            h = int(self.sp_hour.get())
        except (ValueError, AttributeError):
            h = 8
        
        harptos_months = ["", "Hammer", "Alturiak", "Ches", "Tarsakh", "Mirtul", "Kythorn", "Flamerule", "Eleasis", "Eleint", "Marpenoth", "Uktar", "Nightal"]
        m_name = harptos_months[m] if 1 <= m <= 12 else f"Mese {m}"
        if hasattr(self, "lbl_date_preview") and self.lbl_date_preview:
            self.lbl_date_preview.config(text=f"📅 {d} {m_name}, {y} CV • Ore {h:02d}:00")

    def _get_kit_summary_text(self):
        c = len(self.campaign.starter_kit) if getattr(self, "campaign", None) and getattr(self.campaign, "starter_kit", None) else 0
        return f"{c} oggetti configurati"

    def edit_starter_kit(self):
        try:
            from server.dm_dialogs import CampaignStarterKitDialog
            def on_saved(saved_items):
                self.campaign.starter_kit = [i.copy() for i in saved_items]
                if hasattr(self, "lbl_kit_count"):
                    self.lbl_kit_count.config(text=self._get_kit_summary_text())

            dlg = CampaignStarterKitDialog(self, initial_items=self.campaign.starter_kit, on_save_callback=on_saved)
            dlg.wait_window()
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire l'editor del kit: {e}", parent=self)

    # -------------------------------------------------------------
    # TAB 2: SCENE & MAPPE
    # -------------------------------------------------------------
    def build_tab_scenes(self, parent):
        top_row = tk.Frame(parent, bg=BG_COLOR)
        top_row.pack(fill=tk.X, pady=(0, 6))
        
        tk.Label(top_row, text=_t("camp_scenes_list_title", default="Mappe e Scene della Campagna"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        ttk.Button(top_row, text=_t("camp_scenes_btn_new", default="+ Collega Nuova Scena / Mappa"), command=self.add_scene_dialog, style="Primary.TButton").pack(side=tk.RIGHT)
        
        tree_frame = tk.Frame(parent, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        
        cols = ("Nome", "File Mappa", "Flusso", "Iniziale", "Descrizione")
        self.tree_scenes = ttk.Treeview(tree_frame, columns=cols, show="headings", height=5)
        self.tree_scenes.heading("Nome", text=_t("camp_scenes_name_lbl", default="Nome Scena"))
        self.tree_scenes.heading("File Mappa", text=_t("camp_scenes_map_lbl", default="File Mappa (.json)"))
        self.tree_scenes.heading("Flusso", text="Sotto-flusso")
        self.tree_scenes.heading("Iniziale", text=_t("camp_scenes_start_col", default="Partenza"))
        self.tree_scenes.heading("Descrizione", text=_t("camp_scenes_desc_lbl", default="Descrizione / Note"))
        
        self.tree_scenes.column("Nome", width=160)
        self.tree_scenes.column("File Mappa", width=170)
        self.tree_scenes.column("Flusso", width=130)
        self.tree_scenes.column("Iniziale", width=70, anchor="center")
        self.tree_scenes.column("Descrizione", width=250)
        
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_scenes.yview)
        self.tree_scenes.configure(yscrollcommand=sb.set)
        self.tree_scenes.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_scenes.bind("<Double-Button-1>", lambda e: self.open_selected_scene_flow())
        
        ctrl_row = tk.Frame(parent, bg=BG_COLOR)
        ctrl_row.pack(fill=tk.X)
        ttk.Button(ctrl_row, text="↳ Apri Flusso Scena", command=self.open_selected_scene_flow, style="Gold.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_scenes_btn_set_start", default="★ Imposta come Mappa Iniziale"), command=self.set_starting_map, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_scenes_btn_edit", default="✏️ Modifica Scena"), command=self.edit_scene_dialog, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_scenes_btn_del", default="🗑️ Rimuovi Scena"), command=self.remove_scene, style="Danger.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_scenes_btn_open_map_ed", default="🗺️ Apri Editor Mappe"), command=self.open_map_editor, style="Info.TButton").pack(side=tk.RIGHT)
        
        self.refresh_scenes()

    def refresh_scenes(self):
        from common.campaign_script import summarize_subflow, get_scene_subflow_graph
        for item in self.tree_scenes.get_children():
            self.tree_scenes.delete(item)
        for idx, sc in enumerate(self.campaign.scenes):
            is_start = "★ SÌ" if sc.get("map_file") == self.campaign.starting_map_file else ""
            sub_txt = summarize_subflow(get_scene_subflow_graph(sc)).get("summary_text", "")
            self.tree_scenes.insert("", tk.END, iid=str(idx), values=(
                sc.get("name", "Scena"),
                sc.get("map_file", ""),
                sub_txt,
                is_start,
                sc.get("description", "")
            ))

    def open_selected_scene_flow(self):
        sel = self.tree_scenes.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self.campaign.scenes) and hasattr(self, "studio_frame") and self.studio_frame:
            sc_name = self.campaign.scenes[idx].get("name", "")
            if sc_name:
                self.studio_frame.enter_scene(sc_name)

    def assign_map_to_scene_name(self, scene_name: str):
        """Apre il selettore file mappa JSON per associarlo alla scena indicata."""
        map_file = filedialog.askopenfilename(
            title=f"Seleziona mappa JSON per '{scene_name}'",
            initialdir=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "maps")),
            filetypes=[("Mappe JSON", "*.json"), ("Tutti i file", "*.*")],
            parent=self
        )
        if not map_file:
            return
        proj_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        try:
            rel_map = os.path.relpath(map_file, proj_root).replace("\\", "/")
        except Exception:
            rel_map = map_file
        sc = self.campaign.ensure_scene_entry(scene_name, map_file=rel_map)
        sc["map_file"] = rel_map
        if hasattr(self, "studio_frame") and self.studio_frame:
            from common.campaign_script import FlowGraph
            raw_fg = getattr(self.campaign, "flow_graph", None)
            if isinstance(raw_fg, dict) and raw_fg.get("nodes"):
                fg = FlowGraph.from_dict(raw_fg)
                sn = fg.get_node_by_title(scene_name)
                if sn:
                    sn.data["map_file"] = rel_map
                    self.campaign.flow_graph = fg.to_dict()
                    if self.studio_frame.active_scene_name is None:
                        self.studio_frame._load_active_level_into_views(sync_campaign=True)
                    else:
                        self.studio_frame._update_level_chrome()
        self.refresh_scenes()

    def add_scene_dialog(self):
        name = simpledialog.askstring("Nuova Scena", "Nome identificativo della scena (es. 'Taverna del Cinghiale'):", parent=self)
        if not name or not name.strip(): return
        
        map_file = filedialog.askopenfilename(
            title="Seleziona file mappa JSON",
            initialdir=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "maps")),
            filetypes=[("Mappe JSON", "*.json"), ("Tutti i file", "*.*")],
            parent=self
        )
        if not map_file: return
        
        # Relativizza il percorso se possibile
        proj_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        try:
            rel_map = os.path.relpath(map_file, proj_root).replace("\\", "/")
        except Exception:
            rel_map = map_file
            
        desc = simpledialog.askstring("Descrizione", "Note della scena per il DM:", initialvalue="", parent=self) or ""
        self.campaign.add_scene(name.strip(), rel_map, desc.strip())
        self._sync_macro_after_scene_list_change()

    def edit_scene_dialog(self):
        sel = self.tree_scenes.selection()
        if not sel: return
        idx = int(sel[0])
        sc = self.campaign.scenes[idx]
        old_name = sc.get("name", "")
        new_name = simpledialog.askstring("Modifica Scena", "Nome della scena:", initialvalue=old_name, parent=self)
        if not new_name or not new_name.strip(): return
        new_desc = simpledialog.askstring("Descrizione", "Descrizione:", initialvalue=sc.get("description"), parent=self) or ""
        new_clean = new_name.strip()
        sc["name"] = new_clean
        sc["description"] = new_desc.strip()

        # Propaga eventuale rinomina ai nodi del FlowGraph macro e ai sotto-flussi delle altre scene
        if old_name and new_clean != old_name:
            old_low = old_name.strip().lower()
            from common.campaign_script import FlowGraph, get_scene_subflow_graph, save_scene_subflow
            raw_fg = getattr(self.campaign, "flow_graph", None)
            if isinstance(raw_fg, dict) and raw_fg.get("nodes"):
                fg = FlowGraph.from_dict(raw_fg)
                changed_fg = False
                for n in fg.nodes.values():
                    if n.node_type == "scene" and n.title.strip().lower() == old_low:
                        n.title = new_clean
                        changed_fg = True
                if changed_fg:
                    self.campaign.flow_graph = fg.to_dict()
            for other_sc in getattr(self.campaign, "scenes", []) or []:
                sub_g = get_scene_subflow_graph(other_sc)
                sub_changed = False
                for n in sub_g.nodes.values():
                    if n.node_type == "exit" and str(n.data.get("target_scene", "")).strip().lower() == old_low:
                        n.data["target_scene"] = new_clean
                        sub_changed = True
                if sub_changed:
                    save_scene_subflow(other_sc, sub_g)

        if hasattr(self, "studio_frame") and self.studio_frame and self.studio_frame.active_scene_name == old_name:
            self.studio_frame.active_scene_name = sc["name"]
            self.studio_frame._update_level_chrome()
        self._sync_macro_after_scene_list_change()

    def set_starting_map(self):
        sel = self.tree_scenes.selection()
        if not sel: return
        idx = int(sel[0])
        sc = self.campaign.scenes[idx]
        self.campaign.starting_map_file = sc.get("map_file")
        self.refresh_scenes()
        messagebox.showinfo("Mappa Iniziale", f"'{sc.get('name')}' impostata come mappa di partenza della campagna!", parent=self)

    def remove_scene(self):
        sel = self.tree_scenes.selection()
        if not sel: return
        idx = int(sel[0])
        removed = self.campaign.scenes.pop(idx)
        rem_name = str(removed.get("name", "")).strip().lower()
        from common.campaign_script import FlowGraph
        raw_fg = getattr(self.campaign, "flow_graph", None)
        if rem_name and isinstance(raw_fg, dict) and raw_fg.get("nodes"):
            fg = FlowGraph.from_dict(raw_fg)
            rm_ids = [nid for nid, n in fg.nodes.items() if n.node_type == "scene" and n.title.strip().lower() == rem_name]
            for nid in rm_ids:
                del fg.nodes[nid]
            fg.edges = [e for e in fg.edges if e.from_id not in rm_ids and e.to_id not in rm_ids]
            self.campaign.flow_graph = fg.to_dict()
        if hasattr(self, "studio_frame") and self.studio_frame:
            if self.studio_frame.active_scene_name and self.studio_frame.active_scene_name.lower() == rem_name:
                self.studio_frame.active_scene_name = None
            self.studio_frame._load_active_level_into_views(sync_campaign=True)
        self.refresh_scenes()

    def open_map_editor(self):
        try:
            from server.map_editor import MapEditorWindow
            MapEditorWindow(self)
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire l'editor mappe: {e}", parent=self)

    # -------------------------------------------------------------
    # TAB 3: INCONTRI PREPARATI
    # -------------------------------------------------------------
    def build_tab_encounters(self, parent):
        top_row = tk.Frame(parent, bg=BG_COLOR)
        top_row.pack(fill=tk.X, pady=(0, 8))
        
        tk.Label(top_row, text=_t("camp_enc_list_title", default="Incontri e Battaglie Preparate"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        ttk.Button(top_row, text=_t("camp_enc_btn_new", default="+ Nuovo Incontro"), command=self.add_encounter_dialog, style="Primary.TButton").pack(side=tk.RIGHT)
        
        tree_frame = tk.Frame(parent, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        
        cols = ("Nome", "Atto / Capitolo", "N. Mostri", "Dettaglio Mostri", "Descrizione")
        self.tree_enc = ttk.Treeview(tree_frame, columns=cols, show="headings", height=5)
        self.tree_enc.heading("Nome", text=_t("camp_enc_col_name", default="Nome Incontro"))
        self.tree_enc.heading("Atto / Capitolo", text=_t("camp_enc_col_act", default="Atto"))
        self.tree_enc.heading("N. Mostri", text=_t("camp_enc_col_monsters", default="Mostri"))
        self.tree_enc.heading("Dettaglio Mostri", text=_t("camp_enc_col_comp", default="Composizione"))
        self.tree_enc.heading("Descrizione", text=_t("camp_enc_col_desc", default="Note Tattiche"))
        
        self.tree_enc.column("Nome", width=180)
        self.tree_enc.column("Atto / Capitolo", width=110)
        self.tree_enc.column("N. Mostri", width=70, anchor="center")
        self.tree_enc.column("Dettaglio Mostri", width=250)
        self.tree_enc.column("Descrizione", width=240)
        
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_enc.yview)
        self.tree_enc.configure(yscrollcommand=sb.set)
        self.tree_enc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_enc.bind("<Double-Button-1>", lambda e: self.edit_encounter_dialog())
        
        ctrl_row = tk.Frame(parent, bg=BG_COLOR)
        ctrl_row.pack(fill=tk.X)
        ttk.Button(ctrl_row, text=_t("camp_btn_inject_flow", default="➕ Inserisci nella Scena"), command=self.inject_selected_encounter_to_flow, style="Gold.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_enc_btn_edit", default="✏️ Modifica Incontro"), command=self.edit_encounter_dialog, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_enc_btn_del", default="🗑️ Rimuovi Incontro"), command=self.remove_encounter, style="Danger.TButton").pack(side=tk.LEFT, padx=(0, 6))
        
        if self.game_state:
            ttk.Button(ctrl_row, text=_t("camp_enc_btn_deploy", default="⚡ Schiera Subito sulla Mappa"), command=self.deploy_selected_encounter, style="Gold.TButton").pack(side=tk.RIGHT)
            
        self.refresh_encounters()

    def inject_selected_encounter_to_flow(self):
        sel = self.tree_enc.selection()
        if not sel or not hasattr(self, "studio_frame"):
            return
        idx = int(sel[0])
        enc = self.campaign.encounters[idx]
        monsters = [
            {
                "qty": int(m.get("qty", m.get("count", m.get("quantity", 1)))),
                "name": m.get("name", "Mostro"),
            }
            for m in enc.get("monsters", [])
        ]
        node_data: Dict[str, Any] = {}
        if monsters:
            node_data["monsters"] = monsters
        if enc.get("description"):
            node_data["read_aloud"] = enc["description"]
        if enc.get("loot"):
            node_data["loot"] = enc["loot"]
        self.studio_frame.inject_entity_into_scene(
            "encounter", enc.get("name", "Incontro"), node_data, target_scene_name=enc.get("scene")
        )

    def edit_encounter_by_name(self, name: str):
        target = str(name or "").strip().lower()
        found_idx = None
        for idx, enc in enumerate(self.campaign.encounters):
            if enc.get("name", "").strip().lower() == target:
                found_idx = idx
                break
        if found_idx is None:
            self.campaign.add_encounter(name, [])
            found_idx = len(self.campaign.encounters) - 1
            self.refresh_encounters()
        self.tree_enc.selection_set(str(found_idx))
        self.edit_encounter_dialog()

    def refresh_encounters(self):
        for item in self.tree_enc.get_children():
            self.tree_enc.delete(item)
        for idx, enc in enumerate(self.campaign.encounters):
            monsters = enc.get("monsters", [])
            def _mq(mon):
                try: return max(1, int(mon.get("qty", mon.get("count", mon.get("quantity", 1))) or 1))
                except (ValueError, TypeError): return 1
            tot_count = sum(_mq(m) for m in monsters)
            summary = ", ".join(f"{m.get('name')} (x{_mq(m)})" for m in monsters[:3])
            if len(monsters) > 3: summary += f" + altri {len(monsters)-3}"
            self.tree_enc.insert("", tk.END, iid=str(idx), values=(
                enc.get("name", "Incontro"),
                enc.get("act", "Atto 1"),
                str(tot_count),
                summary,
                enc.get("description", "")
            ))

    def add_encounter_dialog(self):
        def on_saved(data):
            self.campaign.encounters.append(data)
            self.refresh_encounters()
        dlg = CampaignEncounterDialog(self, on_save_callback=on_saved)
        dlg.wait_window()

    def edit_encounter_dialog(self):
        sel = self.tree_enc.selection()
        if not sel: return
        idx = int(sel[0])
        def on_saved(data):
            self.campaign.encounters[idx] = data
            self.refresh_encounters()
        dlg = CampaignEncounterDialog(self, encounter_data=self.campaign.encounters[idx], on_save_callback=on_saved)
        dlg.wait_window()

    def remove_encounter(self):
        sel = self.tree_enc.selection()
        if not sel: return
        idx = int(sel[0])
        self.campaign.encounters.pop(idx)
        self.refresh_encounters()

    def deploy_selected_encounter(self):
        sel = self.tree_enc.selection()
        if not sel: return
        idx = int(sel[0])
        enc = self.campaign.encounters[idx]
        monsters = enc.get("monsters", [])
        if not monsters:
            messagebox.showwarning("Incontro Vuoto", "Questo incontro non contiene mostri.", parent=self)
            return
            
        added = []
        for m in monsters:
            try:
                qty_val = max(1, int(m.get("qty", m.get("count", m.get("quantity", 1))) or 1))
            except (ValueError, TypeError):
                qty_val = 1
            for i in range(qty_val):
                name = m.get("name", "Mostro")
                if qty_val > 1:
                    name = f"{name} {i+1}"
                # Evita duplicati di nome
                base_name = name
                cnt = 1
                while self.game_state.find_player(name):
                    cnt += 1
                    name = f"{base_name} ({cnt})"
                    
                sheet_src = m.get("sheet") if isinstance(m.get("sheet"), dict) else {}
                npc = Player(name=name)
                raw_hp = m.get("hp", sheet_src.get("hp_max", sheet_src.get("hp", 15)))
                try:
                    hp_int = max(1, int(raw_hp))
                except (ValueError, TypeError):
                    hp_int = 15
                npc.hp = hp_int
                npc.max_hp = hp_int
                raw_attrs = m.get("attributes") or sheet_src.get("attributes")
                attrs = extract_and_normalize_attributes(raw_attrs, m.get("name", name))
                dex_val = attrs.get("DES", 10)
                init_val = m.get("initiative", sheet_src.get("initiative"))
                npc.initiative = int(init_val) if init_val is not None else (dex_val - 10) // 2
                npc.initiative_bonus = npc.initiative
                ac = normalize_ac_value(m.get("ac", m.get("armor_class", sheet_src.get("ac", sheet_src.get("armor_class", 10)))))
                npc.ac = ac
                npc.is_npc = True
                speed_val, speed_disp, speed_unit = normalize_speed_value(m.get("speed", sheet_src.get("speed", 30)))
                npc.speed = speed_val
                npc.speed_unit = speed_unit
                actions_list = m.get("actions") if m.get("actions") else sheet_src.get("actions", [])
                features_list = m.get("features") if m.get("features") else (sheet_src.get("features") or sheet_src.get("special_abilities", []))
                npc.full_sheet = dict(sheet_src)
                npc.full_sheet.update({
                    "name": npc.name,
                    "char_class": sheet_src.get("char_class", "Mostro/NPC"),
                    "is_npc": True,
                    "level": sheet_src.get("level", 1),
                    "hp_current": npc.hp,
                    "hp_max": npc.max_hp,
                    "ac": ac,
                    "speed": speed_val,
                    "speed_display": speed_disp,
                    "speed_unit": speed_unit,
                    "attributes": attrs,
                    "cr": str(m.get("cr", sheet_src.get("cr", "1"))),
                    "actions": actions_list,
                    "features": features_list
                })
                self.game_state.add_player(npc)
                broadcast(self.game_state, make_player_joined(npc.to_dict()))
                added.append(npc.name)
                
        self.game_state._trigger_gui_update()
        broadcast(self.game_state, make_chat_broadcast("DM", f"⚡ Incontro '{enc.get('name')}' schierato sulla mappa! ({len(added)} creature)"))
        messagebox.showinfo("Incontro Schierato", f"Schierati con successo: {', '.join(added)}", parent=self)

    # -------------------------------------------------------------
    # TAB 4: MISSIONI & STORIA
    # -------------------------------------------------------------
    def build_tab_quests(self, parent):
        top_row = tk.Frame(parent, bg=BG_COLOR)
        top_row.pack(fill=tk.X, pady=(0, 8))
        
        tk.Label(top_row, text=_t("camp_quests_title", default="Registro Missioni della Campagna"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        ttk.Button(top_row, text=_t("camp_quests_btn_new", default="+ Nuova Missione"), command=self.add_quest_dialog, style="Primary.TButton").pack(side=tk.RIGHT)
        
        tree_frame = tk.Frame(parent, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        
        cols = ("Titolo", "Capitolo", "Ricompensa XP", "Ricompensa MO", "Descrizione")
        self.tree_quests = ttk.Treeview(tree_frame, columns=cols, show="headings", height=5)
        self.tree_quests.heading("Titolo", text=_t("camp_quests_name_lbl", default="Titolo Missione"))
        self.tree_quests.heading("Capitolo", text=_t("camp_quests_act_col", default="Capitolo / Atto"))
        self.tree_quests.heading("Ricompensa XP", text=_t("camp_quests_xp_lbl", default="XP"))
        self.tree_quests.heading("Ricompensa MO", text=_t("camp_quests_gp_col", default="Monete Oro"))
        self.tree_quests.heading("Descrizione", text=_t("camp_quests_desc_lbl", default="Obiettivi e Dettagli"))
        
        self.tree_quests.column("Titolo", width=200)
        self.tree_quests.column("Capitolo", width=120)
        self.tree_quests.column("Ricompensa XP", width=80, anchor="center")
        self.tree_quests.column("Ricompensa MO", width=90, anchor="center")
        self.tree_quests.column("Descrizione", width=340)
        
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_quests.yview)
        self.tree_quests.configure(yscrollcommand=sb.set)
        self.tree_quests.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_quests.bind("<Double-Button-1>", lambda e: self.edit_quest_dialog())
        
        ctrl_row = tk.Frame(parent, bg=BG_COLOR)
        ctrl_row.pack(fill=tk.X)
        ttk.Button(ctrl_row, text=_t("camp_btn_inject_flow", default="➕ Inserisci nella Scena"), command=self.inject_selected_quest_to_flow, style="Gold.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_quests_btn_edit", default="✏️ Modifica Missione"), command=self.edit_quest_dialog, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_quests_btn_del", default="🗑️ Rimuovi Missione"), command=self.remove_quest, style="Danger.TButton").pack(side=tk.LEFT, padx=(0, 6))
        
        self.refresh_quests()

    def inject_selected_quest_to_flow(self):
        sel = self.tree_quests.selection()
        if not sel or not hasattr(self, "studio_frame"):
            return
        idx = int(sel[0])
        q = self.campaign.quests[idx]
        node_data: Dict[str, Any] = {}
        if q.get("description"):
            node_data["read_aloud"] = q["description"]
        if q.get("objectives"):
            node_data["objectives"] = list(q["objectives"])
        rew = q.get("rewards")
        if isinstance(rew, dict) and rew.get("xp"):
            node_data["xp"] = rew["xp"]
        self.studio_frame.inject_entity_into_scene(
            "quest", q.get("title", "Missione"), node_data, target_scene_name=q.get("scene")
        )

    def refresh_quests(self):
        for item in self.tree_quests.get_children():
            self.tree_quests.delete(item)
        for idx, q in enumerate(self.campaign.quests):
            rew = q.get("rewards", {})
            if isinstance(rew, dict):
                xp_val = str(rew.get("xp", q.get("xp", 100)))
                gp_val = str(rew.get("gp", 25))
            else:
                xp_val = str(q.get("xp", 100))
                gp_val = str(rew) if rew else "0"
            self.tree_quests.insert("", tk.END, iid=str(idx), values=(
                q.get("title", "Missione"),
                q.get("chapter", q.get("act", "Atto 1")),
                xp_val,
                gp_val,
                q.get("description", "")
            ))

    def _open_quest_form_dialog(self, title_win: str, initial: Optional[dict] = None) -> Optional[dict]:
        """Dialogo modale unificato per Creazione/Modifica Quest (Annulla lascia l'originale intatto)."""
        init = dict(initial or {})
        init_rewards = init.get("rewards") if isinstance(init.get("rewards"), dict) else {}
        dlg = tk.Toplevel(self)
        dlg.title(title_win)
        dlg.minsize(460, 340)
        dlg.transient(self)
        dlg.grab_set()
        apply_modern_window_style(dlg)
        dlg.configure(bg=BG_COLOR)

        frm = tk.Frame(dlg, bg=BG_COLOR, padx=14, pady=12)
        frm.pack(fill=tk.BOTH, expand=True)

        tk.Label(frm, text="Titolo Missione *", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_title = ttk.Entry(frm)
        ent_title.pack(fill=tk.X, pady=(2, 8))
        ent_title.insert(0, str(init.get("title", "") or ""))

        row_meta = tk.Frame(frm, bg=BG_COLOR)
        row_meta.pack(fill=tk.X, pady=(0, 8))
        col_c = tk.Frame(row_meta, bg=BG_COLOR)
        col_c.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        tk.Label(col_c, text="Capitolo / Atto", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_chap = ttk.Entry(col_c)
        ent_chap.pack(fill=tk.X, pady=(2, 0))
        ent_chap.insert(0, str(init.get("chapter", init.get("act", "Atto 1")) or "Atto 1"))

        col_xp = tk.Frame(row_meta, bg=BG_COLOR)
        col_xp.pack(side=tk.LEFT, padx=(0, 6))
        tk.Label(col_xp, text="XP", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_xp = ttk.Entry(col_xp, width=8)
        ent_xp.pack(pady=(2, 0))
        ent_xp.insert(0, str(init_rewards.get("xp", init.get("xp", 150)) or 0))

        col_gp = tk.Frame(row_meta, bg=BG_COLOR)
        col_gp.pack(side=tk.LEFT)
        tk.Label(col_gp, text="MO", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_gp = ttk.Entry(col_gp, width=8)
        ent_gp.pack(pady=(2, 0))
        ent_gp.insert(0, str(init_rewards.get("gp", init.get("gp", 50)) or 0))

        tk.Label(frm, text="Descrizione / Obiettivi", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        txt_desc = scrolledtext.ScrolledText(frm, height=6, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD)
        txt_desc.pack(fill=tk.BOTH, expand=True, pady=(2, 10))
        txt_desc.insert("1.0", str(init.get("description", "") or ""))

        result = {"data": None}

        def _confirm():
            t_val = ent_title.get().strip()
            if not t_val:
                messagebox.showwarning("Titolo mancante", "Inserisci un titolo per la missione.", parent=dlg)
                return
            try:
                xp_val = max(0, int(ent_xp.get().strip() or 0))
            except ValueError:
                xp_val = 0
            try:
                gp_val = max(0, int(ent_gp.get().strip() or 0))
            except ValueError:
                gp_val = 0
            result["data"] = {
                "title": t_val,
                "chapter": ent_chap.get().strip() or "Atto 1",
                "description": txt_desc.get("1.0", tk.END).strip(),
                "rewards": {"xp": xp_val, "gp": gp_val},
            }
            dlg.destroy()

        bbar = tk.Frame(frm, bg=BG_COLOR)
        bbar.pack(fill=tk.X)
        ttk.Button(bbar, text="Annulla", command=dlg.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bbar, text="💾 Salva", style="Primary.TButton", command=_confirm).pack(side=tk.RIGHT)
        ent_title.focus_set()
        self.wait_window(dlg)
        return result["data"]

    def add_quest_dialog(self):
        payload = self._open_quest_form_dialog("Nuova Missione")
        if not payload:
            return
        self.campaign.add_quest(payload["title"], payload["description"], payload["chapter"], payload["rewards"])
        self.refresh_quests()

    def edit_quest_dialog(self):
        sel = self.tree_quests.selection()
        if not sel: return
        idx = int(sel[0])
        q = self.campaign.quests[idx]
        payload = self._open_quest_form_dialog("Modifica Missione", initial=q)
        if not payload:
            return
        q["title"] = payload["title"]
        q["chapter"] = payload["chapter"]
        q["description"] = payload["description"]
        q["rewards"] = payload["rewards"]
        self.refresh_quests()

    def remove_quest(self):
        sel = self.tree_quests.selection()
        if not sel: return
        idx = int(sel[0])
        self.campaign.quests.pop(idx)
        self.refresh_quests()

    # -------------------------------------------------------------
    # TAB PNG & FAZIONI (Collassati nello Studio)
    # -------------------------------------------------------------
    def build_tab_npcs(self, parent):
        paned = tk.PanedWindow(parent, orient=tk.HORIZONTAL, bg=BG_COLOR, sashrelief="flat", sashwidth=5)
        paned.pack(fill=tk.BOTH, expand=True)

        # Pannello Sinistro: PNG Chiave
        npc_panel = tk.Frame(paned, bg=BG_COLOR)
        paned.add(npc_panel, minsize=340)

        top_row = tk.Frame(npc_panel, bg=BG_COLOR)
        top_row.pack(fill=tk.X, pady=(0, 6))
        
        tk.Label(top_row, text=_t("camp_npcs_title", default="Personaggi Non Giocanti (PNG) Chiave"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        btn_box = tk.Frame(top_row, bg=BG_COLOR)
        btn_box.pack(side=tk.RIGHT)
        ttk.Button(btn_box, text=_t("camp_handouts_btn_comp", default="📖 Aggiungi da Compendio..."), command=self.add_npc_from_compendium, style="Gold.TButton").pack(side=tk.RIGHT, padx=(4, 0))
        ttk.Button(btn_box, text=_t("camp_npcs_btn_new", default="+ Nuovo PNG Manuale"), command=self.add_npc_dialog, style="Primary.TButton").pack(side=tk.RIGHT)
        
        tree_frame = tk.Frame(npc_panel, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        
        cols = ("Nome", "Ruolo", "Fazione", "HP", "CA", "Note Private")
        self.tree_npcs = ttk.Treeview(tree_frame, columns=cols, show="headings", height=5)
        self.tree_npcs.heading("Nome", text=_t("camp_npcs_name_lbl", default="Nome PNG"))
        self.tree_npcs.heading("Ruolo", text=_t("camp_npcs_role_lbl", default="Ruolo / Professione"))
        self.tree_npcs.heading("Fazione", text=_t("camp_npcs_align_lbl", default="Fazione / Allineamento"))
        self.tree_npcs.heading("HP", text="HP")
        self.tree_npcs.heading("CA", text="CA")
        self.tree_npcs.heading("Note Private", text=_t("camp_npcs_notes_lbl", default="Note DM & Segreti"))
        
        self.tree_npcs.column("Nome", width=140)
        self.tree_npcs.column("Ruolo", width=120)
        self.tree_npcs.column("Fazione", width=110)
        self.tree_npcs.column("HP", width=45, anchor="center")
        self.tree_npcs.column("CA", width=45, anchor="center")
        self.tree_npcs.column("Note Private", width=180)
        
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_npcs.yview)
        self.tree_npcs.configure(yscrollcommand=sb.set)
        self.tree_npcs.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_npcs.bind("<Double-Button-1>", lambda e: self.edit_npc_dialog())
        
        ctrl_row = tk.Frame(npc_panel, bg=BG_COLOR)
        ctrl_row.pack(fill=tk.X)
        ttk.Button(ctrl_row, text=_t("camp_btn_inject_flow", default="➕ Inserisci nella Scena"), command=self.inject_selected_npc_to_flow, style="Gold.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_npcs_btn_edit", default="✏️ Modifica PNG"), command=self.edit_npc_dialog, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_npcs_btn_del", default="🗑️ Rimuovi PNG"), command=self.remove_npc, style="Danger.TButton").pack(side=tk.LEFT, padx=(0, 6))
        
        if self.game_state:
            ttk.Button(ctrl_row, text=_t("camp_npcs_btn_spawn", default="⚡ Spawna Token sulla Mappa"), command=self.spawn_selected_npc, style="Gold.TButton").pack(side=tk.RIGHT)
            
        self.refresh_npcs()

        # Pannello Destro: Fazioni & Organizzazioni
        fac_panel = tk.Frame(paned, bg=BG_COLOR)
        paned.add(fac_panel, minsize=250)

        f_top = tk.Frame(fac_panel, bg=BG_COLOR)
        f_top.pack(fill=tk.X, pady=(0, 6))
        tk.Label(f_top, text=_t("camp_factions_title", default="Fazioni & Organizzazioni"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        ttk.Button(f_top, text=_t("camp_factions_btn_new", default="+ Nuova Fazione"), command=self.add_faction_dialog, style="Primary.TButton").pack(side=tk.RIGHT)

        f_tree_frame = tk.Frame(fac_panel, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        f_tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        f_cols = ("Nome", "Allineamento", "Rep", "Descrizione")
        self.tree_factions = ttk.Treeview(f_tree_frame, columns=f_cols, show="headings", height=5)
        self.tree_factions.heading("Nome", text="Fazione")
        self.tree_factions.heading("Allineamento", text="Allineamento")
        self.tree_factions.heading("Rep", text="Rep")
        self.tree_factions.heading("Descrizione", text="Sede / Note")
        self.tree_factions.column("Nome", width=120)
        self.tree_factions.column("Allineamento", width=95)
        self.tree_factions.column("Rep", width=40, anchor="center")
        self.tree_factions.column("Descrizione", width=150)

        f_sb = ttk.Scrollbar(f_tree_frame, orient=tk.VERTICAL, command=self.tree_factions.yview)
        self.tree_factions.configure(yscrollcommand=f_sb.set)
        self.tree_factions.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        f_sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_factions.bind("<Double-Button-1>", lambda e: self.edit_faction_dialog())

        f_ctrl = tk.Frame(fac_panel, bg=BG_COLOR)
        f_ctrl.pack(fill=tk.X)
        ttk.Button(f_ctrl, text=_t("camp_factions_btn_edit", default="✏️ Modifica Fazione"), command=self.edit_faction_dialog, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(f_ctrl, text=_t("camp_factions_btn_del", default="🗑️ Rimuovi Fazione"), command=self.remove_faction, style="Danger.TButton").pack(side=tk.LEFT)

        self.refresh_factions()

    def refresh_factions(self):
        if not hasattr(self, "tree_factions"):
            return
        for item in self.tree_factions.get_children():
            self.tree_factions.delete(item)
        for idx, fac in enumerate(getattr(self.campaign, "factions", [])):
            if not isinstance(fac, dict):
                continue
            desc = fac.get("headquarters", "")
            if fac.get("description"):
                desc = f"{desc} • {fac['description']}".strip(" •")
            self.tree_factions.insert("", tk.END, iid=str(idx), values=(
                fac.get("name", "Fazione"),
                fac.get("alignment", "Neutrale"),
                str(fac.get("reputation", 0)),
                desc,
            ))

    def _open_faction_form_dialog(self, title_win: str, initial: Optional[dict] = None) -> Optional[dict]:
        """Dialogo modale unificato per Creazione/Modifica Fazione."""
        init = dict(initial or {})
        dlg = tk.Toplevel(self)
        dlg.title(title_win)
        dlg.minsize(450, 330)
        dlg.transient(self)
        dlg.grab_set()
        apply_modern_window_style(dlg)
        dlg.configure(bg=BG_COLOR)

        frm = tk.Frame(dlg, bg=BG_COLOR, padx=14, pady=12)
        frm.pack(fill=tk.BOTH, expand=True)

        tk.Label(frm, text="Nome Fazione / Gilda *", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_name = ttk.Entry(frm)
        ent_name.pack(fill=tk.X, pady=(2, 8))
        ent_name.insert(0, str(init.get("name", "") or ""))

        row_meta = tk.Frame(frm, bg=BG_COLOR)
        row_meta.pack(fill=tk.X, pady=(0, 8))
        col_a = tk.Frame(row_meta, bg=BG_COLOR)
        col_a.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        tk.Label(col_a, text="Allineamento", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_align = ttk.Entry(col_a)
        ent_align.pack(fill=tk.X, pady=(2, 0))
        ent_align.insert(0, str(init.get("alignment", "Neutrale") or "Neutrale"))

        col_rep = tk.Frame(row_meta, bg=BG_COLOR)
        col_rep.pack(side=tk.LEFT)
        tk.Label(col_rep, text="Reputazione (-5..+5)", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_rep = ttk.Entry(col_rep, width=10)
        ent_rep.pack(pady=(2, 0))
        ent_rep.insert(0, str(int(init.get("reputation", 0) or 0)))

        tk.Label(frm, text="Sede Principale / Scena", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_hq = ttk.Entry(frm)
        ent_hq.pack(fill=tk.X, pady=(2, 8))
        ent_hq.insert(0, str(init.get("headquarters", "") or ""))

        tk.Label(frm, text="Obiettivi, Alleati e Segreti", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        txt_desc = scrolledtext.ScrolledText(frm, height=5, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD)
        txt_desc.pack(fill=tk.BOTH, expand=True, pady=(2, 10))
        txt_desc.insert("1.0", str(init.get("description", "") or ""))

        result = {"data": None}

        def _confirm():
            n_val = ent_name.get().strip()
            if not n_val:
                messagebox.showwarning("Nome mancante", "Inserisci il nome della fazione.", parent=dlg)
                return
            try:
                rep_val = int(ent_rep.get().strip() or 0)
            except ValueError:
                rep_val = 0
            result["data"] = {
                "name": n_val,
                "alignment": ent_align.get().strip() or "Neutrale",
                "headquarters": ent_hq.get().strip(),
                "description": txt_desc.get("1.0", tk.END).strip(),
                "reputation": rep_val,
            }
            dlg.destroy()

        bbar = tk.Frame(frm, bg=BG_COLOR)
        bbar.pack(fill=tk.X)
        ttk.Button(bbar, text="Annulla", command=dlg.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bbar, text="💾 Salva", style="Primary.TButton", command=_confirm).pack(side=tk.RIGHT)
        ent_name.focus_set()
        self.wait_window(dlg)
        return result["data"]

    def add_faction_dialog(self):
        payload = self._open_faction_form_dialog("Nuova Fazione")
        if not payload:
            return
        self.campaign.add_faction(
            payload["name"],
            alignment=payload["alignment"],
            headquarters=payload["headquarters"],
            description=payload["description"],
            reputation=payload["reputation"],
        )
        self.refresh_factions()

    def edit_faction_dialog(self):
        sel = self.tree_factions.selection()
        if not sel:
            return
        idx = int(sel[0])
        fac = self.campaign.factions[idx]
        payload = self._open_faction_form_dialog("Modifica Fazione", initial=fac)
        if not payload:
            return
        fac["name"] = payload["name"]
        fac["alignment"] = payload["alignment"]
        fac["headquarters"] = payload["headquarters"]
        fac["description"] = payload["description"]
        fac["reputation"] = payload["reputation"]
        self.refresh_factions()

    def remove_faction(self):
        sel = self.tree_factions.selection()
        if not sel:
            return
        idx = int(sel[0])
        self.campaign.factions.pop(idx)
        self.refresh_factions()

    def inject_selected_npc_to_flow(self):
        sel = self.tree_npcs.selection()
        if not sel or not hasattr(self, "studio_frame"):
            return
        idx = int(sel[0])
        npc = self.campaign.npcs[idx]
        node_data: Dict[str, Any] = {}
        if npc.get("role"):
            node_data["role"] = npc["role"]
        if npc.get("alignment"):
            node_data["alignment"] = npc["alignment"]
        if npc.get("faction"):
            node_data["faction"] = npc["faction"]
        if npc.get("notes"):
            node_data["read_aloud"] = npc["notes"]
        self.studio_frame.inject_entity_into_scene(
            "npc", npc.get("name", "PNG"), node_data, target_scene_name=npc.get("scene")
        )

    def edit_npc_by_name(self, name: str):
        target = str(name or "").strip().lower()
        found_idx = None
        for idx, npc in enumerate(self.campaign.npcs):
            if npc.get("name", "").strip().lower() == target:
                found_idx = idx
                break
        if found_idx is None:
            self.campaign.add_npc(name=name, role="Comune")
            found_idx = len(self.campaign.npcs) - 1
            self.refresh_npcs()
        self.tree_npcs.selection_set(str(found_idx))
        self.edit_npc_dialog()

    def refresh_npcs(self):
        for item in self.tree_npcs.get_children():
            self.tree_npcs.delete(item)
        for idx, npc in enumerate(self.campaign.npcs):
            self.tree_npcs.insert("", tk.END, iid=str(idx), values=(
                npc.get("name", "PNG"),
                npc.get("role", "Comune"),
                npc.get("faction", "Neutrale"),
                str(npc.get("hp", 20)),
                str(npc.get("ac", 12)),
                npc.get("notes", "")
            ))

    def add_npc_dialog(self):
        try:
            from server.dm_dialogs import CustomNPCDialog
            def on_saved(npc_sheet):
                name = npc_sheet.get("name", "Nuovo PNG")
                role = npc_sheet.get("role", "Cittadino")
                faction = npc_sheet.get("faction", "Neutrale")
                hp = npc_sheet.get("hp", 20)
                ac = npc_sheet.get("ac", 12)
                notes = npc_sheet.get("notes", "")
                self.campaign.add_npc(
                    name=name,
                    role=role,
                    hp=hp,
                    ac=ac,
                    notes=notes,
                    faction=faction,
                    race=npc_sheet.get("race", "Umanoide"),
                    alignment=npc_sheet.get("alignment", "Neutrale"),
                    attributes=npc_sheet.get("attributes", {}),
                    strength=npc_sheet.get("strength", 10),
                    dexterity=npc_sheet.get("dexterity", 10),
                    constitution=npc_sheet.get("constitution", 10),
                    intelligence=npc_sheet.get("intelligence", 10),
                    wisdom=npc_sheet.get("wisdom", 10),
                    charisma=npc_sheet.get("charisma", 10),
                    initiative=npc_sheet.get("initiative", 0),
                    speed=npc_sheet.get("speed", 30),
                    cr=npc_sheet.get("cr", "1"),
                    xp=npc_sheet.get("xp", 50),
                    actions=npc_sheet.get("actions", ""),
                    equipment=npc_sheet.get("equipment", ""),
                    background=npc_sheet.get("background", ""),
                    sheet=npc_sheet,
                    avatar_b64=npc_sheet.get("avatar_b64", ""),
                    avatar_path=npc_sheet.get("avatar_path", "")
                )
                self.refresh_npcs()

            CustomNPCDialog(master=self, on_save_callback=on_saved)
        except Exception:
            name = simpledialog.askstring("Nuovo PNG", "Nome del PNG:", parent=self)
            if not name or not name.strip(): return
            role = simpledialog.askstring("Ruolo", "Ruolo o mestiere (es. 'Locandiere', 'Capoguardia'):", parent=self) or "Cittadino"
            faction = simpledialog.askstring("Fazione", "Fazione (Alleato, Nemico, Neutrale):", initialvalue="Neutrale", parent=self) or "Neutrale"
            hp = simpledialog.askinteger("HP", "Punti ferita:", initialvalue=20, minvalue=1, parent=self) or 20
            ac = simpledialog.askinteger("Classe Armatura", "CA:", initialvalue=12, minvalue=1, parent=self) or 12
            notes = simpledialog.askstring("Note DM", "Note DM, personalità e segreti:", parent=self) or ""
            self.campaign.add_npc(name.strip(), role.strip(), hp, ac, notes.strip(), faction.strip())
            self.refresh_npcs()

    def edit_npc_dialog(self):
        sel = self.tree_npcs.selection()
        if not sel:
            messagebox.showinfo("Seleziona PNG", "Seleziona prima un PNG dall'elenco per visualizzarne e modificarne la scheda.", parent=self)
            return
        idx = int(sel[0])
        npc = self.campaign.npcs[idx]
        try:
            from server.dm_dialogs import CustomNPCDialog
            def on_saved(npc_sheet):
                npc.update(npc_sheet)
                self.refresh_npcs()

            CustomNPCDialog(master=self, initial_data=npc, on_save_callback=on_saved)
        except Exception:
            name = simpledialog.askstring("Modifica PNG", "Nome:", initialvalue=npc.get("name"), parent=self)
            if not name: return
            npc["name"] = name.strip()
            npc["role"] = simpledialog.askstring("Ruolo", "Ruolo:", initialvalue=npc.get("role"), parent=self) or "Cittadino"
            npc["faction"] = simpledialog.askstring("Fazione", "Fazione:", initialvalue=npc.get("faction"), parent=self) or "Neutrale"
            npc["notes"] = simpledialog.askstring("Note DM", "Note:", initialvalue=npc.get("notes"), parent=self) or ""
            self.refresh_npcs()

    def remove_npc(self):
        sel = self.tree_npcs.selection()
        if not sel: return
        idx = int(sel[0])
        self.campaign.npcs.pop(idx)
        self.refresh_npcs()

    def spawn_selected_npc(self):
        sel = self.tree_npcs.selection()
        if not sel: return
        idx = int(sel[0])
        npc_data = self.campaign.npcs[idx]
        name = npc_data.get("name", "PNG")
        
        # Evita conflitti
        orig_name = name
        c = 1
        while self.game_state.find_player(name):
            c += 1
            name = f"{orig_name} ({c})"
            
        p = Player(name=name)
        p.hp = npc_data.get("hp", 20)
        p.max_hp = npc_data.get("hp", 20)
        p.is_party_member = (npc_data.get("faction") == "Alleato")
        p.is_companion = (npc_data.get("faction") == "Alleato")
        p.is_npc = not p.is_party_member
        attrs = extract_and_normalize_attributes(npc_data.get("attributes"), name)
        dex_val = attrs.get("DES", 10)
        p.initiative = npc_data.get("initiative") if npc_data.get("initiative") is not None else (dex_val - 10) // 2
        ac = normalize_ac_value(npc_data.get("ac", npc_data.get("armor_class", 10)))
        p.ac = ac
        speed_val, speed_disp, speed_unit = normalize_speed_value(npc_data.get("speed", 30))
        p.speed = speed_val
        p.speed_unit = speed_unit
        p.avatar_b64 = npc_data.get("avatar_b64") or (npc_data.get("sheet", {}).get("avatar_b64") if isinstance(npc_data.get("sheet"), dict) else None)
        p.full_sheet = {
            "name": p.name,
            "char_class": npc_data.get("role", "PNG"),
            "is_npc": p.is_npc,
            "level": 1,
            "hp_current": p.hp,
            "hp_max": p.max_hp,
            "ac": ac,
            "speed": speed_val,
            "speed_display": speed_disp,
            "speed_unit": speed_unit,
            "attributes": attrs,
            "actions": npc_data.get("actions", []),
            "features": npc_data.get("features", [])
        }
        self.game_state.add_player(p)
        broadcast(self.game_state, make_player_joined(p.to_dict()))
        self.game_state._trigger_gui_update()
        broadcast(self.game_state, make_chat_broadcast("DM", f"🎭 PNG '{name}' schierato sulla mappa."))
        messagebox.showinfo("PNG Schierato", f"PNG '{name}' aggiunto alla sessione!", parent=self)

    # -------------------------------------------------------------
    # TAB 6: HANDOUTS
    # -------------------------------------------------------------
    def build_tab_handouts(self, parent):
        top_row = tk.Frame(parent, bg=BG_COLOR)
        top_row.pack(fill=tk.X, pady=(0, 8))
        
        tk.Label(top_row, text=_t("camp_handouts_title", default="Handouts, Documenti e Indizi Grafici"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        btn_box = tk.Frame(top_row, bg=BG_COLOR)
        btn_box.pack(side=tk.RIGHT)
        ttk.Button(btn_box, text=_t("camp_handouts_btn_comp", default="📖 Aggiungi da Compendio..."), command=self.add_handout_from_compendium, style="Gold.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_box, text=_t("camp_handouts_btn_text", default="+ Handout Testuale"), command=self.add_text_handout, style="Primary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_box, text=_t("camp_handouts_btn_img", default="+ Handout Immagine"), command=self.add_image_handout, style="Primary.TButton").pack(side=tk.LEFT, padx=3)
        
        tree_frame = tk.Frame(parent, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        
        cols = ("Titolo", "Tipo", "Dettaglio / Contenuto")
        self.tree_handouts = ttk.Treeview(tree_frame, columns=cols, show="headings", height=5)
        self.tree_handouts.heading("Titolo", text=_t("camp_handouts_name_lbl", default="Titolo"))
        self.tree_handouts.heading("Tipo", text=_t("camp_handouts_type_col", default="Tipo"))
        self.tree_handouts.heading("Dettaglio / Contenuto", text=_t("camp_handouts_content_col", default="Contenuto o Percorso"))
        
        self.tree_handouts.column("Titolo", width=220)
        self.tree_handouts.column("Tipo", width=100, anchor="center")
        self.tree_handouts.column("Dettaglio / Contenuto", width=480)
        
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_handouts.yview)
        self.tree_handouts.configure(yscrollcommand=sb.set)
        self.tree_handouts.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_handouts.bind("<Double-Button-1>", lambda e: self.view_handout())
        
        ctrl_row = tk.Frame(parent, bg=BG_COLOR)
        ctrl_row.pack(fill=tk.X)
        ttk.Button(ctrl_row, text=_t("camp_btn_inject_flow", default="➕ Inserisci nella Scena"), command=self.inject_selected_handout_to_flow, style="Gold.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_handouts_btn_view", default="👁 Visualizza / Modifica"), command=self.view_handout, style="Dark.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ctrl_row, text=_t("camp_handouts_btn_del", default="🗑️ Rimuovi Handout"), command=self.remove_handout, style="Danger.TButton").pack(side=tk.LEFT, padx=(0, 6))
        
        if self.game_state:
            ttk.Button(ctrl_row, text=_t("camp_handouts_btn_reveal", default="📢 Rivela ai Giocatori Connessi"), command=self.broadcast_selected_handout, style="Gold.TButton").pack(side=tk.RIGHT)
            
        self.refresh_handouts()

    def inject_selected_handout_to_flow(self):
        sel = self.tree_handouts.selection()
        if not sel or not hasattr(self, "studio_frame"):
            return
        idx = int(sel[0])
        h = self.campaign.handouts[idx]
        node_data: Dict[str, Any] = {}
        txt = h.get("content") or h.get("description") or ""
        if txt:
            node_data["read_aloud"] = txt[:180]
        if h.get("image_path"):
            node_data["map_file"] = h["image_path"]
        self.studio_frame.inject_entity_into_scene(
            "lore", h.get("title", "Handout"), node_data, target_scene_name=h.get("scene")
        )

    def refresh_handouts(self):
        for item in self.tree_handouts.get_children():
            self.tree_handouts.delete(item)
        for idx, h in enumerate(self.campaign.handouts):
            t = "Immagine" if h.get("image_path") else "Testo"
            detail = h.get("image_path") if t == "Immagine" else (h.get("content", "")[:70] + "...")
            self.tree_handouts.insert("", tk.END, iid=str(idx), values=(
                h.get("title", "Handout"),
                t,
                detail
            ))

    def add_text_handout(self):
        title = simpledialog.askstring("Nuovo Handout Testuale", "Titolo del documento:", parent=self)
        if not title or not title.strip(): return
        
        # Finestra di input multiriga
        dlg = tk.Toplevel(self)
        dlg.title(f"Contenuto: {title}")
        dlg.minsize(500, 350)
        dlg.transient(self)
        dlg.grab_set()
        apply_modern_window_style(dlg)
        dlg.configure(bg=BG_COLOR)
        
        tk.Label(dlg, text=f"Scrivi il contenuto di '{title}':", font=FONT_BOLD, bg=BG_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=15, pady=(12, 4))
        txt = scrolledtext.ScrolledText(dlg, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD)
        txt.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))
        
        def save_h():
            content = txt.get("1.0", tk.END).strip()
            self.campaign.add_handout(title.strip(), content=content)
            self.refresh_handouts()
            dlg.destroy()
            
        b_box = tk.Frame(dlg, bg=BG_COLOR)
        b_box.pack(fill=tk.X, padx=15, pady=(0, 12))
        ttk.Button(b_box, text="Salva Handout", command=save_h, style="Success.TButton").pack(side=tk.RIGHT)
        ttk.Button(b_box, text=_t("btn_cancel", default="Annulla"), command=dlg.destroy).pack(side=tk.RIGHT, padx=6)

    def add_image_handout(self):
        title = simpledialog.askstring("Nuovo Handout Immagine", "Titolo dell'immagine:", parent=self)
        if not title or not title.strip(): return
        
        img_file = filedialog.askopenfilename(
            title="Seleziona Immagine Handout",
            filetypes=[("Immagini", "*.png;*.jpg;*.jpeg;*.gif;*.bmp"), ("Tutti i file", "*.*")],
            parent=self
        )
        if not img_file: return
        self.campaign.add_handout(title.strip(), image_path=img_file)
        self.refresh_handouts()

    def view_handout(self):
        sel = self.tree_handouts.selection()
        if not sel: return
        idx = int(sel[0])
        h = self.campaign.handouts[idx]
        
        dlg = tk.Toplevel(self)
        dlg.title(f"Handout: {h.get('title')}")
        dlg.minsize(500, 380)
        dlg.transient(self)
        dlg.grab_set()
        apply_modern_window_style(dlg)
        dlg.configure(bg=BG_COLOR)
        
        hdr = tk.Frame(dlg, bg=BG_COLOR)
        hdr.pack(fill=tk.X, padx=15, pady=(12, 6))
        tk.Label(hdr, text="Titolo:", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        ent_title = ttk.Entry(hdr)
        ent_title.pack(fill=tk.X, pady=(2, 0))
        ent_title.insert(0, str(h.get("title", "") or ""))
        
        txt = None
        if h.get("image_path"):
            tk.Label(dlg, text=f"File immagine: {h.get('image_path')}", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=15, pady=(0, 8))
        else:
            txt = scrolledtext.ScrolledText(dlg, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD)
            txt.insert("1.0", h.get("content", ""))
            txt.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 12))

        bbar = tk.Frame(dlg, bg=BG_COLOR)
        bbar.pack(fill=tk.X, padx=15, pady=(0, 12))

        def _save_handout():
            new_title = ent_title.get().strip()
            if new_title:
                h["title"] = new_title
            if txt is not None:
                h["content"] = txt.get("1.0", tk.END).strip()
            self.refresh_handouts()
            dlg.destroy()

        ttk.Button(bbar, text="Chiudi", command=dlg.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bbar, text="💾 Salva Modifiche", style="Primary.TButton", command=_save_handout).pack(side=tk.RIGHT)

    def remove_handout(self):
        sel = self.tree_handouts.selection()
        if not sel: return
        idx = int(sel[0])
        self.campaign.handouts.pop(idx)
        self.refresh_handouts()

    def broadcast_selected_handout(self):
        sel = self.tree_handouts.selection()
        if not sel: return
        idx = int(sel[0])
        h = self.campaign.handouts[idx]
        
        import base64
        title = h.get("title", "Documento")
        content = h.get("content")
        img_b64 = None
        img_path = h.get("image_path")
        if img_path and os.path.exists(img_path):
            try:
                with open(img_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode('utf-8')
            except Exception as e:
                print(f"[CAMPAIGN] Errore lettura immagine handout: {e}")

        h["is_revealed"] = True
        if self.game_state is not None:
            if not hasattr(self.game_state, "handouts") or not isinstance(self.game_state.handouts, list):
                self.game_state.handouts = []
            revealed_entry = {
                "title": title,
                "content": content or "",
                "image_b64": img_b64,
                "is_revealed": True,
            }
            existing_h = next((it for it in self.game_state.handouts if isinstance(it, dict) and it.get("title") == title), None)
            if existing_h is not None:
                existing_h.update(revealed_entry)
            else:
                self.game_state.handouts.append(revealed_entry)
                
        broadcast(self.game_state, make_handout_broadcast(title, img_b64, content))
        messagebox.showinfo("Handout Inviato", f"'{title}' condiviso con tutti i giocatori!", parent=self)

    # -------------------------------------------------------------
    # SALVATAGGIO & APPLICAZIONE
    # -------------------------------------------------------------
    def _on_title_changed(self, event=None):
        self._update_date_preview()
        if hasattr(self, "lbl_active_camp_badge") and self.lbl_active_camp_badge:
            t_val = self.ent_title.get().strip() or "Campagna Senza Nome"
            self.lbl_active_camp_badge.config(text=f"📜 {t_val}")
        if not getattr(self, "is_custom_folder_path", False):
            title = self.ent_title.get().strip()
            new_path = os.path.join(DEFAULT_CAMPAIGNS_DIR, slugify(title or "campagna"))
            if hasattr(self, "ent_folder_path"):
                self.ent_folder_path.delete(0, tk.END)
                self.ent_folder_path.insert(0, os.path.abspath(new_path))

    def _on_folder_path_typed(self, event=None):
        self.is_custom_folder_path = True

    def browse_campaign_folder(self):
        curr = self.ent_folder_path.get().strip() if hasattr(self, "ent_folder_path") else ""
        if not curr or not os.path.exists(curr):
            curr = DEFAULT_CAMPAIGNS_DIR
        selected = filedialog.askdirectory(
            title="Seleziona la cartella dove salvare la campagna",
            initialdir=curr,
            parent=self
        )
        if selected:
            selected_abs = os.path.abspath(selected)
            self.is_custom_folder_path = True
            if hasattr(self, "ent_folder_path"):
                self.ent_folder_path.delete(0, tk.END)
                self.ent_folder_path.insert(0, selected_abs)
            self.campaign.folder_path = selected_abs

    def sync_campaign_data(self):
        """Sincronizza le modifiche della UI nell'oggetto Campaign."""
        if hasattr(self, "txt_dm_notes"):
            cur_notes = self.txt_dm_notes.get("1.0", tk.END).strip()
            self.campaign.dm_notes = cur_notes
            self._last_synced_dm_notes = cur_notes
        if hasattr(self, "studio_frame") and self.studio_frame:
            try:
                self.studio_frame.save_all_levels()
            except Exception as e:
                print(f"[CAMPAIGN] Errore sync studio_frame: {e}")
        self.campaign.name = self.ent_title.get().strip() or "Campagna Senza Nome"
        self.campaign.level_range = self.ent_level.get().strip() or "1-3"
        self.campaign.start_weather = self.combo_weather.get() or "Sereno"
        try:
            self.campaign.start_date = {
                "year": int(self.sp_year.get()),
                "month": int(self.sp_month.get()),
                "day": int(self.sp_day.get()),
                "hour": int(self.sp_hour.get())
            }
        except ValueError:
            pass
        self.campaign.description = self.txt_synopsis.get("1.0", tk.END).strip()
        self._sync_dm_notes_bidirectional()
        if hasattr(self, "ent_folder_path"):
            custom_folder = self.ent_folder_path.get().strip()
            if custom_folder:
                self.campaign.folder_path = os.path.abspath(custom_folder)

    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not getattr(self, "is_fullscreen", False)
        try:
            top = self.winfo_toplevel()
            top.attributes("-fullscreen", self.is_fullscreen)
            if hasattr(self, "btn_fs"):
                self.btn_fs.config(text="🗗" if self.is_fullscreen else "⛶")
        except Exception:
            pass

    def exit_fullscreen(self, event=None):
        if getattr(self, "is_fullscreen", False):
            self.is_fullscreen = False
            try:
                top = self.winfo_toplevel()
                top.attributes("-fullscreen", False)
                if hasattr(self, "btn_fs"):
                    self.btn_fs.config(text="⛶")
            except Exception:
                pass

    def load_campaign_into_editor(self, camp: Campaign):
        """Carica un oggetto Campaign esistente nell'editor aggiornando tutte le schede e il Flow Studio."""
        if not camp:
            return
        self.campaign = camp
        if not self.campaign.starter_kit:
            from common.starter_equipment import DEFAULT_CAMPAIGN_STARTER_KIT
            self.campaign.starter_kit = [item.copy() for item in DEFAULT_CAMPAIGN_STARTER_KIT]

        self.title(f"D&D OmniCompanion • Preparazione Campagna: {self.campaign.name}")
        if hasattr(self, "lbl_active_camp_badge") and self.lbl_active_camp_badge:
            self.lbl_active_camp_badge.config(text=f"📜 {self.campaign.name}")

        if hasattr(self, "ent_title"):
            self.ent_title.delete(0, tk.END)
            self.ent_title.insert(0, self.campaign.name)

        init_folder = self.campaign.folder_path or os.path.join(DEFAULT_CAMPAIGNS_DIR, slugify(self.campaign.name))
        if hasattr(self, "ent_folder_path"):
            self.ent_folder_path.delete(0, tk.END)
            self.ent_folder_path.insert(0, os.path.abspath(init_folder))
        self.is_custom_folder_path = bool(
            self.campaign.folder_path
            and not os.path.abspath(self.campaign.folder_path).startswith(os.path.abspath(DEFAULT_CAMPAIGNS_DIR))
        )

        if hasattr(self, "ent_level"):
            self.ent_level.delete(0, tk.END)
            self.ent_level.insert(0, self.campaign.level_range or "1-3")

        if hasattr(self, "combo_weather"):
            self.combo_weather.set(self.campaign.start_weather or "Sereno")

        sdate = self.campaign.start_date or {}
        if hasattr(self, "sp_year"):
            self.sp_year.set(sdate.get("year", 1492))
        if hasattr(self, "sp_month"):
            self.sp_month.set(sdate.get("month", 1))
        if hasattr(self, "sp_day"):
            self.sp_day.set(sdate.get("day", 1))
        if hasattr(self, "sp_hour"):
            self.sp_hour.set(sdate.get("hour", 8))
        self._update_date_preview()

        if hasattr(self, "lbl_kit_count") and self.lbl_kit_count:
            self.lbl_kit_count.config(text=self._get_kit_summary_text())

        if hasattr(self, "txt_synopsis"):
            self.txt_synopsis.delete("1.0", tk.END)
            self.txt_synopsis.insert("1.0", self.campaign.description or "")

        if hasattr(self, "txt_dm_notes"):
            self.txt_dm_notes.delete("1.0", tk.END)
            self.txt_dm_notes.insert("1.0", self.campaign.dm_notes or "")
            self._last_synced_dm_notes = (self.campaign.dm_notes or "").strip()

        if hasattr(self, "studio_frame") and self.studio_frame:
            self.studio_frame.set_campaign(self.campaign)

        self.refresh_scenes()
        self.refresh_encounters()
        self.refresh_quests()
        self.refresh_npcs()
        self.refresh_factions()
        self.refresh_handouts()
        self._mark_clean()

    def load_campaign_dialog(self):
        """Apre il selettore campagne per caricare una campagna esistente (dalla libreria o da disco) nell'editor."""
        dlg_ref = {}
        def _on_picked(loaded_camp: Campaign):
            dlg = dlg_ref.get("dlg")
            if dlg:
                try:
                    dlg.grab_release()
                except Exception:
                    pass
                try:
                    dlg.destroy()
                except Exception:
                    pass
            self.load_campaign_into_editor(loaded_camp)

        dlg = CampaignSelectorDialog(
            self.winfo_toplevel(),
            on_select_callback=_on_picked,
            on_edit_callback=_on_picked,
            action_label="📂 Carica nell'Editor"
        )
        dlg_ref["dlg"] = dlg

    def save_campaign(self, silent: bool = False) -> bool:
        self.sync_campaign_data()
        try:
            target_dir = self.campaign.folder_path
            if hasattr(self, "ent_folder_path"):
                typed_dir = self.ent_folder_path.get().strip()
                if typed_dir:
                    target_dir = os.path.abspath(typed_dir)
            folder = self.campaign.save(target_folder=target_dir)
            if hasattr(self, "ent_folder_path"):
                self.ent_folder_path.delete(0, tk.END)
                self.ent_folder_path.insert(0, folder)
            self.title(f"D&D OmniCompanion • Preparazione Campagna: {self.campaign.name}")
            self._mark_clean()
            if not silent:
                messagebox.showinfo("Campagna Salvata", f"Campagna '{self.campaign.name}' salvata con successo in:\n{folder}", parent=self)
            if self.on_save_callback:
                self.on_save_callback(self.campaign)
            return True
        except Exception as e:
            messagebox.showerror("Errore Salvataggio", f"Impossibile salvare la campagna: {e}", parent=self)
            return False

    def save_campaign_as(self) -> bool:
        self.sync_campaign_data()
        initial_dir = self.campaign.folder_path or DEFAULT_CAMPAIGNS_DIR
        if not os.path.exists(initial_dir):
            initial_dir = DEFAULT_CAMPAIGNS_DIR
        selected = filedialog.askdirectory(
            title="Salva Campagna Con Nome - Seleziona Cartella di Destinazione",
            initialdir=initial_dir,
            parent=self
        )
        if not selected:
            return False
        try:
            selected_abs = os.path.abspath(selected)
            manifest_path = os.path.join(selected_abs, "campaign.json")
            if os.path.exists(manifest_path):
                if not messagebox.askyesno("Conferma Sovrascrittura", f"Nella cartella selezionata è già presente un file 'campaign.json':\n{selected_abs}\n\nVuoi sovrascriverlo con questa campagna?", parent=self):
                    return False
            folder = self.campaign.save(target_folder=selected_abs)
            self.is_custom_folder_path = True
            if hasattr(self, "ent_folder_path"):
                self.ent_folder_path.delete(0, tk.END)
                self.ent_folder_path.insert(0, folder)
            self.title(f"D&D OmniCompanion • Preparazione Campagna: {self.campaign.name}")
            self._mark_clean()
            messagebox.showinfo("Campagna Salvata", f"Campagna '{self.campaign.name}' salvata con successo in:\n{folder}", parent=self)
            if self.on_save_callback:
                self.on_save_callback(self.campaign)
            return True
        except Exception as e:
            messagebox.showerror("Errore Salvataggio", f"Impossibile salvare la campagna: {e}", parent=self)
            return False

    def launch_campaign_session(self):
        """Salva (se necessario o non ancora salvata su disco) e avvia direttamente la sessione DM."""
        if not self.on_launch_callback:
            return
        target_dir = self.campaign.folder_path
        manifest_exists = bool(target_dir and os.path.exists(os.path.join(target_dir, "campaign.json")))
        if self._has_unsaved_changes() or not manifest_exists:
            if not self.save_campaign(silent=True):
                return
        else:
            self.sync_campaign_data()
        self.on_launch_callback(self.campaign)

    # -------------------------------------------------------------
    # METODI IMPORTAZIONE DAL COMPENDIO 5E
    # -------------------------------------------------------------
    def _import_starter_kit_data(self, item_data: Dict[str, Any], category: str):
        name = item_data.get("name") or item_data.get("title", "Nuovo Oggetto")
        raw_cat = ""
        eq_cat = item_data.get("equipment_category")
        if isinstance(eq_cat, dict):
            raw_cat = eq_cat.get("name", "")
        elif isinstance(eq_cat, str):
            raw_cat = eq_cat
        if not raw_cat:
            raw_cat = item_data.get("type", category or "Equipaggiamento")

        cat_lower = (str(raw_cat) + " " + str(category)).lower()
        if "weapon" in cat_lower or "arma" in cat_lower:
            item_type = "Arma"
        elif "armor" in cat_lower or "armatura" in cat_lower:
            item_type = "Armatura"
        elif "shield" in cat_lower or "scudo" in cat_lower:
            item_type = "Scudo"
        elif "potion" in cat_lower or "pozione" in cat_lower or "consumab" in cat_lower:
            item_type = "Consumabile"
        elif "ammunition" in cat_lower or "munizion" in cat_lower:
            item_type = "Munizioni"
        elif "magic" in cat_lower or "magico" in cat_lower:
            item_type = "Magico"
        elif "tool" in cat_lower or "strument" in cat_lower:
            item_type = "Strumenti"
        else:
            item_type = "Equipaggiamento"

        try:
            weight = float(item_data.get("weight", 1.0) or 0.0)
        except (ValueError, TypeError):
            weight = 0.0

        desc_parts = []
        if item_data.get("damage"):
            dmg = item_data["damage"]
            dice = dmg.get("damage_dice", "")
            dtype = dmg.get("damage_type", {}).get("name", "") if isinstance(dmg.get("damage_type"), dict) else str(dmg.get("damage_type", ""))
            if dice:
                desc_parts.append(f"Danno: {dice} {dtype}".strip())
        if item_data.get("armor_class"):
            ac_info = item_data["armor_class"]
            base_ac = ac_info.get("base", 10) if isinstance(ac_info, dict) else ac_info
            desc_parts.append(f"CA: {base_ac}")
        if item_data.get("properties"):
            props = [p.get("name") for p in item_data["properties"] if isinstance(p, dict) and p.get("name")]
            if props:
                desc_parts.append(f"Proprietà: {', '.join(props)}")

        raw_desc = item_data.get("desc", "") or item_data.get("content", "")
        if isinstance(raw_desc, list):
            raw_desc = " ".join(str(d) for d in raw_desc)
        if raw_desc:
            desc_parts.append(str(raw_desc).strip())

        full_desc = " | ".join(desc_parts) if desc_parts else "Oggetto dal Compendio 5e"

        new_item = {
            "name": name,
            "type": item_type,
            "qty": 1,
            "weight": weight,
            "desc": full_desc
        }
        self.campaign.starter_kit.append(new_item)
        if hasattr(self, "lbl_kit_count") and self.lbl_kit_count:
            self.lbl_kit_count.config(text=self._get_kit_summary_text())

    def add_starter_kit_from_compendium(self):
        try:
            from server.compendium_ui import CompendiumDialog
            dlg = CompendiumDialog(
                self,
                on_import_callback=self._import_starter_kit_data,
                is_dm=True,
                initial_category="Equipaggiamento",
                action_label="➕ Aggiungi al Kit"
            )
            dlg.grab_set()
        except Exception as e:
            messagebox.showerror("Errore Compendio", f"Impossibile aprire il compendio: {e}", parent=self)

    def _import_npc_data(self, item_data: Dict[str, Any], category: str):
        name = item_data.get("name") or item_data.get("title", "PNG Compendio")
        orig_name = name
        cnt = 1
        while any(n.get("name") == name for n in self.campaign.npcs):
            cnt += 1
            name = f"{orig_name} ({cnt})"

        hp = item_data.get("hit_points", item_data.get("hp", 20))
        ac_val = item_data.get("armor_class", item_data.get("ac", 12))
        ac = normalize_ac_value(ac_val)

        role = item_data.get("type", "Creatura/PNG")
        if item_data.get("subtype"):
            role = f"{role} ({item_data.get('subtype')})"

        notes_parts = []
        align = item_data.get("alignment", "")
        if align:
            notes_parts.append(f"Allineamento: {align}")
        cr = item_data.get("challenge_rating", item_data.get("cr"))
        if cr is not None:
            notes_parts.append(f"Grado Sfida (CR): {cr}")
        senses = item_data.get("senses", "")
        if senses:
            notes_parts.append(f"Sensi: {senses}")
        langs = item_data.get("languages", "")
        if langs:
            notes_parts.append(f"Linguaggi: {langs}")

        acts = item_data.get("actions", [])
        if acts:
            act_names = [a.get("name") for a in acts if isinstance(a, dict) and a.get("name")]
            if act_names:
                notes_parts.append(f"Azioni: {', '.join(act_names[:5])}")

        notes_str = " | ".join(notes_parts)

        npc_entry = {
            "name": name,
            "role": role,
            "hp": hp,
            "ac": ac,
            "faction": "Neutrale",
            "notes": notes_str,
            "attributes": extract_and_normalize_attributes(item_data.get("attributes"), name),
            "actions": acts,
            "features": item_data.get("special_abilities", item_data.get("features", [])),
            "speed": item_data.get("speed", 30),
            "cr": str(cr or "1")
        }
        self.campaign.npcs.append(npc_entry)
        self.refresh_npcs()

    def add_npc_from_compendium(self):
        try:
            from server.compendium_ui import CompendiumDialog
            dlg = CompendiumDialog(
                self,
                on_import_callback=self._import_npc_data,
                is_dm=True,
                initial_category="Mostri",
                action_label="➕ Aggiungi ai PNG Campagna",
                monsters_only=True
            )
            dlg.grab_set()
        except Exception as e:
            messagebox.showerror("Errore Compendio", f"Impossibile aprire il compendio: {e}", parent=self)

    def _import_handout_data(self, item_data: Dict[str, Any], category: str):
        name = item_data.get("name") or item_data.get("title", "Documento Compendio")
        title = name
        c = 1
        while any(h.get("title") == title for h in self.campaign.handouts):
            c += 1
            title = f"{name} ({c})"

        lines = [f"📜 {title.upper()}", f"Categoria: {category}"]
        if item_data.get("type"):
            lines.append(f"Tipo: {item_data.get('type')}")
        if item_data.get("rarity"):
            lines.append(f"Rarità: {item_data.get('rarity')}")
        if item_data.get("level") is not None:
            lines.append(f"Livello: {item_data.get('level')}")
        if item_data.get("school"):
            sch = item_data['school'].get('name') if isinstance(item_data['school'], dict) else item_data['school']
            lines.append(f"Scuola: {sch}")
        if item_data.get("casting_time"):
            lines.append(f"Tempo di lancio: {item_data.get('casting_time')}")
        if item_data.get("range"):
            lines.append(f"Gittata: {item_data.get('range')}")
        if item_data.get("duration"):
            lines.append(f"Durata: {item_data.get('duration')}")
        if item_data.get("damage"):
            dmg = item_data["damage"]
            dice = dmg.get("damage_dice", "")
            dtype = dmg.get("damage_type", {}).get("name", "") if isinstance(dmg.get("damage_type"), dict) else str(dmg.get("damage_type", ""))
            if dice:
                lines.append(f"Danno: {dice} {dtype}".strip())
        if item_data.get("armor_class"):
            ac_info = item_data["armor_class"]
            base_ac = ac_info.get("base", 10) if isinstance(ac_info, dict) else ac_info
            lines.append(f"Classe Armatura: {base_ac}")

        if item_data.get("manual_name"):
            lines.insert(2, f"Fonte Manuale: {item_data.get('manual_name')} {item_data.get('page_ref', '')}".strip())
        desc = item_data.get("desc", "") or item_data.get("content", "")
        if isinstance(desc, list):
            desc = "\n\n".join(str(d) for d in desc)
        if desc:
            lines.append(f"\n{desc}")

        full_content = "\n".join(lines).strip()
        self.campaign.add_handout(title, content=full_content)
        self.refresh_handouts()

    def add_handout_from_compendium(self):
        try:
            from server.compendium_ui import CompendiumDialog
            dlg = CompendiumDialog(
                self,
                on_import_callback=self._import_handout_data,
                is_dm=True,
                initial_category="Oggetti Magici",
                action_label="➕ Aggiungi agli Handout"
            )
            dlg.grab_set()
        except Exception as e:
            messagebox.showerror("Errore Compendio", f"Impossibile aprire il compendio: {e}", parent=self)

    def open_global_compendium(self):
        try:
            from server.compendium_ui import CompendiumDialog
            def _on_global_imported(item_data, category):
                cat_lower = category.lower() if category else ""
                cur_tab = ""
                try:
                    cur_tab = self.notebook.tab(self.notebook.select(), "text")
                except Exception:
                    pass
                # Controlla anche la sottoscheda attiva nel drawer dello Studio unificato
                studio_sub_tab = ""
                if hasattr(self, "studio_frame") and hasattr(self.studio_frame, "entity_notebook"):
                    try:
                        studio_sub_tab = self.studio_frame.entity_notebook.tab(
                            self.studio_frame.entity_notebook.select(), "text"
                        )
                    except Exception:
                        pass
                effective_tab = (studio_sub_tab if ("flusso" in cur_tab.lower() or "flow" in cur_tab.lower()) else cur_tab) or cur_tab

                if "incontri" in effective_tab.lower() or "encounters" in effective_tab.lower() or ("mostri" in cat_lower and "png" not in effective_tab.lower()):
                    name = item_data.get("name", "Mostro")
                    hp = item_data.get("hit_points", 15)
                    dex = item_data.get("dexterity", 10)
                    init_mod = (dex - 10) // 2
                    xp = item_data.get("xp", 50)
                    if not self.campaign.encounters:
                        self.campaign.add_encounter("Incontro Compendio", [])
                    self.campaign.encounters[-1]["monsters"].append({
                        "name": name, "count": 1, "hp": hp, "initiative": init_mod, "xp": xp
                    })
                    self.refresh_encounters()
                    messagebox.showinfo("Incontro Aggiornato", f"'{name}' aggiunto all'ultimo incontro preparato!", parent=self)
                elif "png" in effective_tab.lower() or "npc" in effective_tab.lower():
                    self._import_npc_data(item_data, category)
                elif "handout" in effective_tab.lower() or "regole" in cat_lower:
                    self._import_handout_data(item_data, category)
                elif "generale" in effective_tab.lower() or "general" in effective_tab.lower() or any(k in cat_lower for k in ["equipaggiamento", "armi", "pozioni", "oggetti"]):
                    self._import_starter_kit_data(item_data, category)
                else:
                    self._import_handout_data(item_data, category)

            dlg = CompendiumDialog(self, on_import_callback=_on_global_imported, is_dm=True, action_label="➕ Importa nella Campagna")
            dlg.grab_set()
        except Exception as e:
            messagebox.showerror("Errore Compendio", f"Impossibile aprire il compendio: {e}", parent=self)

    def apply_to_running_game(self):
        if not self.game_state:
            return
        self.sync_campaign_data()
        self.campaign.apply_to_game_state(self.game_state)
        try:
            broadcast(self.game_state, make_game_state(self.game_state.get_state_dict(is_dm=False)))
        except Exception:
            pass
        if hasattr(self.game_state, "_trigger_gui_update"):
            self.game_state._trigger_gui_update()
        messagebox.showinfo("Applicato", f"La campagna '{self.campaign.name}' è ora attiva nella sessione corrente!", parent=self)


class CampaignEditorDialog(tk.Toplevel):
    """
    Finestra modale per l'Editor Campagne (retrocompatibile al 100%).
    Incapsula CampaignEditorFrame delegando metodi ed attributi.
    """
    def __init__(self, master, campaign: Optional[Campaign] = None, game_state: Optional[GameState] = None, on_save_callback: Optional[Callable] = None):
        super().__init__(master)
        c_name = campaign.name if campaign else "Nuova Campagna Avventura"
        self.title(f"D&D OmniCompanion • Preparazione Campagna: {c_name}")
        self.minsize(900, 600)
        try:
            sw = self.winfo_screenwidth() or 1280
            sh = self.winfo_screenheight() or 800
            self.geometry(f"{min(1140, max(900, sw - 40))}x{min(720, max(600, sh - 60))}")
        except Exception:
            self.geometry("980x660")
        self.transient(master)
        self.grab_set()
        apply_modern_window_style(self)
        self.configure(bg=BG_COLOR)

        self._frame_internal = CampaignEditorFrame(
            self,
            campaign=campaign,
            game_state=game_state,
            on_save_callback=on_save_callback,
            on_close_callback=self.destroy
        )
        self._frame_internal.pack(fill=tk.BOTH, expand=True)
        self._on_escape_close = self._frame_internal.close_editor
        self.protocol("WM_DELETE_WINDOW", self._frame_internal.close_editor)

    def toggle_fullscreen(self, event=None):
        if hasattr(self, "_frame_internal"):
            return self._frame_internal.toggle_fullscreen(event)

    def exit_fullscreen(self, event=None):
        if hasattr(self, "_frame_internal"):
            return self._frame_internal.exit_fullscreen(event)

    def destroy(self):
        try:
            super().destroy()
        except (tk.TclError, Exception):
            pass

    def __getattr__(self, name):
        if name in ("_tclCommands", "_w", "_name", "tk", "master", "children"):
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        if "_frame_internal" in self.__dict__ and hasattr(self.__dict__["_frame_internal"], name):
            return getattr(self.__dict__["_frame_internal"], name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __setattr__(self, name, value):
        if name in ("_frame_internal",) or "_frame_internal" not in self.__dict__:
            super().__setattr__(name, value)
        elif hasattr(self.__dict__["_frame_internal"], name):
            setattr(self.__dict__["_frame_internal"], name, value)
        else:
            super().__setattr__(name, value)


class CampaignSelectorFrame(tk.Frame):
    """Frame autonomo per la selezione e gestione delle campagne preparate."""
    def __init__(self, master, on_select_callback: Callable[[Campaign], None], on_edit_callback: Optional[Callable[[Campaign], None]] = None, on_close_callback: Optional[Callable[[], None]] = None, action_label: Optional[str] = None, **kwargs):
        super().__init__(master, bg=BG_COLOR, **kwargs)
        self.on_select_callback = on_select_callback
        self.on_edit_callback = on_edit_callback
        self.on_close_callback = on_close_callback
        self.action_label = action_label or _t("camp_sel_action_launch", default="🚀 Avvia Partita con Questa Campagna")
        
        self.available_campaigns: List[Dict[str, Any]] = []
        self.selected_campaign: Optional[Campaign] = None
        
        self.setup_ui()
        self.refresh_campaigns()

    def close_selector(self):
        if self.on_close_callback:
            self.on_close_callback()
        else:
            self.destroy()

    def setup_ui(self):
        container = tk.Frame(self, bg=BG_COLOR, padx=16, pady=14)
        container.pack(fill=tk.BOTH, expand=True)
        
        # Header Surface Bar
        hdr = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=8)
        hdr.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(
            hdr,
            text=_t("btn_back_to_menu", default="← Menu") if self.on_close_callback else _t("btn_close", default="✕ Chiudi"),
            command=self.close_selector,
            style="Dark.TButton"
        ).pack(side=tk.LEFT, padx=(0, 10))
        tk.Frame(hdr, bg=BORDER_COLOR, width=1).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10), pady=2)

        hdr_titles = tk.Frame(hdr, bg=SURFACE_COLOR)
        hdr_titles.pack(side=tk.LEFT)
        tk.Label(hdr_titles, text=_t("camp_sel_header_title", default="📚 Libreria Campagne Preparate"), font=("Georgia", 15, "bold"), bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w")
        tk.Label(hdr_titles, text=_t("camp_sel_header_sub", default="Seleziona una campagna esistente, preparane una nuova offline oppure modifica i contenuti"),
                 font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        
        # Main Split Frame
        main_split = tk.Frame(container, bg=BG_COLOR)
        main_split.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        main_split.columnconfigure(0, weight=1)
        main_split.columnconfigure(1, weight=1)
        main_split.rowconfigure(0, weight=1)
        
        # Left: Treeview elenco campagne
        left_card = tk.Frame(main_split, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=10)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        
        tk.Label(left_card, text=_t("camp_sel_list_title", default="Campagne Disponibili"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w", pady=(0, 6))
        
        tree_box = tk.Frame(left_card, bg=SURFACE_COLOR)
        tree_box.pack(fill=tk.BOTH, expand=True)
        
        cols = ("Nome", "Livello", "Scene", "Incontri", "Quest")
        self.tree_camps = ttk.Treeview(tree_box, columns=cols, show="headings", height=10)
        self.tree_camps.heading("Nome", text=_t("camp_sel_col_name", default="Nome Campagna"))
        self.tree_camps.heading("Livello", text=_t("camp_sel_col_level", default="Livello"))
        self.tree_camps.heading("Scene", text=_t("camp_sel_col_scenes", default="Scene"))
        self.tree_camps.heading("Incontri", text=_t("camp_sel_col_encounters", default="Incontri"))
        self.tree_camps.heading("Quest", text=_t("camp_sel_col_quests", default="Quest"))
        
        self.tree_camps.column("Nome", width=170)
        self.tree_camps.column("Livello", width=70, anchor="center")
        self.tree_camps.column("Scene", width=60, anchor="center")
        self.tree_camps.column("Incontri", width=65, anchor="center")
        self.tree_camps.column("Quest", width=60, anchor="center")
        
        sb = ttk.Scrollbar(tree_box, orient=tk.VERTICAL, command=self.tree_camps.yview)
        self.tree_camps.configure(yscrollcommand=sb.set)
        self.tree_camps.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.tree_camps.bind("<<TreeviewSelect>>", self.on_campaign_selected)
        self.tree_camps.bind("<Double-Button-1>", lambda e: self.confirm_and_play())
        
        l_btn_box = tk.Frame(left_card, bg=SURFACE_COLOR)
        l_btn_box.pack(fill=tk.X, pady=(8, 0))
        l_btn_box.columnconfigure(0, weight=1)
        l_btn_box.columnconfigure(1, weight=1)
        ttk.Button(l_btn_box, text=_t("camp_sel_btn_new", default="✨ + Nuova Campagna"), command=self.create_new_campaign, style="Primary.TButton").grid(row=0, column=0, sticky="ew", padx=(0, 3), pady=(0, 4))
        ttk.Button(l_btn_box, text=_t("camp_sel_btn_open_path", default="📂 Apri da Percorso..."), command=self.load_from_custom_path, style="Dark.TButton").grid(row=0, column=1, sticky="ew", padx=(3, 0), pady=(0, 4))
        ttk.Button(l_btn_box, text=_t("camp_sel_btn_refresh", default="🔄 Ricarica Elenco"), command=self.refresh_campaigns, style="Dark.TButton").grid(row=1, column=0, sticky="ew", padx=(0, 3))
        ttk.Button(l_btn_box, text=_t("camp_sel_btn_delete", default="🗑️ Elimina Selezionata"), command=self.delete_campaign, style="Danger.TButton").grid(row=1, column=1, sticky="ew", padx=(3, 0))
        
        # Right: Dettaglio / Anteprima
        right_card = tk.Frame(main_split, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=14, pady=12)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        
        self.lbl_det_title = tk.Label(right_card, text=_t("camp_sel_none_selected", default="Nessuna campagna selezionata"), font=("Georgia", 13, "bold"), bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_det_title.pack(anchor="w", pady=(0, 2))
        
        self.lbl_det_meta = tk.Label(right_card, text="", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED, justify="left")
        self.lbl_det_meta.pack(anchor="w", pady=(0, 8))
        
        tk.Label(right_card, text=_t("camp_sel_synopsis", default="Sinossi & Ambientazione:"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w")
        self.txt_det_desc = scrolledtext.ScrolledText(right_card, height=10, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_SMALL,
                                                     relief="flat", highlightbackground=BORDER_COLOR, highlightthickness=1, wrap=tk.WORD)
        self.txt_det_desc.pack(fill=tk.BOTH, expand=True, pady=(4, 10))
        self.txt_det_desc.configure(state=tk.DISABLED)
        
        r_act_box = tk.Frame(right_card, bg=SURFACE_COLOR)
        r_act_box.pack(fill=tk.X)
        ttk.Button(r_act_box, text=_t("camp_sel_btn_edit", default="✏️ Modifica nell'Editor Campagna"), command=self.edit_selected_campaign, style="Info.TButton").pack(fill=tk.X, pady=(0, 6))
        self.btn_play = ttk.Button(r_act_box, text=self.action_label, command=self.confirm_and_play, style="Gold.TButton")
        self.btn_play.pack(fill=tk.X)

    def refresh_campaigns(self):
        for it in self.tree_camps.get_children():
            self.tree_camps.delete(it)
        self.available_campaigns = get_available_campaigns()
        for idx, c_info in enumerate(self.available_campaigns):
            self.tree_camps.insert("", tk.END, iid=str(idx), values=(
                c_info.get("name", "Campagna"),
                c_info.get("level_range", "1-3"),
                str(c_info.get("scenes_count", 0)),
                str(c_info.get("encounters_count", 0)),
                str(c_info.get("quests_count", 0))
            ))
        if self.available_campaigns:
            self.tree_camps.selection_set("0")
            self.on_campaign_selected(None)

    def select_campaign_by_folder(self, folder_path: str) -> bool:
        """Seleziona una campagna nella lista corrispondente al percorso cartella indicato."""
        if not folder_path:
            return False
        target_abs = os.path.abspath(folder_path)
        for idx, c_info in enumerate(self.available_campaigns):
            c_folder = c_info.get("folder_path", "")
            if c_folder and os.path.abspath(c_folder) == target_abs:
                self.tree_camps.selection_set(str(idx))
                self.tree_camps.see(str(idx))
                self.on_campaign_selected(None)
                return True
        return False

    def on_campaign_selected(self, event):
        sel = self.tree_camps.selection()
        if not sel: return
        idx = int(sel[0])
        c_info = self.available_campaigns[idx]
        try:
            self.selected_campaign = Campaign.load(c_info["folder_path"])
            self.lbl_det_title.config(text=f"🏰 {self.selected_campaign.name}")
            sdate = self.selected_campaign.start_date or {}
            harptos_months = ["", "Hammer", "Alturiak", "Ches", "Tarsakh", "Mirtul", "Kythorn", "Flamerule", "Eleasis", "Eleint", "Marpenoth", "Uktar", "Nightal"]
            m_idx = sdate.get("month", 1)
            m_name = harptos_months[m_idx] if 1 <= m_idx <= 12 else f"Mese {m_idx}"
            date_str = f"📅 {sdate.get('day', 1)} {m_name} {sdate.get('year', 1492)} CV (Ore {sdate.get('hour', 8):02d}:00)"
            self.lbl_det_meta.config(
                text=f"Livello: {self.selected_campaign.level_range} | {date_str} | Meteo: {self.selected_campaign.start_weather}\n"
                     f"Scene: {len(self.selected_campaign.scenes)} | Incontri: {len(self.selected_campaign.encounters)} | "
                     f"Quest: {len(self.selected_campaign.quests)} | PNG: {len(self.selected_campaign.npcs)}"
            )
            self.txt_det_desc.configure(state=tk.NORMAL)
            self.txt_det_desc.delete("1.0", tk.END)
            self.txt_det_desc.insert("1.0", self.selected_campaign.description or "Nessuna descrizione specificata.")
            self.txt_det_desc.configure(state=tk.DISABLED)
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile leggere la campagna: {e}", parent=self)

    def load_from_custom_path(self):
        target = filedialog.askopenfilename(
            title="Seleziona file manifesto campaign.json",
            filetypes=[("Manifest Campagna", "campaign.json"), ("File JSON", "*.json"), ("Tutti i file", "*.*")],
            parent=self
        )
        if not target:
            if messagebox.askyesno("Scegli Cartella", "Vuoi selezionare una cartella di campagna invece di un singolo file?", parent=self):
                target = filedialog.askdirectory(title="Seleziona la cartella della campagna", parent=self)
        if not target:
            return
        try:
            camp = Campaign.load(target)
            folder = os.path.abspath(camp.folder_path)
            found = False
            for idx, c in enumerate(self.available_campaigns):
                if os.path.abspath(c.get("folder_path", "")) == folder:
                    self.tree_camps.selection_set(str(idx))
                    self.on_campaign_selected(None)
                    found = True
                    break
            if not found:
                new_idx = len(self.available_campaigns)
                c_info = {
                    "name": camp.name,
                    "level_range": camp.level_range,
                    "scenes_count": len(camp.scenes),
                    "encounters_count": len(camp.encounters),
                    "quests_count": len(camp.quests),
                    "folder_path": folder,
                    "manifest_path": os.path.join(folder, "campaign.json")
                }
                self.available_campaigns.append(c_info)
                self.tree_camps.insert("", tk.END, iid=str(new_idx), values=(
                    camp.name,
                    camp.level_range,
                    str(len(camp.scenes)),
                    str(len(camp.encounters)),
                    str(len(camp.quests))
                ))
                self.tree_camps.selection_set(str(new_idx))
                self.on_campaign_selected(None)
        except Exception as e:
            messagebox.showerror("Errore Caricamento", f"Impossibile caricare la campagna da '{target}': {e}", parent=self)

    def create_new_campaign(self):
        new_camp = Campaign(name="Nuova Campagna")
        if self.on_edit_callback:
            self.on_edit_callback(new_camp)
            return
        def on_saved(saved_camp):
            self.refresh_campaigns()
        dlg = CampaignEditorDialog(self.winfo_toplevel(), campaign=new_camp, on_save_callback=on_saved)
        dlg.wait_window()

    def edit_selected_campaign(self):
        if not self.selected_campaign:
            messagebox.showwarning("Attenzione", "Seleziona prima una campagna.", parent=self)
            return
        if self.on_edit_callback:
            self.on_edit_callback(self.selected_campaign)
            return
        def on_saved(saved_camp):
            self.refresh_campaigns()
        dlg = CampaignEditorDialog(self.winfo_toplevel(), campaign=self.selected_campaign, on_save_callback=on_saved)
        dlg.wait_window()

    def delete_campaign(self):
        sel = self.tree_camps.selection()
        if not sel: return
        idx = int(sel[0])
        c_info = self.available_campaigns[idx]
        name = c_info.get("name", "Campagna")
        if messagebox.askyesno("Elimina Campagna", f"Sei sicuro di voler eliminare la campagna '{name}' e tutti i suoi file?", parent=self):
            try:
                shutil.rmtree(c_info["folder_path"])
                messagebox.showinfo("Eliminata", f"Campagna '{name}' eliminata.", parent=self)
                self.refresh_campaigns()
            except Exception as e:
                messagebox.showerror("Errore", f"Impossibile eliminare la cartella: {e}", parent=self)

    def confirm_and_play(self):
        if not self.selected_campaign:
            messagebox.showwarning("Attenzione", "Seleziona una campagna prima di avviare.", parent=self)
            return
        camp = self.selected_campaign
        try:
            self.grab_release()
        except Exception:
            pass
        self.close_selector()
        self.on_select_callback(camp)


class CampaignSelectorDialog(tk.Toplevel):
    """
    Finestra modale per la selezione della campagna (retrocompatibile al 100%).
    Incapsula CampaignSelectorFrame delegando metodi ed attributi.
    """
    def __init__(self, master, on_select_callback: Callable[[Campaign], None], on_edit_callback: Optional[Callable[[Campaign], None]] = None, action_label: Optional[str] = None):
        super().__init__(master)
        self.title("D&D OmniCompanion • Seleziona Campagna")
        self.minsize(820, 520)
        self.transient(master)
        self.grab_set()
        apply_modern_window_style(self)
        self.configure(bg=BG_COLOR)

        self._frame_internal = CampaignSelectorFrame(
            self,
            on_select_callback=on_select_callback,
            on_edit_callback=on_edit_callback,
            on_close_callback=self.destroy,
            action_label=action_label
        )
        self._frame_internal.pack(fill=tk.BOTH, expand=True)

    def destroy(self):
        try:
            super().destroy()
        except (tk.TclError, Exception):
            pass

    def __getattr__(self, name):
        if name in ("_tclCommands", "_w", "_name", "tk", "master", "children"):
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        if "_frame_internal" in self.__dict__ and hasattr(self.__dict__["_frame_internal"], name):
            return getattr(self.__dict__["_frame_internal"], name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __setattr__(self, name, value):
        if name in ("_frame_internal",) or "_frame_internal" not in self.__dict__:
            super().__setattr__(name, value)
        elif hasattr(self.__dict__["_frame_internal"], name):
            setattr(self.__dict__["_frame_internal"], name, value)
        else:
            super().__setattr__(name, value)


