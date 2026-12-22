import os
import tkinter as tk
from common.messagebox import messagebox
from tkinter import ttk
import random
from typing import Dict, Any

from .character_manager import Character
from common.theme import (
    apply_modern_window_style,
    BG_COLOR,
    ACCENT_GOLD,
    ACCENT_GOLD_LIGHT,
    SURFACE_COLOR,
    SURFACE_COLOR_ALT,
    TEXT_COLOR,
    TEXT_MUTED,
    BORDER_COLOR,
    FONT_BOLD,
    FONT_BADGE
)
from common.i18n import _t, get_language, translate_ability, translate_skill, translate_race, translate_class, translate_alignment, translate_background, register_language_listener, unregister_language_listener
from common.classes_data import CLASSES, get_class_info, CLASS_CATEGORIES, get_classes_by_category
from common.races_data import RACES, get_race_info
from common.backgrounds_data import (
    BACKGROUNDS,
    PERSONAL_QUESTS,
    CHARACTER_SECRETS,
    PARTY_TIES,
    TRINKETS,
    ALIGNMENT_NONE,
    ALIGNMENTS,
    generate_backstory
)

# RACES importato da common.races_data

# CLASSES importato da common.classes_data

STANDARD_ARRAY = [15, 14, 13, 12, 10, 8]
ATTRIBUTES = ["FOR", "DES", "COS", "INT", "SAG", "CAR"]
ALL_SKILLS_5E = [
    "Acrobazia", "Addestrare Animali", "Arcano", "Atletica", "Furtività",
    "Indagare", "Inganno", "Intimidire", "Intrattenere", "Intuizione",
    "Medicina", "Natura", "Percezione", "Persuasione", "Prestidigitazione",
    "Religione", "Sopravvivenza", "Storia"
]


class CharacterCreationWizardFrame(ttk.Frame):
    def __init__(self, master, manager, on_complete_callback, on_close_callback=None, is_embedded=False, back_btn_key=None, **kwargs):
        super().__init__(master, **kwargs)
        self.manager = manager
        self.on_complete_callback = on_complete_callback
        self.on_close_callback = on_close_callback
        self.is_embedded = is_embedded
        self.back_btn_key = back_btn_key
        self.default_font = ("Georgia", 11)
        
        # Dati in costruzione
        self.char_data: Dict[str, Any] = {
            "race": "Umano",
            "subrace": "",
            "half_elf_bonuses": ["DES", "COS"],
            "char_class": "Guerriero",
            "attributes": {"FOR": 15, "DES": 14, "COS": 13, "INT": 12, "SAG": 10, "CAR": 8},
            "name": "",
            "campaign": "",
            "origin_place": "",
            "background": "Accolito",
            "background_skills": ["Intuizione", "Religione"],
            "background_feature_name": "Rifugio del Fedele",
            "background_feature_desc": "Tu e i tuoi compagni potete ricevere cure e ospitalità gratuita presso i templi e santuari della tua fede.",
            "background_gold": 15,
            "alignment": "",
            "personality_trait": "",
            "ideal": "",
            "bond": "",
            "flaw": "",
            "personal_quest": "",
            "secret": "",
            "party_tie": "",
            "trinket": "",
            "backstory": "",
            "avatar_b64": "",
            "avatar_path": ""
        }
        
        self.current_step = 0
        self.steps = [
            self.build_step_race,
            self.build_step_class,
            self.build_step_attributes,
            self.build_step_background,
            self.build_step_narrative
        ]
        
        # Barra Superiore Stepper Visuale (5 Passi Guidati Responsivi)
        self.stepper_bar = tk.Frame(self, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        self.stepper_bar.pack(fill=tk.X, side=tk.TOP, padx=12, pady=(10, 0))

        if self.on_close_callback:
            back_txt = _t(self.back_btn_key) if self.back_btn_key else _t("btn_back_to_menu", default="← Menu")
            self.cancel_btn = ttk.Button(self.stepper_bar, text=back_txt, command=self.close_wizard, style="Dark.TButton")
            self.cancel_btn.pack(side=tk.LEFT, padx=(0, 8))
            tk.Frame(self.stepper_bar, bg=BORDER_COLOR, width=1).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8), pady=2)

        self.step_pills_frame = tk.Frame(self.stepper_bar, bg=SURFACE_COLOR)
        self.step_pills_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.step_pills_frame.rowconfigure(0, weight=1)
        self.step_pill_labels = []
        step_titles = [
            f"① {_t('wizard_step1_title').split(': ')[-1]}",
            f"② {_t('wizard_step2_title').split(': ')[-1]}",
            f"③ {_t('wizard_step3_title').split(': ')[-1]}",
            f"④ {_t('wizard_step4_title').split(': ')[-1]}",
            f"⑤ {_t('wizard_step5_title').split(': ')[-1]}",
        ]
        for idx, s_title in enumerate(step_titles):
            self.step_pills_frame.columnconfigure(idx, weight=1, uniform="wizard_step_pill")
            lbl = tk.Label(
                self.step_pills_frame,
                text=s_title,
                font=FONT_BADGE,
                bg=SURFACE_COLOR_ALT,
                fg=TEXT_MUTED,
                padx=4,
                pady=4,
                justify=tk.CENTER,
                wraplength=112,
                highlightbackground=BORDER_COLOR,
                highlightthickness=1,
            )
            lbl.grid(row=0, column=idx, sticky="nsew", padx=2)
            self.step_pill_labels.append(lbl)
        self._sync_stepper_pills_layout()
        self.stepper_bar.bind("<Configure>", self._sync_stepper_pills_layout)
        self.step_pills_frame.bind("<Configure>", self._sync_stepper_pills_layout)

        self.container = ttk.Frame(self, padding=14)
        self.container.pack(fill=tk.BOTH, expand=True)
        
        self.btn_frame = tk.Frame(self, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=14, pady=8)
        self.btn_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=12, pady=(0, 10))
        
        self.prev_btn = ttk.Button(self.btn_frame, text=_t("wizard_btn_prev"), command=self.prev_step, style="Dark.TButton")
        self.prev_btn.pack(side=tk.LEFT)
        
        self.step_indicator_lbl = tk.Label(self.btn_frame, text="", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.step_indicator_lbl.pack(side=tk.LEFT, padx=20)

        self.next_btn = ttk.Button(self.btn_frame, text=_t("wizard_btn_next"), command=self.next_step, style="Gold.TButton")
        self.next_btn.pack(side=tk.RIGHT)

        try:
            register_language_listener(self._on_language_changed)
        except Exception:
            pass
        
        self.show_step()

    def _on_language_changed(self, lang_code):
        try:
            if hasattr(self, "step_pill_labels"):
                step_titles = [
                    f"① {_t('wizard_step1_title').split(': ')[-1]}",
                    f"② {_t('wizard_step2_title').split(': ')[-1]}",
                    f"③ {_t('wizard_step3_title').split(': ')[-1]}",
                    f"④ {_t('wizard_step4_title').split(': ')[-1]}",
                    f"⑤ {_t('wizard_step5_title').split(': ')[-1]}"
                ]
                for idx, s_title in enumerate(step_titles):
                    if idx < len(self.step_pill_labels):
                        self.step_pill_labels[idx].config(text=s_title)
            if hasattr(self, "cancel_btn"):
                back_txt = _t(self.back_btn_key) if self.back_btn_key else _t("btn_back_to_menu", default="← Menu")
                self.cancel_btn.config(text=back_txt)
            if hasattr(self, "prev_btn"):
                self.prev_btn.config(text=_t("wizard_btn_prev"))
            if hasattr(self, "next_btn"):
                if self.current_step == len(self.steps) - 1:
                    self.next_btn.config(text=_t("wizard_btn_finish"))
                else:
                    self.next_btn.config(text=_t("wizard_btn_next"))
            self._sync_stepper_pills_layout()
            self.show_step()
        except Exception:
            pass

    @staticmethod
    def _resolve_effective_window_width_for(widget, default_w: int = 820) -> int:
        """Resolve intended/active width without trusting stale pre-geometry Toplevel measurements."""
        try:
            if widget is not None and widget.winfo_exists():
                if widget.winfo_ismapped():
                    ww = int(widget.winfo_width() or 0)
                    if ww > 200:
                        return ww
                top = widget.winfo_toplevel()
                geom = str(top.wm_geometry() or "")
                head = geom.split("+", 1)[0].split("-", 1)[0]
                if "x" in head:
                    gw = int(head.split("x", 1)[0])
                    if gw > 200:
                        return gw
                if top.winfo_ismapped():
                    tw = int(top.winfo_width() or 0)
                    if tw > 200:
                        return tw
                tw = int(top.winfo_width() or 0)
                if tw > 200:
                    return tw
        except Exception:
            pass
        return int(default_w)

    def _compute_stepper_pills_width(self, event_width: int = 0) -> int:
        """Compute bounded width available for the 5 stepper pills before or after mapping."""
        bar_inner = 0
        if hasattr(self, "stepper_bar") and self.stepper_bar.winfo_exists():
            if self.stepper_bar.winfo_ismapped():
                bw = int(self.stepper_bar.winfo_width() or 0)
                if bw > 120:
                    bar_inner = bw - 18
        if bar_inner <= 120:
            bar_inner = self._resolve_effective_window_width_for(self, 820) - 42

        cancel_w = 0
        if hasattr(self, "cancel_btn") and self.cancel_btn.winfo_exists():
            req_c = int(self.cancel_btn.winfo_reqwidth() or 0)
            if req_c <= 20:
                req_c = 108
            cancel_w = req_c + 18

        bar_avail = max(360, bar_inner - cancel_w)
        if event_width > 50:
            return min(event_width, bar_avail)
        if hasattr(self, "step_pills_frame") and self.step_pills_frame.winfo_exists() and self.step_pills_frame.winfo_ismapped():
            mapped_fw = int(self.step_pills_frame.winfo_width() or 0)
            if mapped_fw > 50:
                return min(mapped_fw, bar_avail)
        return bar_avail

    def _sync_stepper_pills_layout(self, event=None):
        """Adapt stepper pill wraplength and font size dynamically to avoid horizontal clipping."""
        try:
            if not hasattr(self, "step_pills_frame") or not self.step_pills_frame.winfo_exists():
                return
            pills = getattr(self, "step_pill_labels", None)
            if not pills:
                return
            ev_widget = getattr(event, "widget", None)
            ev_w = int(getattr(event, "width", 0) or 0) if ev_widget is self.step_pills_frame else 0
            fw = self._compute_stepper_pills_width(event_width=ev_w)
            n = max(1, len(pills))
            col_w = max(90, (fw // n) - 4)
            is_compact = col_w < 138
            pill_font = ("Segoe UI", 8, "bold") if is_compact else FONT_BADGE
            target_wrap = max(80, col_w - 14)
            want_sig = "8 bold" if is_compact else "9 bold"
            for pill in pills:
                try:
                    cur_wrap = int(pill.cget("wraplength") or 0)
                except Exception:
                    cur_wrap = 0
                cur_font = str(pill.cget("font") or "")
                if abs(cur_wrap - target_wrap) > 2 or want_sig not in cur_font:
                    pill.configure(wraplength=target_wrap, font=pill_font)
        except Exception:
            pass

    def close_wizard(self):
        try:
            unregister_language_listener(self._on_language_changed)
        except Exception:
            pass
        try:
            self.clear_container()
        except Exception:
            pass
        if self.on_close_callback:
            self.on_close_callback()
        else:
            self.destroy()

    def destroy(self):
        try:
            self._unbind_scroll_mousewheel()
        except Exception:
            pass
        try:
            unregister_language_listener(self._on_language_changed)
        except Exception:
            pass
        super().destroy()

    @staticmethod
    def _sync_two_col_stats_wraplengths(
        stats_frame,
        half_pairs,
        full_pairs=(),
        extra_labels=(),
        indented_labels=(),
        fallback_w: int = 740,
    ):
        """Dynamically adjust value-label wraplengths from actual or pending card geometry to prevent clipping."""
        try:
            if not stats_frame.winfo_exists():
                return
            sf_w = int(stats_frame.winfo_width() or 0) if stats_frame.winfo_ismapped() else 0
            if sf_w <= 100:
                eff_w = CharacterCreationWizardFrame._resolve_effective_window_width_for(stats_frame, 820)
                sf_w = max(480, eff_w - 78)
            if sf_w <= 20:
                sf_w = int(fallback_w)

            half_w = max(180, (sf_w // 2) - 16)
            full_w = max(360, sf_w - 16)
            for pairs, col_avail in ((half_pairs, half_w), (full_pairs, full_w)):
                for k_lbl, v_lbl in pairs:
                    if not k_lbl.winfo_exists() or not v_lbl.winfo_exists():
                        continue
                    kw = int(k_lbl.winfo_reqwidth() or 0)
                    target_wrap = max(96, col_avail - kw - 14)
                    try:
                        cur = int(v_lbl.cget("wraplength") or 0)
                    except Exception:
                        cur = 0
                    if abs(cur - target_wrap) > 2:
                        v_lbl.configure(wraplength=target_wrap)

            body_wrap = max(360, sf_w - 24)
            for lbl in extra_labels:
                if not lbl.winfo_exists():
                    continue
                try:
                    cur = int(lbl.cget("wraplength") or 0)
                except Exception:
                    cur = 0
                if abs(cur - body_wrap) > 4:
                    lbl.configure(wraplength=body_wrap)

            indent_wrap = max(340, sf_w - 40)
            for lbl in indented_labels:
                if not lbl.winfo_exists():
                    continue
                try:
                    cur = int(lbl.cget("wraplength") or 0)
                except Exception:
                    cur = 0
                if abs(cur - indent_wrap) > 4:
                    lbl.configure(wraplength=indent_wrap)
        except Exception:
            pass

    @staticmethod
    def _localize_race_size_word(raw_size: str) -> str:
        """Translate leading D&D 5e creature size category ('Media'/'Piccola') for display."""
        tok = str(raw_size or "Media").split()[0].strip()
        low = tok.lower()
        if low.startswith("piccol") or low == "small":
            return _t("wizard_size_small")
        if low.startswith("medi") or low == "medium":
            return _t("wizard_size_medium")
        return tok

    def _unbind_scroll_mousewheel(self):
        mw = getattr(self, "_scroll_mousewheel_canvas", None)
        if mw is not None:
            try:
                mw.unbind_all("<MouseWheel>")
            except Exception:
                pass
            self._scroll_mousewheel_canvas = None

    def clear_container(self):
        self._unbind_scroll_mousewheel()
        if hasattr(self, "container") and self.container.winfo_exists():
            for widget in self.container.winfo_children():
                widget.destroy()

    def show_step(self):
        self.clear_container()
        step_idx = self.current_step
        self.step_indicator_lbl.config(text=f"Passo {step_idx + 1} di {len(self.steps)}" if get_language() == "it" else f"Step {step_idx + 1} of {len(self.steps)}")
        if hasattr(self, "step_pill_labels"):
            for i, pill in enumerate(self.step_pill_labels):
                if i < step_idx:
                    pill.config(bg="#132B1B", fg="#51CF66", highlightbackground="#2B8A3E")
                elif i == step_idx:
                    pill.config(bg=ACCENT_GOLD, fg="#121316", highlightbackground=ACCENT_GOLD)
                else:
                    pill.config(bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, highlightbackground=BORDER_COLOR)

        # I passi 1, 3 e 4 hanno molti elementi o descrizioni ricche: usiamo una Canvas scorrevole fluida
        if step_idx in (0, 1, 3, 4):
            canvas = tk.Canvas(self.container, bg=BG_COLOR, highlightthickness=0, borderwidth=0)
            scrollbar = ttk.Scrollbar(self.container, orient="vertical", command=canvas.yview)
            scroll_frame = ttk.Frame(canvas)
            canvas_window = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
            cont_w = (
                int(self.container.winfo_width() or 0)
                if self.container.winfo_ismapped() and int(self.container.winfo_width() or 0) > 200
                else self._resolve_effective_window_width_for(self, 820) - 28
            )
            init_cw = max(480, cont_w - 18)
            canvas.itemconfig(canvas_window, width=init_cw)

            def _sync_scroll_geometry(event=None):
                if not canvas.winfo_exists() or not scroll_frame.winfo_exists():
                    return
                c_w = canvas.winfo_width()
                c_h = canvas.winfo_height()
                req_h = scroll_frame.winfo_reqheight()
                if c_w > 1:
                    canvas.itemconfig(canvas_window, width=c_w, height=max(c_h, req_h))
                canvas.configure(scrollregion=canvas.bbox("all"))

            scroll_frame.bind("<Configure>", _sync_scroll_geometry)
            canvas.bind("<Configure>", _sync_scroll_geometry)
            
            def _on_mousewheel(event):
                if canvas.winfo_exists():
                    canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            def _bind_mw(_e=None):
                if canvas.winfo_exists():
                    canvas.bind_all("<MouseWheel>", _on_mousewheel)
                    self._scroll_mousewheel_canvas = canvas
            def _unbind_mw(_e=None):
                self._unbind_scroll_mousewheel()
            canvas.bind("<Enter>", _bind_mw)
            canvas.bind("<Leave>", _unbind_mw)
            scroll_frame.bind("<Enter>", _bind_mw)
            
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            canvas.configure(yscrollcommand=scrollbar.set)
            
            self.scroll_canvas = canvas
            self.steps[step_idx](scroll_frame)
        else:
            self.scroll_canvas = None
            self.steps[step_idx](self.container)
        
        if self.current_step == 0:
            self.prev_btn.config(state=tk.DISABLED)
        else:
            self.prev_btn.config(state=tk.NORMAL)
            
        if self.current_step == len(self.steps) - 1:
            self.next_btn.config(text=_t("wizard_btn_finish"))
        else:
            self.next_btn.config(text=_t("wizard_btn_next"))
        if self.winfo_ismapped():
            try:
                self.update_idletasks()
            except Exception:
                pass

    def _save_current_step_data(self):
        if self.current_step == 0:
            if hasattr(self, "subrace_var"):
                self.char_data["subrace"] = str(self.subrace_var.get() or "").strip()
            if hasattr(self, "high_elf_cantrip_var"):
                self.char_data["high_elf_cantrip"] = str(self.high_elf_cantrip_var.get() or "").strip()
            if hasattr(self, "draconic_ancestry_var"):
                self.char_data["draconic_ancestry"] = str(self.draconic_ancestry_var.get() or "").strip()
        elif self.current_step == 2:
            if hasattr(self, "gen_method_var"):
                self.char_data["gen_method"] = self.gen_method_var.get()
            if hasattr(self, "rolled_pool"):
                self.char_data["rolled_pool"] = list(self.rolled_pool)
            if hasattr(self, "attr_vars"):
                for k in ATTRIBUTES:
                    if k in self.attr_vars:
                        try:
                            self.char_data["attributes"][k] = int(self.attr_vars[k].get())
                        except (ValueError, tk.TclError):
                            pass
        elif self.current_step == 3:
            if hasattr(self, "bg_name_var"):
                self.char_data["background"] = translate_background(self.bg_name_var.get().strip(), "it")
            if hasattr(self, "trait_var"):
                self.char_data["personality_trait"] = self.trait_var.get().strip()
            if hasattr(self, "ideal_var"):
                self.char_data["ideal"] = self.ideal_var.get().strip()
            if hasattr(self, "bond_var"):
                self.char_data["bond"] = self.bond_var.get().strip()
            if hasattr(self, "flaw_var"):
                self.char_data["flaw"] = self.flaw_var.get().strip()
            if hasattr(self, "custom_skill1_var") and self.char_data.get("background") == "Personalizzato":
                self.char_data["background_skills"] = [self.custom_skill1_var.get(), self.custom_skill2_var.get()]
        elif self.current_step == 4:
            if hasattr(self, "name_var"):
                self.char_data["name"] = self.name_var.get().strip()
            if hasattr(self, "camp_var"):
                self.char_data["campaign"] = self.camp_var.get().strip()
            if hasattr(self, "origin_var"):
                self.char_data["origin_place"] = self.origin_var.get().strip()
            if hasattr(self, "align_var"):
                raw_align = translate_alignment(self.align_var.get().strip(), "it")
                if not raw_align or raw_align == ALIGNMENT_NONE or raw_align.startswith("Nessun") or raw_align.startswith("None"):
                    self.char_data["alignment"] = ""
                else:
                    self.char_data["alignment"] = raw_align.split(" ")[0].strip()
            if hasattr(self, "quest_var"):
                self.char_data["personal_quest"] = self.quest_var.get().strip()
            if hasattr(self, "secret_var"):
                self.char_data["secret"] = self.secret_var.get().strip()
            if hasattr(self, "party_tie_var"):
                self.char_data["party_tie"] = self.party_tie_var.get().strip()
            if hasattr(self, "trinket_var"):
                self.char_data["trinket"] = self.trinket_var.get().strip()
            if hasattr(self, "backstory_text"):
                try:
                    self.char_data["backstory"] = self.backstory_text.get("1.0", tk.END).strip()
                except tk.TclError:
                    pass

    def prev_step(self):
        if self.current_step > 0:
            self._save_current_step_data()
            self.current_step -= 1
            self.show_step()

    def next_step(self):
        # Validazione Passo 3: Caratteristiche
        if self.current_step == 2:
            if hasattr(self, "attr_vars"):
                vals = [var.get() for var in self.attr_vars.values()]
                method = (self.gen_method_var.get() if hasattr(self, "gen_method_var") else "Standard Array").lower()
                is_en = get_language() == "en"
                if "point buy" in method:
                    pb_costs = {8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9}
                    if any(v < 8 or v > 15 for v in vals) or sum(pb_costs.get(v, 99) for v in vals) > 27:
                        err_pb = "Point Buy (27 pt) scores must be between 8 and 15 and cost at most 27 points total." if is_en else "Con il metodo Point Buy (27 pt) i punteggi base devono essere compresi tra 8 e 15 e non superare 27 punti totali."
                        messagebox.showerror(_t("error"), err_pb)
                        return
                elif "4d6" in method:
                    pool = getattr(self, "rolled_pool", None)
                    if any(v < 3 or v > 18 for v in vals) or (pool and sorted(vals, reverse=True) != sorted(pool, reverse=True)):
                        err_4d6 = "Assign each of the 6 rolled 4d6 scores to a different ability." if is_en else "Assegna ciascuno dei 6 punteggi generati con i dadi (4d6) a una caratteristica diversa."
                        messagebox.showerror(_t("error"), err_4d6)
                        return
                else:
                    if len(set(vals)) != len(STANDARD_ARRAY) or sorted(vals, reverse=True) != STANDARD_ARRAY:
                        messagebox.showerror(_t("error"), _t("wizard_err_standard_array"))
                        return
                self._save_current_step_data()

        # Salvataggio Passo 4: Background & Competenze
        if self.current_step == 3:
            self._save_current_step_data()

        # Validazione & Creazione Passo 5: Dettagli Finali & Narrativa
        if self.current_step == 4:
            self._save_current_step_data()
            if not self.char_data.get("name"):
                messagebox.showerror(_t("error"), _t("wizard_msg_name_required"))
                return
            self.finish_creation()
            return

        self.current_step += 1
        self.show_step()

    # -------------------------------------------------------------------------
    # PASSO 1: RAZZA
    # -------------------------------------------------------------------------
    def open_races_comparison_dialog(self):
        """Apre una finestra modale con il compendio comparativo avanzato Master-Detail di tutte le 9 razze 5e."""
        parent_win = self.winfo_toplevel()
        top = tk.Toplevel(parent_win)
        top.title(_t("wizard_dlg_races_title"))
        top.geometry("1060x650")
        top.minsize(920, 520)
        apply_modern_window_style(top)
        top.transient(parent_win)
        top.grab_set()

        # Header Frame
        header_frame = ttk.Frame(top, padding=(14, 10, 14, 6))
        header_frame.pack(fill=tk.X)
        ttk.Label(header_frame, text=_t("wizard_dlg_races_header"), style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header_frame,
            text=_t("wizard_step1_filter_hint"),
            style="Muted.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # Search & Filter Frame
        filter_bar = ttk.Frame(top, padding=(14, 2, 14, 8))
        filter_bar.pack(fill=tk.X)

        ttk.Label(filter_bar, text=_t("wizard_search_label"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD).pack(side=tk.LEFT, padx=(0, 6))
        search_var = tk.StringVar()
        search_entry = ttk.Entry(filter_bar, textvariable=search_var, width=22)
        search_entry.pack(side=tk.LEFT, padx=(0, 10))

        filter_category_var = tk.StringVar(value="Tutte")

        filter_chips = [
            (_t("wizard_chip_all"), "Tutte"),
            (_t("wizard_chip_res"), "Resistenze"),
            (_t("wizard_chip_darkvision"), "Scurovisione"),
            (_t("wizard_chip_small"), "Piccola"),
            (_t("wizard_chip_melee"), "Mischia"),
            (_t("wizard_chip_magic"), "Magiche"),
        ]

        def _set_cat_filter(cat_val):
            filter_category_var.set(cat_val)
            _refresh_table()

        chips_frame = ttk.Frame(filter_bar)
        chips_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        chip_buttons = {}
        for chip_label, chip_val in filter_chips:
            b = ttk.Button(
                chips_frame,
                text=chip_label,
                style="Primary.TButton" if chip_val == "Tutte" else "Dark.TButton",
                command=lambda cv=chip_val: _set_cat_filter(cv)
            )
            b.pack(side=tk.LEFT, padx=3)
            chip_buttons[chip_val] = b

        # Master-Detail PanedWindow
        main_paned = ttk.PanedWindow(top, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 6))

        # Left: Table Frame (~60%)
        table_frame = ttk.Frame(main_paned, style="Surface.TFrame")
        main_paned.add(table_frame, weight=3)

        # Right: Preview Detail Frame (~40%)
        preview_container = ttk.Frame(main_paned, style="Card.TFrame", padding=1)
        main_paned.add(preview_container, weight=2)

        # Table Treeview
        columns = ("razza", "bonus", "tratti", "resistenze", "taglia_vel", "classi")
        tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        tree.heading("razza", text=_t("wizard_lbl_race").replace("🧬 ", "").replace(":", ""))
        tree.heading("bonus", text=_t("wizard_stat_bonus"))
        tree.heading("tratti", text=_t("wizard_traits_key"))
        tree.heading("resistenze", text=_t("wizard_resistances_defenses").replace("🛡️ ", "").replace(":", ""))
        tree.heading("taglia_vel", text=_t("wizard_dlg_races_taglia_vel"))
        tree.heading("classi", text=_t("wizard_dlg_races_classi"))

        tree.column("razza", width=105, anchor="w")
        tree.column("bonus", width=155, anchor="w")
        tree.column("tratti", width=180, anchor="w")
        tree.column("resistenze", width=160, anchor="w")
        tree.column("taglia_vel", width=85, anchor="center")
        tree.column("classi", width=150, anchor="w")

        v_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        h_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        tree.grid(row=0, column=0, sticky="nsew")
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Preview Scrollable Canvas setup
        preview_canvas = tk.Canvas(preview_container, bg=SURFACE_COLOR, highlightthickness=0)
        preview_scrollbar = ttk.Scrollbar(preview_container, orient="vertical", command=preview_canvas.yview)
        preview_inner = ttk.Frame(preview_canvas, style="Surface.TFrame", padding=12)

        preview_canvas.configure(yscrollcommand=preview_scrollbar.set)
        preview_canvas_window = preview_canvas.create_window((0, 0), window=preview_inner, anchor="nw")

        def _on_preview_config(event):
            preview_canvas.itemconfig(preview_canvas_window, width=event.width)
            preview_canvas.configure(scrollregion=preview_canvas.bbox("all"))

        def _on_inner_config(event):
            preview_canvas.configure(scrollregion=preview_canvas.bbox("all"))

        preview_canvas.bind("<Configure>", _on_preview_config)
        preview_inner.bind("<Configure>", _on_inner_config)

        def _on_mousewheel(event):
            try:
                preview_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass

        preview_canvas.bind("<MouseWheel>", _on_mousewheel)
        preview_inner.bind("<MouseWheel>", _on_mousewheel)

        preview_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        preview_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        selected_race_name = [self.char_data.get("race", "Umano")]

        def _select_and_close():
            sel = tree.selection()
            chosen = sel[0] if sel else selected_race_name[0]
            if chosen:
                if hasattr(self, "race_var"):
                    self.race_var.set(chosen)
            top.destroy()

        def _render_preview(r_name):
            selected_race_name[0] = r_name
            for widget in preview_inner.winfo_children():
                widget.destroy()

            r_info = get_race_info(r_name)

            # Race Header
            hdr = ttk.Frame(preview_inner, style="Surface.TFrame")
            hdr.pack(fill=tk.X, pady=(0, 6))

            icon = r_info.get("icon", "🧬")
            ttk.Label(
                hdr,
                text=f"{icon} {r_name}",
                font=("Georgia", 16, "bold"),
                foreground=ACCENT_GOLD,
                style="Surface.TLabel"
            ).pack(anchor="w")

            ttk.Label(
                hdr,
                text=r_info.get("tagline", ""),
                font=("Segoe UI", 9, "italic"),
                foreground=TEXT_COLOR,
                wraplength=340,
                justify=tk.LEFT,
                style="Surface.TLabel"
            ).pack(anchor="w", pady=(3, 0))

            ttk.Separator(preview_inner, orient="horizontal").pack(fill=tk.X, pady=6)

            # Quick Specs Matrix
            specs_frame = ttk.Frame(preview_inner, style="Surface.TFrame")
            specs_frame.pack(fill=tk.X, pady=(0, 6))

            def _add_spec(parent, icon_char, label, value, val_color=TEXT_COLOR):
                f = ttk.Frame(parent, style="Surface.TFrame")
                f.pack(fill=tk.X, pady=1)
                ttk.Label(f, text=f"{icon_char} {label}:", font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(side=tk.LEFT)
                ttk.Label(f, text=f" {value}", font=("Segoe UI", 9), foreground=val_color, wraplength=250, justify=tk.LEFT, style="Surface.TLabel").pack(side=tk.LEFT, fill=tk.X, expand=True)

            _add_spec(specs_frame, "⚡", _t("wizard_stat_bonus"), r_info.get("bonuses_display", ""), "#51CF66")
            _add_spec(specs_frame, "🏃", _t("wizard_lbl_speed_size").replace("🏃 ", "").replace(":", ""), f"{r_info.get('speed', 30)} ft  •  {r_info.get('size', 'Media')}")
            _add_spec(specs_frame, "👁️", _t("wizard_senses").replace("👁️ ", "").replace(":", ""), r_info.get("vision", _t("wizard_vision_normal")))
            _add_spec(specs_frame, "🗣️", _t("wizard_languages").replace("🗣️ ", "").replace(":", ""), r_info.get("languages", _t("wizard_languages_common")))
            _add_spec(specs_frame, "⏳", _t("wizard_lifespan").replace("⏳ ", "").replace(":", ""), r_info.get("lifespan", ""))

            # Resistenze & Difese Highlight Box
            res_val = r_info.get("resistances", _t("wizard_resistances_none"))
            res_box = ttk.LabelFrame(preview_inner, text=_t("wizard_dlg_res_box"), padding=(8, 6))
            res_box.pack(fill=tk.X, pady=6)
            ttk.Label(
                res_box,
                text=res_val,
                font=("Segoe UI", 9, "bold" if res_val not in ("Nessuna", "None") else "normal"),
                foreground="#4DABF7" if res_val not in ("Nessuna", "None") else TEXT_MUTED,
                wraplength=330,
                justify=tk.LEFT,
                style="Surface.TLabel"
            ).pack(anchor="w")

            # Sinergie & Classi Ideali Box
            syn_box = ttk.LabelFrame(preview_inner, text=_t("wizard_dlg_syn_box"), padding=(8, 6))
            syn_box.pack(fill=tk.X, pady=6)
            best_cls = r_info.get("best_classes", "")
            if best_cls:
                ttk.Label(
                    syn_box,
                    text=f"🎯 {_t('wizard_optimal_for')}: {best_cls}",
                    font=("Segoe UI", 9, "bold"),
                    foreground=ACCENT_GOLD_LIGHT,
                    wraplength=330,
                    justify=tk.LEFT,
                    style="Surface.TLabel"
                ).pack(anchor="w", pady=(0, 3))
            ttk.Label(
                syn_box,
                text=r_info.get("synergies", ""),
                font=("Segoe UI", 9),
                foreground=TEXT_COLOR,
                wraplength=330,
                justify=tk.LEFT,
                style="Surface.TLabel"
            ).pack(anchor="w")

            # Tratti Razziali Completi
            traits = r_info.get("traits", [])
            if traits:
                traits_box = ttk.LabelFrame(preview_inner, text=f"{_t('wizard_dlg_traits_box')} ({len(traits)})", padding=(8, 6))
                traits_box.pack(fill=tk.X, pady=6)
                for t_name, t_desc in traits:
                    t_frame = ttk.Frame(traits_box, style="Surface.TFrame")
                    t_frame.pack(fill=tk.X, pady=(2, 4))
                    ttk.Label(
                        t_frame,
                        text=f"• {t_name}",
                        font=("Segoe UI", 9, "bold"),
                        foreground=ACCENT_GOLD,
                        style="Surface.TLabel"
                    ).pack(anchor="w")
                    ttk.Label(
                        t_frame,
                        text=t_desc,
                        font=("Segoe UI", 8),
                        foreground=TEXT_COLOR,
                        wraplength=325,
                        justify=tk.LEFT,
                        style="Surface.TLabel"
                    ).pack(anchor="w", padx=(10, 0))

            # Sottorazze & Varianti
            subraces = r_info.get("subraces_preview", [])
            if subraces:
                sub_box = ttk.LabelFrame(preview_inner, text=f"{_t('wizard_dlg_subraces_box')} ({len(subraces)})", padding=(8, 6))
                sub_box.pack(fill=tk.X, pady=6)
                for sub in subraces:
                    ttk.Label(
                        sub_box,
                        text=f"• {sub}",
                        font=("Segoe UI", 8),
                        foreground=TEXT_MUTED,
                        wraplength=325,
                        justify=tk.LEFT,
                        style="Surface.TLabel"
                    ).pack(anchor="w", pady=1)

            # Action button in preview card
            ttk.Button(
                preview_inner,
                text=f"✓ {_t('wizard_btn_choose_race').replace('✓ ', '')}",
                style="Primary.TButton",
                command=_select_and_close
            ).pack(fill=tk.X, pady=(10, 4))

        def _refresh_table(*args):
            cat = filter_category_var.get()
            query = search_var.get().strip().lower()

            for chip_val, btn in chip_buttons.items():
                if chip_val == cat:
                    btn.configure(style="Primary.TButton")
                else:
                    btn.configure(style="Dark.TButton")

            # Clear current items
            for item in tree.get_children():
                tree.delete(item)

            filtered_races = []
            for r_name, r_info in RACES.items():
                tags = r_info.get("category_tags", [])
                res = r_info.get("resistances", "")
                size = r_info.get("size", "")
                vision = r_info.get("vision", "")
                bonuses = r_info.get("bonuses", {})

                # Category match
                if cat == "Resistenze":
                    if not (any(t in ["Resistenze", "Immunità/Difese"] for t in tags) or "Resistenza" in res or "Immunità" in res or "Vantaggio" in res):
                        continue
                elif cat == "Scurovisione":
                    if "Scurovisione" not in vision:
                        continue
                elif cat == "Piccola":
                    if "Piccola" not in size:
                        continue
                elif cat == "Mischia":
                    if not (any(t in ["Mischia/Forza", "Destrezza"] for t in tags) or "FOR" in bonuses or "COS" in bonuses):
                        continue
                elif cat == "Magiche":
                    if not (any(t in ["Magia Innata", "Carisma/Versatilità"] for t in tags) or any(k in bonuses for k in ["INT", "CAR", "SAG"])):
                        continue

                # Query match
                if query:
                    haystack = (
                        f"{r_name} {r_info.get('bonuses_display', '')} {r_info.get('key_traits_summary', '')} "
                        f"{r_info.get('resistances', '')} {r_info.get('best_classes', '')} {r_info.get('synergies', '')} "
                        f"{r_info.get('tagline', '')} {r_info.get('size', '')} {r_info.get('languages', '')}"
                    ).lower()
                    if query not in haystack:
                        continue

                filtered_races.append((r_name, r_info))

            for r_name, r_info in filtered_races:
                icon = r_info.get("icon", "")
                disp_name = f"{icon} {r_name}" if icon else r_name
                size_short = r_info.get("size", "Media").split()[0]
                speed_str = f"{r_info.get('speed', 30)} ft"
                taglia_vel = f"{size_short} | {speed_str}"
                tree.insert(
                    "",
                    tk.END,
                    iid=r_name,
                    values=(
                        disp_name,
                        r_info.get("bonuses_display", ""),
                        r_info.get("key_traits_summary", ""),
                        r_info.get("resistances", ""),
                        taglia_vel,
                        r_info.get("best_classes", "")
                    )
                )

            # Auto-select row if matches current or first
            current_target = selected_race_name[0]
            if current_target in tree.get_children():
                tree.selection_set(current_target)
                tree.focus(current_target)
                tree.see(current_target)
                _render_preview(current_target)
            elif tree.get_children():
                first = tree.get_children()[0]
                tree.selection_set(first)
                tree.focus(first)
                tree.see(first)
                _render_preview(first)

        def _on_tree_select(event=None):
            sel = tree.selection()
            if sel:
                chosen = sel[0]
                _render_preview(chosen)

        tree.bind("<<TreeviewSelect>>", _on_tree_select)
        tree.bind("<Double-1>", lambda e: _select_and_close())
        search_var.trace_add("write", _refresh_table)

        # Initial population
        _refresh_table()

        # Bottom Bar
        btn_bar = ttk.Frame(top, style="Surface.TFrame", padding=(14, 10))
        btn_bar.pack(fill=tk.X, side=tk.BOTTOM)

        ttk.Button(btn_bar, text=_t("cancel"), command=top.destroy, style="Dark.TButton").pack(side=tk.LEFT)
        ttk.Label(
            btn_bar,
            text=_t("wizard_dlg_race_tip"),
            style="Muted.TLabel"
        ).pack(side=tk.LEFT, padx=16)
        ttk.Button(btn_bar, text=_t("wizard_btn_choose_race"), command=_select_and_close, style="Primary.TButton").pack(side=tk.RIGHT)

    def build_step_race(self, parent=None):
        parent = parent or self.container
        
        # Header descrittivo
        header_frame = ttk.Frame(parent)
        header_frame.pack(fill=tk.X, pady=(0, 6))
        
        ttk.Label(header_frame, text=_t("wizard_step1_title"), style="Title.TLabel").pack(anchor="center")
        step1_desc_lbl = ttk.Label(
            header_frame,
            text=_t("wizard_step1_desc"),
            style="Muted.TLabel",
            justify=tk.CENTER,
            wraplength=640
        )
        step1_desc_lbl.pack(anchor="center", pady=(2, 0))

        # Barra di selezione razza con pulsanti rapido precedente/successivo e tabella comparativa
        sel_frame = ttk.Frame(parent, style="Surface.TFrame", padding=(10, 8))
        sel_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(sel_frame, text=_t("wizard_lbl_race"), font=("Segoe UI", 11, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(side=tk.LEFT, padx=(5, 10))
        
        race_list = list(RACES.keys())
        current_race = self.char_data.get("race", "Umano")
        if current_race not in race_list:
            current_race = race_list[0]
            
        self.race_var = tk.StringVar(value=translate_race(current_race))
        
        def _prev_race():
            r = translate_race(self.race_var.get(), "it")
            idx = race_list.index(r) if r in race_list else 0
            new_r = race_list[(idx - 1) % len(race_list)]
            self.race_var.set(translate_race(new_r))
            
        def _next_race():
            r = translate_race(self.race_var.get(), "it")
            idx = race_list.index(r) if r in race_list else 0
            new_r = race_list[(idx + 1) % len(race_list)]
            self.race_var.set(translate_race(new_r))

        btn_prev = ttk.Button(sel_frame, text=_t("btn_prev"), width=8, command=_prev_race, style="Dark.TButton")
        btn_prev.pack(side=tk.LEFT, padx=3)
        
        display_race_list = [translate_race(r) for r in race_list]
        cb = ttk.Combobox(sel_frame, textvariable=self.race_var, values=display_race_list, state="readonly", font=("Georgia", 11, "bold"), width=16)
        cb.pack(side=tk.LEFT, padx=6)
        
        btn_next = ttk.Button(sel_frame, text=_t("btn_next_arrow"), width=8, command=_next_race, style="Dark.TButton")
        btn_next.pack(side=tk.LEFT, padx=3)
        
        btn_compare = ttk.Button(sel_frame, text=_t("wizard_btn_comparison_table"), command=self.open_races_comparison_dialog, style="Gold.TButton")
        btn_compare.pack(side=tk.RIGHT, padx=5)

        size_badge_lbl = ttk.Label(sel_frame, text="", style="BadgeBlue.TLabel")
        size_badge_lbl.pack(side=tk.RIGHT, padx=8)

        # Barra Opzioni Sottorazza / Bonus Mezzelfo
        sub_sel_frame = ttk.Frame(parent, style="Surface.TFrame", padding=(10, 6))
        self.subrace_var = tk.StringVar(value=self.char_data.get("subrace", ""))
        sub_lbl = ttk.Label(sub_sel_frame, text=_t("wizard_lbl_subrace"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        sub_cb = ttk.Combobox(sub_sel_frame, textvariable=self.subrace_var, state="readonly", font=("Segoe UI", 10), width=24)

        he_stats = ["FOR", "DES", "COS", "INT", "SAG"]
        cur_he = self.char_data.get("half_elf_bonuses", ["DES", "COS"])
        if isinstance(cur_he, dict):
            cur_he = list(cur_he.keys())
        self.he_bon1_var = tk.StringVar(value=cur_he[0] if len(cur_he) > 0 else "DES")
        self.he_bon2_var = tk.StringVar(value=cur_he[1] if len(cur_he) > 1 else "COS")
        he_lbl = ttk.Label(sub_sel_frame, text=_t("wizard_half_elf_bonus"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        he_cb1 = ttk.Combobox(sub_sel_frame, textvariable=self.he_bon1_var, values=he_stats, state="readonly", width=6)
        he_cb2 = ttk.Combobox(sub_sel_frame, textvariable=self.he_bon2_var, values=he_stats, state="readonly", width=6)

        from common.starter_equipment import get_supported_wizard_cantrips
        from common.character_schema import DRACONIC_ANCESTRY_TABLE
        _wiz_cantrip_names = [c["name_it"] for c in get_supported_wizard_cantrips()]
        _init_he_c = str(self.char_data.get("high_elf_cantrip") or "Luce").strip()
        if _init_he_c not in _wiz_cantrip_names and _wiz_cantrip_names:
            _init_he_c = "Luce" if "Luce" in _wiz_cantrip_names else _wiz_cantrip_names[0]
        self.high_elf_cantrip_var = tk.StringVar(value=_init_he_c)
        he_c_lbl = ttk.Label(sub_sel_frame, text="Trucchetto Mago (INT):", font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        he_c_cb = ttk.Combobox(sub_sel_frame, textvariable=self.high_elf_cantrip_var, values=_wiz_cantrip_names, state="readonly", width=20)

        _drac_names = list(DRACONIC_ANCESTRY_TABLE.keys())
        _init_drac = str(self.char_data.get("draconic_ancestry") or "Rosso").strip()
        if _init_drac not in _drac_names:
            _init_drac = "Rosso"
        self.draconic_ancestry_var = tk.StringVar(value=_init_drac)
        drac_lbl = ttk.Label(sub_sel_frame, text="Ascendenza Draconica:", font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        drac_cb = ttk.Combobox(sub_sel_frame, textvariable=self.draconic_ancestry_var, values=_drac_names, state="readonly", width=12)

        def _on_subrace_or_he_change(*_a):
            sub_val = self.subrace_var.get()
            self.char_data["subrace"] = sub_val
            self.char_data["high_elf_cantrip"] = self.high_elf_cantrip_var.get().strip()
            self.char_data["draconic_ancestry"] = self.draconic_ancestry_var.get().strip()
            b1 = self.he_bon1_var.get()
            b2 = self.he_bon2_var.get()
            if b1 == b2:
                for alt in he_stats:
                    if alt != b1:
                        b2 = alt
                        self.he_bon2_var.set(b2)
                        break
            self.char_data["half_elf_bonuses"] = [b1, b2]
            if translate_race(self.race_var.get(), "it") == "Elfo":
                if "alto" in sub_val.lower() or "high" in sub_val.lower():
                    he_c_lbl.pack(side=tk.LEFT, padx=(10, 4))
                    he_c_cb.pack(side=tk.LEFT, padx=2)
                else:
                    he_c_lbl.pack_forget()
                    he_c_cb.pack_forget()

        self.subrace_var.trace_add("write", _on_subrace_or_he_change)
        self.he_bon1_var.trace_add("write", _on_subrace_or_he_change)
        self.he_bon2_var.trace_add("write", _on_subrace_or_he_change)
        self.high_elf_cantrip_var.trace_add("write", _on_subrace_or_he_change)
        self.draconic_ancestry_var.trace_add("write", _on_subrace_or_he_change)

        # Barra Opzionale Tasha's Cauldron of Everything: Personalizzazione Origine (TCE p. 7)
        tasha_frame = ttk.Frame(parent, style="Surface.TFrame", padding=(10, 5))
        tasha_frame.pack(fill=tk.X, pady=(0, 6))
        self.tasha_origin_var = tk.BooleanVar(value=bool(self.char_data.get("tasha_origin", False)))
        self.tasha_mode_var = tk.StringVar(value=self.char_data.get("tasha_mode", "+2/+1"))
        tasha_saved = self.char_data.get("tasha_stats", ["FOR", "COS", "DES"])
        self.tasha_s1_var = tk.StringVar(value=tasha_saved[0] if len(tasha_saved) > 0 else "FOR")
        self.tasha_s2_var = tk.StringVar(value=tasha_saved[1] if len(tasha_saved) > 1 else "COS")
        self.tasha_s3_var = tk.StringVar(value=tasha_saved[2] if len(tasha_saved) > 2 else "DES")
        self.tasha_prof_swap_var = tk.StringVar(value=self.char_data.get("tasha_prof_swap", ""))

        tasha_chk = ttk.Checkbutton(
            tasha_frame,
            text=_t("wizard_tasha_custom_origins"),
            variable=self.tasha_origin_var,
        )
        tasha_chk.pack(side=tk.LEFT, padx=(0, 8))
        tasha_mode_cb = ttk.Combobox(tasha_frame, textvariable=self.tasha_mode_var, values=["+2/+1", "+1/+1/+1"], state="readonly", width=9)
        tasha_cb1 = ttk.Combobox(tasha_frame, textvariable=self.tasha_s1_var, values=ATTRIBUTES, state="readonly", width=5)
        tasha_cb2 = ttk.Combobox(tasha_frame, textvariable=self.tasha_s2_var, values=ATTRIBUTES, state="readonly", width=5)
        tasha_cb3 = ttk.Combobox(tasha_frame, textvariable=self.tasha_s3_var, values=ATTRIBUTES, state="readonly", width=5)
        tasha_swap_lbl = ttk.Label(tasha_frame, text=_t("wizard_tasha_prof_swap"), font=("Segoe UI", 8), style="Surface.TLabel")
        tasha_swap_ent = ttk.Entry(tasha_frame, textvariable=self.tasha_prof_swap_var, width=16)

        def _sync_tasha_state(*_a):
            on = bool(self.tasha_origin_var.get())
            self.char_data["tasha_origin"] = on
            mode = self.tasha_mode_var.get() or "+2/+1"
            self.char_data["tasha_mode"] = mode
            s1, s2, s3 = self.tasha_s1_var.get(), self.tasha_s2_var.get(), self.tasha_s3_var.get()
            if s2 == s1:
                s2 = next((x for x in ATTRIBUTES if x != s1), "COS")
                self.tasha_s2_var.set(s2)
            if s3 in (s1, s2):
                s3 = next((x for x in ATTRIBUTES if x not in (s1, s2)), "DES")
                self.tasha_s3_var.set(s3)
            self.char_data["tasha_stats"] = [s1, s2, s3]
            self.char_data["tasha_prof_swap"] = self.tasha_prof_swap_var.get().strip()
            for w in (tasha_mode_cb, tasha_cb1, tasha_cb2, tasha_cb3, tasha_swap_lbl, tasha_swap_ent):
                w.pack_forget()
            if on:
                tasha_mode_cb.pack(side=tk.LEFT, padx=3)
                tasha_cb1.pack(side=tk.LEFT, padx=2)
                tasha_cb2.pack(side=tk.LEFT, padx=2)
                if mode == "+1/+1/+1":
                    tasha_cb3.pack(side=tk.LEFT, padx=2)
                tasha_swap_lbl.pack(side=tk.LEFT, padx=(8, 2))
                tasha_swap_ent.pack(side=tk.LEFT, padx=2)

        for _v in (self.tasha_origin_var, self.tasha_mode_var, self.tasha_s1_var, self.tasha_s2_var, self.tasha_s3_var, self.tasha_prof_swap_var):
            _v.trace_add("write", _sync_tasha_state)
        _sync_tasha_state()

        # Scheda Dettagli Razza (Card)
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Testata della card
        top_frame = ttk.Frame(card, style="Surface.TFrame")
        top_frame.pack(fill=tk.X, pady=(0, 6))
        
        name_lbl = ttk.Label(top_frame, text="", font=("Georgia", 16, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        name_lbl.pack(anchor="w")
        
        tagline_lbl = ttk.Label(top_frame, text="", font=("Segoe UI", 10, "italic"), foreground=TEXT_COLOR, wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        tagline_lbl.pack(anchor="w", pady=(2, 6))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Griglia Quick Stats
        stats_frame = ttk.Frame(card, style="Surface.TFrame")
        stats_frame.pack(fill=tk.X, pady=(2, 8))
        stats_frame.columnconfigure(0, weight=1, uniform="race_stats_col")
        stats_frame.columnconfigure(1, weight=1, uniform="race_stats_col")
        
        # Cella 1: Bonus Caratteristiche
        cell_bon = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_bon.grid(row=0, column=0, sticky="ew", padx=6, pady=3)
        bon_key_lbl = ttk.Label(cell_bon, text=f"{_t('wizard_stat_bonus').rstrip(':')}:", font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        bon_key_lbl.pack(side=tk.LEFT, anchor="nw")
        bon_val_lbl = ttk.Label(cell_bon, text="", font=("Segoe UI", 9, "bold"), foreground="#51CF66", wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        bon_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)
        
        # Cella 2: Velocità & Taglia
        cell_speed = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_speed.grid(row=0, column=1, sticky="ew", padx=6, pady=3)
        speed_key_lbl = ttk.Label(cell_speed, text=_t("wizard_lbl_speed_size"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        speed_key_lbl.pack(side=tk.LEFT, anchor="nw")
        speed_val_lbl = ttk.Label(cell_speed, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        speed_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)
        
        # Cella 3: Sensi Speciali
        cell_vis = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_vis.grid(row=1, column=0, sticky="ew", padx=6, pady=3)
        vis_key_lbl = ttk.Label(cell_vis, text=_t("wizard_senses"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        vis_key_lbl.pack(side=tk.LEFT, anchor="nw")
        vis_val_lbl = ttk.Label(cell_vis, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        vis_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)
        
        # Cella 4: Linguaggi
        cell_lang = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_lang.grid(row=1, column=1, sticky="ew", padx=6, pady=3)
        lang_key_lbl = ttk.Label(cell_lang, text=_t("wizard_languages"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        lang_key_lbl.pack(side=tk.LEFT, anchor="nw")
        lang_val_lbl = ttk.Label(cell_lang, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        lang_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)

        # Cella 5: Resistenze & Difese
        cell_res = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_res.grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=3)
        res_key_lbl = ttk.Label(cell_res, text=_t("wizard_resistances_defenses"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        res_key_lbl.pack(side=tk.LEFT, anchor="nw")
        res_val_lbl = ttk.Label(cell_res, text="", font=("Segoe UI", 9, "bold"), foreground="#4DABF7", wraplength=440, justify=tk.LEFT, style="Surface.TLabel")
        res_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)

        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)

        # Sezione: Sinergie di Classe & Consigli
        synergy_box = ttk.Frame(card, style="Surface.TFrame", padding=(8, 6))
        synergy_box.pack(fill=tk.X, pady=(2, 6))
        ttk.Label(synergy_box, text=_t("wizard_class_synergies"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD_LIGHT, style="Surface.TLabel").pack(anchor="w")
        synergy_lbl = ttk.Label(synergy_box, text="", font=("Segoe UI", 9), wraplength=620, justify=tk.LEFT, style="Surface.TLabel")
        synergy_lbl.pack(anchor="w", padx=(10, 0), pady=(1, 2))

        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 1: Panoramica Narrativa
        ttk.Label(card, text=_t("wizard_overview_lore"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        overview_lbl = ttk.Label(card, text="", font=("Segoe UI", 9), wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        overview_lbl.pack(anchor="w", pady=(2, 8))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 2: Tratti Razziali Innati
        ttk.Label(card, text=_t("wizard_lbl_traits"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        traits_container = ttk.Frame(card, style="Surface.TFrame")
        traits_container.pack(fill=tk.X, pady=(2, 8))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 3: Sottorazze & Varianti
        ttk.Label(card, text=_t("wizard_subraces_variants"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        subraces_lbl = ttk.Label(card, text="", font=("Segoe UI", 9), wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        subraces_lbl.pack(anchor="w", pady=(2, 6))

        # Sezione 4: Longevità
        lifespan_box = ttk.Frame(card, style="Surface.TFrame", padding=(8, 4))
        lifespan_box.pack(fill=tk.X, pady=(2, 4))
        ttk.Label(lifespan_box, text=_t("wizard_lifespan"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(side=tk.LEFT)
        lifespan_lbl = ttk.Label(lifespan_box, text="", font=("Segoe UI", 9), style="Surface.TLabel")
        lifespan_lbl.pack(side=tk.LEFT, padx=6)
        
        trait_desc_lbls = []

        def _sync_race_wraplengths(_event=None):
            self._sync_two_col_stats_wraplengths(
                stats_frame,
                half_pairs=[
                    (bon_key_lbl, bon_val_lbl),
                    (speed_key_lbl, speed_val_lbl),
                    (vis_key_lbl, vis_val_lbl),
                    (lang_key_lbl, lang_val_lbl),
                ],
                full_pairs=[(res_key_lbl, res_val_lbl)],
                extra_labels=(step1_desc_lbl, tagline_lbl, overview_lbl, subraces_lbl),
                indented_labels=(synergy_lbl, *trait_desc_lbls),
            )

        stats_frame.bind("<Configure>", _sync_race_wraplengths)
        card.bind("<Configure>", _sync_race_wraplengths)

        def update_desc(*args):
            raw_r = self.race_var.get()
            r = translate_race(raw_r, "it")
            self.char_data["race"] = r
            if r in RACES:
                info = get_race_info(r)
                sub_dict = info.get("subraces", {})
                for w in sub_sel_frame.winfo_children():
                    w.pack_forget()
                if sub_dict:
                    sub_names = list(sub_dict.keys())
                    if self.subrace_var.get() not in sub_names:
                        self.subrace_var.set(sub_names[0])
                    sub_cb.config(values=sub_names)
                    sub_lbl.pack(side=tk.LEFT, padx=(5, 8))
                    sub_cb.pack(side=tk.LEFT, padx=4)
                    if r == "Elfo" and ("alto" in self.subrace_var.get().lower() or "high" in self.subrace_var.get().lower()):
                        he_c_lbl.pack(side=tk.LEFT, padx=(10, 4))
                        he_c_cb.pack(side=tk.LEFT, padx=2)
                    sub_sel_frame.pack(fill=tk.X, pady=(0, 8), before=card)
                elif r == "Mezzelfo":
                    self.subrace_var.set("")
                    he_lbl.pack(side=tk.LEFT, padx=(5, 8))
                    he_cb1.pack(side=tk.LEFT, padx=4)
                    he_cb2.pack(side=tk.LEFT, padx=4)
                    sub_sel_frame.pack(fill=tk.X, pady=(0, 8), before=card)
                elif r == "Draconide":
                    self.subrace_var.set("")
                    drac_lbl.pack(side=tk.LEFT, padx=(5, 8))
                    drac_cb.pack(side=tk.LEFT, padx=4)
                    sub_sel_frame.pack(fill=tk.X, pady=(0, 8), before=card)
                else:
                    self.subrace_var.set("")
                    sub_sel_frame.pack_forget()
                size_word = self._localize_race_size_word(info.get("size", "Media"))
                name_lbl.config(text=f"{_t('lbl_race', default='Razza').rstrip(':')}: {translate_race(r)}")
                size_badge_lbl.config(text=f"🏃 {info.get('speed', 30)} ft | {size_word}")
                tagline_lbl.config(text=f'"{info.get("tagline", "")}"')
                bon_val_lbl.config(text=info.get("bonuses_display", ""))
                speed_val_lbl.config(text=f"{info.get('speed', 30)} ft ({round(info.get('speed', 30)*0.3)} m) | {_t('wizard_size')} {size_word}")
                vis_val_lbl.config(text=info.get("vision", _t("wizard_vision_normal")))
                lang_val_lbl.config(text=info.get("languages", _t("wizard_languages_common")))
                res_val_lbl.config(text=info.get("resistances", _t("wizard_resistances_none")))
                best_cls = info.get("best_classes", "")
                best_prefix = f"🎯 {_t('wizard_optimal_for')}: {best_cls}\n" if best_cls else ""
                synergy_lbl.config(text=f"{best_prefix}{info.get('synergies', '')}")
                overview_lbl.config(text=info.get("overview", ""))
                lifespan_lbl.config(text=info.get("lifespan", ""))
                
                subs = info.get("subraces_preview", [])
                subraces_lbl.config(text="\n".join(f"• {sub}" for sub in subs))
                
                # Rigenera blocchi tratti razziali
                trait_desc_lbls.clear()
                for w in traits_container.winfo_children():
                    w.destroy()
                for t_name, t_desc in info.get("traits", []):
                    t_row = ttk.Frame(traits_container, style="Surface.TFrame")
                    t_row.pack(fill=tk.X, pady=2)
                    ttk.Label(t_row, text=f"• {t_name}:", font=("Segoe UI", 9, "bold"), foreground="#F59E0B", style="Surface.TLabel").pack(anchor="w")
                    td_lbl = ttk.Label(t_row, text=t_desc, font=("Segoe UI", 9), wraplength=630, justify=tk.LEFT, style="Surface.TLabel")
                    td_lbl.pack(anchor="w", padx=(12, 0), pady=(1, 2))
                    trait_desc_lbls.append(td_lbl)
                    
                _sync_race_wraplengths()
                if hasattr(self, "scroll_canvas") and self.scroll_canvas and self.scroll_canvas.winfo_exists():
                    try:
                        self.scroll_canvas.update_idletasks()
                        self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all"))
                        self.scroll_canvas.yview_moveto(0.0)
                    except Exception:
                        pass

        self.race_var.trace_add("write", update_desc)
        update_desc()
    # -------------------------------------------------------------------------
    # PASSO 2: CLASSE
    # -------------------------------------------------------------------------
    def open_classes_comparison_dialog(self):
        """Apre una finestra modale con la tabella comparativa di tutte le 12 classi 5e."""
        parent_win = self.winfo_toplevel()
        top = tk.Toplevel(parent_win)
        top.title(_t("wizard_dlg_classes_title"))
        top.geometry("860x520")
        top.minsize(750, 400)
        apply_modern_window_style(top)
        top.transient(parent_win)
        top.grab_set()

        header_frame = ttk.Frame(top, padding=(12, 10))
        header_frame.pack(fill=tk.X)
        ttk.Label(header_frame, text=_t("wizard_dlg_classes_header"), style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header_frame,
            text=_t("wizard_dlg_classes_desc"),
            style="Muted.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # Tabella Treeview
        columns = ("classe", "categoria", "ruolo", "hd", "primaria", "tiri_salvezza", "complessita")
        tree = ttk.Treeview(top, columns=columns, show="headings", height=13)
        tree.heading("classe", text=_t("wizard_lbl_class").replace("⚔️ ", "").replace(":", ""))
        tree.heading("categoria", text=_t("lbl_category"))
        tree.heading("ruolo", text=_t("wizard_party_role"))
        tree.heading("hd", text=_t("wizard_lbl_hit_die").replace("🎲 ", "").replace(":", ""))
        tree.heading("primaria", text=_t("wizard_primary_stat").replace("⭐ ", "").replace(":", ""))
        tree.heading("tiri_salvezza", text=_t("wizard_lbl_saving_throws").replace("🛡️ ", "").replace(":", ""))
        tree.heading("complessita", text=_t("wizard_complexity"))

        tree.column("classe", width=95, anchor="center")
        tree.column("categoria", width=90, anchor="center")
        tree.column("ruolo", width=220, anchor="w")
        tree.column("hd", width=75, anchor="center")
        tree.column("primaria", width=140, anchor="w")
        tree.column("tiri_salvezza", width=110, anchor="center")
        tree.column("complessita", width=110, anchor="w")

        for c_name, c_info in CLASSES.items():
            comp_short = c_info.get("complexity", "").split("(")[0].strip()
            tree.insert("", tk.END, iid=c_name, values=(
                c_name,
                c_info.get("category", "Marziale"),
                c_info.get("role", ""),
                f"d{c_info.get('hd', 8)}",
                c_info.get("primary_stat", ""),
                c_info.get("saving_throws", ""),
                comp_short
            ))

        scroll = ttk.Scrollbar(top, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        
        table_frame = ttk.Frame(top, padding=(12, 0))
        table_frame.pack(fill=tk.BOTH, expand=True)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        def _select_and_close():
            sel = tree.selection()
            if sel:
                chosen = sel[0]
                if hasattr(self, "class_var"):
                    self.class_var.set(chosen)
                top.destroy()

        tree.bind("<Double-1>", lambda e: _select_and_close())

        btn_bar = ttk.Frame(top, style="Surface.TFrame", padding=(12, 10))
        btn_bar.pack(fill=tk.X, side=tk.BOTTOM)
        
        ttk.Button(btn_bar, text=_t("cancel"), command=top.destroy, style="Dark.TButton").pack(side=tk.LEFT)
        ttk.Button(btn_bar, text=_t("wizard_btn_choose_class"), command=_select_and_close, style="Primary.TButton").pack(side=tk.RIGHT)

    def build_step_class(self, parent=None):
        parent = parent or self.container
        
        # Header descrittivo
        header_frame = ttk.Frame(parent)
        header_frame.pack(fill=tk.X, pady=(0, 6))
        
        ttk.Label(header_frame, text=_t("wizard_step2_title"), style="Title.TLabel").pack(anchor="center")
        step2_desc_lbl = ttk.Label(
            header_frame,
            text=_t("wizard_step2_desc"),
            style="Muted.TLabel",
            justify=tk.CENTER,
            wraplength=640
        )
        step2_desc_lbl.pack(anchor="center", pady=(2, 0))

        # Barra Filtri di Categoria & Confronto
        filter_bar = ttk.Frame(parent, style="Surface.TFrame", padding=(8, 5))
        filter_bar.pack(fill=tk.X, pady=(0, 8))
        
        ttk.Label(filter_bar, text=_t("wizard_filter_classes"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(side=tk.LEFT, padx=(5, 6))
        
        self.active_category_var = tk.StringVar(value="Tutte")
        cat_buttons = {}

        def _filter_classes(cat):
            self.active_category_var.set(cat)
            filtered_names = get_classes_by_category(cat)
            cb["values"] = [translate_class(cn) for cn in filtered_names]
            for c_name, btn in cat_buttons.items():
                if c_name == cat:
                    btn.configure(style="Primary.TButton")
                else:
                    btn.configure(style="Dark.TButton")
            cur_canon = translate_class(self.class_var.get(), "it")
            if cur_canon not in filtered_names and filtered_names:
                self.class_var.set(translate_class(filtered_names[0]))

        cat_labels = {
            "Tutte": _t("wizard_cat_all"),
            "⚔️ Marziali": f"⚔️ {_t('wizard_cat_martial')}" if get_language() == "en" else "⚔️ Marziali",
            "🔮 Incantatori": f"🔮 {_t('wizard_cat_magical')}" if get_language() == "en" else "🔮 Incantatori",
            "🛡️ Ibridi": f"🛡️ {_t('wizard_cat_hybrid')}" if get_language() == "en" else "🛡️ Ibridi",
            "🗡️ Esperti": f"🗡️ {_t('wizard_cat_specialists')}" if get_language() == "en" else "🗡️ Esperti",
            "Combattenti": _t("wizard_cat_martial"),
            "Magiche": _t("wizard_cat_magical"),
            "Ibride": _t("wizard_cat_hybrid"),
        }
        for cat in CLASS_CATEGORIES:
            btn = ttk.Button(
                filter_bar,
                text=cat_labels.get(cat, cat),
                command=lambda c=cat: _filter_classes(c),
                style="Primary.TButton" if cat == "Tutte" else "Dark.TButton"
            )
            btn.pack(side=tk.LEFT, padx=3)
            cat_buttons[cat] = btn

        btn_compare = ttk.Button(filter_bar, text=_t("wizard_btn_comparison_table"), command=self.open_classes_comparison_dialog, style="Gold.TButton")
        btn_compare.pack(side=tk.RIGHT, padx=5)

        # Barra di selezione classe con pulsanti rapido precedente/successivo e badge ruolo
        sel_frame = ttk.Frame(parent, style="Surface.TFrame", padding=(10, 8))
        sel_frame.pack(fill=tk.X, pady=(0, 10))

        sel_left = ttk.Frame(sel_frame, style="Surface.TFrame")
        sel_left.pack(side=tk.LEFT)

        ttk.Label(sel_left, text=_t("wizard_lbl_class"), font=("Segoe UI", 11, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(side=tk.LEFT, padx=(5, 10))
        
        class_list = list(CLASSES.keys())
        current_class = self.char_data.get("char_class", "Guerriero")
        if current_class not in class_list:
            current_class = class_list[0]
            
        self.class_var = tk.StringVar(value=translate_class(current_class))
        
        def _prev_class():
            c = translate_class(self.class_var.get(), "it")
            cur_canon = [translate_class(x, "it") for x in cb["values"]] if cb["values"] else class_list
            idx = cur_canon.index(c) if c in cur_canon else 0
            new_c = cur_canon[(idx - 1) % len(cur_canon)]
            self.class_var.set(translate_class(new_c))
            
        def _next_class():
            c = translate_class(self.class_var.get(), "it")
            cur_canon = [translate_class(x, "it") for x in cb["values"]] if cb["values"] else class_list
            idx = cur_canon.index(c) if c in cur_canon else 0
            new_c = cur_canon[(idx + 1) % len(cur_canon)]
            self.class_var.set(translate_class(new_c))

        btn_prev = ttk.Button(sel_left, text=_t("btn_prev"), width=8, command=_prev_class, style="Dark.TButton")
        btn_prev.pack(side=tk.LEFT, padx=3)
        
        display_class_list = [translate_class(c) for c in class_list]
        cb = ttk.Combobox(sel_left, textvariable=self.class_var, values=display_class_list, state="readonly", font=("Georgia", 11, "bold"), width=16)
        cb.pack(side=tk.LEFT, padx=6)
        
        btn_next = ttk.Button(sel_left, text=_t("btn_next_arrow"), width=8, command=_next_class, style="Dark.TButton")
        btn_next.pack(side=tk.LEFT, padx=3)
        
        role_badge_lbl = ttk.Label(sel_frame, text="", style="BadgeBlue.TLabel", justify=tk.LEFT, wraplength=260)
        role_badge_lbl.pack(side=tk.RIGHT, padx=(8, 2))

        # Scheda Dettagli Classe (Card)
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Testata della card
        top_frame = ttk.Frame(card, style="Surface.TFrame")
        top_frame.pack(fill=tk.X, pady=(0, 6))
        
        title_row = ttk.Frame(top_frame, style="Surface.TFrame")
        title_row.pack(fill=tk.X)
        
        name_lbl = ttk.Label(title_row, text="", font=("Georgia", 16, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        name_lbl.pack(side=tk.LEFT)
        
        complexity_lbl = ttk.Label(title_row, text="", style="Badge.TLabel")
        complexity_lbl.pack(side=tk.RIGHT)
        
        tagline_lbl = ttk.Label(top_frame, text="", font=("Segoe UI", 10, "italic"), foreground=TEXT_COLOR, wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        tagline_lbl.pack(anchor="w", pady=(3, 6))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Griglia Quick Stats / Pillole informative
        stats_frame = ttk.Frame(card, style="Surface.TFrame")
        stats_frame.pack(fill=tk.X, pady=(2, 8))
        stats_frame.columnconfigure(0, weight=1, uniform="class_stats_col")
        stats_frame.columnconfigure(1, weight=1, uniform="class_stats_col")
        
        # Cella 1: Dado Vita
        cell_hd = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_hd.grid(row=0, column=0, sticky="ew", padx=6, pady=3)
        hd_key_lbl = ttk.Label(cell_hd, text=_t("wizard_lbl_hit_die"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        hd_key_lbl.pack(side=tk.LEFT, anchor="nw")
        hd_val_lbl = ttk.Label(cell_hd, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        hd_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)
        
        # Cella 2: Caratteristica Primaria
        cell_prim = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_prim.grid(row=0, column=1, sticky="ew", padx=6, pady=3)
        prim_key_lbl = ttk.Label(cell_prim, text=_t("wizard_primary_stat"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        prim_key_lbl.pack(side=tk.LEFT, anchor="nw")
        prim_val_lbl = ttk.Label(cell_prim, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        prim_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)
        
        # Cella 3: Tiri Salvezza
        cell_st = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_st.grid(row=1, column=0, sticky="ew", padx=6, pady=3)
        st_key_lbl = ttk.Label(cell_st, text=_t("wizard_lbl_saving_throws"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        st_key_lbl.pack(side=tk.LEFT, anchor="nw")
        st_val_lbl = ttk.Label(cell_st, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        st_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)
        
        # Cella 4: Competenze
        cell_prof = ttk.Frame(stats_frame, style="Surface.TFrame")
        cell_prof.grid(row=1, column=1, sticky="ew", padx=6, pady=3)
        prof_key_lbl = ttk.Label(cell_prof, text=_t("wizard_lbl_proficiencies"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        prof_key_lbl.pack(side=tk.LEFT, anchor="nw")
        prof_val_lbl = ttk.Label(cell_prof, text="", font=("Segoe UI", 9), wraplength=190, justify=tk.LEFT, style="Surface.TLabel")
        prof_val_lbl.pack(side=tk.LEFT, anchor="nw", padx=4)

        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)

        # Sezione: Creazione Rapida & Priorità Caratteristiche (Quick Build)
        quick_build_box = ttk.Frame(card, style="Surface.TFrame", padding=(8, 6))
        quick_build_box.pack(fill=tk.X, pady=(2, 6))
        ttk.Label(quick_build_box, text=_t("wizard_quick_build_tip"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD_LIGHT, style="Surface.TLabel").pack(anchor="w")
        quick_build_lbl = ttk.Label(quick_build_box, text="", font=("Segoe UI", 9), wraplength=620, justify=tk.LEFT, style="Surface.TLabel")
        quick_build_lbl.pack(anchor="w", padx=(10, 0), pady=(1, 2))

        # Sezione: Dotazione & Equipaggiamento Iniziale (Starter Kit)
        gear_box = ttk.Frame(card, style="Surface.TFrame", padding=(8, 6))
        gear_box.pack(fill=tk.X, pady=(2, 6))
        ttk.Label(gear_box, text=_t("wizard_starter_gear"), font=("Segoe UI", 9, "bold"), foreground="#51CF66", style="Surface.TLabel").pack(anchor="w")
        gear_lbl = ttk.Label(gear_box, text="", font=("Segoe UI", 9), wraplength=620, justify=tk.LEFT, style="Surface.TLabel")
        gear_lbl.pack(anchor="w", padx=(10, 0), pady=(1, 2))

        # Sezione opzionale: Magia & Incantesimi Iniziali
        magic_box = ttk.Frame(card, style="Surface.TFrame", padding=(8, 6))
        magic_box.pack(fill=tk.X, pady=(2, 6))
        magic_title_lbl = ttk.Label(magic_box, text=_t("wizard_starter_spells"), font=("Segoe UI", 9, "bold"), foreground="#4DABF7", style="Surface.TLabel")
        magic_title_lbl.pack(anchor="w")
        magic_lbl = ttk.Label(magic_box, text="", font=("Segoe UI", 9), wraplength=620, justify=tk.LEFT, style="Surface.TLabel")
        magic_lbl.pack(anchor="w", padx=(10, 0), pady=(1, 2))

        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 1: Panoramica Narrativa
        ttk.Label(card, text=_t("wizard_class_overview"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        overview_lbl = ttk.Label(card, text="", font=("Segoe UI", 9), wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        overview_lbl.pack(anchor="w", pady=(2, 8))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 2: Privilegi di Livello 1
        ttk.Label(card, text=_t("wizard_lvl1_features"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        features_container = ttk.Frame(card, style="Surface.TFrame")
        features_container.pack(fill=tk.X, pady=(2, 8))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 3: Stile di Gioco & Tattica
        ttk.Label(card, text=_t("wizard_playstyle_role"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        playstyle_lbl = ttk.Label(card, text="", font=("Segoe UI", 9), wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        playstyle_lbl.pack(anchor="w", pady=(2, 8))
        
        ttk.Separator(card, orient="horizontal").pack(fill=tk.X, pady=6)
        
        # Sezione 4: Archetipi Futuri & Sottoclasse di Livello 1 (D&D 5e RAW)
        ttk.Label(card, text=_t("wizard_subclasses_archetypes"), font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel").pack(anchor="w")
        subclasses_lbl = ttk.Label(card, text="", font=("Segoe UI", 9), wraplength=640, justify=tk.LEFT, style="Surface.TLabel")
        subclasses_lbl.pack(anchor="w", pady=(2, 4))
        
        # Frame di selezione sottoclasse di Livello 1 per Chierico, Stregone e Warlock
        subclass_selector_frame = ttk.Frame(card, style="Surface.TFrame")
        self.subclass_var = tk.StringVar(value=self.char_data.get("subclass", ""))
        lbl_sub_prompt = ttk.Label(subclass_selector_frame, text=_t("wizard_lvl1_subclass_prompt"), font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, style="Surface.TLabel")
        lbl_sub_prompt.pack(anchor="w", pady=(4, 2))
        self.subclass_combo = ttk.Combobox(subclass_selector_frame, textvariable=self.subclass_var, state="readonly", width=42, font=self.default_font)
        self.subclass_combo.pack(anchor="w", pady=(0, 4))
        
        def _on_subclass_choice(*args):
            self.char_data["subclass"] = self.subclass_var.get()
        self.subclass_var.trace_add("write", _on_subclass_choice)
        
        feat_desc_lbls = []

        def _sync_class_wraplengths(_event=None):
            try:
                if sel_frame.winfo_exists():
                    ev_w = int(getattr(_event, "width", 0) or 0) if getattr(_event, "widget", None) is sel_frame else 0
                    if ev_w > 200:
                        sel_w = ev_w
                    elif sel_frame.winfo_ismapped() and int(sel_frame.winfo_width() or 0) > 200:
                        sel_w = int(sel_frame.winfo_width())
                    else:
                        sel_w = max(520, self._resolve_effective_window_width_for(sel_frame, 820) - 46)
                    if not sel_left.winfo_ismapped():
                        sel_left.update_idletasks()
                    left_w = int(sel_left.winfo_reqwidth() or 0)
                    if left_w <= 200:
                        left_w = 415
                    role_wrap = max(160, sel_w - left_w - 54)
                    cur_role_wrap = int(role_badge_lbl.cget("wraplength") or 0)
                    if abs(cur_role_wrap - role_wrap) > 2:
                        role_badge_lbl.configure(wraplength=role_wrap)
            except Exception:
                pass
            self._sync_two_col_stats_wraplengths(
                stats_frame,
                half_pairs=[
                    (hd_key_lbl, hd_val_lbl),
                    (prim_key_lbl, prim_val_lbl),
                    (st_key_lbl, st_val_lbl),
                    (prof_key_lbl, prof_val_lbl),
                ],
                extra_labels=(step2_desc_lbl, tagline_lbl, overview_lbl, playstyle_lbl, subclasses_lbl),
                indented_labels=(quick_build_lbl, gear_lbl, magic_lbl, *feat_desc_lbls),
            )

        stats_frame.bind("<Configure>", _sync_class_wraplengths)
        card.bind("<Configure>", _sync_class_wraplengths)
        sel_frame.bind("<Configure>", _sync_class_wraplengths)

        def update_desc(*args):
            raw_c = self.class_var.get()
            c = translate_class(raw_c, "it")
            self.char_data["char_class"] = c
            if c in CLASSES:
                info = get_class_info(c)
                name_lbl.config(text=f"{_t('lbl_class', default='Classe').rstrip(':')}: {translate_class(c)}")
                role_badge_lbl.config(text=info.get("role", ""))
                complexity_lbl.config(text=info.get("complexity", "").split("(")[0].strip())
                tagline_lbl.config(text=f'"{info.get("tagline", "")}"')
                hd_val_lbl.config(text=f"d{info['hd']} ({_t('wizard_hp_at_lvl1')}: {info['hd']} + mod. {translate_ability('COS')})")
                prim_val_lbl.config(text=info.get("primary_stat", ""))
                st_val_lbl.config(text=info.get("saving_throws", ""))
                prof_val_lbl.config(text=f"{info.get('armor_prof', '')}; {info.get('weapon_prof', '')}")
                quick_build_lbl.config(text=info.get("quick_build", ""))
                gear_lbl.config(text=info.get("starter_gear", ""))
                
                # Box magia
                spells = info.get("starter_spells")
                if spells:
                    magic_box.pack(fill=tk.X, pady=(2, 6))
                    magic_lbl.config(text=spells)
                else:
                    magic_box.pack_forget()

                overview_lbl.config(text=info.get("overview", ""))
                playstyle_lbl.config(text=info.get("playstyle", ""))
                subclasses_lbl.config(text="\n".join(f"• {sub}" for sub in info.get("subclasses_preview", [])))
                
                # Gestione Sottoclasse al Livello 1 per Chierico, Stregone e Warlock
                if c in ("Chierico", "Stregone", "Warlock"):
                    try:
                        from common.srd_subclasses_complete import ALL_OFFICIAL_SUBCLASSES
                        sub_opts = [s["name"] for s in ALL_OFFICIAL_SUBCLASSES if s.get("class_name") == c]
                    except Exception:
                        sub_opts = []
                    if not sub_opts:
                        sub_opts = [s.split("(")[0].strip() for s in info.get("subclasses_preview", [])]
                    self.subclass_combo.config(values=sub_opts)
                    if not self.subclass_var.get() or self.subclass_var.get() not in sub_opts:
                        self.subclass_var.set(sub_opts[0] if sub_opts else "")
                    subclass_selector_frame.pack(fill=tk.X, pady=(4, 6))
                else:
                    subclass_selector_frame.pack_forget()
                    self.subclass_var.set("")
                    self.char_data["subclass"] = ""
                
                # Rigenera blocchi privilegi di livello 1
                feat_desc_lbls.clear()
                for w in features_container.winfo_children():
                    w.destroy()
                for feat_name, feat_desc in info.get("features_lvl1", []):
                    f_row = ttk.Frame(features_container, style="Surface.TFrame")
                    f_row.pack(fill=tk.X, pady=2)
                    ttk.Label(f_row, text=f"• {feat_name}:", font=("Segoe UI", 9, "bold"), foreground="#F59E0B", style="Surface.TLabel").pack(anchor="w")
                    fd_lbl = ttk.Label(f_row, text=feat_desc, font=("Segoe UI", 9), wraplength=630, justify=tk.LEFT, style="Surface.TLabel")
                    fd_lbl.pack(anchor="w", padx=(12, 0), pady=(1, 2))
                    feat_desc_lbls.append(fd_lbl)
                    
                _sync_class_wraplengths()
                if hasattr(self, "scroll_canvas") and self.scroll_canvas and self.scroll_canvas.winfo_exists():
                    try:
                        self.scroll_canvas.update_idletasks()
                        self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all"))
                        self.scroll_canvas.yview_moveto(0.0)
                    except Exception:
                        pass

        self.class_var.trace_add("write", update_desc)
        update_desc()
    # -------------------------------------------------------------------------
    # PASSO 3: CARATTERISTICHE (STANDARD ARRAY, POINT BUY 27, 4d6 DROP LOWEST)
    # -------------------------------------------------------------------------
    def build_step_attributes(self, parent=None):
        parent = parent or self.container
        ttk.Label(parent, text=_t("wizard_step3_title"), style="Title.TLabel").pack(pady=(0, 6))
        
        is_en = (get_language() == "en")
        opt_std = "Standard Array"
        opt_pb = "Point Buy (27 pt)"
        opt_4d6 = "Roll 4d6 (Drop Lowest)" if is_en else "Tira 4d6 (Scarta il più basso)"

        # Selettore Metodo di Generazione 5e
        method_frame = ttk.Frame(parent)
        method_frame.pack(pady=(0, 10))
        ttk.Label(method_frame, text=("Generation Method:" if is_en else "Metodo di Generazione:"), font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        
        saved_method = str(self.char_data.get("gen_method", opt_std) or opt_std)
        if "point buy" in saved_method.lower():
            init_method = opt_pb
        elif "4d6" in saved_method.lower():
            init_method = opt_4d6
        else:
            init_method = opt_std

        self.gen_method_var = tk.StringVar(value=init_method)
        gen_method_var = self.gen_method_var
        method_cb = ttk.Combobox(method_frame, textvariable=gen_method_var, values=[opt_std, opt_pb, opt_4d6], state="readonly", width=30)
        method_cb.pack(side=tk.LEFT)

        instruction_lbl = ttk.Label(parent, text=_t("wizard_step3_instruction"), justify=tk.CENTER)
        instruction_lbl.pack(pady=(0, 10))
        
        self.attr_vars = {}
        self.old_attr_values = {}
        self._attr_method_key = "std"
        
        content_frame = ttk.Frame(parent)
        content_frame.pack()
        
        for i, attr in enumerate(ATTRIBUTES):
            val = self.char_data["attributes"].get(attr, STANDARD_ARRAY[i])
            var = tk.IntVar(value=val)
            self.attr_vars[attr] = var
            self.old_attr_values[attr] = val
            
        self._is_swapping = False
        
        def render_standard_array():
            self._attr_method_key = "std"
            for w in content_frame.winfo_children(): w.destroy()
            instruction_lbl.config(text=("Assign the 6 standard scores (15, 14, 13, 12, 10, 8) to your abilities." if is_en else "Assegna i 6 valori predefiniti (15, 14, 13, 12, 10, 8) alle caratteristiche."))
            
            def on_var_change(changed_attr, *args):
                if self._attr_method_key != "std" or self._is_swapping: return
                new_val = self.attr_vars[changed_attr].get()
                old_val = self.old_attr_values.get(changed_attr)
                if new_val == old_val: return
                self._is_swapping = True
                for other_attr in ATTRIBUTES:
                    if other_attr != changed_attr and self.attr_vars[other_attr].get() == new_val:
                        self.attr_vars[other_attr].set(old_val)
                        self.old_attr_values[other_attr] = old_val
                        break
                self.old_attr_values[changed_attr] = new_val
                self.char_data["attributes"][changed_attr] = new_val
                self._is_swapping = False

            cur_vals = [self.attr_vars[a].get() for a in ATTRIBUTES]
            valid_std = sorted(cur_vals, reverse=True) == STANDARD_ARRAY
            for i, attr in enumerate(ATTRIBUTES):
                ttk.Label(content_frame, text=translate_ability(attr), font=("Segoe UI", 10, "bold")).grid(row=i, column=0, sticky="e", padx=8, pady=4)
                var = self.attr_vars[attr]
                if not valid_std or var.get() not in STANDARD_ARRAY:
                    var.set(STANDARD_ARRAY[i])
                self.old_attr_values[attr] = var.get()
                self.char_data["attributes"][attr] = var.get()
                var.trace_add("write", lambda name, index, mode, a=attr: on_var_change(a))
                cb = ttk.Combobox(content_frame, textvariable=var, values=STANDARD_ARRAY, state="readonly", width=6, justify="center")
                cb.grid(row=i, column=1, padx=8, pady=4)

        def render_point_buy():
            self._attr_method_key = "pb"
            for w in content_frame.winfo_children(): w.destroy()
            instruction_lbl.config(text=("Spend 27 points to customize scores (8 to 15)." if is_en else "Spendi 27 punti per personalizzare i punteggi (da 8 a 15)."))
            PB_COSTS = {8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9}
            
            for attr in ATTRIBUTES:
                if self.attr_vars[attr].get() < 8 or self.attr_vars[attr].get() > 15:
                    self.attr_vars[attr].set(8)
                    self.char_data["attributes"][attr] = 8

            pb_header = ttk.Frame(content_frame)
            pb_header.grid(row=0, column=0, columnspan=4, pady=(0, 8))
            pb_prefix = "Points Remaining:" if is_en else "Punti Rimasti:"
            pts_lbl = ttk.Label(pb_header, text=f"{pb_prefix} 27 / 27", font=("Segoe UI", 10, "bold"), foreground=ACCENT_GOLD)
            pts_lbl.pack()

            def update_pb_points():
                spent = sum(PB_COSTS.get(self.attr_vars[a].get(), 0) for a in ATTRIBUTES)
                rem = 27 - spent
                pts_lbl.config(text=f"{pb_prefix} {rem} / 27", foreground="#EF4444" if rem < 0 else ACCENT_GOLD)
                for a in ATTRIBUTES:
                    self.char_data["attributes"][a] = self.attr_vars[a].get()

            def adjust_pb(attr, delta):
                cur = self.attr_vars[attr].get()
                nxt = cur + delta
                if 8 <= nxt <= 15:
                    spent_other = sum(PB_COSTS.get(self.attr_vars[a].get(), 0) for a in ATTRIBUTES if a != attr)
                    cost_nxt = PB_COSTS.get(nxt, 0)
                    if spent_other + cost_nxt <= 27:
                        self.attr_vars[attr].set(nxt)
                        update_pb_points()

            for i, attr in enumerate(ATTRIBUTES):
                ttk.Label(content_frame, text=translate_ability(attr), font=("Segoe UI", 10, "bold")).grid(row=i+1, column=0, sticky="e", padx=8, pady=3)
                btn_dec = ttk.Button(content_frame, text="◀", width=3, command=lambda a=attr: adjust_pb(a, -1))
                btn_dec.grid(row=i+1, column=1, padx=2, pady=3)
                lbl_val = ttk.Label(content_frame, textvariable=self.attr_vars[attr], font=("Segoe UI", 10, "bold"), width=4, justify="center")
                lbl_val.grid(row=i+1, column=2, padx=4, pady=3)
                btn_inc = ttk.Button(content_frame, text="▶", width=3, command=lambda a=attr: adjust_pb(a, 1))
                btn_inc.grid(row=i+1, column=3, padx=2, pady=3)

            update_pb_points()

        def render_4d6():
            self._attr_method_key = "4d6"
            for w in content_frame.winfo_children(): w.destroy()
            instruction_lbl.config(text=("Roll 4d6 drop lowest to generate 6 scores, then assign them." if is_en else "Tira 4d6 scartando il dado più basso per generare i punteggi, poi assegnali."))
            
            rolled_pool = list(self.char_data.get("rolled_pool", getattr(self, "rolled_pool", [15, 14, 13, 12, 10, 8])))
            if len(rolled_pool) != 6:
                rolled_pool = [15, 14, 13, 12, 10, 8]
            self.rolled_pool = list(rolled_pool)
            self.char_data["rolled_pool"] = list(rolled_pool)
            dice_prefix = "Generated Dice:" if is_en else "Dadi generati:"
            pool_lbl = ttk.Label(content_frame, text=f"{dice_prefix} {rolled_pool}", font=("Segoe UI", 9, "italic"), foreground=ACCENT_GOLD)
            pool_lbl.grid(row=0, column=0, columnspan=2, pady=(0, 6))

            combos = []
            def rebind_combos():
                combo_vals = sorted(list(set(rolled_pool)), reverse=True)
                for cb in combos:
                    cb.config(values=combo_vals)

            def do_roll_4d6():
                nonlocal rolled_pool
                new_pool = []
                for _ in range(6):
                    d4 = sorted([random.randint(1, 6) for _ in range(4)])
                    new_pool.append(sum(d4[1:])) # scarta il piu' basso
                rolled_pool = sorted(new_pool, reverse=True)
                self.rolled_pool = list(rolled_pool)
                self.char_data["rolled_pool"] = list(rolled_pool)
                pool_lbl.config(text=f"{dice_prefix} {rolled_pool}")
                for idx, a in enumerate(ATTRIBUTES):
                    self.attr_vars[a].set(rolled_pool[idx])
                    self.old_attr_values[a] = rolled_pool[idx]
                    self.char_data["attributes"][a] = rolled_pool[idx]
                rebind_combos()

            roll_btn_txt = "🎲 Roll 4d6 for All Abilities" if is_en else "🎲 Tira 4d6 per tutte le caratteristiche"
            btn_roll = ttk.Button(content_frame, text=roll_btn_txt, command=do_roll_4d6, style="Gold.TButton")
            btn_roll.grid(row=1, column=0, columnspan=2, pady=(0, 8))

            cur_vals = [self.attr_vars[a].get() for a in ATTRIBUTES]
            if sorted(cur_vals, reverse=True) != sorted(rolled_pool, reverse=True):
                for idx, a in enumerate(ATTRIBUTES):
                    self.attr_vars[a].set(rolled_pool[idx])
                    self.old_attr_values[a] = rolled_pool[idx]
                    self.char_data["attributes"][a] = rolled_pool[idx]

            def _sync_4d6_var(a, v):
                if self._attr_method_key == "4d6":
                    try:
                        self.char_data["attributes"][a] = int(v.get())
                    except (ValueError, tk.TclError):
                        pass

            for i, attr in enumerate(ATTRIBUTES):
                ttk.Label(content_frame, text=translate_ability(attr), font=("Segoe UI", 10, "bold")).grid(row=i+2, column=0, sticky="e", padx=8, pady=3)
                var = self.attr_vars[attr]
                cb = ttk.Combobox(content_frame, textvariable=var, values=sorted(list(set(rolled_pool)), reverse=True), state="readonly", width=6, justify="center")
                cb.grid(row=i+2, column=1, padx=8, pady=3)
                combos.append(cb)
                var.trace_add("write", lambda *args, a=attr, v=var: _sync_4d6_var(a, v))

        def _on_method_change(*args):
            m = gen_method_var.get()
            self.char_data["gen_method"] = m
            if "point buy" in m.lower(): render_point_buy()
            elif "4d6" in m.lower(): render_4d6()
            else: render_standard_array()

        gen_method_var.trace_add("write", _on_method_change)
        _on_method_change()

    # -------------------------------------------------------------------------
    # PASSO 4: BACKGROUND & COMPETENZE
    # -------------------------------------------------------------------------
    def build_step_background(self, parent):
        ttk.Label(parent, text=_t("wizard_step4_title"), style="Title.TLabel").pack(pady=(0, 4))
        ttk.Label(parent, text=_t("wizard_step4_desc"), style="Muted.TLabel").pack(pady=(0, 12))
        
        # 1. Selezione del Background
        top_bar = ttk.Frame(parent)
        top_bar.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(top_bar, text=_t("wizard_lbl_bg"), font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        
        cur_bg = self.char_data.get("background") or "Accolito"
        self.bg_name_var = tk.StringVar(value=translate_background(cur_bg))
        bg_display_values = [translate_background(b) for b in BACKGROUNDS.keys()]
        bg_cb = ttk.Combobox(top_bar, textvariable=self.bg_name_var, values=bg_display_values, state="readonly", width=25, font=self.default_font)
        bg_cb.pack(side=tk.LEFT, padx=4)
        
        # 2. Scheda Descrittiva del Background (Info, Privilegio, Abilità)
        card_bg = ttk.Frame(parent, style="Surface.TFrame", padding=12)
        card_bg.pack(fill=tk.X, pady=(0, 14))
        
        lbl_bg_desc = ttk.Label(card_bg, text="", wraplength=580, justify=tk.LEFT)
        lbl_bg_desc.pack(anchor="w", pady=(0, 8))
        
        skills_row = ttk.Frame(card_bg)
        skills_row.pack(fill=tk.X, pady=(2, 6))
        ttk.Label(skills_row, text=_t("wizard_lbl_skills"), font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        lbl_skills = ttk.Label(skills_row, text="", style="Primary.TLabel")
        lbl_skills.pack(side=tk.LEFT)

        # Selettori abilità custom nel caso di background 'Personalizzato'
        self.custom_skills_frame = ttk.Frame(card_bg)
        self.custom_skill1_var = tk.StringVar(value="Intuizione")
        self.custom_skill2_var = tk.StringVar(value="Percezione")
        ttk.Label(self.custom_skills_frame, text=_t("wizard_choose_2_skills")).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(self.custom_skills_frame, textvariable=self.custom_skill1_var, values=ALL_SKILLS_5E, state="readonly", width=14).pack(side=tk.LEFT, padx=3)
        ttk.Combobox(self.custom_skills_frame, textvariable=self.custom_skill2_var, values=ALL_SKILLS_5E, state="readonly", width=14).pack(side=tk.LEFT, padx=3)

        feat_box = ttk.Frame(card_bg)
        feat_box.pack(fill=tk.X, pady=(4, 6))
        lbl_feat_title = ttk.Label(feat_box, text="", font=("Segoe UI", 9, "bold"))
        lbl_feat_title.pack(anchor="w")
        lbl_feat_desc = ttk.Label(feat_box, text="", style="Muted.TLabel", wraplength=580, justify=tk.LEFT)
        lbl_feat_desc.pack(anchor="w", pady=(2, 0))

        lbl_equip = ttk.Label(card_bg, text="", style="Muted.TLabel", wraplength=580, justify=tk.LEFT)
        lbl_equip.pack(anchor="w", pady=(6, 0))

        def _sync_bg_wraplengths(_event=None):
            try:
                if not card_bg.winfo_exists():
                    return
                bw = int(card_bg.winfo_width() or 0) if card_bg.winfo_ismapped() else 0
                if bw <= 100:
                    bw = max(500, self._resolve_effective_window_width_for(card_bg, 820) - 56)
                target_w = max(440, bw - 32)
                for lbl in (lbl_bg_desc, lbl_feat_desc, lbl_equip):
                    if lbl.winfo_exists() and abs(int(lbl.cget("wraplength") or 0) - target_w) > 4:
                        lbl.configure(wraplength=target_w)
            except Exception:
                pass

        card_bg.bind("<Configure>", _sync_bg_wraplengths)
        _sync_bg_wraplengths()

        # 3. Le 4 Colonne Ruolistiche 5e (Tratti, Ideali, Legami, Difetti)
        roleplay_header = ttk.Frame(parent)
        roleplay_header.pack(fill=tk.X, pady=(10, 6))
        ttk.Label(roleplay_header, text=_t("wizard_rp_pillars"), font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)
        
        btn_roll_all = ttk.Button(roleplay_header, text=_t("wizard_btn_roll_random"), command=lambda: self._roll_all_roleplay_traits(), style="Gold.TButton")
        btn_roll_all.pack(side=tk.RIGHT)

        rp_grid = ttk.Frame(parent)
        rp_grid.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        rp_grid.columnconfigure(0, weight=1)

        # Variabili ruolistiche
        self.trait_var = tk.StringVar(value=self.char_data.get("personality_trait", ""))
        self.ideal_var = tk.StringVar(value=self.char_data.get("ideal", ""))
        self.bond_var = tk.StringVar(value=self.char_data.get("bond", ""))
        self.flaw_var = tk.StringVar(value=self.char_data.get("flaw", ""))

        self.rp_combos = {}

        def make_rp_row(row_idx, title, var, rp_key):
            row_frame = ttk.Frame(rp_grid)
            row_frame.grid(row=row_idx, column=0, sticky="ew", pady=4)
            
            hdr_f = ttk.Frame(row_frame)
            hdr_f.pack(fill=tk.X)
            ttk.Label(hdr_f, text=title, font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
            
            def do_roll():
                bg_key = translate_background(self.bg_name_var.get(), "it")
                bg = BACKGROUNDS.get(bg_key, BACKGROUNDS["Accolito"])
                pool = bg.get(rp_key, [])
                if pool:
                    var.set(random.choice(pool))
            
            btn_roll = ttk.Button(hdr_f, text="🎲", width=3, command=do_roll)
            btn_roll.pack(side=tk.RIGHT)

            cb = ttk.Combobox(row_frame, textvariable=var, state="normal")
            cb.pack(fill=tk.X, pady=(2, 4))
            self.rp_combos[rp_key] = cb

        make_rp_row(0, _t("wizard_rp_trait"), self.trait_var, "traits")
        make_rp_row(1, _t("wizard_rp_ideal"), self.ideal_var, "ideals")
        make_rp_row(2, _t("wizard_rp_bond"), self.bond_var, "bonds")
        make_rp_row(3, _t("wizard_rp_flaw"), self.flaw_var, "flaws")

        def update_bg_info(*args):
            raw_bg = self.bg_name_var.get()
            bg_name = translate_background(raw_bg, "it")
            info = BACKGROUNDS.get(bg_name, BACKGROUNDS["Accolito"])
            
            self.char_data["background"] = bg_name
            self.char_data["background_feature_name"] = info["feature_name"]
            self.char_data["background_feature_desc"] = info["feature_desc"]
            self.char_data["background_gold"] = info.get("gold", 15)
            
            lbl_bg_desc.config(text=info["desc"])
            
            if bg_name == "Personalizzato":
                skills_row.pack_forget()
                self.custom_skills_frame.pack(fill=tk.X, pady=(2, 6))
                self.char_data["background_skills"] = [self.custom_skill1_var.get(), self.custom_skill2_var.get()]
            else:
                self.custom_skills_frame.pack_forget()
                skills_row.pack(fill=tk.X, pady=(2, 6))
                lbl_skills.config(text=", ".join(translate_skill(s) for s in info["skills"]))
                self.char_data["background_skills"] = list(info["skills"])

            lbl_feat_title.config(text=f"📜 {_t('wizard_feat_label')}: {info['feature_name']}")
            lbl_feat_desc.config(text=info["feature_desc"])
            lbl_equip.config(text=f"🎒 {_t('wizard_equip_gold_label')}: {info['equipment']}")

            # Aggiorna opzioni delle 4 colonne ruolistiche
            for key, cb in self.rp_combos.items():
                opts = info.get(key, [])
                cb["values"] = opts
                # Se il valore corrente è vuoto, pre-seleziona il primo
                current_v = cb.get()
                if not current_v and opts:
                    cb.set(opts[0])

        self.bg_name_var.trace_add("write", update_bg_info)
        update_bg_info()

    def _roll_all_roleplay_traits(self):
        bg_key = translate_background(self.bg_name_var.get(), "it")
        bg = BACKGROUNDS.get(bg_key, BACKGROUNDS["Accolito"])
        for key, var in [("traits", self.trait_var), ("ideals", self.ideal_var), ("bonds", self.bond_var), ("flaws", self.flaw_var)]:
            pool = bg.get(key, [])
            if pool:
                var.set(random.choice(pool))

    # -------------------------------------------------------------------------
    # PASSO 5: NARRATIVA, OBIETTIVI & DETTAGLI FINALI
    # -------------------------------------------------------------------------
    def build_step_narrative(self, parent):
        ttk.Label(parent, text=_t("wizard_step5_title"), style="Title.TLabel").pack(pady=(0, 4))
        ttk.Label(parent, text=_t("wizard_step5_desc"), style="Muted.TLabel").pack(pady=(0, 10))

        # 1. Sezione Anagrafica Base (Nome, Campagna, Origine)
        ana_frame = ttk.Frame(parent)
        ana_frame.pack(fill=tk.X, pady=(0, 8))
        ana_frame.columnconfigure(1, weight=1)
        ana_frame.columnconfigure(3, weight=1)

        ttk.Label(ana_frame, text=f"{_t('sheet_char_name', default='Nome').rstrip(':')}:*", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="e", padx=(0, 4), pady=4)
        self.name_var = tk.StringVar(value=self.char_data.get("name", ""))
        ttk.Entry(ana_frame, textvariable=self.name_var).grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(ana_frame, text=f"{_t('sheet_char_campaign', default='Campagna').rstrip(':')}:", font=("Segoe UI", 9)).grid(row=0, column=2, sticky="e", padx=(0, 4), pady=4)
        self.camp_var = tk.StringVar(value=self.char_data.get("campaign", ""))
        ttk.Entry(ana_frame, textvariable=self.camp_var).grid(row=0, column=3, sticky="ew", pady=4)

        ttk.Label(ana_frame, text=_t("wizard_origin_place"), font=("Segoe UI", 9)).grid(row=1, column=0, sticky="e", padx=(0, 4), pady=4)
        self.origin_var = tk.StringVar(value=self.char_data.get("origin_place", _t("wizard_origin_default")))
        ttk.Entry(ana_frame, textvariable=self.origin_var).grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(ana_frame, text=f"{_t('sheet_header_alignment', default='Allineamento').rstrip(':')}:", font=("Segoe UI", 9)).grid(row=1, column=2, sticky="e", padx=(0, 4), pady=4)
        
        align_keys = list(ALIGNMENTS.keys())
        initial_align = ALIGNMENT_NONE
        cur_align = self.char_data.get("alignment", "")
        if cur_align:
            for k in align_keys:
                if k != ALIGNMENT_NONE and k.startswith(cur_align):
                    initial_align = k
                    break
        self.align_var = tk.StringVar(value=translate_alignment(initial_align))
        align_display_values = [translate_alignment(k) for k in align_keys]
        align_cb = ttk.Combobox(ana_frame, textvariable=self.align_var, values=align_display_values, state="readonly", width=18)
        align_cb.grid(row=1, column=3, sticky="ew", pady=4)

        # 1.1 Sezione Ritratto Personaggio & Token Mappa
        token_card = ttk.LabelFrame(parent, text=_t("wizard_token_card_title"), padding=8)
        token_card.pack(fill=tk.X, pady=(0, 10))

        token_row = ttk.Frame(token_card)
        token_row.pack(fill=tk.X)

        self.token_canvas = tk.Canvas(token_row, width=64, height=64, bg="#181A20", highlightthickness=0)
        self.token_canvas.pack(side=tk.LEFT, padx=(0, 12))

        token_info = ttk.Frame(token_row)
        token_info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(token_info, text=_t("wizard_aspect_token"), font=("Segoe UI", 9, "bold")).pack(anchor="w")
        ttk.Label(token_info, text=_t("wizard_token_desc"), style="Muted.TLabel", wraplength=420, justify=tk.LEFT).pack(anchor="w", pady=(1, 4))

        token_btn_row = ttk.Frame(token_info)
        token_btn_row.pack(anchor="w", pady=(2, 0))

        self.token_status_lbl = ttk.Label(token_btn_row, text=_t("wizard_token_none_set"), style="Muted.TLabel")

        def _update_token_preview():
            cur_b64 = self.char_data.get("avatar_b64", "")
            cur_name = self.name_var.get() if hasattr(self, "name_var") else self.char_data.get("name", "")
            from common.image_utils import render_avatar_on_canvas
            render_avatar_on_canvas(self.token_canvas, cur_b64, cur_name, size=64)
            if cur_b64:
                path = self.char_data.get("avatar_path", "")
                fn = os.path.basename(path) if path else _t("wizard_token_loaded")
                self.token_status_lbl.config(text=f"✅ {fn}")
            else:
                self.token_status_lbl.config(text=_t("wizard_token_none_initials"))

        def _pick_image():
            from common.image_utils import open_avatar_file_dialog
            b64, path = open_avatar_file_dialog(parent=self)
            if b64:
                self.char_data["avatar_b64"] = b64
                self.char_data["avatar_path"] = path
                _update_token_preview()

        def _clear_image():
            self.char_data["avatar_b64"] = ""
            self.char_data["avatar_path"] = ""
            _update_token_preview()

        ttk.Button(token_btn_row, text=_t("wizard_choose_image"), command=_pick_image, style="Primary.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(token_btn_row, text=_t("btn_remove"), command=_clear_image).pack(side=tk.LEFT, padx=(0, 10))
        self.token_status_lbl.pack(side=tk.LEFT, padx=4)

        _update_token_preview()

        # Suggerimento Allineamento
        tip_frame = ttk.Frame(parent, style="Surface.TFrame", padding=8)
        tip_frame.pack(fill=tk.X, pady=(4, 10))
        ttk.Label(tip_frame, text=_t("wizard_alignment_tip"), style="Muted.TLabel", wraplength=580, justify=tk.LEFT).pack(fill=tk.X)

        # 2. Ganci Narrativi e Dinamiche di Gruppo (Obiettivo, Segreto, Legame, Cimelio)
        narr_card = ttk.Frame(parent, style="Surface.TFrame", padding=10)
        narr_card.pack(fill=tk.X, pady=(0, 10))
        
        # Helper per creare righe con combobox e dado 🎲
        def make_narrative_picker(label_text, var, options_list, badge_text=""):
            row = ttk.Frame(narr_card)
            row.pack(fill=tk.X, pady=3)
            
            top_line = ttk.Frame(row)
            top_line.pack(fill=tk.X)
            
            ttk.Label(top_line, text=label_text, font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
            if badge_text:
                ttk.Label(top_line, text=f" {badge_text}", style="Gold.TLabel").pack(side=tk.LEFT)
            
            def roll_val():
                if options_list:
                    pick = random.choice(options_list)
                    var.set(pick if isinstance(pick, str) else f"{pick.get('title', '')} — {pick.get('desc', '')}")
            
            ttk.Button(top_line, text="🎲", width=3, command=roll_val).pack(side=tk.RIGHT)

            raw_opts = [o if isinstance(o, str) else f"{o['title']} — {o['desc']}" for o in options_list]
            
            cb = ttk.Combobox(row, textvariable=var, values=raw_opts, state="normal")
            cb.pack(fill=tk.X, pady=(2, 4))
            return cb

        self.quest_var = tk.StringVar(value=self.char_data.get("personal_quest", f"{PERSONAL_QUESTS[0]['title']} — {PERSONAL_QUESTS[0]['desc']}"))
        make_narrative_picker(_t("wizard_personal_quest"), self.quest_var, PERSONAL_QUESTS)

        self.secret_var = tk.StringVar(value=self.char_data.get("secret", f"{CHARACTER_SECRETS[0]['title']} — {CHARACTER_SECRETS[0]['desc']}"))
        make_narrative_picker(_t("wizard_character_secret"), self.secret_var, CHARACTER_SECRETS, badge_text=_t("wizard_dm_only"))

        self.party_tie_var = tk.StringVar(value=self.char_data.get("party_tie", f"{PARTY_TIES[0]['title']} — {PARTY_TIES[0]['desc']}"))
        make_narrative_picker(_t("wizard_party_tie"), self.party_tie_var, PARTY_TIES)

        self.trinket_var = tk.StringVar(value=self.char_data.get("trinket", TRINKETS[0]))
        make_narrative_picker(_t("wizard_trinket"), self.trinket_var, TRINKETS)

        # 3. Generatore & Editor della Backstory
        story_card = ttk.Frame(parent)
        story_card.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        story_top = ttk.Frame(story_card)
        story_top.pack(fill=tk.X, pady=(0, 4))
        
        ttk.Label(story_top, text=_t("wizard_bio_story"), font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)
        
        def compose_story(variation=0):
            style_val = getattr(self, "story_style_var", None)
            style_str = style_val.get() if style_val else "heroic"
            party_tie_val = self.party_tie_var.get() if hasattr(self, "party_tie_var") else ""
            story = generate_backstory(
                name=self.name_var.get(),
                race=self.char_data.get("race", "Umano"),
                char_class=self.char_data.get("char_class", "Guerriero"),
                background=self.char_data.get("background", "Accolito"),
                origin_place=self.origin_var.get(),
                trait=self.trait_var.get() if hasattr(self, "trait_var") else "",
                ideal=self.ideal_var.get() if hasattr(self, "ideal_var") else "",
                bond=self.bond_var.get() if hasattr(self, "bond_var") else "",
                flaw=self.flaw_var.get() if hasattr(self, "flaw_var") else "",
                quest=self.quest_var.get(),
                secret=self.secret_var.get(),
                trinket=self.trinket_var.get(),
                party_tie=party_tie_val,
                narrative_style=style_str,
                include_headers=True,
                variation=variation
            )
            self.backstory_text.delete("1.0", tk.END)
            self.backstory_text.insert(tk.END, story)

        btn_compose = ttk.Button(story_top, text=_t("wizard_btn_compose"), command=compose_story, style="Gold.TButton")
        btn_compose.pack(side=tk.RIGHT, padx=2)

        def do_variation():
            var_num = random.randint(1, 9999)
            compose_story(variation=var_num)

        btn_var = ttk.Button(story_top, text=_t("wizard_btn_variation"), command=do_variation, style="Dark.TButton")
        btn_var.pack(side=tk.RIGHT, padx=2)

        def do_clear():
            self.backstory_text.delete("1.0", tk.END)

        btn_clear = ttk.Button(story_top, text=_t("clear"), command=do_clear, style="Dark.TButton")
        btn_clear.pack(side=tk.RIGHT, padx=2)

        style_frame = ttk.Frame(story_card)
        style_frame.pack(fill=tk.X, pady=(2, 4))
        ttk.Label(style_frame, text=_t("wizard_lbl_style"), font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(0, 4))
        self.story_style_var = tk.StringVar(value=_t("wizard_style_heroic"))
        style_cb = ttk.Combobox(
            style_frame,
            textvariable=self.story_style_var,
            values=[_t("wizard_style_heroic"), _t("wizard_style_dark"), _t("wizard_style_mysterious"), _t("wizard_style_picaresque")],
            state="readonly",
            width=28
        )
        style_cb.pack(side=tk.LEFT, padx=4)
        style_cb.bind("<<ComboboxSelected>>", lambda e: compose_story())

        txt_frame = ttk.Frame(story_card)
        txt_frame.pack(fill=tk.BOTH, expand=True, pady=(2, 6))

        scroll_y = ttk.Scrollbar(txt_frame, orient=tk.VERTICAL)
        self.backstory_text = tk.Text(txt_frame, height=10, wrap=tk.WORD, font=self.default_font, yscrollcommand=scroll_y.set)
        scroll_y.config(command=self.backstory_text.yview)
        self.backstory_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Se abbiamo già una backstory, la carichiamo, altrimenti componiamo una prima bozza evocativa
        existing_story = self.char_data.get("backstory", "").strip()
        if existing_story:
            self.backstory_text.insert(tk.END, existing_story)
        else:
            compose_story()

    # -------------------------------------------------------------------------
    # CONCLUSIONE E CREAZIONE FINALE
    # -------------------------------------------------------------------------
    def finish_creation(self):
        c = Character(name=self.char_data["name"], campaign=self.char_data["campaign"])
        c.race = self.char_data["race"]
        chosen_subrace = str(self.char_data.get("subrace") or "").strip()
        c.subrace = chosen_subrace
        c.origin_place = str(self.char_data.get("origin_place") or "").strip()
        c.high_elf_cantrip = str(self.char_data.get("high_elf_cantrip") or "").strip()
        from common.character_schema import normalize_draconic_ancestry
        c.draconic_ancestry = normalize_draconic_ancestry(self.char_data.get("draconic_ancestry") or "")
        c.char_class = self.char_data["char_class"]
        from common.character_schema import compute_barbarian_rage_max
        _init_rage = compute_barbarian_rage_max(c)
        c.class_resources["rage_max"] = _init_rage
        c.class_resources["rage_current"] = _init_rage
        c.background = self.char_data["background"]
        c.background_feature_name = self.char_data.get("background_feature_name", "")
        c.background_feature_desc = self.char_data.get("background_feature_desc", "")
        c.alignment = self.char_data.get("alignment", "")
        c.personality_trait = self.char_data.get("personality_trait", "")
        c.ideal = self.char_data.get("ideal", "")
        c.bond = self.char_data.get("bond", "")
        c.flaw = self.char_data.get("flaw", "")
        c.personal_quest = self.char_data.get("personal_quest", "")
        c.secret = self.char_data.get("secret", "")
        c.party_tie = self.char_data.get("party_tie", "")
        c.trinket = self.char_data.get("trinket", "")
        c.backstory = self.char_data.get("backstory", "")
        c.avatar_b64 = self.char_data.get("avatar_b64", "")
        c.avatar_path = self.char_data.get("avatar_path", "")
        c.level = 1
        
        # Calcolo attributi = array + bonus razza (+ eventuale sottorazza o scelta Mezzelfo)
        race_info = RACES.get(c.race, RACES.get(translate_race(c.race, "it"), RACES["Umano"]))
        effective_bonuses = dict(race_info.get("bonuses", {}))
        if c.race == "Mezzelfo":
            effective_bonuses = {"CAR": 2}
            he_b = self.char_data.get("half_elf_bonuses")
            if isinstance(he_b, (list, tuple)):
                for b_attr in he_b:
                    if b_attr in ATTRIBUTES and b_attr != "CAR":
                        effective_bonuses[b_attr] = effective_bonuses.get(b_attr, 0) + 1
            elif isinstance(he_b, dict):
                for he_k, he_v in he_b.items():
                    if he_k != "CAR" and he_k in ATTRIBUTES:
                        effective_bonuses[he_k] = effective_bonuses.get(he_k, 0) + int(he_v)

        subraces_dict = race_info.get("subraces", {})
        _subrace_en_to_it = {
            "hill dwarf": "Nano delle Colline",
            "mountain dwarf": "Nano delle Montagne",
            "gray dwarf": "Nano Grigio (Duergar)",
            "duergar": "Nano Grigio (Duergar)",
            "high elf": "Alto Elfo",
            "wood elf": "Elfo dei Boschi",
            "dark elf": "Elfo Oscuro (Drow)",
            "drow": "Elfo Oscuro (Drow)",
            "lightfoot halfling": "Halfling Piedelesto",
            "stout halfling": "Halfling Tozzo",
            "ghostwise halfling": "Halfling Spettrale",
            "rock gnome": "Gnomo delle Rocce",
            "forest gnome": "Gnomo delle Foreste",
            "deep gnome": "Gnomo del Profondo (Svirfneblin)",
            "svirfneblin": "Gnomo del Profondo (Svirfneblin)",
        }
        subrace_info = {}
        if chosen_subrace and isinstance(subraces_dict, dict):
            subrace_info = subraces_dict.get(chosen_subrace, {})
            if not subrace_info:
                cs_low = chosen_subrace.lower()
                alias_it = _subrace_en_to_it.get(cs_low)
                if alias_it and alias_it in subraces_dict:
                    subrace_info = subraces_dict[alias_it]
                else:
                    for sk, sv in subraces_dict.items():
                        if sk.lower() == cs_low:
                            subrace_info = sv
                            break
        for sub_k, sub_v in subrace_info.get("bonuses", {}).items():
            if sub_k not in race_info.get("bonuses", {}):
                effective_bonuses[sub_k] = effective_bonuses.get(sub_k, 0) + int(sub_v)

        if self.char_data.get("tasha_origin"):
            t_mode = self.char_data.get("tasha_mode", "+2/+1")
            t_stats = list(self.char_data.get("tasha_stats", ["FOR", "COS", "DES"]))
            effective_bonuses = {}
            if t_mode == "+1/+1/+1":
                for ts in t_stats[:3]:
                    if ts in ATTRIBUTES:
                        effective_bonuses[ts] = 1
            else:
                if len(t_stats) >= 1 and t_stats[0] in ATTRIBUTES:
                    effective_bonuses[t_stats[0]] = 2
                if len(t_stats) >= 2 and t_stats[1] in ATTRIBUTES and t_stats[1] != t_stats[0]:
                    effective_bonuses[t_stats[1]] = 1
            c.tasha_origin = True

        for attr in ATTRIBUTES:
            base = self.char_data["attributes"][attr]
            bonus = effective_bonuses.get(attr, 0)
            c.attributes[attr] = base + bonus
            
        def get_mod(val):
            return (val - 10) // 2

        con_mod = get_mod(c.attributes["COS"])
        dex_mod = get_mod(c.attributes["DES"])
        
        # Sottoclasse di Livello 1 (Chierico, Stregone, Warlock - D&D 5e RAW)
        chosen_subclass = self.char_data.get("subclass", "")
        if chosen_subclass:
            c.subclass = chosen_subclass.split("(")[0].strip()

        # Calcolo HP e Dado Vita (incluso eventuale bonus sottorazza es. Nano delle Colline +1 PF e Stregone Draconico +1 PF)
        from common.character_schema import has_dwarven_toughness
        class_info = CLASSES.get(c.char_class, CLASSES["Guerriero"])
        hp_sub_bonus = int(subrace_info.get("hp_bonus", 0))
        if hp_sub_bonus == 0 and has_dwarven_toughness(c):
            hp_sub_bonus = 1
        if "dracon" in str(getattr(c, "subclass", "")).lower():
            hp_sub_bonus += 1
        c.hp_max = class_info["hd"] + con_mod + hp_sub_bonus
        c.hp_current = c.hp_max
        c.hit_dice_type = f"d{class_info.get('hd', 8)}"
        c.hit_dice_total = 1
        c.hit_dice_current = 1

        # Taglia del Personaggio (D&D 5e RAW)
        small_races = ("halfling", "gnomo", "gnome", "coboldo", "kobold", "goblin")
        race_lower = str(c.race).lower()
        if any(r in race_lower for r in small_races):
            c.size = "Piccola"
        else:
            c.size = "Media"

        # Resistenze Razziali ai Danni (D&D 5e RAW)
        c.damage_resistances = list(getattr(c, "damage_resistances", []))
        if "nano" in race_lower or "dwarf" in race_lower:
            if "Veleno" not in c.damage_resistances:
                c.damage_resistances.append("Veleno")
        elif "tiefling" in race_lower:
            if "Fuoco" not in c.damage_resistances:
                c.damage_resistances.append("Fuoco")
        elif "aasimar" in race_lower:
            for r in ["Necrotico", "Radioso"]:
                if r not in c.damage_resistances:
                    c.damage_resistances.append(r)
        elif "draconide" in race_lower or "dragonborn" in race_lower:
            from common.character_schema import DRACONIC_ANCESTRY_TABLE, normalize_draconic_ancestry
            anc_key = normalize_draconic_ancestry(c.draconic_ancestry or self.char_data.get("draconic_ancestry", "") or chosen_subrace)
            if anc_key and anc_key in DRACONIC_ANCESTRY_TABLE:
                c.draconic_ancestry = anc_key
                res_type = DRACONIC_ANCESTRY_TABLE[anc_key]["damage_type"]
            else:
                res_type = "Fuoco"
            if res_type not in c.damage_resistances:
                c.damage_resistances.append(res_type)
        
        # Competenze nei Tiri Salvezza della classe (D&D 5e RAW)
        save_map = {
            "forza": "FOR", "destrezza": "DES", "costituzione": "COS",
            "intelligenza": "INT", "saggezza": "SAG", "carisma": "CAR",
            "strength": "FOR", "dexterity": "DES", "constitution": "COS",
            "intelligence": "INT", "wisdom": "SAG", "charisma": "CAR"
        }
        st_text = str(class_info.get("saving_throws", "")).lower()
        c.saving_throw_proficiencies = [
            abbr for name, abbr in save_map.items() if name in st_text
        ]
        if not c.saving_throw_proficiencies:
            c_cls_low = c.char_class.lower()
            default_saves = {
                "barbaro": ["FOR", "COS"], "bardo": ["DES", "CAR"], "chierico": ["SAG", "CAR"],
                "druido": ["INT", "SAG"], "guerriero": ["FOR", "COS"], "ladro": ["DES", "INT"],
                "mago": ["INT", "SAG"], "monaco": ["FOR", "DES"], "paladino": ["SAG", "CAR"],
                "ranger": ["FOR", "DES"], "stregone": ["COS", "CAR"], "warlock": ["SAG", "CAR"]
            }
            for k, v in default_saves.items():
                if k in c_cls_low:
                    c.saving_throw_proficiencies = list(v)
                    break
        
        # Competenze nelle Abilità di Classe predefinite (D&D 5e RAW)
        from common.starter_equipment import CLASS_DEFAULT_SKILLS
        char_class = c.char_class
        if char_class in CLASS_DEFAULT_SKILLS:
            for sk in CLASS_DEFAULT_SKILLS[char_class]:
                if hasattr(c, "skills") and isinstance(c.skills, dict):
                    if c.skills.get(sk, 0) == 0:
                        c.skills[sk] = 2 if char_class in ["Ladro", "Rogue"] and sk in ["Furtività", "Prestidigitazione"] else 1
        
        # Calcolo AC base (10 + Dex) e Velocità
        c.ac = 10 + dex_mod
        c.initiative = dex_mod
        c.speed_unit = self.char_data.get("speed_unit", getattr(c, "speed_unit", "m" if get_language() == "it" else "ft"))
        speed_ft = float(subrace_info.get("speed", race_info.get("speed", 30)) or 30)
        if c.speed_unit == "m":
            # Converte piedi 5e in metri (30 ft -> 9m, 25 ft -> 7.5m, 35 ft -> 10.5m)
            c.speed = round(speed_ft * 0.3, 1) if speed_ft > 15 else speed_ft
        else:
            c.speed = int(round(speed_ft))
        
        # Equipaggiamento iniziale di classe (armi, armature, scudi) e incantesimi
        from common.starter_equipment import apply_class_and_race_starter_kit
        apply_class_and_race_starter_kit(c)
        if hasattr(c, "sync_weapons_from_inventory"):
            c.sync_weapons_from_inventory()
        if hasattr(c, "recalculate_ac"):
            c.recalculate_ac()
        
        # Aggiungi oro iniziale del background e allinea lo slot monete
        bg_gold = int(self.char_data.get("background_gold", 10))
        if hasattr(c, "currency") and isinstance(c.currency, dict):
            c.currency["MO"] = c.currency.get("MO", 0) + bg_gold
            for it in getattr(c, "inventory_grid", []):
                if isinstance(it, dict) and (it.get("type") == "Valuta" or "monet" in str(it.get("name", "")).lower()):
                    it["qty"] = c.currency["MO"]
                    it["desc"] = f"Monete iniziali ({c.currency['MO']} MO)."
                    it["_coins_synced"] = True
                    break

        # Aggiungi cimelio all'inventario autorevole (inventory_grid con item_id stabile)
        if c.trinket:
            from common.character_schema import ensure_inventory_item_id
            trinket_item = {
                "name": f"Cimelio: {c.trinket[:25]}...",
                "type": "Cimelio",
                "desc": c.trinket,
                "qty": 1,
                "weight": 0.5,
                "container": "backpack",
            }
            ensure_inventory_item_id(trinket_item)
            if hasattr(c, "inventory_grid") and isinstance(c.inventory_grid, list):
                placed = False
                for idx in range(len(c.inventory_grid)):
                    if c.inventory_grid[idx] is None:
                        c.inventory_grid[idx] = trinket_item
                        placed = True
                        break
                if not placed:
                    c.inventory_grid.append(trinket_item)

        # Garantisce un item_id stabile e univoco su ogni oggetto iniziale in inventory_grid
        if hasattr(c, "inventory_grid") and isinstance(c.inventory_grid, list):
            from common.character_schema import ensure_inventory_item_id
            _seen_init_ids = set()
            for _it in c.inventory_grid:
                if isinstance(_it, dict):
                    ensure_inventory_item_id(_it, _seen_init_ids)

        # Competenze nelle abilità conferite dalla razza e dal background (con sostituzione automatica in caso di sovrapposizione PHB p. 125)
        extra_skills = list(race_info.get("racial_skills", [])) + list(self.char_data.get("background_skills", []))
        if hasattr(c, "skills") and isinstance(c.skills, dict):
            for sk in extra_skills:
                if sk in c.skills:
                    if c.skills[sk] == 0:
                        c.skills[sk] = 1
                    else:
                        for fallback_sk in ALL_SKILLS_5E:
                            if c.skills.get(fallback_sk, 0) == 0:
                                c.skills[fallback_sk] = 1
                                break

        # Privilegi del personaggio (Razza + Classe + Privilegio di Background)
        bg_feat_txt = ""
        if c.background_feature_name:
            bg_feat_txt = f"\n\nPrivilegio di Background ({c.background_feature_name}):\n{c.background_feature_desc}"
        
        c.features = f"Tratti razziali:\n{race_info['desc']}\n\nTratti classe:\n{class_info['desc']}{bg_feat_txt}"
        if self.char_data.get("tasha_origin"):
            swap_txt = str(self.char_data.get("tasha_prof_swap", "") or "").strip()
            if swap_txt:
                c.features += f"\n[Origine TCE - Scambio Competenze]: {swap_txt}"
                # Applica eventuale scambio di competenza abilità esplicito ("Vecchia -> Nuova" o "Old / New")
                import re as _tce_re
                m_swap = _tce_re.split(r"\s*(?:->|=>|➔|/|in)\s*", swap_txt, maxsplit=1, flags=_tce_re.IGNORECASE)
                if len(m_swap) == 2 and hasattr(c, "skills") and isinstance(c.skills, dict):
                    old_q = translate_skill(m_swap[0].strip(), "it").strip().lower()
                    new_q = translate_skill(m_swap[1].strip(), "it").strip().lower()
                    old_key = next((sk for sk in c.skills if sk.lower() == old_q or old_q in sk.lower()), None)
                    new_key = next((sk for sk in c.skills if sk.lower() == new_q or new_q in sk.lower()), None)
                    if old_key and new_key and old_key != new_key:
                        if c.skills.get(old_key, 0) > 0:
                            c.skills[old_key] = 0
                        if c.skills.get(new_key, 0) == 0:
                            c.skills[new_key] = 1
                    elif new_key and c.skills.get(new_key, 0) == 0:
                        c.skills[new_key] = 1

        # Diario del Personaggio (Note ben formattate pronte nel tab 'Diario')
        notes_lines = []
        notes_lines.append(f"# Biografia & Origini di {c.name}")
        notes_lines.append(f"**Razza:** {c.race} | **Classe:** {c.char_class} | **Background:** {c.background}")
        if self.char_data.get("origin_place"):
            notes_lines.append(f"**Luogo d'Origine:** {self.char_data['origin_place']}")
        if c.alignment:
            notes_lines.append(f"**Allineamento:** {c.alignment}")
        notes_lines.append("")
        
        notes_lines.append("## 🎭 Spunti di Ruolo (D&D 5e)")
        if c.personality_trait:
            notes_lines.append(f"- **Tratto Caratteriale:** {c.personality_trait}")
        if c.ideal:
            notes_lines.append(f"- **Ideale:** {c.ideal}")
        if c.bond:
            notes_lines.append(f"- **Legame:** {c.bond}")
        if c.flaw:
            notes_lines.append(f"- **Difetto:** {c.flaw}")
        notes_lines.append("")

        notes_lines.append("## 🎯 Obiettivi & Segreti")
        if c.personal_quest:
            notes_lines.append(f"- **Obiettivo Personale:** {c.personal_quest}")
        if c.secret:
            notes_lines.append(f"- **Segreto (per il Master):** {c.secret}")
        if c.party_tie:
            notes_lines.append(f"- **Legame con il Gruppo:** {c.party_tie}")
        if c.trinket:
            notes_lines.append(f"- **Cimelio Personale:** {c.trinket}")
        notes_lines.append("")

        if c.backstory:
            notes_lines.append("## 📖 Storia dell'Eroe")
            notes_lines.append(c.backstory)
            notes_lines.append("")

        notes_lines.append("## 📝 Diario delle Sessioni")
        notes_lines.append("*Spazio per appunti, indizi, promesse e scoperte durante le sessioni di gioco.*")
        c.journal_notes = "\n".join(notes_lines)

        # Fetch for Level 1 features (prima offline SRD istantaneo sul main thread, poi eventuale fallback online)
        off_data = None
        try:
            from common.srd_offline import get_class_level_features_offline
            off_data = get_class_level_features_offline(c.char_class, 1)
        except Exception:
            off_data = None

        is_warlock = "warlock" in str(c.char_class or "").lower()
        if off_data and off_data.get("features"):
            c.features += "\n\n--- Privilegi di Livello 1 ---\n" + "\n".join(f"- {ft}" for ft in off_data["features"])
            if off_data.get("spell_slots"):
                if is_warlock:
                    cnt = int(off_data["spell_slots"].get("1", 1) or 1)
                    c.pact_slots = {"max": cnt, "current": cnt, "level": 1}
                    c.spell_slots["1"] = {"max": 0, "current": 0}
                else:
                    for lvl_str, cnt in off_data["spell_slots"].items():
                        c.spell_slots[str(lvl_str)] = {"max": cnt, "current": cnt}
            self._on_creation_done(c)
            return

        def _fetch_level_1_online():
            try:
                import urllib.request
                import json
                from .progression_ui import CLASS_MAP
                class_en = CLASS_MAP.get(c.char_class.lower())
                if class_en:
                    req = urllib.request.Request(
                        f"https://www.dnd5eapi.co/api/classes/{class_en}/levels/1",
                        headers={'User-Agent': 'Mozilla/5.0'}
                    )
                    with urllib.request.urlopen(req, timeout=1.5) as resp:
                        data = json.loads(resp.read().decode('utf-8'))
                    feats = [f["name"] for f in data.get("features", [])]
                    if feats:
                        c.features += "\n\n--- Privilegi di Livello 1 (API) ---\n" + "\n".join(f"- {ft}" for ft in feats)
                    sc = data.get("spellcasting")
                    if sc:
                        if is_warlock:
                            cnt = int(sc.get("spell_slots_level_1", 1) or 1)
                            c.pact_slots = {"max": cnt, "current": cnt, "level": 1}
                            c.spell_slots["1"] = {"max": 0, "current": 0}
                        else:
                            for i in range(1, 10):
                                key = f"spell_slots_level_{i}"
                                if key in sc:
                                    c.spell_slots[str(i)] = {"max": sc[key], "current": sc[key]}
            except Exception:
                pass
            
            try:
                if self.winfo_exists() and hasattr(self, 'master') and self.master and self.master.winfo_exists():
                    self.master.after(0, lambda: self._on_creation_done(c) if self.winfo_exists() else None)
            except Exception:
                pass
            
        import threading
        threading.Thread(target=_fetch_level_1_online, daemon=True).start()

    def _on_creation_done(self, c):
        try:
            from client.character_sheet_ui import parse_features_text
            if getattr(c, "features", "").strip() and not getattr(c, "features_list", None):
                c.features_list = parse_features_text(c.features)
        except Exception:
            pass
        self.manager.add_character(c)
        try:
            messagebox.showinfo(_t("success"), _t("wizard_msg_char_created").format(name=c.name), parent=self)
        except Exception:
            pass
        try:
            self.clear_container()
        except Exception:
            pass
        if self.on_complete_callback:
            try:
                self.on_complete_callback(c)
            except Exception:
                pass
        if not self.is_embedded or not self.on_complete_callback:
            try:
                self.close_wizard()
            except Exception:
                pass


class CharacterCreationWizard(tk.Toplevel):
    """
    Finestra modale per la creazione guidata del personaggio (retrocompatibile al 100%).
    Incapsula CharacterCreationWizardFrame delegando attributi e metodi.
    """
    def __init__(self, master, manager, on_complete_callback):
        super().__init__(master)
        self.title(f"{_t('app_title')} • {_t('wizard_window_title')}")
        self.minsize(680, 560)
        try:
            sw = self.winfo_screenwidth() or 1280
            sh = self.winfo_screenheight() or 800
            self.geometry(f"{min(760, max(680, sw - 40))}x{min(720, max(560, sh - 80))}")
        except Exception:
            self.geometry("760x640")
        apply_modern_window_style(self)
        try:
            self.update_idletasks()
        except tk.TclError:
            pass
        self.transient(master)
        self.grab_set()

        self._frame_internal = CharacterCreationWizardFrame(
            self,
            manager=manager,
            on_complete_callback=on_complete_callback,
            on_close_callback=self.destroy,
            is_embedded=False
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
