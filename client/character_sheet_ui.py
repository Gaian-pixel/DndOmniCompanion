import tkinter as tk
import html
import re
import threading
import uuid
import urllib.request
import urllib.parse
import json
from common.messagebox import messagebox
from tkinter import ttk, simpledialog, scrolledtext
from common.theme import (
    BG_COLOR, SURFACE_COLOR, SURFACE_COLOR_ALT, BORDER_COLOR,
    TEXT_COLOR, TEXT_MUTED, TEXT_DARK,
    ACCENT_GOLD, ACCENT_RED, ACCENT_GREEN, ACCENT_BLUE,
    FONT_MAIN, FONT_TITLE, FONT_HEADER, FONT_BOLD, FONT_SMALL,
    apply_modern_window_style
)
from common.i18n import (
    _t, get_language, translate_ability, translate_skill,
    get_distance_unit, set_distance_unit, convert_speed_value,
    register_language_listener, unregister_language_listener
)
from common.ui_lifecycle import safe_after, cancel_all_after_timers
from components.ui_components import ToolTip
from client.sheet_panels import VitalsPanel, InventoryPanel, SpellsPanel, CombatPanel


def get_item_icon(item):
    """Restituisce l'emoji più appropriata per la tipologia di oggetto."""
    if not item or not isinstance(item, dict):
        return "📦"
    t = str(item.get("type", "")).lower().strip()
    n = str(item.get("name", "")).lower()
    if any(k in t or k in n for k in ["armatura", "armor", "scudo", "shield", "cuoio", "leather", "maglia", "chain", "piastre", "plate", "pettorale"]):
        return "🛡️"
    if any(k in t or k in n for k in ["arma", "weapon", "spada", "sword", "arco", "bow", "pugnale", "dagger", "balestra", "crossbow", "ascia", "axe", "martello", "hammer", "bastone", "staff", "lancia", "spear", "stocco", "rapier", "scimitarra", "scimitar", "dardo", "dart", "giavellotto", "javelin"]):
        return "⚔️"
    if any(k in t or k in n for k in ["pozione", "potion", "consumabile", "consumable", "elisir", "elixir", "fiala", "vial", "unguento", "olio"]):
        return "🧪"
    if any(k in t or k in n for k in ["pergamena", "scroll", "documento", "document", "libro", "book", "mappa", "map", "lettera", "letter"]):
        return "📜"
    if any(k in t or k in n for k in ["anello", "ring", "amuleto", "amulet", "collana", "necklace", "gemma", "gem", "gioiello", "talismano"]):
        return "💍"
    if any(k in t or k in n for k in ["attrezzi", "strumento", "tools", "kit", "liuto", "lute", "flauto", "grimaldello", "lockpick", "focus"]):
        return "🧰"
    if any(k in t or k in n for k in ["razion", "ration", "cibo", "food", "acqua", "water", "otre", "torcia", "torch", "corda", "rope", "zaino", "backpack", "coperta", "equipaggiamento", "equipment"]):
        return "🎒"
    if any(k in t or k in n for k in ["valuta", "currency", "moneta", "coin", "borsa"]):
        return "🪙"
    return "📦"


def _set_tooltip(widget, text):
    """Imposta o aggiorna riutilizzando il ToolTip esistente del widget (evita handler duplicati)."""
    if not widget:
        return
    tip = getattr(widget, "_tooltip_obj", None)
    if tip is not None:
        tip.set_text(text)
    else:
        widget._tooltip_obj = ToolTip(widget, text)


def _safe_int_var(var, default: int = 0) -> int:
    """Legge in modo sicuro un IntVar/Entry evitando crash tk.TclError su campo vuoto."""
    try:
        val = var.get()
        if val in (None, ""):
            return default
        return int(val)
    except (tk.TclError, ValueError, TypeError):
        return default


def _safe_float_var(var, default: float = 0.0) -> float:
    """Legge in modo sicuro un DoubleVar/Entry evitando crash tk.TclError su campo vuoto."""
    try:
        val = var.get()
        if val in (None, ""):
            return default
        return float(val)
    except (tk.TclError, ValueError, TypeError):
        return default

SRD_SUBCLASSES = {
    "barbaro": ["Cammino del Berserker", "Cammino del Combattente Totemico", "Cammino dello Zelota"],
    "barbarian": ["Path of the Berserker", "Path of the Totem Warrior", "Path of the Zealot"],
    "bardo": ["Collegio della Sapienza", "Collegio del Valore", "Collegio delle Spade"],
    "bard": ["College of Lore", "College of Valor", "College of Swords"],
    "chierico": ["Dominio della Vita", "Dominio della Luce", "Dominio della Guerra", "Dominio dell'Inganno", "Dominio della Tempesta"],
    "cleric": ["Life Domain", "Light Domain", "War Domain", "Trickery Domain", "Tempest Domain"],
    "druido": ["Circolo della Terra", "Circolo della Luna", "Circolo delle Spore"],
    "druid": ["Circle of the Land", "Circle of the Moon", "Circle of Spores"],
    "guerriero": ["Campione", "Maestro di Battaglia", "Cavaliere Mistico", "Arciere Arcano"],
    "fighter": ["Champion", "Battle Master", "Eldritch Knight", "Arcane Archer"],
    "monaco": ["Via della Mano Aperta", "Via dell'Ombra", "Via dei Quattro Elementi", "Via del Kensei"],
    "monk": ["Way of the Open Hand", "Way of Shadow", "Way of the Four Elements", "Way of the Kensei"],
    "paladino": ["Giuramento di Devozione", "Giuramento degli Antichi", "Giuramento di Vendetta", "Giuramento di Conquista"],
    "paladin": ["Oath of Devotion", "Oath of the Ancients", "Oath of Vengeance", "Oath of Conquest"],
    "ranger": ["Cacciatore", "Signore delle Bestie", "Giramondo dell'Orizzonte"],
    "ladro": ["Assassino", "Furfante", "Mistico Mistificatore", "Spadaccino"],
    "rogue": ["Assassin", "Thief", "Arcane Trickster", "Swashbuckler"],
    "stregone": ["Stirpe Draconica", "Magia Selvaggia", "Anima Favorevole"],
    "sorcerer": ["Draconic Bloodline", "Wild Magic", "Divine Soul"],
    "warlock": ["Il Signore Immondo", "Il Grande Antico", "La Fatata", "La Lama del Patto"],
    "mago": ["Scuola di Invocazione", "Scuola di Abiurazione", "Scuola di Divinazione", "Scuola di Necromanzia", "Scuola di Trasmutazione", "Scuola di Illusione", "Scuola di Incantamento", "Scuola di Evocazione"],
    "wizard": ["School of Evocation", "School of Abjuration", "School of Divination", "School of Necromancy", "School of Transmutation", "School of Illusion", "School of Enchantment", "School of Conjuration"]
}


def configure_markdown_tags(text_widget):
    """Configura i tag grafici per il rendering Markdown ricco e dark fantasy."""
    text_widget.tag_configure("h1", font=("Segoe UI", 13, "bold"), foreground=ACCENT_GOLD, spacing1=8, spacing3=4)
    text_widget.tag_configure("h2", font=("Segoe UI", 11, "bold"), foreground=ACCENT_GOLD, spacing1=6, spacing3=3)
    text_widget.tag_configure("h3", font=("Segoe UI", 10, "bold"), foreground="#F1C40F", spacing1=5, spacing3=2)
    text_widget.tag_configure("h4", font=("Segoe UI", 9, "bold"), foreground="#5DADE2", spacing1=4, spacing3=2)
    text_widget.tag_configure("bold", font=("Segoe UI", 9, "bold"), foreground="#FFFFFF")
    text_widget.tag_configure("italic", font=("Segoe UI", 9, "italic"), foreground="#D0D0D0")
    text_widget.tag_configure("bullet_symbol", font=("Segoe UI", 9, "bold"), foreground=ACCENT_GOLD, lmargin1=16, lmargin2=28)
    text_widget.tag_configure("bullet_line", font=("Segoe UI", 9), foreground=TEXT_COLOR, lmargin1=16, lmargin2=28, spacing1=2, spacing3=2)
    text_widget.tag_configure("normal", font=("Segoe UI", 9), foreground=TEXT_COLOR, spacing1=2, spacing3=2)
    text_widget.tag_configure("quote", font=("Segoe UI", 9, "italic"), foreground=TEXT_MUTED, lmargin1=20, lmargin2=20, spacing1=2, spacing3=2)

def render_markdown_to_widget(text_widget, markdown_text: str):
    """Parsa e inserisce testo formattato Markdown in uno ScrolledText/Text."""
    text_widget.config(state="normal")
    text_widget.delete("1.0", tk.END)
    if not markdown_text:
        text_widget.config(state="disabled")
        return

    def _insert_inline(txt, base_tags=("normal",)):
        tokens = re.split(r'(\*\*.*?\*\*|\*.*?\*)', txt)
        for tok in tokens:
            if not tok: continue
            if tok.startswith("**") and tok.endswith("**") and len(tok) >= 4:
                text_widget.insert(tk.END, tok[2:-2], ("bold",) + base_tags)
            elif tok.startswith("*") and tok.endswith("*") and len(tok) >= 2:
                text_widget.insert(tk.END, tok[1:-1], ("italic",) + base_tags)
            else:
                text_widget.insert(tk.END, tok, base_tags)

    lines = markdown_text.splitlines()
    for line in lines:
        stripped = line.strip()
        if not stripped:
            text_widget.insert(tk.END, "\n", ("normal",))
            continue
        if stripped.startswith("#### "):
            text_widget.insert(tk.END, stripped[5:] + "\n", ("h4",))
        elif stripped.startswith("### "):
            text_widget.insert(tk.END, stripped[4:] + "\n", ("h3",))
        elif stripped.startswith("## "):
            text_widget.insert(tk.END, stripped[3:] + "\n", ("h2",))
        elif stripped.startswith("# "):
            text_widget.insert(tk.END, stripped[2:] + "\n", ("h1",))
        elif stripped.startswith("> "):
            text_widget.insert(tk.END, stripped[2:] + "\n", ("quote",))
        elif stripped.startswith("• ") or stripped.startswith("- "):
            bullet_body = stripped[2:]
            text_widget.insert(tk.END, "  • ", ("bullet_symbol",))
            _insert_inline(bullet_body, base_tags=("bullet_line",))
            text_widget.insert(tk.END, "\n", ("bullet_line",))
        else:
            _insert_inline(line, base_tags=("normal",))
            text_widget.insert(tk.END, "\n", ("normal",))

    text_widget.config(state="disabled")

def parse_features_text(raw_text: str):
    """Estrae categorie e tratti strutturati da un testo libero con sezioni standard D&D."""
    if not raw_text or not raw_text.strip():
        return []
    items = []
    current_cat = "Altro"
    current_title = ""
    current_body = []
    
    for line in raw_text.splitlines():
        s = line.strip()
        if not s:
            if current_body:
                current_body.append("")
            continue
        s_lower = s.lower()
        if s_lower.startswith("tratti razziali") or "tratti razziali:" in s_lower:
            if current_title:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
            current_cat = "Tratto Razziale"
            current_title = "Tratti Razziali"
        elif s_lower.startswith("tratti classe") or "tratti classe:" in s_lower:
            if current_title:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
            current_cat = "Privilegio di Classe"
            current_title = "Tratti di Classe Base"
        elif "privilegio di background" in s_lower or s_lower.startswith("background:"):
            if current_title:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
            current_cat = "Tratto di Background"
            m = re.search(r'\((.*?)\)', s)
            current_title = f"Background: {m.group(1)}" if m else "Privilegio di Background"
        elif s.startswith("---") and "---" in s[3:]:
            if current_title:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
            current_cat = "Privilegio di Classe"
            clean_hdr = s.replace("-", "").strip()
            current_title = clean_hdr or "Privilegi di Livello"
        elif (s.startswith("- ") or s.startswith("• ")) and not s.startswith("---"):
            if current_title and current_body:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
                current_title = ""
            ft_name = s[2:].strip()
            cat = current_cat if current_cat != "Altro" else "Privilegio di Classe"
            items.append({"name": ft_name, "category": cat, "desc": ft_name})
        elif s.startswith("=== ") and s.endswith(" ==="):
            if current_title:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
            clean_cat = s[4:-4].strip().title()
            current_cat = clean_cat
            current_title = ""
        elif s.startswith("★ "):
            if current_title:
                items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
                current_body = []
            current_title = s[2:].strip()
        else:
            if not current_title:
                current_title = s[:30]
            current_body.append(line)
            
    if current_title and current_body:
        items.append({"name": current_title, "category": current_cat, "desc": "\n".join(current_body).strip()})
        
    return items

def serialize_features_list(features_list):
    """Rigenera il testo leggibile di features mantenendo la compatibilità con export e schede."""
    if not features_list:
        return ""
    grouped = {}
    for feat in features_list:
        cat = feat.get("category", "Altro")
        grouped.setdefault(cat, []).append(feat)
        
    lines = []
    order = ["Tratto Razziale", "Privilegio di Classe", "Tratto di Background", "Talento", "Altro"]
    
    for cat in order:
        items = grouped.get(cat, [])
        if not items: continue
        if cat == "Tratto Razziale":
            lines.append("=== TRATTI RAZZIALI ===")
        elif cat == "Privilegio di Classe":
            lines.append("=== PRIVILEGI DI CLASSE ===")
        elif cat == "Tratto di Background":
            lines.append("=== TRATTI DI BACKGROUND ===")
        elif cat == "Talento":
            lines.append("=== TALENTI & DONI ===")
        else:
            lines.append("=== ALTRI TRATTI E CAPACITÀ ===")
            
        for item in items:
            name = item.get("name", "Tratto")
            desc = item.get("desc", "").strip()
            lines.append(f"★ {name}")
            if desc:
                lines.append(desc)
            lines.append("")
            
    for cat, items in grouped.items():
        if cat not in order and items:
            lines.append(f"=== {cat.upper()} ===")
            for item in items:
                lines.append(f"★ {item.get('name', 'Tratto')}")
                if item.get("desc"): lines.append(item.get("desc").strip())
                lines.append("")
                
    return "\n".join(lines).strip()


class FeatureEditorDialog(tk.Toplevel):
    def __init__(self, parent, item=None, on_save_callback=None):
        super().__init__(parent)
        self.item = item or {}
        self.on_save_callback = on_save_callback
        is_edit = bool(item)
        self.title("Modifica Tratto / Privilegio" if is_edit else "Nuovo Tratto o Privilegio")
        self.geometry("520x460")
        self.minsize(440, 380)
        self.transient(parent)
        self.grab_set()
        apply_modern_window_style(self)
        
        body = ttk.Frame(self, padding="14")
        body.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(body, text="★ Modifica Tratto o Privilegio" if is_edit else "★ Aggiungi Tratto o Privilegio", font=FONT_BOLD).pack(anchor="w", pady=(0, 10))
        
        ttk.Label(body, text="Nome:", style="Muted.TLabel").pack(anchor="w", pady=(2, 1))
        self.name_var = tk.StringVar(value=self.item.get("name", ""))
        self.name_entry = ttk.Entry(body, textvariable=self.name_var)
        self.name_entry.pack(fill=tk.X, pady=(0, 8))
        self.name_entry.focus_set()
        
        ttk.Label(body, text="Categoria:", style="Muted.TLabel").pack(anchor="w", pady=(2, 1))
        self.cat_var = tk.StringVar(value=self.item.get("category", "Privilegio di Classe"))
        cats = ["Privilegio di Classe", "Tratto Razziale", "Tratto di Background", "Talento", "Altro"]
        self.cat_combo = ttk.Combobox(body, textvariable=self.cat_var, values=cats, state="readonly")
        self.cat_combo.pack(fill=tk.X, pady=(0, 8))
        
        ttk.Label(body, text="Descrizione & Dettagli:", style="Muted.TLabel").pack(anchor="w", pady=(2, 1))
        self.desc_text = scrolledtext.ScrolledText(body, wrap=tk.WORD, font=FONT_MAIN, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=6, pady=6)
        self.desc_text.pack(fill=tk.BOTH, expand=True, pady=(0, 12))
        self.desc_text.insert("1.0", self.item.get("desc", ""))
        
        btn_box = ttk.Frame(body)
        btn_box.pack(fill=tk.X)
        
        def save_and_close():
            nm = self.name_var.get().strip()
            if not nm:
                messagebox.showwarning("Nome Mancante", "Inserisci un nome per il tratto o privilegio.", parent=self)
                return
            cat = self.cat_var.get().strip() or "Altro"
            desc = self.desc_text.get("1.0", tk.END).strip()
            result = {"name": nm, "category": cat, "desc": desc}
            if self.on_save_callback:
                self.on_save_callback(result)
            self.destroy()
            
        ttk.Button(btn_box, text="💾 Salva", command=save_and_close, style="Success.TButton").pack(side=tk.RIGHT, padx=4)
        ttk.Button(btn_box, text="Annulla", command=self.destroy).pack(side=tk.RIGHT, padx=4)


def _prevalidate_client_spell_cast(char, spell: dict, is_subtle: bool = False):
    """Pre-valida le regole 5e fondamentali (0 PF/Incapacitato, Ira, Silenzio senza Celato, armatura non competente) prima di consumare risorse client."""
    if not char:
        return True, ""
    try:
        hp_val = int(getattr(char, "hp_current", getattr(char, "hp", 1)) or 0)
    except (ValueError, TypeError):
        hp_val = 1
    from common.dnd5e_tables import is_incapacitated_entity
    if hp_val <= 0 or is_incapacitated_entity(char):
        return False, "Non puoi lanciare incantesimi mentre sei a 0 PF o incapacitato!"
    conds = [str(c).strip().lower() for c in (getattr(char, "conditions", []) or [])]
    if any(c in ("ira", "rage", "ira barbarica", "barbarian rage") for c in conds):
        return False, "Non puoi lanciare incantesimi mentre sei in Ira Barbarica (PHB p. 48)!"
    comps = str((spell or {}).get("components", "V") or "V").upper()
    has_verbal = "V" in comps
    if has_verbal and not is_subtle and any(
        k in c for c in conds for k in ("silenzi", "silenc", "imbavagliat", "gagged", "muto")
    ):
        return False, "Sei Silenziato e non puoi lanciare incantesimi con componente Verbale (V)!"
    try:
        from common.feats_and_classes import get_armor_nonproficiency_penalties
        pen = get_armor_nonproficiency_penalties(char)
        if pen.get("cannot_cast_spells"):
            return False, f"Indossi armatura/scudo senza competenza ({', '.join(pen.get('missing', []))}) e non puoi lanciare incantesimi (PHB p. 144)!"
    except Exception:
        pass
    return True, ""


def _get_spell_action_cost_type(spell: dict, metamagic_key: str = "") -> str:
    """Return 'bonus', 'reaction', or 'action' from spell casting time and active metamagic."""
    m_low = str(metamagic_key or "").lower()
    if "rapido" in m_low or "quicken" in m_low:
        return "bonus"
    t_low = str((spell or {}).get("time", "") or "").lower()
    if "bonus" in t_low:
        return "bonus"
    if "reazion" in t_low or "reaction" in t_low:
        return "reaction"
    return "action"


class CharacterSheetFrame(ttk.Frame):
    def __init__(self, master, character, manager, on_save_callback=None, roll_callback=None, trade_callback=None, give_gold_callback=None, players_list_callback=None, attack_callback=None, long_rest_callback=None, custom_spell_request_callback=None, request_currency_callback=None, request_item_callback=None, is_connected=False, request_journal_approval_callback=None, on_close_callback=None, on_detach_callback=None, on_dock_callback=None, is_overlay=False, network=None, cast_spell_callback=None, combat_active=False, breath_weapon_callback=None, **kwargs):
        super().__init__(master, **kwargs)
        self.character = character
        self.manager = manager
        self.on_save_callback = on_save_callback
        self.roll_callback = roll_callback
        self.long_rest_callback = long_rest_callback
        self.trade_callback = trade_callback
        self.give_gold_callback = give_gold_callback
        self.players_list_callback = players_list_callback
        self.attack_callback = attack_callback
        self.cast_spell_callback = cast_spell_callback
        self.custom_spell_request_callback = custom_spell_request_callback
        self.request_currency_callback = request_currency_callback
        self.request_item_callback = request_item_callback
        self.is_connected = is_connected
        self.network = network
        self.combat_active = bool(combat_active)
        self.breath_weapon_callback = breath_weapon_callback
        self.default_font = ("Georgia", 10)
        self.initial_currency = {}
        self.request_journal_approval_callback = request_journal_approval_callback
        self._suppress_weight_sync = True
        self._initial_text_fields = {}
        self._initial_state_snapshot = None
        self._markdown_widgets = {}
        self.current_container_filter = "all"
        self.inventory_row_frames = []
        self.container_quick_buttons = []
        self.spend_buttons = []
        self.container_filter_btns = {}
        self.on_close_callback = on_close_callback
        self.on_detach_callback = on_detach_callback
        self.on_dock_callback = on_dock_callback
        self.is_overlay = is_overlay
        self._layout_mode = None
        self._compact_view_mode = "tabs"
        self._last_reflow_w = 0
        self._reflow_after_id = None
        self._wheel_bindings = []
        self._scroll_canvases = []
        self._loading_data = False
        self._checking_attunement = False
        
        self.setup_ui()
        self.load_data()
        try:
            register_language_listener(self.on_language_changed)
        except Exception:
            pass

    def _capture_initial_state(self):
        import copy
        self._initial_state_snapshot = {
            "name": getattr(self.character, "name", ""),
            "campaign": getattr(self.character, "campaign", ""),
            "char_class": getattr(self.character, "char_class", ""),
            "level": getattr(self.character, "level", 1),
            "race": getattr(self.character, "race", ""),
            "subclass": getattr(self.character, "subclass", ""),
            "background": getattr(self.character, "background", ""),
            "alignment": getattr(self.character, "alignment", ""),
            "attributes": copy.deepcopy(getattr(self.character, "attributes", {})),
            "skills": copy.deepcopy(getattr(self.character, "skills", {})),
            "hp_current": getattr(self.character, "hp_current", 10),
            "hp_max": getattr(self.character, "hp_max", 10),
            "ac": getattr(self.character, "ac", 10),
            "initiative": getattr(self.character, "initiative", 0),
            "speed": getattr(self.character, "speed", 30),
            "speed_unit": getattr(self.character, "speed_unit", "ft"),
            "currency": copy.deepcopy(getattr(self.character, "currency", {})),
            "spell_slots": copy.deepcopy(getattr(self.character, "spell_slots", {})),
        }

    def on_language_changed(self, lang_code):
        try:
            safe_after(self, 0, self.refresh_ui_language)
        except Exception:
            pass

    def refresh_ui_language(self):
        try:
            # 1. Action Bar & Simple Label/Button Texts
            if getattr(self, "lbl_sheet_banner", None) is not None and getattr(self, "character", None) is not None:
                self.lbl_sheet_banner.config(
                    text=f"📜 {_t('sheet_title')} • {self.character.name} (Livello {self.character.level} {self.character.char_class})"
                )
            for attr, txt in (
                ("btn_close_overlay", _t("sheet_btn_close_esc")),
                ("btn_detach", _t("sheet_btn_detach")),
                ("btn_dock", _t("sheet_btn_dock")),
                ("btn_quick_save", _t("sheet_btn_quick_save")),
                ("btn_export", _t("sheet_btn_export_dialog")),
                ("lbl_subclass_title", _t("sheet_header_subclass")),
                ("lbl_bg_title", _t("sheet_header_background")),
                ("lbl_align_title", _t("sheet_header_alignment")),
                ("btn_edit_avatar", _t("sheet_btn_token")),
                ("lbl_saves_header", _t("sheet_saves_header")),
                ("lbl_weapons_hdr", _t("sheet_weapons_header")),
                ("lbl_resources_hdr", _t("sheet_features_resources")),
                ("btn_add_resource", _t("sheet_features_new_resource")),
                ("lbl_features_hdr", _t("sheet_features_header")),
                ("btn_prop_features", _t("sheet_features_propose")),
                ("btn_del_feature", _t("sheet_features_delete")),
                ("btn_edit_feature", _t("sheet_features_edit")),
                ("btn_add_feature", _t("sheet_features_add")),
                ("feat_detail_title", _t("sheet_features_placeholder")),
                ("lbl_container_filter", _t("container_filter_label")),
                ("btn_remove_spell", _t("remove")),
                ("btn_cast_spell", _t("sheet_spellbook_cast_btn")),
                ("levelup_btn", _t("sheet_levelup_btn")),
            ):
                widget = getattr(self, attr, None)
                if widget is not None:
                    widget.config(text=txt)

            if callable(getattr(self, "update_inspiration_ui", None)):
                self.update_inspiration_ui()

            # 2. Ability Boxes & Saves & Skills
            for a, lbl in (getattr(self, "attr_name_labels", None) or {}).items():
                if lbl is not None:
                    lbl.config(text=translate_ability(a))
            for a, lbl in (getattr(self, "save_name_labels", None) or {}).items():
                if lbl is not None:
                    lbl.config(text=translate_ability(a))
            skill_map = getattr(self, "skill_map", None) or {}
            for sk, lbl in (getattr(self, "skill_name_labels", None) or {}).items():
                if lbl is not None:
                    st = skill_map.get(sk, "FOR")
                    lbl.config(text=f"{translate_skill(sk)} ({translate_ability(st)})")

            # 3. Notebook Tabs
            if getattr(self, "notebook", None) is not None:
                try:
                    self.notebook.tab(0, text=_t("sheet_tab_weapons"))
                    self.notebook.tab(1, text=_t("sheet_tab_inventory"))
                    self.notebook.tab(2, text=_t("sheet_tab_features"))
                    self.notebook.tab(3, text=_t("sheet_tab_spellbook"))
                    self.notebook.tab(4, text=_t("sheet_tab_journal"))
                    self.notebook.tab(5, text=_t("sheet_tab_quick_notes"))
                except Exception:
                    pass

            # 4. Weapons Tab
            if getattr(self, "btn_add_weapon", None) is not None:
                add_w_txt = (_t("btn_request_item", default="+ Richiedi Arma") if get_language() == "it" else "+ Request Weapon") if self.is_connected else _t("sheet_weapons_add")
                self.btn_add_weapon.config(text=add_w_txt)
            if callable(getattr(self, "refresh_weapons_list", None)):
                self.refresh_weapons_list()

            # 5. Features Tab
            if callable(getattr(self, "refresh_custom_resources_ui", None)):
                self.refresh_custom_resources_ui()

            # 6. Inventory & Vitals & Toggle
            if callable(getattr(self, "refresh_inventory_grid", None)) and getattr(self, "character", None):
                self.refresh_inventory_grid()
            elif getattr(self, "container_filter_btns", None):
                labels = {
                    "all": _t("container_filter_all") if get_language() == "it" else "📦 All",
                    "backpack": _t("container_backpack"),
                    "equipped": _t("container_equipped"),
                    "bag_of_holding": _t("container_bag_of_holding"),
                    "haversack": _t("container_haversack"),
                    "mount": _t("container_mount"),
                }
                for k, btn in self.container_filter_btns.items():
                    if btn is not None and k in labels:
                        btn.config(text=labels[k])
            if callable(getattr(self, "update_encumbrance_display", None)):
                self.update_encumbrance_display()
            if callable(getattr(self, "_update_vitals_display", None)):
                self._update_vitals_display()
            if callable(getattr(self, "_update_compact_toggle_text", None)):
                self._update_compact_toggle_text()

            # 7. Spellbook Tab
            if getattr(self, "spell_tree", None) is not None:
                try:
                    self.spell_tree.heading("Nome", text=_t("col_spell_name"))
                    self.spell_tree.heading("Tempo", text=_t("col_casting_time"))
                    self.spell_tree.heading("Raggio", text=_t("col_range"))
                except Exception:
                    pass
            if callable(getattr(self, "refresh_spell_list", None)):
                self.refresh_spell_list()

        except Exception as e:
            print(f"[character_sheet_ui] Error refreshing UI language: {e}")

    def destroy(self):
        cancel_all_after_timers(self)
        for top_w, seq, func_id in getattr(self, "_wheel_bindings", []):
            try:
                if top_w and top_w.winfo_exists():
                    top_w.unbind(seq, func_id)
            except Exception:
                pass
        self._wheel_bindings = []
        try:
            unregister_language_listener(self.on_language_changed)
        except Exception:
            pass
        super().destroy()

    def cancel_sheet(self):
        import copy
        if self._initial_state_snapshot and hasattr(self, "character") and self.character:
            for k, v in self._initial_state_snapshot.items():
                setattr(self.character, k, copy.deepcopy(v))
        self.close_sheet()

    def _has_unsaved_changes(self):
        snap = self._initial_state_snapshot
        if not snap or not hasattr(self, "character") or not self.character:
            return False
        try:
            if not self.is_connected and hasattr(self, "name_var"):
                cur_name = self.name_var.get().strip()
                snap_name = str(snap.get("name", "") or "").strip()
                if cur_name and cur_name != snap_name:
                    return True
            if hasattr(self, "campaign_var") and self.campaign_var.get() != (snap.get("campaign", "") or ""):
                return True
            if hasattr(self, "background_var") and self.background_var.get().strip() != str(snap.get("background", "") or "").strip():
                return True
            if hasattr(self, "alignment_var") and self.alignment_var.get().strip() != str(snap.get("alignment", "") or "").strip():
                return True
            if hasattr(self, "speed_unit_var") and self.speed_unit_var.get() != (snap.get("speed_unit", "ft") or "ft"):
                return True

            snap_curr = snap.get("currency", {}) or {}
            for coin, var in getattr(self, "currency_vars", {}).items():
                try:
                    if int(var.get()) != int(snap_curr.get(coin, 0) or 0):
                        return True
                except (tk.TclError, ValueError):
                    pass

            snap_slots = snap.get("spell_slots", {}) or {}
            for lvl, vars_ in getattr(self, "slot_vars", {}).items():
                ex = snap_slots.get(lvl, {})
                snap_cur = int(ex.get("current", 0) or 0) if isinstance(ex, dict) else (int(ex[0] or 0) if isinstance(ex, list) and ex else 0)
                try:
                    if int(vars_["current"].get() or 0) != snap_cur:
                        return True
                except (tk.TclError, ValueError):
                    pass

            if not self.is_connected:
                for attr_key in ("journal_notes", "notes"):
                    if attr_key in getattr(self, "text_widgets", {}):
                        cur_txt = self.text_widgets[attr_key].get("1.0", tk.END).strip()
                        init_txt = str(self._initial_text_fields.get(attr_key, "") or "").strip()
                        if cur_txt != init_txt:
                            return True
        except Exception:
            return False
        return False

    def request_close(self):
        """Chiusura unificata con verifica modifiche non salvate (usata da Esc, C e Chiudi)."""
        if self._has_unsaved_changes():
            ans = messagebox.askyesnocancel(
                _t("sheet_unsaved_title"),
                _t("sheet_unsaved_prompt"),
                parent=self
            )
            if ans is None:
                return False
            if ans is True:
                self.save_character(close_after=True)
                return True
            self.cancel_sheet()
            return True
        self.close_sheet()
        return True

    def close_sheet(self):
        if self.on_close_callback:
            self.on_close_callback()
        else:
            self.destroy()

    def _safe_save_characters(self):
        if getattr(self, "_loading_data", False):
            return
        mgr = getattr(self, "manager", None)
        if mgr and hasattr(mgr, "save_characters"):
            mgr.save_characters()

    def _safe_update_character(self):
        if getattr(self, "_loading_data", False):
            return
        mgr = getattr(self, "manager", None)
        if mgr and hasattr(mgr, "update_character"):
            mgr.update_character(self.character)

    def _persist_and_sync_sheet(self, sync_network: bool = True):
        """Salva localmente in modo sicuro (anche con manager=None) e sincronizza la scheda."""
        if getattr(self, "_loading_data", False):
            return
        self._safe_update_character()
        self._safe_save_characters()
        if not sync_network:
            return
        if getattr(self, "on_save_callback", None):
            try:
                self.on_save_callback(self.character)
                return
            except Exception:
                pass
        if getattr(self, "is_connected", False) and getattr(self, "network", None) and hasattr(self.network, "send"):
            try:
                from common.protocol import make_update_full_sheet_request
                self.network.send(make_update_full_sheet_request(self.character.to_dict()))
            except Exception:
                pass

    def setup_ui(self):
        # Unica Barra Controlli Superiore per tutte le modalità (overlay, staccata, modale)
        overlay_header = tk.Frame(self, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=6)
        overlay_header.pack(fill=tk.X, padx=8, pady=(6, 2))
        overlay_header.columnconfigure(0, weight=1)
        self.action_bar = overlay_header
        self._action_header = overlay_header

        self.lbl_sheet_banner = tk.Label(
            overlay_header,
            text=f"📜 {_t('sheet_title')} • {self.character.name} (Livello {self.character.level} {self.character.char_class})",
            font=FONT_BOLD,
            bg=SURFACE_COLOR,
            fg=ACCENT_GOLD,
            anchor="w",
            justify=tk.LEFT,
        )
        self.lbl_sheet_banner.grid(row=0, column=0, sticky="w", padx=(0, 6))

        self._action_btns_frame = tk.Frame(overlay_header, bg=SURFACE_COLOR)
        self._action_btns_frame.grid(row=0, column=1, sticky="e")

        self.btn_close_overlay = ttk.Button(self._action_btns_frame, text=_t("sheet_btn_close_esc"), command=self.request_close, style="Danger.TButton")
        ToolTip(self.btn_close_overlay, "Chiudi la scheda (Esc)")

        self.btn_quick_save = ttk.Button(self._action_btns_frame, text=_t("sheet_btn_quick_save"), command=self.save_character, style="Gold.TButton")
        ToolTip(self.btn_quick_save, "Salva le modifiche e chiudi la vista (Ctrl+S)")

        self.btn_detach = None
        if self.on_detach_callback:
            self.btn_detach = ttk.Button(self._action_btns_frame, text=_t("sheet_btn_detach"), command=self.on_detach_callback, style="Tool.TButton")
            ToolTip(self.btn_detach, "Apri la scheda in una finestra separata indipendente")

        self.btn_dock = None
        if self.on_dock_callback:
            self.btn_dock = ttk.Button(self._action_btns_frame, text=_t("sheet_btn_dock"), command=self.on_dock_callback, style="Gold.TButton")
            ToolTip(self.btn_dock, "Riaggancia la scheda all'interno della finestra principale del VTT")

        self.btn_export = ttk.Button(self._action_btns_frame, text=_t("sheet_btn_export_dialog"), command=self.export_character_dialog, style="Info.TButton")
        ToolTip(self.btn_export, "Esporta il personaggio in PDF ufficiale o backup JSON")

        self._action_btns_order = [b for b in (self.btn_export, self.btn_dock, self.btn_detach, self.btn_quick_save, self.btn_close_overlay) if b is not None]
        for b in self._action_btns_order:
            b.pack(side=tk.LEFT, padx=(4, 0))

        main_frame = ttk.Frame(self, padding=6)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Intestazione (Dark Fantasy Card Responsiva - senza sovrapposizione Exp/LevelUp)
        header_frame = tk.Frame(main_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        header_frame.pack(fill=tk.X, pady=(0, 6))
        header_frame.columnconfigure(1, weight=1)
        header_frame.columnconfigure(2, weight=0)
        self._header_frame = header_frame

        # Riquadro Avatar / Token Personaggio
        avatar_frame = tk.Frame(header_frame, bg=SURFACE_COLOR)
        avatar_frame.grid(row=0, column=0, rowspan=2, padx=(0, 10), sticky="n")

        self.avatar_canvas = tk.Canvas(avatar_frame, width=64, height=64, bg="#181A20", highlightthickness=0, cursor="hand2")
        self.avatar_canvas.pack(pady=(0, 2))
        self.avatar_canvas.bind("<Button-1>", lambda e: self._on_avatar_clicked())
        self.avatar_canvas.bind("<Button-3>", self._on_avatar_right_click)
        ToolTip(self.avatar_canvas, "Clicca per caricare o modificare l'immagine del token sulla mappa")

        self.btn_edit_avatar = tk.Button(
            avatar_frame, text="📷 Token", font=("Segoe UI", 8),
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=SURFACE_COLOR,
            relief=tk.FLAT, bd=0, padx=4, pady=1, command=self._on_avatar_clicked
        )
        self.btn_edit_avatar.pack()

        hdr_left = tk.Frame(header_frame, bg=SURFACE_COLOR)
        hdr_left.grid(row=0, column=1, sticky="nsew", padx=(0, 6))
        hdr_left.columnconfigure(1, weight=1)
        hdr_left.columnconfigure(3, weight=1)
        self._hdr_left_fields = hdr_left

        tk.Label(hdr_left, text=_t("sheet_name"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).grid(row=0, column=0, sticky="e", padx=(0, 4))
        self.name_var = tk.StringVar()
        self.name_entry = ttk.Entry(hdr_left, textvariable=self.name_var, width=13)
        if self.is_connected:
            self.name_entry.configure(state="readonly")
        self.name_entry.grid(row=0, column=1, padx=3, pady=2, sticky="ew")

        tk.Label(hdr_left, text=_t("sheet_campaign"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=0, column=2, sticky="e", padx=(6, 4))
        self.campaign_var = tk.StringVar()
        ttk.Entry(hdr_left, textvariable=self.campaign_var, width=12).grid(row=0, column=3, padx=3, pady=2, sticky="ew")

        tk.Label(hdr_left, text=_t("sheet_class"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=1, column=0, sticky="e", padx=(0, 4))
        self.class_var = tk.StringVar()
        self.class_entry = ttk.Entry(hdr_left, textvariable=self.class_var, width=13, state="readonly")
        self.class_entry.grid(row=1, column=1, padx=3, pady=2, sticky="ew")

        tk.Label(hdr_left, text=_t("sheet_level"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=1, column=2, sticky="e", padx=(6, 4))
        self.level_var = tk.IntVar()
        self.level_var.trace_add("write", lambda *args: self.update_skill_modifiers() if hasattr(self, "update_skill_modifiers") else None)
        ttk.Entry(hdr_left, textvariable=self.level_var, width=4, state="readonly", justify="center").grid(row=1, column=3, padx=3, pady=2, sticky="w")

        tk.Label(hdr_left, text=_t("sheet_race"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=2, column=0, sticky="e", padx=(0, 4))
        self.race_var = tk.StringVar()
        self.race_entry = ttk.Entry(hdr_left, textvariable=self.race_var, width=13, state="readonly")
        self.race_entry.grid(row=2, column=1, padx=3, pady=2, sticky="ew")

        self.lbl_subclass_title = tk.Label(hdr_left, text=_t("sheet_header_subclass"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        self.lbl_subclass_title.grid(row=2, column=2, sticky="e", padx=(6, 4))
        self.subclass_var = tk.StringVar()
        self.subclass_combo = ttk.Combobox(hdr_left, textvariable=self.subclass_var, width=12, state="disabled")
        self.subclass_combo.grid(row=2, column=3, padx=3, pady=2, sticky="ew")
        ToolTip(self.subclass_combo, "Sottoclasse / Archetipo D&D 5e (gestita tramite Wizard e Avanzamento di Livello)")

        self.lbl_bg_title = tk.Label(hdr_left, text=_t("sheet_header_background"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        self.lbl_bg_title.grid(row=3, column=0, sticky="e", padx=(0, 4))
        self.background_var = tk.StringVar()
        ttk.Entry(hdr_left, textvariable=self.background_var, width=13).grid(row=3, column=1, padx=3, pady=2, sticky="ew")

        self.lbl_align_title = tk.Label(hdr_left, text=_t("sheet_header_alignment"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        self.lbl_align_title.grid(row=3, column=2, sticky="e", padx=(6, 4))
        self.alignment_var = tk.StringVar()
        ttk.Entry(hdr_left, textvariable=self.alignment_var, width=12).grid(row=3, column=3, padx=3, pady=2, sticky="ew")

        hdr_right = tk.Frame(header_frame, bg=SURFACE_COLOR)
        hdr_right.grid(row=0, column=2, sticky="ne")
        self._hdr_right_cluster = hdr_right

        exp_row = tk.Frame(hdr_right, bg=SURFACE_COLOR)
        exp_row.pack(fill=tk.X, pady=(1, 3))
        tk.Label(exp_row, text=_t("sheet_exp"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=(0, 4))
        self.exp_label = tk.Label(exp_row, text="0 / 300", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_COLOR)
        self.exp_label.pack(side=tk.LEFT, padx=(0, 4))
        self.exp_progress = ttk.Progressbar(exp_row, length=85, mode='determinate')
        self.exp_progress.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.levelup_btn = ttk.Button(hdr_right, text=_t("sheet_levelup_btn"), command=self.level_up, style="Gold.TButton")
        self.levelup_btn.pack(fill=tk.X, pady=2)

        self.btn_inspiration = tk.Button(
            hdr_right, text=_t("insp_none"), font=("Segoe UI", 9, "bold"),
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=SURFACE_COLOR,
            relief=tk.FLAT, bd=0, padx=8, pady=3, command=self.on_inspiration_clicked
        )
        self.btn_inspiration.pack(fill=tk.X, pady=(2, 0))

        # Barra Vitale Compatta (visibile nelle viste < 900px per mantenere sempre accessibili PF/CA/Init/Spd/HD e switch Stats<->Tab)
        self.vital_strip = tk.Frame(main_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=5)
        vs_top = tk.Frame(self.vital_strip, bg=SURFACE_COLOR_ALT)
        vs_top.pack(fill=tk.X)
        self.vs_hp_lbl = tk.Label(vs_top, text="❤️ 10/10", font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=ACCENT_GREEN)
        self.vs_hp_lbl.pack(side=tk.LEFT, padx=(0, 8))
        self.vs_temp_lbl = tk.Label(vs_top, text="", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg="#38BDF8")
        self.vs_temp_lbl.pack(side=tk.LEFT, padx=(0, 8))
        self.vs_ac_lbl = tk.Label(vs_top, text="🛡️ CA 10", font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD)
        self.vs_ac_lbl.pack(side=tk.LEFT, padx=(0, 8))
        self.vs_init_lbl = tk.Label(vs_top, text="⚡ +0", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)
        self.vs_init_lbl.pack(side=tk.LEFT, padx=(0, 8))
        self.vs_spd_lbl = tk.Label(vs_top, text="👟 30ft", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)
        self.vs_spd_lbl.pack(side=tk.LEFT, padx=(0, 8))
        self.vs_hd_lbl = tk.Label(vs_top, text="🎲 1/1 d8", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED)
        self.vs_hd_lbl.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_compact_view_toggle = ttk.Button(
            vs_top, text="📊 Stats & Combat", command=self._toggle_compact_view, style="Gold.TButton"
        )
        self.btn_compact_view_toggle.pack(side=tk.RIGHT)
        self.vs_status_lbl = tk.Label(self.vital_strip, text="", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, anchor="w", justify=tk.LEFT)

        # Corpo centrale
        body_frame = ttk.Frame(main_frame)
        body_frame.pack(fill=tk.BOTH, expand=True)
        self._body_frame = body_frame

        # Deck Sinistro Scrollabile (contiene stats_frame, saves_frame, skills_frame, combat_frame)
        self.left_deck_container = tk.Frame(body_frame, bg=BG_COLOR)
        self._left_scroll_canvas = tk.Canvas(self.left_deck_container, bg=BG_COLOR, highlightthickness=0)
        self._left_scrollbar = ttk.Scrollbar(self.left_deck_container, orient="vertical", command=self._left_scroll_canvas.yview)
        self._left_deck_inner = tk.Frame(self._left_scroll_canvas, bg=BG_COLOR)
        self._left_canvas_win_id = self._left_scroll_canvas.create_window((0, 0), window=self._left_deck_inner, anchor="nw")
        self._left_scroll_canvas.configure(yscrollcommand=self._left_scrollbar.set)
        self._left_scroll_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._left_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._scroll_canvases.append(self._left_scroll_canvas)

        def _sync_left_scrollregion(event=None):
            try:
                if self._left_scroll_canvas.winfo_exists():
                    self._left_scroll_canvas.configure(scrollregion=self._left_scroll_canvas.bbox("all"))
            except tk.TclError:
                pass

        self._left_deck_inner.bind("<Configure>", _sync_left_scrollregion)

        def _on_left_canvas_cfg(e):
            if getattr(self, "_layout_mode", None) in ("medium", "compact"):
                try:
                    self._left_scroll_canvas.itemconfig(self._left_canvas_win_id, width=max(240, e.width))
                except tk.TclError:
                    pass

        self._left_scroll_canvas.bind("<Configure>", _on_left_canvas_cfg)

        # Statistiche (5e Ability Boxes)
        stats_frame = tk.Frame(self._left_deck_inner, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=5, pady=5)
        self.stats_frame = stats_frame
        self._lbl_stats_hdr = tk.Label(stats_frame, text=_t("sheet_attributes"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self._lbl_stats_hdr.pack(pady=(1, 4))
        self._stat_boxes_container = tk.Frame(stats_frame, bg=SURFACE_COLOR)
        self._stat_boxes_container.pack(fill=tk.BOTH, expand=True)

        self.attr_vars = {}
        self.attr_mod_labels = {}
        self.attr_name_labels = {}
        self._stat_boxes = []
        for attr in ["FOR", "DES", "COS", "INT", "SAG", "CAR"]:
            box = tk.Frame(self._stat_boxes_container, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
            self._stat_boxes.append(box)

            attr_text = translate_ability(attr)
            _lbl = tk.Label(box, text=attr_text, font=("Segoe UI", 9, "bold"), bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD)
            _lbl.pack()
            self.attr_name_labels[attr] = _lbl

            var = tk.IntVar(value=10)
            self.attr_vars[attr] = var

            mod_lbl = tk.Label(box, text="+0", font=("Georgia", 12, "bold"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)
            mod_lbl.pack(pady=1)
            self.attr_mod_labels[attr] = mod_lbl

            bottom_row = tk.Frame(box, bg=SURFACE_COLOR_ALT)
            bottom_row.pack(pady=(1, 1))

            entry = ttk.Entry(bottom_row, textvariable=var, width=3, justify="center", state="readonly")
            ToolTip(entry, _t("msg_attr_locked_online"))
            entry.pack(side=tk.LEFT, padx=1)

            btn = ttk.Button(bottom_row, text="🎲", width=2, command=lambda a=attr, v=var: self.roll_stat(a, v.get()))
            btn.pack(side=tk.LEFT, padx=1)

            def make_mod_updater(a=attr, v=var, lbl=mod_lbl):
                def _update(*args):
                    try:
                        val = int(v.get())
                        mod = (val - 10) // 2
                        lbl.config(text=f"+{mod}" if mod >= 0 else str(mod))
                    except (ValueError, tk.TclError):
                        lbl.config(text="+0")
                    if hasattr(self, "update_skill_modifiers"):
                        self.update_skill_modifiers()
                    if hasattr(self, "update_save_modifiers"):
                        self.update_save_modifiers()
                return _update
            var.trace_add("write", make_mod_updater())

        # Tiri Salvezza (Saving Throws)
        saves_frame = tk.Frame(self._left_deck_inner, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=5)
        self.saves_frame = saves_frame
        self.lbl_saves_header = tk.Label(saves_frame, text=_t("sheet_saves_header"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_saves_header.pack(pady=(1, 4))

        self.save_prof_vars = {}
        self.save_mod_labels = {}
        self.save_name_labels = {}
        for attr in ["FOR", "DES", "COS", "INT", "SAG", "CAR"]:
            row = tk.Frame(saves_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=2)
            row.pack(fill=tk.X, pady=1)

            chk_var = tk.IntVar(value=0)
            self.save_prof_vars[attr] = chk_var

            cb = tk.Checkbutton(
                row, variable=chk_var, bg=SURFACE_COLOR_ALT, selectcolor=SURFACE_COLOR,
                activebackground=SURFACE_COLOR_ALT, state=tk.DISABLED,
                command=self._on_save_prof_changed
            )
            cb.pack(side=tk.LEFT)

            _s_lbl = tk.Label(row, text=translate_ability(attr), width=4, font=("Segoe UI", 9, "bold"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)
            _s_lbl.pack(side=tk.LEFT, padx=2)
            self.save_name_labels[attr] = _s_lbl

            mod_lbl = tk.Label(row, text="+0", width=4, font=("Georgia", 10, "bold"), bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD)
            mod_lbl.pack(side=tk.LEFT, padx=2)
            self.save_mod_labels[attr] = mod_lbl

            btn = ttk.Button(row, text="🎲", width=2, command=lambda a=attr: self.roll_save(a))
            btn.pack(side=tk.RIGHT, padx=2)

        # Abilità
        skills_frame = tk.Frame(self._left_deck_inner, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=5)
        self.skills_frame = skills_frame
        tk.Label(skills_frame, text=_t("sheet_skills"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(pady=(1, 4))

        self.skill_vars = {}
        self.skill_mod_labels = {}
        self.skill_map = {
            "Acrobazia": "DES", "Addestrare Animali": "SAG", "Arcano": "INT", "Atletica": "FOR",
            "Furtività": "DES", "Indagare": "INT", "Inganno": "CAR", "Intimidire": "CAR",
            "Intrattenere": "CAR", "Intuizione": "SAG", "Medicina": "SAG", "Natura": "INT",
            "Percezione": "SAG", "Persuasione": "CAR", "Prestidigitazione": "DES",
            "Religione": "INT", "Sopravvivenza": "SAG", "Storia": "INT"
        }

        skills_canvas = tk.Canvas(skills_frame, width=225, bg=SURFACE_COLOR, highlightthickness=0)
        self.skills_canvas = skills_canvas
        skills_scrollbar = ttk.Scrollbar(skills_frame, orient="vertical", command=skills_canvas.yview)
        skills_inner_frame = tk.Frame(skills_canvas, bg=SURFACE_COLOR)

        skills_inner_frame.bind(
            "<Configure>",
            lambda e: skills_canvas.configure(scrollregion=skills_canvas.bbox("all"))
        )

        self._skills_canvas_win_id = skills_canvas.create_window((0, 0), window=skills_inner_frame, anchor="nw")
        skills_canvas.bind(
            "<Configure>",
            lambda e: skills_canvas.itemconfig(self._skills_canvas_win_id, width=max(195, e.width))
        )
        skills_canvas.configure(yscrollcommand=skills_scrollbar.set)

        skills_canvas.pack(side="left", fill="both", expand=True)
        skills_scrollbar.pack(side="right", fill="y")
        self._scroll_canvases.insert(0, skills_canvas)

        # Intestazione colonne
        hdr_prof = tk.Label(skills_inner_frame, text=_t("col_skill_prof"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        hdr_prof.grid(row=0, column=0, padx=2, pady=(0, 3), sticky="w")
        ToolTip(hdr_prof, _t("tooltip_skill_prof"))

        hdr_name = tk.Label(skills_inner_frame, text=_t("col_skill_name"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        hdr_name.grid(row=0, column=1, padx=3, pady=(0, 3), sticky="w")
        skills_inner_frame.columnconfigure(1, weight=1)

        hdr_bonus = tk.Label(skills_inner_frame, text=_t("col_skill_bonus"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        hdr_bonus.grid(row=0, column=2, padx=3, pady=(0, 3), sticky="e")
        ToolTip(hdr_bonus, _t("tooltip_skill_bonus"))

        hdr_roll = tk.Label(skills_inner_frame, text=_t("col_skill_roll"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        hdr_roll.grid(row=0, column=3, padx=2, pady=(0, 3))

        for i, (skill, stat) in enumerate(self.skill_map.items(), start=1):
            var = tk.IntVar(value=0)
            self.skill_vars[skill] = var
            var.trace_add("write", lambda *args: self.update_skill_modifiers() if hasattr(self, "update_skill_modifiers") else None)

            combo = ttk.Combobox(skills_inner_frame, textvariable=var, values=[0, 1, 2], width=2, state="disabled")
            combo.grid(row=i, column=0, padx=2, pady=1, sticky="w")
            ToolTip(combo, _t("tooltip_skill_combo"))

            if not hasattr(self, "skill_name_labels"):
                self.skill_name_labels = {}
            skill_text = translate_skill(skill)
            stat_text = translate_ability(stat)
            name_lbl = tk.Label(skills_inner_frame, text=f"{skill_text} ({stat_text})", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_COLOR, anchor="w")
            name_lbl.grid(row=i, column=1, sticky="ew", padx=3, pady=1)
            self.skill_name_labels[skill] = name_lbl

            mod_lbl = tk.Label(skills_inner_frame, text="+0", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR, width=4, anchor="e")
            mod_lbl.grid(row=i, column=2, padx=3, pady=1, sticky="e")
            self.skill_mod_labels[skill] = mod_lbl
            ToolTip(mod_lbl, _t("tooltip_skill_bonus"))

            roll_btn = ttk.Button(skills_inner_frame, text="🎲", width=2, command=lambda s=skill, st=stat: self.roll_skill(s, st))
            roll_btn.grid(row=i, column=3, padx=2, pady=1)

        # Combattimento & Parametri Vitali
        combat_frame = tk.Frame(self._left_deck_inner, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=7, pady=6)
        self.combat_frame = combat_frame
        tk.Label(combat_frame, text=_t("sheet_tab_actions"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", pady=(0, 4))

        # Core 3 badges (CA, Iniziativa, Velocità)
        core_badges = tk.Frame(combat_frame, bg=SURFACE_COLOR)
        core_badges.pack(fill=tk.X, pady=(0, 5))

        # CA
        ca_box = tk.Frame(core_badges, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
        ca_box.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        tk.Label(ca_box, text=f"🛡️ {_t('sheet_armor_class')}", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack()
        self.ac_var = tk.IntVar(value=10)
        self.ac_entry = ttk.Entry(ca_box, textvariable=self.ac_var, width=3, justify="center", state="readonly")
        self.ac_entry.pack(pady=1)

        # Iniziativa
        init_box = tk.Frame(core_badges, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
        init_box.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Label(init_box, text=f"⚡ {_t('sheet_initiative_short')}", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack()
        self.init_var = tk.IntVar(value=0)
        init_sub = tk.Frame(init_box, bg=SURFACE_COLOR_ALT)
        init_sub.pack(pady=1)
        self.init_entry = ttk.Entry(init_sub, textvariable=self.init_var, width=3, justify="center", state="readonly")
        self.init_entry.pack(side=tk.LEFT)
        ttk.Button(init_sub, text="🎲", width=2, command=self.roll_initiative).pack(side=tk.LEFT, padx=(2, 0))

        # Velocità
        speed_box = tk.Frame(core_badges, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
        speed_box.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))
        tk.Label(speed_box, text=f"👟 {_t('sheet_speed_short')}", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack()
        speed_input_row = tk.Frame(speed_box, bg=SURFACE_COLOR_ALT)
        speed_input_row.pack(pady=1)
        self.speed_var = tk.StringVar(value="30")
        self.speed_entry = ttk.Entry(speed_input_row, textvariable=self.speed_var, width=4, justify="center", state="readonly")
        self.speed_entry.pack(side=tk.LEFT, padx=(0, 2))
        self.speed_unit_var = tk.StringVar(value=get_distance_unit())
        self._last_speed_unit = self.speed_unit_var.get()
        self.speed_unit_combo = ttk.Combobox(speed_input_row, textvariable=self.speed_unit_var, values=["ft", "m"], width=3, state="readonly")
        self.speed_unit_combo.pack(side=tk.LEFT)
        self.speed_unit_combo.bind("<<ComboboxSelected>>", self._on_speed_unit_changed)
        ToolTip(self.speed_unit_combo, "Scegli unità di misura: Piedi (ft) o Metri (m)")

        # Vantaggio / Svantaggio selector
        adv_row = tk.Frame(combat_frame, bg=SURFACE_COLOR)
        adv_row.pack(fill=tk.X, pady=(0, 5))
        tk.Label(adv_row, text=_t("sheet_dice_roll"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=(0, 4))
        self.adv_dis_var = tk.StringVar(value=_t("adv_normal"))
        self.adv_dis_combo = ttk.Combobox(adv_row, textvariable=self.adv_dis_var, values=[_t("adv_normal"), _t("adv_advantage"), _t("adv_disadvantage")], state="readonly", width=11)
        self.adv_dis_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # HP Section + Temp HP + Hit Dice
        hp_card = tk.Frame(combat_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=7, pady=5)
        hp_card.pack(fill=tk.X, pady=(0, 5))

        hp_inputs = tk.Frame(hp_card, bg=SURFACE_COLOR_ALT)
        hp_inputs.pack(fill=tk.X, pady=(0, 3))
        tk.Label(hp_inputs, text="HP:", font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        self.hp_cur_var = tk.IntVar()
        self.hp_cur_entry = ttk.Entry(hp_inputs, textvariable=self.hp_cur_var, width=4, justify="center", state="readonly")
        ToolTip(self.hp_cur_entry, lambda: _t("msg_hp_cur_locked_online"))
        self.hp_cur_entry.pack(side=tk.LEFT)
        tk.Label(hp_inputs, text="/", font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=3)
        self.hp_max_var = tk.IntVar()
        self.hp_max_entry = ttk.Entry(hp_inputs, textvariable=self.hp_max_var, width=4, justify="center", state="readonly")
        ToolTip(self.hp_max_entry, lambda: _t("msg_hp_max_locked_online"))
        self.hp_max_entry.pack(side=tk.LEFT)

        self.temp_hp_var = tk.IntVar(value=0)
        self.lbl_temp_hp_badge = tk.Label(hp_inputs, text="", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg="#38BDF8")
        self.lbl_temp_hp_badge.pack(side=tk.RIGHT)

        # Health bar fill
        self.sheet_hp_bg = tk.Frame(hp_card, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, height=10)
        self.sheet_hp_bg.pack(fill=tk.X, pady=(2, 2))
        self.sheet_hp_fill = tk.Frame(self.sheet_hp_bg, bg=ACCENT_GREEN, height=8)
        self.sheet_hp_fill.place(x=0, y=0, width=0, relwidth=0.0, relheight=1.0)

        def update_sheet_hp_bar(*args):
            try:
                cur = int(self.hp_cur_var.get())
                mx = max(1, int(self.hp_max_var.get()))
                ratio = max(0.0, min(1.0, cur / mx))
                color = ACCENT_GREEN if ratio > 0.5 else ("#F59E0B" if ratio > 0.25 else ACCENT_RED)
                self.sheet_hp_fill.config(bg=color)
                self.sheet_hp_fill.place(x=0, y=0, width=0, relwidth=ratio, relheight=1.0)
            except (ValueError, tk.TclError):
                pass
            if hasattr(self, "_update_vitals_display"):
                self._update_vitals_display()

        self.hp_cur_var.trace_add("write", update_sheet_hp_bar)
        self.hp_max_var.trace_add("write", update_sheet_hp_bar)

        # Hit Dice, Exhaustion & Conditions Vitals Row
        vitals_sub = tk.Frame(hp_card, bg=SURFACE_COLOR_ALT)
        vitals_sub.pack(fill=tk.X, pady=(2, 0))
        self.hit_dice_var = tk.StringVar(value="🎲 1/1 (d8)")
        self.lbl_hit_dice = tk.Label(vitals_sub, textvariable=self.hit_dice_var, font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, anchor="w")
        self.lbl_hit_dice.pack(side=tk.LEFT)

        self.exhaustion_var = tk.StringVar(value="")
        self.lbl_exhaustion = tk.Label(vitals_sub, textvariable=self.exhaustion_var, font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg="#F59E0B", anchor="e")
        self.lbl_exhaustion.pack(side=tk.RIGHT)

        self.conditions_var = tk.StringVar(value="")
        self.lbl_conditions = tk.Label(
            combat_frame, textvariable=self.conditions_var, font=FONT_SMALL,
            bg=SURFACE_COLOR, fg=TEXT_MUTED, anchor="w", justify=tk.LEFT, wraplength=205
        )
        self.lbl_conditions.pack(fill=tk.X, pady=(0, 4))

        # Rest buttons
        btn_frame_rest = tk.Frame(combat_frame, bg=SURFACE_COLOR)
        btn_frame_rest.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(btn_frame_rest, text=_t("sheet_short_rest"), command=self.short_rest).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(btn_frame_rest, text=_t("sheet_long_rest"), command=self.long_rest, style="Primary.TButton").pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        # Death Saves
        self.death_saves_frame = tk.Frame(combat_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=5)
        self.death_saves_frame.pack(fill=tk.X, pady=(0, 5))

        tk.Label(self.death_saves_frame, text=_t("sheet_death_saves"), font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack(anchor="w")

        self.ds_succ_vars = [tk.BooleanVar() for _ in range(3)]
        self.ds_fail_vars = [tk.BooleanVar() for _ in range(3)]

        ds_subframe = tk.Frame(self.death_saves_frame, bg=SURFACE_COLOR_ALT)
        ds_subframe.pack(pady=3)

        tk.Label(ds_subframe, text=f"{_t('sheet_successes')[:4]}:", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GREEN).grid(row=0, column=0, sticky="e", padx=(0, 2))
        for i in range(3):
            cb = ttk.Checkbutton(ds_subframe, variable=self.ds_succ_vars[i], state=tk.DISABLED)
            cb.grid(row=0, column=i+1, padx=1)

        tk.Label(ds_subframe, text=f" {_t('sheet_failures')[:4]}:", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_RED).grid(row=0, column=4, sticky="e", padx=(4, 2))
        for i in range(3):
            cb = ttk.Checkbutton(ds_subframe, variable=self.ds_fail_vars[i], state=tk.DISABLED)
            cb.grid(row=0, column=i+5, padx=1)

        self.ds_roll_btn = ttk.Button(self.death_saves_frame, text=f"🎲 {_t('sheet_death_saves')}", command=self.roll_death_save, style="Gold.TButton")
        self.ds_roll_btn.pack(fill=tk.X, pady=(3, 0))
        self.hp_cur_var.trace_add("write", lambda *args: self.update_death_saves_ui())

        death_label_container = tk.Frame(combat_frame, bg=SURFACE_COLOR)
        death_label_container.pack(fill=tk.X, pady=3)
        self.death_label = tk.Label(death_label_container, text=_t("sheet_you_are_dead"), fg=ACCENT_RED, bg=SURFACE_COLOR, font=("Georgia", 15, "bold"))
        self.death_label.grid(row=0, column=0, padx=8, pady=4)
        self.death_label.grid_remove()

        # Tab Notebook (Destra per note/inventario/incantesimi)
        tabs_frame = ttk.Frame(body_frame)
        self.tabs_frame = tabs_frame

        self.notebook = ttk.Notebook(tabs_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.text_widgets = {}
        tabs_def = [
            (_t("sheet_tab_weapons"), "weapons"),
            (_t("sheet_tab_inventory"), "inventory_grid"),
            (_t("sheet_tab_features"), "features"),
            (_t("sheet_tab_spellbook"), "spellbook"),
            (_t("sheet_tab_journal"), "journal_notes"),
            (_t("sheet_tab_quick_notes"), "notes")
        ]
        for tab_name, attr in tabs_def:
            frame = ttk.Frame(self.notebook)
            self.notebook.add(frame, text=tab_name)

            if attr == "weapons":
                self.create_weapons_tab(frame)
            elif attr == "inventory_grid":
                self.create_inventory_tab(frame)
            elif attr == "features":
                self.create_features_tab(frame)
            elif attr == "spellbook":
                self.build_spells_tab(frame)
            elif attr == "journal_notes":
                self.create_journal_tab(frame)
            elif attr == "notes":
                self.create_notes_tab(frame)
            else:
                txt = tk.Text(frame, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=self.default_font, wrap=tk.WORD, width=24, height=6)
                txt.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
                self.text_widgets[attr] = txt

        if "FOR" in self.attr_vars:
            self.attr_vars["FOR"].trace_add("write", lambda *args: self.calculate_total_weight())

        self.bind("<Control-s>", self.save_character)
        self.bind("<Control-S>", self.save_character)
        try:
            top_win = self.winfo_toplevel()
            def _on_ctrl_s(event=None):
                if self.winfo_exists() and self.winfo_viewable():
                    self.save_character()
            top_win.bind("<Control-s>", _on_ctrl_s, add="+")
            top_win.bind("<Control-S>", _on_ctrl_s, add="+")
        except Exception:
            pass

        self._bind_wheel_router()
        self.bind("<Configure>", self._on_sheet_configure)
        self._apply_responsive_layout(force=True)
        safe_after(self, 25, lambda: self._apply_responsive_layout(force=True))

    def _bind_wheel_router(self):
        """Instrada la rotellina del mouse al Canvas scrollabile sotto il puntatore senza bind_all/unbind_all globali."""
        try:
            top_win = self.winfo_toplevel()
        except Exception:
            return
        if not top_win:
            return

        def _on_wheel(event):
            try:
                if not self.winfo_exists() or not self.winfo_viewable():
                    return
                ptr = self.winfo_containing(event.x_root, event.y_root)
                if not ptr:
                    return
                # Verifica che il puntatore appartenga a questa scheda
                cur = ptr
                in_self = False
                while cur is not None:
                    if cur is self:
                        in_self = True
                        break
                    cur = cur.master
                if not in_self:
                    return

                delta = getattr(event, "delta", 0)
                if delta:
                    steps = -1 if delta > 0 else 1
                elif getattr(event, "num", None) == 4:
                    steps = -1
                elif getattr(event, "num", None) == 5:
                    steps = 1
                else:
                    return

                for cnv in getattr(self, "_scroll_canvases", []):
                    try:
                        if not cnv or not cnv.winfo_exists() or not cnv.winfo_ismapped():
                            continue
                        w_check = ptr
                        is_descendant = False
                        parent_container = cnv.master
                        while w_check is not None:
                            if w_check is cnv or w_check is parent_container:
                                is_descendant = True
                                break
                            if w_check is self:
                                break
                            w_check = w_check.master
                        if is_descendant:
                            first, last = cnv.yview()
                            if (steps < 0 and first > 0.0) or (steps > 0 and last < 1.0):
                                cnv.yview_scroll(steps, "units")
                                return "break"
                    except tk.TclError:
                        continue
            except Exception:
                return

        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                fid = top_win.bind(seq, _on_wheel, add="+")
                self._wheel_bindings.append((top_win, seq, fid))
            except Exception:
                pass

    def _update_compact_toggle_text(self):
        if not hasattr(self, "btn_compact_view_toggle"):
            return
        is_en = get_language() != "it"
        if getattr(self, "_compact_view_mode", "tabs") == "tabs":
            txt = "📊 Stats & Combat" if is_en else "📊 Attributi & Combat"
        else:
            txt = "📑 Sheet Tabs" if is_en else "📑 Tab Scheda"
        try:
            self.btn_compact_view_toggle.config(text=txt)
        except Exception:
            pass

    def _toggle_compact_view(self):
        self._compact_view_mode = "stats" if self._compact_view_mode == "tabs" else "tabs"
        self._update_compact_toggle_text()
        self._apply_responsive_layout(force=True)

    def _on_sheet_configure(self, event=None):
        if event is not None and event.widget is not self:
            return
        try:
            w = int(event.width) if event else int(self.winfo_width())
        except Exception:
            return
        if w <= 1:
            return
        if not self._layout_mode or abs(w - self._last_reflow_w) >= 8:
            if getattr(self, "_reflow_after_id", None):
                try:
                    self.after_cancel(self._reflow_after_id)
                except Exception:
                    pass
            self._reflow_after_id = safe_after(self, 25, self._apply_responsive_layout)

    def _apply_responsive_layout(self, force=False):
        self._reflow_after_id = None
        try:
            if not self.winfo_exists():
                return
            w = self.winfo_width()
            if w <= 1:
                w = max(getattr(self.master, "winfo_width", lambda: 0)() or 0, 1180)
        except Exception:
            return

        if not force and abs(w - self._last_reflow_w) < 6 and self._layout_mode is not None:
            return
        self._last_reflow_w = w

        # 1. Reflow top action bar
        try:
            wrap_len = max(240, w - 36)
            if w < 760:
                self.lbl_sheet_banner.configure(wraplength=wrap_len)
                self.lbl_sheet_banner.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
                self._action_btns_frame.grid(row=1, column=0, columnspan=2, sticky="w")
                if w < 540:
                    for b in self._action_btns_order:
                        b.pack_forget()
                    for idx_b, b in enumerate(self._action_btns_order):
                        b.grid(row=idx_b // 3, column=idx_b % 3, sticky="ew", padx=(0, 4), pady=1)
                else:
                    for b in self._action_btns_order:
                        b.grid_forget()
                    for b in self._action_btns_order:
                        b.pack(side=tk.LEFT, padx=(0, 4))
            else:
                self.lbl_sheet_banner.configure(wraplength=max(260, w - 420))
                self.lbl_sheet_banner.grid(row=0, column=0, columnspan=1, sticky="w", pady=0)
                self._action_btns_frame.grid(row=0, column=1, columnspan=1, sticky="e")
                for b in self._action_btns_order:
                    b.grid_forget()
                for b in self._action_btns_order:
                    b.pack(side=tk.LEFT, padx=(4, 0))
        except Exception:
            pass

        # 2. Reflow header cluster
        try:
            if w < 860:
                self._hdr_right_cluster.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
            else:
                self._hdr_right_cluster.grid(row=0, column=2, columnspan=1, sticky="ne", pady=0)
        except Exception:
            pass

        # 3. Determine breakpoint with hysteresis
        cur = self._layout_mode
        if cur is None or force:
            if w >= 1280:
                mode = "wide4"
            elif w >= 1100:
                mode = "wide3"
            elif w >= 900:
                mode = "medium"
            else:
                mode = "compact"
        else:
            if cur == "wide4":
                mode = "wide4" if w >= 1260 else ("wide3" if w >= 1100 else ("medium" if w >= 900 else "compact"))
            elif cur == "wide3":
                mode = "wide4" if w >= 1300 else ("wide3" if w >= 1080 else ("medium" if w >= 900 else "compact"))
            elif cur == "medium":
                mode = "wide4" if w >= 1300 else ("wide3" if w >= 1120 else ("medium" if w >= 880 else "compact"))
            else:
                mode = "wide4" if w >= 1300 else ("wide3" if w >= 1120 else ("medium" if w >= 920 else "compact"))

        if not force and mode == cur and mode != "compact":
            return
        self._layout_mode = mode

        # Reset deck geometries safely
        for pnl in (self.stats_frame, self.saves_frame, self.skills_frame, self.combat_frame):
            pnl.grid_forget()
            pnl.pack_forget()
        for box in self._stat_boxes:
            box.grid_forget()
            box.pack_forget()
        self.left_deck_container.pack_forget()
        self.tabs_frame.pack_forget()

        if mode == "wide4":
            self.vital_strip.pack_forget()
            self._left_deck_inner.columnconfigure(0, weight=0)
            self._left_deck_inner.columnconfigure(1, weight=0)
            self._left_deck_inner.columnconfigure(2, weight=0)
            self._left_deck_inner.columnconfigure(3, weight=0)
            for c_i in range(3):
                self._stat_boxes_container.columnconfigure(c_i, weight=0)
            for box in self._stat_boxes:
                box.pack(fill=tk.X, pady=2)
            self.skills_canvas.configure(width=215)
            self.stats_frame.grid(row=0, column=0, sticky="ns", padx=(0, 6))
            self.saves_frame.grid(row=0, column=1, sticky="ns", padx=(0, 6))
            self.skills_frame.grid(row=0, column=2, sticky="ns", padx=(0, 6))
            self.combat_frame.grid(row=0, column=3, sticky="ns", padx=(0, 4))
            self._left_deck_inner.update_idletasks()
            deck_w = min(max(520, self._left_deck_inner.winfo_reqwidth()), max(520, int(w * 0.56)))
            self._left_scroll_canvas.configure(width=deck_w)
            self._left_scroll_canvas.itemconfig(self._left_canvas_win_id, width=deck_w)
            self.left_deck_container.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
            self.tabs_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        elif mode == "wide3":
            self.vital_strip.pack_forget()
            self._left_deck_inner.columnconfigure(0, weight=0)
            self._left_deck_inner.columnconfigure(1, weight=0)
            self._left_deck_inner.columnconfigure(2, weight=0)
            self._left_deck_inner.columnconfigure(3, weight=0)
            for c_i in range(2):
                self._stat_boxes_container.columnconfigure(c_i, weight=1)
            self._stat_boxes_container.columnconfigure(2, weight=0)
            for idx_b, box in enumerate(self._stat_boxes):
                box.grid(row=idx_b // 2, column=idx_b % 2, sticky="ew", padx=2, pady=2)
            self.skills_canvas.configure(width=205)
            self.stats_frame.grid(row=0, column=0, sticky="new", padx=(0, 6), pady=(0, 6))
            self.saves_frame.grid(row=1, column=0, sticky="new", padx=(0, 6))
            self.skills_frame.grid(row=0, column=1, rowspan=2, sticky="ns", padx=(0, 6))
            self.combat_frame.grid(row=0, column=2, rowspan=2, sticky="ns", padx=(0, 4))
            self._left_deck_inner.update_idletasks()
            deck_w = min(max(480, self._left_deck_inner.winfo_reqwidth()), max(480, int(w * 0.54)))
            self._left_scroll_canvas.configure(width=deck_w)
            self._left_scroll_canvas.itemconfig(self._left_canvas_win_id, width=deck_w)
            self.left_deck_container.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
            self.tabs_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        elif mode == "medium":
            self.vital_strip.pack_forget()
            self._left_deck_inner.columnconfigure(0, weight=1)
            for c_i in (1, 2, 3):
                self._left_deck_inner.columnconfigure(c_i, weight=0)
            for c_i in range(3):
                self._stat_boxes_container.columnconfigure(c_i, weight=1)
            for idx_b, box in enumerate(self._stat_boxes):
                box.grid(row=idx_b // 3, column=idx_b % 3, sticky="ew", padx=2, pady=2)
            self.skills_canvas.configure(width=240, height=230)
            self.combat_frame.grid(row=0, column=0, sticky="ew", padx=2, pady=(0, 6))
            self.stats_frame.grid(row=1, column=0, sticky="ew", padx=2, pady=(0, 6))
            self.saves_frame.grid(row=2, column=0, sticky="ew", padx=2, pady=(0, 6))
            self.skills_frame.grid(row=3, column=0, sticky="ew", padx=2, pady=(0, 4))
            deck_w = max(310, min(365, int(w * 0.37)))
            self._left_scroll_canvas.configure(width=deck_w)
            self._left_scroll_canvas.itemconfig(self._left_canvas_win_id, width=deck_w)
            self.left_deck_container.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
            self.tabs_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        else:
            # Compact (< 900px): sticky vital strip + toggle between full-width Tabs and full-width Stats/Combat
            if not self.vital_strip.winfo_manager():
                self.vital_strip.pack(fill=tk.X, before=self._body_frame, pady=(0, 6))
            self._update_compact_toggle_text()
            if self._compact_view_mode == "tabs":
                self.tabs_frame.pack(fill=tk.BOTH, expand=True)
            else:
                self._left_deck_inner.columnconfigure(0, weight=1)
                for c_i in (1, 2, 3):
                    self._left_deck_inner.columnconfigure(c_i, weight=0)
                for c_i in range(3):
                    self._stat_boxes_container.columnconfigure(c_i, weight=1)
                for idx_b, box in enumerate(self._stat_boxes):
                    box.grid(row=idx_b // 3, column=idx_b % 3, sticky="ew", padx=2, pady=2)
                self.skills_canvas.configure(width=max(220, w - 80), height=250)
                self.combat_frame.grid(row=0, column=0, sticky="ew", padx=2, pady=(0, 6))
                self.stats_frame.grid(row=1, column=0, sticky="ew", padx=2, pady=(0, 6))
                self.saves_frame.grid(row=2, column=0, sticky="ew", padx=2, pady=(0, 6))
                self.skills_frame.grid(row=3, column=0, sticky="ew", padx=2, pady=(0, 4))
                inner_w = max(300, w - 46)
                self._left_scroll_canvas.configure(width=inner_w)
                self._left_scroll_canvas.itemconfig(self._left_canvas_win_id, width=inner_w)
                self.left_deck_container.pack(fill=tk.BOTH, expand=True)

        try:
            self._left_deck_inner.update_idletasks()
            self._left_scroll_canvas.configure(scrollregion=self._left_scroll_canvas.bbox("all"))
        except tk.TclError:
            pass

    def _update_vitals_display(self):
        """Aggiorna PF Temp, Dadi Vita, Indebolimento, Condizioni e la Vital Strip compatta."""
        char = getattr(self, "character", None)
        if not char:
            return
        try:
            hp_cur = int(self.hp_cur_var.get()) if hasattr(self, "hp_cur_var") else int(getattr(char, "hp_current", 0) or 0)
        except (ValueError, tk.TclError):
            hp_cur = int(getattr(char, "hp_current", 0) or 0)
        try:
            hp_max = int(self.hp_max_var.get()) if hasattr(self, "hp_max_var") else int(getattr(char, "hp_max", 10) or 10)
        except (ValueError, tk.TclError):
            hp_max = int(getattr(char, "hp_max", 10) or 10)
        temp_hp = int(getattr(char, "temp_hp", 0) or 0)
        if hasattr(self, "temp_hp_var"):
            self.temp_hp_var.set(temp_hp)
        if hasattr(self, "lbl_temp_hp_badge"):
            self.lbl_temp_hp_badge.config(
                text=f"🛡️ +{temp_hp} {_t('sheet_temp_hp')}" if temp_hp > 0 else ""
            )

        from common.character_schema import format_hit_dice_summary
        if hasattr(self, "hit_dice_var"):
            self.hit_dice_var.set(f"🎲 HD: {format_hit_dice_summary(char)}")

        exh = int(getattr(char, "exhaustion_level", 0) or 0)
        if hasattr(self, "exhaustion_var"):
            self.exhaustion_var.set(f"⚠️ {_t('exhaustion_prefix')} Lv.{exh}" if exh > 0 else "")
        if hasattr(self, "lbl_exhaustion"):
            self.lbl_exhaustion.config(fg=ACCENT_RED if exh >= 3 else "#F59E0B")

        conds = [str(c) for c in (getattr(char, "conditions", []) or []) if c]
        if hasattr(self, "conditions_var"):
            if conds:
                self.conditions_var.set(f"🎭 {', '.join(conds)}")
            else:
                self.conditions_var.set("")

        # Aggiorna la Vital Strip compatta (< 900px)
        try:
            ac_v = int(self.ac_var.get()) if hasattr(self, "ac_var") else int(getattr(char, "ac", 10) or 10)
        except (ValueError, tk.TclError):
            ac_v = int(getattr(char, "ac", 10) or 10)
        try:
            init_v = int(self.init_var.get()) if hasattr(self, "init_var") else int(getattr(char, "get_initiative_bonus", lambda: 0)())
        except (ValueError, tk.TclError):
            init_v = 0
        init_s = f"+{init_v}" if init_v >= 0 else str(init_v)
        spd_v = str(self.speed_var.get()) if hasattr(self, "speed_var") else str(getattr(char, "speed", 30))
        spd_u = str(self.speed_unit_var.get()) if hasattr(self, "speed_unit_var") else str(getattr(char, "speed_unit", "ft"))

        if hasattr(self, "vs_hp_lbl"):
            ratio = hp_cur / max(1, hp_max)
            hp_fg = ACCENT_GREEN if ratio > 0.5 else ("#F59E0B" if ratio > 0.25 else ACCENT_RED)
            self.vs_hp_lbl.config(text=f"❤️ {hp_cur}/{hp_max}", fg=hp_fg)
        if hasattr(self, "vs_temp_lbl"):
            self.vs_temp_lbl.config(text=f"(+{temp_hp} Temp)" if temp_hp > 0 else "")
        if hasattr(self, "vs_ac_lbl"):
            self.vs_ac_lbl.config(text=f"🛡️ AC {ac_v}")
        if hasattr(self, "vs_init_lbl"):
            self.vs_init_lbl.config(text=f"⚡ {init_s}")
        if hasattr(self, "vs_spd_lbl"):
            self.vs_spd_lbl.config(text=f"👟 {spd_v}{spd_u}")
        if hasattr(self, "vs_hd_lbl"):
            self.vs_hd_lbl.config(text=f"🎲 {format_hit_dice_summary(char)}")
        if hasattr(self, "vs_status_lbl"):
            parts = []
            if exh > 0:
                parts.append(f"⚠️ {_t('exhaustion_prefix')} Lv.{exh}")
            if conds:
                parts.append(f"🎭 {', '.join(conds)}")
            if parts:
                self.vs_status_lbl.config(text="  •  ".join(parts))
                if not self.vs_status_lbl.winfo_manager():
                    self.vs_status_lbl.pack(fill=tk.X, pady=(2, 0))
            else:
                self.vs_status_lbl.pack_forget()

    def create_features_tab(self, parent_frame):
        # 1. Box Risorse Speciali di Classe (Punti Ki, Furore, Ispirazione, ecc.)
        res_card = tk.Frame(parent_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        res_card.pack(fill=tk.X, padx=4, pady=(4, 6))

        hdr_row = tk.Frame(res_card, bg=SURFACE_COLOR_ALT)
        hdr_row.pack(fill=tk.X, pady=(0, 4))
        self.lbl_resources_hdr = tk.Label(hdr_row, text=_t("sheet_features_resources"), font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR_ALT, anchor="w")
        self.lbl_resources_hdr.pack(side=tk.TOP, anchor="w", pady=(0, 3))

        res_btn_bar = tk.Frame(hdr_row, bg=SURFACE_COLOR_ALT)
        res_btn_bar.pack(fill=tk.X)
        self.btn_add_resource = ttk.Button(res_btn_bar, text=_t("sheet_features_new_resource"), command=self.add_custom_resource_dialog, style="Success.TButton")
        self.btn_add_resource.pack(side=tk.LEFT, padx=(0, 4))

        char_cls = str(getattr(self.character, "char_class", "")).lower()
        if any(k in char_cls for k in ("druido", "druid")) or self.character.is_in_wild_shape():
            btn_wild = ttk.Button(res_btn_bar, text="🌿 Forma Selvatica", command=self.open_wild_shape_dialog, style="Gold.TButton")
            btn_wild.pack(side=tk.LEFT, padx=3)
        if any(k in char_cls for k in ("guerriero", "fighter")) or getattr(self.character, "superiority_dice_max", 0) > 0:
            btn_sup = ttk.Button(res_btn_bar, text="🎲 Spendi Dado Superiorità", command=self.spend_superiority_die_action, style="Info.TButton")
            btn_sup.pack(side=tk.LEFT, padx=3)

        self.resources_container = tk.Frame(res_card, bg=SURFACE_COLOR_ALT)
        self.resources_container.pack(fill=tk.X, pady=2)
        self.refresh_custom_resources_ui()

        # 2. Box Privilegi e Tratti di Classe (Strutturato con Categorie e Preview)
        ft_card = tk.Frame(parent_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=6)
        ft_card.pack(fill=tk.BOTH, expand=True, padx=4, pady=(2, 4))

        ft_toolbar = tk.Frame(ft_card, bg=SURFACE_COLOR)
        ft_toolbar.pack(fill=tk.X, pady=(0, 6))

        self.lbl_features_hdr = tk.Label(ft_toolbar, text=_t("sheet_features_header"), font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR, anchor="w")
        self.lbl_features_hdr.pack(fill=tk.X, pady=(0, 4))

        btn_box = tk.Frame(ft_toolbar, bg=SURFACE_COLOR)
        btn_box.pack(fill=tk.X)

        self.btn_add_feature = ttk.Button(btn_box, text=_t("sheet_features_add"), command=self.open_add_feature_dialog, style="Success.TButton")
        self.btn_edit_feature = ttk.Button(btn_box, text=_t("sheet_features_edit"), command=self.open_edit_feature_dialog)
        self.btn_del_feature = ttk.Button(btn_box, text=_t("sheet_features_delete"), command=self.delete_selected_feature, style="Danger.TButton")
        self.btn_view_features = ttk.Button(btn_box, text="👁️ Vista Testo", command=self.toggle_features_view_mode)
        ft_btns = [self.btn_add_feature, self.btn_edit_feature, self.btn_del_feature, self.btn_view_features]
        if self.is_connected:
            self.btn_prop_features = ttk.Button(btn_box, text=_t("sheet_features_propose"), command=self.propose_features_approval, style="Gold.TButton")
            ft_btns.append(self.btn_prop_features)
        for col_i in range(3):
            btn_box.columnconfigure(col_i, weight=1)
        for idx_fb, fb in enumerate(ft_btns):
            fb.grid(row=idx_fb // 3, column=idx_fb % 3, sticky="ew", padx=2, pady=2)

        self.features_main_container = tk.Frame(ft_card, bg=SURFACE_COLOR)
        self.features_main_container.pack(fill=tk.BOTH, expand=True)

        # 2a. Vista Strutturata (Treeview a sinistra, Dettaglio a destra)
        self.features_paned = ttk.PanedWindow(self.features_main_container, orient=tk.HORIZONTAL)
        self.features_paned.pack(fill=tk.BOTH, expand=True)

        tree_frame = ttk.Frame(self.features_paned, padding=2)
        self.features_paned.add(tree_frame, weight=1)

        self.features_tree = ttk.Treeview(tree_frame, selectmode="browse", show="tree", height=6)
        tree_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.features_tree.yview)
        self.features_tree.configure(yscrollcommand=tree_scroll.set)

        self.features_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.features_tree.bind("<<TreeviewSelect>>", self._on_feature_tree_selected)

        detail_frame = tk.Frame(self.features_paned, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        self.features_paned.add(detail_frame, weight=2)

        self.feat_detail_title = tk.Label(detail_frame, text=_t("sheet_features_placeholder"), font=("Segoe UI", 11, "bold"), fg=ACCENT_GOLD, bg=SURFACE_COLOR_ALT, anchor="w", wraplength=240, justify=tk.LEFT)
        self.feat_detail_title.pack(fill=tk.X, pady=(0, 2))

        self.feat_detail_badge = tk.Label(detail_frame, text="", font=FONT_SMALL, fg="#5DADE2", bg=SURFACE_COLOR_ALT, anchor="w")
        self.feat_detail_badge.pack(fill=tk.X, pady=(0, 6))

        self.feat_detail_desc = scrolledtext.ScrolledText(detail_frame, wrap=tk.WORD, font=FONT_MAIN, bg=SURFACE_COLOR, fg=TEXT_COLOR, padx=6, pady=6, width=22, height=6)
        self.feat_detail_desc.pack(fill=tk.BOTH, expand=True)
        configure_markdown_tags(self.feat_detail_desc)
        self.feat_detail_desc.config(state="disabled")

        # 2b. Vista Testo Libero
        self.features_text_frame = tk.Frame(self.features_main_container, bg=SURFACE_COLOR)
        txt = tk.Text(self.features_text_frame, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=self.default_font, wrap=tk.WORD, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=6, width=22, height=6)
        txt.pack(fill=tk.BOTH, expand=True)
        self.text_widgets["features"] = txt

        self._features_view_mode = "structured"

    def refresh_features_ui(self):
        if not hasattr(self, 'features_tree') or not self.features_tree.winfo_exists():
            return
            
        for it in self.features_tree.get_children():
            self.features_tree.delete(it)
            
        flist = getattr(self.character, "features_list", None)
        raw_f = getattr(self.character, "features", "")
        if not flist and raw_f and str(raw_f).strip():
            flist = parse_features_text(str(raw_f))
            self.character.features_list = flist
        elif flist is None:
            flist = []
            self.character.features_list = flist
            
        cat_labels = {
            "Privilegio di Classe": "🛡️ Privilegi di Classe",
            "Tratto Razziale": "🧬 Tratti Razziali",
            "Tratto di Background": "📜 Tratti di Background",
            "Talento": "⚡ Talenti & Doni",
            "Altro": "🔮 Altri Tratti e Capacità"
        }
        
        cat_nodes = {}
        for cat_key, cat_label in cat_labels.items():
            cat_nodes[cat_key] = self.features_tree.insert("", tk.END, text=cat_label, open=True)
            
        for idx, feat in enumerate(flist):
            nm = feat.get("name", "Tratto")
            cat = feat.get("category", "Altro")
            parent_node = cat_nodes.get(cat, cat_nodes["Altro"])
            self.features_tree.insert(parent_node, tk.END, iid=f"feat_{idx}", text=f"  ★ {nm}")
            
        serialized = serialize_features_list(flist)
        if flist or not (raw_f and str(raw_f).strip()):
            self.character.features = serialized
        else:
            serialized = str(raw_f)
        if "features" in self.text_widgets:
            txt = self.text_widgets["features"]
            txt.config(state="normal")
            txt.delete("1.0", tk.END)
            txt.insert("1.0", serialized)
            if not self.is_connected:
                txt.config(state="disabled")

    def _on_feature_tree_selected(self, event=None):
        sel = self.features_tree.selection()
        if not sel: return
        node_id = sel[0]
        if not node_id.startswith("feat_"):
            return
        idx = int(node_id.replace("feat_", ""))
        flist = getattr(self.character, "features_list", [])
        if 0 <= idx < len(flist):
            feat = flist[idx]
            nm = feat.get("name", "")
            cat = feat.get("category", "")
            desc = feat.get("desc", "")
            
            self.feat_detail_title.config(text=f"★ {nm}")
            self.feat_detail_badge.config(text=f"[{cat}]")
            render_markdown_to_widget(self.feat_detail_desc, desc)

    def open_add_feature_dialog(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi aggiungere privilegi o talenti manualmente in modalità offline.\n\n"
                "I privilegi vengono assegnati automaticamente tramite il Wizard di creazione, l'Avanzamento di Livello o con l'approvazione del Dungeon Master in sessione.",
                parent=self
            )
            return
        def _on_save(new_item):
            base_list = list(getattr(self.character, "features_list", []) or [])
            proposed_list = base_list + [new_item]
            proposed_text = serialize_features_list(proposed_list)
            if self.request_journal_approval_callback:
                if messagebox.askyesno("Approvazione Master", f"Vuoi inviare la richiesta di aggiunta del tratto '{new_item.get('name')}' al Dungeon Master?", parent=self):
                    self.request_journal_approval_callback("features", proposed_text, f"Aggiunto {new_item.get('name')}")
            else:
                messagebox.showwarning("Non Consentito", "La modifica dei privilegi richiede l'approvazione del Dungeon Master.", parent=self)
        FeatureEditorDialog(self, on_save_callback=_on_save)

    def open_edit_feature_dialog(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi modificare privilegi o talenti manualmente in modalità offline.\n\n"
                "La modifica dei tratti richiede l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
        sel = self.features_tree.selection()
        if not sel or not sel[0].startswith("feat_"):
            messagebox.showinfo("Seleziona", "Seleziona prima un tratto dall'elenco a sinistra da modificare.", parent=self)
            return
        idx = int(sel[0].replace("feat_", ""))
        flist = getattr(self.character, "features_list", [])
        if 0 <= idx < len(flist):
            def _on_save(updated_item):
                proposed_list = list(flist)
                proposed_list[idx] = updated_item
                proposed_text = serialize_features_list(proposed_list)
                if self.request_journal_approval_callback:
                    if messagebox.askyesno("Approvazione Master", f"Vuoi inviare la richiesta di modifica per '{updated_item.get('name')}' al Master?", parent=self):
                        self.request_journal_approval_callback("features", proposed_text, f"Modificato {updated_item.get('name')}")
                else:
                    messagebox.showwarning("Non Consentito", "La modifica dei privilegi richiede l'approvazione del Dungeon Master.", parent=self)
            FeatureEditorDialog(self, item=flist[idx], on_save_callback=_on_save)

    def delete_selected_feature(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi rimuovere privilegi o tratti in modalità offline.\n\n"
                "La modifica dei tratti richiede l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
        sel = self.features_tree.selection()
        if not sel or not sel[0].startswith("feat_"):
            messagebox.showinfo("Seleziona", "Seleziona prima un tratto dall'elenco a sinistra da eliminare.", parent=self)
            return
        idx = int(sel[0].replace("feat_", ""))
        flist = getattr(self.character, "features_list", [])
        if 0 <= idx < len(flist):
            nm = flist[idx].get("name", "questo tratto")
            if messagebox.askyesno("Richiesta Rimozione al Master", f"Vuoi inviare la richiesta di rimozione per '{nm}' al Dungeon Master?", parent=self):
                proposed_list = [f for i, f in enumerate(flist) if i != idx]
                proposed_text = serialize_features_list(proposed_list)
                if self.request_journal_approval_callback:
                    self.request_journal_approval_callback("features", proposed_text, f"Rimosso {nm}")

    def toggle_features_view_mode(self):
        if self._features_view_mode == "structured":
            self.features_paned.pack_forget()
            self.features_text_frame.pack(fill=tk.BOTH, expand=True)
            self._features_view_mode = "text"
            self.btn_view_features.config(text="👁️ Vista Categorie")
            self.btn_add_feature.grid_remove()
            self.btn_edit_feature.grid_remove()
            self.btn_del_feature.grid_remove()
            if not self.is_connected and "features" in self.text_widgets:
                self.text_widgets["features"].config(state="disabled")
        else:
            if self.is_connected and "features" in self.text_widgets:
                raw_text = self.text_widgets["features"].get("1.0", tk.END).strip()
                self.character.features_list = parse_features_text(raw_text)
            self.features_text_frame.pack_forget()
            self.features_paned.pack(fill=tk.BOTH, expand=True)
            self._features_view_mode = "structured"
            self.btn_view_features.config(text="👁️ Vista Testo")
            self.btn_add_feature.grid()
            self.btn_edit_feature.grid()
            self.btn_del_feature.grid()
            self.refresh_features_ui()

    def propose_features_approval(self):
        if not self.is_connected:
            messagebox.showinfo("Offline", "Questa funzione è attiva solo durante una sessione di gioco connessa al Master.", parent=self)
            return
        if self._features_view_mode == "text":
            content = self.text_widgets["features"].get("1.0", tk.END).strip()
        else:
            content = serialize_features_list(getattr(self.character, "features_list", []))
            
        if self.request_journal_approval_callback:
            sent = self.request_journal_approval_callback("features", content, "Aggiornamento Privilegi e Tratti")
            if sent:
                messagebox.showinfo("Richiesta Inviata", "La proposta di aggiornamento per 'Privilegi & Tratti' è stata inviata al Master.\nRiceverai una notifica quando il Master la approverà.", parent=self)

    def refresh_custom_resources_ui(self):
        if not hasattr(self, "resources_container") or not self.resources_container.winfo_exists():
            return
        for w in self.resources_container.winfo_children():
            w.destroy()
        
        resources = getattr(self.character, "custom_resources", [])
        portent_dice = getattr(self.character, "portent_dice", []) or []
        has_lucky = getattr(self.character, "has_lucky_feat", lambda: False)() or int(getattr(self.character, "lucky_points", 0) or 0) > 0

        if portent_dice:
            p_row = tk.Frame(self.resources_container, bg=SURFACE_COLOR, highlightbackground=ACCENT_GOLD, highlightthickness=1, padx=6, pady=3)
            p_row.pack(fill=tk.X, pady=2)
            tk.Label(p_row, text="🔮 Portento (Divinazione)", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR, width=24, anchor="w").pack(side=tk.LEFT)
            tk.Label(p_row, text="[Riposo Lungo]", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR, width=14, anchor="w").pack(side=tk.LEFT)
            for p_idx, p_val in enumerate(list(portent_dice)):
                def _make_use_portent(idx_p=p_idx):
                    def _use_p():
                        used_v = self.character.use_portent_die(idx_p)
                        if used_v is not None:
                            self._persist_and_sync_sheet()
                            self.refresh_custom_resources_ui()
                            if self.roll_callback:
                                self.roll_callback("0d0", f"🔮 [PORTENTO] {self.character.name} sostituisce un d20 con il dado pre-tirato di Portento: **{used_v}**!")
                    return _use_p
                ttk.Button(p_row, text=f"🎲 Usa [{p_val}]", command=_make_use_portent(p_idx), style="Gold.TButton").pack(side=tk.LEFT, padx=2)

        if has_lucky:
            l_pts = int(getattr(self.character, "lucky_points", 0) or 0)
            l_row = tk.Frame(self.resources_container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=3)
            l_row.pack(fill=tk.X, pady=2)
            tk.Label(l_row, text="🍀 Talento Fortunato", font=FONT_BOLD, fg=ACCENT_GREEN, bg=SURFACE_COLOR, width=24, anchor="w").pack(side=tk.LEFT)
            tk.Label(l_row, text="[Riposo Lungo]", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR, width=14, anchor="w").pack(side=tk.LEFT)
            tk.Label(l_row, text=f"{l_pts} / 3", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR, width=8, anchor="center").pack(side=tk.LEFT, padx=2)
            def _use_lucky():
                if self.character.use_lucky_point():
                    self._persist_and_sync_sheet()
                    self.refresh_custom_resources_ui()
                    if self.roll_callback:
                        self.roll_callback("1d20", f"🍀 Punto Fortuna ({self.character.name} tira 1d20 aggiuntivo, {self.character.lucky_points}/3 rimasti)")
                else:
                    messagebox.showwarning("Punti Fortuna Esauriti", "Hai esaurito i 3 Punti Fortuna! Si ricaricano con un Riposo Lungo.", parent=self)
            ttk.Button(l_row, text="🍀 Spendi 1 Punto", command=_use_lucky, style="Gold.TButton").pack(side=tk.LEFT, padx=4)

        if not resources and not portent_dice and not has_lucky:
            tk.Label(self.resources_container, text=_t("sheet_features_no_resources"),
                     font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT).pack(anchor="w", pady=4)
            return
            
        for idx, res in enumerate(resources):
            r_name = res.get("name", "Risorsa")
            cur = res.get("current", 0)
            mx = res.get("max", 0)
            rst = res.get("reset_on", "long")
            rst_lbl = "Riposo Breve" if rst == "short" else "Riposo Lungo"
            
            row = tk.Frame(self.resources_container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=3)
            row.pack(fill=tk.X, pady=2)
            
            tk.Label(row, text=f"★ {r_name}", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR, width=24, anchor="w").pack(side=tk.LEFT)
            tk.Label(row, text=f"[{rst_lbl}]", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR, width=14, anchor="w").pack(side=tk.LEFT)
            
            val_lbl = tk.Label(row, text=f"{cur} / {mx}", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR, width=8, anchor="center")
            
            def make_adjust(i=idx, delta=1, v_lbl=val_lbl):
                def _cmd():
                    res_obj = self.character.custom_resources[i]
                    res_obj["current"] = max(0, min(res_obj.get("max", 0), res_obj.get("current", 0) + delta))
                    v_lbl.config(text=f"{res_obj['current']} / {res_obj.get('max', 0)}")
                    self._persist_and_sync_sheet()
                return _cmd

            def make_delete(i=idx):
                def _del():
                    if not self.is_connected:
                        messagebox.showwarning("Azione Non Consentita", "Non puoi rimuovere risorse di classe in modalità offline.", parent=self)
                        return
                    if messagebox.askyesno("Elimina Risorsa", f"Vuoi eliminare la risorsa '{self.character.custom_resources[i].get('name')}'?"):
                        self.character.custom_resources.pop(i)
                        self._persist_and_sync_sheet()
                        self.refresh_custom_resources_ui()
                return _del

            ttk.Button(row, text="-", width=2, command=make_adjust(idx, -1)).pack(side=tk.LEFT, padx=1)
            val_lbl.pack(side=tk.LEFT, padx=2)
            ttk.Button(row, text="+", width=2, command=make_adjust(idx, 1)).pack(side=tk.LEFT, padx=1)
            if str(res.get("racial_feature", "")).strip().lower() == "breath_weapon" or str(r_name).strip().lower() in ("arma a soffio", "breath weapon"):
                def _use_breath_weapon_btn():
                    if getattr(self, "is_connected", False):
                        if callable(getattr(self, "breath_weapon_callback", None)):
                            self.breath_weapon_callback(self.character)
                            return
                        if getattr(self, "network", None):
                            from common.protocol import make_class_feature_request
                            self.network.send(make_class_feature_request("breath_weapon"))
                            return
                    out = self.character.use_breath_weapon()
                    if not out.get("ok"):
                        messagebox.showwarning("Arma a Soffio", out.get("reason", "Impossibile usare Arma a Soffio."), parent=self)
                        return
                    msg_bw = (
                        f"🐲 [ARMA A SOFFIO - {out['ancestry']}] {self.character.name} esala {out['damage_type']} "
                        f"({out['area_it']})! Danni: {out['total']} ({out['damage_dice']}: {out['rolls']}) | "
                        f"TS {out['save_ability']} CD {out['save_dc']} (dimezza)."
                    )
                    if self.roll_callback:
                        self.roll_callback("0d0", msg_bw)
                    self._persist_and_sync_sheet()
                    self.refresh_custom_resources_ui()
                ttk.Button(row, text="🐲 Usa Soffio", command=_use_breath_weapon_btn, style="Gold.TButton").pack(side=tk.LEFT, padx=4)
            ttk.Button(row, text="🗑", width=2, command=make_delete(idx)).pack(side=tk.RIGHT, padx=2)

    def add_custom_resource_dialog(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi creare nuove risorse di classe manualmente in modalità offline.\n\n"
                "Le risorse ufficiali vengono assegnate automaticamente alla creazione o all'avanzamento di livello.",
                parent=self
            )
            return
        name = simpledialog.askstring("Nuova Risorsa di Classe", "Nome risorsa (es. Punti Ki, Furore, Ispirazione Bardica):", parent=self)
        if not name or not name.strip():
            return
        mx = simpledialog.askinteger("Usi Massimi", "Numero massimo di utilizzi:", initialvalue=3, minvalue=1, maxvalue=999, parent=self)
        if not mx:
            return
        is_short = messagebox.askyesno("Ricarica Risorsa", "Questa risorsa si ricarica con un Riposo Breve?\n\n(Sì = Riposo Breve, No = Riposo Lungo)", parent=self)
        reset_on = "short" if is_short else "long"
        
        if not hasattr(self.character, "custom_resources") or not isinstance(self.character.custom_resources, list):
            self.character.custom_resources = []
            
        self.character.custom_resources.append({
            "name": name.strip(),
            "current": mx,
            "max": mx,
            "reset_on": reset_on
        })
        self._persist_and_sync_sheet()
        self.refresh_custom_resources_ui()

    def spend_superiority_die_action(self):
        """Spende 1 dado di superiorità e notifica in chat/log (Maestro della Battaglia PHB p. 73)."""
        ok, roll_val, msg = self.character.spend_superiority_die()
        if not ok:
            messagebox.showinfo("Dadi di Superiorità", msg, parent=self)
            return
        if self.roll_callback:
            self.roll_callback("0d0", f"🎲 {self.character.name}: {msg}")
        self._persist_and_sync_sheet()
        self.refresh_custom_resources_ui()
        messagebox.showinfo("Dado di Superiorità Speso", msg, parent=self)

    def open_wild_shape_dialog(self):
        """Apre il dialogo di gestione Forma Selvatica per Druidi (D&D 5e RAW PHB p. 66)."""
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title("🌿 Forma Selvatica (Druido 5e RAW)")
        win.minsize(440, 420)

        container = tk.Frame(win, bg=BG_COLOR, padx=16, pady=12)
        container.pack(fill=tk.BOTH, expand=True)

        tk.Label(container, text="🌿 Forma Selvatica", font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(anchor="w")
        tk.Label(
            container,
            text="Assumi la forma di una bestia. I tuoi PV diventano quelli della bestia;\nquando scendono a 0, il danno residuo passa ai tuoi PV normali.",
            font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED, justify=tk.LEFT
        ).pack(anchor="w", pady=(0, 10))

        if self.character.is_in_wild_shape():
            ws = self.character.wild_shape
            b_name = ws.get("beast_name", "Bestia")
            b_hp = ws.get("beast_hp", 0)
            b_max = ws.get("beast_max_hp", 0)
            status_box = tk.Frame(container, bg=SURFACE_COLOR, padx=12, pady=10, highlightbackground=BORDER_COLOR, highlightthickness=1)
            status_box.pack(fill=tk.X, pady=(0, 12))
            tk.Label(status_box, text=f"🟢 Attualmente Trasformato: {b_name}", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GREEN).pack(anchor="w")
            tk.Label(status_box, text=f"Punti Ferita Bestia: {b_hp} / {b_max}  |  CA Bestia: {self.character.ac}", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w", pady=(4, 8))

            def do_revert():
                ok, msg = self.character.revert_wild_shape()
                self._safe_save_characters()
                self.load_data()
                if getattr(self, "on_save_callback", None):
                    try:
                        self.on_save_callback(self.character)
                    except Exception:
                        pass
                if self.roll_callback:
                    self.roll_callback("0d0", f"🌿 {self.character.name} ritorna alla sua forma umanoide naturale. PV: {self.character.hp_current}/{self.character.hp_max}.")
                messagebox.showinfo("Forma Naturale", msg, parent=win)
                win.destroy()

            ttk.Button(container, text="↩️ Ritorna alla Forma Umanoide", command=do_revert, style="Gold.TButton").pack(fill=tk.X, pady=8)
            ttk.Button(container, text="Chiudi", command=win.destroy).pack(fill=tk.X)
            return

        presets = {
            "Lupo (Wolf) [GS 1/4 - PV 11, CA 13, Vel 40 ft]": {"name": "Lupo", "hp": 11, "ac": 13, "speed": 40, "attrs": {"FOR": 12, "DES": 15, "COS": 12}},
            "Orso Bruno (Brown Bear) [GS 1 - PV 34, CA 11, Vel 40 ft]": {"name": "Orso Bruno", "hp": 34, "ac": 11, "speed": 40, "attrs": {"FOR": 19, "DES": 10, "COS": 16}},
            "Ragno Gigante (Giant Spider) [GS 1 - PV 26, CA 14, Vel 30 ft]": {"name": "Ragno Gigante", "hp": 26, "ac": 14, "speed": 30, "attrs": {"FOR": 14, "DES": 16, "COS": 12}},
            "Gatto (Cat) [GS 0 - PV 2, CA 12, Vel 40 ft]": {"name": "Gatto", "hp": 2, "ac": 12, "speed": 40, "attrs": {"FOR": 3, "DES": 15, "COS": 10}},
            "Aquila (Eagle) [GS 0 - PV 3, CA 12, Vel 10 ft]": {"name": "Aquila", "hp": 3, "ac": 12, "speed": 10, "attrs": {"FOR": 6, "DES": 15, "COS": 10}},
            "Cinghiale (Boar) [GS 1/4 - PV 11, CA 11, Vel 40 ft]": {"name": "Cinghiale", "hp": 11, "ac": 11, "speed": 40, "attrs": {"FOR": 13, "DES": 11, "COS": 12}},
            "Custom (Personalizzato)": {"name": "", "hp": 15, "ac": 12, "speed": 30, "attrs": {}}
        }

        form_box = tk.Frame(container, bg=SURFACE_COLOR, padx=12, pady=10, highlightbackground=BORDER_COLOR, highlightthickness=1)
        form_box.pack(fill=tk.X, pady=(0, 10))

        tk.Label(form_box, text="Scegli Archetipo Bestia o Personalizza:", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(anchor="w", pady=(0, 4))
        preset_var = tk.StringVar(value=list(presets.keys())[0])
        name_var = tk.StringVar(value="Lupo")
        hp_var = tk.IntVar(value=11)
        ac_var = tk.IntVar(value=13)
        spd_var = tk.IntVar(value=40)

        def on_preset_change(e=None):
            p = presets.get(preset_var.get())
            if p:
                if p["name"]:
                    name_var.set(p["name"])
                hp_var.set(p["hp"])
                ac_var.set(p["ac"])
                spd_var.set(p["speed"])

        cb_preset = ttk.Combobox(form_box, textvariable=preset_var, values=list(presets.keys()), state="readonly")
        cb_preset.pack(fill=tk.X, pady=(0, 6))
        cb_preset.bind("<<ComboboxSelected>>", on_preset_change)

        f_grid = tk.Frame(form_box, bg=SURFACE_COLOR)
        f_grid.pack(fill=tk.X, pady=4)
        tk.Label(f_grid, text="Nome:", bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=0, column=0, sticky="w", padx=4, pady=2)
        ttk.Entry(f_grid, textvariable=name_var, width=16).grid(row=0, column=1, padx=4, pady=2)
        tk.Label(f_grid, text="PV:", bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=0, column=2, sticky="w", padx=4, pady=2)
        ttk.Entry(f_grid, textvariable=hp_var, width=6).grid(row=0, column=3, padx=4, pady=2)

        tk.Label(f_grid, text="CA:", bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=1, column=0, sticky="w", padx=4, pady=2)
        ttk.Entry(f_grid, textvariable=ac_var, width=6).grid(row=1, column=1, sticky="w", padx=4, pady=2)
        tk.Label(f_grid, text="Velocità:", bg=SURFACE_COLOR, fg=TEXT_MUTED).grid(row=1, column=2, sticky="w", padx=4, pady=2)
        ttk.Entry(f_grid, textvariable=spd_var, width=6).grid(row=1, column=3, padx=4, pady=2)

        def do_transform():
            b_n = str(name_var.get()).strip() or "Bestia"
            b_h = max(1, _safe_int_var(hp_var, 10))
            b_a = max(1, _safe_int_var(ac_var, 11))
            b_s = max(5, _safe_int_var(spd_var, 30))
            sel_p = presets.get(preset_var.get(), {})
            attrs = sel_p.get("attrs", {})
            ok, msg = self.character.enter_wild_shape(b_n, b_h, b_a, b_s, beast_attributes=attrs)
            if not ok:
                messagebox.showerror("Errore Trasformazione", msg, parent=win)
                return
            self._safe_save_characters()
            self.load_data()
            if getattr(self, "on_save_callback", None):
                try:
                    self.on_save_callback(self.character)
                except Exception:
                    pass
            if self.roll_callback:
                self.roll_callback("0d0", f"🌿 {self.character.name} si trasforma in {b_n}! (PV Bestia: {b_h}, CA: {b_a}, Velocità: {b_s} ft)")
            messagebox.showinfo("Forma Selvatica Attiva", msg, parent=win)
            win.destroy()

        ttk.Button(container, text="🌿 Assumi Forma Selvatica", command=do_transform, style="Gold.TButton").pack(fill=tk.X, pady=6)
        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill=tk.X, padx=14, pady=(0, 12))
        def _close_ws():
            try: win.grab_release()
            except Exception: pass
            try:
                if win.winfo_exists(): win.destroy()
            except Exception: pass
        win.protocol("WM_DELETE_WINDOW", _close_ws)
        win.bind("<Escape>", lambda e: _close_ws())
        ttk.Button(container, text="Annulla", command=_close_ws).pack(fill=tk.X)

    def open_font_of_magic_dialog(self):
        """Apre il dialogo Fonte di Magia e Metamagia per Stregoni (D&D 5e RAW PHB p. 101)."""
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title("✨ Fonte di Magia & Metamagia (Stregone 5e)")
        win.minsize(460, 480)

        container = tk.Frame(win, bg=BG_COLOR, padx=16, pady=12)
        container.pack(fill=tk.BOTH, expand=True)

        tk.Label(container, text="✨ Fonte di Magia & Metamagia", font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD).pack(anchor="w")
        tk.Label(
            container,
            text="Converti slot incantesimo in Punti Stregoneria (PE) e viceversa, oppure\nspendi PE per applicare opzioni di Metamagia al lancio.",
            font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED, justify=tk.LEFT
        ).pack(anchor="w", pady=(0, 10))

        status_box = tk.Frame(container, bg=SURFACE_COLOR, padx=12, pady=8, highlightbackground=BORDER_COLOR, highlightthickness=1)
        status_box.pack(fill=tk.X, pady=(0, 8))
        lbl_sp = tk.Label(
            status_box,
            text=f"🔮 Punti Stregoneria: {getattr(self.character, 'sorcery_points_current', 0)} / {getattr(self.character, 'sorcery_points_max', 0)}",
            font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD
        )
        lbl_sp.pack(anchor="w")

        def refresh_sp_ui():
            lbl_sp.config(text=f"🔮 Punti Stregoneria: {self.character.sorcery_points_current} / {self.character.sorcery_points_max}")
            self.load_data()

        sec1 = tk.LabelFrame(container, text=" 🔄 Converti Slot in Punti Stregoneria ", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_BLUE, padx=10, pady=6)
        sec1.pack(fill=tk.X, pady=4)
        tk.Label(sec1, text="Cede 1 slot di livello X per ottenere X Punti Stregoneria (Bonus Action):", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        r1 = tk.Frame(sec1, bg=SURFACE_COLOR)
        r1.pack(fill=tk.X, pady=4)
        slot_to_sp_var = tk.StringVar(value="1")
        cb_s2p = ttk.Combobox(r1, textvariable=slot_to_sp_var, values=["1", "2", "3", "4", "5"], width=6, state="readonly")
        cb_s2p.pack(side=tk.LEFT, padx=(0, 8))
        def do_s2p():
            s = int(slot_to_sp_var.get())
            ok, msg = self.character.convert_slot_to_sorcery_points(s)
            if not ok:
                messagebox.showwarning("Conversione Non Riuscita", msg, parent=win)
                return
            self._safe_save_characters()
            refresh_sp_ui()
            if getattr(self, "is_connected", False) and getattr(self, "network", None):
                from common.protocol import make_class_feature_request
                self.network.send(make_class_feature_request("font_of_magic", mode="to_points", slot_level=s))
            elif self.roll_callback:
                self.roll_callback("0d0", f"✨ {self.character.name}: {msg}")
            messagebox.showinfo("Conversione Eseguita", msg, parent=win)
        ttk.Button(r1, text="Converti Slot ➔ Punti", command=do_s2p, style="Primary.TButton").pack(side=tk.LEFT)

        sec2 = tk.LabelFrame(container, text=" 🌟 Crea Slot Incantesimo da Punti Stregoneria ", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GREEN, padx=10, pady=6)
        sec2.pack(fill=tk.X, pady=4)
        tk.Label(sec2, text="Crea 1 slot incantesimo spendendo PE (1°: 2 PE, 2°: 3 PE, 3°: 5 PE, 4°: 6 PE, 5°: 7 PE):", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w")
        r2 = tk.Frame(sec2, bg=SURFACE_COLOR)
        r2.pack(fill=tk.X, pady=4)
        p2s_choices = ["1 (Costo: 2 PE)", "2 (Costo: 3 PE)", "3 (Costo: 5 PE)", "4 (Costo: 6 PE)", "5 (Costo: 7 PE)"]
        p2s_var = tk.StringVar(value=p2s_choices[0])
        cb_p2s = ttk.Combobox(r2, textvariable=p2s_var, values=p2s_choices, width=16, state="readonly")
        cb_p2s.pack(side=tk.LEFT, padx=(0, 8))
        def do_p2s():
            s = int(p2s_var.get().split()[0])
            ok, msg = self.character.convert_sorcery_points_to_slot(s)
            if not ok:
                messagebox.showwarning("Creazione Non Riuscita", msg, parent=win)
                return
            self._safe_save_characters()
            refresh_sp_ui()
            if getattr(self, "is_connected", False) and getattr(self, "network", None):
                from common.protocol import make_class_feature_request
                self.network.send(make_class_feature_request("font_of_magic", mode="to_slot", slot_level=s))
            elif self.roll_callback:
                self.roll_callback("0d0", f"✨ {self.character.name}: {msg}")
            messagebox.showinfo("Slot Creato", msg, parent=win)
        ttk.Button(r2, text="Punti ➔ Crea Slot", command=do_p2s, style="Success.TButton").pack(side=tk.LEFT)

        sec3 = tk.LabelFrame(container, text=" ⚡ Attiva Opzione di Metamagia ", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD, padx=10, pady=6)
        sec3.pack(fill=tk.X, pady=4)
        meta_options = {
            "Incantesimo Rapido (Quickened Spell) - 2 PE": ("Incantesimo Rapido", 2),
            "Incantesimo Raddoppiato (Twinned Spell) - Lv PE": ("Incantesimo Raddoppiato", 1),
            "Incantesimo Intensificato (Heightened Spell) - 3 PE": ("Incantesimo Intensificato", 3),
            "Incantesimo Attento (Careful Spell) - 1 PE": ("Incantesimo Attento", 1),
            "Incantesimo Potenziato (Empowered Spell) - 1 PE": ("Incantesimo Potenziato", 1),
            "Incantesimo Celato (Subtle Spell) - 1 PE": ("Incantesimo Celato", 1),
            "Incantesimo Distante (Distant Spell) - 1 PE": ("Incantesimo Distante", 1),
            "Incantesimo Esteso (Extended Spell) - 1 PE": ("Incantesimo Esteso", 1)
        }
        meta_var = tk.StringVar(value=list(meta_options.keys())[0])
        cb_meta = ttk.Combobox(sec3, textvariable=meta_var, values=list(meta_options.keys()), state="readonly")
        cb_meta.pack(fill=tk.X, pady=(2, 6))
        def do_meta():
            from common.dnd5e_tables import entity_get_class_level, entity_has_keyword
            if entity_get_class_level(self.character, "stregone", "sorcerer") < 3 and not entity_has_keyword(self.character, "adepto metamagico", "metamagic adept"):
                messagebox.showwarning("Livello Insufficiente", "La Metamagia si sblocca al 3° livello da Stregone (PHB p. 101).", parent=win)
                return
            meta_name, meta_cost = meta_options.get(meta_var.get(), ("Metamagia", 1))
            ok, msg = self.character.use_metamagic(meta_name, meta_cost)
            if not ok:
                messagebox.showwarning("Punti Insufficienti", msg, parent=win)
                return
            self._safe_save_characters()
            refresh_sp_ui()
            if getattr(self, "is_connected", False) and getattr(self, "network", None):
                from common.protocol import make_class_feature_request
                self.network.send(make_class_feature_request("font_of_magic", mode="set_metamagic", metamagic=meta_name, cost=meta_cost))
            elif self.roll_callback:
                self.roll_callback("0d0", f"⚡ {self.character.name} attiva {meta_name}! (-{meta_cost} PE, rimasti: {self.character.sorcery_points_current})")
            messagebox.showinfo("Metamagia Attivata", msg, parent=win)
        ttk.Button(sec3, text="Spendi PE per Metamagia", command=do_meta, style="Gold.TButton").pack(fill=tk.X)

        ttk.Button(container, text="Chiudi", command=win.destroy).pack(fill=tk.X, pady=(10, 0))

    def export_character_dialog(self):
        CharacterSheetUI.open_export_character_dialog(self, self.character)

    @staticmethod
    def open_export_character_dialog(parent, character):
        from tkinter import filedialog
        from client.pdf_sheet_generator import generate_character_pdf
        import re
        import json

        dialog = tk.Toplevel(parent)
        dialog.title("Esporta Scheda Personaggio")
        dialog.minsize(460, 280)
        dialog.resizable(False, False)
        dialog.transient(parent)
        apply_modern_window_style(dialog)

        container = tk.Frame(dialog, bg=SURFACE_COLOR, padx=20, pady=18)
        container.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            container,
            text=_t("sheet_export_dialog_title"),
            font=FONT_HEADER,
            bg=SURFACE_COLOR,
            fg=ACCENT_GOLD
        ).pack(anchor="w", pady=(0, 4))

        tk.Label(
            container,
            text=_t("sheet_export_dialog_sub"),
            font=FONT_MAIN,
            bg=SURFACE_COLOR,
            fg=TEXT_MUTED
        ).pack(anchor="w", pady=(0, 15))

        char_data = character.to_dict() if hasattr(character, "to_dict") else character
        char_name = character.name if hasattr(character, "name") else char_data.get("name", "personaggio")
        safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', char_name or "personaggio")

        def export_pdf():
            template_path = filedialog.askopenfilename(
                parent=dialog,
                title="Seleziona il modello PDF vuoto (dnd_blankcharactersheet_it.pdf)",
                filetypes=[("Modello PDF (*.pdf)", "*.pdf"), ("Tutti i file", "*.*")]
            )
            if not template_path:
                return

            file_path = filedialog.asksaveasfilename(
                parent=dialog,
                title="Salva Scheda Ufficiale D&D 5e (PDF)",
                initialfile=f"{safe_name}_scheda.pdf",
                defaultextension=".pdf",
                filetypes=[("Documento PDF", "*.pdf")]
            )
            if not file_path:
                return
            dialog.destroy()
            try:
                generate_character_pdf(char_data, file_path, template_path=template_path)
                messagebox.showinfo(
                    "Esportazione Completata",
                    f"Scheda PDF ufficiale generata con successo in:\n{file_path}\n\n"
                    "Il documento a 3 pagine è pronto per la visualizzazione e la stampa!",
                    parent=parent
                )
            except Exception as e:
                messagebox.showerror(
                    "Errore Esportazione PDF",
                    f"Si è verificato un errore durante la generazione della scheda PDF:\n{e}",
                    parent=parent
                )

        def export_json():
            file_path = filedialog.asksaveasfilename(
                parent=dialog,
                title="Esporta Dati Personaggio (JSON)",
                initialfile=f"{safe_name}.json",
                defaultextension=".json",
                filetypes=[("File JSON", "*.json")]
            )
            if not file_path:
                return
            dialog.destroy()
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(char_data, f, indent=2, ensure_ascii=False)
                messagebox.showinfo(
                    "Esportazione Completata",
                    f"Dati personaggio salvati con successo in:\n{file_path}",
                    parent=parent
                )
            except Exception as e:
                messagebox.showerror(
                    "Errore Salvataggio JSON",
                    f"Si è verificato un errore durante il salvataggio dei dati JSON:\n{e}",
                    parent=parent
                )

        # Card Opzione PDF
        pdf_card = tk.Frame(container, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=10)
        pdf_card.pack(fill=tk.X, pady=(0, 10))

        pdf_top = tk.Frame(pdf_card, bg=SURFACE_COLOR_ALT)
        pdf_top.pack(fill=tk.X)

        tk.Label(pdf_top, text=_t("sheet_export_pdf_card"), font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).pack(side=tk.LEFT)
        btn_pdf = ttk.Button(pdf_top, text=_t("sheet_export_pdf_btn"), style="Primary.TButton", command=export_pdf)
        btn_pdf.pack(side=tk.RIGHT)

        tk.Label(
            pdf_card,
            text=_t("sheet_export_pdf_desc"),
            font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT,
            fg=TEXT_MUTED,
            wraplength=400,
            justify="left"
        ).pack(anchor="w", pady=(3, 0))

        # Card Opzione JSON
        json_card = tk.Frame(container, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=10)
        json_card.pack(fill=tk.X, pady=(0, 14))

        json_top = tk.Frame(json_card, bg=SURFACE_COLOR_ALT)
        json_top.pack(fill=tk.X)

        tk.Label(json_top, text=_t("sheet_export_json_card"), font=FONT_BOLD, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).pack(side=tk.LEFT)
        btn_json = ttk.Button(json_top, text=_t("sheet_export_json_btn"), command=export_json)
        btn_json.pack(side=tk.RIGHT)

        tk.Label(
            json_card,
            text=_t("sheet_export_json_desc"),
            font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT,
            fg=TEXT_MUTED,
            wraplength=400,
            justify="left"
        ).pack(anchor="w", pady=(3, 0))

        # Barra inferiore con tasto Annulla
        bottom_frame = tk.Frame(container, bg=SURFACE_COLOR)
        bottom_frame.pack(fill=tk.X)
        ttk.Button(bottom_frame, text=_t("cancel"), command=dialog.destroy).pack(side=tk.RIGHT)

        dialog.grab_set()


    @staticmethod
    def _generate_character_html(data):
        if hasattr(data, "to_dict"):
            data = data.to_dict()
        name = html.escape(str(data.get("name", "Eroe")))
        char_cls = html.escape(str(data.get("char_class", "")))
        race = html.escape(str(data.get("race", "")))
        lvl = data.get("level", 1)
        hp = data.get("hp_current", 10)
        hp_max = data.get("hp_max", 10)
        ac = data.get("ac", 10)
        speed = data.get("speed", 30)
        attrs = data.get("attributes", {})
        
        attr_html = ""
        for a in ["FOR", "DES", "COS", "INT", "SAG", "CAR"]:
            val = attrs.get(a, 10)
            mod = (val - 10) // 2
            mod_str = f"+{mod}" if mod >= 0 else str(mod)
            attr_html += f"""
            <div style="background:#262930; border:1px solid #3c4048; border-radius:6px; padding:10px; text-align:center; min-width:80px;">
                <div style="font-size:12px; font-weight:bold; color:#f59e0b;">{a}</div>
                <div style="font-size:24px; font-weight:bold; color:#fff;">{val}</div>
                <div style="font-size:14px; font-weight:bold; color:#10b981;">{mod_str}</div>
            </div>
            """
            
        res_html = ""
        for r in data.get("custom_resources", []):
            r_name = html.escape(str(r.get('name', '')))
            r_cur = r.get('current', 0)
            r_max = r.get('max', 0)
            r_reset = html.escape(str(r.get('reset_on', '')))
            res_html += f"<li><strong>{r_name}</strong>: {r_cur}/{r_max} (Reset: {r_reset})</li>"
        if not res_html: res_html = "<li>Nessuna risorsa registrata</li>"
        
        weap_html = ""
        for w in data.get("weapons", []):
            w_name = html.escape(str(w.get('name', '')))
            w_bonus = w.get('bonus', 0)
            w_dice = html.escape(str(w.get('damage_dice', '1d6')))
            w_type = html.escape(str(w.get('damage_type', '')))
            weap_html += f"<tr><td>{w_name}</td><td>{w_bonus:+d}</td><td>{w_dice} {w_type}</td></tr>"
            
        spells_html = ""
        for s in data.get("spellbook", []):
            s_name = html.escape(str(s.get('name', '')))
            s_lvl = s.get('level', 0)
            s_time = html.escape(str(s.get('time', '-')))
            s_range = html.escape(str(s.get('range', '-')))
            spells_html += f"<li><strong>Lv {s_lvl} - {s_name}</strong> ({s_time}, {s_range})</li>"

        return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Scheda: {name}</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background:#121316; color:#e0e0e0; margin:30px; }}
        .header {{ border-bottom: 2px solid #f59e0b; padding-bottom: 12px; margin-bottom: 20px; }}
        h1 {{ color:#f59e0b; margin:0 0 5px 0; }}
        .badge {{ display:inline-block; background:#1f2937; border:1px solid #374151; border-radius:4px; padding:4px 10px; margin-right:8px; font-size:14px; }}
        .stats-grid {{ display:flex; gap:12px; margin:20px 0; flex-wrap:wrap; }}
        .card {{ background:#1a1c23; border:1px solid #2d3748; border-radius:8px; padding:15px; margin-bottom:20px; }}
        table {{ width:100%; border-collapse:collapse; }}
        th, td {{ border:1px solid #374151; padding:8px; text-align:left; }}
        th {{ background:#2d3748; color:#f59e0b; }}
        @media print {{ body {{ background:#fff; color:#000; }} .card {{ border:1px solid #ccc; background:#fff; }} }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{name}</h1>
        <div>
            <span class="badge">Razza: {race}</span>
            <span class="badge">Classe: {char_cls} Lv {lvl}</span>
            <span class="badge">🛡️ CA: {ac}</span>
            <span class="badge">❤️ PV: {hp} / {hp_max}</span>
            <span class="badge">👟 Velocità: {speed}</span>
        </div>
    </div>
    
    <h2>Caratteristiche Base</h2>
    <div class="stats-grid">{attr_html}</div>
    
    <div class="card">
        <h3>⚡ Risorse di Classe Speciali</h3>
        <ul>{res_html}</ul>
    </div>
    
    <div class="card">
        <h3>⚔️ Armi e Attacchi</h3>
        <table>
            <tr><th>Arma</th><th>Bonus Txc</th><th>Danno</th></tr>
            {weap_html}
        </table>
    </div>
    
    <div class="card">
        <h3>📖 Grimorio & Incantesimi</h3>
        <ul>{spells_html}</ul>
    </div>
</body>
</html>
"""

    def create_inventory_tab(self, parent_frame):
        # 1. Borsa delle Monete (Currency Cards)
        currency_box = tk.Frame(parent_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=5)
        currency_box.pack(fill=tk.X, padx=4, pady=(4, 3))

        c_hdr = tk.Frame(currency_box, bg=SURFACE_COLOR_ALT)
        c_hdr.pack(fill=tk.X, pady=(0, 3))
        tk.Label(c_hdr, text=f"💰 {_t('sheet_currency')}", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR_ALT).pack(side=tk.LEFT)

        self.currency_total_lbl = tk.Label(c_hdr, text=f"{_t('sheet_currency_total')}: ≈ 0.00 MO", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR_ALT)
        self.currency_total_lbl.pack(side=tk.RIGHT)
        ToolTip(self.currency_total_lbl, "Valore totale stimato in Monete d'Oro (1 MO = 10 MA = 100 MR, 1 MP = 10 MO, 1 ME = 0.5 MO)")

        cards_row = tk.Frame(currency_box, bg=SURFACE_COLOR_ALT)
        cards_row.pack(fill=tk.X, pady=2)

        COIN_CONFIG = [
            ("MR", "coin_cp_title", "coin_cp_sub", "tooltip_coin_cp", "#C87D55", "#241E1A"),
            ("MA", "coin_sp_title", "coin_sp_sub", "tooltip_coin_sp", "#CBD5E1", "#1E242B"),
            ("ME", "coin_ep_title", "coin_ep_sub", "tooltip_coin_ep", "#38BDF8", "#1A232E"),
            ("MO", "coin_gp_title", "coin_gp_sub", "tooltip_coin_gp", "#F1C40F", "#2B2615"),
            ("MP", "coin_pp_title", "coin_pp_sub", "tooltip_coin_pp", "#DDD6FE", "#231F33"),
        ]

        self.currency_vars = {}
        for col_c, (coin, title_k, sub_k, tip_k, color, bg_tint) in enumerate(COIN_CONFIG):
            cards_row.columnconfigure(col_c, weight=1, uniform="coin")
            card = tk.Frame(cards_row, bg=bg_tint, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=2, pady=3)
            card.grid(row=0, column=col_c, sticky="nsew", padx=2)

            lbl_title = tk.Label(card, text=_t(title_k), font=("Segoe UI", 8, "bold"), fg=color, bg=bg_tint)
            lbl_title.pack(side=tk.TOP, pady=(1, 1))

            var = tk.IntVar(value=0)
            self.currency_vars[coin] = var
            var.trace_add("write", lambda *args: self.update_currency_total())

            entry = ttk.Entry(card, textvariable=var, width=5, justify="center", state="readonly")
            entry.pack(side=tk.TOP, pady=1)

            lbl_sub = tk.Label(card, text=_t(sub_k), font=("Segoe UI", 7), fg=TEXT_MUTED, bg=bg_tint)
            lbl_sub.pack(side=tk.TOP, pady=(0, 1))

            ToolTip(card, _t(tip_k))
            ToolTip(lbl_title, _t(tip_k))
            ToolTip(entry, _t(tip_k))

        if self.is_connected:
            btn_req_currency = ttk.Button(currency_box, text=_t("btn_request_currency"), command=self.open_request_currency_dialog, style="Gold.TButton")
            btn_req_currency.pack(fill=tk.X, pady=(4, 1))

        # 2. Toolbar & Status Bar (Zaino & Sintonia - su 2 righe compatte per zero clipping)
        inv_bar = tk.Frame(parent_frame, bg=BG_COLOR)
        inv_bar.pack(fill=tk.X, padx=4, pady=(2, 2))

        inv_row1 = tk.Frame(inv_bar, bg=BG_COLOR)
        inv_row1.pack(fill=tk.X)
        init_slot_count = max(25, len(getattr(self.character, "inventory_grid", []) or []))
        self.lbl_inv_slots_header = tk.Label(inv_row1, text=f"🎒 {_t('sheet_tab_inventory')} ({init_slot_count} Slot)", font=FONT_BOLD, fg=ACCENT_GOLD, bg=BG_COLOR)
        self.lbl_inv_slots_header.pack(side=tk.LEFT)

        self.btn_drop_backpack = ttk.Button(inv_row1, text=_t("btn_drop_backpack"), command=self.toggle_drop_backpack, style="Slot.TButton")
        self.btn_drop_backpack.pack(side=tk.RIGHT, padx=(4, 0))
        ToolTip(self.btn_drop_backpack, "Sfila lo zaino e lascialo a terra come Interazione con Oggetto Gratuita (PHB p. 190). Esclude il peso dello zaino dal carico trasportato.")

        inv_row2 = tk.Frame(inv_bar, bg=BG_COLOR)
        inv_row2.pack(fill=tk.X, pady=(2, 0))
        self.lbl_backpack_status = tk.Label(inv_row2, text=_t("status_backpack_worn"), font=FONT_SMALL, fg=ACCENT_GREEN, bg=BG_COLOR)
        self.lbl_backpack_status.pack(side=tk.LEFT)

        self.attunement_label = tk.Label(inv_row2, text=_t("sheet_attunement_count", count=0), font=FONT_BOLD, fg=ACCENT_BLUE, bg=BG_COLOR)
        self.attunement_label.pack(side=tk.RIGHT, padx=(4, 0))
        ToolTip(self.attunement_label, "Oggetti Magici Sintonizzati (Regola 5e: Massimo 3 oggetti attivi contemporaneamente, fino a 6 per Artefice)")

        self.lbl_attunement_status = tk.Label(inv_bar, text="", font=FONT_SMALL, fg=ACCENT_GOLD, bg=BG_COLOR, anchor="w", wraplength=380)
        self.lbl_attunement_status.pack(fill=tk.X, pady=(1, 0))

        # 2b. Barra Filtro Contenitori (griglia 3x2 per zero clipping orizzontale)
        self.container_filter_bar = tk.Frame(parent_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=5, pady=4)
        self.container_filter_bar.pack(fill=tk.X, padx=4, pady=(2, 3))

        self.lbl_container_filter = tk.Label(self.container_filter_bar, text=_t("container_filter_label"), font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, anchor="w")
        self.lbl_container_filter.pack(fill=tk.X, padx=2, pady=(0, 2))

        c_filter_grid = tk.Frame(self.container_filter_bar, bg=SURFACE_COLOR_ALT)
        c_filter_grid.pack(fill=tk.X)
        for col_cf in range(3):
            c_filter_grid.columnconfigure(col_cf, weight=1, uniform="cf")

        self.container_filter_btns = {}
        filters_def = [
            ("all", _t("container_filter_all") if get_language() == "it" else "📦 All"),
            ("backpack", _t("container_backpack")),
            ("equipped", _t("container_equipped")),
            ("bag_of_holding", _t("container_bag_of_holding")),
            ("haversack", _t("container_haversack")),
            ("mount", _t("container_mount")),
        ]
        for idx_f, (f_key, f_label) in enumerate(filters_def):
            b = ttk.Button(c_filter_grid, text=f_label, command=lambda k=f_key: self.set_container_filter(k), style="Slot.TButton")
            b.grid(row=idx_f // 3, column=idx_f % 3, sticky="ew", padx=2, pady=1)
            self.container_filter_btns[f_key] = b

        self.container_info_lbl = tk.Label(self.container_filter_bar, text="", font=FONT_SMALL, fg=ACCENT_GOLD, bg=SURFACE_COLOR_ALT, anchor="w", wraplength=380, justify=tk.LEFT)
        self.container_info_lbl.pack(fill=tk.X, padx=2, pady=(2, 0))

        # 4. Barra Inferiore (Peso, Capacità di Carico e Pulsanti) - impaccata PRIMA di list_frame con side=BOTTOM così resta sempre visibile!
        bottom_frame = tk.Frame(parent_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=5)
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=4, pady=3)

        weight_row = tk.Frame(bottom_frame, bg=SURFACE_COLOR_ALT)
        weight_row.pack(fill=tk.X, pady=(0, 3))

        self.weight_label = tk.Label(weight_row, text=_t("sheet_total_weight", current="0.0", max="150"), font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR_ALT)
        self.weight_label.pack(side=tk.LEFT)

        self.weight_bar = ttk.Progressbar(weight_row, length=120, mode='determinate')
        self.weight_bar.pack(side=tk.RIGHT, padx=4)

        self.weight_details_lbl = tk.Label(bottom_frame, text="", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, anchor="w", wraplength=380)
        self.weight_details_lbl.pack(fill=tk.X, pady=(1, 2))

        btn_bar = tk.Frame(bottom_frame, bg=SURFACE_COLOR_ALT)
        btn_bar.pack(fill=tk.X, pady=(2, 0))
        for col_b in range(3):
            btn_bar.columnconfigure(col_b, weight=1)

        comp_btn_txt = _t("sheet_search_compendium") if self.is_connected else f"{_t('sheet_search_compendium')} 🔒"
        compendium_btn = ttk.Button(btn_bar, text=comp_btn_txt, command=self.open_inventory_compendium)
        compendium_btn.grid(row=0, column=0, sticky="ew", padx=2)
        comp_tip = "Cerca un oggetto nel compendio e invia richiesta al DM" if self.is_connected else "L'aggiunta di oggetti richiede l'approvazione del Master in sessione"
        ToolTip(compendium_btn, comp_tip)

        custom_btn_txt = _t("sheet_add_custom_item") if self.is_connected else f"{_t('sheet_add_custom_item')} 🔒"
        custom_btn = ttk.Button(btn_bar, text=custom_btn_txt, command=self.open_custom_item_dialog)
        custom_btn.grid(row=0, column=1, sticky="ew", padx=2)
        custom_tip = "Crea un oggetto personalizzato e invia richiesta al DM" if self.is_connected else "L'aggiunta di oggetti richiede l'approvazione del Master in sessione"
        ToolTip(custom_btn, custom_tip)

        btn_give_gold = ttk.Button(btn_bar, text=_t("sheet_give_gold_btn"), command=self.on_give_gold_click, style="Gold.TButton")
        btn_give_gold.grid(row=0, column=2, sticky="ew", padx=2)

        # 3. Lista Griglia Slot (Canvas Dark con auto-stretch e zero bordi bianchi)
        list_frame = tk.Frame(parent_frame, bg=BG_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=2)

        canvas = tk.Canvas(list_frame, bg=BG_COLOR, highlightthickness=0, width=280, height=130)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=BG_COLOR)

        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        def _on_canvas_resize(e):
            canvas.itemconfig(canvas_window, width=e.width)
        canvas.bind("<Configure>", _on_canvas_resize)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._inv_canvas = canvas
        if hasattr(self, "_scroll_canvases"):
            self._scroll_canvases.insert(0, canvas)

        # Intestazione Colonne
        hdr_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR_ALT, padx=4, pady=3)
        hdr_frame.pack(fill=tk.X, padx=2, pady=(0, 2))

        tk.Label(hdr_frame, text="#", font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, width=3).pack(side=tk.LEFT)
        tk.Label(hdr_frame, text="Cont.", font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, width=4).pack(side=tk.LEFT, padx=(2, 2))
        tk.Label(hdr_frame, text=_t("sheet_item"), font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT).pack(side=tk.LEFT, padx=6, expand=True, fill=tk.X)
        tk.Label(hdr_frame, text="🔮 " + _t("sheet_attunement"), font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, width=8).pack(side=tk.RIGHT, padx=4)
        tk.Label(hdr_frame, text=_t("sheet_weight_col"), font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, width=10).pack(side=tk.RIGHT, padx=4)
        tk.Label(hdr_frame, text="Spendi", font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR_ALT, width=5).pack(side=tk.RIGHT, padx=4)

        self.inv_scrollable_frame = scrollable_frame
        self.inventory_row_frames = []
        self.inventory_buttons = []
        self.container_quick_buttons = []
        self.spend_buttons = []
        self.weight_vars = []
        self.attuned_vars = []

        initial_slots = max(25, len(getattr(self.character, "inventory_grid", []) or []))
        for i in range(initial_slots):
            self._create_inventory_slot_row(i)

    def _create_inventory_slot_row(self, i: int):
        scrollable_frame = getattr(self, "inv_scrollable_frame", None)
        if not scrollable_frame:
            return
        row_bg = SURFACE_COLOR if (i % 2 == 0) else SURFACE_COLOR_ALT
        row_frame = tk.Frame(scrollable_frame, bg=row_bg, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=2)
        row_frame.pack(fill=tk.X, padx=2, pady=1)
        self.inventory_row_frames.append(row_frame)

        lbl_idx = tk.Label(row_frame, text=f"#{i+1:02d}", font=FONT_SMALL, fg=TEXT_MUTED, bg=row_bg, width=3)
        lbl_idx.pack(side=tk.LEFT, padx=(2, 2))

        btn_c = tk.Button(row_frame, text="🎒", font=("Segoe UI Emoji", 10), relief=tk.FLAT, bd=0, bg=row_bg, fg=TEXT_COLOR, activebackground=BORDER_COLOR, width=3)
        btn_c.pack(side=tk.LEFT, padx=(0, 2))
        btn_c.config(command=lambda idx=i, b=btn_c: self.open_quick_container_picker(idx, b))
        ToolTip(btn_c, "Sposta rapidamente questo oggetto in un altro contenitore (Zaino, Addosso, Borsa Conservante, ecc.)")
        self.container_quick_buttons.append(btn_c)

        btn = ttk.Button(row_frame, text=_t("sheet_empty_slot_desc"), command=lambda idx=i: self.on_inventory_click(idx), style="Slot.TButton")
        btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        btn.bind("<Button-3>", lambda e, idx=i: self.show_container_context_menu(e, idx))
        row_frame.bind("<Button-3>", lambda e, idx=i: self.show_container_context_menu(e, idx))
        self.inventory_buttons.append(btn)

        btn_spend = ttk.Button(row_frame, text="-1", width=4, style="Small.TButton", command=lambda idx=i: self.on_quick_spend_or_open_click(idx))
        btn_spend.pack(side=tk.RIGHT, padx=2)
        self.spend_buttons.append(btn_spend)

        w_frame = tk.Frame(row_frame, bg=row_bg)
        w_frame.pack(side=tk.RIGHT, padx=4)
        w_var = tk.DoubleVar(value=0.0)
        def _on_weight_var_changed(*_args):
            if getattr(self, "_loading_data", False) or getattr(self, "_suppress_weight_sync", False):
                return
            self.calculate_total_weight()
        w_var.trace_add("write", _on_weight_var_changed)
        w_entry = ttk.Entry(w_frame, textvariable=w_var, width=5, justify="center")
        w_entry.pack(side=tk.LEFT)
        tk.Label(w_frame, text="lbs", font=FONT_SMALL, fg=TEXT_MUTED, bg=row_bg).pack(side=tk.LEFT, padx=1)
        self.weight_vars.append(w_var)

        a_frame = tk.Frame(row_frame, bg=row_bg)
        a_frame.pack(side=tk.RIGHT, padx=4)
        a_var = tk.BooleanVar(value=False)
        def _on_attune_var_changed(*_args, idx=i):
            if getattr(self, "_loading_data", False) or getattr(self, "_checking_attunement", False):
                return
            self.check_attunement(idx)
        a_var.trace_add("write", _on_attune_var_changed)
        cb = ttk.Checkbutton(a_frame, variable=a_var)
        cb.pack(side=tk.LEFT)
        self.attuned_vars.append(a_var)
        ToolTip(cb, "Sintonizza questo oggetto magico (Max 3 contemporaneamente, fino a 6 Artefice)")

    def sync_inventory_coins_to_currency(self):
        """
        Rileva le monete presenti come oggetti nella griglia inventario (es. kit iniziali,
        monete d'oro, sacche di monete) e garantisce che vengano riportate
        nella tabella superiore delle valute (character.currency / MR, MA, ME, MO, MP).
        """
        if not hasattr(self.character, "currency") or not isinstance(self.character.currency, dict):
            self.character.currency = {"MR": 0, "MA": 0, "ME": 0, "MO": 0, "MP": 0}
            
        for k in ["MR", "MA", "ME", "MO", "MP"]:
            if k not in self.character.currency:
                self.character.currency[k] = 0

        grid = getattr(self.character, "inventory_grid", [])
        if not isinstance(grid, list):
            return

        inv_coins = {"MR": 0, "MA": 0, "ME": 0, "MO": 0, "MP": 0}
        has_coin_items = False
        
        for it in grid:
            if not it or not isinstance(it, dict):
                continue
            if it.get("_coins_synced"):
                continue
            nm = it.get("name", "").strip().lower()
            itype = str(it.get("type", "")).strip().lower()
            desc = str(it.get("desc", "")).strip().lower()
            
            is_coin = (
                (itype in ["valuta", "currency", "moneta", "monete"])
                or ("monet" in nm)
                or ("borsello" in nm)
                or ("borsa di monete" in nm)
                or ("borsa con monete" in nm)
            )
            if not is_coin:
                continue
                
            full_text = f"{nm} {desc}"
            has_coin_items = True
            
            # 1. Ricerca quantitativi espliciti menzionati nel testo (es. "50 MA e 5 MP")
            found_any_explicit = False
            for c_code, pat in [
                ("MP", r"(\d+)\s*(?:mp|pp|monete d'platino|platino)"),
                ("ME", r"(\d+)\s*(?:me|ep|monete d'electrum|electrum|electro)"),
                ("MA", r"(\d+)\s*(?:ma|sp|monete d'argento|argento)"),
                ("MR", r"(\d+)\s*(?:mr|cp|monete di rame|rame)"),
                ("MO", r"(\d+)\s*(?:mo|gp|monete d'oro|oro)")
            ]:
                m = re.search(pat, full_text, re.IGNORECASE)
                if m:
                    inv_coins[c_code] += int(m.group(1))
                    found_any_explicit = True
                    
            # 2. Se non ci sono pattern espliciti, usa la quantita dell'oggetto e deduci il tipo di moneta
            if not found_any_explicit:
                qty = it.get("qty", 1)
                coin_type = "MO"
                if re.search(r"\b(?:platino|pp)\b", full_text, re.IGNORECASE) or re.search(r"\bmp\b", nm, re.IGNORECASE):
                    coin_type = "MP"
                elif re.search(r"\b(?:electrum|electro|ep)\b", full_text, re.IGNORECASE) or re.search(r"\bme\b", nm, re.IGNORECASE):
                    coin_type = "ME"
                elif re.search(r"\b(?:argento|sp)\b", full_text, re.IGNORECASE) or re.search(r"\bma\b", nm, re.IGNORECASE):
                    coin_type = "MA"
                elif re.search(r"\b(?:rame|cp)\b", full_text, re.IGNORECASE) or re.search(r"\bmr\b", nm, re.IGNORECASE):
                    coin_type = "MR"
                inv_coins[coin_type] += qty
            it["_coins_synced"] = True

        if has_coin_items:
            for c_code, c_amount in inv_coins.items():
                if c_amount > 0:
                    cur_bal = int(self.character.currency.get(c_code, 0) or 0)
                    self.character.currency[c_code] = cur_bal + c_amount
                    if hasattr(self, "currency_vars") and c_code in self.currency_vars:
                        self.currency_vars[c_code].set(self.character.currency[c_code])
    def update_currency_total(self, *args):
        InventoryPanel.update_currency_total(self)

    def open_request_currency_dialog(self):
        if not self.is_connected:
            return
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(_t("title_request_currency"))
        win.minsize(380, 320)
        
        body = tk.Frame(win, bg=SURFACE_COLOR, padx=16, pady=14)
        body.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(body, text=f"🤝 {_t('title_request_currency')}", font=FONT_TITLE, fg=ACCENT_GOLD, bg=SURFACE_COLOR).pack(anchor="w", pady=(0, 10))
        
        tk.Label(body, text=_t("lbl_request_coin"), font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        coin_opts = ["MO (Oro / Gold)", "MA (Argento / Silver)", "MR (Rame / Copper)", "ME (Electrum)", "MP (Platino / Platinum)"]
        coin_combo = ttk.Combobox(body, values=coin_opts, state="readonly")
        coin_combo.set(coin_opts[0])
        coin_combo.pack(fill=tk.X, pady=(0, 8))
        
        tk.Label(body, text=_t("lbl_request_amount"), font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        amount_var = tk.IntVar(value=10)
        amt_entry = ttk.Entry(body, textvariable=amount_var, width=10, justify="center")
        amt_entry.pack(anchor="w", pady=(0, 8))
        
        tk.Label(body, text=_t("lbl_request_reason"), font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        reason_text = tk.Text(body, height=3, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD, highlightbackground=BORDER_COLOR, highlightthickness=1)
        reason_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        def submit_request():
            try:
                amt = int(amount_var.get())
            except (ValueError, tk.TclError):
                amt = 0
            if amt <= 0:
                messagebox.showwarning("Quantità Non Valida", "Inserisci una quantità positiva di monete.", parent=win)
                return
            
            sel = coin_combo.get()
            coin_code = "MO"
            if "MA" in sel: coin_code = "MA"
            elif "MR" in sel: coin_code = "MR"
            elif "ME" in sel: coin_code = "ME"
            elif "MP" in sel: coin_code = "MP"
            
            reason_val = reason_text.get("1.0", tk.END).strip()
            
            if self.request_currency_callback:
                self.request_currency_callback(coin_code, amt, reason_val)
            
            win.destroy()
            messagebox.showinfo("Richiesta Inviata", _t("msg_request_currency_sent", amount=amt, coin=coin_code), parent=self)
            
        btn_box = tk.Frame(body, bg=SURFACE_COLOR)
        btn_box.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(btn_box, text="Invia Richiesta al Master", command=submit_request, style="Gold.TButton").pack(side=tk.RIGHT, padx=4)
        ttk.Button(btn_box, text="Annulla", command=win.destroy).pack(side=tk.RIGHT, padx=4)

    def calculate_total_weight(self):
        InventoryPanel.calculate_total_weight(self)

    def check_attunement(self, changed_idx=None):
        if not hasattr(self, 'attuned_vars'):
            return
        if getattr(self, "_checking_attunement", False):
            return
        self._checking_attunement = True
        try:
            attuned_count = sum(1 for var in self.attuned_vars if var.get())

            # Massimo sintonizzazioni (Regola 5e: standard 3, fino a 6 per Artefice in base al livello di classe)
            from common.dnd5e_tables import entity_get_class_level
            art_lvl = entity_get_class_level(self.character, "artefice", "artificer") if hasattr(self, "character") else 0
            max_attune = 6 if art_lvl >= 18 else (5 if art_lvl >= 14 else (4 if art_lvl >= 10 else 3))

            if changed_idx is not None and 0 <= changed_idx < len(self.attuned_vars):
                if not self.attuned_vars[changed_idx].get() and hasattr(self.character, "inventory_grid") and changed_idx < len(self.character.inventory_grid):
                    cur_it = self.character.inventory_grid[changed_idx]
                    if isinstance(cur_it, dict) and cur_it.get("attuned", False):
                        from common.item_modifiers import can_unattune_item
                        ok_un, reason_un = can_unattune_item(cur_it)
                        if not ok_un:
                            messagebox.showwarning("Oggetto Maledetto", reason_un, parent=self)
                            self.attuned_vars[changed_idx].set(True)
                            return

            if changed_idx is not None and 0 <= changed_idx < len(self.attuned_vars) and self.attuned_vars[changed_idx].get():
                if hasattr(self, "character") and 0 <= changed_idx < len(getattr(self.character, "inventory_grid", [])):
                    cand_it = self.character.inventory_grid[changed_idx]
                    if isinstance(cand_it, dict):
                        from common.feats_and_classes import check_attunement_prerequisites
                        ok_pr, reason_pr = check_attunement_prerequisites(self.character, cand_it)
                        if not ok_pr:
                            messagebox.showwarning("Prerequisiti di Sintonia", reason_pr, parent=self)
                            self.attuned_vars[changed_idx].set(False)
                            return
                if hasattr(self.character, "inventory_grid") and changed_idx < len(self.character.inventory_grid):
                    cur_it = self.character.inventory_grid[changed_idx]
                    cur_name = str(cur_it.get("name", "")).strip().lower() if isinstance(cur_it, dict) else ""
                    if cur_name:
                        for idx_i, var_i in enumerate(self.attuned_vars):
                            if idx_i != changed_idx and var_i.get() and idx_i < len(self.character.inventory_grid):
                                other_it = self.character.inventory_grid[idx_i]
                                other_name = str(other_it.get("name", "")).strip().lower() if isinstance(other_it, dict) else ""
                                if other_name == cur_name:
                                    messagebox.showwarning("Sintonia Duplicata", "Secondo le regole D&D 5e (PHB p. 138), una creatura non può sintonizzarsi con più di una copia dello stesso oggetto magico!", parent=self)
                                    self.attuned_vars[changed_idx].set(False)
                                    return

            if hasattr(self, 'attunement_label'):
                color = ACCENT_RED if attuned_count > max_attune else (ACCENT_GOLD if attuned_count == max_attune else ACCENT_BLUE)
                self.attunement_label.config(
                    text=f"🔮 Sintonizzati: {attuned_count}/{max_attune}",
                    fg=color
                )
            if attuned_count > max_attune and changed_idx is not None:
                messagebox.showwarning("Sintonia", f"Non puoi sintonizzarti con più di {max_attune} oggetti contemporaneamente!", parent=self)
                self.attuned_vars[changed_idx].set(False)
                return

            if hasattr(self.character, "inventory_grid"):
                for i, var in enumerate(self.attuned_vars):
                    if i < len(self.character.inventory_grid) and isinstance(self.character.inventory_grid[i], dict):
                        self.character.inventory_grid[i]["attuned"] = var.get()

            self.recalculate_and_refresh_derived_stats()
        finally:
            self._checking_attunement = False

    def recalculate_and_refresh_derived_stats(self, force_ac_recalc: bool = False):
        """Ricalcola ed aggiorna in tempo reale tutti i parametri derivati dagli oggetti (CA, Statistiche, TS, Armi, Magia)."""
        if not hasattr(self, "character") or not self.character:
            return

        is_loading = getattr(self, "_loading_data", False)

        # 1. Ricalcolo CA
        mods = getattr(self.character, "get_item_modifiers", lambda: {})()
        has_defense_items = (
            mods.get("equipped_armor") is not None or
            mods.get("has_shield", False) or
            mods.get("bonus_ac", 0) != 0 or
            mods.get("special_ac_base") is not None
        )
        if getattr(self, "is_connected", False) and is_loading and not force_ac_recalc:
            if hasattr(self, "ac_var"):
                from common.srd_offline import normalize_ac_value
                self.ac_var.set(normalize_ac_value(getattr(self.character, "ac", 10)))
        elif getattr(self, "is_connected", False) and not force_ac_recalc and hasattr(self, "_baseline_equip_ac"):
            from common.item_modifiers import compute_effective_ac
            curr_eq_ac = compute_effective_ac(self.character, mods)
            if curr_eq_ac != self._baseline_equip_ac and hasattr(self.character, "recalculate_ac"):
                new_ac = self.character.recalculate_ac()
                self._baseline_equip_ac = curr_eq_ac
                if hasattr(self, "ac_var"):
                    self.ac_var.set(new_ac)
            elif hasattr(self, "ac_var"):
                from common.srd_offline import normalize_ac_value
                self.ac_var.set(normalize_ac_value(getattr(self.character, "ac", 10)))
        elif has_defense_items or force_ac_recalc or not is_loading:
            if hasattr(self.character, "recalculate_ac"):
                new_ac = self.character.recalculate_ac()
                if hasattr(self, "ac_var"):
                    self.ac_var.set(new_ac)
        elif hasattr(self, "ac_var"):
            self.ac_var.set(getattr(self.character, "ac", 10))

        # 2. Aggiornamento etichette modificatori attributi
        if hasattr(self, "attr_vars") and hasattr(self, "attr_mod_labels"):
            for attr, var in self.attr_vars.items():
                eff_val = getattr(self.character, "get_effective_attribute", lambda a: var.get())(attr)
                eff_mod = (eff_val - 10) // 2
                mod_str = f"+{eff_mod}" if eff_mod >= 0 else str(eff_mod)
                if attr in self.attr_mod_labels:
                    try:
                        base_val = int(var.get())
                    except (ValueError, tk.TclError):
                        base_val = 10
                    lbl_mod = self.attr_mod_labels[attr]
                    if eff_val != base_val:
                        lbl_mod.config(text=f"{mod_str}★", fg=ACCENT_GOLD)
                        tip_msg = f"Modificatore magico effettivo: {mod_str} (Punteggio: {eff_val})"
                    else:
                        lbl_mod.config(text=mod_str, fg=TEXT_COLOR)
                        tip_msg = ""
                    if hasattr(lbl_mod, "_attr_tooltip") and lbl_mod._attr_tooltip:
                        lbl_mod._attr_tooltip.set_text(tip_msg)
                    elif tip_msg:
                        lbl_mod._attr_tooltip = ToolTip(lbl_mod, tip_msg)

        # 3. Tiri Salvezza & Abilità
        if hasattr(self, "update_save_modifiers"):
            self.update_save_modifiers()
        if hasattr(self, "update_skill_modifiers"):
            self.update_skill_modifiers()

        # 4. Scheda Armi (TxC e Danni con bonus e attributi effettivi)
        if hasattr(self, "refresh_weapons_list"):
            self.refresh_weapons_list()

        # 5. Statistiche Magiche (CD Incantesimi & Attacco Magico)
        if hasattr(self, "update_spell_stats"):
            self.update_spell_stats()

        # 6. Carico, Ingombro, Iniziativa e Velocità effettiva
        if hasattr(self, "calculate_total_weight"):
            self.calculate_total_weight()
        if hasattr(self, "init_var"):
            raw_init = getattr(self.character, "initiative", 0) or 0
            eff_init = self.character.get_initiative_bonus() if (raw_init == 0 and hasattr(self.character, "get_initiative_bonus")) else raw_init
            self.init_var.set(int(eff_init))
        if hasattr(self, "speed_var") and hasattr(self.character, "get_effective_speed"):
            eff_spd = self.character.get_effective_speed()
            self.speed_var.set(str(eff_spd))
        if hasattr(self, "_update_vitals_display"):
            self._update_vitals_display()

        # 7. Riepilogo Bonus Oggetti / Sintonia
        if hasattr(self, "lbl_attunement_status"):
            parts = []
            if hasattr(self.character, "get_item_modifiers"):
                mods = self.character.get_item_modifiers()
                if mods.get("bonus_ac", 0) > 0:
                    parts.append(f"+{mods['bonus_ac']} CA")
                if mods.get("bonus_saves", 0) > 0:
                    parts.append(f"+{mods['bonus_saves']} TS")
                for s, v in mods.get("set_stats", {}).items():
                    parts.append(f"{s}={v}")
                for s, v in mods.get("bonus_stats", {}).items():
                    parts.append(f"{s}+{v}")
                if mods.get("bonus_spell_dc", 0) > 0:
                    parts.append(f"+{mods['bonus_spell_dc']} CD")
                if mods.get("bonus_speed", 0) > 0:
                    parts.append(f"+{mods['bonus_speed']}ft Spd")
            elif hasattr(self.character, "get_attunement_bonuses"):
                b = self.character.get_attunement_bonuses()
                if b.get("bonus_ac", 0) > 0: parts.append(f"+{b['bonus_ac']} CA")
                if b.get("bonus_saves", 0) > 0: parts.append(f"+{b['bonus_saves']} TS")
                for s, v in b.get("set_stats", {}).items(): parts.append(f"{s}={v}")

            if parts:
                self.lbl_attunement_status.config(text=f"🔮 Bonus Attivi: {', '.join(parts)}")
            else:
                self.lbl_attunement_status.config(text="")

        # 8. Sincronizzazione automatica (solo per modifiche interattive, non in fase di caricamento iniziale)
        if not is_loading:
            self._safe_update_character()
            self._safe_save_characters()
            if getattr(self, "on_save_callback", None):
                try:
                    self.on_save_callback(self.character)
                except Exception:
                    pass
            elif getattr(self, "is_connected", False) and getattr(self, "network", None):
                try:
                    from common.protocol import make_update_stats_request, make_update_full_sheet_request
                    self.network.send(make_update_stats_request(
                        self.character.hp_current,
                        self.character.hp_max,
                        self.character.initiative,
                        getattr(self.character, "conditions", [])
                    ))
                    self.network.send(make_update_full_sheet_request(self.character.to_dict()))
                except Exception:
                    pass

    def update_spell_stats(self):
        SpellsPanel.update_spell_stats(self)

    def build_spells_tab(self, parent_frame):
        # Testata Statistiche Magiche D&D 5e RAW (CD Salvezza & Bonus Attacco Incantesimi - griglia 2x2 responsiva)
        stats_bar = tk.Frame(parent_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=4)
        stats_bar.pack(fill=tk.X, padx=4, pady=(4, 3))
        stats_bar.columnconfigure(0, weight=1)
        stats_bar.columnconfigure(1, weight=1)

        self.lbl_spell_stat = tk.Label(stats_bar, text="🔮 Caratteristica: INT (+0)", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR, anchor="w")
        self.lbl_spell_stat.grid(row=0, column=0, sticky="w", padx=4, pady=1)

        self.lbl_spell_dc = tk.Label(stats_bar, text="🎯 CD Salvezza: 10", font=FONT_BOLD, fg=ACCENT_BLUE, bg=SURFACE_COLOR, anchor="e")
        self.lbl_spell_dc.grid(row=0, column=1, sticky="e", padx=4, pady=1)

        self.lbl_spell_atk = tk.Label(stats_bar, text="⚔️ Attacco Magico: +2", font=FONT_BOLD, fg=ACCENT_GREEN, bg=SURFACE_COLOR, anchor="w")
        self.lbl_spell_atk.grid(row=1, column=0, sticky="w", padx=4, pady=1)

        self.lbl_spell_pb = tk.Label(stats_bar, text="⭐ Competenza: +2", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR, anchor="e")
        self.lbl_spell_pb.grid(row=1, column=1, sticky="e", padx=4, pady=1)

        slots_frame = ttk.LabelFrame(parent_frame, text=_t("sheet_spell_slots_header"))
        slots_frame.pack(fill=tk.X, padx=4, pady=4)
        slots_row = ttk.Frame(slots_frame)
        slots_row.pack(fill=tk.X)
        for col_s in range(5):
            slots_row.columnconfigure(col_s, weight=1)
        self.slot_vars = {}
        for i in range(1, 10):
            r_idx = 0 if i <= 5 else 1
            c_idx = (i - 1) if i <= 5 else (i - 6)
            lvl_frame = ttk.Frame(slots_row)
            lvl_frame.grid(row=r_idx, column=c_idx, padx=2, pady=2, sticky="ew")
            ttk.Label(lvl_frame, text=f"Lvl {i}").pack()
            sub_frame = ttk.Frame(lvl_frame)
            sub_frame.pack()
            massimi = tk.IntVar(value=0)
            usati = tk.IntVar(value=0)
            self.slot_vars[str(i)] = {"max": massimi, "current": usati}
            ttk.Entry(sub_frame, textvariable=massimi, width=2, justify="center", state="readonly").pack(side=tk.LEFT)
            ttk.Label(sub_frame, text="/").pack(side=tk.LEFT)
            ttk.Entry(sub_frame, textvariable=usati, width=2, justify="center").pack(side=tk.LEFT)

        self.pact_slots_row = ttk.Frame(slots_frame)
        self.lbl_pact_slots = ttk.Label(self.pact_slots_row, text="", font=FONT_BOLD, foreground="#9D4EDD")
        self.lbl_pact_slots.pack(side=tk.LEFT, padx=6, pady=(2, 0))

        list_frame = ttk.Frame(parent_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.spell_tree = ttk.Treeview(list_frame, columns=("Lvl", "Nome", "Tempo", "Raggio"), show="headings", height=6)
        self.spell_tree.heading("Lvl", text="Lvl", command=lambda: self.sort_spells("Lvl"))
        self.spell_tree.heading("Nome", text=_t("col_spell_name"))
        self.spell_tree.heading("Tempo", text=_t("col_casting_time"))
        self.spell_tree.heading("Raggio", text=_t("col_range"))
        self.spell_tree.column("Lvl", width=32, minwidth=28, anchor="center", stretch=False)
        self.spell_tree.column("Nome", width=130, minwidth=90)
        self.spell_tree.column("Tempo", width=70, minwidth=55)
        self.spell_tree.column("Raggio", width=70, minwidth=55)
        self.spell_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.spell_tree.bind("<Double-1>", lambda e: self.cast_spell())
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.spell_tree.yview)
        self.spell_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        btn_frame = ttk.Frame(parent_frame)
        btn_frame.pack(fill=tk.X, padx=4, pady=4)
        for col_sb in range(3):
            btn_frame.columnconfigure(col_sb, weight=1)
        add_spell_txt = "+ Richiedi Incantesimo" if self.is_connected else "+ Nuovo Incantesimo 🔒"
        btn_new_spell = ttk.Button(btn_frame, text=add_spell_txt, command=self.add_spell)
        add_spell_tip = "Crea un incantesimo custom e invialo al Master per approvazione" if self.is_connected else "L'aggiunta di incantesimi richiede l'approvazione del Master in sessione"
        ToolTip(btn_new_spell, add_spell_tip)
        srd_btn_txt = "📜 Richiedi Incantesimo (SRD)" if self.is_connected else "📜 Cerca Incantesimo (SRD)"
        srd_btn = ttk.Button(btn_frame, text=srd_btn_txt, command=self.search_spell_srd)
        tip_msg = "Cerca un incantesimo da SRD/Manuali e invialo al DM per approvazione" if self.is_connected else "Cerca e aggiungi un incantesimo dall'SRD o dai manuali al Grimorio"
        ToolTip(srd_btn, tip_msg)
        self.btn_remove_spell = ttk.Button(btn_frame, text=_t("remove"), command=self.remove_spell)
        self.btn_toggle_prepared = ttk.Button(btn_frame, text="✓ Prepara/Rimuovi", command=lambda: SpellsPanel.toggle_spell_prepared(self))
        self.btn_cast_spell = ttk.Button(btn_frame, text=_t("sheet_spellbook_cast_btn"), command=self.cast_spell)

        spell_btns = [btn_new_spell, srd_btn, self.btn_remove_spell, self.btn_toggle_prepared, self.btn_cast_spell]
        char_cls = str(getattr(self.character, "char_class", "")).lower()
        from common.spell_effects_engine import can_use_metamagic
        if any(k in char_cls for k in ("stregone", "sorcerer")) or can_use_metamagic(self.character):
            btn_font = ttk.Button(btn_frame, text="✨ Fonte di Magia", command=self.open_font_of_magic_dialog, style="Gold.TButton")
            spell_btns.append(btn_font)
        for idx_sb, sb_w in enumerate(spell_btns):
            sb_w.grid(row=idx_sb // 3, column=idx_sb % 3, sticky="ew", padx=2, pady=2)

    def sort_spells(self, col):
        SpellsPanel.sort_spells(self, col)

    def update_pact_slots_label(self):
        if not hasattr(self, "pact_slots_row") or not hasattr(self, "lbl_pact_slots"):
            return
        pact = getattr(self.character, "pact_slots", None)
        if isinstance(pact, dict) and int(pact.get("max", 0) or 0) > 0:
            self.lbl_pact_slots.config(
                text=f"🟣 Magia del Patto (Warlock - Riposo Breve): {pact.get('current', 0)}/{pact.get('max', 0)} slot di {pact.get('level', 1)}° liv."
            )
            self.pact_slots_row.pack(fill=tk.X)
        else:
            self.pact_slots_row.pack_forget()

    def sync_resources_from_character(self):
        """Sincronizza i widget locali di slot incantesimo, Patto e PF da self.character."""
        if not getattr(self, "character", None):
            return
        slots = getattr(self.character, "spell_slots", None)
        if isinstance(slots, dict):
            for lvl, vals in slots.items():
                l_key = str(lvl)
                if l_key in getattr(self, "slot_vars", {}):
                    try:
                        if isinstance(vals, dict):
                            self.slot_vars[l_key]["current"].set(int(vals.get("current", 0) or 0))
                            self.slot_vars[l_key]["max"].set(int(vals.get("max", 0) or 0))
                        elif isinstance(vals, (list, tuple)) and len(vals) >= 2:
                            self.slot_vars[l_key]["current"].set(int(vals[0] or 0))
                            self.slot_vars[l_key]["max"].set(int(vals[1] or 0))
                    except Exception:
                        pass
        try:
            self.update_pact_slots_label()
        except Exception:
            pass
        if hasattr(self, "hp_cur_var") and getattr(self.character, "hp_current", None) is not None:
            try:
                self.hp_cur_var.set(int(self.character.hp_current))
            except Exception:
                pass
        if hasattr(self, "hp_max_var") and getattr(self.character, "hp_max", None) is not None:
            try:
                self.hp_max_var.set(int(self.character.hp_max))
            except Exception:
                pass
        if hasattr(self, "ac_var"):
            try:
                from common.srd_offline import normalize_ac_value
                self.ac_var.set(normalize_ac_value(getattr(self.character, "ac", 10)))
            except Exception:
                pass
        if hasattr(self, "init_var"):
            try:
                raw_i = getattr(self.character, "initiative", 0) or 0
                eff_i = self.character.get_initiative_bonus() if (raw_i == 0 and hasattr(self.character, "get_initiative_bonus")) else raw_i
                self.init_var.set(int(eff_i))
            except Exception:
                pass
        if hasattr(self, "speed_var") and hasattr(self.character, "get_effective_speed"):
            try:
                self.speed_var.set(str(self.character.get_effective_speed()))
            except Exception:
                pass
        if hasattr(self, "update_inspiration_ui"):
            try:
                self.update_inspiration_ui()
            except Exception:
                pass
        if hasattr(self, "update_death_saves_ui"):
            try:
                self.update_death_saves_ui()
            except Exception:
                pass
        if isinstance(getattr(self.character, "currency", None), dict) and hasattr(self, "currency_vars"):
            for coin, var in self.currency_vars.items():
                try:
                    var.set(int(self.character.currency.get(coin, 0) or 0))
                except Exception:
                    pass
            if hasattr(self, "initial_currency"):
                self.initial_currency = dict(self.character.currency)
        if hasattr(self, "refresh_custom_resources_ui"):
            try:
                self.refresh_custom_resources_ui()
            except Exception:
                pass
        if hasattr(self, "refresh_inventory_grid"):
            prev_loading = getattr(self, "_loading_data", False)
            self._loading_data = True
            try:
                self.refresh_inventory_grid()
            except Exception:
                pass
            finally:
                self._loading_data = prev_loading
        if hasattr(self, "_update_vitals_display"):
            try:
                self._update_vitals_display()
            except Exception:
                pass
        try:
            from common.item_modifiers import compute_effective_ac
            self._baseline_equip_ac = compute_effective_ac(self.character)
        except Exception:
            pass

    def refresh_spell_list(self):
        SpellsPanel.refresh_spell_list(self)

    def add_spell(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi aggiungere incantesimi al Grimorio in modalità offline.\n\n"
                "L'apprendimento e l'aggiunta di nuovi incantesimi richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
        SpellEditorDialog(self)

    def remove_spell(self):
        sel = self.spell_tree.selection()
        if not sel: return
        idx = int(sel[0])
        sp = self.character.spellbook[idx]
        s_name = sp.get("name", "questo incantesimo")
        
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                f"Non puoi rimuovere '{s_name}' dal Grimorio in modalità offline.\n\n"
                "La rimozione di incantesimi richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
            
        if not getattr(self, "custom_spell_request_callback", None):
            messagebox.showwarning("Non Consentito", "In sessione multiplayer la rimozione di incantesimi richiede l'approvazione del Master.", parent=self)
            return
            
        if messagebox.askyesno(
            "Richiesta Rimozione al Master",
            f"Vuoi inviare la richiesta di rimozione per l'incantesimo '{s_name}' al Dungeon Master per approvazione?",
            parent=self
        ):
            sent = self.custom_spell_request_callback({"name": s_name, "level": sp.get("level", 0), "action": "remove"})
            if sent:
                messagebox.showinfo(
                    "Richiesta Inviata",
                    f"Richiesta di rimozione per '{s_name}' inviata al Master!\nL'incantesimo verrà rimosso dal tuo Grimorio una volta approvato.",
                    parent=self
                )

    def cast_spell(self):
        sel = self.spell_tree.selection()
        if not sel: return
        idx = int(sel[0])
        spell = self.character.spellbook[idx]
        
        msg = (f"INCANTESIMO: {spell.get('name', '')}\n"
               f"Livello: {spell.get('level', 0)}\n"
               f"Tempo: {spell.get('time', '')}\n"
               f"Raggio: {spell.get('range', '')}\n\n"
               f"Descrizione: {spell.get('desc', '')}")
        
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title("Dettagli Incantesimo")
        win.minsize(400, 400)
        
        txt = tk.Text(win, wrap=tk.WORD, bg="#1e1e1e", fg="white")
        txt.insert(tk.END, msg)
        txt.config(state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        base_lvl = int(spell.get('level', 0))
        upcast_var = tk.IntVar(value=max(1, base_lvl) if base_lvl > 0 else 0)
        ritual_var = tk.BooleanVar(value=False)
        use_pact_var = tk.BooleanVar(value=False)
        use_sp_var = tk.BooleanVar(value=(int(getattr(self.character, "spell_points_max", 0) or 0) > 0))
        meta_var = tk.StringVar(value="Nessuna")
        is_ritual_capable = SpellsPanel.is_ritual_spell(spell)
        caster_can_ritual = SpellsPanel.can_cast_as_ritual(self.character)
        pact = getattr(self.character, "pact_slots", None)
        has_pact_avail = isinstance(pact, dict) and int(pact.get("max", 0) or 0) > 0 and int(pact.get("level", 0) or 0) >= max(1, base_lvl)

        import re as _re
        raw_dmg_f = str(spell.get("damage_formula", "") or "").strip()
        if not raw_dmg_f:
            m_f = _re.search(r"\b(\d+d\d+(?:\s*[+-]\s*\d+)?)\b", str(spell.get("desc", "")))
            if m_f:
                raw_dmg_f = m_f.group(1).replace(" ", "")
        
        if base_lvl > 0:
            upcast_row = tk.Frame(win, bg="#1e1e1e")
            upcast_row.pack(fill=tk.X, padx=10, pady=(0, 4))
            tk.Label(upcast_row, text="⚡ Lancia a Livello (Upcasting):", font=FONT_BOLD, fg=ACCENT_GOLD, bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 6))
            
            levels_available = []
            for l in range(base_lvl, 10):
                l_str = str(l)
                cur_slots = 0
                if l_str in self.slot_vars:
                    cur_slots = self.slot_vars[l_str]["current"].get()
                levels_available.append(f"Livello {l} ({cur_slots} slot rimasti)")
                
            upcast_combo = ttk.Combobox(upcast_row, values=levels_available, state="readonly", width=26)
            upcast_combo.current(0)
            upcast_combo.pack(side=tk.LEFT)
            
            def on_upcast_change(e):
                sel_idx = upcast_combo.current()
                upcast_var.set(base_lvl + sel_idx)
            upcast_combo.bind("<<ComboboxSelected>>", on_upcast_change)

            ritual_row = tk.Frame(win, bg="#1e1e1e")
            ritual_row.pack(fill=tk.X, padx=10, pady=(0, 4))
            if is_ritual_capable and caster_can_ritual:
                ritual_lbl = "🕯️ Lancia come Rituale (+10 min, 0 slot consumati) [★ Consentito]"
                ttk.Checkbutton(ritual_row, text=ritual_lbl, variable=ritual_var).pack(side=tk.LEFT)
            elif is_ritual_capable:
                ritual_chk = ttk.Checkbutton(ritual_row, text="🕯️ Rituale [Classe/Talento privo di Lancio Rituale]", variable=ritual_var, state="disabled")
                ritual_chk.pack(side=tk.LEFT)
            else:
                ritual_chk = ttk.Checkbutton(ritual_row, text="🕯️ Rituale [Incantesimo non Rituale]", variable=ritual_var, state="disabled")
                ritual_chk.pack(side=tk.LEFT)

            if has_pact_avail:
                pact_row = tk.Frame(win, bg="#1e1e1e")
                pact_row.pack(fill=tk.X, padx=10, pady=(0, 4))
                ttk.Checkbutton(
                    pact_row,
                    text=f"🟣 Usa Slot Patto Warlock (Lv {pact.get('level', 1)}°, {pact.get('current', 0)}/{pact.get('max', 0)} rimasti)",
                    variable=use_pact_var,
                ).pack(side=tk.LEFT)

            if int(getattr(self.character, "spell_points_max", 0) or 0) > 0:
                sp_row = tk.Frame(win, bg="#1e1e1e")
                sp_row.pack(fill=tk.X, padx=10, pady=(0, 4))
                ttk.Checkbutton(
                    sp_row,
                    text=f"⚡ Usa Punti Incantesimo DMG ({getattr(self.character, 'spell_points_current', 0)}/{getattr(self.character, 'spell_points_max', 0)})",
                    variable=use_sp_var,
                ).pack(side=tk.LEFT)

        from common.spell_effects_engine import can_use_metamagic
        if can_use_metamagic(self.character):
            meta_row = tk.Frame(win, bg="#1e1e1e")
            meta_row.pack(fill=tk.X, padx=10, pady=(0, 6))
            tk.Label(meta_row, text="✨ Metamagia:", font=FONT_BOLD, fg=ACCENT_GOLD, bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 6))
            meta_choices = ["Nessuna", "Attento (1 PS)", "Distante (1 PS)", "Potenziato (1 PS)", "Esteso (1 PS)", "Rapido (2 PS)", "Celato (1 PS)", "Intensificato (3 PS)", "Raddoppiato (Lv PS)"]
            ttk.Combobox(meta_row, textvariable=meta_var, values=meta_choices, state="readonly", width=26).pack(side=tk.LEFT)

        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill=tk.X, pady=10)
        
        spell_stats = SpellsPanel.calculate_spell_stats(self.character, spell=spell) if hasattr(self, "character") else {"dc": 10, "attack_bonus": 2, "attack_str": "+2"}

        def do_cast():
            from common.feats_and_classes import check_spell_material_components, parse_spell_duration_rounds
            ok_mat, mat_consumed, mat_gp, mat_note = check_spell_material_components(self.character, spell)
            if not ok_mat:
                messagebox.showwarning("Componente Materiale Mancante", mat_note, parent=win)
                return

            lvl = int(spell.get('level', 0))
            is_ritual_cast = bool(lvl > 0 and ritual_var.get())
            cast_level = lvl if is_ritual_cast else (upcast_var.get() if lvl > 0 else 0)

            # Verifica Preparazione (PHB p. 201 / Mago Rituali p. 114)
            if lvl > 0 and SpellsPanel.spell_preparation_required(self.character) and spell.get("prepared", True) is False:
                from common.dnd5e_tables import entity_get_class_level
                cls_low = str(getattr(self.character, "char_class", "") or "").lower()
                is_wizard = ("mago" in cls_low or "wizard" in cls_low) or entity_get_class_level(self.character, "mago", "wizard") > 0
                wizard_ritual_ok = is_wizard and is_ritual_cast and is_ritual_capable and caster_can_ritual
                if not wizard_ritual_ok:
                    if not messagebox.askyesno("Incantesimo Non Preparato", f"'{spell.get('name', '')}' non è segnato come Preparato oggi (PHB).\nVuoi forzarne il lancio comunque (consenso DM)?", parent=win):
                        return

            # Sincronizza eventuali modifiche manuali su self.slot_vars prima del consumo
            if not hasattr(self.character, "spell_slots") or not isinstance(self.character.spell_slots, dict):
                self.character.spell_slots = {str(i): {"max": 0, "current": 0} for i in range(1, 10)}
            for l_k, v_dict in getattr(self, "slot_vars", {}).items():
                self.character.spell_slots.setdefault(l_k, {"max": 0, "current": 0})
                if isinstance(self.character.spell_slots[l_k], dict):
                    self.character.spell_slots[l_k]["current"] = v_dict["current"].get()
                    self.character.spell_slots[l_k]["max"] = v_dict["max"].get()

            meta_choice = "" if meta_var.get() == "Nessuna" else meta_var.get()
            ok_pre, err_pre = _prevalidate_client_spell_cast(
                self.character,
                spell,
                is_subtle=("celato" in meta_choice.lower() or "subtle" in meta_choice.lower()),
            )
            if not ok_pre:
                messagebox.showwarning("Lancio Impossibile", err_pre, parent=win)
                return
            ok_res, res_tags, err_res = SpellsPanel.execute_spell_resource_cost(
                self.character,
                spell,
                cast_level,
                is_ritual=is_ritual_cast,
                use_pact=bool(use_pact_var.get()),
                use_spell_points=bool(use_sp_var.get()),
                metamagic_key=meta_choice,
            )
            if not ok_res:
                if err_res.startswith("SLOT_EXHAUSTED:"):
                    req_l = err_res.split(":", 1)[1]
                    if not messagebox.askyesno("Slot Esauriti", f"Non hai più slot di livello {req_l}. Vuoi lanciarlo lo stesso?", parent=win):
                        return
                else:
                    messagebox.showwarning("Impossibile Lanciare", err_res, parent=win)
                    return

            # Aggiorna UI slot vars da self.character.spell_slots
            for l_k, v_dict in getattr(self, "slot_vars", {}).items():
                sl_o = self.character.spell_slots.get(l_k, {})
                if isinstance(sl_o, dict):
                    v_dict["current"].set(int(sl_o.get("current", 0) or 0))
                    v_dict["max"].set(int(sl_o.get("max", 0) or 0))

            mat_cons_note = ""
            if mat_consumed and float(mat_gp or 0) > 0:
                mat_cons_note = SpellsPanel.consume_material_component(self.character, spell, mat_gp)
                if hasattr(self, "refresh_inventory_grid"):
                    self.refresh_inventory_grid()

            desc_text = (str(spell.get('desc', '')) + " " + str(spell.get('duration', ''))).lower()
            requires_conc = ("concentrazione" in desc_text or "concentration" in desc_text)
            conc_info = ""
            if requires_conc:
                if not hasattr(self.character, "conditions") or not isinstance(self.character.conditions, list):
                    self.character.conditions = []
                if "Concentrazione" in self.character.conditions:
                    conc_info = f" [⚡ La precedente Concentrazione di {self.character.name} si interrompe per mantenere {spell.get('name', '')}!]"
                else:
                    self.character.conditions.append("Concentrazione")
                    conc_info = " [🧠 Concentrazione Attiva]"

            if getattr(self, "manager", None):
                self.manager.update_character(self.character)
                if hasattr(self.manager, 'save_characters'):
                    self.manager.save_characters()
            SpellsPanel.update_spell_stats(self)
            if hasattr(self, "update_pact_slots_label"):
                self.update_pact_slots_label()
            if hasattr(self, "_capture_initial_state"):
                self._capture_initial_state()
            if hasattr(self, "on_save_callback") and self.on_save_callback:
                try: self.on_save_callback(self.character)
                except Exception: pass

            if self.roll_callback:
                upcast_info = ""
                if not is_ritual_cast and cast_level > lvl and raw_dmg_f:
                    scaled_f = SpellsPanel.scale_spell_formula_for_upcast(raw_dmg_f, lvl, cast_level, spell.get("name", ""))
                    upcast_info = f" (Formula Scalata: {scaled_f})"
                stats_tag = f" [CD Incantesimi: {spell_stats.get('dc', 10)} | Attacco Magico: {spell_stats.get('attack_str', '+2')}]"
                dur_r = parse_spell_duration_rounds(str(spell.get("duration", "") or ""))
                if any("Esteso" in t for t in res_tags) and dur_r:
                    dur_r = min(14400, dur_r * 2)
                dur_tag = f" [⏳ Durata: ~{dur_r} round]" if dur_r and dur_r > 0 else ""
                meta_act = getattr(self.character, "active_metamagic", None)
                meta_tag = ""
                if meta_act:
                    meta_tag = f" [✨ Metamagia: {meta_act.upper()}]"
                    self.character.active_metamagic = None
                tags_txt = (" " + " ".join(f"[{t}]" for t in res_tags)) if res_tags else ""
                chat_msg = f"{self.character.name} lancia {spell.get('name', '')}{upcast_info}!{stats_tag}{conc_info}{dur_tag}{meta_tag}{tags_txt}{mat_note}{mat_cons_note}"
                self.roll_callback("0d0", chat_msg)
            if getattr(self, "cast_spell_callback", None):
                cost_type = _get_spell_action_cost_type(spell, meta_choice)
                try:
                    self.cast_spell_callback(
                        spell.get("name", ""),
                        spell_lvl=lvl,
                        slot_level=cast_level,
                        cast_mode=meta_choice or "slot",
                        is_ritual=is_ritual_cast,
                        concentration=requires_conc,
                        action_cost_type=cost_type,
                        spell_data=spell,
                        request_id=uuid.uuid4().hex[:12],
                    )
                except Exception:
                    pass
            win.destroy()

            
        def do_attack():
            from common.feats_and_classes import check_spell_material_components
            ok_mat, mat_consumed, mat_gp, mat_note = check_spell_material_components(self.character, spell)
            if not ok_mat:
                messagebox.showwarning("Componente Materiale Mancante", mat_note, parent=win)
                return

            lvl = int(spell.get('level', 0) or 0)
            is_ritual_cast = bool(lvl > 0 and ritual_var.get())
            eff_cast_lvl = lvl if is_ritual_cast else (upcast_var.get() if lvl > 0 else 0)
            meta_choice = "" if meta_var.get() == "Nessuna" else meta_var.get()
            cost_type = _get_spell_action_cost_type(spell, meta_choice)
            ok_pre, err_pre = _prevalidate_client_spell_cast(
                self.character,
                spell,
                is_subtle=("celato" in meta_choice.lower() or "subtle" in meta_choice.lower()),
            )
            if not ok_pre:
                messagebox.showwarning("Lancio Impossibile", err_pre, parent=win)
                return

            if lvl > 0 and SpellsPanel.spell_preparation_required(self.character) and spell.get("prepared", True) is False:
                from common.dnd5e_tables import entity_get_class_level
                cls_low = str(getattr(self.character, "char_class", "") or "").lower()
                is_wizard = ("mago" in cls_low or "wizard" in cls_low) or entity_get_class_level(self.character, "mago", "wizard") > 0
                wizard_ritual_ok = is_wizard and is_ritual_cast and is_ritual_capable and caster_can_ritual
                if not wizard_ritual_ok:
                    if not messagebox.askyesno("Incantesimo Non Preparato", f"'{spell.get('name', '')}' non è segnato come Preparato oggi (PHB).\nVuoi forzarne il lancio comunque (consenso DM)?", parent=win):
                        return

            default_hit = str(spell_stats.get("attack_bonus", 0))
            hit_bonus_str = tk.simpledialog.askstring("Bonus Colpire", "Inserisci bonus per colpire (es. 5):", initialvalue=default_hit, parent=win)
            if hit_bonus_str is None: return
            try: hit_bonus = int(hit_bonus_str)
            except (ValueError, TypeError): hit_bonus = int(spell_stats.get("attack_bonus", 0))
            
            if base_lvl == 0 and raw_dmg_f:
                char_lvl = int(getattr(self.character, "level", 1) or 1)
                default_dmg = SpellsPanel.scale_cantrip_formula(raw_dmg_f, char_lvl, spell.get("name", ""))
            else:
                default_dmg = SpellsPanel.scale_spell_formula_for_upcast(raw_dmg_f, base_lvl, eff_cast_lvl, spell.get("name", "")) if raw_dmg_f else ""
            dmg_str = tk.simpledialog.askstring("Danno", "Inserisci formula danno (es. 1d8+3):", initialvalue=default_dmg, parent=win)
            if not dmg_str: return

            if not hasattr(self.character, "spell_slots") or not isinstance(self.character.spell_slots, dict):
                self.character.spell_slots = {str(i): {"max": 0, "current": 0} for i in range(1, 10)}
            for l_k, v_dict in getattr(self, "slot_vars", {}).items():
                self.character.spell_slots.setdefault(l_k, {"max": 0, "current": 0})
                if isinstance(self.character.spell_slots[l_k], dict):
                    self.character.spell_slots[l_k]["current"] = v_dict["current"].get()
                    self.character.spell_slots[l_k]["max"] = v_dict["max"].get()

            ok_res, _res_tags, err_res = SpellsPanel.execute_spell_resource_cost(
                self.character,
                spell,
                eff_cast_lvl,
                is_ritual=is_ritual_cast,
                use_pact=bool(use_pact_var.get()),
                use_spell_points=bool(use_sp_var.get()),
                metamagic_key=meta_choice,
            )
            if not ok_res:
                if err_res.startswith("SLOT_EXHAUSTED:"):
                    req_l = err_res.split(":", 1)[1]
                    if not messagebox.askyesno("Slot Esauriti", f"Non hai più slot di livello {req_l}. Vuoi lanciarlo lo stesso?", parent=win):
                        return
                else:
                    messagebox.showwarning("Impossibile Lanciare", err_res, parent=win)
                    return

            for l_k, v_dict in getattr(self, "slot_vars", {}).items():
                sl_o = self.character.spell_slots.get(l_k, {})
                if isinstance(sl_o, dict):
                    v_dict["current"].set(int(sl_o.get("current", 0) or 0))
                    v_dict["max"].set(int(sl_o.get("max", 0) or 0))

            if mat_consumed and float(mat_gp or 0) > 0:
                SpellsPanel.consume_material_component(self.character, spell, mat_gp)
                if hasattr(self, "refresh_inventory_grid"):
                    self.refresh_inventory_grid()

            desc_text = (str(spell.get('desc', '')) + " " + str(spell.get('duration', ''))).lower()
            requires_conc = ("concentrazione" in desc_text or "concentration" in desc_text)
            if requires_conc:
                if not hasattr(self.character, "conditions") or not isinstance(self.character.conditions, list):
                    self.character.conditions = []
                if "Concentrazione" not in self.character.conditions:
                    self.character.conditions.append("Concentrazione")

            if getattr(self, "manager", None):
                self.manager.update_character(self.character)
                if hasattr(self.manager, "save_characters"):
                    self.manager.save_characters()
            SpellsPanel.update_spell_stats(self)
            if hasattr(self, "update_pact_slots_label"):
                self.update_pact_slots_label()
            if hasattr(self, "_capture_initial_state"):
                self._capture_initial_state()
            if hasattr(self, "on_save_callback") and self.on_save_callback:
                try: self.on_save_callback(self.character)
                except Exception: pass

            s_low_name = str(spell.get("name", "") or "").lower()
            is_special_multi = any(k in s_low_name for k in ("dardo incantato", "magic missile", "raggio rovente", "scorching ray", "deflagrazione", "eldritch blast"))
            if is_special_multi and getattr(self, "cast_spell_callback", None):
                try:
                    self.cast_spell_callback(
                        spell.get("name", ""),
                        spell_lvl=lvl,
                        slot_level=eff_cast_lvl,
                        cast_mode=meta_choice or "slot",
                        is_ritual=is_ritual_cast,
                        concentration=requires_conc,
                        action_cost_type=cost_type,
                        spell_data=spell,
                        hit_bonus=hit_bonus,
                        request_id=uuid.uuid4().hex[:12],
                    )
                except Exception:
                    pass
            elif getattr(self, 'attack_callback', None):
                self.attack_callback(
                    spell.get('name', ''),
                    hit_bonus,
                    dmg_str,
                    is_spell=True,
                    spell_level=eff_cast_lvl,
                    is_bonus_action=(cost_type == "bonus"),
                    is_reaction=(cost_type == "reaction"),
                )
            elif getattr(self, 'roll_callback', None):
                sign = f"+{hit_bonus}" if hit_bonus >= 0 else str(hit_bonus)
                self.roll_callback(f"1d20{sign}", f"Attacco Incantesimo {spell.get('name', '')} (Danno: {dmg_str})")
            win.destroy()

        ttk.Button(btn_frame, text="Lancia in Chat", command=do_cast).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Attacca Bersaglio", command=do_attack, style="Danger.TButton").pack(side=tk.LEFT, padx=10)

    def _handle_found_spell(self, name, level, time, rng, desc):
        spell_dict = {
            "name": name,
            "level": level,
            "time": time,
            "range": rng,
            "desc": desc
        }
        if self.is_connected:
            if not getattr(self, "custom_spell_request_callback", None):
                messagebox.showwarning("Non Consentito", "In sessione multiplayer non puoi aggiungere autonomamente incantesimi al Grimorio. Richiedi l'aggiunta al Master.", parent=self)
                return
            if messagebox.askyesno(
                "Richiesta Approvazione al Master",
                f"★ {name} (Livello {level})\nTempo: {time} | Gittata: {rng}\n\n"
                f"⚠️ Sei connesso a una sessione multiplayer: non puoi aggiungere incantesimi direttamente al Grimorio senza il permesso del Master.\n\n"
                f"Vuoi inviare la richiesta di approvazione per questo incantesimo al Dungeon Master?",
                parent=self
            ):
                sent = self.custom_spell_request_callback(spell_dict)
                if sent:
                    messagebox.showinfo("Richiesta Inviata", f"Richiesta per l'incantesimo '{name}' inviata al Master!\nRiceverai una notifica quando il Master risponderà.", parent=self)
        else:
            messagebox.showwarning(
                "Azione Non Consentita",
                f"★ {name} (Livello {level})\n\n"
                f"Non puoi aggiungere incantesimi al Grimorio autonomamente, nemmeno in modalità offline.\n\n"
                f"L'acquisizione di nuovi incantesimi richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )

    def search_spell_srd(self):
        query = simpledialog.askstring("Cerca Incantesimo", "Nome incantesimo (in italiano o inglese, es. Fireball, Palla di Fuoco, Scudo):")
        if not query: return
        query_clean = query.strip().lower()
        
        # 1. Ricerca locale offline nei manuali indicizzati (PHB 2024, XGtE, TCoE)
        try:
            from common.manuals_manager import ManualsManager
            mgr = ManualsManager()
            spell_hits = [r for r in mgr.search(query_clean, category_filter="Incantesimi")]
            if not spell_hits:
                spell_hits = [r for r in mgr.search(query_clean) if r.get("category") == "Incantesimi" or "spell" in r.get("title", "").lower() or r.get("manual") in ["PHB", "XGtE", "TCoE"]]
            
            if spell_hits:
                top = spell_hits[0]
                ref = top.get("page_ref", "PHB 2024")
                title = top.get("title", query.title())
                summary = top.get("summary", "")
                content = top.get("content", "")
                
                # Deduci livello incantesimo
                lvl = 1
                lvl_m = re.search(r'(\d+)[°\^stndrdth]+\s+level|level\s+(\d+)|livello\s+(\d+)', content, re.IGNORECASE)
                if lvl_m:
                    lvl_str = lvl_m.group(1) or lvl_m.group(2) or lvl_m.group(3)
                    lvl = int(lvl_str)
                elif "cantrip" in content.lower() or "trucchetto" in content.lower():
                    lvl = 0
                
                if messagebox.askyesno("Incantesimo Trovato nel Manuale", f"Trovato in {ref}:\n\n★ {title}\nLivello stimato: {lvl}\n\n{summary}\n\nAggiungere al Grimorio?"):
                    self._handle_found_spell(title, lvl, "1 Azione", "Vedi manuale", content)
                    return
        except Exception as e:
            print("[GRIMORIO] Errore ricerca manuale offline:", e)

        # 2. Fallback online su dnd5eapi.co
        query_safe = urllib.parse.quote(query_clean)
        
        def fetch_spell():
            try:
                url = f"https://www.dnd5eapi.co/api/spells/?name={query_safe}"
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=3.0) as response:
                    data = json.loads(response.read().decode())
                
                if data.get("count", 0) > 0:
                    spell_url = data["results"][0]["url"]
                    if not spell_url.startswith("http"):
                        spell_url = "https://www.dnd5eapi.co" + spell_url
                    
                    req2 = urllib.request.Request(spell_url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req2, timeout=3.0) as response2:
                        spell_data = json.loads(response2.read().decode())
                        
                    name = spell_data.get("name", "")
                    level = spell_data.get("level", 0)
                    time = spell_data.get("casting_time", "")
                    rng = spell_data.get("range", "")
                    desc_list = spell_data.get("desc", [])
                    desc = "\n".join(desc_list) if isinstance(desc_list, list) else str(desc_list)
                    
                    safe_after(self, 0, lambda: self._handle_found_spell(name, level, time, rng, desc))
                else:
                    from common.srd_offline import search_spells_offline
                    local_hits = search_spells_offline(query_clean)
                    if local_hits:
                        sp = local_hits[0]
                        safe_after(self, 0, lambda: self._handle_found_spell(sp["name"], sp["level"], sp["time"], sp["range"], sp["desc"]))
                    else:
                        safe_after(self, 0, lambda: messagebox.showinfo("Nessun risultato", f"Incantesimo '{query}' non trovato nei manuali, nell'SRD locale o online."))
            except Exception:
                # Fallback trasparente offline su srd_data/open5e_spells.json
                from common.srd_offline import search_spells_offline
                local_hits = search_spells_offline(query_clean)
                if local_hits:
                    sp = local_hits[0]
                    safe_after(self, 0, lambda: self._handle_found_spell(sp["name"], sp["level"], sp["time"], sp["range"], sp["desc"]))
                else:
                    safe_after(self, 0, lambda: messagebox.showinfo("Nessun risultato", f"Incantesimo '{query}' non trovato nei manuali o nell'SRD locale (offline)."))
                
        threading.Thread(target=fetch_spell, daemon=True).start()

    def _add_fetched_spell(self, name, level, time, rng, desc):
        if not hasattr(self.character, "spellbook"): self.character.spellbook = []
        self.character.spellbook.append({"name": name, "level": level, "time": time, "range": rng, "desc": desc})
        self.refresh_spell_list()
        self._persist_and_sync_sheet()
        messagebox.showinfo("Successo", f"{name} aggiunto al Grimorio!")

    def recover_spell_slots(self):
        if messagebox.askyesno("Riposo Lungo", "Recuperare tutti gli slot incantesimo e la salute?"):
            if hasattr(self, "character") and hasattr(self.character, "flexible_casting_slots"):
                self.character.flexible_casting_slots = {}
            for lvl, vars_ in self.slot_vars.items():
                vars_["current"].set(vars_["max"].get())
            self.hp_cur_var.set(self.hp_max_var.get())

    def update_subclass_suggestions(self):
        if not hasattr(self, 'subclass_combo'): return
        c_cls = (self.class_var.get() or "").lower().strip()
        found_options = []
        for k, v in SRD_SUBCLASSES.items():
            if k in c_cls or c_cls in k:
                found_options = v
                break
        self.subclass_combo['values'] = found_options


    def _on_avatar_clicked(self):
        from common.image_utils import open_avatar_file_dialog, render_avatar_on_canvas
        b64, path = open_avatar_file_dialog(parent=self)
        if b64:
            self.character.avatar_b64 = b64
            self.character.avatar_path = path
            render_avatar_on_canvas(self.avatar_canvas, b64, self.character.name, size=64)
            self._safe_update_character()
            if self.is_connected and self.on_save_callback:
                self.on_save_callback(self.character)

    def _on_avatar_right_click(self, event):
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="📁 Scegli Nuova Immagine Token...", command=self._on_avatar_clicked)
        menu.add_command(label="❌ Rimuovi Immagine Token", command=self._remove_avatar)
        menu.tk_popup(event.x_root, event.y_root)

    def _remove_avatar(self):
        from common.image_utils import render_avatar_on_canvas
        self.character.avatar_b64 = ""
        self.character.avatar_path = ""
        render_avatar_on_canvas(self.avatar_canvas, "", self.character.name, size=64)
        self._safe_update_character()
        if self.is_connected and self.on_save_callback:
            self.on_save_callback(self.character)

    def load_data(self):
        self._loading_data = True
        try:
            self._load_data_inner()
        finally:
            self._loading_data = False

    def _load_data_inner(self):
        from common.image_utils import render_avatar_on_canvas
        if hasattr(self, "avatar_canvas"):
            render_avatar_on_canvas(self.avatar_canvas, getattr(self.character, "avatar_b64", ""), self.character.name, size=64)
        self.name_var.set(self.character.name)
        self.campaign_var.set(self.character.campaign)
        self.class_var.set(self.character.char_class)
        self.level_var.set(self.character.level)
        self.race_var.set(self.character.race)
        if hasattr(self, 'subclass_var'):
            self.subclass_var.set(getattr(self.character, "subclass", ""))
            self.update_subclass_suggestions()
        if hasattr(self, 'background_var'):
            self.background_var.set(getattr(self.character, "background", ""))
        if hasattr(self, 'alignment_var'):
            self.alignment_var.set(getattr(self.character, "alignment", ""))
        if hasattr(self, 'class_var') and not getattr(self, '_class_var_traced', False):
            self.class_var.trace_add("write", lambda *args: self.update_subclass_suggestions())
            self._class_var_traced = True
        
        for k, v in self.character.attributes.items():
            if k in self.attr_vars:
                self.attr_vars[k].set(v)

        if hasattr(self, "save_prof_vars"):
            name_to_abbr = {
                "FOR": "FOR", "STR": "FOR", "FORZA": "FOR", "STRENGTH": "FOR",
                "DES": "DES", "DEX": "DES", "DESTREZZA": "DES", "DEXTERITY": "DES",
                "COS": "COS", "CON": "COS", "COSTITUZIONE": "COS", "CONSTITUTION": "COS",
                "INT": "INT", "INTELLIGENZA": "INT", "INTELLIGENCE": "INT",
                "SAG": "SAG", "WIS": "SAG", "SAGGEZZA": "SAG", "WISDOM": "SAG",
                "CAR": "CAR", "CHA": "CAR", "CARISMA": "CAR", "CHARISMA": "CAR",
            }
            raw_profs = getattr(self.character, "saving_throw_proficiencies", []) or []
            norm_profs = {name_to_abbr.get(str(p).strip().upper(), str(p).strip().upper()[:3]) for p in raw_profs}
            for attr, s_var in self.save_prof_vars.items():
                s_var.set(1 if attr in norm_profs else 0)
            self.update_save_modifiers()
            
        if hasattr(self.character, "skills"):
            total_prof = sum(self.character.skills.values()) if self.character.skills else 0
            if total_prof == 0 and getattr(self.character, "char_class", ""):
                from common.starter_equipment import CLASS_DEFAULT_SKILLS
                char_class = self.character.char_class
                if char_class in CLASS_DEFAULT_SKILLS:
                    for sk in CLASS_DEFAULT_SKILLS[char_class]:
                        if sk in self.character.skills:
                            self.character.skills[sk] = 2 if char_class in ["Ladro", "Rogue"] and sk in ["Furtività", "Prestidigitazione"] else 1
            for k, v in self.character.skills.items():
                if k in self.skill_vars:
                    self.skill_vars[k].set(v)
            
        self.hp_cur_var.set(self.character.hp_current)
        self.hp_max_var.set(self.character.hp_max)
        from common.srd_offline import normalize_ac_value, normalize_speed_value
        self.ac_var.set(normalize_ac_value(getattr(self.character, "ac", 10)))
        raw_init = getattr(self.character, "initiative", 0) or 0
        eff_init = self.character.get_initiative_bonus() if (raw_init == 0 and hasattr(self.character, "get_initiative_bonus")) else raw_init
        self.init_var.set(int(eff_init))
        spd = getattr(self.character, "speed", 30)
        speed_val, speed_disp, u = normalize_speed_value(spd, default_unit=getattr(self.character, "speed_unit", None))
        self.speed_var.set(str(speed_val))
        if hasattr(self, "speed_unit_var"):
            self.speed_unit_var.set(u)
            self._last_speed_unit = u
        if "Morto" in getattr(self.character, "conditions", []):
            self.death_label.grid()
        else:
            self.death_label.grid_remove()

        for attr, txt in self.text_widgets.items():
            txt.config(state=tk.NORMAL)
            txt.delete("1.0", tk.END)
            val = getattr(self.character, attr, "")
            txt.insert("1.0", val)
            if attr in getattr(self, "_markdown_widgets", {}):
                bundle = self._markdown_widgets[attr]
                render_markdown_to_widget(bundle["preview"], val)
                if not val.strip():
                    bundle["preview"].pack_forget()
                    bundle["edit"].pack(fill=tk.BOTH, expand=True)
                    bundle["btn_toggle"].config(text="👁️ Vista Formattata (Markdown)")
                    bundle["mode"] = "edit"
                else:
                    bundle["edit"].pack_forget()
                    bundle["preview"].pack(fill=tk.BOTH, expand=True)
                    bundle["btn_toggle"].config(text="✏️ Modifica Testo")
                    bundle["mode"] = "preview"

        if hasattr(self, 'refresh_features_ui'):
            self.refresh_features_ui()
                
        # Sincronizza le monete presenti nell'inventario con la tabella superiore delle valute
        self.sync_inventory_coins_to_currency()

        if hasattr(self.character, "currency"):
            for coin, var in self.currency_vars.items():
                var.set(self.character.currency.get(coin, 0))
            self.initial_currency = dict(self.character.currency)
        else:
            self.initial_currency = {"MR": 0, "MA": 0, "ME": 0, "MO": 0, "MP": 0}
                
        self.update_death_saves_ui()
                
        # Carica slot incantesimi
        if hasattr(self.character, "spell_slots"):
            for lvl, vals in self.character.spell_slots.items():
                if lvl in self.slot_vars:
                    if isinstance(vals, dict):
                        self.slot_vars[lvl]["current"].set(vals.get("current", 0))
                        self.slot_vars[lvl]["max"].set(vals.get("max", 0))
                    elif isinstance(vals, list):
                        self.slot_vars[lvl]["current"].set(vals[0])
                        self.slot_vars[lvl]["max"].set(vals[1])
        self.update_pact_slots_label()
                    
        self.refresh_spell_list()
        self.refresh_inventory_grid()
        self.recalculate_and_refresh_derived_stats()
        self.refresh_weapons_list()
        self.update_inspiration_ui()
        self.update_exp_ui()
        self.update_skill_modifiers()
        self._suppress_weight_sync = False
        self.calculate_total_weight()
        try:
            from common.item_modifiers import compute_effective_ac
            self._baseline_equip_ac = compute_effective_ac(self.character)
        except Exception:
            pass
        if hasattr(self, "_update_vitals_display"):
            self._update_vitals_display()
        self._initial_text_fields = {
            "journal_notes": getattr(self.character, "journal_notes", ""),
            "notes": getattr(self.character, "notes", ""),
            "features": getattr(self.character, "features", "")
        }
        self._capture_initial_state()

    def update_skill_modifiers(self):
        """Calcola e aggiorna dinamicamente i bonus calcolati (+X / -X) per tutte le abilità (D&D 5e RAW)."""
        level = 1
        try:
            level = int(self.level_var.get())
        except (ValueError, AttributeError, tk.TclError):
            if hasattr(self, "character") and getattr(self.character, "level", None):
                level = self.character.level
        level = max(1, level)
        prof_bonus = ((level - 1) // 4) + 2

        from common.feats_and_classes import get_jack_or_remarkable_bonus

        for skill, stat in self.skill_map.items():
            if hasattr(self, "character") and hasattr(self.character, "get_modifier"):
                stat_mod = self.character.get_modifier(stat)
            else:
                try:
                    stat_val = int(self.attr_vars[stat].get())
                except (KeyError, ValueError, tk.TclError):
                    stat_val = 10
                stat_mod = (stat_val - 10) // 2

            prof_level = 0
            if skill in self.skill_vars:
                try:
                    prof_level = int(self.skill_vars[skill].get())
                except (ValueError, tk.TclError):
                    prof_level = 0

            # Tuttofare (Jack of All Trades, Bardo Lv2+) & Atleta Straordinario (Campione Lv7+ FOR/DES/COS)
            jack_bonus = get_jack_or_remarkable_bonus(self.character, stat, is_proficient=(prof_level > 0)) if hasattr(self, "character") else 0
            total_mod = stat_mod + (prof_bonus * prof_level) + jack_bonus
            mod_str = f"+{total_mod}" if total_mod >= 0 else str(total_mod)

            lbl = self.skill_mod_labels.get(skill)
            if lbl:
                fg_color = TEXT_COLOR
                if prof_level == 2:
                    fg_color = ACCENT_GREEN
                elif prof_level == 1:
                    fg_color = ACCENT_GOLD
                elif total_mod < 0:
                    fg_color = ACCENT_RED
                lbl.config(text=mod_str, fg=fg_color)

        # Aggiorna anche le statistiche magiche della scheda
        if hasattr(self, "update_spell_stats"):
            self.update_spell_stats()

    def update_exp_ui(self):
        exp = getattr(self.character, "exp", 0)
        level = self.character.level
        xp_thresholds = [0, 300, 900, 2700, 6500, 14000, 23000, 34000, 48000, 64000, 85000, 100000, 120000, 140000, 165000, 195000, 225000, 265000, 305000, 355000]

        if level < 20:
            next_xp = xp_thresholds[level]
            prev_xp = xp_thresholds[level - 1] if level > 1 else 0
            self.exp_label.config(text=f"{exp} / {next_xp}")
            self.exp_progress['maximum'] = max(1, next_xp - prev_xp)
            self.exp_progress['value'] = max(0, exp - prev_xp)
            if exp >= next_xp:
                if not self.levelup_btn.winfo_manager():
                    if hasattr(self, "btn_inspiration") and self.btn_inspiration.winfo_manager():
                        self.levelup_btn.pack(fill=tk.X, pady=2, before=self.btn_inspiration)
                    else:
                        self.levelup_btn.pack(fill=tk.X, pady=2)
            else:
                self.levelup_btn.pack_forget()
        else:
            self.exp_label.config(text=f"{exp} (Max)")
            self.exp_progress['maximum'] = 1
            self.exp_progress['value'] = 1
            self.levelup_btn.pack_forget()

    def set_container_filter(self, container_key: str):
        self.current_container_filter = container_key
        self.refresh_inventory_grid()
        self.recalculate_and_refresh_derived_stats()

    def refresh_inventory_grid(self):
        backpack_dropped = getattr(self.character, "backpack_dropped", False)
        from common.starter_equipment import lookup_standard_weight, get_pack_contents
        from client.character_manager import CONTAINERS

        if not hasattr(self.character, "inventory_grid") or not isinstance(self.character.inventory_grid, list):
            self.character.inventory_grid = [None] * 25
        while len(self.character.inventory_grid) < 25:
            self.character.inventory_grid.append(None)
        if hasattr(self, "inv_scrollable_frame") and self.inv_scrollable_frame and self.inv_scrollable_frame.winfo_exists():
            while len(self.inventory_buttons) < len(self.character.inventory_grid):
                self._create_inventory_slot_row(len(self.inventory_buttons))
        total_slots = max(25, len(self.character.inventory_grid))
        if hasattr(self, "lbl_inv_slots_header") and self.lbl_inv_slots_header.winfo_exists():
            self.lbl_inv_slots_header.config(text=f"🎒 {_t('sheet_tab_inventory')} ({total_slots} Slot)")
        
        # 1. Calcola statistiche per contenitore
        c_counts = {"all": 0, "backpack": 0, "equipped": 0, "bag_of_holding": 0, "haversack": 0, "mount": 0}
        c_weights = {"all": 0.0, "backpack": 0.0, "equipped": 0.0, "bag_of_holding": 0.0, "haversack": 0.0, "mount": 0}
        
        for item in self.character.inventory_grid:
            if not item or not isinstance(item, dict):
                continue
            c_key = item.get("container")
            if not c_key:
                itype = str(item.get("type", "")).strip().lower()
                c_key = "equipped" if itype in ("arma", "armatura", "scudo", "weapon", "armor", "shield") else "backpack"
            if c_key not in c_counts:
                c_key = "backpack"
            c_counts[c_key] += 1
            c_counts["all"] += 1
            
            try:
                w = float(item.get("weight", 0.0) or 0.0)
                q = int(item.get("qty", 1) or 1)
                c_weights[c_key] += round(w * q, 2)
                c_weights["all"] += round(w * q, 2)
            except (ValueError, TypeError):
                pass
                
        # 2. Aggiorna bottoni del filtro contenitori (localizzato IT/EN)
        if hasattr(self, "container_filter_btns"):
            is_en = get_language() != "it"
            filter_labels = [
                ("all", f"📦 {'All' if is_en else 'Tutti'} ({c_counts['all']}/{total_slots})"),
                ("backpack", f"🎒 {'Pack' if is_en else 'Zaino'} ({c_counts['backpack']})"),
                ("equipped", f"⚔️ {'Worn' if is_en else 'Addosso'} ({c_counts['equipped']})"),
                ("bag_of_holding", f"🔮 {'Bag' if is_en else 'Borsa'} ({c_counts['bag_of_holding']})"),
                ("haversack", f"✨ {'Haversack' if is_en else 'Pratico'} ({c_counts['haversack']})"),
                ("mount", f"🐴 {'Mount' if is_en else 'Cavalc.'} ({c_counts['mount']})"),
            ]
            for f_key, f_lbl in filter_labels:
                btn_widget = self.container_filter_btns.get(f_key)
                if btn_widget and btn_widget.winfo_exists():
                    is_active = (f_key == getattr(self, "current_container_filter", "all"))
                    btn_widget.config(text=f_lbl, style="Gold.TButton" if is_active else "Slot.TButton")

        # 3. Aggiorna stringa informativa del contenitore
        if hasattr(self, "container_info_lbl") and self.container_info_lbl.winfo_exists():
            is_en = get_language() != "it"
            active_f = getattr(self, "current_container_filter", "all")
            if active_f == "all":
                carried_w = self.character.get_carried_weight()
                self.container_info_lbl.config(
                    text=(
                        f"📦 All Items: {c_counts['all']}/{total_slots} slots • Carried: {carried_w} lbs"
                        if is_en else
                        f"📦 Tutti gli Oggetti: {c_counts['all']}/{total_slots} slot occupati • Carico Trasportato: {carried_w} lbs"
                    )
                )
            elif active_f == "backpack":
                if is_en:
                    bp_state = "⚠️ Dropped (Excluded from load)" if backpack_dropped else "Worn on person"
                    self.container_info_lbl.config(
                        text=f"🎒 Backpack: {c_counts['backpack']} items • Weight: {c_weights['backpack']:.1f} lbs • {bp_state}"
                    )
                else:
                    bp_state = "⚠️ A Terra (Escluso dal carico)" if backpack_dropped else "Indossato (Sul personaggio)"
                    self.container_info_lbl.config(
                        text=f"🎒 Zaino: {c_counts['backpack']} oggetti • Peso interno: {c_weights['backpack']:.1f} lbs • Stato: {bp_state}"
                    )
            elif active_f == "equipped":
                self.container_info_lbl.config(
                    text=(
                        f"⚔️ Equipped / Worn: {c_counts['equipped']} items • {c_weights['equipped']:.1f} lbs (Always carried)"
                        if is_en else
                        f"⚔️ Addosso / Equipaggiato: {c_counts['equipped']} oggetti • Peso: {c_weights['equipped']:.1f} lbs (Grava sempre sul carico corporeo)"
                    )
                )
            elif active_f == "bag_of_holding":
                self.container_info_lbl.config(
                    text=(
                        f"🔮 Bag of Holding: {c_counts['bag_of_holding']} items • {c_weights['bag_of_holding']:.1f} / 500.0 lbs (Extradimensional)"
                        if is_en else
                        f"🔮 Borsa Conservante: {c_counts['bag_of_holding']} oggetti • Peso interno: {c_weights['bag_of_holding']:.1f} / 500.0 lbs (Extradimensionale)"
                    )
                )
            elif active_f == "haversack":
                self.container_info_lbl.config(
                    text=(
                        f"✨ Handy Haversack: {c_counts['haversack']} items • {c_weights['haversack']:.1f} / 120.0 lbs (Extradimensional)"
                        if is_en else
                        f"✨ Zaino Pratico di Heward: {c_counts['haversack']} oggetti • Peso interno: {c_weights['haversack']:.1f} / 120.0 lbs (Extradimensionale)"
                    )
                )
            elif active_f == "mount":
                self.container_info_lbl.config(
                    text=(
                        f"🐴 Saddlebag / Mount: {c_counts['mount']} items • {c_weights['mount']:.1f} lbs (Not carried on PC)"
                        if is_en else
                        f"🐴 Sacca da Sella / Cavalcatura: {c_counts['mount']} oggetti • Peso: {c_weights['mount']:.1f} lbs (Non grava sul PG)"
                    )
                )

        # 4. Aggiorna ciascuna riga dello slot (senza riattivare trace weight/attune ad ogni riga)
        active_filter = getattr(self, "current_container_filter", "all")
        _prev_loading = getattr(self, "_loading_data", False)
        _prev_suppress_w = getattr(self, "_suppress_weight_sync", False)
        self._loading_data = True
        self._suppress_weight_sync = True
        try:
            for i, item in enumerate(self.character.inventory_grid):
                btn = self.inventory_buttons[i]
                btn_c = self.container_quick_buttons[i] if i < len(self.container_quick_buttons) else None
                btn_sp = self.spend_buttons[i] if i < len(self.spend_buttons) else None
                row_frame = self.inventory_row_frames[i] if i < len(self.inventory_row_frames) else None

                # Filtro visibilità riga
                item_c = "backpack"
                if item:
                    item_c = item.get("container")
                    if not item_c:
                        itype = str(item.get("type", "")).strip().lower()
                        item_c = "equipped" if itype in ("arma", "armatura", "scudo", "weapon", "armor", "shield") else "backpack"

                if item:
                    name = item.get("name", _t("sheet_item"))
                    item_w = item.get("weight", 0.0)
                    try:
                        item_w = float(item_w)
                    except (ValueError, TypeError):
                        item_w = 0.0
                    if item_w <= 0.0:
                        std_w = lookup_standard_weight(name)
                        if std_w > 0:
                            item["weight"] = std_w
                            item_w = std_w
                    if hasattr(self, 'weight_vars') and i < len(self.weight_vars):
                        self.weight_vars[i].set(item.get("weight", item_w))
                    if hasattr(self, 'attuned_vars') and i < len(self.attuned_vars):
                        self.attuned_vars[i].set(item.get("attuned", False))
                else:
                    if hasattr(self, 'weight_vars') and i < len(self.weight_vars):
                        self.weight_vars[i].set(0.0)
                    if hasattr(self, 'attuned_vars') and i < len(self.attuned_vars):
                        self.attuned_vars[i].set(False)

                should_show = (active_filter == "all") or (item and item_c == active_filter)
                if row_frame:
                    if should_show:
                        row_frame.pack(fill=tk.X, padx=2, pady=1)
                    else:
                        row_frame.pack_forget()
                        continue

                if item:
                    qty = item.get("qty", 1)
                    icon = get_item_icon(item)
                    item_type = item.get("type", "")
                    type_str = f" [{item_type}]" if item_type else ""

                    c_info = CONTAINERS.get(item_c, CONTAINERS["backpack"])
                    c_icon = c_info.get("icon", "🎒")
                    c_name = c_info.get("name_it" if get_language() == "it" else "name_en", "Zaino")

                    is_on_ground = (item_c == "backpack" and backpack_dropped)
                    ground_tag = " [A Terra]" if is_on_ground else ""

                    short_name = name[:18] + ".." if len(name) > 18 else name
                    btn_style = "Slot.TButton" if is_on_ground else "SlotFilled.TButton"
                    btn.config(text=f"{c_icon} {icon} {short_name} (x{qty}){type_str}{ground_tag}", style=btn_style)

                    if btn_c:
                        btn_c.config(text=c_icon, state=tk.NORMAL)
                        _set_tooltip(btn_c, f"Collocato in: {c_icon} {c_name}\nClicca per spostare in un altro contenitore")

                    is_spendable = self.is_spendable_item(item)
                    pack_items = get_pack_contents(name)
                    if btn_sp:
                        if is_spendable:
                            btn_sp.config(text="-1", state=tk.NORMAL)
                            _set_tooltip(btn_sp, f"Spendi / Consuma 1x {name} (Rimanenti: {qty})\nClicca per spendere")
                        elif pack_items:
                            btn_sp.config(text="📦", state=tk.NORMAL)
                            _set_tooltip(btn_sp, f"Spacchetta '{name}' estraendo i contenuti ({len(pack_items)} oggetti)")
                        else:
                            btn_sp.config(text="", state=tk.DISABLED)

                    if hasattr(self, 'weight_vars') and i < len(self.weight_vars):
                        self.weight_vars[i].set(item.get("weight", item_w if "item_w" in locals() else 0.0))
                    if hasattr(self, 'attuned_vars') and i < len(self.attuned_vars):
                        self.attuned_vars[i].set(item.get("attuned", False))
                    desc = item.get("desc", "")
                    weight = item.get("weight", 0.0)
                    ground_status = "\n⚠️ QUESTO OGGETTO È A TERRA CON LO ZAINO!" if is_on_ground else ""
                    spend_status = "\n🏹 Oggetto Spendibile: clicca '[-1]' per consumare 1 unità." if is_spendable else ""
                    pack_status = "\n📦 Pacchetto Apribile: clicca '[📦]' per estrarre gli oggetti." if pack_items else ""
                    tip_text = f"{name} (x{qty})\nCollocazione: {c_icon} {c_name}\nTipo: {item_type}\nPeso: {weight} lbs{ground_status}{spend_status}{pack_status}\n\n{desc}" if desc else f"{name} (x{qty})\nCollocazione: {c_icon} {c_name}\nTipo: {item_type}\nPeso: {weight} lbs{ground_status}{spend_status}{pack_status}"
                    _set_tooltip(btn, tip_text)
                else:
                    btn.config(text=f"➕ {_t('sheet_empty_slot_desc')}", style="Slot.TButton")
                    empty_tip = _t("sheet_empty_slot_desc") if self.is_connected else "Slot Vuoto (L'assegnazione di oggetti richiede l'approvazione del Master in sessione)"
                    _set_tooltip(btn, empty_tip)
                    if btn_c:
                        btn_c.config(text="➕", state=tk.DISABLED)
                    if btn_sp:
                        btn_sp.config(text="", state=tk.DISABLED)
                    if hasattr(self, 'weight_vars') and i < len(self.weight_vars):
                        self.weight_vars[i].set(0.0)
                    if hasattr(self, 'attuned_vars') and i < len(self.attuned_vars):
                        self.attuned_vars[i].set(False)
        finally:
            self._loading_data = _prev_loading
            self._suppress_weight_sync = _prev_suppress_w
                    
        if hasattr(self, 'check_attunement'):
            self.check_attunement()
        if hasattr(self, 'calculate_total_weight'):
            self.calculate_total_weight()
        if hasattr(self, 'update_currency_total'):
            self.update_currency_total()

    def is_spendable_item(self, item: dict) -> bool:
        """Determina se un oggetto è spendibile/consumabile (frecce, dardi, pozioni, razioni, torce, ecc.)."""
        if not item or not isinstance(item, dict):
            return False
        qty = item.get("qty", 1)
        try:
            qty = int(qty)
        except (ValueError, TypeError):
            qty = 1
        if qty <= 0:
            return False
        itype = str(item.get("type", "")).strip().lower()
        iname = str(item.get("name", "")).strip().lower()
        idesc = str(item.get("desc", "")).strip().lower()
        
        if any(k in itype for k in ["munizion", "ammunition", "ammo", "consumab", "pozion", "potion", "pergamena", "scroll"]):
            return True
        if any(k in iname or k in idesc for k in [
            "frecc", "arrow", "dard", "bolt", "proiettil", "bullet",
            "pozione", "potion", "elisir", "fiala", "vial", "razion", "ration",
            "torcia", "torce", "torch", "boccetta", "olio", "oil", "antidoto",
            "erba", "benda", "bende", "kit medic", "healer's kit", "candela", "candele"
        ]):
            return True
        if qty > 1 and itype not in ["arma", "armatura", "scudo", "weapon", "armor", "shield"]:
            return True
        return False

    def on_quick_spend_or_open_click(self, slot_idx: int):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        if not item or not isinstance(item, dict):
            return
        from common.starter_equipment import get_pack_contents
        if get_pack_contents(item.get("name", "")):
            self.unpack_starter_pack(slot_idx)
        elif self.is_spendable_item(item):
            self.spend_consumable(slot_idx, 1)

    def spend_consumable(self, slot_idx: int, amount: int = 1):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        if not item or not isinstance(item, dict):
            return
            
        it_name = item.get("name", "Oggetto")
        try:
            current_qty = int(item.get("qty", 1))
        except (ValueError, TypeError):
            current_qty = 1
            
        if current_qty < amount:
            messagebox.showwarning("Quantità Insufficiente", f"Non hai abbastanza {it_name} (Disponibili: {current_qty}, Richiesti: {amount}).", parent=self)
            return
            
        heal_msg = ""
        iname_lower = it_name.lower()
        if "pozione" in iname_lower or "potion" in iname_lower:
            import random
            heal_roll = 0
            pot_tier = ""
            if any(k in iname_lower for k in ["suprema", "supreme"]):
                heal_roll = sum(random.randint(1, 4) for _ in range(10)) + 20
                pot_tier = "Suprema (10d4+20)"
            elif any(k in iname_lower for k in ["superiore", "superior"]):
                heal_roll = sum(random.randint(1, 4) for _ in range(8)) + 8
                pot_tier = "Superiore (8d4+8)"
            elif any(k in iname_lower for k in ["maggiore", "greater"]):
                heal_roll = sum(random.randint(1, 4) for _ in range(4)) + 4
                pot_tier = "Maggiore (4d4+4)"
            elif any(k in iname_lower for k in ["guarigione", "healing", "cura"]):
                heal_roll = sum(random.randint(1, 4) for _ in range(2)) + 2
                pot_tier = "Comune (2d4+2)"
            if heal_roll > 0:
                self.character.hp_current = min(self.character.hp_max, self.character.hp_current + heal_roll)
                if hasattr(self, "hp_cur_var"):
                    self.hp_cur_var.set(self.character.hp_current)
                if hasattr(self, "update_hp_bar"):
                    self.update_hp_bar()
                heal_msg = f"\n🧪 Hai bevuto la Pozione di Guarigione {pot_tier} e recuperato +{heal_roll} PF (ora {self.character.hp_current}/{self.character.hp_max})!"

        new_qty = current_qty - amount
        if new_qty > 0:
            item["qty"] = new_qty
            status_text = f"Hai consumato {amount}x {it_name}. Rimanenti: {new_qty}.{heal_msg}"
        else:
            ans = messagebox.askyesno(
                "Oggetto Esaurito",
                f"Hai consumato l'ultima unità di '{it_name}'!{heal_msg}\n\nVuoi liberare lo slot nell'inventario?",
                parent=self
            )
            if ans:
                self.character.inventory_grid[slot_idx] = None
                status_text = f"Hai consumato l'ultima unità di {it_name}. Slot liberato.{heal_msg}"
            else:
                item["qty"] = 0
                status_text = f"Hai consumato l'ultima unità di {it_name}. Rimanenti: 0 (Esaurito).{heal_msg}"

        self._safe_update_character()
        self._safe_save_characters()
            
        self.refresh_inventory_grid()
        self.recalculate_and_refresh_derived_stats()
        self.refresh_weapons_list()
        
        if self.is_connected and getattr(self, "network", None):
            from common.protocol import make_update_full_sheet_request, make_update_stats_request, make_chat
            self.network.send(make_update_stats_request(self.character.hp_current, self.character.hp_max, self.character.initiative, getattr(self.character, "conditions", [])))
            self.network.send(make_update_full_sheet_request(self.character.to_dict()))
            self.network.send(make_chat(f"[CONSUMO] {self.character.name} ha consumato {amount}x {it_name} (Rimanenti: {new_qty})"))
            
        if hasattr(self, "show_toast"):
            self.show_toast(status_text, title="Oggetto Consumato", toast_type="info")
        else:
            messagebox.showinfo("Oggetto Consumato", status_text, parent=self)

    def prompt_spend_custom_amount(self, slot_idx: int):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        if not item: return
        it_name = item.get("name", "Oggetto")
        try:
            qty = int(item.get("qty", 1))
        except (ValueError, TypeError):
            qty = 1
        ans = simpledialog.askinteger(
            "Spendi Quantità",
            f"Quante unità di '{it_name}' vuoi spendere / consumare?\n(Disponibili: {qty})",
            parent=self,
            minvalue=1,
            maxvalue=max(1, qty),
            initialvalue=1
        )
        if ans:
            self.spend_consumable(slot_idx, ans)

    def unpack_starter_pack(self, slot_idx: int):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        if not item or not isinstance(item, dict):
            return
        pack_name = item.get("name", "")
        from common.starter_equipment import get_pack_contents
        sub_items = get_pack_contents(pack_name)
        if not sub_items:
            messagebox.showinfo("Non è un Pacchetto", f"'{pack_name}' non è un pacchetto o kit apribile.", parent=self)
            return
            
        free_slots = [idx for idx, it in enumerate(self.character.inventory_grid) if it is None]
        slots_needed = len(sub_items) - 1
        if len(free_slots) < slots_needed:
            missing_slots = slots_needed - len(free_slots)
            start_len = len(self.character.inventory_grid)
            self.character.inventory_grid.extend([None] * missing_slots)
            free_slots.extend(range(start_len, start_len + missing_slots))
            
        if not messagebox.askyesno(
            "Spacchetta Contenuto",
            f"Vuoi estrarre tutti gli oggetti da '{pack_name}' nello zaino?\n\nVerranno inseriti {len(sub_items)} oggetti individuali (torce, razioni, corda, ecc.) spendibili singolarmente.",
            parent=self
        ):
            return
            
        self.character.inventory_grid[slot_idx] = sub_items[0]
        curr_sub_idx = 1
        for free_idx in free_slots:
            if curr_sub_idx >= len(sub_items):
                break
            self.character.inventory_grid[free_idx] = sub_items[curr_sub_idx]
            curr_sub_idx += 1
            
        self._safe_update_character()
        self._safe_save_characters()
            
        self.refresh_inventory_grid()
        self.recalculate_and_refresh_derived_stats()
        self.refresh_weapons_list()
        
        if self.is_connected and getattr(self, "network", None):
            from common.protocol import make_update_full_sheet_request, make_chat
            self.network.send(make_update_full_sheet_request(self.character.to_dict()))
            self.network.send(make_chat(f"[INVENTARIO] {self.character.name} ha spacchettato '{pack_name}' estraendo i contenuti nello zaino."))
            
        messagebox.showinfo(
            "Contenuto Estratto",
            f"'{pack_name}' è stato spacchettato con successo!\nTutti gli oggetti (incluse torce e razioni) sono ora gestibili e spendibili direttamente nello zaino.",
            parent=self
        )

    def move_item_to_container(self, slot_idx: int, target_container: str):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        if not item or not isinstance(item, dict):
            return
        old_container = item.get("container", "backpack")
        if old_container == target_container:
            return
            
        item["container"] = target_container
        self._safe_update_character()
        self._safe_save_characters()
            
        self.refresh_inventory_grid()
        self.recalculate_and_refresh_derived_stats()
        
        if self.is_connected and getattr(self, "network", None):
            from common.protocol import make_update_full_sheet_request
            self.network.send(make_update_full_sheet_request(self.character.to_dict()))

    def open_quick_container_picker(self, slot_idx: int, button_widget: tk.Widget):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        if not item or not isinstance(item, dict):
            return
            
        it_name = item.get("name", "Oggetto")
        curr_c = item.get("container", "backpack")
        from client.character_manager import CONTAINERS
        
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label=f"📦 Collocazione: {it_name}", state="disabled")
        menu.add_separator()
        
        for c_id, c_data in CONTAINERS.items():
            c_icon = c_data.get("icon", "")
            c_name = c_data.get("name_it" if get_language() == "it" else "name_en", c_id)
            prefix = "✓ " if c_id == curr_c else "   "
            menu.add_command(
                label=f"{prefix}{c_icon} {c_name}",
                command=lambda c=c_id: self.move_item_to_container(slot_idx, c)
            )
            
        x = button_widget.winfo_rootx()
        y = button_widget.winfo_rooty() + button_widget.winfo_height()
        try:
            menu.tk_popup(x, y)
        except Exception:
            pass

    def show_container_context_menu(self, event, slot_idx: int):
        if slot_idx < 0 or slot_idx >= len(self.character.inventory_grid):
            return
        item = self.character.inventory_grid[slot_idx]
        menu = tk.Menu(self, tearoff=0)
        
        if item and isinstance(item, dict):
            it_name = item.get("name", "Oggetto")
            curr_c = item.get("container", "backpack")
            from client.character_manager import CONTAINERS
            
            menu.add_command(label=f"📦 {it_name}", state="disabled")
            menu.add_separator()
            
            c_menu = tk.Menu(menu, tearoff=0)
            for c_id, c_data in CONTAINERS.items():
                c_icon = c_data.get("icon", "")
                c_name = c_data.get("name_it" if get_language() == "it" else "name_en", c_id)
                prefix = "✓ " if c_id == curr_c else "   "
                c_menu.add_command(
                    label=f"{prefix}{c_icon} {c_name}",
                    command=lambda c=c_id: self.move_item_to_container(slot_idx, c)
                )
            menu.add_cascade(label="Sposta in Contenitore...", menu=c_menu)
            
            from common.item_modifiers import detect_item_charges_defaults
            detect_item_charges_defaults(item)
            if int(item.get("charges_max", 0) or 0) > 0:
                c_cur = int(item.get("charges_current", 0) or 0)
                c_max = int(item.get("charges_max", 0) or 0)
                def _ctx_use_charge(s_idx=slot_idx):
                    ok_c, msg_c = self.character.use_item_charge(s_idx, 1)
                    self.refresh_inventory_grid()
                    self._persist_and_sync_sheet()
                    if self.roll_callback and ok_c:
                        self.roll_callback("0d0", msg_c)
                    messagebox.showinfo("Cariche Oggetto Magico", msg_c, parent=self)
                menu.add_command(
                    label=f"⚡ Usa 1 Carica ({c_cur}/{c_max} disponibili)",
                    command=_ctx_use_charge
                )

            if self.is_spendable_item(item):
                qty = item.get("qty", 1)
                menu.add_command(
                    label=f"🏹 Spendi / Usa 1 (Disponibili: {qty})",
                    command=lambda: self.spend_consumable(slot_idx, 1)
                )
                menu.add_command(
                    label="🔢 Spendi Quantità...",
                    command=lambda: self.prompt_spend_custom_amount(slot_idx)
                )
                
            from common.starter_equipment import get_pack_contents
            if get_pack_contents(item.get("name", "")):
                menu.add_command(
                    label="📦 Spacchetta / Estrai Contenuto nello Zaino",
                    command=lambda: self.unpack_starter_pack(slot_idx)
                )
                
            menu.add_separator()
            menu.add_command(label="✏️ Modifica Dettagli...", command=lambda: self.open_item_details_dialog(slot_idx, item))
            menu.add_command(label="🗑️ Richiedi Rimozione...", command=lambda: self.prompt_item_removal(slot_idx, item))
        else:
            menu.add_command(label=f"Slot #{slot_idx+1} Vuoto", state="disabled")
            if self.is_connected:
                menu.add_command(label="➕ Aggiungi Oggetto...", command=lambda: self.on_inventory_click(slot_idx))
                
        try:
            menu.tk_popup(event.x_root, event.y_root)
        except Exception:
            pass

    def prompt_item_removal(self, slot_idx: int, item: dict):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi rimuovere o scartare oggetti dall'inventario in modalità offline.\n\n"
                "La rimozione di oggetti richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
            
        it_name = item.get("name", "questo oggetto")
        if not getattr(self, "request_item_callback", None):
            messagebox.showwarning("Non Consentito", "In sessione multiplayer la rimozione di oggetti richiede l'approvazione del Master.", parent=self)
            return
            
        if messagebox.askyesno(
            "Richiesta Rimozione al Master",
            f"Vuoi inviare la richiesta di rimozione per '{it_name}' (Slot #{slot_idx+1}) al Dungeon Master per approvazione?",
            parent=self
        ):
            sent = self.request_item_callback({"name": it_name, "action": "remove", "type": item.get("type", "")}, slot_idx=slot_idx)
            if sent:
                messagebox.showinfo(
                    "Richiesta Inviata",
                    f"Richiesta di rimozione per '{it_name}' inviata al Master!\nL'oggetto verrà rimosso dallo zaino una volta approvato.",
                    parent=self
                )

    def on_inventory_click(self, idx):
        item = self.character.inventory_grid[idx]
        if not item:
            if not self.is_connected:
                messagebox.showwarning(
                    "Azione Non Consentita",
                    "Non puoi aggiungere oggetti all'inventario autonomamente in modalità offline.\n\n"
                    "L'assegnazione e l'aggiunta di nuovi oggetti possono avvenire esclusivamente con l'approvazione del Dungeon Master durante una sessione di gioco.",
                    parent=self
                )
                return
            self.prompt_add_item_dialog(idx)
            return
        self.open_item_details_dialog(idx, item)

    def prompt_add_item_dialog(self, idx):
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(f"Aggiungi Oggetto - Slot #{idx+1}")
        win.minsize(360, 220)
        
        container = tk.Frame(win, bg=SURFACE_COLOR, padx=16, pady=16)
        container.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(container, text=f"Slot #{idx+1} Vuoto", font=FONT_TITLE, fg=ACCENT_GOLD, bg=SURFACE_COLOR).pack(pady=(0, 10))
        tk.Label(container, text="Scegli come aggiungere l'oggetto allo zaino:", font=FONT_MAIN, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(pady=(0, 14))
        
        btn_frame = tk.Frame(container, bg=SURFACE_COLOR)
        btn_frame.pack(fill=tk.X, pady=6)
        
        def from_comp():
            win.destroy()
            self.open_inventory_compendium_for_slot(idx)
            
        def from_custom():
            win.destroy()
            self.open_custom_item_dialog(idx)
            
        ttk.Button(btn_frame, text="📚 Cerca nel Compendio 5e", command=from_comp, style="Gold.TButton").pack(fill=tk.X, pady=4)
        ttk.Button(btn_frame, text="✏️ Crea Oggetto Personalizzato", command=from_custom).pack(fill=tk.X, pady=4)
        ttk.Button(btn_frame, text="Annulla", command=win.destroy).pack(fill=tk.X, pady=4)

    def open_custom_item_dialog(self, target_idx=None):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi creare o aggiungere oggetti all'inventario in modalità offline.\n\n"
                "La creazione di nuovi oggetti richiede l'approvazione del Dungeon Master durante una sessione di gioco connessa.",
                parent=self
            )
            return
        if target_idx is None:
            for i, it in enumerate(self.character.inventory_grid):
                if not it:
                    target_idx = i
                    break
        if target_idx is None:
            messagebox.showerror("Zaino Pieno", "Non c'è spazio libero nello zaino per un nuovo oggetto!", parent=self)
            return
            
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(f"Nuovo Oggetto - Slot #{target_idx+1}")
        win.minsize(420, 440)
        
        body = tk.Frame(win, bg=SURFACE_COLOR, padx=14, pady=12)
        body.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(body, text=f"✨ Nuovo Oggetto (Slot #{target_idx+1})", font=FONT_TITLE, fg=ACCENT_GOLD, bg=SURFACE_COLOR).pack(anchor="w", pady=(0, 8))
        
        tk.Label(body, text="Nome Oggetto:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        name_entry = ttk.Entry(body, width=35)
        name_entry.pack(fill=tk.X, pady=(0, 6))
        name_entry.focus_set()
        
        tk.Label(body, text="Tipo / Categoria:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        type_combo = ttk.Combobox(body, values=["Arma", "Armatura", "Scudo", "Pozione", "Pergamena", "Attrezzi", "Equipaggiamento", "Altro"], state="normal")
        type_combo.set("Equipaggiamento")
        type_combo.pack(fill=tk.X, pady=(0, 4))

        tk.Label(body, text=_t("lbl_container"), font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        container_opts = [
            ("backpack", _t("container_backpack")),
            ("equipped", _t("container_equipped")),
            ("bag_of_holding", _t("container_bag_of_holding")),
            ("haversack", _t("container_haversack")),
            ("mount", _t("container_mount")),
        ]
        container_combo = ttk.Combobox(body, values=[label for code, label in container_opts], state="readonly")
        container_combo.current(0)
        container_combo.pack(fill=tk.X, pady=(0, 6))

        def _update_container_by_type(event=None):
            st = str(type_combo.get() or "").strip().lower()
            if st in ("arma", "armatura", "scudo", "weapon", "armor", "shield"):
                container_combo.current(1)
            else:
                container_combo.current(0)
        type_combo.bind("<<ComboboxSelected>>", _update_container_by_type)
        _update_container_by_type()
        
        qp_frame = tk.Frame(body, bg=SURFACE_COLOR)
        qp_frame.pack(fill=tk.X, pady=4)
        
        tk.Label(qp_frame, text="Quantità:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        qty_var = tk.IntVar(value=1)
        ttk.Entry(qp_frame, textvariable=qty_var, width=5, justify="center").pack(side=tk.LEFT, padx=(0, 16))
        
        tk.Label(qp_frame, text="Peso Unitario (lbs):", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        weight_var = tk.DoubleVar(value=1.0)
        ttk.Entry(qp_frame, textvariable=weight_var, width=6, justify="center").pack(side=tk.LEFT)
        
        attune_var = tk.BooleanVar(value=False)
        cb_attune = ttk.Checkbutton(body, text="Richiede Sintonia Magica 🔮", variable=attune_var)
        cb_attune.pack(anchor="w", pady=4)
        
        tk.Label(body, text="Descrizione / Proprietà:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(4, 1))
        desc_text = tk.Text(body, height=5, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD, highlightbackground=BORDER_COLOR, highlightthickness=1)
        desc_text.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        
        def save_custom():
            nm = name_entry.get().strip()
            if not nm:
                messagebox.showwarning("Nome Mancante", "Inserisci il nome dell'oggetto.", parent=win)
                return
            sel_c = container_combo.get()
            c_code = "backpack"
            for code, label in container_opts:
                if label == sel_c:
                    c_code = code
                    break
            entry = {
                "name": nm,
                "type": type_combo.get().strip() or "Equipaggiamento",
                "qty": max(1, _safe_int_var(qty_var, 1)),
                "weight": max(0.0, _safe_float_var(weight_var, 0.0)),
                "attuned": attune_var.get(),
                "requires_attunement": bool(attune_var.get()),
                "desc": desc_text.get("1.0", tk.END).strip(),
                "container": c_code
            }
            if self.is_connected and self.request_item_callback:
                self.request_item_callback(entry, target_idx)
                win.destroy()
                messagebox.showinfo("Richiesta Inviata", _t("msg_item_approval_sent", item=nm), parent=self)
                return

            self.character.inventory_grid[target_idx] = entry
            self._persist_and_sync_sheet()
            self.refresh_inventory_grid()
            self.recalculate_and_refresh_derived_stats()
            win.destroy()
            messagebox.showinfo("Oggetto Creato", f"'{nm}' aggiunto allo slot #{target_idx+1}!")
            
        btn_box = tk.Frame(body, bg=SURFACE_COLOR)
        btn_box.pack(fill=tk.X, pady=(4, 0))
        def _close_custom_it():
            try: win.grab_release()
            except Exception: pass
            try:
                if win.winfo_exists(): win.destroy()
            except Exception: pass
        win.protocol("WM_DELETE_WINDOW", _close_custom_it)
        win.bind("<Escape>", lambda e: _close_custom_it())
        ttk.Button(btn_box, text="💾 Salva nello Zaino", command=save_custom, style="Gold.TButton").pack(side=tk.RIGHT, padx=4)
        ttk.Button(btn_box, text="Annulla", command=_close_custom_it).pack(side=tk.RIGHT, padx=4)

    def open_item_details_dialog(self, idx, item):
        win = tk.Toplevel(self)
        win.transient(self)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(f"Dettagli Oggetto - Slot #{idx+1}")
        win.minsize(420, 480)
        
        body = tk.Frame(win, bg=SURFACE_COLOR, padx=14, pady=12)
        body.pack(fill=tk.BOTH, expand=True)
        
        icon = get_item_icon(item)
        name = item.get("name", _t("sheet_item"))
        
        hdr = tk.Frame(body, bg=SURFACE_COLOR)
        hdr.pack(fill=tk.X, pady=(0, 8))
        tk.Label(hdr, text=f"{icon} {name}", font=FONT_TITLE, fg=ACCENT_GOLD, bg=SURFACE_COLOR).pack(side=tk.LEFT)
        
        tk.Label(body, text="Nome:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        name_entry = ttk.Entry(body)
        name_entry.insert(0, name)
        name_entry.config(state="readonly")
        name_entry.pack(fill=tk.X, pady=(0, 4))
        
        tk.Label(body, text="Tipo / Categoria:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        type_combo = ttk.Combobox(body, values=["Arma", "Armatura", "Scudo", "Pozione", "Pergamena", "Attrezzi", "Equipaggiamento", "Altro"], state="disabled")
        type_combo.set(item.get("type", "Equipaggiamento"))
        type_combo.pack(fill=tk.X, pady=(0, 4))
        
        tk.Label(body, text=_t("lbl_container"), font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 1))
        current_container = item.get("container")
        if not current_container:
            itype = str(item.get("type", "")).strip().lower()
            current_container = "equipped" if itype in ("arma", "armatura", "scudo", "weapon", "armor", "shield") else "backpack"
            
        container_opts = [
            ("backpack", _t("container_backpack")),
            ("equipped", _t("container_equipped")),
            ("bag_of_holding", _t("container_bag_of_holding")),
            ("haversack", _t("container_haversack")),
            ("mount", _t("container_mount")),
        ]
        container_combo = ttk.Combobox(body, values=[label for code, label in container_opts], state="readonly")
        selected_idx = 0
        for opt_idx, (code, label) in enumerate(container_opts):
            if code == current_container:
                selected_idx = opt_idx
                break
        container_combo.current(selected_idx)
        container_combo.pack(fill=tk.X, pady=(0, 2))

        # Pulsanti rapidi cambio contenitore
        from client.character_manager import CONTAINERS
        c_quick_frame = tk.Frame(body, bg=SURFACE_COLOR)
        c_quick_frame.pack(fill=tk.X, pady=(2, 6))
        tk.Label(c_quick_frame, text="Sposta rapido:", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        for opt_idx, (code, label) in enumerate(container_opts):
            c_icon = CONTAINERS.get(code, {}).get("icon", "📦")
            btn_cq = ttk.Button(
                c_quick_frame, text=c_icon, width=3,
                command=lambda oi=opt_idx: container_combo.current(oi)
            )
            btn_cq.pack(side=tk.LEFT, padx=1)
            ToolTip(btn_cq, f"Imposta collocazione: {label}")

        qp_frame = tk.Frame(body, bg=SURFACE_COLOR)
        qp_frame.pack(fill=tk.X, pady=4)
        
        tk.Label(qp_frame, text="Quantità:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        initial_qty = max(1, int(item.get("qty", 1) or 1))
        qty_var = tk.IntVar(value=initial_qty)
        ttk.Entry(qp_frame, textvariable=qty_var, width=5, justify="center", state="readonly" if self.is_connected else "normal").pack(side=tk.LEFT, padx=(0, 14))

        tk.Label(qp_frame, text="Peso Unitario (lbs):", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        w_var = tk.DoubleVar(value=item.get("weight", 0.0))
        ttk.Entry(qp_frame, textvariable=w_var, width=5, justify="center", state="readonly" if self.is_connected else "normal").pack(side=tk.LEFT)
        
        attune_var = tk.BooleanVar(value=item.get("attuned", False))
        cb_attune = ttk.Checkbutton(body, text="Oggetto Sintonizzato 🔮", variable=attune_var)
        cb_attune.pack(anchor="w", pady=4)

        from common.item_modifiers import detect_item_charges_defaults
        detect_item_charges_defaults(item)
        c_max_init = int(item.get("charges_max", 0) or 0)
        c_cur_init = int(item.get("charges_current", c_max_init) or 0)
        c_rec_init = str(item.get("recharge_dice", "") or "")

        charges_row = tk.Frame(body, bg=SURFACE_COLOR)
        charges_row.pack(fill=tk.X, pady=(2, 4))
        tk.Label(charges_row, text="⚡ Cariche (Attuali / Max):", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        charges_cur_var = tk.IntVar(value=c_cur_init)
        charges_max_var = tk.IntVar(value=c_max_init)
        ttk.Spinbox(charges_row, from_=0, to=100, textvariable=charges_cur_var, width=4, justify="center").pack(side=tk.LEFT)
        tk.Label(charges_row, text="/", font=FONT_BOLD, fg=TEXT_MUTED, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=2)
        ttk.Spinbox(charges_row, from_=0, to=100, textvariable=charges_max_var, width=4, justify="center").pack(side=tk.LEFT, padx=(0, 10))
        tk.Label(charges_row, text="Ricarica Alba:", font=FONT_SMALL, fg=TEXT_MUTED, bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(0, 4))
        recharge_var = tk.StringVar(value=c_rec_init)
        ttk.Entry(charges_row, textvariable=recharge_var, width=8, justify="center").pack(side=tk.LEFT)
        
        tk.Label(body, text="Descrizione / Proprietà:", font=FONT_BOLD, fg=TEXT_COLOR, bg=SURFACE_COLOR).pack(anchor="w", pady=(4, 1))
        desc_text = tk.Text(body, height=5, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, font=FONT_MAIN, wrap=tk.WORD, highlightbackground=BORDER_COLOR, highlightthickness=1)
        desc_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        desc_text.insert("1.0", item.get("desc", ""))
        
        btn_frame = tk.Frame(body, bg=SURFACE_COLOR)
        btn_frame.pack(fill=tk.X, pady=4)
        
        def save_item():
            if not attune_var.get() and item.get("attuned", False):
                from common.item_modifiers import can_unattune_item
                ok_un, reason_un = can_unattune_item(item)
                if not ok_un:
                    messagebox.showwarning("Oggetto Maledetto", reason_un, parent=win)
                    attune_var.set(True)
                    return
            if attune_var.get() and not item.get("attuned", False):
                from common.feats_and_classes import check_attunement_prerequisites
                from common.dnd5e_tables import entity_get_class_level
                ok_pr, reason_pr = check_attunement_prerequisites(self.character, item)
                if not ok_pr:
                    messagebox.showwarning("Prerequisiti di Sintonia", reason_pr, parent=win)
                    attune_var.set(False)
                    return
                art_lvl = entity_get_class_level(self.character, "artefice", "artificer") if hasattr(self, "character") else 0
                max_attune = 6 if art_lvl >= 18 else (5 if art_lvl >= 14 else (4 if art_lvl >= 10 else 3))

                cur_name = str(item.get("name", "")).strip().lower()
                for idx_i, it_i in enumerate(self.character.inventory_grid):
                    if it_i and idx_i != idx and it_i.get("attuned", False):
                        if cur_name and str(it_i.get("name", "")).strip().lower() == cur_name:
                            messagebox.showwarning("Sintonia Duplicata", "Secondo le regole D&D 5e (PHB p. 138), una creatura non può sintonizzarti con più di una copia dello stesso oggetto magico!", parent=win)
                            return

                current_attuned = sum(
                    1 for idx_i, it_i in enumerate(self.character.inventory_grid)
                    if it_i and idx_i != idx and it_i.get("attuned", False)
                )
                if current_attuned >= max_attune:
                    messagebox.showwarning("Limite Sintonia", f"Non puoi sintonizzarti con più di {max_attune} oggetti magici contemporaneamente!", parent=win)
                    return
            if not self.is_connected:
                try:
                    item["qty"] = max(0, int(qty_var.get()))
                except (ValueError, tk.TclError):
                    item["qty"] = initial_qty
                try:
                    item["weight"] = max(0.0, float(w_var.get()))
                except (ValueError, tk.TclError):
                    pass
            else:
                item["qty"] = initial_qty
            item["attuned"] = attune_var.get()
            item["desc"] = desc_text.get("1.0", tk.END).strip()
            try:
                mx_c = max(0, int(charges_max_var.get() or 0))
                cur_c = max(0, min(mx_c, int(charges_cur_var.get() or 0)))
                if mx_c > 0:
                    item["charges_max"] = mx_c
                    item["charges_current"] = cur_c
                    item["recharge_dice"] = recharge_var.get().strip() or "1d6+1"
                else:
                    item.pop("charges_max", None)
                    item.pop("charges_current", None)
                    item.pop("recharge_dice", None)
            except (ValueError, tk.TclError):
                pass
            sel_c = container_combo.get()
            c_code = "backpack"
            for code, label in container_opts:
                if label == sel_c:
                    c_code = code
                    break
            item["container"] = c_code
            self.refresh_inventory_grid()
            self.recalculate_and_refresh_derived_stats()
            self._persist_and_sync_sheet()
            win.destroy()
            
        def discard():
            if not self.is_connected:
                messagebox.showwarning(
                    "Azione Non Consentita",
                    "Non puoi rimuovere o scartare oggetti dall'inventario in modalità offline.\n\n"
                    "La rimozione di oggetti richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                    parent=win
                )
                return
                
            it_name = item.get("name", "questo oggetto")
            if not getattr(self, "request_item_callback", None):
                messagebox.showwarning("Non Consentito", "In sessione multiplayer la rimozione di oggetti richiede l'approvazione del Master.", parent=win)
                return
                
            if messagebox.askyesno(
                "Richiesta Rimozione al Master",
                f"Vuoi inviare la richiesta di rimozione per '{it_name}' (Slot #{idx+1}) al Dungeon Master per approvazione?",
                parent=win
            ):
                sent = self.request_item_callback({"name": it_name, "action": "remove", "type": item.get("type", "")}, slot_idx=idx)
                if sent:
                    win.destroy()
                    messagebox.showinfo(
                        "Richiesta Inviata",
                        f"Richiesta di rimozione per '{it_name}' inviata al Master!\nL'oggetto verrà rimosso dallo zaino una volta approvato.",
                        parent=self
                    )
                
        def trade():
            if not hasattr(self, 'players_list_callback') or not hasattr(self, 'trade_callback'):
                messagebox.showinfo("Offline", "Funzione non disponibile offline.", parent=win)
                return
            players = self.players_list_callback()
            if not players:
                messagebox.showinfo("Nessuno", "Non ci sono altri giocatori connessi.", parent=win)
                return
            target = simpledialog.askstring("Dona Oggetto", "A chi vuoi donare l'oggetto?\nScegli tra: " + ", ".join(players), parent=win)
            if target and target in players:
                item_qty = int(item.get("qty", 1) or 1)
                donate_qty = 1
                if item_qty > 1:
                    donate_qty = simpledialog.askinteger("Quantità", f"Quante unità di {item.get('name')} vuoi donare? (1-{item_qty}):", parent=win, minvalue=1, maxvalue=item_qty)
                    if not donate_qty:
                        return
                item_to_send = dict(item)
                item_to_send["qty"] = donate_qty
                item_to_send["_from_slot"] = idx
                if donate_qty >= item_qty:
                    self.character.inventory_grid[idx] = None
                else:
                    item["qty"] = item_qty - donate_qty
                self.refresh_inventory_grid()
                self.recalculate_and_refresh_derived_stats()
                if getattr(self, "manager", None):
                    self.manager.update_character(self.character)
                    if hasattr(self.manager, 'save_characters'):
                        self.manager.save_characters()
                self.trade_callback(item_to_send, target)
                win.destroy()
            elif target:
                messagebox.showerror("Errore", "Giocatore non trovato.", parent=win)
                
        if int(item.get("charges_max", 0) or 0) > 0:
            def _use_charge():
                ok_c, msg_c = self.character.use_item_charge(idx, 1)
                charges_cur_var.set(int(item.get("charges_current", 0) or 0))
                self.refresh_inventory_grid()
                self._persist_and_sync_sheet()
                if self.roll_callback and ok_c:
                    self.roll_callback("0d0", msg_c)
                messagebox.showinfo("Cariche Oggetto Magico", msg_c, parent=win)
            ttk.Button(btn_frame, text="⚡ Usa 1 Carica", command=_use_charge, style="Gold.TButton").pack(side=tk.LEFT, padx=2)

        if self.is_spendable_item(item):
            def _use_one():
                win.destroy()
                self.spend_consumable(idx, 1)
            ttk.Button(btn_frame, text="🏹 Spendi 1", command=_use_one, style="Gold.TButton").pack(side=tk.LEFT, padx=2)
            
            def _spend_custom():
                win.destroy()
                self.prompt_spend_custom_amount(idx)
            ttk.Button(btn_frame, text="🔢 Spendi...", command=_spend_custom).pack(side=tk.LEFT, padx=2)
            
        from common.starter_equipment import get_pack_contents
        if get_pack_contents(item.get("name", "")):
            def _unpack():
                win.destroy()
                self.unpack_starter_pack(idx)
            ttk.Button(btn_frame, text="📦 Spacchetta", command=_unpack, style="Gold.TButton").pack(side=tk.LEFT, padx=2)

        ttk.Button(btn_frame, text="💾 Salva", command=save_item, style="Gold.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="🤝 Dona", command=trade).pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="🗑️ Scarta", command=discard, style="Danger.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="Chiudi", command=win.destroy).pack(side=tk.RIGHT, padx=3)

    def open_inventory_compendium_for_slot(self, slot_idx):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi aggiungere oggetti all'inventario dal Compendio in modalità offline.\n\n"
                "L'importazione di oggetti richiede l'approvazione del Dungeon Master durante una sessione di gioco connessa.",
                parent=self
            )
            return
        from server.compendium_ui import CompendiumDialog
        def on_import(item_data, category):
            self.import_from_compendium_to_slot(item_data, category, slot_idx)
        CompendiumDialog(self.master, on_import_callback=on_import, is_dm=False)

    def import_from_compendium_to_slot(self, item_data, category, target_idx=None):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi aggiungere oggetti o incantesimi alla scheda senza l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
        if category == "Incantesimi":
            desc = item_data.get("desc", "")
            if isinstance(desc, list):
                desc = "\n".join(desc)
            spell_dict = {
                "name": item_data.get("name", ""),
                "level": item_data.get("level", 0),
                "time": item_data.get("casting_time", ""),
                "range": item_data.get("range", ""),
                "desc": desc
            }
            if self.custom_spell_request_callback:
                if messagebox.askyesno(
                    "Richiesta Approvazione al Master",
                    f"Incantesimo selezionato: ★ {spell_dict['name']} (Livello {spell_dict['level']})\n\n"
                    f"Vuoi inviare la richiesta di approvazione per questo incantesimo al Dungeon Master?",
                    parent=self
                ):
                    sent = self.custom_spell_request_callback(spell_dict)
                    if sent:
                        messagebox.showinfo("Richiesta Inviata", f"Richiesta per '{spell_dict['name']}' inviata al Master!\nRiceverai una notifica quando il Master risponderà.", parent=self)
            else:
                messagebox.showwarning("Non Connesso", "Devi essere connesso al server per richiedere l'approvazione di un incantesimo.", parent=self)
            return

        if target_idx is None:
            for i, it in enumerate(self.character.inventory_grid):
                if not it:
                    target_idx = i
                    break
        if target_idx is None:
            messagebox.showerror("Zaino Pieno", "Non c'è spazio nello zaino!")
            return
            
        desc = item_data.get("desc", "")
        if isinstance(desc, list):
            desc = "\n".join(desc)
            
        weight = 0.0
        try:
            weight = float(item_data.get("weight", 0.0) or 0.0)
        except (ValueError, TypeError):
            weight = 0.0
            
        cat_lower = str(category).lower()
        default_c = "equipped" if any(k in cat_lower for k in ["arma", "armatura", "scudo", "weapon", "armor", "shield"]) else "backpack"
        raw_req_att = item_data.get("requires_attunement")
        if isinstance(raw_req_att, bool):
            req_att = raw_req_att
        elif isinstance(raw_req_att, str):
            req_str = raw_req_att.strip().lower()
            req_att = bool(req_str) and req_str not in ("false", "no", "none", "0")
        else:
            desc_low = str(desc).lower()
            req_att = (
                "requires attunement" in desc_low
                or "richiede sintonia" in desc_low
                or "richiede sintonizzazione" in desc_low
            )
        entry = {
            "name": item_data.get("name"),
            "type": category,
            "qty": 1,
            "weight": weight,
            "attuned": False,
            "requires_attunement": req_att,
            "desc": desc,
            "container": default_c
        }
        if self.is_connected:
            if self.request_item_callback:
                self.request_item_callback(entry, target_idx)
                messagebox.showinfo("Richiesta Inviata", _t("msg_item_approval_sent", item=item_data.get('name')), parent=self)
            else:
                messagebox.showwarning("Non Consentito", "L'importazione di oggetti richiede l'approvazione del Dungeon Master.", parent=self)
            return

    def toggle_drop_backpack(self):
        new_state = self.character.toggle_drop_backpack()
        self._persist_and_sync_sheet()
            
        self.refresh_inventory_grid()
        self.recalculate_and_refresh_derived_stats()
        self.calculate_total_weight()
        
        char_name = getattr(self.character, "name", "Eroe")
        if new_state:
            chat_msg = _t("msg_backpack_dropped", name=char_name)
        else:
            chat_msg = _t("msg_backpack_picked_up", name=char_name)
            
        if hasattr(self, 'roll_callback') and self.roll_callback:
            try:
                self.roll_callback("0d0", chat_msg)
            except Exception:
                pass
                
        if hasattr(self, 'on_save_callback') and self.on_save_callback:
            try:
                self.on_save_callback(self.character)
            except Exception:
                pass

    def open_inventory_compendium(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi aggiungere oggetti all'inventario dal Compendio in modalità offline.\n\n"
                "L'importazione di oggetti richiede l'approvazione del Dungeon Master durante una sessione di gioco connessa.",
                parent=self
            )
            return
        from server.compendium_ui import CompendiumDialog
        CompendiumDialog(self.master, on_import_callback=self.import_from_compendium, is_dm=False)

    def import_from_compendium(self, item_data, category):
        return self.import_from_compendium_to_slot(item_data, category, None)

    def _adjust_hp_quick(self, delta: int):
        # Bloccato anti-cheat sia online che offline: i PF si modificano tramite Riposi, Pozioni o azioni del DM
        return

    def save_character(self, event=None, close_after=True):
        try:
            if not self.is_connected:
                new_nm = self.name_var.get().strip()
                if new_nm:
                    self.character.name = new_nm
            self.character.campaign = self.campaign_var.get()
            if hasattr(self, "background_var"):
                self.character.background = self.background_var.get().strip()
            if hasattr(self, "alignment_var"):
                self.character.alignment = self.alignment_var.get().strip()
            if hasattr(self, "speed_unit_var"):
                self.character.speed_unit = self.speed_unit_var.get()
                set_distance_unit(self.character.speed_unit)
            
            if self.is_connected:
                approval_fields = [
                    ("journal_notes", "Biografia & Diario"),
                    ("notes", "Appunti di Sessione"),
                    ("features", "Tratti & Privilegi")
                ]
                for attr_key, disp_name in approval_fields:
                    if attr_key in self.text_widgets:
                        new_val = self.text_widgets[attr_key].get("1.0", tk.END).strip()
                        initial_val = self._initial_text_fields.get(attr_key, getattr(self.character, attr_key, "")).strip()
                        if new_val != initial_val:
                            if messagebox.askyesno(
                                "Richiesta Approvazione al Master",
                                f"Hai modificato la sezione '{disp_name}'.\n\n"
                                f"Sei in sessione multiplayer: per applicare queste modifiche è richiesta l'approvazione del Dungeon Master.\n\n"
                                f"Vuoi inviare la richiesta di approvazione al Master ora?",
                                parent=self
                            ):
                                if self.request_journal_approval_callback:
                                    self.request_journal_approval_callback(attr_key, new_val, title=f"Aggiornamento {disp_name}")
                            setattr(self.character, attr_key, initial_val)
                    elif attr_key == "features" and hasattr(self.character, "features_list"):
                        serialized = serialize_features_list(self.character.features_list)
                        initial_val = self._initial_text_fields.get("features", getattr(self.character, "features", "")).strip()
                        if serialized != initial_val:
                            if messagebox.askyesno(
                                "Richiesta Approvazione al Master",
                                "Hai modificato i Tratti & Privilegi del personaggio.\n\n"
                                "Sei in sessione multiplayer: per applicare queste modifiche è richiesta l'approvazione del Dungeon Master.\n\n"
                                "Vuoi inviare la richiesta di approvazione al Master ora?",
                                parent=self
                            ):
                                if self.request_journal_approval_callback:
                                    self.request_journal_approval_callback("features", serialized, title="Aggiornamento Tratti & Privilegi")
                            setattr(self.character, "features", initial_val)
            else:
                for attr in ("journal_notes", "notes"):
                    if attr in self.text_widgets:
                        val = self.text_widgets[attr].get("1.0", tk.END).strip()
                        setattr(self.character, attr, val)
                
            if not hasattr(self.character, "currency"):
                self.character.currency = {"MR": 0, "MA": 0, "ME": 0, "MO": 0, "MP": 0}
            currency_blocked = False
            for coin, var in self.currency_vars.items():
                try:
                    val = max(0, int(var.get()))
                    if hasattr(self, "initial_currency"):
                        init_val = int(self.initial_currency.get(coin, self.character.currency.get(coin, 0)) or 0)
                        if val > init_val:
                            val = init_val
                            var.set(init_val)
                            currency_blocked = True
                    self.character.currency[coin] = val
                except (tk.TclError, ValueError):
                    pass
            if currency_blocked:
                messagebox.showwarning("Valuta Bloccata", _t("msg_currency_locked_online"), parent=self)
                
            # Salva slot incantesimi (i massimi sono protetti, gli attuali includono eventuali slot temporanei di Fonte di Magia)
            if not hasattr(self.character, "spell_slots"):
                self.character.spell_slots = {}
            flex_map = getattr(self.character, "flexible_casting_slots", None)
            if not isinstance(flex_map, dict):
                flex_map = {}
                self.character.flexible_casting_slots = flex_map
            for lvl, vars_ in self.slot_vars.items():
                existing_slot = self.character.spell_slots.get(lvl, {})
                if isinstance(existing_slot, dict):
                    auth_max = int(existing_slot.get("max", vars_["max"].get()) or 0)
                    existing_cur = int(existing_slot.get("current", 0) or 0)
                elif isinstance(existing_slot, list) and len(existing_slot) >= 2:
                    auth_max = int(existing_slot[1] or 0)
                    existing_cur = int(existing_slot[0] or 0)
                else:
                    auth_max = 0
                    existing_cur = 0
                temp_cnt = max(0, int(flex_map.get(lvl, 0) or 0))
                allowed_cur_max = max(auth_max + temp_cnt, existing_cur if temp_cnt > 0 else auth_max)
                cur_slot = max(0, min(allowed_cur_max, int(vars_["current"].get() or 0)))
                if temp_cnt > 0 and cur_slot < existing_cur:
                    new_temp = min(max(0, temp_cnt - (existing_cur - cur_slot)), cur_slot)
                    if new_temp > 0:
                        flex_map[lvl] = new_temp
                    else:
                        flex_map.pop(lvl, None)
                vars_["max"].set(auth_max)
                vars_["current"].set(cur_slot)
                self.character.spell_slots[lvl] = {"max": auth_max, "current": cur_slot}
                
            # Salva peso e sintonia inventario (supporto dinamico > 25 slot)
            if hasattr(self, 'weight_vars') and hasattr(self, 'attuned_vars'):
                slot_limit = min(len(self.character.inventory_grid), len(self.weight_vars), len(self.attuned_vars))
                for i in range(slot_limit):
                    item = self.character.inventory_grid[i]
                    if item:
                        try:
                            new_w = float(self.weight_vars[i].get())
                            if new_w > 0 or not item.get("weight"):
                                item["weight"] = max(0.0, new_w)
                        except (tk.TclError, ValueError):
                            pass
                        item["attuned"] = self.attuned_vars[i].get()
                
            self._safe_update_character()
            self._safe_save_characters()
            if not self.is_connected:
                self._initial_text_fields["journal_notes"] = getattr(self.character, "journal_notes", "")
                self._initial_text_fields["notes"] = getattr(self.character, "notes", "")
            self._capture_initial_state()
            if hasattr(self, "lbl_sheet_banner") and self.lbl_sheet_banner.winfo_exists():
                self.lbl_sheet_banner.config(
                    text=f"📜 {_t('sheet_title')} • {self.character.name} (Livello {self.character.level} {self.character.char_class})"
                )
            
            if self.on_save_callback:
                self.on_save_callback(self.character)
                
            if close_after:
                self.close_sheet()
        except (ValueError, tk.TclError):
            messagebox.showerror("Errore", "Assicurati di inserire valori numerici validi nei campi numerici.")

    def _on_speed_unit_changed(self, event=None):
        new_u = self.speed_unit_var.get()
        old_u = getattr(self, "_last_speed_unit", new_u)
        if new_u != old_u:
            try:
                cur_val = float(str(self.speed_var.get()).replace(",", "."))
                converted = convert_speed_value(cur_val, old_u, new_u)
                self.speed_var.set(str(converted))
                self.character.speed = int(converted) if converted == int(converted) else round(converted, 1)
            except (ValueError, TypeError):
                fallback = 9 if new_u == "m" else 30
                self.speed_var.set(str(fallback))
                self.character.speed = fallback
            self._last_speed_unit = new_u
            self.character.speed_unit = new_u
            set_distance_unit(new_u)

    def _on_save_prof_changed(self):
        new_profs = [attr for attr, v in getattr(self, "save_prof_vars", {}).items() if v.get() == 1]
        self.character.saving_throw_proficiencies = new_profs
        self.update_save_modifiers()

    def update_save_modifiers(self):
        if not hasattr(self, "save_mod_labels"):
            return
        for attr, lbl in self.save_mod_labels.items():
            bonus = self.character.get_effective_save_bonus(attr)
            lbl.config(text=f"+{bonus}" if bonus >= 0 else str(bonus))

    def roll_save(self, stat_name):
        if not self.roll_callback: return
        try:
            save_mod = self.character.get_effective_save_bonus(stat_name)
            mod_str = f"+{save_mod}" if save_mod >= 0 else str(save_mod)
            formula = f"1d20{mod_str}"
            adv_state = self.adv_dis_var.get()
            if adv_state in ("Vantaggio", _t("adv_advantage")):
                formula += " adv"
            elif adv_state in ("Svantaggio", _t("adv_disadvantage")):
                formula += " dis"
            if hasattr(self.character, "has_halfling_luck") and self.character.has_halfling_luck():
                formula += " halfling"
            self.adv_dis_var.set(_t("adv_normal"))
            self.roll_callback(formula, f"TS {stat_name}")
        except Exception:
            pass

    def roll_stat(self, stat_name, stat_val):
        if not self.roll_callback: return
        try:
            if hasattr(self, "character") and hasattr(self.character, "get_effective_attribute"):
                val = self.character.get_effective_attribute(stat_name)
            else:
                val = int(stat_val)
            mod = (val - 10) // 2
            mod_str = f"+{mod}" if mod >= 0 else str(mod)
            
            formula = f"1d20{mod_str}"
            adv_state = self.adv_dis_var.get()
            if adv_state in ("Vantaggio", _t("adv_advantage")):
                formula += " adv"
            elif adv_state in ("Svantaggio", _t("adv_disadvantage")):
                formula += " dis"
            if hasattr(self.character, "has_halfling_luck") and self.character.has_halfling_luck():
                formula += " halfling"
                
            self.adv_dis_var.set(_t("adv_normal"))
            self.roll_callback(formula, f"Check {stat_name}")
        except (ValueError, tk.TclError):
            pass

    def roll_skill(self, skill_name, stat_name):
        if not self.roll_callback: return
        try:
            if hasattr(self, "character") and hasattr(self.character, "get_modifier"):
                stat_mod = self.character.get_modifier(stat_name)
            else:
                stat_val = int(self.attr_vars[stat_name].get())
                stat_mod = (stat_val - 10) // 2
            
            prof_level = self.skill_vars[skill_name].get()
            level = 1
            try:
                level = int(self.level_var.get())
            except (ValueError, AttributeError, tk.TclError):
                level = getattr(self.character, "level", 1) or 1
            prof_bonus = ((max(1, int(level)) - 1) // 4) + 2
            
            from common.feats_and_classes import get_jack_or_remarkable_bonus, check_tool_synergy_xgte
            bonus_extra = get_jack_or_remarkable_bonus(self.character, stat_name, is_proficient=(prof_level > 0)) if hasattr(self, "character") else 0
            total_mod = stat_mod + (prof_bonus * prof_level) + bonus_extra
            mod_str = f"+{total_mod}" if total_mod >= 0 else str(total_mod)
            
            formula = f"1d20{mod_str}"
            adv_state = self.adv_dis_var.get()
            synergy_note = ""
            if adv_state in ("Vantaggio", _t("adv_advantage")):
                formula += " adv"
            elif adv_state in ("Svantaggio", _t("adv_disadvantage")):
                formula += " dis"
            elif hasattr(self, "character") and check_tool_synergy_xgte(self.character, skill_name):
                formula += " adv"
                synergy_note = " [Sinergia Strumento XGtE]"
            if hasattr(self.character, "has_halfling_luck") and self.character.has_halfling_luck():
                formula += " halfling"
            if prof_level > 0 and hasattr(self.character, "has_reliable_talent") and self.character.has_reliable_talent():
                formula += " reliable"
                
            self.adv_dis_var.set(_t("adv_normal"))
            self.roll_callback(formula, f"Check {skill_name}{synergy_note}")
        except (ValueError, tk.TclError):
            pass

    def roll_initiative(self):
        if not self.roll_callback: return
        try:
            if hasattr(self, "character") and hasattr(self.character, "get_initiative_bonus"):
                mod = self.character.get_initiative_bonus()
            elif hasattr(self, "character") and hasattr(self.character, "get_modifier"):
                mod = self.character.get_modifier("DES")
                char_class = str(getattr(self.character, "char_class", "")).lower()
                lvl = int(getattr(self.character, "level", 1) or 1)
                if ("bardo" in char_class or "bard" in char_class) and lvl >= 2:
                    pb = ((lvl - 1) // 4) + 2
                    mod += pb // 2
            else:
                des_val = int(self.attr_vars["DES"].get())
                mod = (des_val - 10) // 2

            mod_str = f"+{mod}" if mod >= 0 else str(mod)
            
            formula = f"1d20{mod_str}"
            adv_state = self.adv_dis_var.get()
            if adv_state in ("Vantaggio", _t("adv_advantage")):
                formula += " adv"
            elif adv_state in ("Svantaggio", _t("adv_disadvantage")):
                formula += " dis"
            if hasattr(self.character, "has_halfling_luck") and self.character.has_halfling_luck():
                formula += " halfling"

            self.adv_dis_var.set(_t("adv_normal"))
            self.roll_callback(formula, "Iniziativa")
        except (ValueError, tk.TclError):
            pass

    def short_rest(self):
        VitalsPanel.short_rest(self)

    def long_rest(self):
        VitalsPanel.long_rest(self)

    def roll_death_save(self):
        VitalsPanel.roll_death_save(self)

    def update_dynamic_stats(self):
        self.hp_cur_var.set(self.character.hp_current)
        self.hp_max_var.set(self.character.hp_max)
        raw_init = getattr(self.character, "initiative", 0) or 0
        eff_init = self.character.get_initiative_bonus() if (raw_init == 0 and hasattr(self.character, "get_initiative_bonus")) else raw_init
        self.init_var.set(int(eff_init))
        try:
            from common.srd_offline import normalize_ac_value
            if hasattr(self, "ac_var"):
                self.ac_var.set(normalize_ac_value(getattr(self.character, "ac", 10)))
        except Exception:
            pass
        if hasattr(self, "speed_var") and hasattr(self.character, "get_effective_speed"):
            try:
                self.speed_var.set(str(self.character.get_effective_speed()))
            except Exception:
                pass
        if hasattr(self, "update_inspiration_ui"):
            self.update_inspiration_ui()
        if hasattr(self, "update_death_saves_ui"):
            self.update_death_saves_ui()
        if hasattr(self, "update_save_modifiers"):
            self.update_save_modifiers()
        if hasattr(self, "update_skill_modifiers"):
            self.update_skill_modifiers()
        if hasattr(self, "_update_vitals_display"):
            self._update_vitals_display()
        if "Morto" in getattr(self.character, "conditions", []):
            self.death_label.grid()
        else:
            self.death_label.grid_remove()

    def update_death_saves_ui(self):
        try:
            hp = self.hp_cur_var.get()
        except tk.TclError:
            hp = 1
            
        if hp <= 0:
            self.death_saves_frame.pack(fill=tk.X, pady=(0, 6))
        else:
            self.death_saves_frame.pack_forget()
            if hasattr(self.character, "death_saves"):
                if self.character.death_saves.get("successes", 0) != 0 or self.character.death_saves.get("failures", 0) != 0:
                    self.character.death_saves["successes"] = 0
                    self.character.death_saves["failures"] = 0
                    self._safe_save_characters()
            
        if not hasattr(self.character, "death_saves"):
            self.character.death_saves = {"successes": 0, "failures": 0}
            
        succ = self.character.death_saves["successes"]
        fail = self.character.death_saves["failures"]
        for i in range(3):
            self.ds_succ_vars[i].set(i < succ)
            self.ds_fail_vars[i].set(i < fail)

    def level_up(self):
        from .progression_ui import LevelUpDialog
        LevelUpDialog(self, self.character, self.on_level_up_applied)
        
    def on_level_up_applied(self):
        self._safe_update_character()
        self._safe_save_characters()
        self.load_data()
        if hasattr(self, "on_save_callback") and self.on_save_callback:
            try: self.on_save_callback(self.character)
            except Exception: pass
        if self.is_connected and getattr(self, "network", None):
            from common.protocol import make_update_full_sheet_request, make_chat
            self.network.send(make_update_full_sheet_request(self.character.to_dict()))
            self.network.send(make_chat(f"🎉 [PROGRESSIONE] {self.character.name} è salito al Livello {self.character.level}! (PF Max: {self.character.hp_max})"))



    def update_inspiration_ui(self):
        if not hasattr(self, 'btn_inspiration'): return
        has_insp = getattr(self.character, "has_inspiration", False)
        if has_insp:
            self.btn_inspiration.config(text="⭐ ISPIRAZIONE ATTIVA (Clicca per Usare)", bg=ACCENT_GOLD, fg=TEXT_DARK)
        else:
            self.btn_inspiration.config(text="☆ Nessuna Ispirazione (Assegnata dal DM)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED)

    def set_inspiration(self, val: bool):
        self.character.has_inspiration = val
        self.update_inspiration_ui()

    def on_inspiration_clicked(self):
        has_insp = getattr(self.character, "has_inspiration", False)
        if has_insp:
            if messagebox.askyesno("Consuma Ispirazione", "Vuoi consumare l'Ispirazione per impostare VANTAGGIO al tuo prossimo tiro?", parent=self):
                self.character.has_inspiration = False
                self.adv_dis_var.set(_t("adv_advantage"))
                self.update_inspiration_ui()
                self._safe_update_character()
                self._safe_save_characters()
                if getattr(self, "on_save_callback", None):
                    try:
                        self.on_save_callback(self.character)
                    except Exception:
                        pass
                elif self.is_connected and getattr(self, "network", None):
                    try:
                        from common.protocol import make_update_full_sheet_request
                        self.network.send(make_update_full_sheet_request(self.character.to_dict()))
                    except Exception:
                        pass
                if self.roll_callback:
                    self.roll_callback("0d0", f"⭐ {self.character.name} consuma la propria Ispirazione per ottenere Vantaggio!")
        else:
            messagebox.showinfo("Ispirazione 5e", "L'Ispirazione è un dono conferito dal Dungeon Master per idee brillanti, eroismo o eccellente interpretazione di ruolo!\n\nIl DM può assegnartela dal menu contestuale del tuo token.", parent=self)

    def create_weapons_tab(self, parent_frame):
        bar = tk.Frame(parent_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        bar.pack(fill=tk.X, pady=(0, 6))
        
        self.lbl_weapons_hdr = tk.Label(bar, text=_t("sheet_weapons_header"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_weapons_hdr.pack(side=tk.LEFT)
        add_w_txt = (_t("btn_request_item", default="+ Richiedi Arma") if get_language() == "it" else "+ Request Weapon") if self.is_connected else _t("sheet_weapons_add")
        self.btn_add_weapon = ttk.Button(bar, text=add_w_txt, command=self.open_add_weapon_dialog, style="Gold.TButton")
        btn_add_w = self.btn_add_weapon
        btn_add_w.pack(side=tk.RIGHT)
        ToolTip(btn_add_w, "Invia richiesta al Master per una nuova arma" if self.is_connected else "L'aggiunta di armi richiede l'approvazione del Master in sessione")
        
        canvas = tk.Canvas(parent_frame, bg=BG_COLOR, highlightthickness=0)
        sb = ttk.Scrollbar(parent_frame, orient=tk.VERTICAL, command=canvas.yview)
        self.weapons_cards_frame = tk.Frame(canvas, bg=BG_COLOR)
        
        self.weapons_cards_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        win_id = canvas.create_window((0, 0), window=self.weapons_cards_frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
        if hasattr(self, "_scroll_canvases"):
            self._scroll_canvases.insert(0, canvas)
        canvas.configure(yscrollcommand=sb.set)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.refresh_weapons_list()

    def refresh_weapons_list(self):
        CombatPanel.refresh_weapons_list(self)

    def execute_targeted_attack(self, weapon, total_txc, dmg_str, is_bonus_action=False, is_offhand=False):
        if getattr(self, "attack_callback", None):
            w_name = weapon.get("name", "Arma")
            d_type = weapon.get("damage_type", "Tagliente")
            from common.item_modifiers import get_weapon_effective_grip_and_dice, validate_weapon_attack_hand_occupancy
            eff_grip, _ = get_weapon_effective_grip_and_dice(self.character, weapon)
            ok_hands, reason_hands = validate_weapon_attack_hand_occupancy(
                self.character, weapon, grip=eff_grip, is_offhand=is_offhand
            )
            if not ok_hands:
                messagebox.showwarning("Mani Occupate", reason_hands, parent=self)
                return
            _ammo_decremented_locally = False
            if hasattr(self, "character") and hasattr(self.character, "find_ammunition"):
                ammo_item, _ = self.character.find_ammunition(w_name, include_empty=True)
                if ammo_item:
                    a_name = ammo_item.get("name", "Munizione")
                    try:
                        a_qty = int(ammo_item.get("qty", 1))
                    except (ValueError, TypeError):
                        a_qty = 1
                    if a_qty <= 0:
                        messagebox.showwarning("Munizioni Esaurite", f"⚠️ Non hai più {a_name} nello zaino per attaccare con {w_name}!", parent=self)
                        return
                    ammo_item["qty"] = a_qty - 1
                    _ammo_decremented_locally = True
                    self._safe_save_characters()
                    self.refresh_inventory_grid()
                    self.recalculate_and_refresh_derived_stats()
                    self.refresh_weapons_list()
            _w_prof = True
            if hasattr(self, "character"):
                try:
                    _, _, _pb_w, _, _ = CombatPanel.calculate_weapon_txc(self.character, weapon)
                    _w_prof = bool(_pb_w > 0)
                except Exception:
                    _w_prof = True
            extra_attack_args = {"weapon_proficient": _w_prof, "archery_applied": True}
            if _ammo_decremented_locally and ammo_item is not None:
                extra_attack_args["ammo_already_decremented"] = True
                extra_attack_args["ammo_remaining"] = max(0, int(ammo_item.get("qty", 0) or 0))
                extra_attack_args["ammo_item_name"] = str(ammo_item.get("name", ""))
            if is_bonus_action:
                extra_attack_args["is_bonus_action"] = True
            if is_offhand:
                extra_attack_args["is_offhand"] = True
            extra_attack_args["grip"] = eff_grip
            if eff_grip == "2h":
                extra_attack_args["is_two_handed"] = True
            if hasattr(self, "adv_dis_var"):
                try:
                    adv_val = str(self.adv_dis_var.get() or "").strip().lower()
                    if any(k in adv_val for k in ("svantaggio", "disadvantage")):
                        extra_attack_args["disadvantage"] = True
                    elif any(k in adv_val for k in ("vantaggio", "advantage")):
                        extra_attack_args["advantage"] = True
                except Exception:
                    pass
            if hasattr(self, "_divine_smite_var"):
                try:
                    smite_raw = str(self._divine_smite_var.get()).split()[0]
                    smite_val = int(smite_raw)
                    if smite_val > 0:
                        extra_attack_args["smite_slot"] = smite_val
                except Exception:
                    pass
            if hasattr(self, "_stunning_strike_var") and bool(self._stunning_strike_var.get()):
                extra_attack_args["use_stunning_strike"] = True

            self.attack_callback(w_name, total_txc, dmg_str, d_type, **extra_attack_args)
        else:
            self.execute_weapon_attack(weapon, total_txc)

    def open_add_weapon_dialog(self):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi aggiungere armi alla scheda autonomamente in modalità offline.\n\n"
                "L'assegnazione di nuove armi richiede l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
        def _on_save(w_data):
            payload = dict(w_data)
            payload["target_collection"] = "weapons"
            payload.setdefault("type", "Arma")
            if getattr(self, "request_item_callback", None):
                self.request_item_callback(payload)
                messagebox.showinfo("Richiesta Inviata", f"Richiesta di aggiunta per l'arma '{w_data.get('name')}' inviata al Master per approvazione!", parent=self)
            else:
                messagebox.showwarning("Non Consentito", "L'aggiunta di armi richiede l'approvazione del Dungeon Master.", parent=self)
        WeaponDialog(self, on_save_callback=_on_save)

    def open_edit_weapon_dialog(self, weapon, idx):
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                "Non puoi modificare le statistiche o i dadi danno delle armi in modalità offline.\n\n"
                "La modifica delle armi richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
        def _on_save(w_data):
            payload = dict(w_data)
            payload["target_collection"] = "weapons"
            payload["action"] = "edit"
            payload.setdefault("type", "Arma")
            if getattr(self, "request_item_callback", None):
                self.request_item_callback(payload, slot_idx=idx)
                messagebox.showinfo("Richiesta Inviata", f"Richiesta di modifica per l'arma '{w_data.get('name')}' inviata al Master per approvazione!", parent=self)
            else:
                messagebox.showwarning("Non Consentito", "La modifica delle armi richiede l'approvazione del Dungeon Master.", parent=self)
        WeaponDialog(self, weapon_data=weapon, on_save_callback=_on_save)

    def remove_weapon(self, idx):
        if idx >= len(self.character.weapons):
            return
        w_name = self.character.weapons[idx].get("name", "Arma")
        if not self.is_connected:
            messagebox.showwarning(
                "Azione Non Consentita",
                f"Non puoi rimuovere '{w_name}' dalla scheda in modalità offline.\n\n"
                "La rimozione di armi ed equipaggiamento richiede sempre l'approvazione del Dungeon Master durante una sessione di gioco.",
                parent=self
            )
            return
            
        if not getattr(self, "request_item_callback", None):
            messagebox.showwarning("Non Consentito", "In sessione multiplayer la rimozione di armi richiede l'approvazione del Master.", parent=self)
            return
            
        if messagebox.askyesno("Richiesta Rimozione al Master", f"Vuoi inviare la richiesta di rimozione per l'arma '{w_name}' al Dungeon Master?", parent=self):
            sent = self.request_item_callback({"name": w_name, "action": "remove", "type": "Arma", "target_collection": "weapons"}, slot_idx=idx)
            if sent:
                messagebox.showinfo("Richiesta Inviata", f"Richiesta di rimozione per '{w_name}' inviata al Master!", parent=self)

    def execute_weapon_attack(self, weapon, total_txc, is_offhand=False):
        import random
        from common.item_modifiers import validate_weapon_attack_hand_occupancy
        ok_hands, reason_hands = validate_weapon_attack_hand_occupancy(
            self.character, weapon, is_offhand=is_offhand
        )
        if not ok_hands:
            messagebox.showwarning("Mani Occupate", reason_hands, parent=self)
            return
        if getattr(self.character, "has_inspiration", False):
            if messagebox.askyesno("Usa Ispirazione", "Possiedi l'Ispirazione! Vuoi spenderla per ottenere VANTAGGIO a questo attacco?", parent=self):
                self.character.has_inspiration = False
                self.update_inspiration_ui()
                self.adv_dis_var.set(_t("adv_advantage"))
                self._safe_update_character()
                self._safe_save_characters()
                if getattr(self, "on_save_callback", None):
                    try:
                        self.on_save_callback(self.character)
                    except Exception:
                        pass
                elif self.is_connected and getattr(self, "network", None):
                    try:
                        from common.protocol import make_update_full_sheet_request
                        self.network.send(make_update_full_sheet_request(self.character.to_dict()))
                    except Exception:
                        pass
                
        adv_state = self.adv_dis_var.get()
        r1 = random.randint(1, 20)
        r2 = random.randint(1, 20)
        halfling_note = ""
        has_hl = hasattr(self.character, "has_halfling_luck") and self.character.has_halfling_luck()
        
        if adv_state in ("Vantaggio", _t("adv_advantage")):
            if has_hl and (r1 == 1 or r2 == 1):
                if r1 == 1:
                    r1 = random.randint(1, 20)
                elif r2 == 1:
                    r2 = random.randint(1, 20)
                halfling_note = " [🍀 Fortuna dell'Halfling: 1 ritirato!]"
            base_roll = max(r1, r2)
            rolls_str = f"max({r1}, {r2})"
        elif adv_state in ("Svantaggio", _t("adv_disadvantage")):
            if has_hl and (r1 == 1 or r2 == 1):
                if r1 == 1:
                    r1 = random.randint(1, 20)
                elif r2 == 1:
                    r2 = random.randint(1, 20)
                halfling_note = " [🍀 Fortuna dell'Halfling: 1 ritirato!]"
            base_roll = min(r1, r2)
            rolls_str = f"min({r1}, {r2})"
        else:
            if has_hl and r1 == 1:
                r1 = random.randint(1, 20)
                halfling_note = " [🍀 Fortuna dell'Halfling: 1 ritirato!]"
            base_roll = r1
            rolls_str = str(r1)
            
        total = base_roll + total_txc
        txc_sign = f"+{total_txc}" if total_txc >= 0 else str(total_txc)
        w_name = weapon.get("name", "Arma")
        
        crit_thr = self.character.get_crit_threshold() if hasattr(self.character, "get_crit_threshold") else 20
        is_crit = (base_roll >= crit_thr)
        is_fail = (base_roll == 1)
        weapon["_last_crit"] = is_crit
        
        ammo_item, ammo_idx = self.character.find_ammunition(weapon.get("name", ""), include_empty=True)
        ammo_note = ""
        if ammo_item:
            a_name = ammo_item.get("name", "Munizione")
            try:
                a_qty = int(ammo_item.get("qty", 1))
            except (ValueError, TypeError):
                a_qty = 1
            if a_qty > 0:
                ammo_item["qty"] = a_qty - 1
                ammo_note = f"\n🏹 Consumata 1x {a_name} (Rimanenti nello zaino: {ammo_item['qty']})."
                self._safe_save_characters()
                self.refresh_inventory_grid()
                self.recalculate_and_refresh_derived_stats()
                self.refresh_weapons_list()
                if self.is_connected and getattr(self, "network", None):
                    from common.protocol import make_update_full_sheet_request, make_chat
                    self.network.send(make_update_full_sheet_request(self.character.to_dict()))
                    self.network.send(make_chat(f"[MUNIZIONI] {self.character.name} ha consumato 1x {a_name} per l'attacco (Rimanenti: {ammo_item['qty']})."))
            else:
                messagebox.showwarning("Munizioni Esaurite", f"⚠️ Non hai più {a_name} nello zaino per attaccare con {w_name}!", parent=self)
                return

        adv_text = f" ({adv_state})" if adv_state not in ("Normale", _t("adv_normal"), "") else ""
        
        if is_crit:
            msg = f"⚔️ {self.character.name} attacca con {w_name}{adv_text}: [d20: {rolls_str}] {txc_sign} = {total} 🌟 COLPO CRITICO (20 Naturale)!{halfling_note}"
            messagebox.showinfo("COLPO CRITICO!", f"🌟 COLPO CRITICO!\nUn 20 Naturale con {w_name}!\nIl prossimo tiro dei danni raddoppierà automaticamente i dadi!")
        elif is_fail:
            msg = f"⚔️ {self.character.name} attacca con {w_name}{adv_text}: [d20: {rolls_str}] {txc_sign} = {total} 💀 FALLIMENTO CRITICO (1 Naturale)! Mancato automatico!{halfling_note}"
            messagebox.showwarning("FALLIMENTO CRITICO!", f"💀 FALLIMENTO CRITICO!\nUn 1 Naturale con {w_name}: l'attacco manca automaticamente il bersaglio!")
        else:
            msg = f"⚔️ {self.character.name} attacca con {w_name}{adv_text}: [d20: {rolls_str}] {txc_sign} = {total}{halfling_note}"
            
        msg += ammo_note
        self.adv_dis_var.set(_t("adv_normal"))
        if self.roll_callback:
            self.roll_callback("0d0", msg)
        else:
            messagebox.showinfo("Attacco Eseguito", msg)

    def execute_weapon_damage(self, weapon, dmg_mod, is_offhand=False):
        import random, re
        from common.item_modifiers import get_weapon_effective_grip_and_dice, validate_weapon_attack_hand_occupancy
        eff_grip, eff_dice = get_weapon_effective_grip_and_dice(self.character, weapon)
        ok_hands, reason_hands = validate_weapon_attack_hand_occupancy(
            self.character, weapon, grip=eff_grip, is_offhand=is_offhand
        )
        if not ok_hands:
            messagebox.showwarning("Mani Occupate", reason_hands, parent=self)
            return
        dice_expr = eff_dice
        is_crit = weapon.pop("_last_crit", False)
        
        m = re.match(r"(\d+)d(\d+)", dice_expr)
        if m:
            num_dice = int(m.group(1))
            die_sides = int(m.group(2))
        else:
            num_dice = 1
            die_sides = 8
            
        if is_crit:
            num_dice *= 2
            
        rolls = [random.randint(1, die_sides) for _ in range(num_dice)]
        gwf_note = ""
        if hasattr(self.character, "has_great_weapon_fighting") and self.character.has_great_weapon_fighting():
            if eff_grip == "2h":
                rerolled_any = False
                for i_r, val_r in enumerate(rolls):
                    if val_r in (1, 2):
                        rolls[i_r] = random.randint(1, die_sides)
                        rerolled_any = True
                if rerolled_any:
                    gwf_note = " [⚔️ Armi Possenti: ritirati 1/2]"
        dice_sum = sum(rolls)
        total = max(0, dice_sum + dmg_mod)
        
        w_name = weapon.get("name", "Arma")
        dmg_type = weapon.get("damage_type", "")
        crit_text = " ⭐ CRITICO (Dadi Raddoppiati!)" if is_crit else ""
        mod_sign = f"+{dmg_mod}" if dmg_mod >= 0 else str(dmg_mod)
        
        msg = f"💥 Danni {w_name}{crit_text}: [{'+'.join(map(str, rolls))}] {mod_sign} = {total} danni {dmg_type} ({num_dice}d{die_sides}{mod_sign}){gwf_note}"
        if self.roll_callback:
            self.roll_callback("0d0", msg)
        else:
            messagebox.showinfo("Danni", msg)

    def create_markdown_journal_tab(self, parent_frame, field_name, title, subtitle):
        hdr = tk.Frame(parent_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        hdr.pack(fill=tk.X, pady=(0, 4))

        left_box = tk.Frame(hdr, bg=SURFACE_COLOR)
        left_box.pack(fill=tk.X, pady=(0, 4))

        tk.Label(left_box, text=title, font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD, anchor="w").pack(anchor="w")
        tk.Label(left_box, text=subtitle, font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED, anchor="w", wraplength=360, justify=tk.LEFT).pack(anchor="w")

        btn_box = tk.Frame(hdr, bg=SURFACE_COLOR)
        btn_box.pack(fill=tk.X)

        j_btns = []
        if self.is_connected:
            badge = tk.Label(btn_box, text=_t("sheet_badge_dm_approval"), font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, padx=6, pady=2)
            j_btns.append(badge)

            btn_prop = ttk.Button(btn_box, text=_t("sheet_features_propose"), command=lambda f=field_name, t=title: self.propose_text_field_approval(f, t), style="Gold.TButton")
            j_btns.append(btn_prop)
        else:
            btn_save = ttk.Button(btn_box, text=_t("sheet_btn_save_changes"), command=lambda f=field_name: self.save_text_field_offline(f), style="Success.TButton")
            j_btns.append(btn_save)

        btn_toggle = ttk.Button(btn_box, text=_t("sheet_btn_edit_text"))
        j_btns.append(btn_toggle)

        if field_name == "journal_notes":
            btn_gen = ttk.Button(btn_box, text=_t("sheet_btn_generate_story"), command=self._generate_character_backstory, style="Gold.TButton")
            j_btns.append(btn_gen)

        for col_j in range(2):
            btn_box.columnconfigure(col_j, weight=1)
        for idx_j, jb in enumerate(j_btns):
            jb.grid(row=idx_j // 2, column=idx_j % 2, sticky="ew", padx=2, pady=1)

        body_container = tk.Frame(parent_frame, bg=SURFACE_COLOR)
        body_container.pack(fill=tk.BOTH, expand=True)

        preview_box = scrolledtext.ScrolledText(body_container, wrap=tk.WORD, font=FONT_MAIN, bg=SURFACE_COLOR, fg=TEXT_COLOR, padx=8, pady=8, highlightbackground=BORDER_COLOR, highlightthickness=1, width=24, height=6)
        configure_markdown_tags(preview_box)
        preview_box.config(state="disabled")

        edit_box = scrolledtext.ScrolledText(body_container, wrap=tk.WORD, font=FONT_MAIN, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=8, pady=8, highlightbackground=BORDER_COLOR, highlightthickness=1, width=24, height=6)
        
        self.text_widgets[field_name] = edit_box
        
        widgets_bundle = {
            "preview": preview_box,
            "edit": edit_box,
            "btn_toggle": btn_toggle,
            "mode": "preview"
        }
        self._markdown_widgets[field_name] = widgets_bundle
        
        def _toggle_mode():
            cur_mode = widgets_bundle["mode"]
            if cur_mode == "preview":
                preview_box.pack_forget()
                edit_box.pack(fill=tk.BOTH, expand=True)
                btn_toggle.config(text="👁️ Vista Formattata (Markdown)")
                widgets_bundle["mode"] = "edit"
                edit_box.focus_set()
            else:
                content = edit_box.get("1.0", tk.END).strip()
                render_markdown_to_widget(preview_box, content)
                edit_box.pack_forget()
                preview_box.pack(fill=tk.BOTH, expand=True)
                btn_toggle.config(text="✏️ Modifica Testo")
                widgets_bundle["mode"] = "preview"
                
        btn_toggle.config(command=_toggle_mode)
        preview_box.pack(fill=tk.BOTH, expand=True)

    def create_journal_tab(self, parent_frame):
        self.create_markdown_journal_tab(
            parent_frame, 
            field_name="journal_notes",
            title=_t("sheet_journal_title"),
            subtitle=_t("sheet_journal_sub")
        )

    def _generate_character_backstory(self):
        from common.backgrounds_data import generate_backstory
        edit_box = self.text_widgets.get("journal_notes")
        if not edit_box:
            return
        cur_content = edit_box.get("1.0", tk.END).strip()
        if cur_content:
            if not messagebox.askyesno("Conferma Generazione Storia", "Il diario contiene già del testo. Vuoi comporre e inserire la biografia narrativa ufficiale D&D 5e basata su razza, classe, background e tratti del tuo eroe?", parent=self):
                return
        story = generate_backstory(
            name=self.character.name,
            race=getattr(self.character, "race", "Umano"),
            char_class=getattr(self.character, "char_class", "Guerriero"),
            background=getattr(self.character, "background", "Accolito"),
            origin_place=getattr(self.character, "origin_place", "Terre d'Origine"),
            trait=getattr(self.character, "personality_trait", ""),
            ideal=getattr(self.character, "ideal", ""),
            bond=getattr(self.character, "bond", ""),
            flaw=getattr(self.character, "flaw", ""),
            quest=getattr(self.character, "personal_quest", ""),
            secret=getattr(self.character, "secret", ""),
            party_tie=getattr(self.character, "party_tie", ""),
            trinket=getattr(self.character, "trinket", ""),
            include_headers=True
        )
        edit_box.delete("1.0", tk.END)
        edit_box.insert("1.0", story)
        if self.is_connected:
            bundle = self._markdown_widgets.get("journal_notes")
            if bundle:
                render_markdown_to_widget(bundle["preview"], story)
            self.propose_text_field_approval("journal_notes", _t("sheet_journal_title"))
        else:
            self.save_text_field_offline("journal_notes")
            messagebox.showinfo("Storia Creata", "Biografia narrativa generata con successo e salvata nel Diario del Personaggio!", parent=self)

    def create_notes_tab(self, parent_frame):
        self.create_markdown_journal_tab(
            parent_frame, 
            field_name="notes",
            title=_t("sheet_notes_title"),
            subtitle=_t("sheet_notes_sub")
        )

    def propose_text_field_approval(self, field_name, field_title):
        if not self.is_connected:
            messagebox.showinfo("Offline", "Questa funzione è disponibile solo se connesso a una sessione multiplayer con il Master.", parent=self)
            return
        if field_name not in self.text_widgets:
            return
        content = self.text_widgets[field_name].get("1.0", tk.END).strip()
        init_val = self._initial_text_fields.get(field_name, getattr(self.character, field_name, "")).strip()
        if content == init_val:
            messagebox.showinfo("Nessuna Modifica", "Non hai apportato alcuna modifica rispetto alla versione attuale salvata.", parent=self)
            return
        if self.request_journal_approval_callback:
            sent = self.request_journal_approval_callback(field_name, content, f"Modifica {field_title}")
            if sent:
                messagebox.showinfo("Richiesta Inviata", f"Le modifiche a '{field_title}' sono state inviate al Master per approvazione!\nRiceverai una notifica quando il Master le approverà.", parent=self)

    def save_text_field_offline(self, field_name):
        if field_name not in self.text_widgets or field_name == "features":
            return
        content = self.text_widgets[field_name].get("1.0", tk.END).strip()
        setattr(self.character, field_name, content)
        self._initial_text_fields[field_name] = content
        self._safe_save_characters()
        bundle = self._markdown_widgets.get(field_name)
        if bundle:
            render_markdown_to_widget(bundle["preview"], content)
        messagebox.showinfo("Salvataggio", "Modifiche salvate con successo nella scheda del personaggio!", parent=self)

    def on_give_gold_click(self):
        if not getattr(self, "give_gold_callback", None) or not getattr(self, "players_list_callback", None):
            messagebox.showinfo("Offline", "Disponibile solo quando connesso a una sessione multiplayer.")
            return
        players = self.players_list_callback()
        if not players:
            messagebox.showinfo("Nessuno", "Nessun altro giocatore connesso.")
            return
        target = simpledialog.askstring("Dona Oro", f"A chi vuoi consegnare le Monete d'Oro?\nGiocatori online: {', '.join(players)}", parent=self)
        if not target or target not in players:
            if target: messagebox.showerror("Errore", "Giocatore non valido.", parent=self)
            return
            
        cur_gold = self.currency_vars.get("MO").get() if "MO" in self.currency_vars else 0
        amount = simpledialog.askinteger("Quantità Oro", f"Quante Monete d'Oro (MO) vuoi donare a {target}?\n(Possiedi: {cur_gold} MO)", minvalue=1, maxvalue=max(1, cur_gold), parent=self)
        if not amount: return
        
        self.give_gold_callback(target, amount)
        self.currency_vars["MO"].set(max(0, cur_gold - amount))


class CharacterSheetUI(tk.Toplevel):
    """
    Finestra modale / fluttuante per la Scheda Personaggio (retrocompatibile al 100%).
    Incapsula CharacterSheetFrame delegando attributi e metodi, supportando al contempo
    il riaggancio alla finestra principale (on_dock_callback).
    """
    def __init__(
        self, 
        master, 
        character, 
        manager, 
        on_save_callback=None, 
        roll_callback=None, 
        trade_callback=None, 
        give_gold_callback=None, 
        players_list_callback=None, 
        attack_callback=None, 
        long_rest_callback=None, 
        custom_spell_request_callback=None, 
        request_currency_callback=None, 
        request_item_callback=None, 
        is_connected=False, 
        request_journal_approval_callback=None,
        on_dock_callback=None,
        network=None,
        cast_spell_callback=None,
        combat_active=False,
        breath_weapon_callback=None,
    ):
        super().__init__(master)
        self.title(f"{_t('sheet_title')} - {character.name}")
        self.minsize(560, 540)
        apply_modern_window_style(self)
        self.on_dock_callback = on_dock_callback
        self.network = network

        self._sheet_frame_internal = CharacterSheetFrame(
            self,
            character=character,
            manager=manager,
            on_save_callback=on_save_callback,
            roll_callback=roll_callback,
            trade_callback=trade_callback,
            give_gold_callback=give_gold_callback,
            players_list_callback=players_list_callback,
            attack_callback=attack_callback,
            long_rest_callback=long_rest_callback,
            custom_spell_request_callback=custom_spell_request_callback,
            request_currency_callback=request_currency_callback,
            request_item_callback=request_item_callback,
            is_connected=is_connected,
            request_journal_approval_callback=request_journal_approval_callback,
            on_close_callback=self.destroy,
            on_dock_callback=self._handle_dock if on_dock_callback else None,
            is_overlay=False,
            network=network,
            cast_spell_callback=cast_spell_callback,
            combat_active=combat_active,
            breath_weapon_callback=breath_weapon_callback,
        )
        self._sheet_frame_internal.pack(fill=tk.BOTH, expand=True)
        self.protocol("WM_DELETE_WINDOW", self._on_window_close)
        self.bind("<Escape>", lambda e: self._on_window_close())

    def _on_window_close(self):
        if hasattr(self, "_sheet_frame_internal") and self._sheet_frame_internal.winfo_exists():
            self._sheet_frame_internal.request_close()
        else:
            self.destroy()

    def _handle_dock(self):
        if hasattr(self, "_sheet_frame_internal") and self._sheet_frame_internal.winfo_exists():
            self._sheet_frame_internal.save_character(close_after=False)
        cb = self.on_dock_callback
        self.destroy()
        if cb:
            cb()

    @property
    def sheet_frame(self):
        return self._sheet_frame_internal

    def destroy(self):
        try:
            super().destroy()
        except (tk.TclError, Exception):
            pass

    def __getattr__(self, name):
        if name in ("_tclCommands", "_w", "_name", "tk", "master", "children"):
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        if "_sheet_frame_internal" in self.__dict__ and hasattr(self.__dict__["_sheet_frame_internal"], name):
            return getattr(self.__dict__["_sheet_frame_internal"], name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __setattr__(self, name, value):
        if name in ("_sheet_frame_internal", "on_dock_callback") or "_sheet_frame_internal" not in self.__dict__:
            super().__setattr__(name, value)
        elif hasattr(self.__dict__["_sheet_frame_internal"], name):
            setattr(self.__dict__["_sheet_frame_internal"], name, value)
        else:
            super().__setattr__(name, value)


CharacterSheetUI.open_export_character_dialog = CharacterSheetFrame.open_export_character_dialog
CharacterSheetUI._generate_character_html = CharacterSheetFrame._generate_character_html


class SpellEditorDialog(tk.Toplevel):
    def __init__(self, sheet_ui):
        super().__init__(sheet_ui)
        self.sheet_ui = sheet_ui
        self.title("Crea Incantesimo Custom (Richiede Approvazione DM)")
        self.minsize(500, 520)
        self.transient(sheet_ui)
        self.grab_set()
        
        from common.theme import apply_modern_window_style
        apply_modern_window_style(self)

        main_frame = ttk.Frame(self, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text="⚠️ Gli incantesimi custom richiedono l'approvazione del Dungeon Master prima di essere aggiunti alla scheda.", 
                  font=("Helvetica", 10, "italic"), wraplength=460, foreground="#FFA500").pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(main_frame, text="Nome Incantesimo:", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 2))
        self.name_entry = ttk.Entry(main_frame, font=("Helvetica", 11))
        self.name_entry.pack(fill=tk.X, pady=(0, 10))

        grid_frame = ttk.Frame(main_frame)
        grid_frame.pack(fill=tk.X, pady=(0, 10))
        grid_frame.columnconfigure(1, weight=1)
        grid_frame.columnconfigure(3, weight=1)

        ttk.Label(grid_frame, text="Livello (0 per trucchetto):", font=("Helvetica", 11)).grid(row=0, column=0, padx=(0, 5), pady=5, sticky=tk.W)
        self.lvl_entry = ttk.Entry(grid_frame, font=("Helvetica", 11), width=5)
        self.lvl_entry.insert(0, "1")
        self.lvl_entry.grid(row=0, column=1, pady=5, sticky=tk.W)

        ttk.Label(grid_frame, text="Tempo di Lancio:", font=("Helvetica", 11)).grid(row=0, column=2, padx=(15, 5), pady=5, sticky=tk.W)
        self.time_entry = ttk.Entry(grid_frame, font=("Helvetica", 11), width=15)
        self.time_entry.insert(0, "1 Azione")
        self.time_entry.grid(row=0, column=3, pady=5, sticky=tk.W)

        ttk.Label(grid_frame, text="Raggio:", font=("Helvetica", 11)).grid(row=1, column=0, padx=(0, 5), pady=5, sticky=tk.W)
        self.rng_entry = ttk.Entry(grid_frame, font=("Helvetica", 11), width=15)
        self.rng_entry.insert(0, "9m")
        self.rng_entry.grid(row=1, column=1, pady=5, sticky=tk.W)

        ttk.Label(main_frame, text="Descrizione / Effetto:", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(5, 2))
        from tkinter import scrolledtext
        self.desc_text = scrolledtext.ScrolledText(main_frame, font=("Helvetica", 11), wrap=tk.WORD, height=6)
        self.desc_text.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)
        ttk.Button(btn_frame, text="Invia Richiesta al Master", style="Success.TButton", command=self.on_save).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="Annulla", command=self.destroy).pack(side=tk.RIGHT)

        self.name_entry.focus_set()

    def on_save(self):
        name = self.name_entry.get().strip()
        if not name:
            from common.messagebox import messagebox
            messagebox.showwarning("Attenzione", "Il nome dell'incantesimo è obbligatorio.", parent=self)
            return
            
        try:
            lvl = int(self.lvl_entry.get() or 0)
        except ValueError:
            from common.messagebox import messagebox
            messagebox.showwarning("Errore", "Il livello deve essere un numero intero.", parent=self)
            return
            
        time = self.time_entry.get().strip()
        rng = self.rng_entry.get().strip()
        desc = self.desc_text.get("1.0", tk.END).strip()

        cb = getattr(self.sheet_ui, 'custom_spell_request_callback', None)
        is_conn = getattr(self.sheet_ui, 'is_connected', False)
        
        if cb and is_conn:
            spell_data = {"name": name, "level": lvl, "time": time, "range": rng, "desc": desc}
            cb(spell_data)
            from common.messagebox import messagebox
            messagebox.showinfo("Richiesta Inviata", f"La richiesta per l'incantesimo '{name}' è stata inviata al Master!\nQuando verrà approvata, comparirà nel tuo Grimorio.")
            self.destroy()
        else:
            from common.messagebox import messagebox
            messagebox.showwarning("Permesso Richiesto", 
                                   "Non puoi creare un incantesimo custom senza prima chiedere il permesso al Master!\n"
                                   "Devi essere connesso al server del Master per richiedere l'approvazione.")



class WeaponDialog(tk.Toplevel):
    """Finestra di dialogo moderna per aggiungere o modificare armi del personaggio."""
    def __init__(self, parent, weapon_data=None, on_save_callback=None):
        super().__init__(parent)
        self.weapon_data = weapon_data or {}
        self.on_save_callback = on_save_callback
        is_edit = bool(weapon_data)
        self.title("Modifica Arma" if is_edit else "Nuova Arma da Combattimento")
        self.minsize(420, 440)
        self.transient(parent)
        self.grab_set()
        apply_modern_window_style(self)
        self.configure(bg=BG_COLOR)
        
        container = tk.Frame(self, bg=BG_COLOR, padx=16, pady=14)
        container.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(container, text="⚔️ Scheda Arma 5e", font=("Georgia", 14, "bold"), bg=BG_COLOR, fg=ACCENT_GOLD).pack(anchor="w", pady=(0, 10))
        
        form = tk.Frame(container, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=10)
        form.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        tk.Label(form, text="Nome Arma:", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).grid(row=0, column=0, sticky="w", pady=4)
        self.name_var = tk.StringVar(value=self.weapon_data.get("name", "Spada Lunga"))
        ttk.Entry(form, textvariable=self.name_var, width=22).grid(row=0, column=1, sticky="ew", pady=4, padx=6)
        
        tk.Label(form, text="Tipo / Proprietà:", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).grid(row=1, column=0, sticky="w", pady=4)
        self.type_var = tk.StringVar(value=self.weapon_data.get("type", "Mischia (Versatile 1d10)"))
        type_combo = ttk.Combobox(form, textvariable=self.type_var, values=[
            "Mischia", "Mischia (Accurata)", "Mischia (Versatile 1d10)", "Mischia (Pesante, Due Mani)",
            "Distanza (Munizioni)", "Distanza (80/320 ft)", "Lancio (Veloce)", "Senz'Armi"
        ], width=20)
        type_combo.grid(row=1, column=1, sticky="ew", pady=4, padx=6)
        
        tk.Label(form, text="Attributo (TxC & Danni):", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).grid(row=2, column=0, sticky="w", pady=4)
        self.ability_var = tk.StringVar(value=self.weapon_data.get("ability", "FOR"))
        ttk.Combobox(form, textvariable=self.ability_var, values=["FOR", "DES", "INT", "SAG", "CAR", "COS"], state="readonly", width=8).grid(row=2, column=1, sticky="w", pady=4, padx=6)
        
        tk.Label(form, text="Dado Danno:", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).grid(row=3, column=0, sticky="w", pady=4)
        self.dice_var = tk.StringVar(value=self.weapon_data.get("damage_dice", "1d8"))
        ttk.Combobox(form, textvariable=self.dice_var, values=["1d4", "1d6", "1d8", "1d10", "1d12", "2d6", "2d4", "1d20"], width=8).grid(row=3, column=1, sticky="w", pady=4, padx=6)
        
        tk.Label(form, text="Tipo di Danno:", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).grid(row=4, column=0, sticky="w", pady=4)
        self.dmg_type_var = tk.StringVar(value=self.weapon_data.get("damage_type", "Tagliente"))
        ttk.Combobox(form, textvariable=self.dmg_type_var, values=[
            "Tagliente", "Perforante", "Contundente", "Fuoco", "Freddo", "Fulmine", "Acido", "Radioso", "Necrotico", "Forza", "Veleno", "Psichico"
        ], width=14).grid(row=4, column=1, sticky="w", pady=4, padx=6)
        
        tk.Label(form, text="Bonus Magico (+X):", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).grid(row=5, column=0, sticky="w", pady=4)
        self.bonus_var = tk.IntVar(value=self.weapon_data.get("bonus", 0))
        ttk.Spinbox(form, from_=-5, to=10, textvariable=self.bonus_var, width=5).grid(row=5, column=1, sticky="w", pady=4, padx=6)
        
        self.prof_var = tk.BooleanVar(value=self.weapon_data.get("proficient", True))
        ttk.Checkbutton(form, text="Competente nell'Arma (+ Competenza al TxC)", variable=self.prof_var).grid(row=6, column=0, columnspan=2, sticky="w", pady=8)
        
        btns = tk.Frame(container, bg=BG_COLOR)
        btns.pack(fill=tk.X)
        ttk.Button(btns, text="Salva Arma", command=self.save, style="Primary.TButton").pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Annulla", command=self.destroy).pack(side=tk.RIGHT)

    def save(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Nome Mancante", "Inserisci il nome dell'arma.", parent=self)
            return
            
        data = {
            "name": name,
            "type": self.type_var.get().strip(),
            "ability": self.ability_var.get().strip(),
            "damage_dice": self.dice_var.get().strip(),
            "damage_type": self.dmg_type_var.get().strip(),
            "bonus": _safe_int_var(self.bonus_var, 0),
            "proficient": bool(self.prof_var.get()),
            "proficient_override": bool(self.prof_var.get()),
        }
        if self.on_save_callback:
            self.on_save_callback(data)
        self.destroy()

open_export_character_dialog = CharacterSheetUI.open_export_character_dialog

