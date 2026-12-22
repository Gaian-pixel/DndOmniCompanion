# client/character_manager_ui.py
"""
Modulo UI per la Gestione Offline dei Personaggi (D&D 5e).
Consente di creare, modificare, duplicare, eliminare ed esportare personaggi (PDF/JSON)
in completa autonomia, senza richiedere alcuna connessione a un server DM.
"""

import json
import os
import tkinter as tk
from tkinter import ttk, filedialog
from typing import Optional, Callable

from common.theme import (
    apply_modern_window_style, BG_COLOR, SURFACE_COLOR, SURFACE_COLOR_ALT,
    BORDER_COLOR, ACCENT_GOLD, ACCENT_GREEN,
    TEXT_COLOR, TEXT_MUTED,
    FONT_TITLE, FONT_HEADER, FONT_MAIN, FONT_BOLD, FONT_SMALL
)
from common.messagebox import messagebox
from common.i18n import (
    _t,
    ABILITIES_IT_TO_EN,
    get_language,
    register_language_listener,
    translate_class,
    translate_race,
    unregister_language_listener,
)
from client.character_manager import CharacterManager, Character
from client.character_creation_wizard import CharacterCreationWizard
from client.character_sheet_ui import CharacterSheetUI, open_export_character_dialog


def get_class_icon(char_class: str) -> str:
    """Restituisce un'icona tematica in base alla classe del personaggio."""
    cls = (char_class or "").lower()
    if any(k in cls for k in ["guerriero", "fighter", "barbaro", "barbarian"]):
        return "⚔️"
    if any(k in cls for k in ["paladino", "paladin", "chierico", "cleric"]):
        return "🛡️"
    if any(k in cls for k in ["mago", "wizard", "stregone", "sorcerer", "warlock"]):
        return "🔮"
    if any(k in cls for k in ["ladro", "rogue", "monaco", "monk"]):
        return "🗡️"
    if any(k in cls for k in ["ranger", "druido", "druid"]):
        return "🏹"
    if any(k in cls for k in ["bardo", "bard"]):
        return "🎵"
    return "👤"


class CharacterManagerFrame(tk.Frame):
    """
    Frame autonomo per la gestione offline dei personaggi.
    Utilizzabile sia incorporato (mono-finestra in main.py) sia dentro CharacterManagerDialog.
    """
    def __init__(
        self, 
        master: tk.Tk | tk.Toplevel | tk.Frame, 
        manager: Optional[CharacterManager] = None, 
        on_select_callback: Optional[Callable[[Character], None]] = None,
        on_close_callback: Optional[Callable[[], None]] = None,
        on_create_wizard_callback: Optional[Callable[[], None]] = None,
        is_embedded: bool = False,
        selected_char_id: Optional[str] = None,
        select_btn_text: Optional[str] = None,
        read_only_select: bool = False,
        **kwargs
    ):
        super().__init__(master, bg=BG_COLOR, **kwargs)
        self.manager = manager or CharacterManager()
        self.on_select_callback = on_select_callback
        self.on_close_callback = on_close_callback
        self.on_create_wizard_callback = on_create_wizard_callback
        self.is_embedded = is_embedded
        self.select_btn_text = select_btn_text
        self.read_only_select = read_only_select
        self.selected_character: Optional[Character] = self.manager.get_character_by_id(selected_char_id) if selected_char_id else None
        self.filtered_characters: list[Character] = []
        self._search_debounce_job: Optional[str] = None
        self._suppress_search_trace: bool = False
        self._suppress_tree_select: bool = False
        self._detail_mode: Optional[str] = None
        self._detail_widgets: Optional[dict] = None
        self._rendered_char_sig: Optional[tuple] = None

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._on_search_var_changed)

        self.setup_ui()
        self.refresh_list()
        if selected_char_id and not self.selected_character:
            self.selected_character = self.manager.get_character_by_id(selected_char_id)
            if self.selected_character:
                self.apply_filter()
        try:
            register_language_listener(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, lang_code):
        try:
            self._detail_mode = None
            self._detail_widgets = None
            self._rendered_char_sig = None
            self._refresh_static_labels()
            self.refresh_list()
            if self.selected_character:
                self.render_character_details(self.selected_character)
            else:
                self.render_empty_details()
        except Exception:
            pass

    def _refresh_static_labels(self):
        if hasattr(self, "hdr_title_lbl") and self.hdr_title_lbl.winfo_exists():
            self.hdr_title_lbl.config(text=_t("char_manager_header"))
        if hasattr(self, "hdr_desc_lbl") and self.hdr_desc_lbl.winfo_exists():
            self.hdr_desc_lbl.config(text=_t("char_manager_desc"))
        if hasattr(self, "tree") and self.tree.winfo_exists():
            self.tree.heading("name", text=_t("char_manager_col_name"))
            self.tree.heading(
                "class_lvl",
                text=f"{_t('sheet_char_class').replace(':', '')} & {_t('sheet_char_level').replace(':', '')}",
            )
            self.tree.heading("race", text=_t("char_manager_col_race"))
            self.tree.heading("campaign", text=_t("char_manager_col_campaign"))
        if hasattr(self, "btn_wizard") and self.btn_wizard.winfo_exists():
            self.btn_wizard.config(text=_t("char_manager_btn_wizard"))
        if hasattr(self, "btn_import") and self.btn_import.winfo_exists():
            self.btn_import.config(text=_t("char_manager_btn_import"))
        if hasattr(self, "btn_duplicate") and self.btn_duplicate.winfo_exists():
            self.btn_duplicate.config(text=_t("char_manager_btn_duplicate"))
        if hasattr(self, "btn_delete") and self.btn_delete.winfo_exists():
            self.btn_delete.config(text=_t("char_manager_btn_delete"))

    def _sync_tree_columns(self, event=None):
        """Distribute Treeview column widths proportionally so Campaign stays readable without hiding other columns."""
        try:
            if not hasattr(self, "tree") or not self.tree.winfo_exists():
                return
            tw = int(getattr(event, "width", 0) or 0)
            if tw > 200:
                tw -= 4
            elif self.tree.winfo_ismapped() and int(self.tree.winfo_width() or 0) > 200:
                tw = int(self.tree.winfo_width()) - 4
            else:
                eff_w = 0
                try:
                    top = self.winfo_toplevel()
                    geom = str(top.wm_geometry() or "")
                    head = geom.split("+", 1)[0].split("-", 1)[0]
                    if "x" in head:
                        gw = int(head.split("x", 1)[0])
                        if gw > 200:
                            eff_w = gw
                    if eff_w <= 200:
                        eff_w = int(top.winfo_width() or 0)
                except Exception:
                    eff_w = 0
                if eff_w <= 200:
                    eff_w = 900
                tw = max(410, ((eff_w - 44) // 2) - 20)

            w_name = max(108, int(tw * 0.29))
            w_cls = max(92, int(tw * 0.23))
            w_race = max(68, int(tw * 0.16))
            w_camp = max(115, tw - w_name - w_cls - w_race)
            targets = {
                "name": w_name,
                "class_lvl": w_cls,
                "race": w_race,
                "campaign": w_camp,
            }
            for col_id, col_w in targets.items():
                cur_w = int(self.tree.column(col_id, "width") or 0)
                if abs(cur_w - col_w) > 2:
                    self.tree.column(col_id, width=col_w)
        except Exception:
            pass

    def _cancel_search_debounce(self):
        if self._search_debounce_job is not None:
            try:
                self.after_cancel(self._search_debounce_job)
            except Exception:
                pass
            self._search_debounce_job = None

    def _on_search_var_changed(self, *_args):
        if self._suppress_search_trace:
            return
        self._cancel_search_debounce()
        try:
            if self.winfo_exists():
                self._search_debounce_job = self.after(130, self._run_debounced_filter)
        except Exception:
            pass

    def _run_debounced_filter(self):
        self._search_debounce_job = None
        try:
            if self.winfo_exists():
                self.apply_filter()
        except Exception:
            pass

    def clear_search(self):
        self._cancel_search_debounce()
        if not self.search_var.get():
            self.apply_filter()
            return
        self._suppress_search_trace = True
        try:
            self.search_var.set("")
        finally:
            self._suppress_search_trace = False
        self.apply_filter()

    def destroy(self):
        self._cancel_search_debounce()
        try:
            unregister_language_listener(self._on_language_changed)
        except Exception:
            pass
        super().destroy()

    def close_view(self):
        if self.on_close_callback:
            self.on_close_callback()
        else:
            self.destroy()

    def setup_ui(self):
        container = tk.Frame(self, bg=BG_COLOR, padx=16, pady=12)
        container.pack(fill=tk.BOTH, expand=True)

        # --- HEADER SURFACE BAR ---
        hdr_frame = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=8)
        hdr_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(
            hdr_frame,
            text="← Menu" if self.on_close_callback else f"✕ {_t('ok')}",
            command=self.close_view,
            style="Dark.TButton"
        ).pack(side=tk.LEFT, padx=(0, 10))
        tk.Frame(hdr_frame, bg=BORDER_COLOR, width=1).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10), pady=2)

        tk.Label(
            hdr_frame,
            text="👤",
            font=("Segoe UI", 18),
            bg=SURFACE_COLOR,
            fg=ACCENT_GOLD
        ).pack(side=tk.LEFT, padx=(0, 8))

        title_box = tk.Frame(hdr_frame, bg=SURFACE_COLOR)
        title_box.pack(side=tk.LEFT, fill=tk.X)

        self.hdr_title_lbl = tk.Label(
            title_box,
            text=_t("char_manager_header"),
            font=FONT_TITLE,
            bg=SURFACE_COLOR,
            fg=ACCENT_GOLD
        )
        self.hdr_title_lbl.pack(anchor="w")

        self.hdr_desc_lbl = tk.Label(
            title_box,
            text=_t("char_manager_desc"),
            font=FONT_SMALL,
            bg=SURFACE_COLOR,
            fg=TEXT_MUTED
        )
        self.hdr_desc_lbl.pack(anchor="w")

        # --- SEARCH & FILTER BAR ---
        filter_frame = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        filter_frame.pack(fill=tk.X, pady=(0, 10))

        tk.Label(filter_frame, text="🔍", font=FONT_MAIN, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=(2, 6))
        self.search_entry = ttk.Entry(filter_frame, textvariable=self.search_var, font=FONT_MAIN)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.search_entry.bind("<Return>", lambda _e: self.apply_filter())

        ttk.Button(
            filter_frame, 
            text="✖", 
            width=3, 
            style="Tool.TButton", 
            command=self.clear_search
        ).pack(side=tk.LEFT)

        # --- MAIN SPLIT VIEW (2 COLONNE: LISTA & DETTAGLI) ---
        split_frame = tk.Frame(container, bg=BG_COLOR)
        split_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        split_frame.columnconfigure(0, weight=5)
        split_frame.columnconfigure(1, weight=5)
        split_frame.rowconfigure(0, weight=1)

        # === COLONNA SINISTRA: LISTA PERSONAGGI ===
        left_col = tk.Frame(split_frame, bg=BG_COLOR)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        # Treeview con scrollbar
        tree_container = tk.Frame(left_col, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        tree_container.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        columns = ("name", "class_lvl", "race", "campaign")
        self.tree = ttk.Treeview(tree_container, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("name", text=_t("char_manager_col_name"))
        self.tree.heading("class_lvl", text=f"{_t('sheet_char_class').replace(':', '')} & {_t('sheet_char_level').replace(':', '')}")
        self.tree.heading("race", text=_t("char_manager_col_race"))
        self.tree.heading("campaign", text=_t("char_manager_col_campaign"))

        self.tree.column("name", width=125, minwidth=105, stretch=True, anchor="w")
        self.tree.column("class_lvl", width=100, minwidth=90, stretch=True, anchor="w")
        self.tree.column("race", width=75, minwidth=65, stretch=True, anchor="w")
        self.tree.column("campaign", width=130, minwidth=110, stretch=True, anchor="w")
        self._sync_tree_columns()
        self.tree.bind("<Configure>", self._sync_tree_columns)

        scrollbar = ttk.Scrollbar(tree_container, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<<TreeviewSelect>>", self.on_selection_changed)
        self.tree.bind("<Double-1>", lambda _: self.open_selected_sheet())

        # Griglia 2x2 pulsanti azione sotto la lista (nessun testo troncato)
        btn_bar = tk.Frame(left_col, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=6)
        btn_bar.pack(fill=tk.X)
        btn_bar.columnconfigure(0, weight=1)
        btn_bar.columnconfigure(1, weight=1)

        self.btn_wizard = ttk.Button(
            btn_bar, 
            text=_t("char_manager_btn_wizard"), 
            style="Gold.TButton", 
            command=self.create_wizard_character
        )
        self.btn_wizard.grid(row=0, column=0, sticky="ew", padx=(0, 3), pady=(0, 4))

        self.btn_import = ttk.Button(
            btn_bar, 
            text=_t("char_manager_btn_import"), 
            style="Info.TButton",
            command=self.import_character_json
        )
        self.btn_import.grid(row=0, column=1, sticky="ew", padx=(3, 0), pady=(0, 4))

        self.btn_duplicate = ttk.Button(
            btn_bar, 
            text=_t("char_manager_btn_duplicate"), 
            style="Dark.TButton",
            command=self.duplicate_selected_character
        )
        self.btn_duplicate.grid(row=1, column=0, sticky="ew", padx=(0, 3))

        self.btn_delete = ttk.Button(
            btn_bar, 
            text=_t("char_manager_btn_delete"), 
            style="Danger.TButton", 
            command=self.delete_selected_character
        )
        self.btn_delete.grid(row=1, column=1, sticky="ew", padx=(3, 0))

        # === COLONNA DESTRA: DETTAGLI & ANTEPRIMA ===
        self.right_col = tk.Frame(split_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=14, pady=12)
        self.right_col.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self.render_empty_details()

        # --- BOTTOM STATUS BAR ---
        bottom_bar = tk.Frame(container, bg=BG_COLOR)
        bottom_bar.pack(fill=tk.X)

        self.count_lbl = tk.Label(bottom_bar, text="", font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED)
        self.count_lbl.pack(side=tk.LEFT)

    def refresh_list(self):
        """Ricarica tutti i personaggi dal manager e aggiorna la visualizzazione."""
        self.manager.load_characters()
        self.apply_filter()

    def apply_filter(self):
        self._cancel_search_debounce()
        query = self.search_var.get().strip().lower()
        self.filtered_characters = []

        self._suppress_tree_select = True
        try:
            self.tree.delete(*self.tree.get_children())
            for c in self.manager.characters:
                c_name = getattr(c, "name", "")
                c_class = getattr(c, "char_class", "")
                c_race = getattr(c, "race", "")
                c_camp = getattr(c, "campaign", "")
                disp_cls = translate_class(c_class) if c_class else ""
                disp_race = translate_race(c_race) if c_race else "-"
                search_blob = f"{c_name} {c_class} {disp_cls} {c_race} {disp_race} {c_camp}".lower()

                if not query or query in search_blob:
                    self.filtered_characters.append(c)
                    camp_display = c_camp if c_camp else "-"
                    self.tree.insert(
                        "", 
                        tk.END, 
                        iid=c.id, 
                        values=(c.name, f"{disp_cls} Lv.{c.level}", disp_race, camp_display)
                    )

            count = len(self.manager.characters)
            self.count_lbl.config(text=_t("char_manager_count", count=count))

            # Se c'è un personaggio selezionato precedentemente ancora valido, selezionalo
            if self.selected_character and any(c.id == self.selected_character.id for c in self.filtered_characters):
                self.tree.selection_set(self.selected_character.id)
                self.render_character_details(self.selected_character)
            elif self.filtered_characters:
                first_id = self.filtered_characters[0].id
                self.tree.selection_set(first_id)
                self.selected_character = self.filtered_characters[0]
                self.render_character_details(self.selected_character)
            else:
                self.selected_character = None
                self.render_empty_details()

            # Flush any programmatic <<TreeviewSelect>> virtual event before re-enabling handler
            try:
                self.update_idletasks()
            except Exception:
                pass
        finally:
            self._suppress_tree_select = False

    def on_selection_changed(self, event=None):
        if self._suppress_tree_select:
            return
        sel = self.tree.selection()
        if not sel:
            self.selected_character = None
            self.render_empty_details()
            return

        char_id = sel[0]
        self.selected_character = self.manager.get_character_by_id(char_id)
        if self.selected_character:
            self.render_character_details(self.selected_character)
        else:
            self.render_empty_details()

    def render_empty_details(self):
        if self._detail_mode == "empty":
            return
        for w in self.right_col.winfo_children():
            w.destroy()

        self._detail_mode = "empty"
        self._detail_widgets = None
        self._rendered_char_sig = None

        placeholder = tk.Frame(self.right_col, bg=SURFACE_COLOR)
        placeholder.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            placeholder,
            text="🛡️",
            font=("Segoe UI", 36),
            bg=SURFACE_COLOR,
            fg="#4A4D54"
        ).pack(pady=(40, 10))

        tk.Label(
            placeholder,
            text=_t("char_manager_no_selection"),
            font=FONT_MAIN,
            bg=SURFACE_COLOR,
            fg=TEXT_MUTED,
            wraplength=300,
            justify="center"
        ).pack()

    def _char_signature(self, char: Character) -> tuple:
        weapons_count = len(getattr(char, "weapons", []))
        spells_count = len(getattr(char, "spellbook", []))
        inv_count = sum(1 for it in getattr(char, "inventory_grid", []) if it) + len(getattr(char, "inventory", []))
        attrs = tuple((k, char.attributes.get(k, 10)) for k in ("FOR", "DES", "COS", "INT", "SAG", "CAR"))
        return (
            get_language(),
            getattr(char, "id", ""),
            getattr(char, "name", ""),
            getattr(char, "race", ""),
            getattr(char, "char_class", ""),
            getattr(char, "level", 1),
            getattr(char, "campaign", ""),
            getattr(char, "hp_current", 0),
            getattr(char, "hp_max", 0),
            getattr(char, "ac", 10),
            getattr(char, "speed", 30),
            getattr(char, "speed_unit", "ft"),
            getattr(char, "initiative", 0),
            attrs,
            weapons_count,
            spells_count,
            inv_count,
            getattr(char, "avatar_b64", ""),
            bool(self.on_select_callback),
            bool(self.read_only_select),
            self.select_btn_text,
        )

    def _ensure_detail_widgets(self) -> dict:
        if (
            self._detail_mode == "character"
            and self._detail_widgets is not None
            and self._detail_widgets["scroll_canvas"].winfo_exists()
        ):
            return self._detail_widgets

        for w in self.right_col.winfo_children():
            w.destroy()

        scroll_canvas = tk.Canvas(self.right_col, bg=SURFACE_COLOR, highlightthickness=0, bd=0)
        scroll_bar = ttk.Scrollbar(self.right_col, orient="vertical", command=scroll_canvas.yview)
        scroll_frame = tk.Frame(scroll_canvas, bg=SURFACE_COLOR)

        scroll_frame.bind(
            "<Configure>",
            lambda e: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))
        )
        canvas_window = scroll_canvas.create_window((0, 0), window=scroll_frame, anchor="nw")

        def _on_canvas_configure(event):
            scroll_canvas.itemconfig(canvas_window, width=event.width)

        scroll_canvas.bind("<Configure>", _on_canvas_configure)
        scroll_canvas.configure(yscrollcommand=scroll_bar.set)

        scroll_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_bar.pack(side=tk.RIGHT, fill=tk.Y)

        # Header Personaggio
        top_box = tk.Frame(scroll_frame, bg=SURFACE_COLOR)
        top_box.pack(fill=tk.X, pady=(0, 8))

        avatar_holder = tk.Frame(top_box, bg=SURFACE_COLOR)
        avatar_holder.pack(side=tk.LEFT, padx=(0, 10))
        avatar_canvas = tk.Canvas(avatar_holder, width=48, height=48, bg=SURFACE_COLOR, highlightthickness=0)
        icon_lbl = tk.Label(avatar_holder, text="👤", font=("Segoe UI", 26), bg=SURFACE_COLOR, fg=ACCENT_GOLD)

        name_box = tk.Frame(top_box, bg=SURFACE_COLOR)
        name_box.pack(side=tk.LEFT, fill=tk.X, expand=True)

        name_lbl = tk.Label(name_box, text="", font=FONT_HEADER, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        name_lbl.pack(anchor="w")
        sub_lbl = tk.Label(name_box, text="", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_COLOR)
        sub_lbl.pack(anchor="w")
        camp_lbl = tk.Label(name_box, text="", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        camp_lbl.pack(anchor="w")

        tk.Frame(scroll_frame, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=(4, 8))

        # Badge Rapidi Combattimento (HP, CA, Velocità, Iniziativa)
        badges_frame = tk.Frame(scroll_frame, bg=SURFACE_COLOR)
        badges_frame.pack(fill=tk.X, pady=(0, 8))

        badge_lbls = {}
        for key, color in [("hp", ACCENT_GREEN), ("ac", "#5C7CFA"), ("spd", "#FAB005"), ("init", "#FA5252")]:
            lbl = tk.Label(
                badges_frame,
                text="",
                font=FONT_BOLD,
                bg=SURFACE_COLOR_ALT,
                fg=color,
                padx=6,
                pady=3,
                highlightbackground=BORDER_COLOR,
                highlightthickness=1
            )
            lbl.pack(side=tk.LEFT, padx=(0, 4), expand=True, fill=tk.X)
            badge_lbls[key] = lbl

        # Griglia 6 Caratteristiche
        attr_container = tk.LabelFrame(scroll_frame, text=_t("sheet_attributes"), bg=SURFACE_COLOR, fg=TEXT_MUTED, font=FONT_SMALL, padx=8, pady=6)
        attr_container.pack(fill=tk.X, pady=(0, 8))

        attr_val_lbls = {}
        for idx, k in enumerate(["FOR", "DES", "COS", "INT", "SAG", "CAR"]):
            col = idx % 3
            row = idx // 3
            cell = tk.Frame(attr_container, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
            cell.grid(row=row, column=col, sticky="nsew", padx=3, pady=3)
            attr_container.columnconfigure(col, weight=1)
            disp_k = ABILITIES_IT_TO_EN.get(k, k) if get_language() == "en" else k
            tk.Label(cell, text=disp_k, font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED).pack()
            v_lbl = tk.Label(cell, text="", font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)
            v_lbl.pack()
            attr_val_lbls[k] = v_lbl

        # Sommario Inventario, Armi & Grimorio
        summary_frame = tk.Frame(scroll_frame, bg=SURFACE_COLOR)
        summary_frame.pack(fill=tk.X, pady=(0, 12))
        summary_lbl = tk.Label(summary_frame, text="", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        summary_lbl.pack(anchor="w")

        # --- TASTI DI AZIONE SCHEDA ---
        actions_box = tk.Frame(scroll_frame, bg=SURFACE_COLOR)
        actions_box.pack(fill=tk.X, pady=(4, 0))

        ttk.Button(
            actions_box,
            text=_t("char_manager_btn_open_sheet"),
            style="Gold.TButton",
            command=self.open_selected_sheet
        ).pack(fill=tk.X, pady=(0, 4))

        ttk.Button(
            actions_box,
            text=_t("char_manager_btn_export"),
            command=self.export_selected_character
        ).pack(fill=tk.X, pady=(0, 4))

        if self.on_select_callback:
            if self.read_only_select:
                tk.Label(
                    actions_box,
                    text=_t("char_manager_online_notice"),
                    font=FONT_SMALL,
                    bg=SURFACE_COLOR_ALT,
                    fg=TEXT_MUTED,
                    wraplength=280,
                    justify="left",
                    padx=8,
                    pady=6,
                    highlightbackground=BORDER_COLOR,
                    highlightthickness=1
                ).pack(fill=tk.X)
            else:
                ttk.Button(
                    actions_box,
                    text=self.select_btn_text or _t("char_manager_btn_select"),
                    style="Primary.TButton",
                    command=self.confirm_selection
                ).pack(fill=tk.X)

        self._detail_mode = "character"
        self._detail_widgets = {
            "scroll_canvas": scroll_canvas,
            "scroll_frame": scroll_frame,
            "avatar_canvas": avatar_canvas,
            "icon_lbl": icon_lbl,
            "avatar_mode": None,
            "name_lbl": name_lbl,
            "sub_lbl": sub_lbl,
            "camp_lbl": camp_lbl,
            "badge_lbls": badge_lbls,
            "attr_val_lbls": attr_val_lbls,
            "summary_lbl": summary_lbl,
        }
        return self._detail_widgets

    def render_character_details(self, char: Character):
        sig = self._char_signature(char)
        widgets = self._ensure_detail_widgets()
        if self._rendered_char_sig == sig:
            return

        avatar_b64 = getattr(char, "avatar_b64", "")
        avatar_canvas = widgets["avatar_canvas"]
        icon_lbl = widgets["icon_lbl"]
        if avatar_b64:
            if widgets["avatar_mode"] != "avatar":
                icon_lbl.pack_forget()
                avatar_canvas.pack()
                widgets["avatar_mode"] = "avatar"
            from common.image_utils import render_avatar_on_canvas
            render_avatar_on_canvas(avatar_canvas, avatar_b64, char.name, size=48)
        else:
            if widgets["avatar_mode"] != "icon":
                avatar_canvas.pack_forget()
                icon_lbl.pack()
                widgets["avatar_mode"] = "icon"
            icon_lbl.config(text=get_class_icon(char.char_class))

        disp_race = translate_race(char.race) if getattr(char, "race", "") else _t("char_manager_unknown_race")
        disp_cls = translate_class(char.char_class) if getattr(char, "char_class", "") else _t("char_manager_default_class")
        widgets["name_lbl"].config(text=char.name)
        widgets["sub_lbl"].config(text=f"{disp_race} • {disp_cls} ({_t('char_manager_level_word')} {char.level})")
        widgets["camp_lbl"].config(
            text=f"{_t('char_manager_campaign_prefix')}: {char.campaign}" if char.campaign else _t("char_manager_no_campaign")
        )

        init_mod = getattr(char, "initiative", 0)
        init_sign = f"+{init_mod}" if init_mod >= 0 else str(init_mod)
        badges = widgets["badge_lbls"]
        badges["hp"].config(text=f"❤️ HP: {char.hp_current}/{char.hp_max}")
        badges["ac"].config(text=f"🛡️ {_t('char_manager_ac_short')}: {char.ac}")
        badges["spd"].config(text=f"👟 {char.speed} {getattr(char, 'speed_unit', 'ft')}")
        badges["init"].config(text=f"⚡ {_t('char_manager_init_short')}: {init_sign}")

        attr_val_lbls = widgets["attr_val_lbls"]
        for k, v_lbl in attr_val_lbls.items():
            score = char.attributes.get(k, 10)
            try:
                val = int(score)
                mod = (val - 10) // 2
                mod_str = f"+{mod}" if mod >= 0 else str(mod)
            except Exception:
                val = 10
                mod_str = "+0"
            v_lbl.config(text=f"{val} ({mod_str})")

        weapons_count = len(getattr(char, "weapons", []))
        spells_count = len(getattr(char, "spellbook", []))
        grid_items = [
            it for it in (getattr(char, "inventory_grid", []) or [])
            if isinstance(it, dict) and int(it.get("qty", 1) if it.get("qty") is not None else 1) > 0
        ]
        if grid_items:
            inv_count = len(grid_items)
        else:
            legacy_inv = getattr(char, "inventory", []) or []
            inv_count = len(legacy_inv) if isinstance(legacy_inv, list) else (1 if str(legacy_inv).strip() else 0)
        widgets["summary_lbl"].config(
            text=_t("char_manager_summary_counts", weapons=weapons_count, spells=spells_count, items=inv_count)
        )

        self._rendered_char_sig = sig
        try:
            widgets["scroll_canvas"].configure(scrollregion=widgets["scroll_canvas"].bbox("all"))
            self.right_col.update_idletasks()
        except Exception:
            pass

    def open_selected_sheet(self):
        """Apre la Scheda Personaggio completa (offline) per visualizzare o modificare tutti i dati."""
        if getattr(self, "read_only_select", False):
            messagebox.showinfo(
                "Solo Selezione",
                "Usa la scheda personaggio in-game mentre sei connesso a una sessione.",
                parent=self,
            )
            return
        if not self.selected_character:
            messagebox.showwarning("Attenzione", "Seleziona un personaggio dall'elenco prima di aprire la scheda.", parent=self)
            return

        def on_sheet_saved(*_args):
            self.refresh_list()

        sheet = CharacterSheetUI(
            self,
            self.selected_character,
            self.manager,
            is_connected=False,
            on_save_callback=on_sheet_saved
        )
        self.wait_window(sheet)
        self.refresh_list()

    def export_selected_character(self):
        """Esporta direttamente il personaggio in formato PDF ufficiale D&D o backup JSON."""
        if not self.selected_character:
            messagebox.showwarning(_t("warning"), "Seleziona un personaggio da esportare." if get_language() == "it" else "Select a character to export.", parent=self)
            return
        open_export_character_dialog(self, self.selected_character)

    def create_wizard_character(self):
        """Apre la creazione guidata passo-passo."""
        if self.on_create_wizard_callback:
            self.on_create_wizard_callback()
            return

        def on_created(new_char):
            self.refresh_list()
            if new_char and hasattr(new_char, "id"):
                self.selected_character = new_char
                if self.tree.exists(new_char.id):
                    self.tree.selection_set(new_char.id)
                    self.tree.see(new_char.id)
                self.render_character_details(new_char)

        wizard = CharacterCreationWizard(self.winfo_toplevel(), self.manager, on_complete_callback=on_created)
        self.wait_window(wizard)

    def create_manual_character(self):
        """Alias retrocompatibile: usa esclusivamente il Wizard guidato."""
        self.create_wizard_character()

    def import_character_json(self):
        """Importa un personaggio esportato in JSON aggiungendolo all'archivio locale."""
        file_path = filedialog.askopenfilename(
            parent=self,
            title="Importa Personaggio (JSON)" if get_language() == "it" else "Import Character (JSON)",
            filetypes=[("File JSON", "*.json"), ("Tutti i file", "*.*")]
        )
        if not file_path:
            return
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            if not isinstance(raw_data, dict) or not raw_data.get("name"):
                raise ValueError("File JSON non valido: manca il campo 'name'.")
            char_dict = dict(raw_data)
            char_dict["id"] = os.urandom(4).hex()
            imported = Character.from_dict(char_dict)
            self.manager.add_character(imported)
            self.selected_character = imported
            self.refresh_list()
            if self.tree.exists(imported.id):
                self.tree.selection_set(imported.id)
                self.tree.see(imported.id)
                self.render_character_details(imported)
            messagebox.showinfo(
                _t("success"),
                f"Personaggio '{imported.name}' importato con successo!" if get_language() == "it" else f"Character '{imported.name}' imported successfully!",
                parent=self
            )
        except Exception as e:
            messagebox.showerror(
                _t("error"),
                f"Impossibile importare il personaggio:\n{e}" if get_language() == "it" else f"Failed to import character:\n{e}",
                parent=self
            )

    def duplicate_selected_character(self):
        """Duplica il personaggio selezionato creando una copia indipendente."""
        if not self.selected_character:
            messagebox.showwarning(_t("warning"), "Seleziona un personaggio da duplicare." if get_language() == "it" else "Select a character to duplicate.", parent=self)
            return

        char_dict = self.selected_character.to_dict()
        char_dict["id"] = os.urandom(4).hex()
        char_dict["name"] = f"{self.selected_character.name} (Copia)"

        copy_char = Character.from_dict(char_dict)
        self.manager.add_character(copy_char)
        self.refresh_list()

        if self.tree.exists(copy_char.id):
            self.tree.selection_set(copy_char.id)
            self.tree.see(copy_char.id)
            self.selected_character = copy_char
            self.render_character_details(copy_char)

        messagebox.showinfo("Duplicazione", f"Personaggio duplicato con successo come '{copy_char.name}'.", parent=self)

    def delete_selected_character(self):
        """Elimina il personaggio selezionato previa conferma dell'utente."""
        if not self.selected_character:
            messagebox.showwarning(_t("warning"), "Seleziona un personaggio da eliminare." if get_language() == "it" else "Select a character to delete.", parent=self)
            return

        confirm_msg = _t("char_manager_delete_confirm", name=self.selected_character.name)
        if messagebox.askyesno("Conferma Eliminazione", confirm_msg, parent=self):
            deleted_name = self.selected_character.name
            self.manager.delete_character(self.selected_character)
            self.selected_character = None
            self.refresh_list()
            self.render_empty_details()
            messagebox.showinfo("Eliminato", f"Il personaggio '{deleted_name}' è stato eliminato.", parent=self)

    def confirm_selection(self):
        """Conferma la selezione e invoca la callback esterna (se presente)."""
        if self.selected_character and self.on_select_callback and not self.read_only_select:
            cb = self.on_select_callback
            char = self.selected_character
            # In modalità embedded (es. Launcher) restiamo nella vista finché il caller non transiziona
            # (es. se l'utente annulla LoginDialog dal Manager, torna subito al Manager senza rimbalzare al Menu).
            if not self.is_embedded:
                self.close_view()
            cb(char)


class CharacterManagerDialog(tk.Toplevel):
    """
    Finestra modale per la gestione autonoma ed offline dei personaggi (retrocompatibile al 100%).
    Incapsula CharacterManagerFrame delegando metodi ed attributi.
    """
    def __init__(
        self, 
        master: tk.Tk | tk.Toplevel, 
        manager: Optional[CharacterManager] = None, 
        on_select_callback: Optional[Callable[[Character], None]] = None,
        selected_char_id: Optional[str] = None,
        select_btn_text: Optional[str] = None,
        read_only_select: bool = False
    ):
        super().__init__(master)
        self.title(f"{_t('app_title')} • {_t('char_manager_title')}")
        self.minsize(860, 560)
        self.transient(master)
        self.grab_set()
        apply_modern_window_style(self)
        self.configure(bg=BG_COLOR)

        self._frame_internal = CharacterManagerFrame(
            self,
            manager=manager,
            on_select_callback=on_select_callback,
            on_close_callback=self.destroy,
            is_embedded=False,
            selected_char_id=selected_char_id,
            select_btn_text=select_btn_text,
            read_only_select=read_only_select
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
