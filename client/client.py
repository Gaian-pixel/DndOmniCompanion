import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import queue
import re
import time
# client_gui.py
import tkinter as tk
from common.messagebox import messagebox
from tkinter import simpledialog, scrolledtext, ttk

from common.protocol import (
    make_attack_request,
    make_bardic_inspiration_request,
    make_blind_roll_request,
    make_cast_special_spell_request,
    make_chase_dash_request,
    make_chat,
    make_class_feature_request,
    make_create_aoe_request,
    make_cunning_action_request,
    make_dash_request,
    make_deliver_touch_spell_request,
    make_disengage_request,
    make_dismiss_familiar_request,
    make_dispel_magic_request,
    make_divine_intervention_request,
    make_dmg_maneuver_request,
    make_dodge_request,
    make_downtime_request,
    make_end_turn_request,
    make_escape_grapple_request,
    make_give_item_request,
    make_grapple_request,
    make_healer_feat_request,
    make_help_request,
    make_hide_request,
    make_identify_spell_request,
    make_indomitable_request,
    make_inspiring_leader_request,
    make_join,
    make_ki_ability_request,
    make_lay_on_hands_request,
    make_maneuver_request,
    make_mount_request,
    make_move_request,
    make_mystic_arcanum_request,
    make_optional_rule_action_request,
    make_ready_action_request,
    make_reckless_attack_request,
    make_resolve_aoe_request,
    make_roll_request,
    make_set_elevation_request,
    make_set_travel_role_request,
    make_set_watch_shifts_request,
    make_short_rest_request,
    make_shove_request,
    make_stand_up_request,
    make_start_combat_request,
    make_submerged_breath_request,
    make_summon_companion_request,
    make_targeted_action_request,
    make_toggle_door_request,
    make_toggle_non_lethal_request,
    make_toggle_wall_request,
    make_trigger_readied_action_request,
    make_turn_undead_request,
    make_update_full_sheet_request,
    make_update_stats_request,
    make_whisper,
)
from components.ui_components import HexMapCanvas, ToolTip, show_toast
from client.character_manager import CharacterManager
from client.login_ui import LoginDialog
from client.character_sheet_ui import CharacterSheetUI
from client.voice_client import VoiceClient
from common.audio_player import AudioManager
from common.i18n import (
    _t, get_language, set_language, register_language_listener, unregister_language_listener,
    get_distance_unit, set_distance_unit, register_unit_listener, unregister_unit_listener, speed_to_hexes, format_distance_hexes
)
from common.ui_lifecycle import safe_after, cancel_all_after_timers, cancel_safe_timer

from common.theme import (
    setup_theme, apply_modern_window_style,
    BG_COLOR, SURFACE_COLOR, SURFACE_COLOR_ALT, SURFACE_LIGHT, BORDER_COLOR, BORDER_GOLD,
    TEXT_COLOR, TEXT_MUTED, TEXT_DARK,
    ACCENT_GOLD, ACCENT_RED, ACCENT_GREEN, ACCENT_BLUE,
    FONT_MAIN, FONT_HEADER, FONT_BOLD, FONT_SMALL, FONT_REGULAR
)

__all__ = [
    "ClientGUI",
    "ClientNetwork",
    "AudioManager",
    "VoiceClient",
    "LoginDialog",
    "CharacterSheetUI",
    "messagebox",
    "time",
]
from .network import ClientNetwork
from .network_handlers import ClientNetworkHandlersMixin
from .reaction_prompts_mixin import ClientReactionPromptsMixin

class ClientGUI(ClientNetworkHandlersMixin, ClientReactionPromptsMixin):
    def __init__(self, master, initial_character=None, auto_connect_ip=None, session_password=""):
        self.master = master
        setup_theme(master)
        self.master.title("D&D Client")
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.auto_connect_ip = auto_connect_ip
        self.session_password = str(session_password or "").strip()
        self.audio_manager = AudioManager()
        from common.file_utils import get_writable_dir
        self.audio_cache_dir = os.path.join(get_writable_dir(), "client_data", "audio_cache")
        os.makedirs(self.audio_cache_dir, exist_ok=True)
        self._audio_downloads = {}
        self._audio_download_progress = None
        self._audio_download_ttl = 60.0
        self._max_audio_downloads = 8
        self._asset_cache = {}
        self._pending_play = None
        self._audio_muted = False
        self._saved_music_vol = 0.8
        self._saved_sfx_vol = 1.0
        self.character_manager = CharacterManager()
        self.active_character = initial_character
        self.name = initial_character.name if initial_character else None
        self.session_player_name = None
        self.session_character_id = None
        self.controlled_entity_name = self.name
        self.is_connected = False
        self.players_data = {}
        self.local_map_data = None
        self.game_state = None
        self.notebook = None
        self.chat_tabs = {}
        self.player_listbox = None
        self.map_canvas = None
        self.enable_3d_dice = True
        self.dice_sound_enabled = True
        self.dice_speed = "normal"
        self.dice_3d_overlay = None
        self.default_font = ("Georgia", 10)
        self.combat_active = False
        self.turn_index = 0
        self.round_number = 1
        self.gui_queue = queue.Queue()
        self.voice_client = None
        self.action_spent = False
        self.bonus_spent = False
        self.reaction_spent = False
        self.movement_spent_ft = 0
        self._attacks_made_this_turn = 0
        self._is_closing = False
        self._process_queue_job = None
        self._char_save_timer = None
        self._listbox_player_names = []
        try:
            self.master.bind("<Destroy>", self._on_master_destroyed, add="+")
        except Exception:
            pass

        def _safe_disconnect_notify():
            self.gui_queue.put({"type": "DISCONNECTED"})
        self.network = ClientNetwork(self.gui_queue, _safe_disconnect_notify)
        register_language_listener(self.on_language_changed)
        register_unit_listener(self.on_unit_changed)
        self.setup_gui()
        self.refresh_offline_characters()
        if initial_character:
            self.set_active_character_from_manager(initial_character)
        self._process_queue_job = safe_after(self.master, 100, self.process_queue)
        if self.auto_connect_ip and self.active_character:
            safe_after(
                self.master,
                150,
                lambda: self.perform_connect(
                    self.auto_connect_ip,
                    self.active_character,
                    password=self.session_password,
                ),
            )

    def _on_master_destroyed(self, event=None):
        if event and getattr(event, "widget", None) != self.master:
            return
        self._is_closing = True
        cancel_all_after_timers(self.master)
        try:
            unregister_language_listener(self.on_language_changed)
        except Exception:
            pass
        try:
            unregister_unit_listener(self.on_unit_changed)
        except Exception:
            pass
        self._process_queue_job = None
        self._char_save_timer = None

    def schedule_save_characters(self, delay_ms: int = 1000):
        """Salva i personaggi su disco in modo debounced per evitare stuttering e freeze I/O durante il movimento."""
        if self._is_closing:
            return
        if getattr(self, "_char_save_timer", None):
            cancel_safe_timer(self.master, self._char_save_timer)
            self._char_save_timer = None

        def _do_save():
            self._char_save_timer = None
            if self.character_manager and not self._is_closing:
                try:
                    self.character_manager.save_characters()
                except Exception as e:
                    print(f"[ClientGUI] Errore salvataggio debounced personaggi: {e}")

        try:
            self._char_save_timer = safe_after(self.master, delay_ms, _do_save)
        except Exception:
            _do_save()

    def get_player_name_from_listbox(self, index=None):
        """Restituisce il nome dell'entità selezionata o a un dato indice senza string splitting fragile."""
        if index is None:
            sel = self.player_listbox.curselection()
            if not sel:
                return None
            index = sel[0]
        if hasattr(self, "_listbox_player_names") and 0 <= index < len(self._listbox_player_names):
            return self._listbox_player_names[index]
        try:
            raw = self.player_listbox.get(index)
            if raw == "DM":
                return "DM"
            for pfx in ("➡️", "▶", "?", "[N]"):
                raw = raw.replace(pfx, "")
            raw = raw.strip()
            if " (HP" in raw:
                return raw.split(" (HP")[0].strip()
            return raw.strip()
        except Exception:
            return None

    def show_toast(self, message, title=None, duration=3500, toast_type="info", icon=None):
        return show_toast(self.master, message, title=title, duration=duration, toast_type=toast_type, icon=icon)

    def switch_language(self, lang_code):
        set_language(lang_code)
        lang_name = "Italiano 🇮🇹" if lang_code == "it" else "English 🇬🇧"
        self.show_toast(_t("language_changed_toast", lang=lang_name), title=_t("language"), toast_type="success")
        self.refresh_ui_language()

    def on_language_changed(self, lang_code):
        if hasattr(self, 'master') and self.master.winfo_exists():
            safe_after(self.master, 0, self.refresh_ui_language)

    def switch_distance_unit(self, unit_code):
        set_distance_unit(unit_code)
        unit_label = _t("unit_feet") if unit_code == "ft" else _t("unit_meters")
        self.show_toast(_t("unit_changed_toast", unit=unit_label), title=_t("menu_units"), toast_type="info")
        self.on_unit_changed(unit_code)

    def on_unit_changed(self, unit_code):
        if hasattr(self, 'master') and self.master.winfo_exists():
            if hasattr(self, 'unit_var'):
                self.unit_var.set(unit_code)
            self.update_hero_summary_card()
            self.update_action_economy_ui()
            if self.map_canvas:
                self.map_canvas.redraw()

    def setup_menubar(self):
        menubar = tk.Menu(self.master)
        self.master.config(menu=menubar)
        self.main_menubar = menubar
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label=_t("menu_export_session_log"), command=self.export_session_log)
        file_menu.add_separator()
        file_menu.add_command(label=_t("menu_exit"), command=self.on_closing)
        menubar.add_cascade(label=_t("menu_file"), menu=file_menu)

        server_menu = tk.Menu(menubar, tearoff=0)
        server_menu.add_command(label=_t("menu_connect"), command=self.connect_to_server)
        server_menu.add_command(label=_t("menu_reconnect"), command=self.reconnect_to_server)
        menubar.add_cascade(label=_t("menu_server"), menu=server_menu)

        char_menu = tk.Menu(menubar, tearoff=0)
        char_menu.add_command(label=_t("menu_manage_characters"), command=self.open_character_manager_dialog)
        char_menu.add_command(label=_t("menu_create_character"), command=self.open_create_character_dialog)
        char_menu.add_separator()
        char_menu.add_command(label=_t("menu_active_sheet"), command=self.open_stats_dialog)
        char_menu.add_command(label=_t("menu_special_abilities"), command=self.open_special_abilities_dialog)
        char_menu.add_separator()
        char_menu.add_command(label=_t("menu_shops"), command=self.open_shop_dialog)
        char_menu.add_command(label=_t("menu_downtime"), command=self.open_downtime_dialog)
        menubar.add_cascade(label=_t("menu_character"), menu=char_menu)
        
        library_menu = tk.Menu(menubar, tearoff=0)
        library_menu.add_command(label=_t("tool_command_palette"), command=self.open_command_palette)
        library_menu.add_command(label=_t("menu_manuals"), command=self.open_manuals_dialog)
        library_menu.add_command(label=_t("menu_srd_compendium"), command=self.open_srd_compendium)
        library_menu.add_separator()
        library_menu.add_command(label=_t("menu_quest_log"), command=self.open_quest_log_dialog)
        library_menu.add_command(label=_t("menu_campaign_journal", default="📖 Diario di Campagna..."), command=self.open_player_journal_dialog)
        menubar.add_cascade(label=_t("menu_library"), menu=library_menu)

        # Menu Visualizza / View
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label=_t("menu_toggle_sidebar"), command=self.toggle_sidebar, accelerator="Ctrl+B")
        view_menu.add_command(label=_t("menu_fullscreen"), command=self.toggle_fullscreen, accelerator="F11")
        menubar.add_cascade(label=_t("menu_view"), menu=view_menu)


        # Menu Lingua / Language
        lang_menu = tk.Menu(menubar, tearoff=0)
        self.lang_var = tk.StringVar(value=get_language())
        lang_menu.add_radiobutton(label="Italiano 🇮🇹", variable=self.lang_var, value="it", command=lambda: self.switch_language("it"))
        lang_menu.add_radiobutton(label="English 🇬🇧", variable=self.lang_var, value="en", command=lambda: self.switch_language("en"))
        menubar.add_cascade(label=_t("menu_language"), menu=lang_menu)

        # Menu Unità di Misura (Piedi / Metri)
        unit_menu = tk.Menu(menubar, tearoff=0)
        self.unit_var = tk.StringVar(value=get_distance_unit())
        unit_menu.add_radiobutton(label=_t("unit_feet"), variable=self.unit_var, value="ft", command=lambda: self.switch_distance_unit("ft"))
        unit_menu.add_radiobutton(label=_t("unit_meters"), variable=self.unit_var, value="m", command=lambda: self.switch_distance_unit("m"))
        menubar.add_cascade(label=_t("menu_units"), menu=unit_menu)

    def refresh_ui_language(self):
        self.master.title(f"{_t('app_title')} • Player")
        self.setup_menubar()

        # Aggiorna tab del notebook laterale
        if hasattr(self, 'right_notebook'):
            try:
                self.right_notebook.tab(0, text=_t("tab_chat"))
                self.right_notebook.tab(1, text=_t("tab_player_controls"))
            except Exception:
                pass

        # Aggiorna tab chat
        if hasattr(self, 'lbl_party_header'):
            self.lbl_party_header.config(text=_t("party_members_header"))
        if hasattr(self, 'btn_send_chat'):
            self.btn_send_chat.config(text=_t("btn_send"))
        if hasattr(self, 'voice_status_lbl'):
            v_status = _t("voice_status_connected") if (self.voice_client and getattr(self.voice_client, "is_running", False)) else _t("voice_status_disconnected")
            self.voice_status_lbl.config(text=f"⚪ Voice: {v_status}")

        # Aggiorna controlli PG
        if hasattr(self, 'status_label'):
            self.status_label.config(text=_t("status_connected") if self.is_connected else _t("status_disconnected"))
        if hasattr(self, 'lbl_econ_hdr'):
            self.lbl_econ_hdr.config(text=_t("turn_economy"))
        if hasattr(self, 'btn_reset_econ'):
            self.btn_reset_econ.config(text=_t("turn_economy_reset"))
        if hasattr(self, 'lbl_change_char'):
            self.lbl_change_char.config(text=_t("change_active_char"))
        if hasattr(self, 'stats_button'):
            self.stats_button.config(text=_t("btn_sheet"))
        if hasattr(self, 'roll_button'):
            self.roll_button.config(text=_t("btn_roll_dice"))
        if hasattr(self, 'action_button'):
            self.action_button.config(text=_t("btn_action"))
        if hasattr(self, 'btn_short_rest'):
            self.btn_short_rest.config(text=_t("btn_short_rest"))
        if hasattr(self, 'class_features_frame'):
            self.class_features_frame.config(text=_t("lbl_class_features"))
        if hasattr(self, 'btn_second_wind'):
            self.btn_second_wind.config(text=_t("btn_second_wind"))
        if hasattr(self, 'btn_action_surge'):
            self.btn_action_surge.config(text=_t("btn_action_surge"))
        if hasattr(self, 'btn_rage'):
            self.btn_rage.config(text=_t("btn_rage"))
        if hasattr(self, '_update_contextual_class_features') and getattr(self, 'active_character', None):
            self._update_contextual_class_features()
        if hasattr(self, 'travel_button'):
            self.travel_button.config(text=_t("btn_travel_actions"))
        if hasattr(self, 'btn_long_rest'):
            self.btn_long_rest.config(text=_t("btn_long_rest"))
        if hasattr(self, 'combat_btn'):
            self.combat_btn.config(text=_t("btn_request_combat"))
        if hasattr(self, 'end_turn_btn'):
            self.end_turn_btn.config(text=_t("btn_end_turn"))
        if hasattr(self, 'btn_dash'):
            self.btn_dash.config(text=_t("btn_dash"))
        if hasattr(self, 'btn_disengage'):
            self.btn_disengage.config(text=_t("btn_disengage"))
        if hasattr(self, 'btn_dodge'):
            self.btn_dodge.config(text=_t("btn_dodge"))
        if hasattr(self, 'btn_help'):
            self.btn_help.config(text=_t("btn_help"))
        if hasattr(self, 'btn_quick_connect'):
            self.btn_quick_connect.config(text=_t("btn_quick_connect", default="🔗 Connetti"))
        if hasattr(self, 'btn_grapple'):
            self.btn_grapple.config(text=_t("btn_grapple", default="🤼 Lotta"))
        if hasattr(self, 'btn_shove'):
            self.btn_shove.config(text=_t("btn_shove", default="💨 Spingi"))
        if hasattr(self, 'btn_ammo'):
            self.btn_ammo.config(text=_t("btn_ammo", default="🏹 Munizioni"))
        if hasattr(self, 'on_target_changed') and hasattr(self, 'map_canvas'):
            self.on_target_changed(getattr(self.map_canvas, 'current_target_name', None))
        is_en = get_language() == "en"
        if hasattr(self, 'btn_stand_up'):
            self.btn_stand_up.config(text="⬆️ Stand Up" if is_en else "⬆️ Alzati")
        if hasattr(self, 'btn_shop'):
            self.btn_shop.config(text="💰 Shops" if is_en else "💰 Negozi")
        if hasattr(self, 'btn_downtime'):
            self.btn_downtime.config(text="🛠️ Downtime" if is_en else "🛠️ Downtime")
        if hasattr(self, 'btn_special_powers'):
            self.btn_special_powers.config(text="⚔️ 5e Powers" if is_en else "⚔️ Poteri 5e")

        self.update_action_economy_ui()
        self.update_hero_summary_card()
        for sheet_attr in ('sheet_ui', 'stats_sheet_frame', 'stats_detached_window'):
            sheet_obj = getattr(self, sheet_attr, None)
            if sheet_obj and getattr(sheet_obj, 'winfo_exists', lambda: False)():
                try:
                    sheet_obj.refresh_ui_language()
                except Exception:
                    pass

    def setup_gui(self):
        # 1. MENU BAR GLOBALE
        self.setup_menubar()
        
        # 2. LAYOUT PRINCIPALE (3 Colonne: Sinistra=Toolbar, Centro=Mappa, Destra=Notebook)
        self.main_frame = ttk.Frame(self.master, padding="4")
        main_frame = self.main_frame
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.columnconfigure(0, weight=0) # Barra strumenti mappa a sinistra
        main_frame.columnconfigure(1, weight=1) # Mappa
        main_frame.columnconfigure(2, weight=0) # Pannello destro per i Tab
        main_frame.rowconfigure(0, weight=1)
        
        # --- COLONNA 0: LEFT TOOLBAR (Strumenti Mappa & Eroe Raggruppati) ---
        self.left_panel = tk.Frame(main_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=6)
        left_panel = self.left_panel
        left_panel.grid(row=0, column=0, sticky="ns", padx=(0, 4))
        
        self.zoom_in_btn = None
        self.zoom_out_btn = None

        # Gruppo 1: Scheda Eroe & Navigazione Mappa
        self.quick_sheet_btn = ttk.Button(left_panel, text="📜", width=3, style="ToolActive.TButton", command=self.open_stats_dialog)
        self.quick_sheet_btn.pack(pady=2)
        ToolTip(self.quick_sheet_btn, "Apri / Chiudi Scheda Personaggio (Scorciatoia: C)")

        tk.Frame(left_panel, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=4)

        self.pan_btn = ttk.Button(left_panel, text="✋", width=3, style="Tool.TButton", command=self.toggle_pan_mode)
        self.pan_btn.pack(pady=2)
        ToolTip(self.pan_btn, "Sposta Mappa (Pan - Scorciatoia: Spazio / H)")

        tk.Frame(left_panel, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=4)

        # Gruppo 2: Area d'Effetto & Lavagna Tattica
        self.aoe_button = ttk.Button(left_panel, text="💥", width=3, style="Tool.TButton", command=self.open_aoe_dialog)
        self.aoe_button.pack(pady=2)
        ToolTip(self.aoe_button, lambda: _t("tool_aoe"))

        self.pen_btn = ttk.Button(left_panel, text="✏️", width=3, style="Tool.TButton", command=self.toggle_whiteboard_pen)
        self.pen_btn.pack(pady=2)
        ToolTip(self.pen_btn, lambda: _t("tool_pen"))

        self.clear_drawings_btn = ttk.Button(left_panel, text="🧹", width=3, style="Tool.TButton", command=self.clear_whiteboard_drawings)
        self.clear_drawings_btn.pack(pady=2)
        ToolTip(self.clear_drawings_btn, lambda: _t("tool_clear_drawings"))

        tk.Frame(left_panel, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=4)

        # Gruppo 3: Consultazione & Ricerca Rapida
        self.manuals_btn = ttk.Button(left_panel, text="📖", width=3, style="Tool.TButton", command=self.open_manuals_dialog)
        self.manuals_btn.pack(pady=2)
        ToolTip(self.manuals_btn, lambda: _t("tool_manuals"))

        self.cmd_palette_btn = ttk.Button(left_panel, text="🔍", width=3, style="Tool.TButton", command=self.open_command_palette)
        self.cmd_palette_btn.pack(pady=2)
        ToolTip(self.cmd_palette_btn, lambda: _t("tool_command_palette"))

        self.journal_btn = ttk.Button(left_panel, text="📓", width=3, style="Tool.TButton", command=self.open_player_journal_dialog)
        self.journal_btn.pack(pady=2)
        ToolTip(self.journal_btn, lambda: _t("menu_campaign_journal", default="📖 Diario Narrativo di Campagna"))

        # Pulsante rapido Schermo Intero e Dadi 3D in fondo alla barra
        self.btn_fullscreen = ttk.Button(left_panel, text="⛶", width=3, style="Tool.TButton", command=self.toggle_fullscreen)
        self.btn_fullscreen.pack(side=tk.BOTTOM, pady=(0, 2))
        ToolTip(self.btn_fullscreen, lambda: _t("menu_fullscreen"))

        self.btn_3d_dice = ttk.Button(left_panel, text="🎲", width=3, style="Tool.TButton", command=self.toggle_3d_dice)
        self.btn_3d_dice.pack(side=tk.BOTTOM, pady=(0, 2))
        ToolTip(self.btn_3d_dice, lambda: _t("tooltip_toggle_3d_dice"))
        
        # --- COLONNA 1: MAPPA ---
        self.map_outer_frame = ttk.Frame(main_frame)
        self.map_outer_frame.grid(row=0, column=1, sticky="nsew", padx=2)
        
        self.map_canvas = HexMapCanvas(self.map_outer_frame, bg=BG_COLOR)
        self.map_canvas.is_dm = False
        self.map_canvas.pack(fill=tk.BOTH, expand=True)

        # --- VTT FLOATING HUD BAR (Foundry VTT / BG3 Style) ---
        self.vtt_hud_bar = tk.Frame(self.map_outer_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_GOLD, highlightthickness=1, padx=4, pady=3)
        self.vtt_hud_bar.place(relx=1.0, y=10, x=-10, anchor="ne")

        self.zoom_in_btn = ttk.Button(self.vtt_hud_bar, text="➕", width=3, style="Hud.TButton", command=lambda: self.map_canvas and self.map_canvas.zoom_in())
        self.zoom_in_btn.pack(side=tk.LEFT, padx=1)
        ToolTip(self.zoom_in_btn, "Ingrandisci Mappa (Zoom In: + / Rotella su)")
        self.btn_hud_zoom_in = self.zoom_in_btn

        self.zoom_out_btn = ttk.Button(self.vtt_hud_bar, text="➖", width=3, style="Hud.TButton", command=lambda: self.map_canvas and self.map_canvas.zoom_out())
        self.zoom_out_btn.pack(side=tk.LEFT, padx=1)
        ToolTip(self.zoom_out_btn, "Riduci Mappa (Zoom Out: - / Rotella giù)")
        self.btn_hud_zoom_out = self.zoom_out_btn

        self.btn_hud_center = ttk.Button(self.vtt_hud_bar, text="🎯", width=3, style="Hud.TButton", command=lambda: self.map_canvas and self.map_canvas.center_view())
        self.btn_hud_center.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_center, "Centra Mappa sul Personaggio")

        self.btn_hud_ruler = ttk.Button(self.vtt_hud_bar, text="📏", width=3, style="Hud.TButton", command=self.toggle_ruler_mode)
        self.btn_hud_ruler.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_ruler, "Righello Tattico Distanze 5e")
        self.btn_hud_measure = self.btn_hud_ruler

        self.btn_hud_pan = ttk.Button(self.vtt_hud_bar, text="✋", width=3, style="Hud.TButton", command=self.toggle_pan_mode)
        self.btn_hud_pan.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_pan, "Sposta Mappa (Pan - Spazio)")

        tk.Frame(self.vtt_hud_bar, bg=BORDER_COLOR, width=1, height=18).pack(side=tk.LEFT, padx=4)

        self.hud_conn_btn = ttk.Button(
            self.vtt_hud_bar, text="🔴", width=3, style="Hud.TButton",
            command=lambda: self._on_conn_pill_click()
        )
        self.hud_conn_btn.pack(side=tk.LEFT, padx=1)
        ToolTip(self.hud_conn_btn, lambda: self._get_conn_pill_tooltip())

        self.btn_hud_toggle_sidebar = ttk.Button(self.vtt_hud_bar, text="▶", width=3, style="HudGold.TButton", command=self.toggle_sidebar)
        self.btn_hud_toggle_sidebar.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_toggle_sidebar, "Comprimi / Espandi Barra Laterale (Chat & Eroe - Ctrl+B)")

        # Overlay Centro-Schermo per la Scheda Personaggio (Mono-Finestra)
        self.center_overlay_frame = tk.Frame(self.map_outer_frame, bg=BG_COLOR, highlightbackground=ACCENT_GOLD, highlightthickness=2)
        self.stats_overlay_visible = False
        self.stats_detached_window = None
        self.stats_sheet_frame = None
        self.aoe_mode = False
        self.aoe_params = None
        self._unread_chat_count = 0
        self._pending_economy_snapshot = None
        self._is_connecting = False
        self.map_canvas.set_on_click_callback(self.on_hex_click)
        self.map_canvas.on_token_drop_callback = self.on_token_drop
        self.map_canvas.on_tokens_group_drop_callback = self.on_tokens_group_drop
        self.map_canvas.can_move_token_callback = self._can_player_move_token
        self.map_canvas.on_token_double_click_callback = self._on_token_double_click
        self.map_canvas.is_hex_click_priority_callback = self._is_player_hex_click_priority
        self.map_canvas.set_on_ping_callback(self.on_ping_callback)
        self.map_canvas.set_on_hex_right_click_callback(self.on_hex_right_clicked)
        self.map_canvas.set_on_target_changed_callback(self.on_target_changed)
        self.map_canvas.set_on_wall_toggle_callback(self.on_wall_toggle_callback)
        self.map_canvas.set_on_cover_toggle_callback(self.on_cover_toggle_callback)
        self.map_canvas.set_on_draw_callback(self.on_draw_request)
        self.map_canvas.on_tool_mode_changed_callback = self._on_canvas_tool_mode_changed
        
        # --- COLONNA 2: RIGHT SIDEBAR (Notebook Dark Fantasy) ---
        self.sidebar_collapsed = False
        self.right_panel = ttk.Frame(main_frame, width=370)
        self.right_panel.grid(row=0, column=2, sticky="ns", padx=(4, 0))
        self.right_panel.pack_propagate(False) # Mantieni la larghezza fissa
        right_panel = self.right_panel

        # Header Barra Laterale con pillola stato connessione persistente e pulsante compressione
        self.right_panel_hdr = tk.Frame(right_panel, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=5)
        self.right_panel_hdr.pack(fill=tk.X, pady=(0, 4))
        
        tk.Label(self.right_panel_hdr, text="🧭 VTT Console", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)

        self.hdr_conn_badge = tk.Label(
            self.right_panel_hdr, text="● Offline", font=FONT_SMALL,
            bg=SURFACE_COLOR, fg=ACCENT_RED, padx=6
        )
        self.hdr_conn_badge.pack(side=tk.LEFT, padx=(4, 2))

        self.hdr_conn_btn = tk.Button(
            self.right_panel_hdr, text="🔄", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=5, pady=1,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, activeforeground=ACCENT_GOLD,
            cursor="hand2", command=lambda: self._on_conn_pill_click()
        )
        self.hdr_conn_btn.pack(side=tk.LEFT, padx=2)
        ToolTip(self.hdr_conn_btn, lambda: self._get_conn_pill_tooltip())
        
        self.btn_collapse_panel = tk.Button(
            self.right_panel_hdr, text="▶ Comprimi", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=6, pady=2,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=BORDER_COLOR, activeforeground=TEXT_COLOR,
            command=self.toggle_sidebar
        )
        self.btn_collapse_panel.pack(side=tk.RIGHT)
        ToolTip(self.btn_collapse_panel, "Comprimi pannello laterale per visualizzare la mappa a tutto schermo (Ctrl+B)")
        
        self.right_notebook = ttk.Notebook(right_panel)
        self.right_notebook.pack(fill=tk.BOTH, expand=True)
        self.right_notebook.bind("<<NotebookTabChanged>>", self._on_right_notebook_tab_changed)
        
        # --- TAB 1: CHAT ---
        chat_tab = ttk.Frame(self.right_notebook)
        self.right_notebook.add(chat_tab, text=_t("tab_chat"))
        
        self.lbl_party_header = tk.Label(chat_tab, text=_t("party_members_header"), font=FONT_BOLD, bg=BG_COLOR, fg=ACCENT_GOLD)
        self.lbl_party_header.pack(anchor="w", padx=6, pady=(6, 2))
        
        list_container = tk.Frame(chat_tab, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        list_container.pack(fill=tk.X, padx=6, pady=(0, 6))
        
        self.player_listbox = tk.Listbox(
            list_container, font=FONT_MAIN, relief="flat", bg=SURFACE_COLOR, fg=TEXT_COLOR,
            selectbackground=ACCENT_GOLD, selectforeground=TEXT_DARK, height=5, borderwidth=0
        )
        self.player_listbox.pack(fill=tk.BOTH, expand=True)
        self.player_listbox.bind("<Double-Button-1>", self.open_private_chat_from_list)
        
        self.notebook = ttk.Notebook(chat_tab)
        self.create_chat_tab("Globale")
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=2)

        # Barra Tiri Rapidi 1-Click (d4, d6, d8, d10, d12, d20, d100)
        quick_dice_frame = tk.Frame(chat_tab, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
        quick_dice_frame.pack(fill=tk.X, padx=6, pady=(2, 0))
        tk.Label(quick_dice_frame, text="🎲", font=FONT_SMALL, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT, padx=(2, 4))
        for die_faces in ("d4", "d6", "d8", "d10", "d12", "d20", "d100"):
            d_btn = ttk.Button(quick_dice_frame, text=die_faces, width=4, style="QuickDie.TButton")
            d_btn.pack(side=tk.LEFT, padx=1, expand=True, fill=tk.X)
            d_btn.bind(
                "<Button-1>",
                lambda e, d=die_faces, b=d_btn: None if str(b.cget("state")) == "disabled" else self.quick_roll_die(d, e),
            )
            if die_faces == "d20":
                ToolTip(d_btn, "Click: Tira 1d20 • Shift+Click: Vantaggio (adv) • Ctrl+Click: Svantaggio (dis)")
            else:
                ToolTip(d_btn, f"Click: Tira rapidamente 1{die_faces}")
        
        chat_cmd_frame = ttk.Frame(chat_tab)
        chat_cmd_frame.pack(fill=tk.X, padx=6, pady=(4, 6))
        self.entry = ttk.Entry(chat_cmd_frame, font=FONT_MAIN)
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.entry.bind("<Return>", self.send_chat_message)
        ToolTip(self.entry, "Scrivi un messaggio, /w <nome> <testo> per sussurrare, o /roll 1d20+5")
        self.btn_send_chat = ttk.Button(chat_cmd_frame, text=_t("btn_send"), command=self.send_chat_message, style="Primary.TButton")
        self.btn_send_chat.pack(side=tk.LEFT)

        # Barra Voice Discord-like
        self.voice_controls_frame = tk.Frame(chat_tab, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, pady=4, padx=6)
        self.voice_controls_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=6, pady=(0, 4))
        self.voice_status_lbl = tk.Label(self.voice_controls_frame, text=f"⚪ Voice: {_t('voice_status_disconnected')}", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, font=FONT_SMALL)
        self.voice_status_lbl.pack(side=tk.LEFT, padx=3)
        self.btn_audio_mute = tk.Button(self.voice_controls_frame, text=" 🔊 ", bg=SURFACE_COLOR, fg="white", activebackground=SURFACE_COLOR_ALT, relief=tk.FLAT, bd=0, command=self.toggle_audio_mute)
        self.btn_audio_mute.pack(side=tk.RIGHT, padx=2)
        ToolTip(self.btn_audio_mute, lambda: _t("tooltip_mute_audio"))
        self.btn_deafen = tk.Button(self.voice_controls_frame, text=" 🎧 ", bg=SURFACE_COLOR, fg="white", activebackground=SURFACE_COLOR_ALT, relief=tk.FLAT, bd=0, command=self.toggle_deafen)
        self.btn_deafen.pack(side=tk.RIGHT, padx=2)
        ToolTip(self.btn_deafen, lambda: _t("tooltip_deafen"))
        self.btn_mute = tk.Button(self.voice_controls_frame, text=" 🎤 ", bg=SURFACE_COLOR, fg="white", activebackground=SURFACE_COLOR_ALT, relief=tk.FLAT, bd=0, command=self.toggle_mute)
        self.btn_mute.pack(side=tk.RIGHT, padx=2)
        ToolTip(self.btn_mute, lambda: _t("tooltip_mute_mic"))
        
        # --- TAB 2: CONTROLLI PG (Scrollable per risoluzioni compatte / 768p) ---
        self.controls_tab_outer = ttk.Frame(self.right_notebook)
        self.right_notebook.add(self.controls_tab_outer, text=_t("tab_player_controls"))

        self.controls_canvas = tk.Canvas(
            self.controls_tab_outer, bg=BG_COLOR, highlightthickness=0, borderwidth=0
        )
        controls_scroll = ttk.Scrollbar(
            self.controls_tab_outer, orient=tk.VERTICAL, command=self.controls_canvas.yview
        )
        self.controls_canvas.configure(yscrollcommand=controls_scroll.set)
        controls_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.controls_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        controls_tab = ttk.Frame(self.controls_canvas, padding=10)
        self.controls_inner = controls_tab
        self._controls_canvas_win_id = self.controls_canvas.create_window(
            (0, 0), window=controls_tab, anchor="nw", tags=("inner",)
        )

        def _on_controls_inner_configure(event=None):
            try:
                if self.controls_canvas.winfo_exists():
                    self.controls_canvas.configure(scrollregion=self.controls_canvas.bbox("all"))
            except Exception:
                pass

        def _on_controls_canvas_configure(event):
            try:
                if self.controls_canvas.winfo_exists() and event.width > 10:
                    self.controls_canvas.itemconfigure(self._controls_canvas_win_id, width=event.width)
            except Exception:
                pass

        controls_tab.bind("<Configure>", _on_controls_inner_configure)
        self.controls_canvas.bind("<Configure>", _on_controls_canvas_configure)

        def _on_controls_wheel(event):
            try:
                if not self.controls_canvas.winfo_exists():
                    return
                ptr = self.master.winfo_containing(event.x_root, event.y_root)
                is_descendant = False
                chk = ptr
                while chk is not None:
                    if chk is self.controls_canvas or chk is controls_tab:
                        is_descendant = True
                        break
                    chk = getattr(chk, "master", None)
                if not is_descendant:
                    return
                if getattr(event, "num", None) == 4:
                    steps = -1
                elif getattr(event, "num", None) == 5:
                    steps = 1
                else:
                    delta = getattr(event, "delta", 0) or 0
                    if delta == 0:
                        return
                    steps = -1 if delta > 0 else 1
                first, last = self.controls_canvas.yview()
                if (steps < 0 and first > 0.0) or (steps > 0 and last < 1.0):
                    self.controls_canvas.yview_scroll(steps, "units")
                    return "break"
            except Exception:
                return

        for _seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                self.master.bind(_seq, _on_controls_wheel, add="+")
            except Exception:
                pass
        
        status_bar = tk.Frame(controls_tab, bg=SURFACE_COLOR_ALT)
        status_bar.pack(fill=tk.X, pady=(0, 6))
        self.status_label = ttk.Label(status_bar, text=_t("status_disconnected"), style="Danger.TLabel", font=FONT_SMALL)
        self.status_label.pack(side=tk.LEFT, anchor="w", padx=(4, 6))
        self.btn_quick_connect = ttk.Button(status_bar, text=_t("btn_quick_connect", default="🔗 Connetti"), style="Info.TButton", command=self.connect_to_server)
        self.btn_quick_connect.pack(side=tk.RIGHT, padx=2)
        self.audio_progress_label = ttk.Label(status_bar, text="", style="Muted.TLabel", font=FONT_SMALL)
        self.audio_progress_label.pack(side=tk.RIGHT, padx=(0, 8))
        
        # --- HERO SUMMARY CARD (Modern Dark Fantasy) ---
        hero_card = tk.Frame(controls_tab, bg=SURFACE_COLOR, highlightbackground=BORDER_GOLD, highlightthickness=1, padx=10, pady=8)
        hero_card.pack(fill=tk.X, pady=(0, 8))
        
        hero_top = tk.Frame(hero_card, bg=SURFACE_COLOR)
        hero_top.pack(fill=tk.X, pady=(0, 6))

        self.hero_token_canvas = tk.Canvas(hero_top, width=46, height=46, bg=SURFACE_COLOR_ALT, highlightthickness=1, highlightbackground=BORDER_GOLD, cursor="hand2")
        self.hero_token_canvas.pack(side=tk.LEFT, padx=(0, 8))
        self.hero_token_canvas.bind("<Button-1>", lambda e: self.open_stats_dialog())
        ToolTip(self.hero_token_canvas, "Clicca per aprire la Scheda Personaggio (Scorciatoia: C)")

        hero_text_col = tk.Frame(hero_top, bg=SURFACE_COLOR)
        hero_text_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.hero_name_lbl = tk.Label(hero_text_col, text=self.name or _t("no_character"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=ACCENT_GOLD, cursor="hand2")
        self.hero_name_lbl.pack(anchor="w")
        self.hero_name_lbl.bind("<Button-1>", lambda e: self.open_stats_dialog())
        ToolTip(self.hero_name_lbl, "Clicca per visualizzare la Scheda Personaggio (C)")
        
        self.hero_class_lbl = tk.Label(hero_text_col, text=_t("adventurer_lvl", lvl=1), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        self.hero_class_lbl.pack(anchor="w")
        
        # Barra HP Visuale
        hp_row = tk.Frame(hero_card, bg=SURFACE_COLOR)
        hp_row.pack(fill=tk.X, pady=(2, 2))
        self.hero_hp_lbl = tk.Label(hp_row, text="HP: -- / --", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR)
        self.hero_hp_lbl.pack(anchor="w")
        
        self.hero_hp_bar_bg = tk.Frame(hero_card, bg="#0D0E12", highlightbackground=BORDER_COLOR, highlightthickness=1, height=14)
        self.hero_hp_bar_bg.pack(fill=tk.X, pady=(2, 6))
        self.hero_hp_bar_fill = tk.Frame(self.hero_hp_bar_bg, bg=ACCENT_GREEN, height=12)
        self.hero_hp_bar_fill.place(x=0, y=0, width=0, relwidth=0.0, relheight=1.0)
        
        # Badge Rapidi (Riga 1: CA, Velocità, Iniziativa)
        pill_row = tk.Frame(hero_card, bg=SURFACE_COLOR)
        pill_row.pack(fill=tk.X, pady=(4, 0))
        self.hero_ac_badge = tk.Label(pill_row, text=f"🛡️ {_t('sheet_ac_badge')}: 10", bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, font=FONT_SMALL, padx=6, pady=2, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.hero_ac_badge.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self.hero_speed_badge = tk.Label(pill_row, text=f"👟 {_t('sheet_speed_badge')}: 30ft", bg=SURFACE_COLOR_ALT, fg=ACCENT_BLUE, font=FONT_SMALL, padx=6, pady=2, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.hero_speed_badge.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        self.hero_init_badge = tk.Label(pill_row, text=f"⚡ {_t('sheet_init_badge')}: +0", bg=SURFACE_COLOR_ALT, fg=ACCENT_GREEN, font=FONT_SMALL, padx=6, pady=2, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.hero_init_badge.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        # Pulsanti Rapidi Hero (Riga 2: Compagno, Torcia/Luce, Quota 3D, Zaino) - senza clipping a 1024x720
        self.hero_quick_row = tk.Frame(hero_card, bg=SURFACE_COLOR)
        self.hero_quick_row.pack(fill=tk.X, pady=(4, 0))

        self.hero_companion_btn = tk.Button(
            self.hero_quick_row, text="🐾", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=6, pady=2,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=BORDER_COLOR, command=self.open_companion_panel
        )
        self.hero_companion_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ToolTip(self.hero_companion_btn, lambda: "Famiglio, Compagno Animale & Evocazioni (D&D 5e)")

        self.hero_light_btn = tk.Button(
            self.hero_quick_row, text="🕯️", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=6, pady=2,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=BORDER_COLOR, command=self.quick_toggle_light
        )
        self.hero_light_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        self.hero_light_btn.bind("<Button-3>", self.open_light_presets_menu)
        ToolTip(self.hero_light_btn, lambda: "Accendi/Spegni Torcia o Luce (Click destro per opzioni)")

        self.hero_elevation_btn = tk.Button(
            self.hero_quick_row, text="📐 0ft", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=6, pady=2,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=BORDER_COLOR, command=lambda: self.open_elevation_dialog(self.name)
        )
        self.hero_elevation_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        ToolTip(self.hero_elevation_btn, lambda: "Quota 3D & Altitudine (PHB p. 183 - Click per modificare)")

        self.hero_backpack_btn = tk.Button(
            self.hero_quick_row, text="🎒", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=6, pady=2,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.quick_toggle_backpack
        )
        self.hero_backpack_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))
        ToolTip(self.hero_backpack_btn, lambda: _t("btn_drop_backpack") if not getattr(getattr(self, "active_character", None), "backpack_dropped", False) else _t("btn_pickup_backpack"))

        
        # --- ACTION ECONOMY TRACKER (D&D 5e) ---
        self.economy_frame = tk.Frame(controls_tab, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        self.economy_frame.pack(fill=tk.X, pady=(0, 8))
        
        econ_hdr = tk.Frame(self.economy_frame, bg=SURFACE_COLOR)
        econ_hdr.pack(fill=tk.X, pady=(0, 4))
        self.lbl_econ_hdr = tk.Label(econ_hdr, text=_t("turn_economy"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_econ_hdr.pack(side=tk.LEFT)
        self.btn_reset_econ = tk.Label(econ_hdr, text=_t("turn_economy_reset"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED, cursor="hand2")
        self.btn_reset_econ.pack(side=tk.RIGHT)
        self.btn_reset_econ.bind("<Button-1>", lambda e: self.reset_turn_resources())
        ToolTip(self.btn_reset_econ, lambda: _t("tooltip_reset_economy"))

        # Slot Azioni (Pillole / Toggle)
        econ_badges = tk.Frame(self.economy_frame, bg=SURFACE_COLOR)
        econ_badges.pack(fill=tk.X, pady=(2, 4))

        self.btn_act_tracker = tk.Button(
            econ_badges, text=_t("btn_act"), font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=4, pady=2,
            bg=ACCENT_GREEN, fg="white", activebackground=SURFACE_COLOR_ALT, command=self.toggle_action
        )
        self.btn_act_tracker.pack(side=tk.LEFT, padx=(0, 2), fill=tk.X, expand=True)
        ToolTip(self.btn_act_tracker, lambda: _t("tooltip_act"))

        self.btn_bonus_tracker = tk.Button(
            econ_badges, text=_t("btn_bonus"), font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=4, pady=2,
            bg="#3B82F6", fg="white", activebackground=SURFACE_COLOR_ALT, command=self.toggle_bonus
        )
        self.btn_bonus_tracker.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        ToolTip(self.btn_bonus_tracker, lambda: _t("tooltip_bonus"))

        self.btn_react_tracker = tk.Button(
            econ_badges, text=_t("btn_react"), font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=4, pady=2,
            bg="#F59E0B", fg="white", activebackground=SURFACE_COLOR_ALT, command=self.toggle_reaction
        )
        self.btn_react_tracker.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)
        ToolTip(self.btn_react_tracker, lambda: _t("tooltip_react"))

        # Tracker Movimento
        self.lbl_movement_tracker = tk.Label(
            self.economy_frame, text=_t("lbl_movement", used=0, total=30, rem=30),
            font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_COLOR
        )
        self.lbl_movement_tracker.pack(anchor="w", pady=(2, 4))

        # Bottoni Rapidi Scatto & Disimpegno
        econ_quick_actions = tk.Frame(self.economy_frame, bg=SURFACE_COLOR)
        econ_quick_actions.pack(fill=tk.X, pady=(2, 0))

        self.btn_dash = tk.Button(
            econ_quick_actions, text=_t("btn_dash"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_dash
        )
        self.btn_dash.pack(side=tk.LEFT, padx=(0, 2), fill=tk.X, expand=True)
        self.btn_dash._tooltip = ToolTip(self.btn_dash, lambda: _t("tooltip_dash"))

        self.btn_disengage = tk.Button(
            econ_quick_actions, text=_t("btn_disengage"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_disengage
        )
        self.btn_disengage.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)
        self.btn_disengage._tooltip = ToolTip(self.btn_disengage, lambda: _t("tooltip_disengage"))

        # Seconda riga: Schivata & Aiuto
        econ_quick_actions_2 = tk.Frame(self.economy_frame, bg=SURFACE_COLOR)
        econ_quick_actions_2.pack(fill=tk.X, pady=(2, 0))

        self.btn_dodge = tk.Button(
            econ_quick_actions_2, text=_t("btn_dodge"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_dodge
        )
        self.btn_dodge.pack(side=tk.LEFT, padx=(0, 2), fill=tk.X, expand=True)
        self.btn_dodge._tooltip = ToolTip(self.btn_dodge, lambda: _t("tooltip_dodge"))

        self.btn_help = tk.Button(
            econ_quick_actions_2, text=_t("btn_help"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_help
        )
        self.btn_help.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)
        self.btn_help._tooltip = ToolTip(self.btn_help, lambda: _t("tooltip_help"))

        # Terza riga: Manovre Tattiche 5e (Lotta & Spinta RAW)
        econ_quick_actions_3 = tk.Frame(self.economy_frame, bg=SURFACE_COLOR)
        econ_quick_actions_3.pack(fill=tk.X, pady=(2, 0))

        self.btn_grapple = tk.Button(
            econ_quick_actions_3, text=_t("btn_grapple", default="🤼 Lotta"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_grapple
        )
        self.btn_grapple.pack(side=tk.LEFT, padx=(0, 2), fill=tk.X, expand=True)
        self.btn_grapple._tooltip = ToolTip(self.btn_grapple, lambda: "Tenta di afferrare il bersaglio con una prova contrapposta di Forza (Atletica) [PHB p. 195]")

        self.btn_shove = tk.Button(
            econ_quick_actions_3, text=_t("btn_shove", default="💨 Spingi"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_shove
        )
        self.btn_shove.pack(side=tk.LEFT, padx=(2, 2), fill=tk.X, expand=True)
        self.btn_shove._tooltip = ToolTip(self.btn_shove, lambda: "Spingi il bersaglio per atterrarlo Prono o farlo arretrare di 5 ft [PHB p. 195]")

        self.btn_ammo = tk.Button(
            econ_quick_actions_3, text=_t("btn_ammo", default="🏹 Munizioni"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_ammo_recovery
        )
        self.btn_ammo.pack(side=tk.LEFT, padx=(2, 2), fill=tk.X, expand=True)
        self.btn_ammo._tooltip = ToolTip(self.btn_ammo, lambda: "Recupera il 50% delle munizioni impiegate in combattimento (PHB p. 146)")

        self.btn_ready = tk.Button(
            econ_quick_actions_3, text=_t("btn_ready", default="⏱️ Prepara"), font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_ready_action
        )
        self.btn_ready.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)
        self.btn_ready._tooltip = ToolTip(self.btn_ready, lambda: "Prepara un'Azione (Ready Action - PHB p. 193) o innesca l'azione preparata con la tua Reazione")

        # Quarta riga: Utility Rapide (Alzati da Prono, Negozi, Downtime, Poteri Speciali 5e)
        econ_quick_actions_4 = tk.Frame(self.economy_frame, bg=SURFACE_COLOR)
        econ_quick_actions_4.pack(fill=tk.X, pady=(2, 0))

        self.btn_stand_up = tk.Button(
            econ_quick_actions_4, text="⬆️ Alzati", font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.perform_stand_up
        )
        self.btn_stand_up.pack(side=tk.LEFT, padx=(0, 2), fill=tk.X, expand=True)
        self.btn_stand_up._tooltip = ToolTip(self.btn_stand_up, lambda: "Alzati dalla condizione Prono consumando metà velocità di movimento (PHB p. 190)")

        self.btn_shop = tk.Button(
            econ_quick_actions_4, text="💰 Negozi", font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.open_shop_dialog
        )
        self.btn_shop.pack(side=tk.LEFT, padx=(2, 2), fill=tk.X, expand=True)
        self.btn_shop._tooltip = ToolTip(self.btn_shop, lambda: "Sfoglia ed acquista equipaggiamento dai negozi aperti dal DM")

        self.btn_downtime = tk.Button(
            econ_quick_actions_4, text="🛠️ Downtime", font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.open_downtime_dialog
        )
        self.btn_downtime.pack(side=tk.LEFT, padx=(2, 2), fill=tk.X, expand=True)
        self.btn_downtime._tooltip = ToolTip(self.btn_downtime, lambda: "Avvia attività di Tempo Libero tra un'avventura e l'altra (PHB / XGtE)")

        self.btn_special_powers = tk.Button(
            econ_quick_actions_4, text="⚔️ Poteri 5e", font=FONT_SMALL, relief=tk.FLAT, bd=0,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.open_special_abilities_dialog
        )
        self.btn_special_powers.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)
        self.btn_special_powers._tooltip = ToolTip(self.btn_special_powers, lambda: "Pannello rapido per Privilegi di Classe, Tratti Razziali, Regole Opzionali DMG e Manovre")

        # Barra HUD Bersaglio Corrente (Target HUD)
        self.target_hud_frame = tk.Frame(self.economy_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.target_hud_frame.pack(fill=tk.X, pady=(4, 0))

        self.lbl_target_hud = tk.Label(
            self.target_hud_frame, text=_t("lbl_target_none", default="🎯 Bersaglio: Nessuno"), font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED
        )
        self.lbl_target_hud.pack(side=tk.LEFT, padx=(6, 2), pady=3, fill=tk.X, expand=True)

        self.btn_target_hud_clear = tk.Button(
            self.target_hud_frame, text="✕", font=("Segoe UI", 8, "bold"), bd=0, relief=tk.FLAT,
            bg=SURFACE_LIGHT, fg=TEXT_MUTED, activebackground=BORDER_COLOR, activeforeground=TEXT_COLOR,
            cursor="hand2", command=self.map_canvas.clear_target
        )
        self.btn_target_hud_clear.pack(side=tk.RIGHT, padx=4, pady=2)

        # Scelta Personaggio Attivo
        self.lbl_change_char = tk.Label(controls_tab, text=_t("change_active_char"), font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_MUTED)
        self.lbl_change_char.pack(anchor="w", pady=(2, 2))
        
        char_select_frame = tk.Frame(controls_tab, bg=SURFACE_COLOR)
        char_select_frame.pack(fill=tk.X, pady=(0, 6))

        self.active_character_var = tk.StringVar(value=self.name)
        self.active_character_combo = ttk.Combobox(char_select_frame, textvariable=self.active_character_var, state="readonly")
        self.active_character_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.active_character_combo.bind("<<ComboboxSelected>>", self.on_active_character_changed)

        btn_mgr_char = ttk.Button(char_select_frame, text="👤", width=3, style="Tool.TButton", command=self.open_character_manager_dialog)
        btn_mgr_char.pack(side=tk.LEFT)
        ToolTip(btn_mgr_char, lambda: _t("char_manager_header"))
        
        # Griglia Compatta 2x3 Azioni Eroe (Previene overflow verticale su schermi compatti)
        actions_grid = ttk.Frame(controls_tab)
        actions_grid.pack(fill=tk.X, pady=(0, 4))
        actions_grid.columnconfigure(0, weight=1)
        actions_grid.columnconfigure(1, weight=1)

        self.stats_button = ttk.Button(actions_grid, text=_t("btn_sheet"), command=self.open_stats_dialog, style='Gold.TButton')
        self.stats_button.grid(row=0, column=0, sticky="ew", padx=(0, 2), pady=2)
        
        self.roll_button = ttk.Button(actions_grid, text=_t("btn_roll_dice"), command=getattr(self, "roll_dice_dialog", lambda: None), style="Primary.TButton")
        self.roll_button.grid(row=0, column=1, sticky="ew", padx=(2, 0), pady=2)
        
        self.action_button = ttk.Button(actions_grid, text=_t("btn_action"), command=getattr(self, "open_action_dialog", lambda: None), style="Secondary.TButton")
        self.action_button.grid(row=1, column=0, sticky="ew", padx=(0, 2), pady=2)

        self.btn_short_rest = ttk.Button(actions_grid, text=_t("btn_short_rest"), command=self.open_short_rest_dialog, style='Info.TButton')
        self.btn_short_rest.grid(row=1, column=1, sticky="ew", padx=(2, 0), pady=2)

        self.travel_button = ttk.Button(actions_grid, text=_t("btn_travel_actions"), command=getattr(self, "open_travel_dialog", lambda: None), style="Secondary.TButton")
        self.travel_button.grid(row=2, column=0, sticky="ew", padx=(0, 2), pady=2)

        self.btn_long_rest = ttk.Button(actions_grid, text=_t("btn_long_rest"), command=self.request_long_rest, style='Info.TButton')
        self.btn_long_rest.grid(row=2, column=1, sticky="ew", padx=(2, 0), pady=2)

        # Privilegi di Classe (Guerriero / Barbaro / ecc. - Riga Compatta 3 Colonne)
        self.class_features_frame = ttk.LabelFrame(controls_tab, text=_t("lbl_class_features"))
        self.class_features_frame.pack(fill=tk.X, pady=(2, 4))

        cf_row = tk.Frame(self.class_features_frame, bg=SURFACE_COLOR, padx=2, pady=2)
        cf_row.pack(fill=tk.X)
        self.btn_second_wind = tk.Button(
            cf_row, text=_t("btn_second_wind"), font=FONT_SMALL, relief=tk.FLAT, bd=0, pady=3,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.use_second_wind
        )
        self.btn_second_wind.pack(side=tk.LEFT, padx=(0, 2), fill=tk.X, expand=True)
        ToolTip(self.btn_second_wind, lambda: self._get_feature_tooltip("second_wind"))

        self.btn_action_surge = tk.Button(
            cf_row, text=_t("btn_action_surge"), font=FONT_SMALL, relief=tk.FLAT, bd=0, pady=3,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.use_action_surge
        )
        self.btn_action_surge.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        ToolTip(self.btn_action_surge, lambda: self._get_feature_tooltip("action_surge"))

        self.btn_rage = tk.Button(
            cf_row, text=_t("btn_rage"), font=FONT_SMALL, relief=tk.FLAT, bd=0, pady=3,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, activebackground=BORDER_COLOR, command=self.use_rage
        )
        self.btn_rage.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)
        ToolTip(self.btn_rage, lambda: self._get_feature_tooltip("rage"))
        
        self.combat_btn = ttk.Button(controls_tab, text=_t("btn_request_combat"), command=self.request_combat, style='Gold.TButton')
        self.combat_btn.pack(fill=tk.X, pady=2)
        
        self.end_turn_btn = ttk.Button(controls_tab, text=_t("btn_end_turn"), command=self.end_turn, style='Danger.TButton')
        
        # Hotbar al fondo del right_panel
        self.hotbar_frame = tk.Frame(self.right_notebook.master, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, pady=4, padx=4)
        self.hotbar_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=6, padx=6)
        self.hotbar_buttons = []
        for i in range(10):
            btn = ttk.Button(self.hotbar_frame, text=f"{i+1}", width=3, style="Hotbar.TButton")
            btn.grid(row=0, column=i, padx=1)
            btn.bind("<Button-1>", lambda e, idx=i, b=btn: None if str(b.cget("state")) == "disabled" else getattr(self, "on_hotbar_click")(idx))
            btn.bind("<Button-3>", lambda e, idx=i, b=btn: None if str(b.cget("state")) == "disabled" else getattr(self, "on_hotbar_right_click")(idx))
            ToolTip(btn, lambda idx=i: self._get_hotbar_tooltip(idx))
            self.hotbar_buttons.append(btn)
            key_num = str((i + 1) % 10)
            self.master.bind(
                f"<Alt-Key-{key_num}>",
                lambda e, idx=i, b=btn: None if str(b.cget("state")) == "disabled" else self.on_hotbar_click(idx),
            )
        
        self.set_controls_state(tk.DISABLED)
        self.update_hero_summary_card()

        # Scorciatoia universale Command Palette (Ctrl+K)
        self.master.bind("<Control-k>", self.open_command_palette)
        self.master.bind("<Control-K>", self.open_command_palette)
        # Scorciatoia Collassa/Espandi Barra Laterale (Ctrl+B)
        self.master.bind("<Control-b>", self.toggle_sidebar)
        self.master.bind("<Control-B>", self.toggle_sidebar)
        # Scorciatoia Schermo Intero (F11 / Esc) & Scheda PG (C)
        self.master.bind("<F11>", self.toggle_fullscreen)
        self.master.bind("<Escape>", self._on_key_escape)
        self.master.bind("<c>", self._on_key_c)
        self.master.bind("<C>", self._on_key_c)
        # Scorciatoie Navigazione Mappa (Spazio, H, P)
        self.master.bind("<KeyPress-space>", self._on_space_key_press)
        self.master.bind("<KeyRelease-space>", self._on_space_key_release)
        self.master.bind("<h>", self._on_shortcut_pan_key)
        self.master.bind("<H>", self._on_shortcut_pan_key)
        self.master.bind("<p>", self._on_shortcut_pan_key)
        self.master.bind("<P>", self._on_shortcut_pan_key)

    def _on_token_double_click(self, token_name):
        if token_name == getattr(self, "name", None):
            self.open_stats_dialog()
            return
        if self.map_canvas and hasattr(self.map_canvas, "center_on_token"):
            self.map_canvas.center_on_token(token_name)

    def open_command_palette(self, event=None):
        existing = getattr(self, "_command_palette_win", None)
        try:
            if existing is not None and existing.winfo_exists():
                existing.destroy()
                self._command_palette_win = None
                return "break"
        except Exception:
            self._command_palette_win = None
        try:
            from components.ui_components import CommandPaletteDialog
            self._command_palette_win = CommandPaletteDialog(
                self.master,
                map_canvas=self.map_canvas,
                on_action=self._handle_command_palette_action,
                is_dm=False,
                player_names=list(self.players_data.keys())
            )
        except Exception as e:
            print("Error opening CommandPaletteDialog:", e)
        return "break"

    def _handle_command_palette_action(self, action_type, payload):
        if action_type == "roll":
            formula = payload.strip()
            if not formula.startswith("/"):
                formula = f"/roll {formula}"
            self.send_chat_message(formula)
        elif action_type == "center_token":
            if self.map_canvas and hasattr(self.map_canvas, "center_on_token"):
                self.map_canvas.center_on_token(payload)
        elif action_type == "action":
            if payload == "open_sheet":
                self.open_stats_dialog()
            elif payload == "open_manuals":
                self.open_manuals_dialog()
            elif payload == "toggle_ruler":
                self.toggle_ruler_mode()
            elif payload == "toggle_pan":
                self.toggle_pan_mode()
            elif payload == "open_aoe":
                self.open_aoe_dialog()
            elif payload == "center_map" and self.map_canvas:
                self.map_canvas.center_view()
            elif payload == "toggle_fullscreen":
                self.toggle_fullscreen()

    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not getattr(self, "is_fullscreen", False)
        self.master.attributes("-fullscreen", self.is_fullscreen)
        if hasattr(self, "btn_fullscreen"):
            self.btn_fullscreen.config(text="🗗" if self.is_fullscreen else "⛶")
        if self.is_fullscreen:
            self.show_toast(_t("toast_fullscreen_on"), title=_t("menu_fullscreen"), toast_type="info")
        else:
            self.show_toast(_t("toast_fullscreen_off"), title=_t("menu_fullscreen"), toast_type="info")

    def toggle_sidebar(self, event=None):
        """Comprimi o espandi la barra laterale destra (Chat e Controlli Eroe) per massimizzare la mappa tattica."""
        self.sidebar_collapsed = not getattr(self, "sidebar_collapsed", False)
        if self.sidebar_collapsed:
            if hasattr(self, "right_panel"):
                self.right_panel.grid_remove()
            if hasattr(self, "btn_hud_toggle_sidebar"):
                self.btn_hud_toggle_sidebar.config(text="◀ Chat & Eroe", width=14, style="HudGold.TButton")
            if hasattr(self, "btn_collapse_panel"):
                self.btn_collapse_panel.config(text="◀ Espandi")
            self.show_toast("Mappa ingrandita a tutto schermo (Premi Ctrl+B per riaprire)", title="VTT Tattico", toast_type="info")
        else:
            if hasattr(self, "right_panel"):
                self.right_panel.grid()
            if hasattr(self, "btn_hud_toggle_sidebar"):
                self.btn_hud_toggle_sidebar.config(text="▶", width=3, style="HudGold.TButton")
            if hasattr(self, "btn_collapse_panel"):
                self.btn_collapse_panel.config(text="▶ Comprimi")
            self._on_right_notebook_tab_changed()

    def toggle_3d_dice(self):
        self.enable_3d_dice = not getattr(self, "enable_3d_dice", True)
        status_msg = _t("dice_3d_enabled_toast") if self.enable_3d_dice else _t("dice_3d_disabled_toast")
        if hasattr(self, "show_toast"):
            self.show_toast(status_msg, title="🎲 Dadi 3D", toast_type="gold" if self.enable_3d_dice else "info")

    def trigger_3d_dice_roll(self, formula: str, result: dict, player_name: str = "Giocatore", reason: str = ""):
        if not getattr(self, "enable_3d_dice", True):
            return
        parent = getattr(self, "map_canvas", None) or getattr(self, "map_outer_frame", None) or getattr(self, "master", None)
        if not parent:
            return
        try:
            from components.dice_3d_canvas import Dice3DOverlay
            if not getattr(self, "dice_3d_overlay", None):
                self.dice_3d_overlay = Dice3DOverlay(
                    parent,
                    sound_enabled=getattr(self, "dice_sound_enabled", True),
                    speed=getattr(self, "dice_speed", "normal")
                )
            self.dice_3d_overlay.roll(formula, result, player_name=player_name, reason=reason)
        except Exception as e:
            print(f"[Client] Errore animazione Dadi 3D: {e}")

    def exit_fullscreen(self, event=None):
        if getattr(self, "is_fullscreen", False):
            self.is_fullscreen = False
            self.master.attributes("-fullscreen", False)
            if hasattr(self, "btn_fullscreen"):
                self.btn_fullscreen.config(text="⛶")
            self.show_toast(_t("toast_fullscreen_off"), title=_t("menu_fullscreen"), toast_type="info")
        elif self.map_canvas and getattr(self.map_canvas, "pan_mode", False):
            self.map_canvas.toggle_pan_mode(False)

    def _deactivate_all_map_tools(self, except_tool=None):
        """Garantisce la mutua esclusione tra gli strumenti mappa (Pan, Righello, Penna, AoE, Targeting)."""
        if except_tool != "pan" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "pan_mode", False):
            self.map_canvas.toggle_pan_mode(False)
        if hasattr(self, "pan_btn") and self.pan_btn and except_tool != "pan":
            self.pan_btn.configure(style="Tool.TButton")
        if hasattr(self, "btn_hud_pan") and self.btn_hud_pan and except_tool != "pan":
            self.btn_hud_pan.configure(style="Hud.TButton")

        if except_tool != "ruler" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "ruler_mode", False):
            self.map_canvas.toggle_ruler_mode(False)
        if hasattr(self, "measure_btn") and self.measure_btn and except_tool != "ruler":
            self.measure_btn.configure(style="Tool.TButton")
        if hasattr(self, "btn_hud_ruler") and self.btn_hud_ruler and except_tool != "ruler":
            self.btn_hud_ruler.configure(style="Hud.TButton")

        if except_tool != "pen" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "pen_mode", False):
            self.map_canvas.toggle_pen_mode(False)
        if hasattr(self, "pen_btn") and self.pen_btn and except_tool != "pen":
            self.pen_btn.configure(style="Tool.TButton")

        if except_tool != "aoe" and getattr(self, "aoe_mode", False):
            self.aoe_mode = False
            self.aoe_params = None
        if except_tool != "aoe" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "aoe_preview_params", None):
            self.map_canvas.aoe_preview_params = None
            self.map_canvas._last_aoe_preview_hex = None
            self.map_canvas._last_aoe_preview_world_ft = None
            self.map_canvas._last_aoe_preview_result = None
            self.map_canvas.delete("aoe_preview")
        if hasattr(self, "aoe_button") and self.aoe_button and except_tool != "aoe":
            self.aoe_button.configure(style="Tool.TButton")

        if except_tool != "targeting":
            for attr in ("attack_targeting_mode", "help_targeting_mode", "targeting_mode"):
                if getattr(self, attr, False):
                    setattr(self, attr, False)

    def _on_canvas_tool_mode_changed(self, active_tool):
        if active_tool == "escape":
            self._deactivate_all_map_tools(except_tool=None)
            return
        if active_tool in ("pan", "ruler", "pen"):
            self._deactivate_all_map_tools(except_tool=active_tool)
        if hasattr(self, "pan_btn") and self.pan_btn:
            self.pan_btn.configure(style="ToolActive.TButton" if getattr(self.map_canvas, "pan_mode", False) else "Tool.TButton")
        if hasattr(self, "btn_hud_pan") and self.btn_hud_pan:
            self.btn_hud_pan.configure(style="HudGold.TButton" if getattr(self.map_canvas, "pan_mode", False) else "Hud.TButton")
        if hasattr(self, "measure_btn") and self.measure_btn:
            self.measure_btn.configure(style="ToolActive.TButton" if getattr(self.map_canvas, "ruler_mode", False) else "Tool.TButton")
        if hasattr(self, "btn_hud_ruler") and self.btn_hud_ruler:
            self.btn_hud_ruler.configure(style="HudGold.TButton" if getattr(self.map_canvas, "ruler_mode", False) else "Hud.TButton")
        if hasattr(self, "pen_btn") and self.pen_btn:
            self.pen_btn.configure(style="ToolActive.TButton" if getattr(self.map_canvas, "pen_mode", False) else "Tool.TButton")

    def toggle_pan_mode(self):
        if self.map_canvas and hasattr(self.map_canvas, "toggle_pan_mode"):
            will_activate = not getattr(self.map_canvas, "pan_mode", False)
            if will_activate:
                self._deactivate_all_map_tools(except_tool="pan")
            is_active = self.map_canvas.toggle_pan_mode()
            if hasattr(self, "pan_btn") and self.pan_btn:
                self.pan_btn.configure(style="ToolActive.TButton" if is_active else "Tool.TButton")
            if hasattr(self, "btn_hud_pan") and self.btn_hud_pan:
                self.btn_hud_pan.configure(style="HudGold.TButton" if is_active else "Hud.TButton")
            if hasattr(self, "show_toast"):
                if is_active:
                    self.show_toast("Modalità Navigazione Mappa attiva (Trascina con Tasto Sinistro)", title="✋ Pan Mappa", toast_type="info")
                else:
                    self.show_toast("Modalità Navigazione Mappa disattivata", title="✋ Pan Mappa", toast_type="info")
            return is_active
        return False

    def _on_space_key_press(self, event):
        focus = self.master.focus_get()
        if focus:
            try:
                cls_name = focus.winfo_class()
                if cls_name in ("Entry", "Text", "TEntry", "Combobox", "TCombobox", "Spinbox", "TSpinbox"):
                    return
            except Exception:
                pass
        if self.map_canvas and hasattr(self.map_canvas, "_on_space_press"):
            self.map_canvas._on_space_press(event)

    def _on_space_key_release(self, event):
        if self.map_canvas and hasattr(self.map_canvas, "_on_space_release"):
            self.map_canvas._on_space_release(event)

    def _on_shortcut_pan_key(self, event):
        focus = self.master.focus_get()
        if focus:
            try:
                cls_name = focus.winfo_class()
                if cls_name in ("Entry", "Text", "TEntry", "Combobox", "TCombobox", "Spinbox", "TSpinbox"):
                    return
            except Exception:
                pass
        self.toggle_pan_mode()

    @staticmethod
    def _parse_authoritative_ac(p_dict, srv_sheet=None):
        """Parse and validate server-authoritative AC integer in [1, 60]; reject bool/NaN/inf/fractional/strings."""
        import math
        candidates = []
        if isinstance(p_dict, dict) and "ac" in p_dict and p_dict.get("ac") is not None:
            candidates.append(p_dict.get("ac"))
        if isinstance(srv_sheet, dict):
            if "ac" in srv_sheet and srv_sheet.get("ac") is not None:
                candidates.append(srv_sheet.get("ac"))
            elif "armor_class" in srv_sheet and srv_sheet.get("armor_class") is not None:
                candidates.append(srv_sheet.get("armor_class"))
        for raw in candidates:
            if raw is None or isinstance(raw, (bool, dict, list)):
                continue
            try:
                if isinstance(raw, float):
                    if not math.isfinite(raw) or raw != int(raw):
                        continue
                    val = int(raw)
                elif isinstance(raw, int):
                    val = raw
                elif isinstance(raw, str):
                    s = raw.strip()
                    if not s:
                        continue
                    val = int(s)
                else:
                    continue
            except (ValueError, TypeError, OverflowError):
                continue
            if 1 <= val <= 60:
                return val
        return None

    def _is_session_identity_locked(self) -> bool:
        return bool(getattr(self, "is_connected", False) or getattr(self, "_is_connecting", False))

    def _get_bound_session_name(self):
        if ClientGUI._is_session_identity_locked(self):
            sess = getattr(self, "session_player_name", None)
            if isinstance(sess, str) and sess.strip():
                return sess.strip()
        return getattr(self, "name", None)

    def _notify_character_switch_blocked(self, attempted_name: str, bound_name: str):
        p_map = getattr(self, "players_data", None) or {}
        p_info = p_map.get(attempted_name) if isinstance(p_map, dict) else None
        if isinstance(p_info, dict) and attempted_name != bound_name and p_info.get("owner") != bound_name:
            msg = (
                f"Impossibile passare a '{attempted_name}': appartiene o è controllato da un altro partecipante "
                f"nella sessione attiva (connesso come '{bound_name}'). Disconnettiti e riconnettiti per cambiare personaggio."
            )
        else:
            msg = (
                f"Cambio personaggio bloccato durante la sessione attiva (connesso come '{bound_name}'). "
                "Disconnettiti e riconnettiti per cambiare personaggio."
            )
        if hasattr(self, "show_toast"):
            try:
                self.show_toast(msg, title="Cambio Personaggio Bloccato", toast_type="warning", duration=4500)
            except Exception:
                pass
        if hasattr(self, "log_to_chat"):
            try:
                self.log_to_chat(f"[SISTEMA]: {msg}", "Globale", sender="Sistema", color="#F59E0B")
            except Exception:
                pass

    def on_active_character_changed(self, event=None):
        new_active = self.active_character_var.get()
        if not new_active:
            return False
        if ClientGUI._is_session_identity_locked(self):
            bound_name = ClientGUI._get_bound_session_name(self)
            p_map = getattr(self, "players_data", None) or {}
            allowed = {bound_name} if bound_name else set()
            if isinstance(p_map, dict):
                for pn, pd in p_map.items():
                    if isinstance(pd, dict) and pd.get("owner") == bound_name and not pd.get("is_companion", False):
                        allowed.add(pn)
            if new_active not in allowed:
                restore_val = getattr(self, "controlled_entity_name", None) or bound_name or ""
                if hasattr(self, "active_character_var"):
                    self.active_character_var.set(restore_val)
                ClientGUI._notify_character_switch_blocked(self, new_active, bound_name or "")
                return False
            # Keep network/session identity stable; only update tactical focus
            self.name = bound_name
            self.controlled_entity_name = new_active
            if new_active == bound_name and getattr(self, "character_manager", None):
                bound_id = getattr(self, "session_character_id", None)
                restored = (
                    self.character_manager.get_character_by_id(bound_id)
                    if bound_id and hasattr(self.character_manager, "get_character_by_id")
                    else None
                ) or (
                    self.character_manager.get_character_by_name(bound_name)
                    if hasattr(self.character_manager, "get_character_by_name")
                    else None
                )
                if restored is not None:
                    self.active_character = restored
            if getattr(self, "map_canvas", None):
                self.map_canvas.player_name = new_active
                self.map_canvas.redraw()
            self.update_hero_summary_card()
            return True

        self.name = new_active
        self.controlled_entity_name = new_active
        char = getattr(self, "active_character", None)
        if self.character_manager:
            if not char or char.name != new_active:
                if hasattr(self.character_manager, "get_character_by_name"):
                    char = self.character_manager.get_character_by_name(new_active) or self.character_manager.get_or_create(new_active)
                else:
                    char = self.character_manager.get_or_create(new_active)
            self.active_character = char
            self.character_manager.active_character = char
        if getattr(self, "map_canvas", None):
            self.map_canvas.player_name = new_active
            self.map_canvas.redraw()
        self.update_hero_summary_card()
        if getattr(self, "stats_overlay_visible", False):
            self.show_stats_overlay()
        detached = getattr(self, "stats_detached_window", None)
        if detached is not None:
            try:
                if detached.winfo_exists():
                    detached.destroy()
                    self.stats_detached_window = None
                    self.detach_character_sheet()
            except Exception:
                self.stats_detached_window = None
        if hasattr(self, 'hotbar_buttons') and char and hasattr(char, 'hotbar') and isinstance(char.hotbar, list):
            for i in range(min(10, len(char.hotbar))):
                cmd = char.hotbar[i]
                btn_style = "HotbarAssigned.TButton" if cmd else "Hotbar.TButton"
                self.hotbar_buttons[i].config(text=cmd[:10] if cmd else f"{i+1}", style=btn_style)
        return True

    def update_hero_summary_card(self):
        if not hasattr(self, 'hero_name_lbl'): return
        self._update_contextual_class_features()
        char = getattr(self, 'active_character', None)
        if hasattr(self, 'hero_token_canvas'):
            from common.image_utils import render_avatar_on_canvas
            av_b64 = getattr(char, 'avatar_b64', "") if char else ""
            c_name = char.name if char else (self.name or "")
            render_avatar_on_canvas(self.hero_token_canvas, av_b64, c_name, size=44)
        pref_unit = get_distance_unit()
        default_spd_str = format_distance_hexes(6, pref_unit).replace(" ", "")
        if not char:
            self.hero_name_lbl.config(text=self.name or _t("no_character"))
            self.hero_class_lbl.config(text=_t("select_or_create_char"))
            self.hero_hp_lbl.config(text="HP: -- / --")
            self.hero_ac_badge.config(text=f"🛡️ {_t('sheet_ac_badge')}: 10")
            self.hero_speed_badge.config(text=f"👟 {_t('sheet_speed_badge')}: {default_spd_str}")
            self.hero_init_badge.config(text=f"⚡ {_t('sheet_init_badge')}: +0")
            try: self.hero_hp_bar_fill.place_forget()
            except Exception: pass
            return
        
        self.hero_name_lbl.config(text=char.name)
        cls = getattr(char, 'char_class', _t('class_adventurer')) or _t('class_adventurer')
        lvl = getattr(char, 'level', 1) or 1
        race = getattr(char, 'race', '')
        race_str = f" • {race}" if race else ""
        self.hero_class_lbl.config(text=f"{_t('char_level_prefix')} {lvl} {cls}{race_str}")
        
        hp_cur = getattr(char, 'hp_current', 0)
        hp_max = getattr(char, 'hp_max', 1) or 1
        temp_hp = getattr(char, 'temp_hp', 0)
        temp_str = f" (+{temp_hp} Temp)" if temp_hp > 0 else ""
        exh = getattr(char, 'exhaustion_level', 0)
        exh_str = f" [{_t('exhaustion_prefix')} Lv{exh}]" if exh > 0 else ""
        conc_spell = getattr(char, 'concentrating_on', None)
        if not conc_spell and getattr(self, 'players_data', None) and getattr(self, 'name', None) in self.players_data:
            conc_spell = self.players_data[self.name].get('concentrating_on')
        conc_str = f"  🔮 [Conc: {conc_spell}]" if conc_spell else ""
        conds = getattr(char, 'conditions', [])
        cond_str = f"  ({', '.join(conds)})" if conds else ""
        self.hero_hp_lbl.config(text=f"HP: {hp_cur} / {hp_max}{temp_str}{exh_str}{conc_str}{cond_str}")
        
        ratio = max(0.0, min(1.0, hp_cur / max(1, hp_max)))
        bar_color = ACCENT_GREEN if ratio > 0.5 else ("#F59F00" if ratio > 0.25 else ACCENT_RED)
        self.hero_hp_bar_fill.config(bg=bar_color)
        self.hero_hp_bar_fill.place(x=0, y=0, width=0, relwidth=ratio, relheight=1.0)
        
        if ClientGUI._is_session_identity_locked(self):
            ac = getattr(char, 'ac', 10) or 10
        elif hasattr(char, 'get_effective_ac'):
            mods = getattr(char, 'get_item_modifiers', lambda: {})()
            has_def = (
                mods.get("equipped_armor") is not None or
                mods.get("has_shield", False) or
                mods.get("bonus_ac", 0) != 0 or
                mods.get("special_ac_base") is not None
            )
            ac = char.get_effective_ac() if has_def else (getattr(char, 'ac', 10) or 10)
        else:
            ac = getattr(char, 'ac', 10) or 10
        self.hero_ac_badge.config(text=f"🛡️ {_t('sheet_ac_badge')}: {ac}")
        eff_spd = getattr(char, 'get_effective_speed', lambda: None)()
        speed = eff_spd if eff_spd is not None else (getattr(char, 'speed', 30) if getattr(char, 'speed', None) is not None else 30)
        char_unit = getattr(char, 'speed_unit', None)
        hexes = speed_to_hexes(speed, char_unit)
        spd_display = format_distance_hexes(hexes, pref_unit).replace(" ", "")
        
        enc_status = getattr(char, 'get_encumbrance_status', lambda: {"tier": "normal", "color": "#10B981"})()
        tier = enc_status.get("tier", "normal")
        enc_tag = ""
        if tier == "encumbered":
            enc_tag = " [🟡]"
        elif tier == "heavily_encumbered":
            enc_tag = " [🔴]"
        elif tier == "overloaded":
            enc_tag = " [⛔]"

        self.hero_speed_badge.config(text=f"👟 {_t('sheet_speed_badge')}: {spd_display}{enc_tag}")
        raw_init = getattr(char, 'initiative', 0) or 0
        if raw_init != 0:
            init = raw_init
        elif hasattr(char, 'get_initiative_bonus'):
            init = char.get_initiative_bonus()
        elif hasattr(char, 'get_modifier'):
            init = char.get_modifier("DES")
            c_cls = str(getattr(char, 'char_class', '')).lower()
            c_lvl = int(getattr(char, 'level', 1) or 1)
            if ("bardo" in c_cls or "bard" in c_cls) and c_lvl >= 2:
                init += (((c_lvl - 1) // 4) + 2) // 2
        else:
            init = 0
        init_str = f"+{init}" if init >= 0 else str(init)
        self.hero_init_badge.config(text=f"⚡ {_t('sheet_init_badge')}: {init_str}")

        if hasattr(self, 'hero_backpack_btn'):
            if getattr(char, "backpack_dropped", False):
                self.hero_backpack_btn.config(text="🎒 [A Terra]", bg="#F59E0B", fg="black")
            else:
                self.hero_backpack_btn.config(text="🎒", bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)

        if hasattr(self, 'hero_light_btn'):
            light = getattr(char, "active_light", None)
            if light and isinstance(light, dict):
                icon = light.get("icon", "🕯️")
                rad = light.get("total_radius", 8)
                self.hero_light_btn.config(text=f"{icon} {rad}h", bg="#F59E0B", fg="black")
            else:
                self.hero_light_btn.config(text="🕯️", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED)

        if hasattr(self, 'hotbar_buttons') and char and hasattr(char, 'hotbar') and isinstance(char.hotbar, list):
            for i in range(min(10, len(char.hotbar))):
                cmd = char.hotbar[i]
                btn_style = "HotbarAssigned.TButton" if cmd else "Hotbar.TButton"
                self.hotbar_buttons[i].config(text=cmd[:10] if cmd else f"{i+1}", style=btn_style)

        if hasattr(self, 'hero_companion_btn'):
            my_companions = [
                p for p in getattr(self, "players_data", {}).values() 
                if (p.get("master_name") == self.name or p.get("owner") == self.name) and p.get("name") != self.name
            ]
            if my_companions:
                first_comp = my_companions[0]
                c_icon = "🦉" if first_comp.get("companion_type") == "familiar" else ("🐺" if first_comp.get("companion_type") == "beast" else "🐾")
                in_pocket = first_comp.get("in_pocket_dimension", False)
                if in_pocket:
                    self.hero_companion_btn.config(text=f"{c_icon} [Tasca]", bg="#374151", fg="#F59E0B")
                else:
                    self.hero_companion_btn.config(text=c_icon, bg="#064E3B", fg="#10B981")
            else:
                self.hero_companion_btn.config(text="🐾", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED)

        if hasattr(self, 'hero_elevation_btn'):
            my_data = self.players_data.get(self.name, {}) if isinstance(self.players_data, dict) else {}
            my_elev = my_data.get("elevation", 0) if isinstance(my_data, dict) else 0
            if my_elev != 0:
                self.hero_elevation_btn.config(text=f"⬆ {my_elev}ft", bg="#0284C7", fg="white")
            else:
                self.hero_elevation_btn.config(text="📐 0ft", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED)

        self.update_action_economy_ui()

    def quick_toggle_backpack(self):
        char = getattr(self, "active_character", None)
        if not char:
            return
        new_state = char.toggle_drop_backpack()
        if self.character_manager:
            self.character_manager.update_character(char)
            self.character_manager.save_characters()
            
        self.update_hero_summary_card()
        self.update_action_economy_ui()
        
        char_name = getattr(char, "name", self.name)
        if new_state:
            chat_msg = _t("msg_backpack_dropped", name=char_name)
            self.show_toast("🎒 Zaino sfilato a terra!\nIl carico dello zaino è escluso.", title="Zaino a Terra", toast_type="warning")
        else:
            chat_msg = _t("msg_backpack_picked_up", name=char_name)
            self.show_toast("🎒 Zaino raccolto da terra e rimesso in spalla.", title="Zaino Indossato", toast_type="success")
            
        if getattr(self, "is_connected", False):
            self.send_chat_message(chat_msg)
            from common.protocol import make_update_full_sheet_request
            try:
                self.network.send(make_update_full_sheet_request(char.to_dict()))
            except Exception:
                pass
        else:
            self.log_to_chat(chat_msg, "Globale", sender="Sistema", color="#F59E0B")

    def quick_toggle_light(self):
        char = getattr(self, "active_character", None)
        if not char:
            return
        is_active, status_text, preset = char.toggle_light()
        if self.character_manager:
            self.character_manager.update_character(char)
            self.character_manager.save_characters()
            
        self.update_hero_summary_card()
        char_name = getattr(char, "name", self.name)
        tot_r, color = char.get_light_specs()
        
        if is_active:
            name_p = preset.get("name_it", "Torcia")
            chat_msg = f"🕯️ [LUCE] {char_name} accende: {name_p} (Raggio: {tot_r} hex)!"
            self.show_toast(f"Sorgente accesa: {name_p}", title="Luce Accesa", toast_type="success")
        else:
            chat_msg = f"🕯️ [LUCE] {char_name} spegne la sorgente di luce."
            self.show_toast("Sorgente di luce spenta.", title="Luce Spenta", toast_type="info")
            
        if getattr(self, "is_connected", False):
            self.send_chat_message(chat_msg)
            from common.protocol import make_update_stats_request
            try:
                self.network.send(make_update_stats_request(
                    char.hp_current, char.hp_max, char.initiative, getattr(char, "conditions", []),
                    light_radius=tot_r, light_color=color, name=char_name
                ))
            except Exception:
                pass
        else:
            self.log_to_chat(chat_msg, "Globale", sender="Sistema", color="#FFD700")
            if hasattr(self, "map_canvas"):
                self.map_canvas.redraw()


    def open_light_presets_menu(self, event=None):
        """Menu contestuale per selezionare quale sorgente di luce usare."""
        char = getattr(self, "active_character", None)
        if not char:
            return
        menu = tk.Menu(self.master, tearoff=0)
        from client.character_manager import LIGHT_PRESETS
        is_en = (get_language() == "en")
        for key, p in LIGHT_PRESETS.items():
            name = p.get("name_en") if is_en else p.get("name_it")
            desc = p.get("desc_en") if is_en else p.get("desc_it")
            icon = p.get("icon", "🕯️")
            menu.add_command(label=f"{icon} {name} ({desc})", command=lambda k=key: self.set_light_preset(k))
        menu.add_separator()
        off_label = "🚫 Douse Light" if is_en else "🚫 Spegni Luce"
        menu.add_command(label=off_label, command=lambda: self.set_light_preset(None))
        try:
            if event:
                menu.tk_popup(event.x_root, event.y_root)
            else:
                menu.tk_popup(self.master.winfo_pointerx(), self.master.winfo_pointery())
        finally:
            menu.grab_release()

    def set_light_preset(self, preset_key):
        char = getattr(self, "active_character", None)
        if not char:
            return
        from client.character_manager import LIGHT_PRESETS
        if preset_key is None:
            char.active_light = None
        else:
            preset = LIGHT_PRESETS.get(preset_key, LIGHT_PRESETS["torch"])
            char.active_light = preset.copy()
        if self.character_manager:
            self.character_manager.update_character(char)
            self.character_manager.save_characters()
        self.update_hero_summary_card()
        char_name = getattr(char, "name", self.name)
        tot_r, color = char.get_light_specs()
        if char.active_light:
            chat_msg = f"🕯️ [LUCE] {char_name} attiva {char.active_light.get('name_it', 'Luce')} (Raggio: {tot_r} hex)!"
        else:
            chat_msg = f"🕯️ [LUCE] {char_name} spegne la sorgente di luce."
            
        if getattr(self, "is_connected", False):
            self.send_chat_message(chat_msg)
            from common.protocol import make_update_stats_request
            try:
                self.network.send(make_update_stats_request(
                    char.hp_current, char.hp_max, char.initiative, getattr(char, "conditions", []),
                    light_radius=tot_r, light_color=color, name=char_name
                ))
            except Exception:
                pass
        else:
            self.log_to_chat(chat_msg, "Globale", sender="Sistema", color="#FFD700")
            if hasattr(self, "map_canvas"):
                self.map_canvas.redraw()

    def open_companion_panel(self):
        """Apre il pannello completo di gestione Famigli, Compagni Animali & Evocazioni (5e RAW)."""
        char = getattr(self, "active_character", None)
        if not char:
            self.show_toast("Seleziona o crea un personaggio prima di gestire i compagni.", title="Attenzione", toast_type="warning")
            return

        from common.companions_data import FAMILIAR_FORMS, BEAST_COMPANIONS, SUMMON_TEMPLATES

        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(f"🐾 Famiglio, Compagni & Evocazioni - {char.name}")
        win.minsize(460, 560)

        my_companions = [
            p for p in getattr(self, "players_data", {}).values() 
            if (p.get("master_name") == self.name or p.get("owner") == self.name) and p.get("name") != self.name
        ]

        notebook = ttk.Notebook(win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        tab_fam = ttk.Frame(notebook)
        notebook.add(tab_fam, text="🦉 Famiglio")

        tab_beast = ttk.Frame(notebook)
        notebook.add(tab_beast, text="🐺 Compagno Animale")

        tab_summon = ttk.Frame(notebook)
        notebook.add(tab_summon, text="⚡ Evocazioni")

        def build_companion_tab(parent_frame, comp_type, templates_dict):
            active = next((p for p in my_companions if p.get("companion_type") == comp_type), None)

            if active:
                c_name = active.get("name", "Compagno")
                fs = active.get("full_sheet", {}) or {}
                hp = active.get("hp", 1)
                max_hp = active.get("max_hp", 1)
                ac = fs.get("ac", 12)
                spd = fs.get("speed", 30)
                in_pocket = active.get("in_pocket_dimension", False)

                card = ttk.LabelFrame(parent_frame, text=f"🐾 {c_name} (Attivo)")
                card.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

                status_text = "🚪 Nella Tasca Dimensionale" if in_pocket else "🗺️ Sulla Mappa di Gioco"
                status_color = "#F59E0B" if in_pocket else "#10B981"
                ttk.Label(card, text=f"Stato: {status_text}", font=FONT_BOLD, foreground=status_color).pack(anchor="w", padx=10, pady=4)

                stats_txt = f"PV: {hp}/{max_hp} | CA: {ac} | Velocità: {spd} ft"
                ttk.Label(card, text=stats_txt, font=FONT_MAIN).pack(anchor="w", padx=10, pady=2)

                traits = fs.get("traits", [])
                if traits:
                    ttk.Label(card, text="Tratti e Capacità Speciali:", font=FONT_BOLD).pack(anchor="w", padx=10, pady=(6, 2))
                    for t in traits:
                        ttk.Label(card, text=f"• {t}", wraplength=380, foreground=TEXT_MUTED).pack(anchor="w", padx=15, pady=1)

                btn_frame = ttk.Frame(card)
                btn_frame.pack(fill=tk.X, padx=10, pady=10)

                if comp_type == "familiar":
                    if in_pocket:
                        def recall_fam():
                            if getattr(self, "is_connected", False):
                                self.network.send(make_dismiss_familiar_request(c_name, action="recall"))
                            win.destroy()
                        ttk.Button(btn_frame, text="✨ Richiama dalla Tasca Dimensionale", command=recall_fam, style="Accent.TButton").pack(fill=tk.X, pady=3)
                    else:
                        def dismiss_pocket():
                            if getattr(self, "is_connected", False):
                                self.network.send(make_dismiss_familiar_request(c_name, action="pocket"))
                            win.destroy()
                        ttk.Button(btn_frame, text="🚪 Congeda nella Tasca Dimensionale", command=dismiss_pocket).pack(fill=tk.X, pady=3)

                    def toggle_share_senses():
                        self.toggle_familiar_shared_senses(active)
                        win.destroy()
                    ttk.Button(btn_frame, text="👁️ Guarda attraverso i Sensi del Famiglio", command=toggle_share_senses).pack(fill=tk.X, pady=3)

                    def deliver_touch():
                        self.open_deliver_touch_spell_dialog(active)
                        win.destroy()
                    ttk.Button(btn_frame, text="⚡ Eroga Incantesimo a Contatto (Touch)", command=deliver_touch).pack(fill=tk.X, pady=3)

                def dismiss_permanent():
                    if messagebox.askyesno("Congedo Definitivo", f"Vuoi congedare definitivamente {c_name}? La forma spirituale svanirà."):
                        if getattr(self, "is_connected", False):
                            self.network.send(make_dismiss_familiar_request(c_name, action="dismiss"))
                        win.destroy()
                ttk.Button(btn_frame, text="💀 Congeda Definitivamente", command=dismiss_permanent, style="Danger.TButton").pack(fill=tk.X, pady=3)

            else:
                form_frame = ttk.Frame(parent_frame)
                form_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

                ttk.Label(form_frame, text="Seleziona la forma da evocare:", font=FONT_BOLD).pack(anchor="w", pady=(0, 4))

                combo_vals = list(templates_dict.keys())
                display_map = {k: f"{v['icon']} {v['name_it']} (CA {v['ac']}, {v['speed']} ft)" for k, v in templates_dict.items()}
                inv_display_map = {display_map[k]: k for k in combo_vals}

                sel_var = tk.StringVar(value=display_map[combo_vals[0]])
                combo = ttk.Combobox(form_frame, textvariable=sel_var, values=list(display_map.values()), state="readonly")
                combo.pack(fill=tk.X, pady=4)

                name_row = ttk.Frame(form_frame)
                name_row.pack(fill=tk.X, pady=6)
                ttk.Label(name_row, text="Nome Personalizzato:").pack(side=tk.LEFT)
                ent_name = ttk.Entry(name_row)
                ent_name.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))

                desc_box = scrolledtext.ScrolledText(form_frame, height=7, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=FONT_SMALL, wrap=tk.WORD)
                desc_box.pack(fill=tk.BOTH, expand=True, pady=6)

                def update_preview(*args):
                    key = inv_display_map.get(sel_var.get())
                    if not key or key not in templates_dict: return
                    tmpl = templates_dict[key]
                    desc_box.delete("1.0", tk.END)
                    desc_box.insert(tk.END, f"{tmpl.get('name_it')} ({tmpl.get('name_en')})\n")
                    desc_box.insert(tk.END, f"CA: {tmpl.get('ac')} | PV: {tmpl.get('hp')} | Velocità: {tmpl.get('speed')} ft\n")
                    desc_box.insert(tk.END, f"{tmpl.get('description_it', '')}\n\n")
                    desc_box.insert(tk.END, "Tratti:\n")
                    for tr in tmpl.get("traits", []):
                        desc_box.insert(tk.END, f"• {tr}\n")

                sel_var.trace_add("write", update_preview)
                update_preview()

                def do_summon():
                    key = inv_display_map.get(sel_var.get())
                    if not key: return
                    custom_n = ent_name.get().strip()
                    r_lvl = getattr(char, "level", 1)
                    r_pb = getattr(char, "proficiency_bonus", 2)
                    if getattr(self, "is_connected", False):
                        self.network.send(make_summon_companion_request(
                            companion_type=comp_type,
                            template_key=key,
                            custom_name=custom_n,
                            ranger_level=r_lvl,
                            ranger_pb=r_pb
                        ))
                    self.show_toast("Evocazione inviata al server!", title="Evocazione", toast_type="success")
                    win.destroy()

                type_btn_labels = {"familiar": "🐾 Evoca Famiglio (PHB p. 240)", "beast": "🐺 Evoca Compagno Animale (Ranger)", "summon": "⚡ Evoca Creatura"}
                ttk.Button(form_frame, text=type_btn_labels.get(comp_type, "Evoca"), command=do_summon, style="Primary.TButton").pack(fill=tk.X, pady=8)

        build_companion_tab(tab_fam, "familiar", FAMILIAR_FORMS)
        build_companion_tab(tab_beast, "beast", BEAST_COMPANIONS)
        build_companion_tab(tab_summon, "summon", SUMMON_TEMPLATES)

    def toggle_familiar_shared_senses(self, familiar_data):
        """Attiva o disattiva la condivisione dei sensi con il famiglio (PHB p. 240)."""
        f_name = familiar_data.get("name")
        f_vis = familiar_data.get("vision_radius", 6)
        
        self.familiar_shared_senses = f_name
        if hasattr(self, "map_canvas") and self.map_canvas:
            self.map_canvas.center_on_token(f_name)
        self.show_toast(
            f"👁️ Stai vedendo attraverso i sensi di {f_name} (Raggio: {f_vis} esagoni)!\nIl tuo corpo fisico è cieco e sordo.",
            title="Sensi del Famiglio",
            toast_type="gold"
        )
        self.send_chat_message(f"👁️ {self.name} sposta i propri sensi nel famiglio {f_name} entro 100 ft (PHB p. 240).")

    def open_deliver_touch_spell_dialog(self, familiar_data):
        """Dialogo per erogare un incantesimo a contatto tramite il famiglio (PHB p. 240)."""
        f_name = familiar_data.get("name")
        
        targets = [
            p["name"] for p in getattr(self, "players_data", {}).values()
            if p.get("name") and p["name"] != f_name and self._is_visible_target_entity(p["name"], p)
        ]
        if not targets:
            self.show_toast("Nessun bersaglio valido sulla mappa.", title="Attenzione", toast_type="warning")
            return
            
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(f"⚡ Eroga Incantesimo a Contatto tramite {f_name}")
        win.minsize(360, 260)
        
        ttk.Label(win, text=f"Lancia tramite {f_name} (Distanza max padrone: 30m):", font=FONT_BOLD).pack(pady=8)
        
        row1 = ttk.Frame(win)
        row1.pack(fill=tk.X, padx=15, pady=4)
        ttk.Label(row1, text="Incantesimo:").pack(side=tk.LEFT)
        spell_var = tk.StringVar(value="Stretta Folgorante (Shocking Grasp)")
        spell_combo = ttk.Combobox(row1, textvariable=spell_var, values=[
            "Stretta Folgorante (Shocking Grasp)", "Cura Ferite (Cure Wounds)", "Infliggi Ferite (Inflict Wounds)", "Invisibilità (Invisibility)"
        ])
        spell_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        row2 = ttk.Frame(win)
        row2.pack(fill=tk.X, padx=15, pady=4)
        ttk.Label(row2, text="Bersaglio:").pack(side=tk.LEFT)
        target_var = tk.StringVar(value=targets[0])
        target_combo = ttk.Combobox(row2, textvariable=target_var, values=targets, state="readonly")
        target_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        row3 = ttk.Frame(win)
        row3.pack(fill=tk.X, padx=15, pady=4)
        ttk.Label(row3, text="Formula/Danni:").pack(side=tk.LEFT)
        formula_ent = ttk.Entry(row3, width=10)
        formula_ent.insert(0, "1d8")
        formula_ent.pack(side=tk.LEFT, padx=5)
        
        act_var = tk.StringVar(value="damage")
        rb_dmg = ttk.Radiobutton(row3, text="Danno", variable=act_var, value="damage")
        rb_heal = ttk.Radiobutton(row3, text="Cura", variable=act_var, value="heal")
        rb_dmg.pack(side=tk.LEFT, padx=2)
        rb_heal.pack(side=tk.LEFT, padx=2)
        
        def execute_deliver():
            s_name = spell_var.get().strip()
            t_name = target_var.get().strip()
            f_val = formula_ent.get().strip() or "1d8"
            a_type = act_var.get()
            d_type = "Radioso" if a_type == "heal" else "Fulmine"
            
            if getattr(self, "is_connected", False):
                self.network.send(make_deliver_touch_spell_request(
                    familiar_name=f_name,
                    target_name=t_name,
                    spell_name=s_name,
                    action_type=a_type,
                    formula=f_val,
                    damage_type=d_type
                ))
            win.destroy()
            
        ttk.Button(win, text="⚡ Eroga Tramite Famiglio", command=execute_deliver, style="Primary.TButton").pack(pady=15)



    def toggle_action(self):
        self.action_spent = not self.action_spent
        self.update_action_economy_ui()

    def toggle_bonus(self):
        self.bonus_spent = not self.bonus_spent
        self.update_action_economy_ui()

    def toggle_reaction(self):
        self.reaction_spent = not self.reaction_spent
        self.update_action_economy_ui()

    def reset_turn_resources(self):
        self.action_spent = False
        self.bonus_spent = False
        self.reaction_spent = False
        self.movement_spent_ft = 0
        self._attacks_made_this_turn = 0
        self._action_surge_used_this_turn = False
        self.update_action_economy_ui()

    def _get_local_max_attacks(self) -> int:
        """Restituisce il numero di attacchi per Azione di Attacco (PHB Extra Attack)."""
        char = getattr(self, "active_character", None)
        if not char:
            return 1
        classes_dict = getattr(char, "classes", None)
        cls_levels = {}
        if isinstance(classes_dict, dict):
            for k, v in classes_dict.items():
                try:
                    cls_levels[str(k).strip().lower()] = int(v or 0)
                except (ValueError, TypeError):
                    pass
        base_cls = str(getattr(char, "char_class", "") or "").strip().lower()
        base_lvl = int(getattr(char, "level", 1) or 1)
        if base_cls and base_cls not in cls_levels:
            cls_levels[base_cls] = base_lvl

        def _cls_lvl(*keys):
            return max((lvl for nm, lvl in cls_levels.items() if any(k in nm for k in keys)), default=0)

        f_lvl = _cls_lvl("guerriero", "fighter")
        if f_lvl >= 20:
            return 4
        if f_lvl >= 11:
            return 3
        if f_lvl >= 5:
            return 2
        if any(_cls_lvl(*ks) >= 5 for ks in (("barbar", "barbarian"), ("paladin",), ("ranger",), ("monac", "monk"))):
            return 2
        sub_low = str(getattr(char, "subclass", "") or "").lower()
        if (_cls_lvl("bardo", "bard") >= 6 and any(k in sub_low for k in ("valore", "valor", "spade", "swords"))) or (
            _cls_lvl("mago", "wizard") >= 6 and any(k in sub_low for k in ("lama", "bladesing"))
        ):
            return 2
        feat_val = getattr(char, "features", "")
        feat_list = getattr(char, "features_list", []) or []
        feat_txt = (" ".join(str(x) for x in feat_val) if isinstance(feat_val, list) else str(feat_val or "")).lower()
        feat_txt += " " + " ".join(
            (str(f.get("name", "")) if isinstance(f, dict) else str(f)).lower() for f in feat_list
        )
        if any(k in feat_txt for k in ("attacco extra", "extra attack", "lama assetata", "thirsting blade")):
            return 2
        return 1

    def _save_economy_snapshot(self):
        """Salva uno snapshot dell'economia turno per eventuale rollback su ERROR_REPLY."""
        if not isinstance(getattr(self, "action_spent", False), bool):
            return
        cur_attacks = getattr(self, "_attacks_made_this_turn", 0)
        self._pending_economy_snapshot = {
            "action_spent": bool(getattr(self, "action_spent", False)),
            "bonus_spent": bool(getattr(self, "bonus_spent", False)),
            "reaction_spent": bool(getattr(self, "reaction_spent", False)),
            "attacks_made": cur_attacks if isinstance(cur_attacks, int) else 0,
        }

    def _rollback_economy_snapshot(self):
        """Ripristina lo snapshot pre-invio quando il server rifiuta un'azione."""
        snap = getattr(self, "_pending_economy_snapshot", None)
        if not isinstance(snap, dict):
            return False
        self.action_spent = bool(snap.get("action_spent", False))
        self.bonus_spent = bool(snap.get("bonus_spent", False))
        self.reaction_spent = bool(snap.get("reaction_spent", False))
        self._attacks_made_this_turn = int(snap.get("attacks_made", 0) or 0)
        self._pending_economy_snapshot = None
        if hasattr(self, "update_action_economy_ui"):
            self.update_action_economy_ui()
        return True

    def _mark_attack_action_economy(self, **params):
        """Aggiorna Azione / Azione Bonus / Reazione e contatore Attacco Extra dopo un invio di attacco."""
        ClientGUI._save_economy_snapshot(self)
        if params.get("is_reaction"):
            self.reaction_spent = True
        elif params.get("is_bonus_action"):
            self.bonus_spent = True
        elif not params.get("extra_action"):
            cur = getattr(self, "_attacks_made_this_turn", 0)
            cur = (cur if isinstance(cur, int) else 0) + 1
            self._attacks_made_this_turn = cur
            if cur >= ClientGUI._get_local_max_attacks(self):
                self.action_spent = True
        self.update_action_economy_ui()

    def on_sheet_cast_spell(
        self,
        spell_name: str,
        spell_lvl: int = 0,
        slot_level: int = 0,
        cast_mode: str = "slot",
        is_ritual: bool = False,
        concentration: bool = False,
        action_cost_type: str = "action",
        spell_data: dict = None,
        target_name: str = None,
        hit_bonus: int = None,
        request_id: str = None,
    ):
        """Sincronizza economia turno, scheda e motore incantesimi 5e sul server dal lancio su scheda."""
        cost_low = str(action_cost_type or "action").lower()
        if not is_ritual:
            ClientGUI._save_economy_snapshot(self)
            if cost_low == "bonus":
                self.bonus_spent = True
            elif cost_low == "reaction":
                self.reaction_spent = True
            else:
                self.action_spent = True
            self.update_action_economy_ui()

        if not getattr(self, "is_connected", False):
            return

        if getattr(self, "active_character", None):
            from common.protocol import make_update_full_sheet_request
            self.network.send(make_update_full_sheet_request(self.active_character.to_dict()))

        sp = spell_data if isinstance(spell_data, dict) else {}
        comp_txt = str(sp.get("components", "") or "").upper()
        has_verbal = True if not comp_txt else ("V" in comp_txt)
        eff_target = target_name or (getattr(self.map_canvas, "current_target_name", None) if hasattr(self, "map_canvas") else None)
        eff_cast_lvl = int(slot_level or spell_lvl or 0)
        import uuid
        from common.protocol import make_cast_special_spell_request
        extra_kwargs = {
            "is_ritual": bool(is_ritual),
            "already_consumed_slot": True,
            "concentration": bool(concentration),
            "school": str(sp.get("school", "") or ""),
            "duration": str(sp.get("duration", "") or ""),
            "damage_type": str(sp.get("damage_type", "Fuoco") or "Fuoco"),
            "request_id": str(request_id or uuid.uuid4().hex[:12]),
        }
        if hit_bonus is not None:
            extra_kwargs["hit_bonus"] = int(hit_bonus)
        if cast_mode and cast_mode not in ("slot", "Nessuna"):
            extra_kwargs["metamagic"] = str(cast_mode)
        self.network.send(
            make_cast_special_spell_request(
                spell_name=str(spell_name or "Incantesimo"),
                cast_level=max(1, eff_cast_lvl) if int(spell_lvl or 0) > 0 else 1,
                target_name=eff_target,
                casting_time=cost_low,
                has_verbal=has_verbal,
                base_level=int(spell_lvl or 0),
                **extra_kwargs,
            )
        )

    def _has_cunning_action(self) -> bool:
        """Verifica se il personaggio attivo possiede Azione Scaltra (Ladro Lv 2+), che consente Scatto/Disimpegno come Azione Bonus."""
        char = getattr(self, "active_character", None)
        if not char:
            return False
        cls_name = str(getattr(char, "char_class", "") or "").strip().lower()
        lvl = int(getattr(char, "level", 1) or 1)
        if cls_name in ("ladro", "rogue") and lvl >= 2:
            return True
        features_val = getattr(char, "features", "")
        if isinstance(features_val, list):
            features_text = " ".join(str(f) for f in features_val).lower()
        else:
            features_text = str(features_val or "").lower()
        if "azione scaltra" in features_text or "cunning action" in features_text:
            return True
        feat_list = getattr(char, "features_list", [])
        if isinstance(feat_list, list):
            for f in feat_list:
                name_f = str(f.get("name", "")).lower() if isinstance(f, dict) else str(f).lower()
                if "azione scaltra" in name_f or "cunning action" in name_f:
                    return True
        return False

    def update_action_economy_ui(self):
        if not hasattr(self, 'btn_act_tracker'):
            return

        in_combat = bool(getattr(self, "combat_active", False))
        my_turn = bool(in_combat and getattr(self, "_is_my_turn", False))
        connected = bool(getattr(self, "is_connected", False))

        # 1. Intestazione e bordo contestuale (Esplorazione vs Tuo Turno vs Turno Altrui)
        if hasattr(self, 'lbl_econ_hdr') and hasattr(self, 'economy_frame'):
            if not in_combat:
                self.lbl_econ_hdr.config(
                    text=_t("turn_economy_exploration", default="⚡ Economia Turno • 🧭 Esplorazione"),
                    fg=TEXT_MUTED
                )
                self.economy_frame.config(highlightbackground=BORDER_COLOR, highlightthickness=1)
            elif my_turn:
                self.lbl_econ_hdr.config(
                    text=_t("turn_economy_my_turn", default="⚡ Economia Turno • 🟢 TUO TURNO"),
                    fg=ACCENT_GREEN
                )
                self.economy_frame.config(highlightbackground=ACCENT_GOLD, highlightthickness=2)
            else:
                self.lbl_econ_hdr.config(
                    text=_t("turn_economy_other_turn", default="⚡ Economia Turno • ⏳ Turno Altrui"),
                    fg="#F59E0B"
                )
                self.economy_frame.config(highlightbackground=BORDER_COLOR, highlightthickness=1)

        # 2. Pillole Azione / Bonus / Reazione
        act_state = tk.NORMAL if (connected and in_combat and my_turn) else tk.DISABLED
        bonus_state = tk.NORMAL if (connected and in_combat and my_turn) else tk.DISABLED
        react_state = tk.NORMAL if (connected and in_combat) else tk.DISABLED

        if not in_combat:
            self.btn_act_tracker.config(text=f"{_t('btn_act')} (-)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, state=act_state)
            self.btn_bonus_tracker.config(text=f"{_t('btn_bonus')} (-)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, state=bonus_state)
            self.btn_react_tracker.config(text=f"{_t('btn_react')} (-)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, state=react_state)
        else:
            if self.action_spent:
                self.btn_act_tracker.config(text=f"{_t('btn_act')} (❌)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, state=act_state)
            else:
                self.btn_act_tracker.config(text=f"{_t('btn_act')} (✔)", bg=ACCENT_GREEN if my_turn else "#1E3E2B", fg="white", state=act_state)

            if self.bonus_spent:
                self.btn_bonus_tracker.config(text=f"{_t('btn_bonus')} (❌)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, state=bonus_state)
            else:
                self.btn_bonus_tracker.config(text=f"{_t('btn_bonus')} (✔)", bg="#2563EB" if my_turn else "#1E2E4E", fg="white", state=bonus_state)

            if self.reaction_spent:
                self.btn_react_tracker.config(text=f"{_t('btn_react')} (❌)", bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, state=react_state)
            else:
                self.btn_react_tracker.config(text=f"{_t('btn_react')} (✔)", bg="#D97706", fg="white", state=react_state)

        # 3. Velocità Base e Tracker Movimento (con calcolo effettivo Ingombro 5e)
        base_speed = 30
        char_unit = None
        if self.active_character:
            base_speed = getattr(self.active_character, 'get_effective_speed', lambda: getattr(self.active_character, 'speed', 30))() or 0
            char_unit = getattr(self.active_character, 'speed_unit', None)
        
        base_hexes = speed_to_hexes(base_speed, char_unit)
        pref_unit = get_distance_unit()

        if not in_combat:
            base_spd_str = format_distance_hexes(base_hexes, pref_unit)
            enc = getattr(self.active_character, 'get_encumbrance_status', lambda: {})() if self.active_character else {}
            enc_tag = ""
            if enc.get("tier") == "encumbered":
                enc_tag = " [🟡 Ingombrato]"
            elif enc.get("tier") == "heavily_encumbered":
                enc_tag = " [🔴 Grav. Ingombrato]"
            elif enc.get("tier") == "overloaded":
                enc_tag = " [⛔ Sovraccarico: 0]"
            if enc.get("backpack_dropped"):
                enc_tag += " (🎒 A Terra)"
                
            mov_text = _t(
                "lbl_movement_exploration",
                base=base_spd_str,
                default=f"🧭 Esplorazione: Movimento libero (Base: {base_spd_str})"
            ) + enc_tag
            if hasattr(self, 'lbl_movement_tracker'):
                self.lbl_movement_tracker.config(text=mov_text, fg=TEXT_MUTED)
        else:
            is_dashed = False
            if self.name in getattr(self, "players_data", {}):
                conds = self.players_data[self.name].get("conditions", [])
                is_dashed = "Scatto" in conds or "Dash" in conds
            elif self.active_character and hasattr(self.active_character, "conditions"):
                is_dashed = "Scatto" in getattr(self.active_character, "conditions", []) or "Dash" in getattr(self.active_character, "conditions", [])
            
            eff_hexes = base_hexes * 2 if is_dashed else base_hexes
            spent_hexes = self.movement_spent_ft // 5
            rem_hexes = max(0, eff_hexes - spent_hexes)

            if pref_unit == "m":
                def _fmt_m(h):
                    v = round(h * 1.5, 1)
                    return int(v) if v == int(v) else v
                used_val, total_val, rem_val = _fmt_m(spent_hexes), _fmt_m(eff_hexes), _fmt_m(rem_hexes)
                mov_text = _t("lbl_movement", used=used_val, total=total_val, rem=rem_val).replace(" ft", " m")
            else:
                used_val, total_val, rem_val = spent_hexes * 5, eff_hexes * 5, rem_hexes * 5
                mov_text = _t("lbl_movement", used=used_val, total=total_val, rem=rem_val)

            status_tag = f" [🏃 {_t('action_dash')}]" if is_dashed else ""
            if self.active_character:
                enc = getattr(self.active_character, 'get_encumbrance_status', lambda: {})()
                if enc.get("tier") == "encumbered":
                    status_tag += " [🟡 -10ft]"
                elif enc.get("tier") == "heavily_encumbered":
                    status_tag += " [🔴 -20ft]"
                elif enc.get("tier") == "overloaded":
                    status_tag += " [⛔ Sovraccarico: 0]"
                if enc.get("backpack_dropped"):
                    status_tag += " (🎒 A Terra)"
                    
            if hasattr(self, 'lbl_movement_tracker'):
                self.lbl_movement_tracker.config(text=mov_text + status_tag, fg=TEXT_COLOR if my_turn else TEXT_MUTED)

        # 4. Abilitazione contestuale dei pulsanti tattici e privilegi di classe
        can_std = connected and in_combat and my_turn and (not self.action_spent)
        can_cunning = connected and in_combat and my_turn and self._has_cunning_action() and (not self.action_spent or not self.bonus_spent)
        can_bonus = connected and in_combat and my_turn and (not self.bonus_spent)

        def _cfg_tactical_btn(btn_attr, enabled, tooltip_text=None):
            btn = getattr(self, btn_attr, None)
            if not btn:
                return
            if enabled:
                btn.config(state=tk.NORMAL, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR)
            else:
                btn.config(state=tk.DISABLED, bg="#25282C", fg="#666666")
            if tooltip_text is not None and hasattr(btn, "_tooltip") and btn._tooltip:
                btn._tooltip.set_text(tooltip_text)

        def _turn_reason(base_tip: str, *, need_combat=True, need_turn=True, spent=False, bonus_only=False) -> str:
            if not connected:
                return f"{base_tip}\n⚠ Non connesso al server."
            if need_combat and not in_combat:
                return f"{base_tip}\n⚠ Disponibile solo in combattimento."
            if need_combat and in_combat and need_turn and not my_turn:
                return f"{base_tip}\n⚠ Non è il tuo turno."
            if spent:
                slot_lbl = "Azione Bonus già spesa in questo turno." if bonus_only else "Azione già spesa in questo turno."
                return f"{base_tip}\n⚠ {slot_lbl}"
            return base_tip

        dash_spent = self.action_spent and not (self._has_cunning_action() and not self.bonus_spent)
        _cfg_tactical_btn(
            "btn_dash", can_std or can_cunning,
            _turn_reason(_t("tooltip_dash"), spent=dash_spent)
        )
        _cfg_tactical_btn(
            "btn_disengage", can_std or can_cunning,
            _turn_reason(_t("tooltip_disengage"), spent=dash_spent)
        )
        _cfg_tactical_btn(
            "btn_dodge", can_std,
            _turn_reason(_t("tooltip_dodge"), spent=self.action_spent)
        )
        _cfg_tactical_btn(
            "btn_help", can_std,
            _turn_reason(_t("tooltip_help"), spent=self.action_spent)
        )
        _cfg_tactical_btn(
            "btn_grapple", can_std,
            _turn_reason("Tenta di afferrare il bersaglio (Atletica contrapposta) [PHB p. 195]", spent=self.action_spent)
        )
        _cfg_tactical_btn(
            "btn_shove", can_std,
            _turn_reason("Spingi il bersaglio Prono o indietro di 5 ft [PHB p. 195]", spent=self.action_spent)
        )
        _cfg_tactical_btn(
            "btn_ammo", connected,
            _turn_reason("Recupera il 50% delle munizioni impiegate in combattimento (PHB p. 146)", need_combat=False, need_turn=False)
        )
        has_readied = False
        if self.name in getattr(self, "players_data", {}):
            has_readied = "Azione Preparata" in self.players_data[self.name].get("conditions", [])
        elif self.active_character and hasattr(self.active_character, "conditions"):
            has_readied = "Azione Preparata" in getattr(self.active_character, "conditions", [])
        ready_enabled = can_std or (connected and in_combat and has_readied and not self.reaction_spent)
        if has_readied:
            ready_tip = _turn_reason(
                "Innesca l'azione preparata usando la tua Reazione (PHB p. 193)",
                need_turn=False,
                spent=bool(self.reaction_spent),
            )
        else:
            ready_tip = _turn_reason("Prepara un'Azione (Ready Action - PHB p. 193)", spent=self.action_spent)
        _cfg_tactical_btn("btn_ready", ready_enabled, ready_tip)
        if hasattr(self, "btn_ready") and self.btn_ready:
            if has_readied:
                self.btn_ready.config(text=_t("btn_ready_trigger", default="⚡ Innesca"), fg=ACCENT_GOLD if not self.reaction_spent else "#666666")
            else:
                self.btn_ready.config(text=_t("btn_ready", default="⏱️ Prepara"))

        from common.i18n import is_condition_active
        p_conds = []
        if self.name in getattr(self, "players_data", {}):
            p_conds = self.players_data[self.name].get("conditions", [])
        elif self.active_character and hasattr(self.active_character, "conditions"):
            p_conds = getattr(self.active_character, "conditions", [])
        is_prone = is_condition_active(p_conds, "Prono")
        stand_enabled = connected and is_prone and (not in_combat or my_turn)
        stand_base = "Alzati dalla condizione Prono consumando metà velocità di movimento (PHB p. 190)"
        stand_tip = stand_base if not connected else (f"{stand_base}\n⚠ Richiede Prono attivo." if not is_prone else _turn_reason(stand_base, need_combat=False, need_turn=in_combat))
        _cfg_tactical_btn("btn_stand_up", stand_enabled, stand_tip)
        if hasattr(self, "btn_stand_up") and self.btn_stand_up and stand_enabled:
            self.btn_stand_up.config(fg=ACCENT_GOLD)
        _cfg_tactical_btn("btn_shop", connected, _turn_reason("Sfoglia ed acquista equipaggiamento dai negozi aperti dal DM", need_combat=False, need_turn=False))
        downtime_tip = "Avvia attività di Tempo Libero tra un'avventura e l'altra (PHB / XGtE)"
        if not connected:
            downtime_tip += "\n⚠ Non connesso al server."
        elif in_combat:
            downtime_tip += "\n⚠ Disponibile solo fuori dal combattimento."
        _cfg_tactical_btn("btn_downtime", connected and not in_combat, downtime_tip)
        _cfg_tactical_btn("btn_special_powers", connected, _turn_reason("Pannello rapido per Privilegi di Classe, Tratti Razziali, Regole Opzionali DMG e Manovre", need_combat=False, need_turn=False))

        counts = self._get_class_feature_counts()
        has_sw = counts["sw_cur"] > 0
        used_as_turn = bool(getattr(self, "_action_surge_used_this_turn", False))
        has_as = (counts["as_cur"] > 0) and (not used_as_turn)
        has_rage = counts["rage_cur"] > 0

        # Secondo Fiato può essere usato anche fuori dal combattimento per curarsi, ma in combattimento richiede l'Azione Bonus
        self._update_contextual_class_features(counts=counts)
        _cfg_tactical_btn("btn_second_wind", connected and has_sw and (not in_combat or can_bonus))
        _cfg_tactical_btn("btn_action_surge", connected and in_combat and my_turn and has_as)
        _cfg_tactical_btn("btn_rage", connected and in_combat and can_bonus and has_rage)

    def _get_class_feature_counts(self):
        char = getattr(self, "active_character", None)
        res = getattr(char, "class_resources", None) if char else None
        if not isinstance(res, dict):
            res = {}
        try:
            from common.dnd5e_tables import entity_get_class_level
            f_lvl = entity_get_class_level(char, "guerriero", "fighter") if char else 0
            b_lvl = entity_get_class_level(char, "barbaro", "barbarian") if char else 0
        except Exception:
            f_lvl = 0
            b_lvl = 0

        sw_max = 1 if f_lvl >= 1 else 0
        sw_cur = 1 if res.get("second_wind", True) else 0
        if sw_max > 0:
            sw_cur = min(sw_max, sw_cur)

        as_max = int(res.get("action_surge_max", 0) or (2 if f_lvl >= 17 else (1 if f_lvl >= 2 else 0)))
        if f_lvl >= 17 and as_max < 2:
            as_max = 2
        if "action_surge_current" in res and res["action_surge_current"] is not None:
            as_cur = max(0, min(as_max if as_max > 0 else int(res["action_surge_current"]), int(res["action_surge_current"])))
        else:
            as_cur = as_max if res.get("action_surge", True) else 0

        rage_max = int(res.get("rage_max", 0) or 0)
        if rage_max <= 0 and b_lvl >= 1:
            if b_lvl >= 20:
                rage_max = 99
            elif b_lvl >= 17:
                rage_max = 6
            elif b_lvl >= 12:
                rage_max = 5
            elif b_lvl >= 6:
                rage_max = 4
            elif b_lvl >= 3:
                rage_max = 3
            else:
                rage_max = 2
        rage_cur = int(res.get("rage_current", rage_max if rage_max > 0 else 0) or 0)
        if rage_max > 0:
            rage_cur = max(0, min(rage_max, rage_cur))
        else:
            rage_cur = 0
        return {
            "f_lvl": f_lvl,
            "b_lvl": b_lvl,
            "sw_cur": sw_cur,
            "sw_max": sw_max,
            "as_cur": as_cur,
            "as_max": as_max,
            "rage_cur": rage_cur,
            "rage_max": rage_max,
        }

    def _get_feature_tooltip(self, feature_key: str) -> str:
        base = _t(f"tooltip_{feature_key}")
        char = getattr(self, "active_character", None)
        if not char:
            return base
        counts = self._get_class_feature_counts()
        in_combat = bool(getattr(self, "combat_active", False))
        connected = bool(getattr(self, "is_connected", False))
        my_turn = bool(not in_combat or not connected or getattr(self, "_is_my_turn", True))
        can_bonus = not bool(getattr(self, "bonus_spent", False))

        reasons = []
        if not connected:
            reasons.append("Disconnesso")
        elif in_combat and not my_turn:
            reasons.append("Turno avversario")

        if feature_key == "second_wind":
            cur, mx = counts["sw_cur"], max(1, counts["sw_max"])
            status = f"Utilizzi rimasti: {cur}/{mx} (Riposo Breve o Lungo)"
            if cur <= 0:
                reasons.append("Esaurito — effettua un Riposo Breve o Lungo")
            elif in_combat and not can_bonus:
                reasons.append("Azione Bonus già spesa in questo turno")
        elif feature_key == "action_surge":
            cur, mx = counts["as_cur"], max(1, counts["as_max"])
            status = f"Utilizzi rimasti: {cur}/{mx} (Riposo Breve o Lungo • Max 1/turno)"
            if not in_combat:
                reasons.append("Utilizzabile solo in combattimento")
            elif getattr(self, "_action_surge_used_this_turn", False):
                reasons.append("Già usata in questo turno (PHB p. 72)")
            elif cur <= 0:
                reasons.append("Esaurito — effettua un Riposo Breve o Lungo")
        elif feature_key == "rage":
            cur, mx = counts["rage_cur"], max(2, counts["rage_max"])
            disp = "∞" if mx >= 99 else f"{cur}/{mx}"
            status = f"Utilizzi rimasti: {disp} (Riposo Lungo)"
            if not in_combat:
                reasons.append("Utilizzabile solo in combattimento")
            elif cur <= 0:
                reasons.append("Esaurito — effettua un Riposo Lungo")
            elif not can_bonus:
                reasons.append("Azione Bonus già spesa in questo turno")
        else:
            return base

        lines = [base, status]
        if reasons:
            lines.append("⚠ " + " • ".join(reasons))
        return "\n".join(lines)

    def _update_contextual_class_features(self, counts=None):
        """Mostra il riquadro privilegi di classe solo se pertinenti alla classe dell'eroe attivo."""
        if not hasattr(self, "class_features_frame") or not self.class_features_frame:
            return
        char = getattr(self, "active_character", None)
        classes_dict = getattr(char, "classes", None) if char else None
        cls_tokens = [str(getattr(char, "char_class", "") or "")] if char else []
        if isinstance(classes_dict, dict):
            cls_tokens.extend(str(k) for k, v in classes_dict.items() if int(v or 0) > 0)
        cls_text = " ".join(cls_tokens).lower()

        is_fighter = ("guerriero" in cls_text) or ("fighter" in cls_text)
        is_barbarian = ("barbaro" in cls_text) or ("barbarian" in cls_text)
        fighter_lvl = 0
        if isinstance(classes_dict, dict):
            for k, v in classes_dict.items():
                k_low = str(k).lower()
                if "guerriero" in k_low or "fighter" in k_low:
                    try:
                        fighter_lvl = max(fighter_lvl, int(v or 0))
                    except (ValueError, TypeError):
                        pass
        if is_fighter and fighter_lvl == 0:
            try:
                fighter_lvl = int(getattr(char, "level", 1) or 1)
            except (ValueError, TypeError):
                fighter_lvl = 1

        if counts is None:
            counts = self._get_class_feature_counts()
        if getattr(self, "btn_second_wind", None):
            sw_mx = max(1, counts["sw_max"])
            sw_cur = min(sw_mx, counts["sw_cur"])
            self.btn_second_wind.config(text=f"{_t('btn_second_wind')} ({sw_cur}/{sw_mx})")
        if getattr(self, "btn_action_surge", None):
            as_mx = max(2 if fighter_lvl >= 17 else 1, counts["as_max"])
            as_cur = min(as_mx, counts["as_cur"]) if counts["as_max"] > 0 or fighter_lvl >= 2 else (as_mx if getattr(getattr(char, "class_resources", None) or {}, "get", lambda *a: True)("action_surge", True) else 0)
            self.btn_action_surge.config(text=f"{_t('btn_action_surge')} ({as_cur}/{as_mx})")
        if getattr(self, "btn_rage", None):
            r_mx = max(2, counts["rage_max"])
            r_lbl = "∞" if r_mx >= 99 else f"{counts['rage_cur']}/{r_mx}"
            self.btn_rage.config(text=f"{_t('btn_rage')} ({r_lbl})")

        for attr in ("btn_second_wind", "btn_action_surge", "btn_rage"):
            w = getattr(self, attr, None)
            if w:
                w.pack_forget()

        if not (is_fighter or is_barbarian):
            self.class_features_frame.pack_forget()
            return

        visible_btns = []
        if is_fighter:
            visible_btns.append("btn_second_wind")
            if fighter_lvl >= 2:
                visible_btns.append("btn_action_surge")
        if is_barbarian:
            visible_btns.append("btn_rage")

        for idx, attr in enumerate(visible_btns):
            w = getattr(self, attr, None)
            if w:
                left_p = 0 if idx == 0 else 2
                right_p = 0 if idx == len(visible_btns) - 1 else 2
                w.pack(side=tk.LEFT, padx=(left_p, right_p), fill=tk.X, expand=True)

        if hasattr(self, "combat_btn") and self.combat_btn:
            self.class_features_frame.pack(fill=tk.X, pady=(2, 4), before=self.combat_btn)
        else:
            self.class_features_frame.pack(fill=tk.X, pady=(2, 4))

    def prompt_death_save(self):
        char = self.active_character
        if not char: return
        self.show_toast(
            f"{char.name} è a 0 HP! È il tuo turno: esegui un Tiro Salvezza contro la Morte con /tsmorte o dalla scheda.",
            title="💀 TIRO SALVEZZA MORTE", duration=5000, toast_type="danger"
        )

    def roll_death_save(self):
        char = self.active_character
        if not char: return None
        if getattr(self, "is_connected", False) and getattr(self, "network", None):
            from common.protocol import make_death_save_request
            self.network.send(make_death_save_request(actor_name=char.name))
            return None

        if not hasattr(char, "death_saves") or not isinstance(char.death_saves, dict):
            char.death_saves = {"successes": 0, "failures": 0}
            
        import random
        from common.dnd5e_tables import entity_has_keyword
        from common.item_modifiers import compute_death_save_flat_bonus
        roll = random.randint(1, 20)
        lucky_note = ""
        c_race = str(getattr(char, "race", "") or "").lower()
        if roll == 1 and ("halfling" in c_race or entity_has_keyword(char, "fortunato", "lucky")):
            roll = random.randint(1, 20)
            lucky_note = f" [🍀 Fortunato: 1 -> {roll}]"
        flat_bonus, bonus_notes = compute_death_save_flat_bonus(char)
        total_roll = roll + flat_bonus
        bonus_str = f" + {flat_bonus} ({', '.join(bonus_notes)}) = {total_roll}" if flat_bonus else ""

        succ = char.death_saves.get("successes", 0)
        fail = char.death_saves.get("failures", 0)
        conds = getattr(char, "conditions", [])
        
        flavor = ""
        if roll == 1:
            fail += 2
            flavor = "💥 FALLIMENTO CRITICO (2 fallimenti)!"
        elif roll == 20:
            char.hp_current = 1
            succ = 0
            fail = 0
            for _uc in ("Incosciente", "Unconscious", "Morente", "Dying", "Stabilizzato", "Stable"):
                if _uc in conds:
                    conds.remove(_uc)
            flavor = "🌟 CRITICO NATURALE (20)! Ti risvegli con 1 HP!"
        elif total_roll <= 9:
            fail += 1
            flavor = "❌ Fallimento."
        else:
            succ += 1
            flavor = "✅ Successo."
            
        if roll != 20:
            succ = min(3, succ)
            fail = min(3, fail)
            if fail >= 3:
                if "Morto" not in conds:
                    conds.append("Morto")
                flavor += " 💀 Sei MORTO!"
            elif succ >= 3:
                if "Stabilizzato" not in conds:
                    conds.append("Stabilizzato")
                flavor += " 🩹 Ti sei STABILIZZATO!"
                
        char.conditions = conds
        char.death_saves["successes"] = succ
        char.death_saves["failures"] = fail
        self.character_manager.save_characters()
        
        from common.protocol import make_update_stats_request
        self.network.send(make_update_stats_request(
            char.hp_current, char.hp_max, char.initiative, char.conditions
        ))
        
        ds_msg = f"🎲 [TS MORTE] {char.name} tira 1d20: {roll}{lucky_note}{bonus_str}. {flavor} (Successi: {succ}/3 | Fallimenti: {fail}/3)"
        self.send_chat_message(ds_msg)
        self.show_toast(f"Tiro Morte: {total_roll}\n{flavor}", title="Tiro Salvezza Morte", toast_type="danger" if fail > succ else "success")
        self.update_hero_summary_card()
        return total_roll

    def perform_dash(self):
        if not self.is_connected:
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Puoi usare Scatto solo durante il combattimento! In esplorazione il movimento è libero.", title="🧭 Modalità Esplorazione", toast_type="warning")
            return
        used_bonus = False
        ClientGUI._save_economy_snapshot(self)
        if not self.action_spent:
            self.action_spent = True
        elif self._has_cunning_action() and not self.bonus_spent:
            self.bonus_spent = True
            used_bonus = True
        else:
            self.show_toast("Hai già speso la tua Azione in questo turno!", title="⚠️ Azione Esaurita", toast_type="warning")
            return
        if used_bonus:
            from common.protocol import make_cunning_action_request
            self.network.send(make_cunning_action_request("dash"))
        else:
            self.network.send(make_dash_request())
        self.update_action_economy_ui()
        slot_note = " (Azione Scaltra: Azione Bonus spesa)" if used_bonus else ""
        self.show_toast(f"Azione di Scatto inviata! Velocità raddoppiata per questo turno{slot_note}.", title="🏃 Scatto", toast_type="info")

    def perform_disengage(self):
        if not self.is_connected:
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Puoi usare Disimpegno solo durante il combattimento!", title="🧭 Modalità Esplorazione", toast_type="warning")
            return
        used_bonus = False
        ClientGUI._save_economy_snapshot(self)
        if not self.action_spent:
            self.action_spent = True
        elif self._has_cunning_action() and not self.bonus_spent:
            self.bonus_spent = True
            used_bonus = True
        else:
            self.show_toast("Hai già speso la tua Azione in questo turno!", title="⚠️ Azione Esaurita", toast_type="warning")
            return
        if used_bonus:
            from common.protocol import make_cunning_action_request
            self.network.send(make_cunning_action_request("disengage"))
        else:
            self.network.send(make_disengage_request())
        self.update_action_economy_ui()
        slot_note = " (Azione Scaltra: Azione Bonus spesa)" if used_bonus else ""
        self.show_toast(f"Azione di Disimpegno inviata! Non provochi attacchi d'opportunità per questo turno{slot_note}.", title="💨 Disimpegno", toast_type="info")

    def perform_dodge(self):
        if not self.is_connected:
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Puoi usare Schivata solo durante il combattimento!", title="🧭 Modalità Esplorazione", toast_type="warning")
            return
        if self.action_spent:
            self.show_toast("Hai già speso la tua Azione Standard in questo turno!", title="⚠️ Azione Esaurita", toast_type="warning")
            return
        ClientGUI._save_economy_snapshot(self)
        self.network.send(make_dodge_request())
        self.action_spent = True
        self.update_action_economy_ui()
        self.show_toast("Azione di Schivata attivata! Gli attacchi contro di te avranno svantaggio e hai vantaggio ai TS su Destrezza.", title="🛡️ Schivata", toast_type="info")

    def perform_stand_up(self):
        if not getattr(self, "is_connected", False):
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return
        self.network.send(make_stand_up_request())
        self.show_toast("Richiesta di Alzarsi da Prono inviata (PHB p. 190).", title="⬆️ Stand Up", toast_type="info")

    def open_downtime_dialog(self):
        """Apre il pannello completo Attività di Downtime (PHB p. 187 / XGtE p. 123-134)."""
        if not getattr(self, "is_connected", False):
            messagebox.showinfo("Offline", "Connettiti al server per svolgere attività di Tempo Libero.")
            return
        win = tk.Toplevel(self.master)
        win.title("🛠️ Attività di Downtime & Stile di Vita (PHB / XGtE)")
        win.geometry("460x390")
        win.transient(self.master)
        apply_modern_window_style(win)

        frm = ttk.Frame(win, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        activities = [
            ("Lavoro / Professione (work)", "work"),
            ("Artigianato / Forgiatura (crafting)", "crafting"),
            ("Addestramento Linguaggi/Strumenti (training)", "training"),
            ("Ricerca Informazioni (research)", "research"),
            ("Convalescenza / Riposo Medico (recuperating)", "recuperating"),
            ("Baldoria e Contatti (carousing)", "carousing"),
            ("Gioco d'Azzardo (gambling)", "gambling"),
            ("Crimine / Furto (crime)", "crime"),
            ("Solo Mantenimento Stile di Vita (lifestyle)", "lifestyle"),
            ("XGtE: Forgia Oggetto Magico (crafting_magic)", "crafting_magic"),
            ("XGtE: Compra Oggetto Magico (buy_magic_item)", "buy_magic_item"),
            ("XGtE: Vendi Oggetto Magico (sell_magic_item)", "sell_magic_item"),
            ("XGtE: Combattimento nell'Arena (pit_fighting)", "pit_fighting"),
            ("XGtE: Servizio Religioso (religious_service)", "religious_service"),
        ]
        lifestyles = [
            ("Miserabile - 0 mo/g (wretched)", "wretched"),
            ("Squallido - 1 ma/g (squalid)", "squalid"),
            ("Povero - 2 ma/g (poor)", "poor"),
            ("Modesto - 1 mo/g (modest)", "modest"),
            ("Confortevole - 2 mo/g (comfortable)", "comfortable"),
            ("Agiato - 4 mo/g (wealthy)", "wealthy"),
            ("Aristocratico - 10 mo/g (aristocratic)", "aristocratic"),
        ]

        act_var = tk.StringVar(value=activities[0][0])
        ls_var = tk.StringVar(value=lifestyles[3][0])
        days_var = tk.IntVar(value=7)
        detail_var = tk.StringVar(value="Pozione di Guarigione")
        gp_var = tk.DoubleVar(value=50.0)
        rarity_var = tk.StringVar(value="non comune")

        ttk.Label(frm, text="Attività di Tempo Libero:").pack(anchor="w")
        ttk.Combobox(frm, textvariable=act_var, values=[a[0] for a in activities], state="readonly", width=44).pack(fill=tk.X, pady=(2, 8))

        row1 = ttk.Frame(frm)
        row1.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(row1, text="Giorni:").pack(side=tk.LEFT)
        ttk.Spinbox(row1, from_=1, to=365, textvariable=days_var, width=6).pack(side=tk.LEFT, padx=(6, 14))
        ttk.Label(row1, text="Stile di Vita:").pack(side=tk.LEFT)
        ttk.Combobox(row1, textvariable=ls_var, values=[l[0] for l in lifestyles], state="readonly", width=26).pack(side=tk.LEFT, padx=4)

        ttk.Label(frm, text="Oggetto / Argomento Ricerca / Competenza:").pack(anchor="w")
        ttk.Entry(frm, textvariable=detail_var).pack(fill=tk.X, pady=(2, 8))

        row2 = ttk.Frame(frm)
        row2.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(row2, text="Valore / Posta (mo):").pack(side=tk.LEFT)
        ttk.Entry(row2, textvariable=gp_var, width=10).pack(side=tk.LEFT, padx=(6, 14))
        ttk.Label(row2, text="Rarità (XGtE):").pack(side=tk.LEFT)
        ttk.Combobox(row2, textvariable=rarity_var, values=["comune", "non comune", "raro", "molto raro", "leggendario"], state="readonly", width=13).pack(side=tk.LEFT, padx=4)

        def _submit():
            act_map = dict(activities)
            ls_map = dict(lifestyles)
            act_key = act_map.get(act_var.get(), "work")
            ls_key = ls_map.get(ls_var.get(), "modest")
            try:
                days_i = max(1, int(days_var.get()))
            except Exception:
                days_i = 7
            try:
                val_f = max(0.0, float(gp_var.get()))
            except Exception:
                val_f = 25.0
            txt = detail_var.get().strip() or "Attività"
            self.network.send(make_downtime_request(
                act_key,
                days=days_i,
                lifestyle=ls_key,
                item_name=txt,
                target_proficiency=txt,
                topic=txt,
                item_value_gp=val_f,
                stake_gp=val_f,
                rarity=rarity_var.get(),
            ))
            win.destroy()

        btn_f = ttk.Frame(frm)
        btn_f.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(btn_f, text="Esegui Downtime", style="Accent.TButton", command=_submit).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_f, text="Chiudi", command=win.destroy).pack(side=tk.RIGHT)

    def open_speed_factor_dialog(self):
        """Dichiarazione pre-round per Iniziativa a Fattore Velocità (DMG p. 270)."""
        if not getattr(self, "is_connected", False):
            messagebox.showinfo("Offline", "Connettiti al server per dichiarare l'azione.")
            return
        win = tk.Toplevel(self.master)
        win.title("⚡ Dichiarazione Fattore Velocità (DMG p. 270)")
        win.geometry("410x240")
        win.transient(self.master)
        apply_modern_window_style(win)

        frm = ttk.Frame(win, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)
        choices = [
            ("Arma Leggera / Accurata (+2)", "light"),
            ("Arma da Mischia Media / Altra Azione (+0)", "melee"),
            ("Arma Pesante / Due Mani (-2)", "heavy"),
            ("Arma a Distanza (-2)", "ranged"),
            ("Arma con Proprietà Ricarica (-5)", "loading"),
            ("Trucchetto (+0)", "cantrip"),
            ("Incantesimo con Slot (-Livello)", "spell"),
        ]
        choice_var = tk.StringVar(value=choices[1][0])
        sp_lvl_var = tk.IntVar(value=1)

        ttk.Label(frm, text="Azione dichiarata per questo round:").pack(anchor="w")
        ttk.Combobox(frm, textvariable=choice_var, values=[c[0] for c in choices], state="readonly", width=40).pack(fill=tk.X, pady=(4, 10))
        row = ttk.Frame(frm)
        row.pack(fill=tk.X, pady=(0, 14))
        ttk.Label(row, text="Livello Incantesimo (se Incantesimo con Slot):").pack(side=tk.LEFT)
        ttk.Spinbox(row, from_=1, to=9, textvariable=sp_lvl_var, width=5).pack(side=tk.LEFT, padx=8)

        def _send():
            cmap = dict(choices)
            key = cmap.get(choice_var.get(), "melee")
            try:
                sp_lvl = max(1, min(9, int(sp_lvl_var.get() or 1)))
            except (tk.TclError, ValueError, TypeError):
                sp_lvl = 1
            self.network.send(make_optional_rule_action_request("declare_speed_factor", speed_action=key, spell_level=sp_lvl))
            win.destroy()

        ttk.Button(frm, text="Dichiara Azione", style="Accent.TButton", command=_send).pack(side=tk.RIGHT)
        ttk.Button(frm, text="Annulla", command=win.destroy).pack(side=tk.RIGHT, padx=(0, 6))

    def open_jump_calculator_dialog(self):
        """Calcola e trasmette le distanze di Salto in Lungo e in Alto (PHB p. 182)."""
        from common.dnd5e_tables import calculate_jump_distances, entity_get_effective_attr
        str_val = 10
        if getattr(self, "active_character", None):
            str_val = entity_get_effective_attr(self.active_character, "FOR")
        j_run = calculate_jump_distances(str_val, running_start=True)
        j_stand = calculate_jump_distances(str_val, running_start=False)
        msg = (
            f"FOR {j_run['str_score']} (mod {j_run['str_mod']:+d}):\n\n"
            f"Con rincorsa (10 ft / 3m):\n"
            f"  • Salto in Lungo: {j_run['long_jump_ft']} ft ({j_run['long_jump_m']} m)\n"
            f"  • Salto in Alto: {j_run['high_jump_ft']} ft ({j_run['high_jump_m']} m)\n\n"
            f"Da fermo:\n"
            f"  • Salto in Lungo: {j_stand['long_jump_ft']} ft ({j_stand['long_jump_m']} m)\n"
            f"  • Salto in Alto: {j_stand['high_jump_ft']} ft ({j_stand['high_jump_m']} m)"
        )
        if getattr(self, "is_connected", False) and messagebox.askyesno("🦘 Calcolatore Salto (PHB p. 182)", msg + "\n\nVuoi annunciare il Salto con rincorsa in chat?"):
            self.network.send(make_optional_rule_action_request("jump_check", running_start=True))
        elif not getattr(self, "is_connected", False):
            messagebox.showinfo("🦘 Calcolatore Salto (PHB p. 182)", msg)

    def perform_help(self):
        if not self.is_connected:
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Puoi usare l'Azione di Aiuto tattica solo durante il combattimento!", title="🧭 Modalità Esplorazione", toast_type="warning")
            return
        if self.action_spent:
            self.show_toast("Hai già speso la tua Azione Standard in questo turno!", title="⚠️ Azione Esaurita", toast_type="warning")
            return
        self.help_targeting_mode = True
        if getattr(self, "stats_overlay_visible", False):
            self.hide_stats_overlay(save=True)
        self.show_toast("Clicca sulla mappa il token del bersaglio da distrarre per Aiutare un alleato.", title="🤝 Aiuto", toast_type="info")

    def perform_ready_action(self):
        if not self.is_connected:
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Puoi preparare un'azione solo durante il combattimento!", title="🧭 Modalità Esplorazione", toast_type="warning")
            return

        has_readied = False
        if self.name in getattr(self, "players_data", {}):
            has_readied = "Azione Preparata" in self.players_data[self.name].get("conditions", [])
        elif self.active_character and hasattr(self.active_character, "conditions"):
            has_readied = "Azione Preparata" in getattr(self.active_character, "conditions", [])

        if has_readied:
            if self.reaction_spent:
                self.show_toast("Hai già consumato la tua Reazione in questo round!", title="⚠️ Reazione Esaurita", toast_type="warning")
                return
            if messagebox.askyesno("Innesca Azione Preparata", "L'innesco si è verificato! Vuoi spendere la tua REAZIONE ora per eseguire l'Azione Preparata?", parent=self.master):
                t_name = (getattr(self.map_canvas, "current_target_name", None) or getattr(self.map_canvas, "selected_target_name", None)) if hasattr(self, "map_canvas") else None
                self.network.send(make_trigger_readied_action_request(t_name))
                self.reaction_spent = True
                self.update_action_economy_ui()
                self.show_toast("Azione Preparata innescata! Reazione consumata.", title="⚡ Azione Preparata", toast_type="gold")
            return

        if self.action_spent:
            self.show_toast("Hai già speso la tua Azione Standard in questo turno!", title="⚠️ Azione Esaurita", toast_type="warning")
            return

        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        win.title("⏱️ Prepara un'Azione (Ready Action - PHB p. 193)")
        win.minsize(420, 260)
        from common.theme import apply_modern_window_style
        apply_modern_window_style(win)

        body = ttk.Frame(win, padding=14)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="⏱️ Azione 'Preparare' (PHB p. 193)", font=("Georgia", 12, "bold"), foreground="#D4AF37").pack(anchor="w", pady=(0, 6))
        ttk.Label(body, text="1. Circostanza d'Innesco percepibile (es. 'Appena il goblin entra nella stanza'):").pack(anchor="w")
        trig_var = tk.StringVar(value="Appena un nemico entra a portata")
        ttk.Entry(body, textvariable=trig_var, width=48).pack(fill=tk.X, pady=(2, 8))

        ttk.Label(body, text="2. Azione o Movimento da eseguire in risposta (consuma la Reazione):").pack(anchor="w")
        act_var = tk.StringVar(value="Attacco con l'arma equipaggiata")
        ttk.Entry(body, textvariable=act_var, width=48).pack(fill=tk.X, pady=(2, 8))

        is_spell_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            body,
            text="🔮 È un Incantesimo (richiede Concentrazione fino all'innesco — PHB p. 193)",
            variable=is_spell_var
        ).pack(anchor="w", pady=(2, 10))

        def _confirm_ready():
            t_str = trig_var.get().strip()
            a_str = act_var.get().strip()
            if not t_str or not a_str:
                return
            self.network.send(make_ready_action_request(t_str, a_str, is_spell_var.get()))
            self.action_spent = True
            self.update_action_economy_ui()
            win.destroy()
            self.show_toast(f"Azione Preparata: «{a_str}» (Innesco: {t_str})", title="⏱️ Azione Preparata", toast_type="info")

        btn_f = ttk.Frame(body)
        btn_f.pack(fill=tk.X)
        ttk.Button(btn_f, text="⏱️ Conferma Azione Preparata", command=_confirm_ready, style="Primary.TButton").pack(side=tk.RIGHT, padx=4)
        ttk.Button(btn_f, text="Annulla", command=win.destroy).pack(side=tk.RIGHT)

    def use_second_wind(self):
        if not self.active_character:
            self.show_toast("Nessun personaggio attivo selezionato.", toast_type="warning")
            return
        if self.combat_active and self.is_connected and not getattr(self, "_is_my_turn", True):
            self.show_toast("Non è il tuo turno di combattimento!", title="⏳ Turno Avversario", toast_type="warning")
            return
        if self.combat_active and self.bonus_spent:
            self.show_toast("Hai già speso la tua Azione Bonus in questo turno!", title="⚠️ Azione Bonus Esaurita", toast_type="warning")
            return
        res = getattr(self.active_character, "class_resources", {})
        if not res.get("second_wind", True):
            self.show_toast("Hai già usato Secondo Fiato! Si ricarica con un Riposo Breve o Lungo.", title="💨 Secondo Fiato", toast_type="warning")
            return
        lvl = getattr(self.active_character, "level", 1) or 1
        import random
        healed = random.randint(1, 10) + lvl
        self.active_character.hp_current = min(self.active_character.hp_max, self.active_character.hp_current + healed)
        res["second_wind"] = False
        self.active_character.class_resources = res
        if self.combat_active:
            self.bonus_spent = True
        self.character_manager.save_characters()
        self.update_hero_summary_card()
        self.update_action_economy_ui()
        if self.is_connected:
            self.network.send(make_class_feature_request("second_wind", already_consumed=False, heal_amount=healed))
        self.show_toast(f"Secondo Fiato: recuperati {healed} HP!", title="💨 Secondo Fiato", toast_type="success")

    def use_action_surge(self):
        if not self.active_character:
            self.show_toast("Nessun personaggio attivo selezionato.", toast_type="warning")
            return
        from common.dnd5e_tables import entity_get_class_level
        f_lvl = entity_get_class_level(self.active_character, "guerriero", "fighter")
        if f_lvl < 2:
            self.show_toast("Azione Furente richiede almeno il 2° livello da Guerriero!", title="⚡ Azione Furente", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Azione Furente si usa durante il proprio turno di combattimento!", title="⚡ Azione Furente", toast_type="warning")
            return
        if self.is_connected and not getattr(self, "_is_my_turn", True):
            self.show_toast("Non è il tuo turno di combattimento!", title="⏳ Turno Avversario", toast_type="warning")
            return
        if getattr(self, "_action_surge_used_this_turn", False):
            self.show_toast("Puoi usare Azione Furente una sola volta per turno (PHB p. 72)!", title="⚡ Azione Furente", toast_type="warning")
            return
        res = getattr(self.active_character, "class_resources", None)
        if not isinstance(res, dict):
            res = {}
        as_max = int(res.get("action_surge_max", 0) or (2 if f_lvl >= 17 else 1))
        if f_lvl >= 17 and as_max < 2:
            as_max = 2
        if "action_surge_current" in res and res["action_surge_current"] is not None:
            as_cur = int(res["action_surge_current"])
        else:
            as_cur = as_max if res.get("action_surge", True) else 0
        if as_cur <= 0:
            self.show_toast("Hai già usato Azione Furente! Si ricarica con un Riposo Breve o Lungo.", title="⚡ Azione Furente", toast_type="warning")
            return
        new_as_cur = max(0, as_cur - 1)
        res["action_surge_max"] = as_max
        res["action_surge_current"] = new_as_cur
        res["action_surge"] = new_as_cur > 0
        self.active_character.class_resources = res
        self._action_surge_used_this_turn = True
        self.action_spent = False
        self._attacks_made_this_turn = 0
        self.character_manager.save_characters()
        self.update_action_economy_ui()
        if self.is_connected:
            self.network.send(make_class_feature_request("action_surge", already_consumed=False))
        self.show_toast(
            f"Azione Furente attivata: Azione Standard ripristinata per questo turno! (Rimasti: {new_as_cur}/{as_max})",
            title="⚡ Azione Furente",
            toast_type="success",
        )

    def use_rage(self):
        if not self.active_character:
            self.show_toast("Nessun personaggio attivo selezionato.", toast_type="warning")
            return
        if not self.combat_active:
            self.show_toast("Puoi entrare in Ira Barbarica solo durante il combattimento!", title="🩸 Ira Barbarica", toast_type="warning")
            return
        if self.is_connected and not getattr(self, "_is_my_turn", True):
            self.show_toast("Non è il tuo turno di combattimento!", title="⏳ Turno Avversario", toast_type="warning")
            return
        if self.bonus_spent:
            self.show_toast("Hai già speso la tua Azione Bonus in questo turno!", title="⚠️ Azione Bonus Esaurita", toast_type="warning")
            return
        res = getattr(self.active_character, "class_resources", {})
        cur_rage = res.get("rage_current", 2)
        if cur_rage <= 0:
            self.show_toast("Non hai più utilizzi di Ira disponibili per oggi! Si ricaricano con un Riposo Lungo.", title="🩸 Ira Barbarica", toast_type="warning")
            return
        res["rage_current"] = cur_rage - 1
        self.active_character.class_resources = res
        conds = getattr(self.active_character, "conditions", [])
        if "Ira" not in conds:
            conds.append("Ira")
            self.active_character.conditions = conds
        self.bonus_spent = True
        self.character_manager.save_characters()
        self.update_hero_summary_card()
        self.update_action_economy_ui()
        if self.is_connected:
            self.network.send(make_class_feature_request("rage", already_consumed=False))
        self.show_toast(f"Ira Barbarica attivata! (Utilizzi rimasti: {cur_rage-1})", title="🩸 Ira Barbarica", toast_type="success")

    def open_short_rest_dialog(self):
        if not self.active_character:
            self.show_toast("Nessun personaggio attivo selezionato.", toast_type="warning")
            return
        if getattr(self, "combat_active", False):
            self.show_toast("Non puoi effettuare un Riposo Breve durante il combattimento!", title="⚔️ In Combattimento", toast_type="warning")
            return
        char = self.active_character
        from common.character_schema import sync_hit_dice_pools, format_hit_dice_summary
        hd_pools = sync_hit_dice_pools(char, allow_scalar_override=True)
        hd_cur = getattr(char, "hit_dice_current", 0)
        
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        win.title("Riposo Breve (1 Ora)")
        win.minsize(340, 260)
        from common.theme import apply_modern_window_style
        apply_modern_window_style(win)
        
        ttk.Label(win, text="☕ Riposo Breve (1 Ora)", font=("Georgia", 13, "bold"), foreground="#D4AF37").pack(pady=(12, 4))
        ttk.Label(win, text=f"HP Attuali: {char.hp_current} / {char.hp_max}").pack(pady=2)
        ttk.Label(win, text=f"Dadi Vita Disponibili: {format_hit_dice_summary(char)}").pack(pady=2)
        
        con_mod = char.get_modifier("COS") if hasattr(char, "get_modifier") else (int(char.attributes.get("COS", 10)) - 10) // 2
        sign = f"+{con_mod}" if con_mod >= 0 else str(con_mod)
        ttk.Label(win, text=f"Bonus Costituzione per dado: {sign}", font=FONT_SMALL).pack(pady=2)
        
        die_choice_var = tk.StringVar(value="Auto")

        def _execute_short_rest(n_dice):
            die_counts = None
            sel_d = die_choice_var.get()
            if n_dice > 0 and sel_d and sel_d != "Auto" and sel_d in hd_pools:
                die_counts = {sel_d: min(n_dice, int(hd_pools[sel_d].get("current", 0) or 0))}
            recovered = char.short_rest(n_dice, die_counts=die_counts)
            self.character_manager.save_characters()
            self.update_hero_summary_card()
            self.update_action_economy_ui()
            if self.is_connected:
                self.network.send(make_short_rest_request(n_dice, recovered, die_counts=die_counts))
            win.destroy()
            if n_dice == 0:
                self.show_toast(
                    "Hai completato un Riposo Breve (0 Dadi Vita spesi)! Privilegi di classe e Slot Patto ricaricati.",
                    title="☕ Riposo Breve Completato",
                    toast_type="success",
                )
            else:
                self.show_toast(
                    f"Hai speso {n_dice} Dado/i Vita e recuperato {recovered} HP! Privilegi di classe ricaricati.",
                    title="☕ Riposo Breve Completato",
                    toast_type="success",
                )

        if hd_cur <= 0:
            ttk.Label(
                win,
                text="Nessun Dado Vita rimasto, ma puoi comunque riposare (0 DV) per ricaricare i privilegi di classe e gli Slot Patto.",
                foreground="#FAA61A",
                wraplength=300,
                justify=tk.CENTER,
            ).pack(pady=8)
            btn_row = ttk.Frame(win)
            btn_row.pack(pady=8)
            ttk.Button(btn_row, text="☕ Riposa senza spendere Dadi Vita (0 DV)", command=lambda: _execute_short_rest(0), style='Primary.TButton').pack(side=tk.LEFT, padx=4)
            ttk.Button(btn_row, text="Chiudi", command=win.destroy).pack(side=tk.LEFT, padx=4)
            return

        if len(hd_pools) > 1:
            pool_frame = ttk.Frame(win)
            pool_frame.pack(pady=(4, 0))
            ttk.Label(pool_frame, text="Preferenza Dado: ").pack(side=tk.LEFT)
            avail = ["Auto"] + [dk for dk, pv in hd_pools.items() if pv.get("current", 0) > 0]
            ttk.Combobox(pool_frame, textvariable=die_choice_var, values=avail, width=10, state="readonly").pack(side=tk.LEFT)

        spend_frame = ttk.Frame(win)
        spend_frame.pack(pady=10)
        ttk.Label(spend_frame, text="Dadi da spendere: ").pack(side=tk.LEFT)
        spend_var = tk.IntVar(value=1)
        spin = ttk.Spinbox(spend_frame, from_=0, to=hd_cur, textvariable=spend_var, width=5)
        spin.pack(side=tk.LEFT)

        def do_rest():
            try:
                n_dice = int(spend_var.get())
            except (ValueError, tk.TclError):
                return
            if n_dice < 0 or n_dice > hd_cur:
                return
            _execute_short_rest(n_dice)

        ttk.Button(win, text="Tira Dadi & Riposa", command=do_rest, style='Primary.TButton').pack(pady=12)


    def _get_hotbar_tooltip(self, idx):
        key_num = (idx + 1) % 10
        cmd = ""
        if self.active_character and hasattr(self.active_character, "hotbar") and idx < len(self.active_character.hotbar):
            cmd = self.active_character.hotbar[idx]
        if cmd:
            return f"Slot #{idx+1} (Alt+{key_num}): {cmd}\n• Click sinistro: Esegui\n• Click destro: Modifica macro"
        return f"Slot #{idx+1} vuoto (Alt+{key_num})\n• Click destro per assegnare una formula dadi (es. 1d20+5) o comando chat"

    def quick_roll_die(self, die_faces, event=None):
        formula = f"1{die_faces}"
        reason = "Tiro Rapido"
        if die_faces == "d20" and event is not None:
            state = getattr(event, "state", 0)
            if state & 0x0001:  # Shift
                formula = "1d20 adv"
                reason = "Tiro Rapido (Vantaggio)"
            elif state & 0x0004:  # Control
                formula = "1d20 dis"
                reason = "Tiro Rapido (Svantaggio)"
        if self.is_connected:
            self.do_roll(formula, reason)
        else:
            from common.dice import roll_dice
            res = roll_dice(formula)
            self.handle_dice_roll({
                "player_name": self.name or "Giocatore (Offline)",
                "formula": formula,
                "reason": reason,
                "result": res,
            })

    def on_hotbar_right_click(self, idx):
        if not self.active_character: return
        if not hasattr(self.active_character, "hotbar") or not isinstance(self.active_character.hotbar, list):
            self.active_character.hotbar = [""] * 10
        while len(self.active_character.hotbar) < 10:
            self.active_character.hotbar.append("")
        initial_val = self.active_character.hotbar[idx] if idx < len(self.active_character.hotbar) else ""
        cmd = simpledialog.askstring("Hotbar", f"Imposta comando per lo slot {idx+1} (es: 1d20+5, oppure Ciao!)", initialvalue=initial_val)
        if cmd is not None:
            self.active_character.hotbar[idx] = cmd
            btn_style = "HotbarAssigned.TButton" if cmd else "Hotbar.TButton"
            self.hotbar_buttons[idx].config(text=cmd[:10] if cmd else f"{idx+1}", style=btn_style)
            self.character_manager.save_characters()

    def on_hotbar_click(self, idx):
        if not self.active_character or not hasattr(self.active_character, "hotbar"): return
        if not isinstance(self.active_character.hotbar, list) or idx >= len(self.active_character.hotbar): return
        cmd = str(self.active_character.hotbar[idx] or "").strip()
        if not cmd:
            self.show_toast(f"Lo slot Hotbar #{idx+1} è vuoto. Usa il click destro per configurare una macro!", title="Hotbar", toast_type="info")
            return
        clean = cmd.lower()
        if re.match(r"^(\d+)?d\d+", clean) or clean.startswith("/r ") or clean.startswith("/roll "):
            formula = re.sub(r"^/(?:roll|r)\s+", "", cmd).strip()
            self.do_roll(formula, f"Hotbar {idx+1}")
        else:
            self.send_chat_message(cmd)


    def on_ping_callback(self, clicked_hex):
        if not self.is_connected: return
        self.network.send({"type": "PING_REQUEST", "data": {"q": clicked_hex.q, "r": clicked_hex.r, "color": "red"}})

    def on_draw_request(self, points, color):
        if not self.is_connected: return
        self.network.send({"type": "DRAW_REQUEST", "data": {"points": points, "color": color}})

    def on_wall_toggle_callback(self, q, r):
        if not self.is_connected: return
        self.network.send(make_toggle_wall_request(q, r))

    def on_cover_toggle_callback(self, q, r, cover_type):
        if not self.is_connected: return
        self.network.send({"type": "TOGGLE_COVER_REQUEST", "data": {"q": q, "r": r, "cover_type": cover_type}})


    def _is_player_hex_click_priority(self):
        """Restituisce True quando il clic mappa deve risolversi come target/AoE invece di selezionare un token."""
        return bool(
            getattr(self, "aoe_mode", False)
            or getattr(self, "attack_targeting_mode", False)
            or getattr(self, "help_targeting_mode", False)
            or getattr(self, "targeting_mode", False)
        )

    def _can_player_move_token(self, token_name):
        """Consente al giocatore di trascinare il proprio token o un famiglio/compagno controllato."""
        if not token_name:
            return (False, "Token non valido.")
        if token_name == getattr(self, "name", None):
            return (True, "")
        p_data = getattr(self, "players_data", {}).get(token_name, {})
        owner = str(p_data.get("owner") or p_data.get("master_name") or "").strip()
        if owner and owner == getattr(self, "name", None):
            return (True, "")
        return (False, f"Puoi spostare solo il tuo personaggio o i tuoi famigli/compagni (non {token_name}).")

    def on_token_drop(self, token_name, q, r):
        if not self.is_connected:
            if self.active_character and token_name == getattr(self, "name", None):
                self.active_character.last_position = (q, r)
                self.redraw_map_and_players()
            return
        can_move, reason = ClientGUI._can_player_move_token(self, token_name)
        if not can_move:
            self.show_toast(reason, title="Movimento Negato", toast_type="warning")
            self.redraw_map_and_players()
            return
        payload = {"to": [q, r]}
        if token_name != self.name:
            payload["entity_name"] = token_name
        self.network.send({"type": "MOVE_REQUEST", "data": payload})

    def on_tokens_group_drop(self, moves):
        """Muove in gruppo tutti i token selezionati e controllabili dal client."""
        for token_name, q, r in (moves or []):
            self.on_token_drop(token_name, q, r)

    def on_hex_right_clicked(self, event, clicked_hex, token_name):
        import tkinter as tk
        menu = tk.Menu(self.master, tearoff=0, bg="#2C2F33", fg="white")
        
        # Seleziona nella listbox per preparare l'apertura chat
        for i in range(self.player_listbox.size()):
            name = self.get_player_name_from_listbox(i)
            if name == token_name:
                self.player_listbox.selection_clear(0, tk.END)
                self.player_listbox.selection_set(i)
                self.player_listbox.activate(i)
                break
                
        if token_name and token_name != self.name:
            is_cur_target = (getattr(self.map_canvas, "current_target_name", None) == token_name)
            if is_cur_target:
                menu.add_command(label=f"❌ Rimuovi Bersaglio ({token_name})", command=lambda: self.map_canvas.clear_target())
            else:
                menu.add_command(label=f"🎯 Punta come Bersaglio ({token_name})", command=lambda: self.map_canvas.set_target(token_name))
            
            menu.add_separator()
            menu.add_command(label=f"🤼 Tenta Lotta (Grapple RAW) vs {token_name}", command=lambda: self.network.send(make_grapple_request(token_name)))
            menu.add_command(label=f"💨 Spinta: Atterra Prono (Shove) vs {token_name}", command=lambda: self.network.send(make_shove_request(token_name, option="prone")))
            menu.add_command(label=f"💨 Spinta: Indietro 5ft (Push) vs {token_name}", command=lambda: self.network.send(make_shove_request(token_name, option="push")))
            menu.add_separator()

        if token_name:
            menu.add_command(label=f"📐 Imposta Quota 3D ({token_name})...", command=lambda: self.open_elevation_dialog(token_name))
            menu.add_separator()

        if self.character_manager and self.character_manager.active_character and token_name == self.character_manager.active_character.name:
            menu.add_command(label=_t("ctx_view_sheet", default="Visualizza Scheda PG"), command=self.open_stats_dialog)

        doors_list = getattr(self, "local_map_data", {}).get("doors", []) if isinstance(getattr(self, "local_map_data", None), dict) else []
        door_ctx = next((d for d in doors_list if d.get("q") == clicked_hex.q and d.get("r") == clicked_hex.r), None)
        if door_ctx and (door_ctx.get("state") != "secret" or door_ctx.get("discovered", False)):
            d_st = door_ctx.get("state", "closed")
            if d_st == "open":
                menu.add_command(
                    label="🚪 Chiudi Porta",
                    command=lambda q=clicked_hex.q, r=clicked_hex.r: self.network.send(make_toggle_door_request(q, r)) if self.is_connected else None,
                )
            elif d_st == "closed":
                menu.add_command(
                    label="🚪 Apri Porta",
                    command=lambda q=clicked_hex.q, r=clicked_hex.r: self.network.send(make_toggle_door_request(q, r)) if self.is_connected else None,
                )
            elif d_st == "locked":
                menu.add_command(
                    label="🔓 Interagisci con Porta Serrata...",
                    command=lambda d=door_ctx, hx=clicked_hex: self.open_locked_door_dialog(d, hx),
                )

        def _open_priv():
            self.open_private_chat_from_list(None)
            
        menu.add_command(label=_t("ctx_open_private_chat", default="Invia Messaggio Privato"), command=_open_priv)
        
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def open_elevation_dialog(self, target_name=None):
        import tkinter as tk
        
        target = target_name or self.name
        cur_pdata = self.players_data.get(target, {}) if isinstance(self.players_data, dict) else {}
        current_elev = cur_pdata.get("elevation", 0) if isinstance(cur_pdata, dict) else 0

        dialog = tk.Toplevel(self.master)
        dialog.title(f"📐 Quota 3D: {target}")
        dialog.geometry("380x310")
        dialog.configure(bg=SURFACE_COLOR)
        dialog.transient(self.master)
        dialog.grab_set()

        lbl_title = tk.Label(dialog, text=f"📐 Quota Tattica 3D: {target}", font=FONT_HEADER, bg=SURFACE_COLOR, fg=TEXT_COLOR)
        lbl_title.pack(pady=(12, 4))

        lbl_cur = tk.Label(dialog, text=f"Altitudine Attuale: {current_elev} ft ({round(current_elev*0.3048, 1)} m)", font=FONT_REGULAR, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        lbl_cur.pack(pady=(0, 10))

        frame_input = tk.Frame(dialog, bg=SURFACE_COLOR)
        frame_input.pack(pady=5)

        tk.Label(frame_input, text="Nuova Quota (ft):", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT, padx=5)
        ent_elev = tk.Entry(frame_input, font=FONT_REGULAR, width=8, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, insertbackground=TEXT_COLOR)
        ent_elev.pack(side=tk.LEFT, padx=5)
        ent_elev.insert(0, str(current_elev))
        ent_elev.focus_set()

        frame_presets = tk.Frame(dialog, bg=SURFACE_COLOR)
        frame_presets.pack(pady=8)
        tk.Label(frame_presets, text="Preset Rapidi:", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=10)
        
        btn_box = tk.Frame(frame_presets, bg=SURFACE_COLOR)
        btn_box.pack(pady=4)

        def set_preset(v):
            ent_elev.delete(0, tk.END)
            ent_elev.insert(0, str(v))

        for p_val, p_lbl in [(0, "0 ft (Suolo)"), (10, "10 ft"), (20, "20 ft"), (30, "30 ft (Volo)"), (60, "60 ft")]:
            b = tk.Button(btn_box, text=p_lbl, font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR,
                          command=lambda v=p_val: set_preset(v))
            b.pack(side=tk.LEFT, padx=2)

        fall_var = tk.BooleanVar(value=False)
        chk_fall = tk.Checkbutton(
            dialog, text="🍂 È una caduta involontaria (risolvi RAW 1d6/10ft)",
            variable=fall_var, font=FONT_SMALL, bg=SURFACE_COLOR, fg="#FCA5A5", selectcolor=SURFACE_COLOR,
            activebackground=SURFACE_COLOR, activeforeground="#F87171"
        )
        chk_fall.pack(pady=6)

        def confirm():
            try:
                new_v = int(ent_elev.get().strip().replace("ft", ""))
                is_f = fall_var.get()
                msg = make_set_elevation_request(new_v, target_name=target)
                if is_f:
                    msg["data"]["is_fall"] = True
                self.network.send(msg)
                dialog.destroy()
            except ValueError:
                pass

        btn_row = tk.Frame(dialog, bg=SURFACE_COLOR)
        btn_row.pack(side=tk.BOTTOM, pady=12)
        tk.Button(btn_row, text="✔ Applica Quota", font=FONT_BOLD, bg=ACCENT_GOLD, fg=TEXT_DARK, padx=10, command=confirm).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_row, text="Annulla", font=FONT_REGULAR, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=8, command=dialog.destroy).pack(side=tk.LEFT, padx=5)

    def start_breath_weapon_targeting(self, character=None):
        """Avvia la modalità di puntamento AoE interattiva sulla VTT per l'Arma a Soffio del Draconide."""
        from common.aoe_geometry import get_dragonborn_breath_aoe_spec
        from common.dnd5e_tables import entity_find_resource
        from common.starter_equipment import resolve_character_racial_features

        char_obj = character or getattr(self, "active_character", None)
        if not char_obj:
            self.show_toast("Nessun personaggio attivo.", title="🐲 Arma a Soffio", toast_type="warning")
            return False
        if "breath_weapon" not in resolve_character_racial_features(char_obj):
            self.show_toast("Arma a Soffio richiede il privilegio razziale Draconide (PHB p. 34).", title="🐲 Arma a Soffio", toast_type="warning")
            return False
        bw_res = entity_find_resource(char_obj, "arma a soffio", "breath weapon")
        if bw_res is not None and int(bw_res.get("current", 0) or 0) <= 0:
            self.show_toast("Arma a Soffio già utilizzata. Si ricarica con un Riposo Breve o Lungo.", title="🐲 Arma a Soffio", toast_type="warning")
            return False
        if getattr(self, "combat_active", False) and getattr(self, "action_spent", False):
            self.show_toast("Hai già consumato la tua Azione principale in questo turno!", title="🐲 Arma a Soffio", toast_type="warning")
            return False

        actor_name = getattr(self, "name", "") or (char_obj.name if hasattr(char_obj, "name") else "")
        p_dict = (getattr(self, "players_data", None) or {}).get(actor_name, {})
        origin_pos = list(p_dict.get("position", [0, 0])[:2]) if isinstance(p_dict, dict) else [0, 0]
        spec = get_dragonborn_breath_aoe_spec(char_obj)

        if getattr(self, "stats_overlay_visible", False):
            self.hide_stats_overlay(save=False)
        self._deactivate_all_map_tools(except_tool="aoe")
        self.aoe_mode = True
        self.aoe_params = {
            "mode": "breath_weapon",
            "actor_name": actor_name,
            "origin": origin_pos,
            "area_shape": spec["shape"],
            "length_ft": spec["length_ft"],
            "width_ft": spec["width_ft"],
            "color": spec["color"],
        }
        if hasattr(self, "aoe_button"):
            self.aoe_button.configure(style="ToolActive.TButton")
        if getattr(self, "map_canvas", None):
            self.map_canvas._last_aoe_preview_result = None
            self.map_canvas._last_aoe_preview_world_ft = None
            self.map_canvas.aoe_preview_params = {
                "engine": "tactical_aoe",
                "type": spec["shape"],
                "shape": spec["shape"],
                "origin": origin_pos,
                "origin_entity_name": actor_name,
                "length_ft": spec["length_ft"],
                "width_ft": spec["width_ft"],
                "cone_half_angle_deg": spec["cone_half_angle_deg"],
                "color": spec["color"],
                "label": f"Arma a Soffio ({spec['ancestry']} - {spec['damage_type']})",
                "save_label": f"{spec['damage_dice']} | TS {spec['save_ability']} CD {spec['save_dc']}",
                "cancel_on_right_click": True,
            }
            try:
                self.map_canvas.config(cursor="tcross")
            except Exception:
                pass
            self.map_canvas._draw_aoe_preview()
        self.show_toast(
            f"Scegli la direzione per {spec['area_it']} ({spec['damage_type']}). Click SX conferma, Click DX / ESC annulla.",
            title=f"🐲 Arma a Soffio ({spec['ancestry']})",
            toast_type="info",
        )
        return True

    def on_hex_click(self, clicked_hex):
        if getattr(self, "aoe_mode", False) and getattr(self, "aoe_params", None):
            if self.aoe_params.get("mode") == "breath_weapon":
                from common.aoe_geometry import map_coord_to_world_feet, resolve_direction_angle_deg
                params = dict(self.aoe_params)
                origin_pos = list(params.get("origin") or [0, 0])
                preview_res = getattr(getattr(self, "map_canvas", None), "_last_aoe_preview_result", None)
                direction_deg = getattr(preview_res, "direction_deg", None) if preview_res is not None else None
                if direction_deg is None:
                    cur_map = getattr(getattr(self, "map_canvas", None), "map_data", None) or getattr(self, "local_map_data", None) or {}
                    g_type = cur_map.get("grid_type", "hex") if isinstance(cur_map, dict) else "hex"
                    try:
                        ox_ft, oy_ft = map_coord_to_world_feet(origin_pos, grid_type=g_type)
                        direction_deg = resolve_direction_angle_deg(
                            (ox_ft, oy_ft),
                            target_point=[clicked_hex.q, clicked_hex.r],
                            grid_type=g_type,
                        )
                    except ValueError:
                        self.show_toast(
                            "Clicca una direzione valida attorno al tuo personaggio (non sulla sua cella).",
                            title="🐲 Direzione Non Valida",
                            toast_type="warning",
                        )
                        return
                self.aoe_mode = False
                self.aoe_params = None
                if getattr(self, "map_canvas", None):
                    self.map_canvas.aoe_preview_params = None
                    self.map_canvas._last_aoe_preview_hex = None
                    self.map_canvas._last_aoe_preview_world_ft = None
                    self.map_canvas._last_aoe_preview_result = None
                    self.map_canvas.delete("aoe_preview")
                    try:
                        self.map_canvas.config(cursor="")
                    except Exception:
                        pass
                if hasattr(self, "aoe_button"):
                    self.aoe_button.configure(style="Tool.TButton")
                self.network.send(
                    make_class_feature_request(
                        "breath_weapon",
                        actor_name=params.get("actor_name") or self.name,
                        origin=origin_pos,
                        direction_deg=round(float(direction_deg), 4),
                        target_point=[clicked_hex.q, clicked_hex.r],
                        area_shape=params.get("area_shape", "cone"),
                    )
                )
                self.show_toast("Arma a Soffio inviata al server per la risoluzione autorevole!", title="🐲 Arma a Soffio", toast_type="info")
                return

            aoe_type = self.aoe_params["type"]
            size = self.aoe_params["size"]
            color = self.aoe_params["color"]
            
            player_pos = [0, 0]
            if self.name in self.players_data:
                player_pos = self.players_data[self.name].get("position", [0, 0])
            
            if aoe_type in ["cono", "linea"]:
                aoe_data = {"type": aoe_type, "origin": player_pos, "target": [clicked_hex.q, clicked_hex.r], "size": size, "color": color}
            else:
                aoe_data = {"type": aoe_type, "origin": [clicked_hex.q, clicked_hex.r], "size": size, "color": color}
                
            for k in ["req_save", "stat", "dc", "dmg", "half"]:
                if k in self.aoe_params:
                    aoe_data[k] = self.aoe_params[k]

            slot_level = str(self.aoe_params.get("slot_level", "0"))
            if slot_level and slot_level != "0" and self.active_character and hasattr(self.active_character, "spell_slots"):
                slots_info = self.active_character.spell_slots.get(slot_level)
                if slots_info and isinstance(slots_info, dict):
                    cur = slots_info.get("current", 0)
                    if cur > 0:
                        slots_info["current"] = cur - 1
                        self.character_manager.save_characters()
                        from common.protocol import make_update_full_sheet_request
                        self.network.send(make_update_full_sheet_request(self.active_character.to_dict()))
                        self.show_toast(f"Slot Incantesimo Liv. {slot_level} consumato! (Rimanenti: {cur - 1}/{slots_info.get('max', 0)})", title="✨ Slot Scalato", toast_type="info")
                    else:
                        self.show_toast(f"Attenzione: Non avevi slot di Livello {slot_level} disponibili!", title="⚠️ Slot Esauriti", toast_type="warning")
                
            ClientGUI._save_economy_snapshot(self)
            self.network.send(make_create_aoe_request(aoe_data))
            self.aoe_mode = False
            if getattr(self, "map_canvas", None):
                self.map_canvas.aoe_preview_params = None
                self.map_canvas.delete("aoe_preview")
            if hasattr(self, "aoe_button"):
                self.aoe_button.configure(style="Tool.TButton")
            if getattr(self, "map_canvas", None):
                try: self.map_canvas.config(cursor="")
                except Exception: pass
            self.action_spent = True
            self.update_action_economy_ui()
            self.show_toast("L'area d'effetto è stata piazzata sulla mappa.", title="💥 AoE Piazzata", toast_type="success")
        elif getattr(self, "attack_targeting_mode", False):
            target_name = None
            for p_k, p in self.players_data.items():
                nm = p.get('name', p_k) if isinstance(p, dict) else p_k
                if not self._is_visible_target_entity(nm, p):
                    continue
                pos = p.get('position', [0,0]) if isinstance(p, dict) else [0,0]
                if pos == [clicked_hex.q, clicked_hex.r]:
                    target_name = nm
                    break
            if target_name:
                self.attack_targeting_mode = False
                self.map_canvas.set_target(target_name)
                params = dict(self.attack_params or {})
                eco_params = dict(params)
                w_nm = params.pop("weapon_name", "Attacco")
                h_bn = params.pop("hit_bonus", 0)
                d_fm = params.pop("damage_formula", "1d8")
                d_tp = params.pop("damage_type", "Tagliente")
                self.network.send(make_attack_request(
                    target_name, w_nm, h_bn, d_fm, d_tp, **params
                ))
                ClientGUI._mark_attack_action_economy(self, **eco_params)
                self.show_toast(f"Attacco contro {target_name} inviato!", title="Attacco Inviato", toast_type="info")
            else:
                self.show_toast("Non c'è nessuno in questo esagono.", title="Nessun Bersaglio", toast_type="warning")
        elif getattr(self, "help_targeting_mode", False):
            target_name = None
            for p_k, p in self.players_data.items():
                nm = p.get('name', p_k) if isinstance(p, dict) else p_k
                if not self._is_visible_target_entity(nm, p):
                    continue
                pos = p.get('position', [0, 0]) if isinstance(p, dict) else [0, 0]
                if pos == [clicked_hex.q, clicked_hex.r]:
                    target_name = nm
                    break
            if target_name:
                self.help_targeting_mode = False
                ClientGUI._save_economy_snapshot(self)
                self.network.send(make_help_request(target_name))
                self.action_spent = True
                self.update_action_economy_ui()
                self.show_toast(f"Azione di Aiuto inviata contro {target_name}!", title="🤝 Aiuto", toast_type="success")
            else:
                self.show_toast("Non c'è nessuno in questo esagono.", title="Nessun Bersaglio", toast_type="warning")
        elif getattr(self, "targeting_mode", False):
            target_name = None
            for p_k, p in self.players_data.items():
                nm = p.get('name', p_k) if isinstance(p, dict) else p_k
                if not self._is_visible_target_entity(nm, p):
                    continue
                pos = p.get('position', [0,0]) if isinstance(p, dict) else [0,0]
                if pos == [clicked_hex.q, clicked_hex.r]:
                    target_name = nm
                    break
            if target_name:
                self.targeting_mode = False
                self.show_action_dialog_for_target(target_name)
            else:
                self.show_toast("Non c'è nessuno in questo esagono.", title="Nessun Bersaglio", toast_type="warning")
        else:
            from common.hex_utils import Hex, grid_distance
            lmap = getattr(self, "local_map_data", None) or {}
            g_type = lmap.get("grid_type", "hex") if isinstance(lmap, dict) else "hex"
            me_pdata = self.players_data.get(self.name) if isinstance(getattr(self, "players_data", None), dict) else None
            me_pos = me_pdata.get("position") if isinstance(me_pdata, dict) else None
            hex_dist = 0
            if isinstance(me_pos, (list, tuple)) and len(me_pos) >= 2:
                hex_dist = int(round(grid_distance(Hex(int(me_pos[0]), int(me_pos[1])), clicked_hex, grid_type=g_type)))

            doors = lmap.get("doors", []) if isinstance(lmap, dict) else []
            door_found = next((d for d in doors if d.get("q") == clicked_hex.q and d.get("r") == clicked_hex.r), None)
            if door_found:
                door_st = door_found.get("state", "closed")
                if door_st in ("secret", "open") or hex_dist > 1:
                    self.request_move(clicked_hex)
                    return
                elif door_st == "locked":
                    self.open_locked_door_dialog(door_found, clicked_hex)
                    return
                else:
                    from common.protocol import make_toggle_door_request
                    self.network.send(make_toggle_door_request(clicked_hex.q, clicked_hex.r))
                    return

            loots = lmap.get("loots", []) if isinstance(lmap, dict) else []
            loot_found = None
            for l in loots:
                if l["q"] == clicked_hex.q and l["r"] == clicked_hex.r:
                    loot_found = l
                    break
            if loot_found and hex_dist > 1:
                self.request_move(clicked_hex)
                return
            if loot_found:
                desc_parts = []
                contents = loot_found.get("contents") if isinstance(loot_found.get("contents"), dict) else None
                if contents:
                    wallet = contents.get("wallet") or {}
                    for ck, cv in wallet.items():
                        try:
                            if int(cv or 0) > 0:
                                desc_parts.append(f"{int(cv)} {ck}")
                        except (TypeError, ValueError):
                            pass
                    for it in (contents.get("items") or []):
                        if isinstance(it, dict):
                            desc_parts.append(f"{it.get('qty', 1)}x {it.get('name', 'Oggetto')}")
                        elif it:
                            desc_parts.append(str(it))
                else:
                    if isinstance(loot_found.get("items"), list) and loot_found["items"]:
                        for it in loot_found["items"]:
                            if isinstance(it, dict):
                                desc_parts.append(f"{it.get('qty', 1)}x {it.get('name', 'Oggetto')}")
                    elif loot_found.get("item"):
                        desc_parts.append(f"{loot_found.get('qty', 1)}x {loot_found.get('item')}")
                    if int(loot_found.get("gold", 0) or 0) > 0:
                        desc_parts.append(f"{int(loot_found['gold'])} MO")
                summary = ", ".join(desc_parts) if desc_parts else "un tesoro"
                if messagebox.askyesno("Bottino", f"C'e' un forziere qui contenente: {summary}.\nVuoi raccoglierlo?"):
                    self.network.send({"type": "TAKE_LOOT_REQUEST", "data": {"q": clicked_hex.q, "r": clicked_hex.r}})
            else:
                self.request_move(clicked_hex)

    def on_attack_action(self, weapon_name, hit_bonus, damage_formula, damage_type="Tagliente", **kwargs):
        target_name = getattr(self.map_canvas, "current_target_name", None)
        if target_name and target_name in self.players_data:
            self.network.send(make_attack_request(
                target_name, weapon_name, hit_bonus, damage_formula, damage_type, **kwargs
            ))
            ClientGUI._mark_attack_action_economy(self, **kwargs)
            self.show_toast(f"🎯 Attacco contro {target_name} con {weapon_name} inviato!", title="Attacco Inviato", toast_type="info")
            return

        self.attack_targeting_mode = True
        self.attack_params = {
            "weapon_name": weapon_name,
            "hit_bonus": hit_bonus,
            "damage_formula": damage_formula,
            "damage_type": damage_type
        }
        self.attack_params.update(kwargs)
        if getattr(self, "stats_overlay_visible", False):
            self.hide_stats_overlay(save=True)
        self.show_toast(f"Seleziona un bersaglio sulla mappa per attaccare con {weapon_name} ({damage_type})!", title="Modalità Bersaglio", toast_type="info")

    def on_target_changed(self, target_name):
        if not hasattr(self, 'lbl_target_hud'):
            return
        if not target_name:
            self.lbl_target_hud.config(text=_t("lbl_target_none", default="🎯 Bersaglio: Nessuno"), fg=TEXT_MUTED)
            if hasattr(self, 'target_hud_frame'):
                self.target_hud_frame.config(highlightbackground=BORDER_COLOR)
        else:
            self.lbl_target_hud.config(text=_t("lbl_target_fmt", target=target_name, default=f"🎯 Bersaglio: {target_name}"), fg=ACCENT_GOLD)
            if hasattr(self, 'target_hud_frame'):
                self.target_hud_frame.config(highlightbackground=BORDER_GOLD)

    def perform_grapple(self):
        target_name = getattr(self.map_canvas, "current_target_name", None)
        if not target_name:
            self.show_toast("Seleziona prima un bersaglio sulla mappa (o fai Shift+Click su un token)!", title="🤼 Lotta", toast_type="warning")
            return
        ClientGUI._save_economy_snapshot(self)
        self.network.send(make_grapple_request(target_name))
        self.action_spent = True
        self.update_action_economy_ui()
        self.show_toast(f"Tentativo di Lotta inviato contro {target_name}!", title="🤼 Lotta", toast_type="info")

    def perform_shove(self):
        target_name = getattr(self.map_canvas, "current_target_name", None)
        if not target_name:
            self.show_toast("Seleziona prima un bersaglio sulla mappa (o fai Shift+Click su un token)!", title="💨 Spinta", toast_type="warning")
            return

        pop = tk.Toplevel(self.master)
        pop.title("Opzione Spinta")
        pop.geometry("280x130")
        pop.configure(bg=SURFACE_COLOR)
        pop.resizable(False, False)
        pop.transient(self.master)
        pop.grab_set()

        tk.Label(pop, text=f"Come vuoi spingere {target_name}?", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(pady=(12, 8))

        def _do_shove(opt):
            ClientGUI._save_economy_snapshot(self)
            self.network.send(make_shove_request(target_name, option=opt))
            self.action_spent = True
            self.update_action_economy_ui()
            pop.destroy()
            self.show_toast(f"Spinta ({opt}) inviata contro {target_name}!", title="💨 Spinta", toast_type="info")

        btn_f = tk.Frame(pop, bg=SURFACE_COLOR)
        btn_f.pack(fill=tk.X, padx=12, pady=6)
        tk.Button(btn_f, text="🧎 Atterra (Prono)", bg="#374151", fg="white", font=FONT_SMALL, command=lambda: _do_shove("prone")).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        tk.Button(btn_f, text="💨 Indietro (5 ft)", bg="#374151", fg="white", font=FONT_SMALL, command=lambda: _do_shove("push")).pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(4, 0))

    def perform_ammo_recovery(self):
        """Richiede al server il recupero del 50% delle munizioni impiegate in combattimento (PHB p. 146)."""
        from common.protocol import make_chat
        self.network.send(make_chat("/recupera_munizioni"))



    def open_calendar_dialog(self):
        try:
            from components.calendar_ui import CalendarDialog
            if hasattr(self, "game_state_obj") and self.game_state_obj is not None:
                gs_target = self.game_state_obj
            else:
                state_dict = self.game_state if isinstance(getattr(self, "game_state", None), dict) else {
                    "time_year": 1492, "time_month": 1, "time_day": 1, "calendar_events": {}
                }
                gs_target = type("CalendarStateProxy", (object,), state_dict)()
            win = CalendarDialog(self.master, gs_target, is_dm=False)
            win.grab_set()
        except Exception as e:
            from common.messagebox import messagebox
            messagebox.showerror("Errore", f"Impossibile aprire il calendario: {e}")

    def open_quest_dialog(self):
        try:
            existing = getattr(self, "_quest_dialog", None)
            if isinstance(existing, tk.Toplevel) and existing.winfo_exists():
                existing.lift()
                existing.focus_force()
                return existing
            from components.quest_ui import QuestLogDialog
            quests = getattr(self, "quests", None)
            gs = self.game_state if quests is None else dict(self.game_state or {}, quests=quests)
            self._quest_dialog = QuestLogDialog(self.master, gs, is_dm=False, network_or_server=self.network)
            return self._quest_dialog
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire il diario: {e}")

    def open_shop_dialog(self):
        try:
            existing = getattr(self, "_shop_dialog", None)
            if isinstance(existing, tk.Toplevel) and existing.winfo_exists():
                existing.lift()
                existing.focus_force()
                return existing
            from components.shop_ui import ShopDialog
            self._shop_dialog = ShopDialog(
                self.master,
                self.game_state,
                is_dm=False,
                network_or_server=self.network,
                get_gold_callback=lambda: int((getattr(getattr(self, "active_character", None), "currency", None) or {}).get("MO", 0) or 0),
            )
            return self._shop_dialog
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire i negozi: {e}")

    def open_travel_dialog(self):
        if not self.active_character:
            self.show_toast("Nessun personaggio attivo selezionato.", toast_type="warning")
            return

        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        win.title("🧭 Diario & Modalità di Viaggio")
        win.minsize(540, 680)
        apply_modern_window_style(win)

        gs = getattr(self, "game_state", {}) or {}
        weather = gs.get("weather", "Sereno")
        pace = gs.get("travel_pace", "Normale")
        hours_today = gs.get("travel_hours_today", 0)
        terrain = gs.get("travel_terrain", "Foresta")

        # Container scrollabile per schermi a bassa risoluzione
        canvas = tk.Canvas(win, bg=BG_COLOR, highlightthickness=0)
        scrollbar = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_window, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Intestazione
        header_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        header_frame.pack(fill=tk.X, padx=14, pady=(12, 8))
        tk.Label(header_frame, text="🧭 DIARIO E MODALITÀ DI VIAGGIO", font=("Georgia", 13, "bold"),
                 bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=12, pady=(10, 2))
        tk.Label(header_frame, text="Configura l'ordine di marcia 5e, l'attività del personaggio e consuma le razioni.",
                 font=("Segoe UI", 9), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=12, pady=(0, 10))

        # Card Ambiente di Viaggio
        env_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1)
        env_frame.pack(fill=tk.X, padx=14, pady=6)
        tk.Label(env_frame, text="📍 STATO DELL'AMBIENTE & MARCIA", font=("Segoe UI", 10, "bold"),
                 bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack(anchor="w", padx=12, pady=(8, 4))
        
        env_grid = tk.Frame(env_frame, bg=SURFACE_COLOR_ALT)
        env_grid.pack(fill=tk.X, padx=12, pady=(2, 6))
        from common.i18n import translate_weather
        weather_disp = translate_weather(weather)
        cur_biome = gs.get("travel_biome", "foresta").capitalize()
        miles_today = gs.get("travel_miles_today", 0)

        tk.Label(env_grid, text=f"⛅ Clima: {weather_disp}", font=("Segoe UI", 9), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).grid(row=0, column=0, sticky="w", padx=(0, 15), pady=2)
        tk.Label(env_grid, text=f"🌲 Bioma: {terrain} ({cur_biome})", font=("Segoe UI", 9), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).grid(row=0, column=1, sticky="w", padx=15, pady=2)
        tk.Label(env_grid, text=f"🚶 Andatura: {pace}", font=("Segoe UI", 9, "bold"), bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).grid(row=1, column=0, sticky="w", padx=(0, 15), pady=2)
        
        hours_color = ACCENT_RED if hours_today > 8 else TEXT_COLOR
        hours_text = f"⏱️ Ore Marcia: {hours_today}/8h ({miles_today} mi)"
        if hours_today > 8:
            hours_text += f" (Marcia Forzata: TS COS CD {10 + (hours_today - 8)})"
        tk.Label(env_grid, text=hours_text, font=("Segoe UI", 9, "bold"), bg=SURFACE_COLOR_ALT, fg=hours_color).grid(row=1, column=1, sticky="w", padx=15, pady=2)

        # Sezione 1: Ordine di Marcia (Marching Order)
        order_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        order_frame.pack(fill=tk.X, padx=14, pady=6)
        tk.Label(order_frame, text="🛡️ ORDINE DI MARCIA (FORMAZIONE 5e)", font=("Segoe UI", 10, "bold"),
                 bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=12, pady=(8, 2))
        tk.Label(order_frame, text="Definisce chi subisce o rileva per primo imboscate e trappole lungo la marcia:",
                 font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=12, pady=(0, 6))

        order_var = tk.StringVar(value=getattr(self.active_character, "marching_order", "Centro"))
        order_options = [
            ("Avanguardia", "🛡️ Avanguardia (Prima Fila)", "In testa alla formazione. Affronta per prima nemici frontali, trappole e ostacoli."),
            ("Centro", "📜 Centro (Fila Protetta)", "Al centro del gruppo. Posizione riparata ideale per cartografi, incantatori e convalescenti."),
            ("Retroguardia", "🏹 Retroguardia (Coda)", "Chiude la fila. Protegge da accerchiamenti e imboscate alle spalle.")
        ]
        
        for val, title, desc in order_options:
            rb_f = tk.Frame(order_frame, bg=SURFACE_COLOR)
            rb_f.pack(fill=tk.X, padx=12, pady=2)
            rb = ttk.Radiobutton(rb_f, text=title, variable=order_var, value=val)
            rb.pack(anchor="w")
            tk.Label(rb_f, text=f"   └ {desc}", font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w")

        # Roster Attuale della Formazione del Party
        formation_f = tk.Frame(order_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1)
        formation_f.pack(fill=tk.X, padx=12, pady=(8, 10))
        tk.Label(formation_f, text="Schieramento Attuale del Gruppo:", font=("Segoe UI", 8, "bold"), bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack(anchor="w", padx=8, pady=(4, 2))
        
        players = gs.get("players", [])
        front_rank = [p.get("name") for p in players if p.get("marching_order") == "Avanguardia"]
        mid_rank = [p.get("name") for p in players if p.get("marching_order", "Centro") == "Centro"]
        rear_rank = [p.get("name") for p in players if p.get("marching_order") == "Retroguardia"]
        
        rank_text = f"🛡️ Avan: {', '.join(front_rank) or 'Nessuno'}  |  📜 Centro: {', '.join(mid_rank) or 'Nessuno'}  |  🏹 Retro: {', '.join(rear_rank) or 'Nessuno'}"
        tk.Label(formation_f, text=rank_text, font=("Segoe UI", 8), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR).pack(anchor="w", padx=8, pady=(0, 6))

        # Sezione 2: Attività di Viaggio (Travel Role)
        role_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        role_frame.pack(fill=tk.X, padx=14, pady=6)
        tk.Label(role_frame, text="⛺ ATTIVITÀ DURANTE IL VIAGGIO (5e)", font=("Segoe UI", 10, "bold"),
                 bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=12, pady=(8, 2))
        tk.Label(role_frame, text="Seleziona il compito a cui ti dedichi durante le ore di spostamento:",
                 font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=12, pady=(0, 6))

        role_var = tk.StringVar(value=getattr(self.active_character, "travel_role", "Nessuna"))
        role_cards = [
            ("Navigatore", "🧭 Navigatore", "Saggezza (Sopravvivenza) vs CD Terreno per evitare che il gruppo si smarrisca. (-5 con andatura Veloce)."),
            ("Sentinella", "👁️ Sentinella / All'Erta", "Usa la Percezione Passiva per scorgere pericoli ed evitare imboscate (+5 andatura Lenta, -5 andatura Veloce)."),
            ("Cacciatore", "🏹 Cacciatore / Cercatore di Cibo", "Sopravvivenza CD 15/20 per trovare cibo e acqua lungo il tragitto (non permessa a passo Veloce)."),
            ("Cartografo", "🗺️ Cartografo", "Traccia una mappa fedele del tragitto percorso; consente di tornare indietro senza perdersi."),
            ("Furtivo", "🥷 Esploratore Furtivo", "Avanza furtivamente per sorprendere nemici o passare inosservato (richiede andatura Lenta)."),
            ("Nessuna", "☕ Nessuna Attività / Riposo", "Ti rilassi, conversi o aiuti casualmente senza assumere una responsabilità primaria.")
        ]

        for val, title, desc in role_cards:
            rf = tk.Frame(role_frame, bg=SURFACE_COLOR)
            rf.pack(fill=tk.X, padx=12, pady=2)
            rb = ttk.Radiobutton(rf, text=title, variable=role_var, value=val)
            rb.pack(anchor="w")
            tk.Label(rf, text=f"   └ {desc}", font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w")

        # Sezione 3: Sostentamento & Razioni Personali
        subsist_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        subsist_frame.pack(fill=tk.X, padx=14, pady=6)
        tk.Label(subsist_frame, text="🥖 SOSTENTAMENTO & PROVVISTE NELLO ZAINO", font=("Segoe UI", 10, "bold"),
                 bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=12, pady=(8, 2))
        tk.Label(subsist_frame, text="Ogni giorno di viaggio richiede 1 Razione e 1 Otre d'Acqua per evitare lo Sfinimento.",
                 font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=12, pady=(0, 6))

        def get_ration_counts():
            food, water = 0, 0
            # Grid inventory
            for it in getattr(self.active_character, "inventory_grid", []):
                if not it: continue
                n = str(it.get("name", "")).lower()
                q = int(it.get("qty", it.get("quantity", 1)) or 1)
                if "razion" in n or "cibo" in n:
                    food += q
                elif "acqua" in n or "otre" in n:
                    water += q
            # Normal inventory list
            for it in getattr(self.active_character, "inventory", []):
                if isinstance(it, dict):
                    n = str(it.get("name", "")).lower()
                    q = int(it.get("quantity", it.get("qty", 1)) or 1)
                    if "razion" in n or "cibo" in n:
                        food += q
                    elif "acqua" in n or "otre" in n:
                        water += q
            return food, water

        food_cnt, water_cnt = get_ration_counts()
        lbl_rations_status = tk.Label(subsist_frame,
            text=f"🍞 Razioni Disponibili: {food_cnt}   |   💧 Otri d'Acqua Disponibili: {water_cnt}",
            font=("Segoe UI", 9, "bold"), bg=SURFACE_COLOR, fg=ACCENT_GOLD if (food_cnt > 0 and water_cnt > 0) else ACCENT_RED)
        lbl_rations_status.pack(anchor="w", padx=12, pady=4)

        def consume_single_ration():
            char = self.active_character
            food_deducted, water_deducted = False, False

            # Check inventory_grid
            grid = getattr(char, "inventory_grid", [])
            for idx, it in enumerate(grid):
                if not it: continue
                n = str(it.get("name", "")).lower()
                q = int(it.get("qty", it.get("quantity", 1)) or 1)
                if not food_deducted and ("razion" in n or "cibo" in n) and q > 0:
                    if q - 1 <= 0:
                        grid[idx] = None
                    else:
                        if "qty" in it: it["qty"] = q - 1
                        if "quantity" in it: it["quantity"] = q - 1
                    food_deducted = True
                elif not water_deducted and ("acqua" in n or "otre" in n) and q > 0:
                    if q - 1 <= 0:
                        grid[idx] = None
                    else:
                        if "qty" in it: it["qty"] = q - 1
                        if "quantity" in it: it["quantity"] = q - 1
                    water_deducted = True

            # Check inventory
            inv = getattr(char, "inventory", [])
            if isinstance(inv, list):
                for it in inv:
                    if isinstance(it, dict):
                        n = str(it.get("name", "")).lower()
                        q = int(it.get("quantity", it.get("qty", 1)) or 1)
                        if not food_deducted and ("razion" in n or "cibo" in n) and q > 0:
                            it["quantity"] = q - 1
                            food_deducted = True
                        elif not water_deducted and ("acqua" in n or "otre" in n) and q > 0:
                            it["quantity"] = q - 1
                            water_deducted = True
                char.inventory = [i for i in inv if not isinstance(i, dict) or int(i.get("quantity", i.get("qty", 1)) or 1) > 0]

            self.character_manager.save_characters()
            if hasattr(self, "network") and self.network.connected:
                from common.protocol import make_update_full_sheet_request
                self.network.send(make_update_full_sheet_request(char.to_dict()))

            f_now, w_now = get_ration_counts()
            lbl_rations_status.config(
                text=f"🍞 Razioni Disponibili: {f_now}   |   💧 Otri d'Acqua Disponibili: {w_now}",
                fg=ACCENT_GOLD if (f_now > 0 and w_now > 0) else ACCENT_RED
            )

            if food_deducted and water_deducted:
                self.show_toast("Hai consumato 1 razione e 1 otre d'acqua per la giornata di viaggio.", title="🍞 Sostentamento", toast_type="success")
                if hasattr(self, "send_chat_message"):
                    self.send_chat_message(f"[VIAGGIO] {char.name} ha consumato la razione e l'acqua giornaliera.")
            elif food_deducted:
                self.show_toast("Hai consumato 1 razione, ma non avevi acqua nello zaino!", title="⚠️ Razioni", toast_type="warning")
            elif water_deducted:
                self.show_toast("Hai bevuto 1 otre d'acqua, ma non avevi razioni di cibo!", title="⚠️ Razioni", toast_type="warning")
            else:
                self.show_toast("Non hai né razioni di cibo né acqua nello zaino!", title="❌ Scorte Esaurite", toast_type="danger")

        btn_consume = ttk.Button(subsist_frame, text="🥖 Consuma Razione e Acqua Giornaliera", command=consume_single_ration, style="Info.TButton")
        btn_consume.pack(anchor="w", padx=12, pady=(4, 10))

        # Sezione 3: Turni di Guardia Notturna (Night Watch Shifts)
        watch_frame = tk.Frame(scrollable_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        watch_frame.pack(fill=tk.X, padx=14, pady=6)
        tk.Label(watch_frame, text="🏕️ TURNI DI GUARDIA NOTTURNA (ACCAMPAMENTO 5e)", font=("Segoe UI", 10, "bold"),
                 bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=12, pady=(8, 2))
        tk.Label(watch_frame, text="Configura chi veglia sul campo durante le 8 ore di Riposo Lungo:",
                 font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=12, pady=(0, 6))

        cur_shifts = dict(gs.get("camp_watch_shifts", {}))
        shift_descriptions = [
            (1, "Turno 1 (22:00-00:00: Prima Notte)"),
            (2, "Turno 2 (00:00-02:00: Mezzanotte)"),
            (3, "Turno 3 (02:00-04:00: Cuore della Notte)"),
            (4, "Turno 4 (04:00-06:00: Alba)")
        ]
        
        watch_table = tk.Frame(watch_frame, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1)
        watch_table.pack(fill=tk.X, padx=12, pady=(2, 8))

        my_name = self.active_character.name
        for s_num, s_desc in shift_descriptions:
            row_s = tk.Frame(watch_table, bg=SURFACE_COLOR_ALT)
            row_s.pack(fill=tk.X, padx=8, pady=3)
            assigned_to = cur_shifts.get(s_num) or cur_shifts.get(str(s_num)) or "Nessuno"
            tk.Label(row_s, text=f"⏰ {s_desc}:", font=("Segoe UI", 8, "bold"), bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, width=32, anchor="w").pack(side=tk.LEFT)
            assigned_color = ACCENT_GOLD if assigned_to != "Nessuno" else TEXT_MUTED
            tk.Label(row_s, text=f"👤 {assigned_to}", font=("Segoe UI", 8), bg=SURFACE_COLOR_ALT, fg=assigned_color, width=16, anchor="w").pack(side=tk.LEFT)

            def make_toggle_watch(sn=s_num, curr=assigned_to):
                def _toggle():
                    if curr == my_name:
                        cur_shifts[str(sn)] = "Nessuno"
                        self.show_toast(f"Hai abbandonato il Turno {sn} di guardia.", title="🏕️ Turno Rimosso", toast_type="secondary")
                    else:
                        cur_shifts[str(sn)] = my_name
                        self.show_toast(f"Ti sei candidato per il Turno {sn} di guardia notturna!", title="🏕️ Turno Assegnato", toast_type="success")
                    if hasattr(self, "network") and self.network.connected:
                        self.network.send(make_set_watch_shifts_request(cur_shifts, gs.get("camp_has_campfire", True)))
                    win.destroy()
                return _toggle

            btn_txt = "Abbandona" if assigned_to == my_name else "Fai la Guardia"
            btn_style = "Danger.TButton" if assigned_to == my_name else "Primary.TButton"
            ttk.Button(row_s, text=btn_txt, command=make_toggle_watch(s_num, assigned_to), style=btn_style).pack(side=tk.RIGHT, padx=4)

        # Barra dei Bottoni Inferiore
        btn_bar = tk.Frame(scrollable_frame, bg=BG_COLOR)
        btn_bar.pack(fill=tk.X, padx=14, pady=16)

        def submit():
            chosen_role = role_var.get()
            chosen_order = order_var.get()
            self.active_character.travel_role = chosen_role
            self.active_character.marching_order = chosen_order
            self.character_manager.save_characters()
            
            if hasattr(self, "network") and self.network.connected:
                self.network.send(make_set_travel_role_request(chosen_role, chosen_order))
                self.network.send(make_update_full_sheet_request(self.active_character.to_dict()))

            self.show_toast(f"Ordine [{chosen_order}] e Ruolo '{chosen_role}' salvati!", title="🧭 Viaggio Aggiornato", toast_type="success")
            win.destroy()

        ttk.Button(btn_bar, text="💾 Salva & Notifica Master", command=submit, style="Success.TButton").pack(side=tk.RIGHT, padx=4)
        ttk.Button(btn_bar, text="Annulla", command=win.destroy).pack(side=tk.RIGHT, padx=4)

    def open_manuals_dialog(self, initial_query=""):
        try:
            from client.manuals_ui import ManualsDialog
            def on_share(text):
                if hasattr(self, "send_chat_message"):
                    self.send_chat_message(text)
            ManualsDialog(self.master, share_callback=on_share, initial_query=initial_query)
        except Exception as e:
            from common.messagebox import messagebox
            messagebox.showerror("Errore", f"Impossibile aprire i manuali: {e}")

    def toggle_ruler_mode(self):
        will_activate = not getattr(self.map_canvas, "ruler_mode", False)
        if will_activate:
            self._deactivate_all_map_tools(except_tool="ruler")
        active = self.map_canvas.toggle_ruler_mode()
        style = "ToolActive.TButton" if active else "Tool.TButton"
        if hasattr(self, 'measure_btn') and self.measure_btn:
            self.measure_btn.configure(style=style)
        if hasattr(self, 'btn_hud_ruler') and self.btn_hud_ruler:
            self.btn_hud_ruler.configure(style="HudGold.TButton" if active else "Hud.TButton")
        msg = "Righello attivato: clicca due punti o trascina col tasto destro sulla mappa per misurare." if active else "Righello disattivato."
        self.show_toast(msg, title="📏 Righello", toast_type="info" if active else "secondary")
        return active

    def open_locked_door_dialog(self, door, clicked_hex):
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        door_name = door.get("name", "Porta")
        win.title(f"Interazione: {door_name} (Serrata)")
        win.minsize(460, 520)
        from common.theme import apply_modern_window_style
        apply_modern_window_style(win)

        hdr_f = tk.Frame(win, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        hdr_f.pack(fill=tk.X, padx=12, pady=(12, 6))
        tk.Label(hdr_f, text=f"🔒 {door_name} (Coordinate: {clicked_hex.q}, {clicked_hex.r})", font=("Segoe UI", 12, "bold"), bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(anchor="w", padx=10, pady=(8, 2))
        tk.Label(hdr_f, text="La serratura è bloccata. Scegli come tentare di aprirla (Regole D&D 5e):", font=("Segoe UI", 9), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(anchor="w", padx=10, pady=(0, 8))

        char = getattr(self, "active_character", None)
        dex_mod = 0
        str_mod = 0
        pb = 2
        has_tools = False
        tools_prof = False
        tools_expertise = False
        ath_prof = False
        ath_expertise = False
        slot2_count = 0
        keys_in_bag = []

        if char:
            if hasattr(char, "get_modifier"):
                dex_mod = char.get_modifier("DES")
                str_mod = char.get_modifier("FOR")
            else:
                attrs = getattr(char, "attributes", {})
                dex_val = attrs.get("DES", attrs.get("DEX", 10))
                try: dex_mod = (int(dex_val) - 10) // 2
                except Exception: dex_mod = 0

                str_val = attrs.get("FOR", attrs.get("STR", 10))
                try: str_mod = (int(str_val) - 10) // 2
                except Exception: str_mod = 0

            lvl = getattr(char, "level", 1) or 1
            pb = getattr(char, "proficiency_bonus", None) or (2 + max(0, (int(lvl) - 1) // 4))

            inv_items = (getattr(char, "inventory_grid", []) or []) + (getattr(char, "inventory", []) or [])
            for it in inv_items:
                if it and isinstance(it, dict):
                    iname = str(it.get("name", "")).lower()
                    if any(k in iname for k in ["arnesi da scasso", "thieves' tools", "attrezzi da scasso", "lockpick", "arnesi"]):
                        has_tools = True
                    if any(k in iname for k in ["chiave", "key"]):
                        keys_in_bag.append(it.get("name"))

            c_cls = str(getattr(char, "char_class", "")).lower()
            if any(k in c_cls for k in ["ladro", "rogue"]):
                tools_prof = True
                has_tools = True
                if int(lvl) >= 1:
                    feats = str(getattr(char, "features", "")).lower()
                    if "maestria" in feats or "expertise" in feats or "scasso" in feats:
                        tools_expertise = True

            skills = getattr(char, "skills", {}) or {}
            sk_tools = skills.get("Arnesi da Scasso", skills.get("Thieves' Tools", 0))
            if sk_tools == 2:
                tools_expertise = True
                tools_prof = True
            elif sk_tools == 1:
                tools_prof = True

            ath = skills.get("Atletica", skills.get("Athletics", 0))
            if ath == 2:
                ath_expertise = True
            elif ath == 1:
                ath_prof = True

            slots = getattr(char, "spell_slots", {}) or {}
            if "2" in slots and isinstance(slots["2"], dict):
                slot2_count = slots["2"].get("current", 0)

        content_f = tk.Frame(win, bg=BG_COLOR)
        content_f.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

        # 1. Card Scasso (Arnesi da Scasso)
        c1 = tk.Frame(content_f, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        c1.pack(fill=tk.X, pady=4)
        c1_top = tk.Frame(c1, bg=SURFACE_COLOR)
        c1_top.pack(fill=tk.X, padx=10, pady=(6, 2))
        tk.Label(c1_top, text="🗝️ Scassina Serratura (Destrezza + Arnesi)", font=("Segoe UI", 10, "bold"), bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT)
        
        lock_bonus = dex_mod + (2 * pb if tools_expertise else (pb if tools_prof else 0))
        bonus_str = f"+{lock_bonus}" if lock_bonus >= 0 else str(lock_bonus)
        detail_prof = "Maestria (+{})".format(2*pb) if tools_expertise else ("Competente (+{})".format(pb) if tools_prof else "Non competente")
        tk.Label(c1_top, text=f"Bonus: {bonus_str}", font=("Segoe UI", 10, "bold"), bg=SURFACE_COLOR, fg="#10B981").pack(side=tk.RIGHT)

        c1_sub = tk.Frame(c1, bg=SURFACE_COLOR)
        c1_sub.pack(fill=tk.X, padx=10, pady=(0, 6))
        tools_status = "✔️ Arnesi presenti" if has_tools else "⚠️ Nessun arnese rilevato"
        tk.Label(c1_sub, text=f"{tools_status} • DES ({'+' if dex_mod>=0 else ''}{dex_mod}) • {detail_prof}", font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT)

        def do_lockpick():
            from common.protocol import make_toggle_door_request
            self.network.send(make_toggle_door_request(clicked_hex.q, clicked_hex.r, method="lockpick"))
            win.destroy()

        ttk.Button(c1_sub, text="Tenta lo Scasso", command=do_lockpick, style='Success.TButton').pack(side=tk.RIGHT, padx=4)

        # 2. Card Sfondare (Forza / Atletica)
        c2 = tk.Frame(content_f, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        c2.pack(fill=tk.X, pady=4)
        c2_top = tk.Frame(c2, bg=SURFACE_COLOR)
        c2_top.pack(fill=tk.X, padx=10, pady=(6, 2))
        tk.Label(c2_top, text="🔨 Sfonda la Porta (Forza / Atletica)", font=("Segoe UI", 10, "bold"), bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT)

        break_bonus = str_mod + (2 * pb if ath_expertise else (pb if ath_prof else 0))
        b_bonus_str = f"+{break_bonus}" if break_bonus >= 0 else str(break_bonus)
        ath_detail = "Atletica Maestria" if ath_expertise else ("Atletica Competente" if ath_prof else "Solo Forza")
        tk.Label(c2_top, text=f"Bonus: {b_bonus_str}", font=("Segoe UI", 10, "bold"), bg=SURFACE_COLOR, fg="#F59E0B").pack(side=tk.RIGHT)

        c2_sub = tk.Frame(c2, bg=SURFACE_COLOR)
        c2_sub.pack(fill=tk.X, padx=10, pady=(0, 6))
        tk.Label(c2_sub, text=f"📢 Causa forte boato! • FOR ({'+' if str_mod>=0 else ''}{str_mod}) • {ath_detail}", font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT)

        def do_break():
            from common.protocol import make_toggle_door_request
            self.network.send(make_toggle_door_request(clicked_hex.q, clicked_hex.r, method="break"))
            win.destroy()

        ttk.Button(c2_sub, text="Sfonda Porta", command=do_break, style='Warning.TButton').pack(side=tk.RIGHT, padx=4)

        # 3. Card Incantesimo Scassinare (Knock)
        c3 = tk.Frame(content_f, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        c3.pack(fill=tk.X, pady=4)
        c3_top = tk.Frame(c3, bg=SURFACE_COLOR)
        c3_top.pack(fill=tk.X, padx=10, pady=(6, 2))
        tk.Label(c3_top, text="🪄 Incantesimo Scassinare (Knock - Liv 2)", font=("Segoe UI", 10, "bold"), bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT)
        slot_lbl_color = "#3B82F6" if slot2_count > 0 else TEXT_MUTED
        tk.Label(c3_top, text=f"Slot 2°: {slot2_count}", font=("Segoe UI", 9, "bold"), bg=SURFACE_COLOR, fg=slot_lbl_color).pack(side=tk.RIGHT)

        c3_sub = tk.Frame(c3, bg=SURFACE_COLOR)
        c3_sub.pack(fill=tk.X, padx=10, pady=(0, 6))
        tk.Label(c3_sub, text="🔔 Apre all'istante • Echeggia fino a 90 metri (300 ft)", font=("Segoe UI", 8), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT)

        def do_knock():
            from common.protocol import make_toggle_door_request
            self.network.send(make_toggle_door_request(clicked_hex.q, clicked_hex.r, method="knock"))
            win.destroy()

        knock_btn = ttk.Button(c3_sub, text="Lancia Knock", command=do_knock, style='Primary.TButton')
        knock_btn.pack(side=tk.RIGHT, padx=4)
        if slot2_count <= 0 and not any("scassinare" in str(sp.get("name", "")).lower() or "knock" in str(sp.get("name", "")).lower() for sp in (getattr(char, "spellbook", []) or [])):
            knock_btn.config(state="disabled")

        # 4. Card Usa Chiave
        c4 = tk.Frame(content_f, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        c4.pack(fill=tk.X, pady=4)
        c4_top = tk.Frame(c4, bg=SURFACE_COLOR)
        c4_top.pack(fill=tk.X, padx=10, pady=(6, 2))
        tk.Label(c4_top, text="🔑 Usa una Chiave dall'Inventario", font=("Segoe UI", 10, "bold"), bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT)

        c4_sub = tk.Frame(c4, bg=SURFACE_COLOR)
        c4_sub.pack(fill=tk.X, padx=10, pady=(0, 6))
        if keys_in_bag:
            key_var = tk.StringVar(value=keys_in_bag[0])
            key_combo = ttk.Combobox(c4_sub, textvariable=key_var, values=keys_in_bag, state="readonly", width=18)
            key_combo.pack(side=tk.LEFT, padx=(0, 6))

            def do_key():
                from common.protocol import make_toggle_door_request
                self.network.send(make_toggle_door_request(clicked_hex.q, clicked_hex.r, method="key", key_item=key_var.get()))
                win.destroy()

            ttk.Button(c4_sub, text="Inserisci Chiave", command=do_key, style='Info.TButton').pack(side=tk.RIGHT, padx=4)
        else:
            tk.Label(c4_sub, text="Nessuna chiave identificata nell'inventario.", font=("Segoe UI", 8, "italic"), bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT)

        btn_close = ttk.Button(win, text="Annulla / Non Interagire", command=win.destroy, style='Secondary.TButton')
        btn_close.pack(pady=8)

    def open_aoe_dialog(self):
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        win.title(_t("aoe_client_dialog_title", default="Lancia Incantesimo / AoE"))
        win.minsize(300, 250)
        apply_modern_window_style(win)
        
        ttk.Label(win, text=_t("aoe_shape", default="Forma Area:")).pack(pady=5)
        type_var = tk.StringVar(value="sfera")
        frame_radio = ttk.Frame(win)
        frame_radio.pack()
        ttk.Radiobutton(frame_radio, text=_t("aoe_sphere", default="Sfera"), variable=type_var, value="sfera").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(frame_radio, text=_t("aoe_cube", default="Cubo"), variable=type_var, value="cubo").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(frame_radio, text=_t("aoe_cone", default="Cono"), variable=type_var, value="cono").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(frame_radio, text=_t("aoe_line", default="Linea"), variable=type_var, value="linea").pack(side=tk.LEFT, padx=3)
        
        ttk.Label(win, text=_t("aoe_size_hexes", default="Raggio / Lunghezza (esagoni):")).pack(pady=5)
        size_entry = ttk.Entry(win, width=10)
        size_entry.insert(0, "3")
        size_entry.pack()
        
        ttk.Label(win, text=_t("aoe_color", default="Colore:")).pack(pady=5)
        color_var = tk.StringVar(value="red")
        color_frame = ttk.Frame(win)
        color_frame.pack()
        colors = [
            (_t("color_red", default="Rosso"), "red"),
            (_t("color_blue", default="Blu"), "blue"),
            (_t("color_green", default="Verde"), "green"),
            (_t("color_yellow", default="Giallo"), "yellow"),
            (_t("color_purple", default="Viola"), "purple")
        ]
        for cname, cval in colors:
            ttk.Radiobutton(color_frame, text=cname, variable=color_var, value=cval).pack(side=tk.LEFT)
            
        ttk.Separator(win, orient="horizontal").pack(fill="x", pady=10)
        
        req_save_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(win, text=_t("aoe_save_auto_damage", default="Richiede Tiro Salvezza (Danni Automatici)"), variable=req_save_var).pack(pady=2)
        
        save_frame = ttk.Frame(win)
        save_frame.pack(pady=5)
        
        ttk.Label(save_frame, text="Stat:").grid(row=0, column=0, padx=2)
        stat_var = tk.StringVar(value="DES")
        ttk.Combobox(save_frame, textvariable=stat_var, values=["FOR", "DES", "COS", "INT", "SAG", "CAR"], width=5).grid(row=0, column=1, padx=2)
        
        ttk.Label(save_frame, text=_t("aoe_dc", default="CD:")).grid(row=0, column=2, padx=2)
        dc_entry = ttk.Entry(save_frame, width=5)
        dc_entry.insert(0, "15")
        dc_entry.grid(row=0, column=3, padx=2)
        
        ttk.Label(save_frame, text=_t("aoe_damage", default="Danni:")).grid(row=1, column=0, padx=2, pady=5)
        dmg_entry = ttk.Entry(save_frame, width=8)
        dmg_entry.insert(0, "8d6")
        dmg_entry.grid(row=1, column=1, padx=2, pady=5)
        
        half_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(save_frame, text=_t("aoe_half_damage", default="Dimezza Danni"), variable=half_var).grid(row=1, column=2, columnspan=2, padx=2)

        ttk.Label(win, text=_t("aoe_consume_slot", default="Consuma Slot Incantesimo:")).pack(pady=(6, 2))
        slot_frame = ttk.Frame(win)
        slot_frame.pack(pady=(0, 5))
        
        slot_combo_values = [_t("aoe_no_slot", default="0 - Nessuno / Trucchetto")]
        char_slots = getattr(self.active_character, "spell_slots", {}) if self.active_character else {}
        for lvl_str in sorted([str(i) for i in range(1, 10)], key=int):
            if isinstance(char_slots, dict) and lvl_str in char_slots:
                info = char_slots[lvl_str]
                cur = info.get("current", 0)
                mx = info.get("max", 0)
                slot_combo_values.append(_t("aoe_slot_lvl", lvl=lvl_str, cur=cur, mx=mx, default=f"{lvl_str} - Slot Livello {lvl_str} ({cur}/{mx} disp)"))
            else:
                slot_combo_values.append(f"{lvl_str} - Slot Livello {lvl_str}")
        
        slot_combo = ttk.Combobox(slot_frame, values=slot_combo_values, state="readonly", width=25)
        slot_combo.current(0)
        slot_combo.pack()
            
        def submit():
            try:
                sz = int(size_entry.get())
            except (ValueError, TypeError):
                sz = 3
            self._deactivate_all_map_tools(except_tool="aoe")
            self.aoe_mode = True
            if hasattr(self, "aoe_button"):
                self.aoe_button.configure(style="ToolActive.TButton")
            if getattr(self, "map_canvas", None):
                try: self.map_canvas.config(cursor="tcross")
                except Exception: pass
            dc = 10
            if req_save_var.get():
                try: dc = int(dc_entry.get())
                except (ValueError, TypeError): dc = 10
                
            sel_slot = slot_combo.get().split(" - ")[0].strip()
            self.aoe_params = {
                "type": type_var.get(), "size": sz, "color": color_var.get(),
                "req_save": req_save_var.get(), "stat": stat_var.get(), "dc": dc,
                "dmg": dmg_entry.get(), "half": half_var.get(),
                "slot_level": sel_slot
            }
            if getattr(self, "map_canvas", None):
                p_pos = self.players_data.get(self.name, {}).get("position", [0, 0]) if isinstance(getattr(self, "players_data", None), dict) else [0, 0]
                self.map_canvas.aoe_preview_params = {
                    "type": type_var.get(), "size": sz, "color": color_var.get(), "origin": p_pos
                }
                self.map_canvas._draw_aoe_preview()
            if getattr(self, "stats_overlay_visible", False):
                self.hide_stats_overlay(save=True)
            self.show_toast(_t("aoe_click_map_prompt", default="Clicca sulla mappa per confermare il bersaglio / centro dell'area d'effetto."), title="💥 AoE", toast_type="info")
            win.destroy()
            
        def resolve_existing_aoe():
            stat = stat_var.get()
            try: dc = int(dc_entry.get())
            except (ValueError, TypeError): dc = 13
            dmg = dmg_entry.get().strip() or "8d6"
            half = half_var.get()
            self.network.send(make_resolve_aoe_request(0, stat, dc, dmg, half))
            self.show_toast("Risoluzione TS e danni inviata al server!", title="⚡ Risolvi AoE", toast_type="info")
            win.destroy()

        btn_box = ttk.Frame(win)
        btn_box.pack(pady=10)
        ttk.Button(btn_box, text=_t("btn_prepare_cast", default="Prepara Lancio"), command=submit, style="Primary.TButton").pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_box, text="⚡ Risolvi TS/Danni su Bersagli", command=resolve_existing_aoe, style="Gold.TButton").pack(side=tk.LEFT, padx=4)

    def request_long_rest(self):
        if not self.is_connected: return
        self.network.send({"type": "LONG_REST_REQUEST", "data": {}})

    def request_move(self, clicked_hex):
        """Invia una richiesta di movimento al server quando il giocatore clicca su un esagono."""
        if not self.is_connected: return
        self.network.send(make_move_request(clicked_hex.q, clicked_hex.r))

    def connect_to_server(self):
        if self.is_connected: return
        
        login_dialog = LoginDialog(self.master, self.character_manager, initial_character=self.active_character)
        self.master.wait_window(login_dialog)
        
        if not login_dialog.result: return
        
        server_ip, char = login_dialog.result
        session_password = getattr(login_dialog, "session_password", "")
        self.perform_connect(server_ip, char, password=session_password)

    def _get_conn_pill_tooltip(self):
        if getattr(self, "_is_connecting", False):
            return "Connessione in corso... Clicca per annullare"
        if self.is_connected:
            last_ip = getattr(self, "last_server_ip", "") or "server"
            return f"Connesso a {last_ip} — Clicca per disconnetterti"
        if getattr(self, "last_server_ip", None) and self.active_character:
            return f"Disconnesso — Clicca per riconnetterti a {self.last_server_ip}"
        return "Disconnesso — Clicca per connetterti al server"

    def _sync_connection_status_ui(self, state: str, detail: str = ""):
        """Sincronizza barra controlli, header sidebar e HUD flottante sullo stato rete."""
        if state == "connected":
            label_txt = f"Stato: Connesso a {detail}" if detail else _t("status_connected")
            if hasattr(self, "status_label"):
                self.status_label.config(text=label_txt, style="Success.TLabel")
            if hasattr(self, "btn_quick_connect"):
                self.btn_quick_connect.pack_forget()
            if hasattr(self, "hdr_conn_badge"):
                self.hdr_conn_badge.config(text="● Online", fg=ACCENT_GREEN)
            if hasattr(self, "hdr_conn_btn"):
                self.hdr_conn_btn.config(text="🔌", fg=ACCENT_GREEN)
            if hasattr(self, "hud_conn_btn"):
                self.hud_conn_btn.config(text="🟢")
        elif state == "connecting":
            label_txt = f"Connessione a {detail}..." if detail else "Connessione in corso..."
            if hasattr(self, "status_label"):
                self.status_label.config(text=label_txt, style="Info.TLabel")
            if hasattr(self, "btn_quick_connect"):
                self.btn_quick_connect.pack(side=tk.RIGHT, padx=2)
                self.btn_quick_connect.config(text="✖ Annulla", command=self.cancel_connect_attempt)
            if hasattr(self, "hdr_conn_badge"):
                self.hdr_conn_badge.config(text="◌ Connessione...", fg=ACCENT_GOLD)
            if hasattr(self, "hdr_conn_btn"):
                self.hdr_conn_btn.config(text="✖", fg=ACCENT_GOLD)
            if hasattr(self, "hud_conn_btn"):
                self.hud_conn_btn.config(text="🟡")
        else:
            label_txt = detail or _t("status_disconnected")
            if hasattr(self, "status_label"):
                self.status_label.config(text=label_txt, style="Danger.TLabel")
            if hasattr(self, "btn_quick_connect"):
                self.btn_quick_connect.config(text="🔗 Connetti", command=self.connect_to_server)
                self.btn_quick_connect.pack(side=tk.RIGHT, padx=2)
            if hasattr(self, "hdr_conn_badge"):
                self.hdr_conn_badge.config(text="● Offline", fg=ACCENT_RED)
            if hasattr(self, "hdr_conn_btn"):
                self.hdr_conn_btn.config(text="🔄", fg=TEXT_COLOR)
            if hasattr(self, "hud_conn_btn"):
                self.hud_conn_btn.config(text="🔴")

    def _on_conn_pill_click(self):
        if getattr(self, "_is_connecting", False):
            self.cancel_connect_attempt()
            return
        if self.is_connected:
            if messagebox.askyesno("Disconnessione", "Vuoi disconnetterti dal server?"):
                self.disconnect()
                self.handle_disconnection(silent=True)
            return
        self.reconnect_to_server()

    def cancel_connect_attempt(self):
        self._is_connecting = False
        self.session_player_name = None
        self.session_character_id = None
        self.controlled_entity_name = getattr(self.active_character, "name", None) or self.name
        if hasattr(self, "network") and hasattr(self.network, "cancel_pending_connect"):
            self.network.cancel_pending_connect()
        self._sync_connection_status_ui("disconnected", _t("status_disconnected"))

    def _finalize_connect_success(self, host: str, port: int, server_ip: str):
        self._is_connecting = False
        self.is_connected = True
        self.last_server_ip = server_ip
        self.session_player_name = self.name
        self.session_character_id = getattr(self.active_character, "id", None) if self.active_character else None
        self.controlled_entity_name = self.name
        if hasattr(self, "active_character_combo") and self.name:
            self.active_character_combo["values"] = [self.name]
        if hasattr(self, "active_character_var") and self.name:
            self.active_character_var.set(self.name)

        # Start Voice Client
        try:
            if self.voice_client:
                try: self.voice_client.stop()
                except Exception: pass
            self.voice_client = VoiceClient(host, 53912)
            self.voice_client.start()
        except Exception as ve:
            print(f"[Client] Avviso VoiceClient: {ve}")

        char_to_send = self.active_character
        last_pos = getattr(char_to_send, "last_position", None) if char_to_send else None
        pw = getattr(self, "session_password", "") or None
        known_hashes = list(self._get_asset_cache().keys()) if hasattr(self, "_get_asset_cache") else None
        self.network.send(make_join(self.name, last_pos, password=pw, known_asset_hashes=known_hashes))
        if char_to_send:
            self.network.send(make_update_stats_request(char_to_send.hp_current, char_to_send.hp_max, char_to_send.initiative, getattr(char_to_send, "conditions", [])))
            self.network.send(make_update_full_sheet_request(char_to_send.to_dict()))
            char_info = f" (Lv.{char_to_send.level} {char_to_send.char_class})"
        else:
            char_info = ""

        self.log_to_chat(f"Connesso a {host}:{port} come {self.name}{char_info}.", "Globale", sender="Sistema", color="#2ECC71")
        self.master.title(f"D&D Client - {self.name}")
        self._sync_connection_status_ui("connected", f"{host}:{port}")
        if hasattr(self, 'voice_status_lbl'):
            self.voice_status_lbl.config(text="🟢 Voice: Connesso", fg=ACCENT_GREEN)
        self.set_controls_state(tk.NORMAL)
        self.update_hero_summary_card()
        if self.active_character and hasattr(self, 'hotbar_buttons') and hasattr(self.active_character, 'hotbar') and isinstance(self.active_character.hotbar, list):
            for i in range(min(10, len(self.active_character.hotbar))):
                cmd = self.active_character.hotbar[i]
                btn_style = "HotbarAssigned.TButton" if cmd else "Hotbar.TButton"
                self.hotbar_buttons[i].config(text=cmd[:10] if cmd else f"{i+1}", style=btn_style)
        if hasattr(self, "show_toast"):
            self.show_toast(f"Connesso a {host}:{port}!", title="Connessione Riuscita", toast_type="success")

    def _finalize_connect_error(self, host: str, port: int, err_text: str):
        self._is_connecting = False
        self.is_connected = False
        self.session_player_name = None
        self.session_character_id = None
        self.controlled_entity_name = getattr(self.active_character, "name", None) or self.name
        self._sync_connection_status_ui("disconnected", _t("status_disconnected"))
        self.set_controls_state(tk.DISABLED)
        messagebox.showerror(
            "Errore di Connessione",
            f"Impossibile connettersi a {host}:{port}.\n\nAssicurati che il server del Dungeon Master sia avviato e raggiungibile.\n\nDettagli: {err_text}",
        )

    def perform_connect(self, server_ip: str, char=None, password=None, async_connect=None):
        """Esegue la connessione al server specificato con il personaggio selezionato."""
        if not server_ip:
            return
        if ClientGUI._is_session_identity_locked(self):
            bound = ClientGUI._get_bound_session_name(self) or ""
            attempted = getattr(char, "name", None) or bound
            ClientGUI._notify_character_switch_blocked(self, attempted, bound)
            return
        if password is not None:
            self.session_password = str(password).strip()
        if char:
            self.name = char.name
            self.active_character = char
            self.controlled_entity_name = char.name
            if hasattr(self, 'active_character_var'):
                self.active_character_var.set(self.name)

        host = server_ip.strip()
        port = 5000
        if ":" in host:
            parts = host.split(":", 1)
            host = parts[0].strip()
            try:
                port = int(parts[1].strip())
            except ValueError:
                port = 5000

        from client.network import ClientNetwork as _RealClientNetwork
        use_async = isinstance(self.network, _RealClientNetwork) if async_connect is None else bool(async_connect)
        if use_async and hasattr(self.network, "connect_async"):
            self._is_connecting = True
            self.session_player_name = self.name
            self.session_character_id = getattr(self.active_character, "id", None) if self.active_character else None
            self.controlled_entity_name = self.name
            if hasattr(self, "active_character_combo") and self.name:
                self.active_character_combo["values"] = [self.name]
            self._sync_connection_status_ui("connecting", f"{host}:{port}")

            def _on_ok():
                if not getattr(self, "_is_closing", False):
                    self.gui_queue.put({"type": "_CONNECT_OK", "data": {"host": host, "port": port, "server_ip": server_ip}})

            def _on_err(exc):
                if not getattr(self, "_is_closing", False):
                    self.gui_queue.put({"type": "_CONNECT_ERR", "data": {"host": host, "port": port, "error": str(exc)}})

            self.network.connect_async(host, port, on_success=_on_ok, on_error=_on_err)
            return

        try:
            self.network.connect(host, port)
            self._finalize_connect_success(host, port, server_ip)
        except Exception as e:
            self._finalize_connect_error(host, port, str(e))

    def reconnect_to_server(self):
        if self.is_connected:
            messagebox.showinfo("Connesso", "Sei già connesso al server.")
            return
        last_ip = getattr(self, "last_server_ip", None)
        if not last_ip or not self.active_character:
            self.connect_to_server()
            return
        self.perform_connect(last_ip, self.active_character)

    def process_queue(self):
        if getattr(self, "_is_closing", False) or not hasattr(self, "master"):
            return
        try:
            if not self.master.winfo_exists():
                return
        except Exception:
            return

        try:
            while True:
                try:
                    msg = self.gui_queue.get_nowait()
                except queue.Empty:
                    break
                if isinstance(msg, dict) and msg.get("type") == "DISCONNECTED":
                    self.handle_disconnection()
                    continue
                if isinstance(msg, dict) and msg.get("type") == "_CONNECT_OK":
                    d = msg.get("data") or {}
                    self._finalize_connect_success(d.get("host", ""), int(d.get("port", 5000)), d.get("server_ip", ""))
                    continue
                if isinstance(msg, dict) and msg.get("type") == "_CONNECT_ERR":
                    d = msg.get("data") or {}
                    self._finalize_connect_error(d.get("host", ""), int(d.get("port", 5000)), d.get("error", ""))
                    continue
                try:
                    self.handle_server_message(msg)
                except Exception as e:
                    print(f"[CLIENT] Errore elaborazione messaggio: {e}")
        finally:
            if not getattr(self, "_is_closing", False) and hasattr(self, "master"):
                self._process_queue_job = safe_after(self.master, 100, self.process_queue)

    def redraw_map_and_players(self):
        # Pass the full players_data so UI components can access position, conditions, etc.
        players_info = {}
        for name, data in self.players_data.items():
            if data.get("is_hidden", False) and name != self.name:
                continue
            players_info[name] = data
            
        turn_name = ""
        if getattr(self, "combat_active", False):
            turn_name = self.game_state.get("turn_player_name", "") if self.game_state else ""
            if not turn_name:
                combatants = [p for p in self.players_data.values() if p.get('in_combat', True)]
                if 0 <= getattr(self, "turn_index", 0) < len(combatants):
                    turn_name = combatants[self.turn_index].get('name', '')
        
        time_hour = self.game_state.get("time_hour", 12) if self.game_state else 12
        time_minute = self.game_state.get("time_minute", 0) if self.game_state else 0
        weather = self.game_state.get("weather", "Sereno") if self.game_state else "Sereno"
        combat_active = self.combat_active
        combat_order = [p["name"] for p in self.players_data.values() if p.get("in_combat", True)] if combat_active else []
        
        round_number = getattr(self, "round_number", 1)
        auto_day_night = True
        if self.game_state and isinstance(self.game_state.get("automation_settings"), dict):
            auto_day_night = self.game_state["automation_settings"].get("auto_day_night_cycle", True)
        elif hasattr(self, "automation_settings") and isinstance(self.automation_settings, dict):
            auto_day_night = self.automation_settings.get("auto_day_night_cycle", True)

        self.map_canvas.update_data(
            self.local_map_data, 
            players_info, 
            self.name, 
            turn_player_name=turn_name, 
            aoes_data=getattr(self, "aoes_data", []),
            time_hour=time_hour,
            weather=weather,
            combat_active=combat_active,
            combat_order=combat_order,
            round_number=round_number,
            time_minute=time_minute,
            auto_day_night=auto_day_night
        )

    def handle_map_data_update(self, data):
        self.local_map_data = ClientGUI._resolve_cached_map_assets(self, data.get("map"))
        ClientGUI._maybe_request_asset_resync(self)
        self.redraw_map_and_players()
        
    def _sync_open_sheet_combat_state(self):
        in_combat = bool(getattr(self, "combat_active", False))
        for _holder in (
            getattr(self, "stats_sheet_frame", None),
            getattr(self, "stats_detached_window", None),
            getattr(getattr(self, "stats_detached_window", None), "_sheet_frame_internal", None),
            getattr(self, "stats_window", None),
        ):
            if _holder is not None:
                try:
                    _holder.combat_active = in_combat
                except Exception:
                    pass

    def handle_combat_state_update(self, data):
        was_combat = getattr(self, "combat_active", False)
        self.combat_active = data.get("combat_active", False)
        ClientGUI._sync_open_sheet_combat_state(self)
        self.turn_index = data.get("turn_index", 0)
        self.round_number = data.get("round_number", 1)
        self.aoes_data = data.get("active_aoes", [])
        turn_player_name = data.get("turn_player_name")
        resolved_turn_name = turn_player_name or ""

        was_my_turn = getattr(self, "_is_my_turn", False)
        is_my_turn = False
        if self.combat_active:
            if turn_player_name:
                is_my_turn = (turn_player_name == self.name)
            else:
                combatants = [p for p in self.players_data.values() if p.get('in_combat', True)]
                combatants.sort(key=lambda x: x.get('initiative', 0), reverse=True)
                if 0 <= self.turn_index < len(combatants):
                    resolved_turn_name = combatants[self.turn_index].get('name', '') or ""
                    is_my_turn = (resolved_turn_name == self.name)
        self.turn_player_name = resolved_turn_name if self.combat_active else ""

        self._is_my_turn = is_my_turn
        if not self.combat_active and was_combat:
            self.help_targeting_mode = False
            self.reset_turn_resources()

        if is_my_turn:
            if hasattr(self, 'end_turn_btn'):
                self.end_turn_btn.pack(fill=tk.X, pady=2, before=self.combat_btn)
            if not was_my_turn:
                self.reset_turn_resources()
                self.show_turn_banner()
                if self.active_character and getattr(self.active_character, "hp_current", 1) == 0:
                    conds = getattr(self.active_character, "conditions", [])
                    if "Morto" not in conds and "Stabilizzato" not in conds:
                        self.prompt_death_save()
        else:
            if hasattr(self, 'end_turn_btn'):
                self.end_turn_btn.pack_forget()

        self.update_action_economy_ui()
        self.update_player_listbox()
        self.redraw_map_and_players()

    def handle_game_state(self, data):
        was_combat = getattr(self, "combat_active", False)
        self.game_state = data
        raw_players = data.get('players', [])
        if isinstance(raw_players, list):
            ClientGUI._resolve_cached_avatar_assets(self, raw_players)
        self.players_data = {p['name']: p for p in raw_players if isinstance(p, dict) and p.get('name')}
        self.turn_player_name = (data.get("turn_player_name") or "") if data.get("combat_active", False) else ""
        self.local_map_data = ClientGUI._resolve_cached_map_assets(self, data.get("map"))
        if isinstance(data.get("quests"), list):
            import copy
            self.quests = copy.deepcopy(data["quests"])
        if isinstance(data.get("handouts"), list):
            ClientGUI._resolve_cached_handout_assets(self, data["handouts"])
        ClientGUI._maybe_request_asset_resync(self)
        
        bound_name = ClientGUI._get_bound_session_name(self)
        if (
            self.active_character
            and bound_name in self.players_data
            and getattr(self.active_character, "name", bound_name) == bound_name
        ):
            import copy
            p_dict = self.players_data[bound_name]
            pos = p_dict.get("position")
            if pos:
                self.active_character.last_position = pos
            if "conditions" in p_dict:
                self.active_character.conditions = list(p_dict.get("conditions", []))
            if "hp" in p_dict and p_dict["hp"] is not None:
                self.active_character.hp_current = p_dict["hp"]
            if "max_hp" in p_dict and p_dict["max_hp"] is not None:
                self.active_character.hp_max = p_dict["max_hp"]
            if "temp_hp" in p_dict and p_dict["temp_hp"] is not None:
                self.active_character.temp_hp = p_dict["temp_hp"]
            srv_sheet = p_dict.get("full_sheet")
            auth_ac = ClientGUI._parse_authoritative_ac(p_dict, srv_sheet)
            if auth_ac is not None:
                self.active_character.ac = auth_ac
            if (
                "exhaustion_level" in p_dict
                and p_dict["exhaustion_level"] is not None
                and not isinstance(p_dict["exhaustion_level"], bool)
                and not (isinstance(srv_sheet, dict) and "exhaustion_level" in srv_sheet)
            ):
                try:
                    self.active_character.exhaustion_level = max(0, min(6, int(p_dict["exhaustion_level"])))
                except (ValueError, TypeError):
                    pass
            if "concentrating_on" in p_dict:
                self.active_character.concentrating_on = p_dict.get("concentrating_on")
            if "has_inspiration" in p_dict:
                self.active_character.has_inspiration = bool(p_dict.get("has_inspiration"))
            elif "inspiration" in p_dict:
                self.active_character.has_inspiration = bool(p_dict.get("inspiration"))
            if isinstance(p_dict.get("death_saves"), dict):
                self.active_character.death_saves = copy.deepcopy(p_dict["death_saves"])
            self._action_surge_used_this_turn = bool(p_dict.get("action_surge_used_this_turn", False))
            if isinstance(p_dict.get("active_effects"), list):
                self.active_character.active_effects = copy.deepcopy(p_dict["active_effects"])
            if isinstance(srv_sheet, dict) and srv_sheet:
                for dict_key in ("spell_slots", "flexible_casting_slots", "pact_slots", "class_resources", "hit_dice_pools"):
                    if isinstance(srv_sheet.get(dict_key), dict):
                        setattr(self.active_character, dict_key, copy.deepcopy(srv_sheet[dict_key]))
                if isinstance(srv_sheet.get("currency"), dict):
                    self.active_character.currency = copy.deepcopy(srv_sheet["currency"])
                elif isinstance(srv_sheet.get("wallet"), dict):
                    self.active_character.currency = copy.deepcopy(srv_sheet["wallet"])
                for list_key in ("custom_resources", "inventory_grid", "portent_dice"):
                    if isinstance(srv_sheet.get(list_key), list):
                        setattr(self.active_character, list_key, copy.deepcopy(srv_sheet[list_key]))
                for id_key in ("subrace", "origin_place", "high_elf_cantrip", "draconic_ancestry"):
                    val_s = srv_sheet.get(id_key)
                    if isinstance(val_s, str) and val_s.strip():
                        setattr(self.active_character, id_key, val_s.strip())
                if "has_inspiration" in srv_sheet:
                    self.active_character.has_inspiration = bool(srv_sheet["has_inspiration"])
                elif "inspiration" in srv_sheet:
                    self.active_character.has_inspiration = bool(srv_sheet["inspiration"])
                if isinstance(srv_sheet.get("death_saves"), dict) and "death_saves" not in p_dict:
                    self.active_character.death_saves = copy.deepcopy(srv_sheet["death_saves"])
                exp_val = srv_sheet.get("exp") if srv_sheet.get("exp") is not None else srv_sheet.get("xp")
                if exp_val is not None:
                    try:
                        self.active_character.exp = int(exp_val)
                    except (ValueError, TypeError):
                        pass
                for scalar_key in (
                    "spell_points_current", "spell_points_max",
                    "hit_dice_current", "hit_dice_total",
                    "exhaustion_level", "inspiration",
                    "sorcery_points_current", "sorcery_points_max",
                    "superiority_dice_current", "superiority_dice_max",
                    "lucky_points", "arcane_recovery_used", "natural_recovery_used", "arcane_ward_hp",
                    "wild_shape_uses", "wild_shape_max",
                    "bardic_inspiration_current", "lay_on_hands_pool",
                    "relentless_endurance_used",
                ):
                    if scalar_key in srv_sheet and srv_sheet[scalar_key] is not None:
                        setattr(self.active_character, scalar_key, srv_sheet[scalar_key])
            # Non sovrascrivere self.active_character.initiative (modificatore permanente sulla scheda)
            # con il totale tirato in combattimento (p_dict["initiative"])!
            self.schedule_save_characters(delay_ms=1000)
            self.update_hero_summary_card()
            if hasattr(self, "update_action_economy_ui"):
                try:
                    self.update_action_economy_ui()
                except Exception:
                    pass
            for _sheet_holder in (
                getattr(self, "stats_sheet_frame", None),
                getattr(getattr(self, "stats_detached_window", None), "_sheet_frame_internal", None),
                getattr(getattr(self, "stats_detached_window", None), "sheet_frame", None),
            ):
                if _sheet_holder:
                    if hasattr(_sheet_holder, "sync_resources_from_character"):
                        try:
                            _sheet_holder.sync_resources_from_character()
                        except Exception:
                            pass
                    if hasattr(_sheet_holder, "update_dynamic_stats"):
                        try:
                            _sheet_holder.update_dynamic_stats()
                        except Exception:
                            pass
        
        owned_chars = [
            p['name'] for p in data.get('players', [])
            if (p['name'] == bound_name or p.get('owner') == bound_name) and not p.get('is_companion', False)
        ]
        if not owned_chars and bound_name:
            owned_chars = [bound_name]
        if hasattr(self, 'active_character_combo'):
            self.active_character_combo['values'] = owned_chars
            if owned_chars and self.active_character_var.get() not in owned_chars:
                self.active_character_var.set(owned_chars[0])
                self.on_active_character_changed()
        was_my_turn = getattr(self, "_is_my_turn", False)
        
        self.combat_active = data.get("combat_active", False)
        ClientGUI._sync_open_sheet_combat_state(self)
        self.turn_index = data.get("turn_index", 0)
        self.round_number = data.get("round_number", 1)
        self.aoes_data = data.get("active_aoes", [])
        
        day = data.get("time_day", 1)
        month = data.get("time_month", 1)
        year = data.get("time_year", 1492)
        hour = data.get("time_hour", 8)
        months = ["", "Hammer", "Alturiak", "Ches", "Tarsakh", "Mirtul", "Kythorn", "Flamerule", "Eleasis", "Eleint", "Marpenoth", "Uktar", "Nightal"]
        month_name = months[month] if 1 <= month <= 12 else "Mese Sconosciuto"
        time_str = f"{hour:02d}:00"
        
        if getattr(self, 'lbl_time', None):
            self.lbl_time.config(text=f"Data: {day} {month_name} {year} - {time_str}")
        
        is_my_turn = False
        resolved_turn = ""
        if self.combat_active:
            turn_player = data.get("turn_player_name")
            if turn_player is not None:
                resolved_turn = turn_player
                is_my_turn = (turn_player == self.name)
            else:
                all_players_list = data.get('players', [])
                combatants_list = [p for p in all_players_list if p.get('in_combat', True)]
                combatants_list.sort(
                    key=lambda x: (-float(x.get('initiative', 0) or 0), -float(x.get('initiative_bonus', 0) or 0), str(x.get('name', '')))
                )
                if 0 <= self.turn_index < len(combatants_list):
                    resolved_turn = combatants_list[self.turn_index].get('name', '') or ""
                    if resolved_turn == self.name:
                        is_my_turn = True
        self.turn_player_name = resolved_turn

        self._is_my_turn = is_my_turn
        if not self.combat_active and was_combat:
            self.help_targeting_mode = False
            self.reset_turn_resources()
        
        if is_my_turn:
            self.end_turn_btn.pack(fill=tk.X, pady=2, before=self.combat_btn)
            if not was_my_turn:
                self.reset_turn_resources()
                self.show_turn_banner()
            if self.name in self.players_data:
                me_p = self.players_data[self.name]
                if isinstance(me_p, dict):
                    if "has_acted_this_turn" in me_p:
                        self.action_spent = bool(me_p.get("has_acted_this_turn", False))
                    if "bonus_action_used_this_turn" in me_p:
                        self.bonus_spent = bool(me_p.get("bonus_action_used_this_turn", False))
                    if "has_reacted_this_turn" in me_p:
                        self.reaction_spent = bool(me_p.get("has_reacted_this_turn", False))
                    if "attacks_made_this_turn" in me_p:
                        self._attacks_made_this_turn = int(me_p.get("attacks_made_this_turn", 0) or 0)
                    if "movement_spent_this_turn" in me_p:
                        self.movement_spent_ft = int(me_p.get("movement_spent_this_turn", 0) or 0) * 5
        else:
            if hasattr(self, "end_turn_btn"):
                self.end_turn_btn.pack_forget()

        self.update_hero_summary_card()
        self.update_action_economy_ui()
        self.update_player_listbox()
        self.redraw_map_and_players()

        j_data = data.get("campaign_journal")
        if j_data:
            from common.campaign_journal import CampaignJournal
            self.campaign_journal = CampaignJournal.from_dict(j_data)
            if hasattr(self, "journal_dialog") and self.journal_dialog and self.journal_dialog.winfo_exists():
                self.journal_dialog.update_journal(self.campaign_journal)
        sd = getattr(self, "_shop_dialog", None)
        if isinstance(sd, tk.Toplevel):
            try:
                if sd.winfo_exists():
                    sd.refresh_shops(self.game_state)
            except Exception:
                pass
        qd = getattr(self, "_quest_dialog", None)
        if isinstance(qd, tk.Toplevel):
            try:
                if qd.winfo_exists():
                    qd.refresh_list(new_game_state=self.game_state, new_quests=getattr(self, "quests", None))
            except Exception:
                pass

    def show_turn_banner(self):
        banner = tk.Toplevel(self.master)
        banner.overrideredirect(True)
        banner.attributes('-topmost', True)
        banner.configure(bg="#D4AF37")
        
        lbl = tk.Label(banner, text="È IL TUO TURNO!", font=("Georgia", 24, "bold"), bg="#D4AF37", fg="black", padx=20, pady=10)
        lbl.pack()
        
        self.master.update_idletasks()
        x = self.master.winfo_x() + (self.master.winfo_width() // 2) - (lbl.winfo_reqwidth() // 2)
        y = self.master.winfo_y() + (self.master.winfo_height() // 2) - (lbl.winfo_reqheight() // 2)
        banner.geometry(f"+{x}+{y}")
        
        self.master.after(2000, lambda: banner.destroy() if hasattr(banner, "winfo_exists") and banner.winfo_exists() else None)

    def handle_player_joined(self, data):
        if isinstance(data, dict):
            ClientGUI._resolve_cached_avatar_assets(self, data)
        if isinstance(data, dict) and data.get('name'):
            self.players_data[data.get('name')] = data
        self.update_player_listbox()
        self.redraw_map_and_players()

    def handle_player_left(self, data):
        name = data.get('name')
        if name in self.players_data: del self.players_data[name]
        self.update_player_listbox()
        self.redraw_map_and_players()

    def handle_player_move(self, data):
        name = data.get('name')
        old_pos = None
        if name in self.players_data:
            old_pos = self.players_data[name].get('position')
            self.players_data[name]['position'] = data.get('position')
        elif isinstance(data.get("token_data"), dict):
            self.players_data[name] = dict(data["token_data"])
            self.players_data[name]["position"] = data.get("position")
            if hasattr(self, "update_player_listbox"):
                self.update_player_listbox()
        new_pos = data.get('position')
        if name == self.name and self.active_character:
            self.active_character.last_position = new_pos
            self.schedule_save_characters(delay_ms=1000)
            if self.combat_active and getattr(self, "_is_my_turn", False):
                if data.get("movement_spent_this_turn") is not None:
                    self.movement_spent_ft = int(data.get("movement_spent_this_turn") or 0) * 5
                    self.update_action_economy_ui()
                elif old_pos and new_pos and old_pos != new_pos:
                    from common.hex_utils import Hex, grid_distance
                    lmap = getattr(self, "local_map_data", None) or {}
                    g_t = lmap.get("grid_type", "hex") if isinstance(lmap, dict) else "hex"
                    d_r = (getattr(self, "automation_settings", None) or {}).get("square_diagonal_rule", "standard")
                    dist = int(round(grid_distance(Hex(old_pos[0], old_pos[1]), Hex(new_pos[0], new_pos[1]), grid_type=g_t, diagonal_rule=d_r)))
                    self.movement_spent_ft += dist * 5
                    self.update_action_economy_ui()
        self.redraw_map_and_players()

    def handle_player_stats_update(self, data):
        name = data.get('name')
        visual_changed = False
        auth_ac = ClientGUI._parse_authoritative_ac(data, None)
        if name in self.players_data:
            self.players_data[name]['hp'] = data.get('hp')
            self.players_data[name]['max_hp'] = data.get('max_hp')
            self.players_data[name]['initiative'] = data.get('initiative')
            self.players_data[name]['temp_hp'] = data.get('temp_hp', 0)
            if auth_ac is not None:
                self.players_data[name]['ac'] = auth_ac
                visual_changed = True
            if 'conditions' in data:
                self.players_data[name]['conditions'] = data.get('conditions')
            if 'active_effects' in data:
                self.players_data[name]['active_effects'] = data.get('active_effects')
            if 'condition_durations' in data:
                self.players_data[name]['condition_durations'] = data.get('condition_durations')
            if 'light_radius' in data and data.get('light_radius') is not None:
                self.players_data[name]['light_radius'] = data.get('light_radius')
                visual_changed = True
            if 'light_color' in data and data.get('light_color') is not None:
                self.players_data[name]['light_color'] = data.get('light_color')
                visual_changed = True
            if 'elevation' in data and data.get('elevation') is not None:
                self.players_data[name]['elevation'] = data.get('elevation')
                visual_changed = True
            if isinstance(data.get('death_saves'), dict):
                self.players_data[name]['death_saves'] = dict(data['death_saves'])
            
        bound_name = ClientGUI._get_bound_session_name(self)
        if (
            name == bound_name
            and self.active_character
            and getattr(self.active_character, "name", bound_name) == bound_name
        ):
            if data.get('hp') is not None:
                self.active_character.hp_current = data.get('hp')
            if data.get('max_hp') is not None:
                self.active_character.hp_max = data.get('max_hp')
            if auth_ac is not None:
                self.active_character.ac = auth_ac
            # Non sovrascrivere self.active_character.initiative (bonus permanente) col tiro d'iniziativa del round
            if 'temp_hp' in data and data.get('temp_hp') is not None:
                self.active_character.temp_hp = data.get('temp_hp', 0)
            if 'conditions' in data and data.get('conditions') is not None:
                self.active_character.conditions = data.get('conditions')
            if 'active_effects' in data and data.get('active_effects') is not None:
                self.active_character.active_effects = data.get('active_effects')
            if isinstance(data.get('death_saves'), dict):
                self.active_character.death_saves = {
                    'successes': int(data['death_saves'].get('successes', 0) or 0),
                    'failures': int(data['death_saves'].get('failures', 0) or 0),
                }
            self.schedule_save_characters(delay_ms=1000)
            self.update_hero_summary_card()
            self.update_action_economy_ui()
            
            for _sheet_holder in (
                getattr(self, 'stats_sheet_frame', None),
                getattr(getattr(self, 'stats_detached_window', None), '_sheet_frame_internal', None),
                getattr(getattr(self, 'stats_detached_window', None), 'sheet_frame', None),
                getattr(self, 'stats_window', None),
            ):
                if _sheet_holder is None:
                    continue
                try:
                    if hasattr(_sheet_holder, "winfo_exists") and not _sheet_holder.winfo_exists():
                        continue
                    if hasattr(_sheet_holder, "sync_resources_from_character"):
                        _sheet_holder.sync_resources_from_character()
                    if hasattr(_sheet_holder, "update_death_saves_ui"):
                        _sheet_holder.update_death_saves_ui()
                    if hasattr(_sheet_holder, "update_dynamic_stats"):
                        _sheet_holder.update_dynamic_stats()
                except Exception:
                    pass
            
        self.update_player_listbox()
        if visual_changed and hasattr(self, 'redraw_map_and_players'):
            self.redraw_map_and_players()

    def set_controls_state(self, state):
        for btn in ['entry', 'roll_button', 'player_listbox', 'action_button', 'aoe_button', 'travel_button', 'calendar_button', 'combat_btn', 'end_turn_btn', 'btn_act_tracker', 'btn_bonus_tracker', 'btn_react_tracker', 'btn_dash', 'btn_disengage', 'btn_dodge', 'btn_help', 'btn_stand_up', 'btn_shop', 'btn_downtime', 'btn_special_powers', 'btn_short_rest', 'btn_long_rest', 'btn_second_wind', 'btn_action_surge', 'btn_rage']:
            widget = getattr(self, btn, None)
            if widget:
                try: widget.config(state=state)
                except Exception: pass
        if hasattr(self, 'stats_button') and self.stats_button:
            try: self.stats_button.config(state=tk.NORMAL)
            except Exception: pass
        self.update_action_economy_ui()


    def request_combat(self):
        self.network.send(make_start_combat_request(self.name))
        self.log_to_chat("Hai richiesto l'inizio del combattimento al DM.", "Globale", "grey")

    def end_turn(self):
        self.network.send(make_end_turn_request())
        self.end_turn_btn.pack_forget()
        self.reset_turn_resources()

    def open_action_dialog(self):
        self.targeting_mode = True
        if getattr(self, "stats_overlay_visible", False):
            self.hide_stats_overlay(save=True)
        self.show_toast("Clicca sul token del bersaglio direttamente sulla mappa.", title="Seleziona Bersaglio", toast_type="info")
        
    def show_action_dialog_for_target(self, target_name):
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        win.title(f"Azione su {target_name}")
        win.minsize(320, 360)
        from common.theme import apply_modern_window_style
        apply_modern_window_style(win)

        ttk.Label(win, text=f"Bersaglio: {target_name}", font=("Georgia", 12, "bold"), foreground="#D4AF37").pack(pady=(10, 0))

        ttk.Label(win, text="Tipo di Azione:").pack(pady=(10, 0))
        action_var = tk.StringVar(value="damage")
        frame_radio = ttk.Frame(win)
        frame_radio.pack(pady=5)
        ttk.Radiobutton(frame_radio, text="Danno", variable=action_var, value="damage").pack(side=tk.LEFT, padx=6)
        ttk.Radiobutton(frame_radio, text="Cura", variable=action_var, value="heal").pack(side=tk.LEFT, padx=6)
        ttk.Radiobutton(frame_radio, text="Temp HP", variable=action_var, value="temp_hp").pack(side=tk.LEFT, padx=6)

        dt_frame = ttk.Frame(win)
        dt_frame.pack(fill=tk.X, padx=20, pady=(6, 2))
        ttk.Label(dt_frame, text="Tipo di Danno (se Danno):").pack(anchor="w")
        damage_types = ["Tagliente", "Perforante", "Contundente", "Fuoco", "Freddo", "Fulmine", "Veleno", "Acido", "Psichico", "Necrotico", "Radioso", "Forza", "Tuono"]
        dt_combo = ttk.Combobox(dt_frame, values=damage_types, state="readonly")
        dt_combo.set("Tagliente")
        dt_combo.pack(fill=tk.X, pady=2)

        cover_frame = ttk.Frame(win)
        cover_frame.pack(fill=tk.X, padx=20, pady=(4, 2))
        ttk.Label(cover_frame, text="🛡️ Copertura Bersaglio (D&D 5e RAW):").pack(anchor="w")
        cover_combo = ttk.Combobox(cover_frame, values=["Nessuna (0 CA)", "Mezza (+2 CA, +2 TS DES)", "Tre Quarti (+5 CA, +5 TS DES)", "Totale (Bloccato)"], state="readonly")
        cover_combo.set("Nessuna (0 CA)")
        cover_combo.pack(fill=tk.X, pady=2)

        ttk.Label(win, text="Formula / Valore (es. 1d8+3 oppure 5):").pack(pady=(6, 0))
        formula_entry = ttk.Entry(win, font=self.default_font)
        formula_entry.pack(pady=4, padx=20, fill=tk.X)

        ttk.Label(win, text="Arma / Motivo (Opzionale):").pack(pady=(6, 0))
        reason_entry = ttk.Entry(win, font=self.default_font)
        reason_entry.pack(pady=4, padx=20, fill=tk.X)

        def submit():
            action_type = action_var.get()
            formula = formula_entry.get().strip()
            reason = reason_entry.get().strip()
            damage_type = dt_combo.get().strip()
            
            if not formula:
                self.show_toast("Devi inserire una formula o un valore numerico.", title="Errore", toast_type="danger")
                return
                
            cov_sel = cover_combo.get()
            if "Mezza" in cov_sel:
                reason = f"{reason} [Mezza Copertura]".strip()
            elif "Tre Quarti" in cov_sel:
                reason = f"{reason} [Tre Quarti Copertura]".strip()
            elif "Totale" in cov_sel:
                reason = f"{reason} [Copertura Totale]".strip()

            self.network.send(make_targeted_action_request(target_name, action_type, formula, reason, damage_type=damage_type))
            self.action_spent = True
            self.update_action_economy_ui()
            win.destroy()
            self.show_toast(f"Azione '{action_type}' eseguita su {target_name}!", title="⚔️ Azione Eseguita", toast_type="success")


        ttk.Button(win, text="Esegui Azione", command=submit, style='Primary.TButton').pack(pady=16)

    def toggle_mute(self):
        if self.voice_client:
            self.voice_client.is_muted = not self.voice_client.is_muted
            return self.voice_client.is_muted
        return False

    def toggle_deafen(self):
        if self.voice_client:
            self.voice_client.is_deafened = not self.voice_client.is_deafened
            return self.voice_client.is_deafened
        return False

    def toggle_audio_mute(self):
        if getattr(self, "_audio_muted", False):
            self._audio_muted = False
            self.audio_manager.set_volume("music", getattr(self, '_saved_music_vol', 0.8))
            self.audio_manager.set_volume("sfx", getattr(self, '_saved_sfx_vol', 1.0))
            self.btn_audio_mute.config(text=" 🔊 ", fg="white")
        else:
            self._audio_muted = True
            self._saved_music_vol = self.audio_manager.get_volume("music")
            self._saved_sfx_vol = self.audio_manager.get_volume("sfx")
            self.audio_manager.set_volume("music", 0.0)
            self.audio_manager.set_volume("sfx", 0.0)
            self.btn_audio_mute.config(text=" 🔇 ", fg="#ED4245")

    def disconnect(self):
        if getattr(self, "audio_manager", None):
            try: self.audio_manager.stop("all")
            except Exception: pass
        if isinstance(getattr(self, "_audio_downloads", None), dict):
            self._audio_downloads.clear()
        self._update_audio_download_progress_ui(clear=True)
        self._pending_play = None
        if getattr(self, "voice_client", None):
            try: self.voice_client.stop()
            except Exception: pass
        if self.is_connected:
            self.network.disconnect()
        self.is_connected = False
        self._is_connecting = False
        self.session_player_name = None
        self.session_character_id = None
        self.controlled_entity_name = getattr(self.active_character, "name", None) or self.name

    def on_closing(self):
        msg = _t("confirm_exit_connected") if self.is_connected else _t("confirm_exit_client")
        if messagebox.askokcancel(_t("menu_exit"), msg):
            self._is_closing = True
            self._is_connecting = False
            if hasattr(self, "network") and hasattr(self.network, "cancel_pending_connect"):
                try:
                    self.network.cancel_pending_connect()
                except Exception:
                    pass
            cancel_all_after_timers(self.master)
            self._process_queue_job = None
            if getattr(self, "_char_save_timer", None):
                self._char_save_timer = None
                if self.character_manager:
                    try:
                        self.character_manager.save_characters()
                    except Exception:
                        pass
            try:
                unregister_language_listener(self.on_language_changed)
            except Exception:
                pass
            try:
                unregister_unit_listener(self.on_unit_changed)
            except Exception:
                pass
            self.disconnect()
            self.master.destroy()

    def handle_disconnection(self, silent: bool = False):
        self._is_connecting = False
        self.is_connected = False
        self.session_player_name = None
        self.session_character_id = None
        self.controlled_entity_name = getattr(self.active_character, "name", None) or self.name
        if hasattr(self, "active_character_combo") and getattr(self, "character_manager", None):
            try:
                char_names = [c.name for c in self.character_manager.characters]
                if char_names:
                    self.active_character_combo["values"] = char_names
            except Exception:
                pass
        if getattr(self, "audio_manager", None):
            try: self.audio_manager.stop("all")
            except Exception: pass
        if isinstance(getattr(self, "_audio_downloads", None), dict):
            self._audio_downloads.clear()
        self._update_audio_download_progress_ui(clear=True)
        self._pending_play = None
        if self.voice_client:
            try: self.voice_client.stop()
            except Exception: pass
        if not silent:
            self.show_toast("La connessione con il server è stata persa.\nPuoi usare 'Riconnetti Ultimo Server' dal menu Server o la pillola di stato.", title="Disconnesso", toast_type="danger")
        self.master.title("D&D Client - Disconnesso")
        self._sync_connection_status_ui("disconnected", "Stato: Disconnesso")
        self.set_controls_state(tk.DISABLED)
        if hasattr(self, "update_action_economy_ui"):
            self.update_action_economy_ui()

    def _on_right_notebook_tab_changed(self, event=None):
        """Azzera il contatore dei messaggi non letti quando l'utente apre il tab Chat."""
        nb = getattr(self, "right_notebook", None)
        if not nb:
            return
        try:
            cur_idx = nb.index(nb.select())
        except Exception:
            cur_idx = -1
        if cur_idx == 0:
            self._unread_chat_count = 0
            try:
                nb.tab(0, text=_t("tab_chat"))
            except Exception:
                pass

    def _on_server_error_reply(self, d):
        """Gestisce gli errori server: annulla economia ottimistica e mostra toast non bloccante (o dialog su auth)."""
        err_text = str((d or {}).get("text") or "Errore dal server.")
        ClientGUI._rollback_economy_snapshot(self)
        if hasattr(self, "log_to_chat"):
            self.log_to_chat(f"[ERRORE SERVER]: {err_text}", "Globale", "Sistema", "#EF4444")
        low = err_text.lower()
        is_auth_err = any(
            k in low for k in ("password", "autenticazione", "non autorizzat", "sessione scaduta")
        ) or bool(re.search(r"\bpin\b", low))
        if is_auth_err:
            self.session_password = ""
            messagebox.showerror("Errore dal Server", err_text)
        else:
            if hasattr(self, "show_toast"):
                self.show_toast(err_text, title="Azione Negata / Errore Server", toast_type="danger", duration=4500)
            else:
                messagebox.showerror("Errore dal Server", err_text)

    def _on_server_simple_reply(self, d):
        """Logga una risposta server in Chat con colore corretto e mostra toast se la chat è nascosta."""
        reply_text = str((d or {}).get("text") or "").strip()
        if not reply_text:
            return
        if hasattr(self, "log_to_chat"):
            self.log_to_chat(f"[SERVER]: {reply_text}", "Globale", "Server", "#93C5FD")
        chat_hidden = bool(getattr(self, "sidebar_collapsed", False))
        nb = getattr(self, "right_notebook", None)
        if not chat_hidden and nb:
            try:
                chat_hidden = (nb.index(nb.select()) != 0)
            except Exception:
                pass
        if chat_hidden and hasattr(self, "show_toast"):
            self.show_toast(reply_text, title="Server", toast_type="info", duration=3200)

    def handle_server_message(self, msg):
        if not isinstance(msg, dict):
            return
        msg_type = msg.get("type")
        if not isinstance(msg_type, str) or not msg_type:
            return
        data = msg.get("data", {})
        if not isinstance(data, dict):
            data = {}
        handler_map={
            "ERROR_REPLY": self._on_server_error_reply,
            "SIMPLE_REPLY": self._on_server_simple_reply,
            "CHAT_BROADCAST": self.handle_chat_broadcast, 
            "GAME_STATE": self.handle_game_state, 
            "MAP_DATA_UPDATE": self.handle_map_data_update,
            "COMBAT_STATE_UPDATE": self.handle_combat_state_update,
            "PLAYER_JOINED": self.handle_player_joined, 
            "PLAYER_LEFT": self.handle_player_left, 
            "PLAYER_MOVE": self.handle_player_move, 
            "DICE_ROLL_RESULT": self.handle_dice_roll, 
            "PLAYER_STATS_UPDATE": self.handle_player_stats_update,
            "RECEIVE_ITEM": self.handle_receive_item,
            "RECEIVE_GOLD": self.handle_receive_gold,
            "REQUEST_INITIATIVE": self.handle_request_initiative,
            "PING_BROADCAST": self.handle_ping_broadcast,
            "DRAW_BROADCAST": self.handle_draw_broadcast,
            "CLEAR_DRAWINGS_BROADCAST": self.handle_clear_drawings_broadcast,
            "PROMPT_LONG_REST_VOTE": self.handle_prompt_long_rest_vote,
            "DO_LONG_REST": self.handle_do_long_rest,
            "FOW_UPDATE_BROADCAST": self.handle_fow_update_broadcast,
            "AUDIO_PLAY_BROADCAST": self.handle_audio_play,
            "AUDIO_TRACK_PLAY": self.handle_audio_track_play,
            "AUDIO_STOP": self.handle_audio_stop,
            "AUDIO_TRACK_CHUNK": self.handle_audio_track_chunk,
            "CUSTOM_SPELL_RESPONSE": self.handle_custom_spell_response,
            "CURRENCY_RESPONSE": self.handle_currency_response,
            "ITEM_APPROVAL_RESPONSE": self.handle_item_approval_response,
            "JOURNAL_APPROVAL_RESPONSE": self.handle_journal_approval_response,
            "CAMPAIGN_STARTER_GRANTED": self.handle_campaign_starter_granted,
            "UPDATE_INSPIRATION": self.handle_update_inspiration,
            "PROMPT_SAVE": self.handle_prompt_save,
            "PROMPT_REACTION": self.handle_prompt_reaction,
            "OPPORTUNITY_ALERT": self.handle_opportunity_alert,
            "HANDOUT_BROADCAST": self.handle_handout_broadcast,
            "HANDOUT_SHARE_BROADCAST": self.handle_handout_broadcast,
            "QUEST_LIST_UPDATE": self.handle_quest_list_update,
            "AUTOMATION_SETTINGS_BROADCAST": self.handle_automation_settings_broadcast,
            "JOURNAL_SYNC": self.handle_journal_sync
        }

        handler=handler_map.get(msg_type)
        if handler: handler(data)

    def handle_automation_settings_broadcast(self, data):
        mode = data.get("mode", "hybrid")
        settings = data.get("settings", {})
        self.automation_settings = settings
        if self.game_state:
            self.game_state["automation_settings"] = settings
            self.game_state["automation_mode"] = mode
        mode_names = {
            "manual": "🎲 Tavolo Tradizionale (Controllo DM)",
            "hybrid": "⚖️ Ibrido Assistito",
            "full": "⚡ Full Automation (Tattico Rapido)"
        }
        name = mode_names.get(mode, mode)
        self.log_to_chat(f"⚙️ Stile di gestione campagna impostato dal DM su: {name}", "Sistema", ACCENT_GOLD)
        self.redraw_map_and_players()

    def open_private_chat_from_list(self, event):
        player_name = self.get_player_name_from_listbox()
        if not player_name: return
        if player_name == "DM": pass
        elif player_name == self.name: return # Non aprire chat con se stessi
        self.create_chat_tab(player_name)
        for i, tab_text in enumerate(self.notebook.tabs()):
            if self.notebook.tab(i, "text") == player_name: self.notebook.select(i); break
        self.entry.focus_set(); self.log_to_chat(f"Hai aperto una chat con {player_name}.", player_name, sender="Sistema", color="#99AAB5")

    def create_chat_tab(self, name):
        if name in self.chat_tabs: return
        tab_frame = ttk.Frame(self.notebook)
        text_widget = scrolledtext.ScrolledText(
            tab_frame, state='disabled', wrap=tk.WORD, height=8, 
            bg=SURFACE_COLOR, fg=TEXT_COLOR, borderwidth=0, highlightthickness=0, font=FONT_MAIN
        )
        text_widget.pack(fill=tk.BOTH, expand=True)
        self.notebook.add(tab_frame, text=name)
        self.chat_tabs[name] = text_widget
        
        # Configure tags for Dark Fantasy / Discord-like format
        text_widget.tag_config("timestamp", foreground=TEXT_MUTED, font=("Segoe UI", 8))
        text_widget.tag_config("sender", font=FONT_BOLD, foreground=ACCENT_GOLD)
        text_widget.tag_config("text", foreground=TEXT_COLOR, font=FONT_MAIN)

    def update_player_listbox(self):
        import tkinter as tk
        state = self.player_listbox.cget('state')
        if state == tk.DISABLED:
            self.player_listbox.config(state=tk.NORMAL)
            
        self._listbox_player_names = ["DM"]
        self.player_listbox.delete(0, tk.END)
        self.player_listbox.insert(tk.END, "DM")
        try:
            self.player_listbox.itemconfig(0, {'fg': '#DDA0DD'})
        except tk.TclError:
            pass
        
        # Includi tutti i giocatori visibili per vedere l'ordine di iniziativa
        cur_map = getattr(self, "local_map_data", None) or getattr(self, "map_data", None) or {}
        fow_enabled = bool(cur_map.get("fow_enabled", False))
        fow_revealed = set()
        if fow_enabled:
            for h in cur_map.get("fow_revealed", []):
                if isinstance(h, (list, tuple)) and len(h) >= 2:
                    fow_revealed.add((h[0], h[1]))
            if getattr(self, "map_canvas", None) and getattr(self.map_canvas, "visible_hexes", None):
                fow_revealed.update(self.map_canvas.visible_hexes)

        filtered_players = []
        for p in self.players_data.values():
            if not isinstance(p, dict):
                continue
            if p.get("layer", "token") == "gm" or p.get("is_hidden", False) or p.get("in_pocket_dimension"):
                continue
            is_party = p.get("is_party_member", False) or p.get("is_companion", False) or p.get("name") == self.name
            if fow_enabled and not is_party:
                pos = p.get("position", [0, 0])
                if (pos[0], pos[1]) not in fow_revealed:
                    continue
            filtered_players.append(p)

        all_players = filtered_players
        if not getattr(self, "combat_active", False):
            all_players = sorted(all_players, key=lambda x: x.get('initiative', 0), reverse=True)
            
        curr_turn_name = getattr(self, "turn_player_name", "")
        my_name = getattr(self, "name", "")
        for i, p in enumerate(all_players):
            self._listbox_player_names.append(p["name"])
            is_turn = bool(getattr(self, "combat_active", False) and curr_turn_name and p["name"] == curr_turn_name)
            prefix = "▶ " if is_turn else "  "
            is_friendly = (
                p["name"] == my_name
                or bool(p.get("is_party_member", False) or p.get("is_companion", False))
                or (not p.get("is_npc", False) and p.get("role", "") != "MONSTER" and not p.get("is_hostile", False))
            )
            if is_friendly:
                hp_label = f"HP: {p.get('hp', 10)}/{p.get('max_hp', 10)}"
            else:
                try:
                    c_hp = float(p.get("hp", 0) or 0)
                    m_hp = max(1.0, float(p.get("max_hp") or p.get("hp_max") or 1))
                except (TypeError, ValueError):
                    c_hp, m_hp = 0.0, 1.0
                if c_hp <= 0:
                    hp_label = "A Terra"
                elif (c_hp / m_hp) <= 0.5:
                    hp_label = "Gravemente Ferito"
                elif c_hp < m_hp:
                    hp_label = "Ferito"
                else:
                    hp_label = "Incolume"
            display_text = f"{prefix}{p['name']} ({hp_label}) [Iniz: {p.get('initiative', 0)}]"
            conditions = p.get('conditions', [])
            if conditions:
                display_text += f" {{{', '.join(conditions)}}}"
            self.player_listbox.insert(tk.END, display_text)
            
            idx = i + 1
            if is_turn:
                self.player_listbox.itemconfig(idx, {'bg': '#FBC02D', 'fg': 'black'})
            elif p['name'] == self.name:
                self.player_listbox.itemconfig(idx, {'bg': '#1565C0', 'fg': 'white'})
            else:
                self.player_listbox.itemconfig(idx, {'bg': '#1E1E1E', 'fg': '#E0E0E0'})

    def log_to_chat(self, message, tab_name="Globale", sender="Sistema", color="white"):
        text_widget=self.chat_tabs.get(tab_name)
        if not text_widget: return
        text_widget.config(state='normal')
        
        import datetime
        timestamp = datetime.datetime.now().strftime("[%H:%M]")
        
        text_widget.insert(tk.END, f"{timestamp} ", "timestamp")
        
        sender_color = color if sender != "Sistema" else "#72767D"
        if sender_color not in text_widget.tag_names(): text_widget.tag_config(sender_color, foreground=sender_color, font=("Arial", 10, "bold"))
        
        text_widget.insert(tk.END, f"{sender}: ", sender_color)
        
        if "\n" in message:
            text_widget.insert(tk.END, message + "\n", "text")
        else:
            text_widget.insert(tk.END, message + "\n", color)
            
        text_widget.config(state='disabled')
        text_widget.see(tk.END)

        nb = getattr(self, "right_notebook", None)
        if nb:
            try:
                cur_idx = nb.index(nb.select())
            except Exception:
                cur_idx = 0
            if cur_idx != 0 or getattr(self, "sidebar_collapsed", False):
                self._unread_chat_count = int(getattr(self, "_unread_chat_count", 0) or 0) + 1
                try:
                    nb.tab(0, text=f"{_t('tab_chat')} ({self._unread_chat_count})")
                except Exception:
                    pass
        
    def send_chat_message(self, message_or_event=None):
        if isinstance(message_or_event, str):
            text = message_or_event.strip()
        else:
            text = self.entry.get().strip()
        if not text: return

        # Se offline e comando /manuale o /rule, rispondi localmente
        if any(text.lower().startswith(cmd) for cmd in ["/manuale", "/manual", "/regola", "/rule"]):
            if not getattr(self, "is_connected", False):
                parts = text.split(" ", 1)
                query = parts[1].strip() if len(parts) > 1 else ""
                from common.manuals_manager import ManualsManager
                mgr = ManualsManager()
                if not query:
                    reply = "📖 [MANUALI 5e] Sintassi: `/manuale <argomento>` (es. `/manuale concentrazione`, `/manuale sfinimento`)"
                else:
                    m = mgr.quick_lookup(query)
                    if m:
                        reply = f"📖 [{m.get('page_ref', '5e')}] {m.get('title')}:\n{m.get('summary')}"
                    else:
                        reply = f"📖 [MANUALI] Nessuna regola trovata per '{query}'."
                self.log_to_chat(reply, "Globale", sender="Manuali 5e", color="#00B0F4")
                if not isinstance(message_or_event, str):
                    self.entry.delete(0, tk.END)
                return

        if not getattr(self, "is_connected", False):
            self.show_toast("Non sei connesso al server.", toast_type="warning")
            return

        if text.lower().startswith("/roll ") or text.lower().startswith("/r "):
            formula = text.split(" ", 1)[1].strip()
            self.do_roll(formula, "Tiro Personalizzato")
            if not isinstance(message_or_event, str):
                self.entry.delete(0, tk.END)
            return

        if text.lower() in ["/tsmorte", "/deathsave", "/morte", "/ds"]:
            self.roll_death_save()
            if not isinstance(message_or_event, str):
                self.entry.delete(0, tk.END)
            return

        if self._try_dispatch_special_slash_command(text):
            if not isinstance(message_or_event, str):
                self.entry.delete(0, tk.END)
            return

        try: active_tab_name=self.notebook.tab(self.notebook.select(), "text")
        except tk.TclError: return
        if active_tab_name == "Globale": self.network.send(make_chat(text))
        else: self.network.send(make_whisper(active_tab_name, text))
        if not isinstance(message_or_event, str):
            self.entry.delete(0, tk.END)

    def roll_dice_dialog(self):
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        apply_modern_window_style(win)
        win.title("🎲 Tira Dadi")
        win.minsize(360, 270)

        header = tk.Frame(win, bg=SURFACE_COLOR, padx=12, pady=8)
        header.pack(fill=tk.X)
        tk.Label(header, text="🎲 TIRA I DADI (D&D 5e)", font=FONT_BOLD, fg=ACCENT_GOLD, bg=SURFACE_COLOR).pack(anchor="w")

        body = tk.Frame(win, bg=BG_COLOR, padx=14, pady=10)
        body.pack(fill=tk.BOTH, expand=True)

        tk.Label(body, text="Formula Dado (es: 1d20+5, 2d6+3, 1d8):", font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_COLOR).pack(anchor="w", pady=(0, 2))
        formula_entry = ttk.Entry(body, font=("Georgia", 11))
        formula_entry.insert(0, "1d20")
        formula_entry.pack(fill=tk.X, pady=(0, 6))

        # Quick dice buttons
        dice_bar = tk.Frame(body, bg=BG_COLOR)
        dice_bar.pack(fill=tk.X, pady=(0, 8))
        def append_die(d):
            cur = formula_entry.get().strip()
            if not cur or cur == "1d20":
                formula_entry.delete(0, tk.END)
                formula_entry.insert(0, f"1{d}")
            else:
                formula_entry.insert(tk.END, f"+1{d}")

        for die in ["d4", "d6", "d8", "d10", "d12", "d20", "d100"]:
            ttk.Button(dice_bar, text=die, width=4, command=lambda d=die: append_die(d)).pack(side=tk.LEFT, padx=1)

        tk.Label(body, text="Motivo o Descrizione (facoltativo):", font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_COLOR).pack(anchor="w", pady=(0, 2))
        reason_entry = ttk.Entry(body)
        reason_entry.pack(fill=tk.X, pady=(0, 8))

        blind_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(body, text="🙈 Tiro Segreto al DM (Blind Roll)", variable=blind_var).pack(anchor="w", pady=(0, 10))

        btns_row = tk.Frame(win, bg=SURFACE_COLOR, padx=12, pady=10)
        btns_row.pack(fill=tk.X)

        def execute_roll():
            form = formula_entry.get().strip()
            if not form:
                return
            reas = reason_entry.get().strip()
            if blind_var.get():
                if self.is_connected:
                    self.network.send(make_blind_roll_request(form, reas))
                    self.log_to_chat(f"🙈 [Tiro Segreto inviato al DM] Formula: {form} ({reas})", "Globale", sender="Tu", color="#A855F7")
                    self.show_toast(f"Tiro segreto ({form}) inviato al DM!", title="🙈 Tiro Segreto", toast_type="info")
                else:
                    self.do_roll(form, f"[Segreto Offline] {reas}")
            else:
                self.do_roll(form, reas)
            win.destroy()

        ttk.Button(btns_row, text="🎲 Lancia Dado", command=execute_roll, style="Gold.TButton").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btns_row, text="Annulla", command=win.destroy).pack(side=tk.RIGHT)
        formula_entry.focus_set()
        win.bind("<Return>", lambda e: execute_roll())

    def do_roll(self, formula, reason=""):
        if self.is_connected:
            self.network.send(make_roll_request(formula, reason))
        else:
            from common.dice import roll_dice
            if formula and formula != "0d0":
                try:
                    res = roll_dice(formula)
                    rolls_str = "+".join(map(str, res.get("rolls", [])))
                    total = res.get("total", 0)
                    msg = f"🎲 [Offline] {reason}: [{rolls_str}] -> Totale: {total} ({formula})"
                    self.trigger_3d_dice_roll(formula, res, player_name="Offline", reason=reason)
                except Exception:
                    msg = f"🎲 [Offline] {reason}: {formula}"
            else:
                msg = f"🎲 [Offline] {reason}"
            self.log_to_chat(msg, "Globale", sender="Offline", color="#5C7CFA")

    def _on_key_c(self, event):
        if event.widget and isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Text, ttk.Combobox, scrolledtext.ScrolledText)):
            return
        self.open_stats_dialog()

    def _on_key_escape(self, event):
        if any(getattr(self, a, False) for a in ("aoe_mode", "attack_targeting_mode", "help_targeting_mode", "targeting_mode")):
            self._deactivate_all_map_tools(except_tool=None)
            return "break"
        if getattr(self, "stats_overlay_visible", False):
            if getattr(self, "stats_sheet_frame", None) and getattr(self.stats_sheet_frame, "winfo_exists", lambda: False)():
                self.stats_sheet_frame.request_close()
            else:
                self.hide_stats_overlay()
            return "break"
        return self.exit_fullscreen(event)

    def open_stats_dialog(self):
        # Se c'è già una finestra staccata aperta, portala in primo piano
        if getattr(self, "stats_detached_window", None) and self.stats_detached_window.winfo_exists():
            self.stats_detached_window.lift()
            self.stats_detached_window.focus_force()
            return

        # Se l'overlay centro-schermo è già visibile, agisce da toggle e lo chiude con verifica modifiche
        if getattr(self, "stats_overlay_visible", False):
            if getattr(self, "stats_sheet_frame", None) and getattr(self.stats_sheet_frame, "winfo_exists", lambda: False)():
                self.stats_sheet_frame.request_close()
            else:
                self.hide_stats_overlay()
            return

        self.show_stats_overlay()

    def show_stats_overlay(self):
        if not self.active_character:
            self.refresh_offline_characters()
            if not self.active_character:
                if messagebox.askyesno("Nessun Personaggio", "Non hai ancora nessun personaggio salvato. Vuoi crearne uno adesso con la procedura guidata?", parent=self.master):
                    self.open_create_character_dialog()
                return

        for child in self.center_overlay_frame.winfo_children():
            child.destroy()

        from client.character_sheet_ui import CharacterSheetFrame
        self.stats_sheet_frame = CharacterSheetFrame(
            self.center_overlay_frame,
            character=self.active_character,
            manager=self.character_manager,
            on_save_callback=self.on_character_saved,
            roll_callback=self.do_roll,
            trade_callback=self.do_trade,
            give_gold_callback=self.give_gold,
            attack_callback=self.on_attack_action,
            players_list_callback=self.get_player_names,
            custom_spell_request_callback=self.request_custom_spell,
            request_currency_callback=self.request_currency,
            request_item_callback=self.request_item_approval,
            is_connected=self.is_connected,
            request_journal_approval_callback=self.request_journal_approval,
            on_close_callback=self.hide_stats_overlay,
            on_detach_callback=self.detach_character_sheet,
            is_overlay=True,
            long_rest_callback=self.request_long_rest,
            network=getattr(self, "network", None),
            cast_spell_callback=self.on_sheet_cast_spell,
            combat_active=bool(getattr(self, "combat_active", False)),
            breath_weapon_callback=self.start_breath_weapon_targeting,
        )
        self.stats_sheet_frame.pack(fill=tk.BOTH, expand=True)
        self.stats_window = self.stats_sheet_frame

        self.center_overlay_frame.place(relx=0.01, rely=0.01, relwidth=0.98, relheight=0.98)
        self.center_overlay_frame.lift()
        self.stats_overlay_visible = True

    def hide_stats_overlay(self, save=False):
        if getattr(self, "_hiding_stats_overlay", False):
            return
        self._hiding_stats_overlay = True
        try:
            if save and hasattr(self, 'stats_sheet_frame') and self.stats_sheet_frame:
                try:
                    if self.stats_sheet_frame.winfo_exists():
                        self.stats_sheet_frame.save_character(close_after=False)
                except Exception:
                    pass
            self.center_overlay_frame.place_forget()
            self.stats_overlay_visible = False
            if getattr(self, "stats_window", None) is getattr(self, "stats_sheet_frame", None):
                self.stats_window = None
        finally:
            self._hiding_stats_overlay = False

    def detach_character_sheet(self):
        existing = getattr(self, "stats_detached_window", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return
            except Exception:
                self.stats_detached_window = None
        self.hide_stats_overlay(save=True)
        self.stats_detached_window = CharacterSheetUI(
            self.master,
            character=self.active_character,
            manager=self.character_manager,
            on_save_callback=self.on_character_saved,
            roll_callback=self.do_roll,
            trade_callback=self.do_trade,
            give_gold_callback=self.give_gold,
            attack_callback=self.on_attack_action,
            players_list_callback=self.get_player_names,
            custom_spell_request_callback=self.request_custom_spell,
            request_currency_callback=self.request_currency,
            request_item_callback=self.request_item_approval,
            is_connected=self.is_connected,
            request_journal_approval_callback=self.request_journal_approval,
            on_dock_callback=self.dock_character_sheet,
            long_rest_callback=self.request_long_rest,
            network=getattr(self, "network", None),
            cast_spell_callback=self.on_sheet_cast_spell,
            combat_active=bool(getattr(self, "combat_active", False)),
            breath_weapon_callback=self.start_breath_weapon_targeting,
        )
        self.stats_window = self.stats_detached_window

    def dock_character_sheet(self):
        if getattr(self, "stats_detached_window", None):
            try:
                if self.stats_detached_window.winfo_exists():
                    self.stats_detached_window.destroy()
            except Exception:
                pass
            self.stats_detached_window = None
        self.show_stats_overlay()

    def do_trade(self, item, target_name):
        if self.is_connected:
            slot_idx = item.get("_from_slot") if isinstance(item, dict) else None
            self.network.send(make_give_item_request(target_name, item, slot_idx=slot_idx))
            if self.active_character:
                self.network.send(make_update_full_sheet_request(self.active_character.to_dict()))
            self.log_to_chat(f"Hai inviato l'oggetto '{item.get('name')}' a {target_name}.", "Globale", sender="Sistema", color="#00B0F4")

    def _is_visible_target_entity(self, name, p_dict):
        if not isinstance(p_dict, dict):
            return True
        if p_dict.get("layer", "token") == "gm" or p_dict.get("is_hidden", False) or p_dict.get("in_pocket_dimension", False):
            return False
        mc = getattr(self, "map_canvas", None)
        lmap = getattr(self, "local_map_data", None) or {}
        fow_on = bool(getattr(mc, "fow_enabled", False) or (isinstance(lmap, dict) and lmap.get("fow_enabled", False)))
        if fow_on and name != getattr(self, "name", None) and not p_dict.get("is_party_member", False) and not p_dict.get("is_companion", False):
            vis = getattr(mc, "visible_hexes", None)
            if vis:
                pos = p_dict.get("position", [0, 0]) or [0, 0]
                if (pos[0], pos[1]) not in vis and not any(getattr(h, "q", None) == pos[0] and getattr(h, "r", None) == pos[1] for h in vis if not isinstance(h, tuple)):
                    return False
        return True

    def get_player_names(self):
        return [
            p for p, pd in self.players_data.items()
            if p != self.name and self._is_visible_target_entity(p, pd)
        ]

    def on_character_saved(self, char):
        if ClientGUI._is_session_identity_locked(self):
            bound_name = ClientGUI._get_bound_session_name(self)
            if bound_name and char.name != bound_name:
                ClientGUI._notify_character_switch_blocked(self, char.name, bound_name)
                return
        self.active_character = char
        self.name = char.name
        self.controlled_entity_name = char.name
        if hasattr(self, 'active_character_var'):
            self.active_character_var.set(char.name)
        if getattr(self, 'character_manager', None):
            self.character_manager.update_character(char)
            self.character_manager.save_characters()
        self.update_hero_summary_card()
        skip_net = bool(getattr(char, "_skip_network_sync_once", False))
        if skip_net:
            try:
                delattr(char, "_skip_network_sync_once")
            except Exception:
                setattr(char, "_skip_network_sync_once", False)
        if self.is_connected and not skip_net:
            self.network.send(make_update_stats_request(char.hp_current, char.hp_max, char.initiative, getattr(char, "conditions", [])))
            self.network.send(make_update_full_sheet_request(char.to_dict()))

    def refresh_offline_characters(self):
        """Carica e aggiorna la lista dei personaggi locali nell'interfaccia client (anche offline)."""
        if not hasattr(self, 'character_manager') or not self.character_manager:
            self.character_manager = CharacterManager()
        self.character_manager.load_characters()
        if ClientGUI._is_session_identity_locked(self):
            return
        char_names = [c.name for c in self.character_manager.characters]
        
        if hasattr(self, 'active_character_combo'):
            self.active_character_combo['values'] = char_names
            current_val = self.active_character_var.get()
            if char_names:
                if not current_val or current_val not in char_names:
                    target_char = self.active_character or self.character_manager.characters[0]
                    self.active_character = target_char
                    self.name = target_char.name
                    self.active_character_var.set(target_char.name)
            else:
                self.active_character_var.set("")
                self.active_character = None
                self.name = None
        self.update_hero_summary_card()

    def open_character_manager_dialog(self):
        """Apre il pannello completo di Gestione Personaggi."""
        from client.character_manager_ui import CharacterManagerDialog
        def on_selected(char):
            self.set_active_character_from_manager(char)
        cur_id = getattr(self.active_character, "id", None) if self.active_character else None
        dlg = CharacterManagerDialog(
            self.master,
            manager=self.character_manager,
            on_select_callback=on_selected,
            selected_char_id=cur_id,
            read_only_select=bool(getattr(self, "is_connected", False)),
        )
        self.master.wait_window(dlg)
        if not getattr(self, "is_connected", False):
            self.refresh_offline_characters()

    def open_create_character_dialog(self):
        """Apre il wizard guidato di creazione del personaggio."""
        from client.character_creation_wizard import CharacterCreationWizard
        def on_complete(new_char):
            if not getattr(self, "is_connected", False):
                self.refresh_offline_characters()
                if new_char:
                    self.set_active_character_from_manager(new_char)
        dlg = CharacterCreationWizard(self.master, self.character_manager, on_complete_callback=on_complete)
        self.master.wait_window(dlg)

    def create_manual_character(self):
        """Alias di compatibilità: reindirizza al wizard guidato di creazione personaggio."""
        self.open_create_character_dialog()

    def set_active_character_from_manager(self, char):
        """Imposta il personaggio attivo selezionato dal manager e aggiorna la UI."""
        if not char:
            return False
        if ClientGUI._is_session_identity_locked(self):
            bound_name = ClientGUI._get_bound_session_name(self)
            bound_id = getattr(self, "session_character_id", None)
            is_same_bound = (char.name == bound_name) and (not bound_id or getattr(char, "id", None) == bound_id)
            if not is_same_bound:
                if hasattr(self, "active_character_var"):
                    self.active_character_var.set(getattr(self, "controlled_entity_name", None) or bound_name or "")
                ClientGUI._notify_character_switch_blocked(self, char.name, bound_name or "")
                return False
            self.active_character = char
            self.name = bound_name
            self.controlled_entity_name = bound_name
        else:
            self.active_character = char
            self.name = char.name
            self.controlled_entity_name = char.name
        if hasattr(self, 'active_character_var'):
            self.active_character_var.set(self.name)
        if getattr(self, "map_canvas", None):
            self.map_canvas.player_name = self.name
            self.map_canvas.redraw()
        self.update_hero_summary_card()
        if self.is_connected:
            self.network.send(make_update_stats_request(char.hp_current, char.hp_max, char.initiative, getattr(char, "conditions", [])))
            self.network.send(make_update_full_sheet_request(char.to_dict()))
        return True

    def open_srd_compendium(self):
        try:
            from server.compendium_ui import CompendiumDialog
            win = CompendiumDialog(self.master, on_import_callback=None, is_dm=False)
            win.grab_set()
        except ImportError as e:
            messagebox.showerror("Errore", f"Impossibile aprire il Compendio: {e}", parent=self.master)

    def _try_dispatch_special_slash_command(self, text: str) -> bool:
        """Gestisce i comandi slash per Privilegi di Classe, Talenti, Incantesimi Speciali e Manovre 5e."""
        if not text.startswith("/"):
            return False
        parts = text.strip().split()
        cmd = parts[0].lower()
        arg1 = parts[1] if len(parts) > 1 else ""
        arg2 = parts[2] if len(parts) > 2 else ""
        tgt = ((getattr(self.map_canvas, "current_target_name", None) or getattr(self.map_canvas, "selected_target_name", None)) if hasattr(self, "map_canvas") else None) or self.name

        if cmd in ("/nonlethal", "/nonletale"):
            self.network.send(make_toggle_non_lethal_request())
            return True
        if cmd in ("/reckless", "/irruento"):
            self.network.send(make_reckless_attack_request(True))
            return True
        if cmd in ("/layonhands", "/imposizione"):
            amt = int(arg2) if arg2.isdigit() else (int(arg1) if arg1.isdigit() else 5)
            target_n = arg1 if (arg1 and not arg1.isdigit()) else tgt
            self.network.send(make_lay_on_hands_request(target_n, amount=amt))
            return True
        if cmd in ("/inspire", "/ispirazione"):
            if arg1.lower() in ("use", "usa", "spend"):
                self.network.send(make_bardic_inspiration_request("use"))
            else:
                self.network.send(make_bardic_inspiration_request("grant", target_name=arg1 or tgt))
            return True
        if cmd in ("/turnundead", "/scaccianonmorti"):
            self.network.send(make_turn_undead_request())
            return True
        if cmd in ("/divine", "/interventodivino"):
            self.network.send(make_divine_intervention_request())
            return True
        if cmd in ("/indomitable", "/indomito"):
            self.network.send(make_indomitable_request(stat=arg1 or "COS", dc=int(arg2) if arg2.isdigit() else 12))
            return True
        if cmd in ("/maneuver", "/manovra"):
            self.network.send(make_maneuver_request(arg1 or "trip", target_name=arg2 or tgt))
            return True
        if cmd in ("/hide", "/nasconditi"):
            self.network.send(make_hide_request(as_bonus_action=(arg1.lower() == "bonus")))
            return True
        if cmd in ("/cunning", "/scaltro"):
            self.network.send(make_cunning_action_request(arg1 or "dash"))
            return True
        if cmd == "/ki":
            self.network.send(make_ki_ability_request(arg1 or "flurry", target_name=arg2 or tgt))
            return True
        if cmd in ("/arcanum", "/arcanomistico"):
            lvl = int(arg1) if arg1.isdigit() else 6
            self.network.send(make_mystic_arcanum_request(lvl, spell_name=arg2 or None, target_name=tgt))
            return True
        if cmd in ("/castspecial", "/lanciaspeciale"):
            sp_name = " ".join(parts[1:]) if len(parts) > 1 else "Dardo Incantato"
            self.network.send(make_cast_special_spell_request(sp_name, target_name=tgt))
            return True
        if cmd in ("/healer", "/guaritore"):
            self.network.send(make_healer_feat_request(arg1 or tgt))
            return True
        if cmd in ("/leader", "/ispiratore"):
            self.network.send(make_inspiring_leader_request())
            return True
        if cmd in ("/mount", "/monta"):
            self.network.send(make_mount_request(mount_name=arg1 or tgt, dismount=False))
            return True
        if cmd in ("/dismount", "/smonta"):
            self.network.send(make_mount_request(dismount=True))
            return True
        if cmd in ("/chasedash", "/inseguimento"):
            self.network.send(make_chase_dash_request())
            return True
        if cmd in ("/dmgmaneuver", "/manovradmg"):
            self.network.send(make_dmg_maneuver_request(arg1 or "disarm", target_name=arg2 or tgt))
            return True
        if cmd in ("/submerged", "/immerso"):
            self.network.send(make_submerged_breath_request("toggle_submerged"))
            return True
        if cmd in ("/escape", "/libera", "/liberati"):
            self.network.send(make_escape_grapple_request(arg1 or None))
            return True
        if cmd in ("/dispel", "/dissolvi"):
            sl_lvl = int(arg2) if arg2.isdigit() else (int(arg1) if arg1.isdigit() else 3)
            t_disp = arg1 if (arg1 and not arg1.isdigit()) else tgt
            self.network.send(make_dispel_magic_request(target_name=t_disp, slot_level=sl_lvl))
            return True
        if cmd in ("/identify", "/identificaincantesimo"):
            sp_n = " ".join(parts[1:]) if len(parts) > 1 else "Incantesimo Sconosciuto"
            self.network.send(make_identify_spell_request(sp_n))
            return True
        if cmd in ("/downtime", "/ozio"):
            act = arg1 or "lavorare"
            days = int(arg2) if arg2.isdigit() else 5
            self.network.send(make_downtime_request(act, days=days))
            return True
        if cmd in ("/feature", "/classe"):
            feat_n = arg1 or "countercharm"
            self.network.send(make_class_feature_request(feat_n, target_name=arg2 or None))
            return True
        return False

    def open_special_abilities_dialog(self):
        """Apre un pannello rapido 1-click per Privilegi di Classe, Tratti Razziali, Regole DMG, Talenti e Manovre."""
        if not getattr(self, "is_connected", False):
            messagebox.showinfo("Offline", "Connettiti al server per usare le azioni speciali in partita.")
            return
        win = tk.Toplevel(self.master)
        win.title("⚔️ Poteri, Privilegi & Azioni Speciali 5e")
        win.geometry("620x580")
        win.transient(self.master)
        apply_modern_window_style(win)

        tgt = ((getattr(self.map_canvas, "current_target_name", None) or getattr(self.map_canvas, "selected_target_name", None)) if hasattr(self, "map_canvas") else None) or self.name
        tgt_var = tk.StringVar(value=tgt)
        players_list = list(getattr(self, "players_data", {}).keys()) or [self.name]

        top_f = ttk.Frame(win, padding=10)
        top_f.pack(fill=tk.X)
        ttk.Label(top_f, text="Bersaglio:").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Combobox(top_f, textvariable=tgt_var, values=players_list, width=22).pack(side=tk.LEFT)

        container = ttk.LabelFrame(win, text="Attivazioni Rapide 5e (PHB / DMG / XGtE)", padding=6)
        container.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        canvas = tk.Canvas(container, bg=SURFACE_COLOR, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        grid_f = ttk.Frame(canvas, padding=6)
        grid_f.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=grid_f, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        buttons = [
            ("⬆️ Alzati da Prono (Stand Up)", self.perform_stand_up),
            ("📦 Farsi Strada (Squeeze Toggle)", lambda: self.network.send(make_optional_rule_action_request("toggle_squeeze"))),
            ("⚡ Fattore Velocità (Dichiara Azione)", self.open_speed_factor_dialog),
            ("🦘 Calcola / Annuncia Salto (FOR)", self.open_jump_calculator_dialog),
            ("🌟 Punto Eroe: +1d6 Tiro (DMG)", lambda: self.network.send(make_optional_rule_action_request("hero_point", mode="roll_bonus"))),
            ("🌟 Punto Eroe: Salva TS Morte (DMG)", lambda: self.network.send(make_optional_rule_action_request("hero_point", mode="death_save"))),
            ("❤️‍🩹 Impulso Curativo (Healing Surge)", lambda: self.network.send(make_optional_rule_action_request("healing_surge", count=1))),
            ("🥊 Colpo Non Letale (Toggle)", lambda: self.network.send(make_toggle_non_lethal_request())),
            ("💢 Attacco Irruento (Reckless)", lambda: self.network.send(make_reckless_attack_request(True))),
            ("✋ Imposizione Mani (+5 HP)", lambda: self.network.send(make_lay_on_hands_request(tgt_var.get(), 5))),
            ("🎵 Ispirazione Bardica (Concedi)", lambda: self.network.send(make_bardic_inspiration_request("grant", tgt_var.get()))),
            ("🎵 Usa Dado Ispirazione Bardica", lambda: self.network.send(make_bardic_inspiration_request("use"))),
            ("🎼 Controfascino (Bardo Lv6)", lambda: self.network.send(make_class_feature_request("countercharm"))),
            ("✝️ Scacciare Non Morti", lambda: self.network.send(make_turn_undead_request())),
            ("🛐 Intervento Divino", lambda: self.network.send(make_divine_intervention_request())),
            ("✨ Tocco Purificatore (Paladino Lv14)", lambda: self.network.send(make_class_feature_request("cleansing_touch", target_name=tgt_var.get()))),
            ("🌿 Recupero Naturale (Druido)", lambda: self.network.send(make_class_feature_request("natural_recovery"))),
            ("🔮 Fonte di Magia (+Slot Lv1)", lambda: self.network.send(make_class_feature_request("font_of_magic", mode="to_slot", slot_level=1))),
            ("🛡️ Indomito (Reroll TS COS)", lambda: self.network.send(make_indomitable_request("COS", 12))),
            ("⚔️ Manovra: Sbilanciare (Trip)", lambda: self.network.send(make_maneuver_request("trip", tgt_var.get()))),
            ("💨 Azione Scaltra: Scatto (Bonus)", lambda: self.network.send(make_cunning_action_request("dash"))),
            ("🌑 Azione Scaltra: Nascondersi", lambda: self.network.send(make_hide_request(True))),
            ("🥋 Ki: Raffica di Colpi", lambda: self.network.send(make_ki_ability_request("flurry", tgt_var.get()))),
            ("🥋 Ki: Difesa Paziente (Schivata)", lambda: self.network.send(make_ki_ability_request("patient_defense"))),
            ("🐉 Soffio Draconico (Dragonborn)", lambda: ClientGUI.start_breath_weapon_targeting(self)),
            ("✨ Mani Guaritrici (Aasimar)", lambda: self.network.send(make_optional_rule_action_request("racial_trait", trait="healing_hands", target_name=tgt_var.get()))),
            ("🪨 Tenacia della Pietra (Goliath)", lambda: self.network.send(make_optional_rule_action_request("racial_trait", trait="stones_endurance"))),
            ("🐆 Agilità Felina (Tabaxi)", lambda: self.network.send(make_optional_rule_action_request("racial_trait", trait="feline_agility"))),
            ("✨ Dardo Incantato (Auto-Hit)", lambda: self.network.send(make_cast_special_spell_request("Dardo Incantato", 1, tgt_var.get()))),
            ("⚡ Deflagrazione Occulta (Multi)", lambda: self.network.send(make_cast_special_spell_request("Deflagrazione Occulta", 1, tgt_var.get(), base_level=0))),
            ("✝️ Rimuovi Maledizione", lambda: self.network.send(make_cast_special_spell_request("Rimuovi Maledizione", 3, tgt_var.get()))),
            ("🩹 Talento: Guaritore (+HP)", lambda: self.network.send(make_healer_feat_request(tgt_var.get()))),
            ("🚩 Talento: Condottiero Ispiratore", lambda: self.network.send(make_inspiring_leader_request())),
            ("🐴 Monta su Bersaglio", lambda: self.network.send(make_mount_request(tgt_var.get(), False))),
            ("🚶 Scendi da Cavalcatura", lambda: self.network.send(make_mount_request(dismount=True))),
        ]
        for idx, (lbl, fn) in enumerate(buttons):
            r, c = divmod(idx, 2)
            ttk.Button(grid_f, text=lbl, command=fn).grid(row=r, column=c, sticky="ew", padx=4, pady=3)
        grid_f.columnconfigure(0, weight=1)
        grid_f.columnconfigure(1, weight=1)

        ttk.Button(win, text="Chiudi", command=win.destroy).pack(pady=(0, 8))

if __name__ == "__main__":
    root=tk.Tk()
    ClientGUI(root)
    root.mainloop()
