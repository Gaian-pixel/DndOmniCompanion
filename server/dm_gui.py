import sys
import os
import html
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import threading
import queue
import tkinter as tk
import base64
from io import BytesIO
from common.messagebox import messagebox
from tkinter import filedialog, ttk, scrolledtext, simpledialog
from PIL import Image

from common.protocol import (
    make_audio_stop,
    make_audio_track_play,
    make_chat_broadcast,
    make_clear_drawings_broadcast,
    make_dice_roll_result,
    make_fow_update_broadcast,
    make_game_state,
    make_handout_broadcast,
    make_map_data_update_broadcast,
    make_ping_broadcast,
    make_player_joined,
    make_player_left,
    make_player_move,
    make_player_stats_update,
    make_request_initiative,
    make_update_inspiration,
)
from common.theme import (
    setup_theme, apply_modern_window_style, 
    BG_COLOR, SURFACE_COLOR, SURFACE_COLOR_ALT, BORDER_COLOR, BORDER_GOLD,
    TEXT_COLOR, TEXT_MUTED, TEXT_DARK,
    ACCENT_GOLD, ACCENT_RED, ACCENT_GREEN, ACCENT_BLUE,
    FONT_MAIN, FONT_HEADER, FONT_BOLD, FONT_SMALL
)
from server.commands import command_handlers
from common.game_state import GameState, Player
from server.map_editor import MapEditorWindow
from server.map_downloader import MapDownloaderDialog
from .network import Server
from .dm_campaign_session_mixin import DMCampaignSessionMixin
from common.hex_utils import Hex, get_sphere_hexes
from common.network_utils import send_message, broadcast
from components.ui_components import HexMapCanvas, ToolTip, show_toast
from client.voice_client import VoiceClient
from common.i18n import (
    _t, get_language, set_language, register_language_listener, unregister_language_listener,
    translate_weather,
    get_distance_unit, set_distance_unit, register_unit_listener, unregister_unit_listener
)
from common.ui_lifecycle import safe_after, cancel_all_after_timers
from server.dm_dialogs import (
    TextHandoutDialog,
    CustomNPCDialog,
    DMPlayerSheetViewer,
    CampaignStarterKitDialog
)
from common.audio_player import AudioManager

__all__ = [
    "DM_GUI",
    "Server",
    "AudioManager",
    "VoiceClient",
    "messagebox",
    "broadcast",
    "GameState",
]
from common.srd_offline import (
    extract_and_normalize_attributes,
    format_monster_action_tooltip,
    get_monster_offline,
    normalize_ac_value,
    normalize_speed_value,
    normalize_size_value,
    normalize_damage_list,
    extract_legendary_stats,
    extract_darkvision_flag,
)
from server.dm_bestiary_panel import DMBestiaryPanel
from server.dm_soundboard_panel import DMSoundboardPanel
from server.dm_automation_panel import (
    open_automation_settings_dialog as dm_open_automation_settings_dialog,
    update_pending_actions_ui as dm_update_pending_actions_ui,
    apply_pending_damage_gui as dm_apply_pending_damage_gui,
    apply_pending_damage_custom_gui as dm_apply_pending_damage_custom_gui,
    resolve_pending_door_gui as dm_resolve_pending_door_gui,
    resolve_pending_legendary_resistance_gui as dm_resolve_pending_legendary_resistance_gui,
    batch_resolve_pending_actions as dm_batch_resolve_pending_actions,
)
from server.dm_travel_dialog import (
    open_travel_panel as dm_open_travel_panel
)
from server.dm_entity_dialogs import (
    open_combat_config as dm_open_combat_config,
    open_room_pin_dialog as dm_open_room_pin_dialog,
    open_assign_item_dialog as dm_open_assign_item_dialog,
    open_modify_hp_dialog as dm_open_modify_hp_dialog,
    open_conditions_dialog as dm_open_conditions_dialog,
    open_aura_dialog as dm_open_aura_dialog,
    open_light_source_dialog as dm_open_light_source_dialog,
    open_boss_config_dialog as dm_open_boss_config_dialog,
    open_spend_legendary_action_dialog as dm_open_spend_legendary_action_dialog,
    open_place_trap_dialog as dm_open_place_trap_dialog,
    remove_trap_at as dm_remove_trap_at,
    reset_trap_at as dm_reset_trap_at
)

class DM_GUI(DMCampaignSessionMixin):
    def __init__(self, master, initial_campaign=None):
        self.master = master; self.master.title("Dungeon Master - Server")
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.initial_campaign = initial_campaign
        self.audio_manager = AudioManager()
        self.gui_queue=queue.Queue()
        self.server=Server('', 5000, self.gui_queue)
        self.map_canvas = None # Il nostro nuovo componente
        self.map_outer_frame = None
        self.enable_3d_dice = True
        self.dice_sound_enabled = True
        self.dice_speed = "normal"
        self.dice_3d_overlay = None
        self.notebook = None
        self.chat_tabs = {}
        self.default_font = ("Georgia", 10)

        # Inizializza SessionLedger per il tracking live e la cronistoria
        from common.session_chronicle import SessionLedger
        c_name = self.initial_campaign.name if self.initial_campaign else "Campagna"
        s_date = getattr(self.initial_campaign, "start_date", {"year": 1492, "month": 1, "day": 1, "hour": 8}) if self.initial_campaign else {"year": 1492, "month": 1, "day": 1, "hour": 8}
        s_weather = getattr(self.initial_campaign, "start_weather", "Sereno") if self.initial_campaign else "Sereno"
        self.session_ledger = SessionLedger(
            campaign_name=c_name,
            start_game_date=s_date,
            current_game_date=s_date,
            current_weather=s_weather
        )
        setup_theme(self.master)
        self.setup_gui()
        
        # Se avviato con una campagna preparata, applicala immediatamente
        if self.initial_campaign:
            self.initial_campaign.apply_to_game_state(self.server.game_state)
            if hasattr(self, "lbl_campaign_name"):
                self.lbl_campaign_name.config(text=f"🏰 Campagna: {self.initial_campaign.name}")
            if self.server.game_state.current_map:
                self.fow_enabled_var.set(self.server.game_state.current_map.get("fow_enabled", False))
                self.redraw_map_and_players()
            self.log_to_chat(f"[SISTEMA] Campagna '{self.initial_campaign.name}' applicata con successo.")

            
        self._is_closing = False
        self._process_queue_job = None
        self._autosave_job = None
        self._listbox_player_names = []
        try:
            self.master.bind("<Destroy>", self._on_master_destroyed, add="+")
        except Exception:
            pass

        self.server_thread=threading.Thread(target=self.server.start, daemon=True); self.server_thread.start()
        self.voice_client = VoiceClient("127.0.0.1", 53912)
        self.voice_client.start()
        register_language_listener(self.on_language_changed)
        register_unit_listener(self.on_unit_changed)
        self._process_queue_job = safe_after(self.master, 100, self.process_queue)
        self._autosave_job = safe_after(self.master, 120000, self._run_periodic_autosave)

    def _resolve_autosave_path(self):
        env_auto = os.environ.get("DND_AUTOSAVE_PATH")
        if env_auto:
            return env_auto
        env_settings = os.environ.get("DND_SETTINGS_PATH")
        if env_settings:
            return os.path.join(os.path.dirname(os.path.abspath(env_settings)), "dm_session_autosave.json")
        from common.file_utils import get_writable_dir
        return os.path.join(get_writable_dir(), "client_data", "dm_session_autosave.json")

    def _run_periodic_autosave(self):
        if getattr(self, "_is_closing", False):
            return
        try:
            gs = getattr(getattr(self, "server", None), "game_state", None)
            if gs is not None:
                gs.save_session(self._resolve_autosave_path())
        except Exception as e:
            print(f"[AUTOSAVE] Errore salvataggio periodico sessione DM: {e}")
        if not getattr(self, "_is_closing", False) and hasattr(self, "master"):
            self._autosave_job = safe_after(self.master, 120000, self._run_periodic_autosave)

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
        self._autosave_job = None

    def get_player_name_from_listbox(self, index=None):
        """Restituisce il nome dell'entità alla riga index (o selezione corrente) senza fragilità di string-splitting."""
        if index is None:
            sel = self.player_listbox.curselection()
            if not sel:
                return None
            index = sel[0]
        if hasattr(self, "_listbox_player_names") and 0 <= index < len(self._listbox_player_names):
            return self._listbox_player_names[index]
        try:
            raw = self.player_listbox.get(index)
            if raw.startswith("---"):
                return None
            for pfx in ("➡️", "▶", "?", "[N]"):
                raw = raw.replace(pfx, "")
            raw = raw.strip()
            if " (HP" in raw:
                return raw.split(" (HP")[0].strip()
            if " [" in raw:
                return raw.split(" [")[0].strip()
            return raw.strip()
        except Exception:
            return None

    def get_selected_player(self):
        """Restituisce l'istanza Player selezionata nella player_listbox, oppure None."""
        name = self.get_player_name_from_listbox()
        return self.server.game_state.find_player(name) if name else None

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
            self._update_map_scale_pill()
            if self.map_canvas:
                self.map_canvas.redraw()

    def setup_menubar(self):
        menubar = tk.Menu(self.master)
        self.master.config(menu=menubar)
        self.main_menubar = menubar
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label=_t("menu_new_campaign"), command=self.open_new_campaign_dialog)
        file_menu.add_command(label=_t("menu_load_campaign"), command=self.open_load_campaign_dialog)
        file_menu.add_command(label=_t("menu_edit_active_campaign"), command=self.open_campaign_editor_dialog)
        file_menu.add_command(label=_t("menu_save_campaign", default="💾 Salva Campagna Attiva"), command=self.save_active_campaign)
        file_menu.add_command(label=_t("menu_save_campaign_as", default="💾 Salva Campagna Attiva con Nome..."), command=self.save_active_campaign_as)
        file_menu.add_command(label=_t("menu_close_campaign"), command=self.close_active_campaign)
        file_menu.add_separator()
        file_menu.add_command(label=_t("menu_live_flow", default="🧭 Flusso Live della Campagna (Ctrl+N)"), command=self.open_live_flow_controller)
        file_menu.add_command(label=_t("menu_session_chronicle", default="📜 Recap Fine Sessione & Cronistoria..."), command=self.open_session_chronicle_dialog)
        file_menu.add_command(label=_t("menu_campaign_journal", default="📓 Diario di Gruppo PG..."), command=self.open_campaign_journal_dialog)
        file_menu.add_separator()
        file_menu.add_command(label=_t("menu_load_map"), command=self.load_map_from_file)
        file_menu.add_command(label=_t("menu_manage_maps", default="🗺️ Gestione & Cambio Mappe..."), command=self.open_map_manager_dialog)
        file_menu.add_separator()
        file_menu.add_command(label=_t("menu_save_session"), command=self.save_session)
        file_menu.add_command(label=_t("menu_load_session"), command=self.load_session)
        file_menu.add_command(label=_t("menu_export_session_log"), command=self.export_session_log)
        file_menu.add_command(label=_t("menu_session_password", default="🔐 Password / PIN Sessione..."), command=self.open_session_password_dialog)
        file_menu.add_separator()
        file_menu.add_command(label=_t("menu_exit"), command=self.on_closing)
        menubar.add_cascade(label=_t("menu_file"), menu=file_menu)
        
        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label=_t("menu_encounter_builder"), command=self.open_encounter_builder)
        tools_menu.add_command(label=_t("menu_loot_gen"), command=self.open_loot_generator_dialog)
        tools_menu.add_command(label=_t("menu_npc_gen"), command=self.open_random_npc_dialog)
        tools_menu.add_command(label=_t("menu_srd_compendium"), command=self.open_srd_importer)
        tools_menu.add_separator()
        tools_menu.add_command(label=_t("menu_map_editor"), command=self.open_map_editor)
        tools_menu.add_command(label=_t("menu_download_maps"), command=self.open_map_downloader)
        tools_menu.add_command(label=_t("menu_calendar", default="📅 Calendario di Harptos..."), command=self.open_calendar_dialog)
        tools_menu.add_command(label=_t("menu_shops", default="🏬 Negozi & Empori..."), command=self.open_shop_dialog)
        tools_menu.add_command(label=_t("menu_travel_panel"), command=self.open_travel_panel)
        tools_menu.add_separator()
        tools_menu.add_command(label=_t("menu_quest_log"), command=self.open_quest_dialog)
        tools_menu.add_command(label=_t("menu_share_image"), command=self.share_image_handout)
        tools_menu.add_command(label=_t("menu_share_text"), command=self.share_text_handout)
        tools_menu.add_command(label=_t("menu_starter_pack"), command=self.open_campaign_starter_kit_dialog)
        tools_menu.add_separator()
        tools_menu.add_command(label=_t("menu_manuals"), command=self.open_manuals_dialog)
        tools_menu.add_command(label=_t("tool_command_palette"), command=self.open_command_palette)
        tools_menu.add_command(label=_t("menu_automation_settings"), command=self.open_automation_settings_dialog)
        tools_menu.add_command(label=_t("menu_optional_rules_workbench", default="📕 Regole Opzionali & Generatori 5e..."), command=self.open_optional_rules_tools_dialog)
        menubar.add_cascade(label=_t("menu_tools"), menu=tools_menu)

        # Menu Visualizza / View
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label=_t("menu_toggle_sidebar_dm", default="Barra Laterale DM (Ctrl+B)"), command=self.toggle_sidebar, accelerator="Ctrl+B")
        view_menu.add_command(label="🖥️ Finestra Mappa Giocatori (Secondo Schermo)", command=self.open_player_display_window)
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
        self.master.title(f"{_t('app_title')} • Dungeon Master")
        self.setup_menubar()

        # Aggiorna tab del notebook destro
        if hasattr(self, 'right_notebook'):
            tab_labels = (
                ("tab_chat", "tab_chat_log"),
                ("tab_combat", "tab_party_initiative"),
                ("tab_bestiario", "tab_bestiary"),
                ("tab_world", "tab_world"),
                ("tab_audio", "tab_audio_sfx"),
            )
            for attr_name, i18n_key in tab_labels:
                tab_widget = getattr(self, attr_name, None)
                if tab_widget is not None:
                    try:
                        self.right_notebook.tab(tab_widget, text=_t(i18n_key))
                    except Exception:
                        pass

        # Aggiorna Bestiario
        if hasattr(self, 'lbl_bestiary_header'):
            self.lbl_bestiary_header.config(text=_t("lbl_bestiary_header"))
        if hasattr(self, 'btn_bestiary_search'):
            self.btn_bestiary_search.config(text=_t("search"))
        if hasattr(self, 'btn_bestiary_spawn'):
            self.btn_bestiary_spawn.config(text=_t("btn_spawn_on_map"))
        if hasattr(self, 'btn_bestiary_full'):
            self.btn_bestiary_full.config(text=_t("btn_full_sheet"))

        # Aggiorna Chat e Voice
        if hasattr(self, 'btn_dm_chat_send'):
            self.btn_dm_chat_send.config(text=_t("btn_send"))
        if hasattr(self, 'btn_dm_chat_dice'):
            self.btn_dm_chat_dice.config(text=_t("btn_dice_formula", default="🧮 Formula..."))
        if hasattr(self, 'voice_status_lbl'):
            self.voice_status_lbl.config(text=_t("voice_server_active"))

        # Aggiorna Controlli Combattimento
        if hasattr(self, 'lbl_combatants_hdr'):
            self.lbl_combatants_hdr.config(text=_t("dm_combatants_header"))
        if hasattr(self, 'lbl_round'):
            curr_rnd = getattr(self.server.game_state, 'round_number', 1) if hasattr(self, 'server') and hasattr(self.server, 'game_state') else 1
            self.lbl_round.config(text=_t("lbl_round_num", round=curr_rnd))
        if hasattr(self, 'btn_prev_turn'):
            self.btn_prev_turn.config(text=_t("btn_prev_turn"))
        if hasattr(self, 'btn_next_turn'):
            self.btn_next_turn.config(text=_t("btn_next_turn"))
        if hasattr(self, 'btn_hide_reveal'):
            self.btn_hide_reveal.config(text=_t("btn_hide_reveal"))
        if hasattr(self, 'npc_actions_frame'):
            self.npc_actions_frame.config(text=_t("npc_actions_header"))
        if hasattr(self, 'btn_combat'):
            is_combat = getattr(self.server.game_state, 'combat_active', False) if hasattr(self, 'server') and hasattr(self.server, 'game_state') else False
            self.btn_combat.config(text=_t("btn_start_combat") if not is_combat else _t("btn_end_combat"))
        if hasattr(self, 'btn_campaign_encounter'):
            self.btn_campaign_encounter.config(text=_t("btn_deploy_prepared"))
        if hasattr(self, 'btn_mass_npc_initiative'):
            self.btn_mass_npc_initiative.config(text=_t("btn_roll_all_npcs"))
        if hasattr(self, 'btn_add_npc'):
            self.btn_add_npc.config(text=_t("btn_add_manual_npc"))
        if hasattr(self, 'btn_encounter_builder'):
            self.btn_encounter_builder.config(text=_t("btn_encounter_builder", default="⚔️ Encounter Builder"))
        if hasattr(self, 'btn_split_loot'):
            self.btn_split_loot.config(text=_t("btn_split_loot"))

        # Aggiorna Barra Mappa e Controlli FoW
        if hasattr(self, 'lbl_map_title'):
            self.lbl_map_title.config(text=_t("dm_tactical_map"))
        if hasattr(self, 'lbl_fow_tool'):
            self.lbl_fow_tool.config(text=_t("fow_tool_label"))
        if hasattr(self, 'map_tool_combo'):
            self.map_tool_combo['values'] = (_t("fow_mode_move"), _t("fow_mode_erase"), _t("fow_mode_draw"))
            curr_mode = self.fow_mode_var.get()
            if curr_mode in ("Cancella Nebbia", "Erase Fog", _t("fow_mode_erase")):
                self.fow_mode_var.set(_t("fow_mode_erase"))
            elif curr_mode in ("Disegna Nebbia", "Draw Fog", _t("fow_mode_draw")):
                self.fow_mode_var.set(_t("fow_mode_draw"))
            else:
                self.fow_mode_var.set(_t("fow_mode_move"))
        if hasattr(self, 'chk_player_view'):
            self.chk_player_view.config(text=_t("fow_player_view"))
        if hasattr(self, 'btn_send_fow'):
            self.btn_send_fow.config(text=_t("fow_send_btn"))
        if hasattr(self, 'fow_options_btn'):
            self.fow_options_btn.config(text=_t("fow_options_btn"))
            self.setup_fow_options_menu()

        # Aggiorna Tab Mondo
        if hasattr(self, 'btn_live_flow'):
            self.btn_live_flow.config(text=_t("btn_live_flow", default="🧭 Flusso Live"))
        if hasattr(self, 'btn_chronicle'):
            self.btn_chronicle.config(text=_t("btn_session_chronicle", default="📜 Recap Sessione"))
        if hasattr(self, 'btn_journal'):
            self.btn_journal.config(text=_t("btn_campaign_journal", default="📓 Diario di Gruppo PG"))
        if hasattr(self, 'btn_switch_scene'):
            self.btn_switch_scene.config(text=_t("btn_switch_scene"))
        if hasattr(self, 'lbl_time_mgmt'):
            self.lbl_time_mgmt.config(text=_t("time_mgmt_header"))
        if hasattr(self, 'btn_add_1h'):
            self.btn_add_1h.config(text=_t("time_add_1h"))
        if hasattr(self, 'btn_add_8h'):
            self.btn_add_8h.config(text=_t("time_add_8h"))
        if hasattr(self, 'btn_add_1d'):
            self.btn_add_1d.config(text=_t("time_add_1d"))
        if hasattr(self, 'btn_calendar'):
            self.btn_calendar.config(text=_t("btn_open_calendar"))
        if hasattr(self, 'btn_quests'):
            self.btn_quests.config(text=_t("btn_open_quests"))
        if hasattr(self, 'btn_shops'):
            self.btn_shops.config(text=_t("btn_open_shops"))
        if hasattr(self, 'btn_travel'):
            self.btn_travel.config(text=_t("btn_travel_panel"))
        if hasattr(self, 'lbl_weather_hdr'):
            self.lbl_weather_hdr.config(text=_t("weather_header"))
        if hasattr(self, 'weather_combo'):
            self.weather_combo['values'] = [_t("weather_clear"), _t("weather_rain"), _t("weather_storm"), _t("weather_snow"), _t("weather_fog"), _t("weather_darkness")]

        # Aggiorna Tab Audio
        if hasattr(self, 'lbl_audio_lib'):
            self.lbl_audio_lib.config(text=_t("audio_library_header"))
        if hasattr(self, 'lbl_audio_desc'):
            self.lbl_audio_desc.config(text=_t("audio_library_desc"))
        if hasattr(self, 'btn_import_audio'):
            self.btn_import_audio.config(text=_t("audio_upload_btn"))
        if hasattr(self, 'audio_tree'):
            try:
                self.audio_tree.heading("Nome", text=_t("audio_col_name"))
                self.audio_tree.heading("Tipo", text=_t("audio_col_type"))
                self.audio_tree.heading("Durata", text=_t("audio_col_duration"))
            except Exception:
                pass

        # Aggiorna Menu Contestuale
        if hasattr(self, 'setup_player_context_menu'):
            self.setup_player_context_menu()

        self.update_state()

    def setup_fow_options_menu(self):
        if not hasattr(self, 'fow_options_btn'):
            return
        self.fow_options_menu = tk.Menu(self.fow_options_btn, tearoff=0)
        self.fow_options_btn["menu"] = self.fow_options_menu
        self.fow_options_menu.add_checkbutton(label=_t("fow_menu_enable"), variable=self.fow_enabled_var, command=self.toggle_fow)
        self.fow_options_menu.add_separator()
        self.fow_options_menu.add_command(label=_t("fow_menu_hide_all"), command=self.hide_all_fow)
        self.fow_options_menu.add_command(label=_t("fow_menu_reveal_all"), command=self.reveal_all_fow)

    def setup_player_context_menu(self):
        self.player_menu = tk.Menu(
            self.master, tearoff=0,
            bg=SURFACE_COLOR, fg=TEXT_COLOR,
            activebackground=ACCENT_GOLD, activeforeground=TEXT_DARK,
            font=self.default_font
        )
        self.player_menu.add_command(label="🎯 Punta come Bersaglio", command=self.target_selected_player)
        self.player_menu.add_command(label="❌ Rimuovi Bersaglio", command=lambda: self.map_canvas.clear_target())
        self.player_menu.add_separator()
        self.player_menu.add_command(label="🤼 Tenta Lotta (Grapple RAW)", command=self.grapple_selected_player)
        self.player_menu.add_command(label="💨 Spinta: Atterra Prono (Shove)", command=lambda: self.shove_selected_player("prone"))
        self.player_menu.add_command(label="💨 Spinta: Indietro 5ft (Push)", command=lambda: self.shove_selected_player("push"))
        self.player_menu.add_separator()
        self.player_menu.add_command(label=_t("ctx_view_sheet"), command=self.view_player_sheet)
        self.player_menu.add_command(label=_t("ctx_assign_item"), command=self.open_assign_item_dialog)
        self.player_menu.add_command(label=_t("ctx_modify_hp"), command=self.open_modify_hp_dialog)
        self.player_menu.add_command(label=_t("ctx_modify_conditions"), command=self.open_conditions_dialog)
        self.player_menu.add_command(label="💀 Tira Death Save (d20)", command=self.roll_selected_death_save)
        self.player_menu.add_command(label=_t("ctx_execute_action"), command=self.open_action_dialog)
        self.player_menu.add_command(label="🐲 Arma a Soffio (Targeting AoE)...", command=self.start_dm_breath_weapon_targeting)
        self.player_menu.add_command(label=_t("ctx_set_aura"), command=self.open_aura_dialog)
        self.player_menu.add_command(label=_t("ctx_light_source"), command=self.open_light_source_dialog)
        self.player_menu.add_command(label="📐 Imposta Quota / Altitudine (3D)...", command=self.open_elevation_dialog)
        self.player_menu.add_command(label=_t("ctx_config_boss"), command=self.open_boss_config_dialog)
        self.player_menu.add_command(label=_t("ctx_spend_legendary"), command=self.open_spend_legendary_action_dialog)
        self.player_menu.add_command(label=_t("ctx_set_owner"), command=self.open_set_owner_dialog)
        self.player_menu.add_command(label=_t("ctx_open_private_chat"), command=self.open_private_chat_from_context)
        self.player_menu.add_command(label="🖼️ Imposta Immagine / Token...", command=self.open_set_token_image_dialog)
        self.player_menu.add_separator()
        self.player_menu.add_command(label="⚡ Tira Iniziativa Multipla (Gruppo)", command=self.roll_group_initiative)
        self.player_menu.add_command(label="🗑️ Elimina Token Multipli (Gruppo)", command=self.delete_selected_group)
        self.player_menu.add_separator()
        size_menu = tk.Menu(
            self.player_menu, tearoff=0,
            bg=SURFACE_COLOR, fg=TEXT_COLOR,
            activebackground=ACCENT_GOLD, activeforeground=TEXT_DARK,
            font=self.default_font
        )
        size_menu.add_command(label=_t("size_tiny"), command=lambda: self.set_selected_player_size("tiny"))
        size_menu.add_command(label=_t("size_small"), command=lambda: self.set_selected_player_size("small"))
        size_menu.add_command(label=_t("size_medium"), command=lambda: self.set_selected_player_size("medium"))
        size_menu.add_command(label=_t("size_large"), command=lambda: self.set_selected_player_size("large"))
        size_menu.add_command(label=_t("size_huge"), command=lambda: self.set_selected_player_size("huge"))
        size_menu.add_command(label=_t("size_gargantuan"), command=lambda: self.set_selected_player_size("gargantuan"))
        self.player_menu.add_cascade(label=_t("token_size_menu"), menu=size_menu)
        self.player_menu.add_command(label=_t("ctx_toggle_gm_layer"), command=self.toggle_selected_player_gm_layer)
        self.player_menu.add_separator()
        self.player_menu.add_command(label=_t("ctx_toggle_combat"), command=self.toggle_player_combat_status)
        self.player_menu.add_command(label=_t("ctx_toggle_party"), command=self.toggle_party_status)
        self.player_menu.add_command(label=_t("ctx_toggle_inspiration"), command=self.toggle_inspiration)
        self.player_menu.add_separator()
        self.player_menu.add_command(label=_t("ctx_remove_entity"), command=self.remove_entity)

    def setup_gui(self):
        # 1. MENU BAR GLOBALE
        self.setup_menubar()
        
        # 2. LAYOUT PRINCIPALE (3 Colonne: Sinistra=Toolbar, Centro=Mappa, Destra=Notebook)
        main_frame = ttk.Frame(self.master, padding="10 10 10 10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        self.main_frame = main_frame
        main_frame.columnconfigure(0, weight=0)
        main_frame.columnconfigure(1, weight=1)
        main_frame.columnconfigure(2, weight=0, minsize=360)
        main_frame.rowconfigure(0, weight=1)
        
        # --- COLONNA 0: LEFT TOOLBAR (Strumenti Esclusivi del Master) ---
        left_toolbar = tk.Frame(main_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=6)
        left_toolbar.grid(row=0, column=0, sticky="ns", padx=(0, 6))
        
        # Gruppo 1: AoE & Lavagna Tattica (Navigazione/Pan/Righello/Zoom ora nell'HUD Mappa)
        self.btn_aoe = ttk.Button(left_toolbar, text="💥", width=3, style="Tool.TButton", command=self.open_aoe_dialog)
        self.btn_aoe.pack(pady=2)
        ToolTip(self.btn_aoe, lambda: _t("tool_aoe"))
        
        self.btn_clear_aoe = ttk.Button(left_toolbar, text="🧹", width=3, style="Tool.TButton", command=self.clear_aoes)
        self.btn_clear_aoe.pack(pady=2)
        ToolTip(self.btn_clear_aoe, lambda: _t("tool_clear_aoe"))

        self.btn_pen = ttk.Button(left_toolbar, text="✏️", width=3, style="Tool.TButton", command=self.toggle_whiteboard_pen)
        self.btn_pen.pack(pady=2)
        ToolTip(self.btn_pen, lambda: _t("tool_pen"))

        self.btn_clear_drawings = ttk.Button(left_toolbar, text="🗑️", width=3, style="Tool.TButton", command=self.clear_whiteboard_drawings)
        self.btn_clear_drawings.pack(pady=2)
        ToolTip(self.btn_clear_drawings, lambda: _t("tool_clear_drawings"))
        
        tk.Frame(left_toolbar, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=4)
        
        # Gruppo 2: Elementi Interattivi Mappa & Ambiente
        self.teleport_mode_var = tk.BooleanVar(value=False)
        btn_teleport = ttk.Checkbutton(
            left_toolbar, text="🌀", width=3, style="Toolbutton", variable=self.teleport_mode_var,
            command=lambda: self._on_dm_checktool_toggled("teleport")
        )
        btn_teleport.pack(pady=2)
        ToolTip(btn_teleport, "Teletrasporto / Transizione Mappa (Click su esagono per impostare teleport)")

        self.door_mode_var = tk.BooleanVar(value=False)
        self.btn_door = ttk.Checkbutton(
            left_toolbar, text="🚪", width=3, style="Toolbutton", variable=self.door_mode_var,
            command=lambda: self._on_dm_checktool_toggled("door")
        )
        self.btn_door.pack(pady=2)
        ToolTip(self.btn_door, "Porte Interattive 5e (Click per aggiungere o gestire porte: aperta, chiusa, serrata, segreta)")

        self.room_pin_mode_var = tk.BooleanVar(value=False)
        self.btn_room_pin = ttk.Checkbutton(
            left_toolbar, text="📌", width=3, style="Toolbutton", variable=self.room_pin_mode_var,
            command=lambda: self._on_dm_checktool_toggled("room_pin")
        )
        self.btn_room_pin.pack(pady=2)
        ToolTip(self.btn_room_pin, "Spille Stanza DM (Note segrete e testo da leggere al gruppo)")

        self.terrain_paint_mode = False
        self.active_terrain_brush = "fango"
        self.btn_terrain = ttk.Button(left_toolbar, text="🪨", width=3, style="Tool.TButton", command=self.toggle_terrain_paint_tool)
        self.btn_terrain.pack(pady=2)
        ToolTip(self.btn_terrain, "Pennello Terreno Difficile (Click per dipingere Fango/Ghiaccio/Rovi/Macerie/Palude)")

        tk.Frame(left_toolbar, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=4)

        # Gruppo 3: Consultazione & Ricerca Rapida
        btn_manuals = ttk.Button(left_toolbar, text="📖", width=3, style="Tool.TButton", command=self.open_manuals_dialog)
        btn_manuals.pack(pady=2)
        ToolTip(btn_manuals, lambda: _t("tool_manuals"))

        btn_palette = ttk.Button(left_toolbar, text="🔍", width=3, style="Tool.TButton", command=self.open_command_palette)
        btn_palette.pack(pady=2)
        ToolTip(btn_palette, lambda: _t("tool_command_palette"))

        # Pulsante rapido Schermo Intero e Dadi 3D in fondo alla barra
        self.btn_fullscreen = ttk.Button(left_toolbar, text="⛶", width=3, style="Tool.TButton", command=self.toggle_fullscreen)
        self.btn_fullscreen.pack(side=tk.BOTTOM, pady=(0, 2))
        ToolTip(self.btn_fullscreen, lambda: _t("menu_fullscreen"))

        self.btn_3d_dice = ttk.Button(left_toolbar, text="🎲", width=3, style="Tool.TButton", command=self.toggle_3d_dice)
        self.btn_3d_dice.pack(side=tk.BOTTOM, pady=(0, 2))
        ToolTip(self.btn_3d_dice, lambda: _t("tooltip_toggle_3d_dice"))
        
        # --- COLONNA 1: MAPPA (Viewport & Header a 2 Livelli Anti-Overflow) ---
        map_outer_frame = ttk.Frame(main_frame)
        map_outer_frame.grid(row=0, column=1, sticky="nsew", padx=4)
        self.map_outer_frame = map_outer_frame
        
        # LIVELLO 1: Barra Stato Mondo & Mappa (2 Righe Compatte per Fit 1024x720+)
        map_top_bar = tk.Frame(map_outer_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=6, pady=3)
        map_top_bar.pack(fill=tk.X, pady=(0, 3))

        self.lbl_map_title = tk.Label(map_top_bar, text=_t("dm_tactical_map"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_map_title.pack(side=tk.LEFT, padx=(2, 6))

        pills_frame = tk.Frame(map_top_bar, bg=SURFACE_COLOR)
        pills_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        pills_r1 = tk.Frame(pills_frame, bg=SURFACE_COLOR)
        pills_r1.pack(fill=tk.X)
        pills_r2 = tk.Frame(pills_frame, bg=SURFACE_COLOR)
        pills_r2.pack(fill=tk.X, pady=(2, 0))

        self.top_status_time_lbl = tk.Label(
            pills_r1, text=f"☀️ 08:00 ({_t('period_morning')})", font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_time_lbl.pack(side=tk.LEFT, padx=2)
        self.top_status_time_lbl.bind("<Button-1>", self._show_time_fast_menu)
        ToolTip(self.top_status_time_lbl, "Orologio Campagna (Clicca per avanzare il tempo o aprire il calendario)")

        self.top_status_weather_lbl = tk.Label(
            pills_r1, text=f"🌤️ {_t('weather_clear')}", font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_weather_lbl.pack(side=tk.LEFT, padx=2)
        self.top_status_weather_lbl.bind("<Button-1>", self._show_weather_fast_menu)
        ToolTip(self.top_status_weather_lbl, "Clima & Oscurità ambientale 5e (Clicca per cambiare rapidamente)")

        self.top_status_combat_lbl = tk.Label(
            pills_r1, text=_t("status_exploration"), font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1
        )
        self.top_status_combat_lbl.pack(side=tk.LEFT, padx=2)

        self.top_status_automation_lbl = tk.Label(
            pills_r1, text="⚡ Full Auto", font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=ACCENT_GREEN, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_automation_lbl.pack(side=tk.RIGHT, padx=2)
        self.top_status_automation_lbl.bind("<Button-1>", lambda e: self.open_automation_settings_dialog())
        ToolTip(self.top_status_automation_lbl, "Stile Gestione Campagna (Clicca per configurare)")

        self.top_status_scale_lbl = tk.Label(
            pills_r2, text="🗺️ 1 hex = 5 ft", font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_scale_lbl.pack(side=tk.LEFT, padx=2)
        self.top_status_scale_lbl.bind("<Button-1>", self._show_map_scale_menu)
        ToolTip(self.top_status_scale_lbl, "Scala Mappa Attiva (Clicca per cambiare scala del righello)")

        self.top_status_grid_lbl = tk.Label(
            pills_r2, text="🌐 Griglia: Esagonale", font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_grid_lbl.pack(side=tk.LEFT, padx=2)
        self.top_status_grid_lbl.bind("<Button-1>", self._show_grid_type_menu)
        ToolTip(self.top_status_grid_lbl, lambda: _t("grid_type_menu"))

        self.top_status_env_lbl = tk.Label(
            pills_r2, text=_t("map_env_outdoor"), font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=ACCENT_GREEN, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_env_lbl.pack(side=tk.LEFT, padx=2)
        self.top_status_env_lbl.bind("<Button-1>", lambda e: self.toggle_map_outdoor())
        ToolTip(self.top_status_env_lbl, lambda: _t("map_env_tooltip"))

        self.top_status_map_lbl = tk.Label(
            pills_r2, text="🗺️ Mappe", font=FONT_SMALL,
            bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=5, pady=1,
            highlightbackground=BORDER_COLOR, highlightthickness=1, cursor="hand2"
        )
        self.top_status_map_lbl.pack(side=tk.LEFT, padx=2)
        self.top_status_map_lbl.bind("<Button-1>", lambda e: self.open_map_manager_dialog())
        ToolTip(self.top_status_map_lbl, "Gestisci, crea, ridimensiona o cambia mappa di sessione")
        
        # LIVELLO 2: Barra Dedicata Controlli Nebbia di Guerra (FoW) & Visione
        fow_toolbar = tk.Frame(map_outer_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=3)
        fow_toolbar.pack(fill=tk.X, pady=(0, 5))
        
        self.fow_enabled_var = tk.BooleanVar(value=False)
        self.fow_mode_var = tk.StringVar(value=_t("fow_mode_move"))
        
        tk.Label(fow_toolbar, text="☁️ Nebbia:", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT, padx=(0, 6))
        self.lbl_fow_tool = tk.Label(fow_toolbar, text=_t("fow_tool_label"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        self.lbl_fow_tool.pack(side=tk.LEFT, padx=(0, 4))
        
        self.map_tool_combo = ttk.Combobox(fow_toolbar, textvariable=self.fow_mode_var, state="readonly", width=15)
        self.map_tool_combo['values'] = (_t("fow_mode_move"), _t("fow_mode_erase"), _t("fow_mode_draw"))
        self.map_tool_combo.pack(side=tk.LEFT, padx=3)
        self.map_tool_combo.bind("<<ComboboxSelected>>", self._on_fow_mode_selected)

        self.fow_brush_radius_var = tk.IntVar(value=0)
        self.lbl_fow_brush = tk.Label(fow_toolbar, text=_t("fow_brush_radius"), font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        self.lbl_fow_brush.pack(side=tk.LEFT, padx=(6, 2))
        self.fow_brush_combo = ttk.Combobox(fow_toolbar, textvariable=self.fow_brush_radius_var, values=[0, 1, 2, 3], state="readonly", width=3)
        self.fow_brush_combo.pack(side=tk.LEFT, padx=(0, 6))
        ToolTip(self.fow_brush_combo, "Raggio del Pennello Nebbia (0 = singolo esagono, 1-3 = area)")
        
        self.dm_player_view_var = tk.BooleanVar(value=False)
        self.chk_player_view = ttk.Checkbutton(fow_toolbar, text=_t("fow_player_view"), variable=self.dm_player_view_var, command=self.redraw_map_and_players)
        self.chk_player_view.pack(side=tk.LEFT, padx=4)

        self.fow_options_btn = ttk.Menubutton(fow_toolbar, text=_t("fow_options_btn"))
        self.setup_fow_options_menu()
        self.fow_options_btn.pack(side=tk.RIGHT, padx=(3, 0))

        self.btn_send_fow = ttk.Button(fow_toolbar, text=_t("fow_send_btn"), command=self._broadcast_fow_update, style="Success.TButton")
        self.btn_send_fow.pack(side=tk.RIGHT, padx=4)
        
        self.map_viewport_frame = tk.Frame(map_outer_frame, bg="#121316")
        self.map_viewport_frame.pack(fill=tk.BOTH, expand=True)

        self.map_canvas = HexMapCanvas(self.map_viewport_frame, bg="#121316")
        self.map_canvas.is_dm = True
        self.map_canvas.pack(fill=tk.BOTH, expand=True)
        self.map_canvas.set_on_click_callback(self.on_hex_clicked)
        self.map_canvas.on_token_drop_callback = self.on_token_drop
        self.map_canvas.on_tokens_group_drop_callback = self.on_tokens_group_drop
        self.map_canvas.set_on_ping_callback(self.on_ping_callback)
        self.map_canvas.set_on_hex_right_click_callback(self.on_hex_right_clicked)
        self.map_canvas.is_hex_click_priority_callback = self._is_dm_hex_click_priority
        self.map_canvas.on_token_select_callback = self.on_map_token_selected
        self.map_canvas.on_token_double_click_callback = self._on_dm_token_double_click
        self.map_canvas.on_hex_drag_callback = self._on_hex_drag_paint
        self.map_canvas.on_hex_drag_end_callback = self._on_hex_drag_paint_end
        self.map_canvas.on_tool_mode_changed_callback = self._on_canvas_tool_mode_changed
        self.map_canvas.set_on_wall_toggle_callback(self._on_dm_wall_toggle)
        self.map_canvas.set_on_cover_toggle_callback(self._on_dm_cover_toggle)
        self.map_canvas.set_on_draw_callback(self._on_dm_draw)

        # --- VTT FLOATING HUD BAR (Allineata al Client Giocatore) ---
        self.vtt_hud_bar = tk.Frame(self.map_viewport_frame, bg=SURFACE_COLOR, highlightbackground=BORDER_GOLD, highlightthickness=1, padx=4, pady=3)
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
        ToolTip(self.btn_hud_center, "Centra Mappa")
        self.btn_center_map = self.btn_hud_center

        self.btn_hud_ruler = ttk.Button(self.vtt_hud_bar, text="📏", width=3, style="Hud.TButton", command=self.toggle_ruler_mode)
        self.btn_hud_ruler.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_ruler, "Righello Distanze 5e (Misura in ft/m)")
        self.btn_hud_measure = self.btn_hud_ruler
        self.btn_ruler = self.btn_hud_ruler

        self.btn_hud_pan = ttk.Button(self.vtt_hud_bar, text="✋", width=3, style="Hud.TButton", command=self.toggle_pan_mode)
        self.btn_hud_pan.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_pan, "Sposta Mappa (Pan - Scorciatoia: Spazio / H)")
        self.btn_pan = self.btn_hud_pan

        tk.Frame(self.vtt_hud_bar, bg=BORDER_COLOR, width=1, height=18).pack(side=tk.LEFT, padx=4)

        self.btn_hud_toggle_sidebar = ttk.Button(self.vtt_hud_bar, text="▶", width=3, style="HudGold.TButton", command=self.toggle_sidebar)
        self.btn_hud_toggle_sidebar.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_hud_toggle_sidebar, "Comprimi / Espandi Barra Laterale DM (Ctrl+B)")
        
        # --- COLONNA 2: RIGHT SIDEBAR (Notebook Dark Fantasy) ---
        self.sidebar_collapsed = False
        right_panel = ttk.Frame(main_frame, width=370)
        self.right_panel = right_panel
        right_panel.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        self.right_panel_hdr = tk.Frame(right_panel, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=5)
        self.right_panel_hdr.pack(fill=tk.X, pady=(0, 4))
        tk.Label(self.right_panel_hdr, text="🧭 Plancia DM", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).pack(side=tk.LEFT)
        self.btn_collapse_panel = tk.Button(
            self.right_panel_hdr, text="▶ Comprimi", font=FONT_SMALL, relief=tk.FLAT, bd=0, padx=6, pady=2,
            bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, activebackground=BORDER_COLOR, activeforeground=TEXT_COLOR,
            command=self.toggle_sidebar
        )
        self.btn_collapse_panel.pack(side=tk.RIGHT)
        
        self.right_notebook = ttk.Notebook(right_panel)
        self.right_notebook.pack(fill=tk.BOTH, expand=True)
        
        # Tab 1 ("Chat & Log")
        tab_chat = ttk.Frame(self.right_notebook)
        self.tab_chat = tab_chat
        self.right_notebook.add(tab_chat, text=_t("tab_chat_log"))
        
        self.notebook = ttk.Notebook(tab_chat)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=0)
        self.create_chat_tab("Sistema")

        # Contenitore Azioni in Sospeso (Decisioni DM per Danni / Porte / ecc.)
        self.pending_actions_container = tk.Frame(tab_chat, bg=SURFACE_COLOR_ALT, highlightbackground=ACCENT_GOLD, highlightthickness=1, padx=6, pady=6)
        
        # 1-Click Quick Dice Strip (DM)
        dm_quick_dice_strip = tk.Frame(tab_chat, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=4, pady=3)
        self.dm_quick_dice_strip = dm_quick_dice_strip
        dm_quick_dice_strip.pack(fill=tk.X, pady=(4, 0))
        tk.Label(dm_quick_dice_strip, text="🎲", font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD).pack(side=tk.LEFT, padx=(2, 4))
        for die_sides in (4, 6, 8, 10, 12, 20, 100):
            d_btn = ttk.Button(dm_quick_dice_strip, text=f"d{die_sides}", width=4 if die_sides == 100 else 3, style="QuickDie.TButton")
            d_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
            d_btn.bind("<ButtonRelease-1>", lambda e, s=die_sides: self.quick_roll_dm_die(s, e))
            if die_sides == 20:
                ToolTip(d_btn, "Click: Tira 1d20 | Shift+Click: Vantaggio | Ctrl+Click: Svantaggio")
            else:
                ToolTip(d_btn, f"Tiro rapido 1d{die_sides}")

        # Chat Input Frame
        chat_input_frame = ttk.Frame(tab_chat)
        chat_input_frame.pack(fill=tk.X, pady=(4, 3))
        self.chat_entry = ttk.Entry(chat_input_frame)
        self.chat_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.chat_entry.bind("<Return>", lambda e: self.send_dm_chat())
        self.btn_dm_chat_send = ttk.Button(chat_input_frame, text=_t("btn_send"), command=self.send_dm_chat, style="Primary.TButton")
        self.btn_dm_chat_send.pack(side=tk.LEFT)
        self.btn_dm_chat_dice = ttk.Button(chat_input_frame, text=_t("btn_dice_formula", default="🧮 Formula..."), command=self.roll_dice_dialog, style="Gold.TButton")
        self.btn_dm_chat_dice.pack(side=tk.LEFT, padx=(4, 0))
        ToolTip(self.btn_dm_chat_dice, "Apri finestra tiro dadi con formula personalizzata (es. 2d6+3) e vantaggio/svantaggio")

        # Barra Voice Discord-like
        self.voice_controls_frame = tk.Frame(tab_chat, bg=SURFACE_COLOR_ALT, highlightbackground=BORDER_COLOR, highlightthickness=1, pady=4, padx=6)
        self.voice_controls_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=(4, 0))
        self.voice_status_lbl = tk.Label(self.voice_controls_frame, text=_t("voice_server_active"), bg=SURFACE_COLOR_ALT, fg=ACCENT_GREEN, font=FONT_SMALL)
        self.voice_status_lbl.pack(side=tk.LEFT, padx=3)
        self.btn_deafen = tk.Button(self.voice_controls_frame, text=" 🎧 ", bg=SURFACE_COLOR, fg="white", activebackground=SURFACE_COLOR_ALT, relief=tk.FLAT, bd=0, command=self.toggle_deafen)
        self.btn_deafen.pack(side=tk.RIGHT, padx=2)
        ToolTip(self.btn_deafen, _t("tooltip_deafen"))
        self.btn_mute = tk.Button(self.voice_controls_frame, text=" 🎤 ", bg=SURFACE_COLOR, fg="white", activebackground=SURFACE_COLOR_ALT, relief=tk.FLAT, bd=0, command=self.toggle_mute)
        self.btn_mute.pack(side=tk.RIGHT, padx=2)
        ToolTip(self.btn_mute, _t("tooltip_mute_mic"))
        
        # Tab 2 ("Iniziativa & PG" - Layout Compatto a Griglie)
        tab_combat = ttk.Frame(self.right_notebook, padding=4)
        self.tab_combat = tab_combat
        self.right_notebook.add(tab_combat, text=_t("tab_party_initiative"))
        
        combat_hdr_row = tk.Frame(tab_combat, bg=BG_COLOR)
        combat_hdr_row.pack(fill=tk.X, pady=(0, 2))
        self.lbl_combatants_hdr = tk.Label(combat_hdr_row, text=_t("dm_combatants_header"), font=FONT_HEADER, bg=BG_COLOR, fg=ACCENT_GOLD)
        self.lbl_combatants_hdr.pack(side=tk.LEFT)
        
        # Combat Banner Card (Iniziativa - visibile a combattimento attivo)
        self.combat_controls_frame = tk.Frame(tab_combat, bg=SURFACE_COLOR, highlightbackground=ACCENT_GOLD, highlightthickness=1, padx=8, pady=5)
        
        combat_top_row = tk.Frame(self.combat_controls_frame, bg=SURFACE_COLOR)
        combat_top_row.pack(fill=tk.X, pady=(0, 3))
        curr_rnd = getattr(self.server.game_state, 'round_number', 1) if hasattr(self, 'server') and hasattr(self.server, 'game_state') else 1
        self.lbl_round = tk.Label(combat_top_row, text=_t("lbl_round_num", round=curr_rnd), font=("Georgia", 11, "bold"), bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_round.pack(side=tk.LEFT)
        
        turn_nav_frame = tk.Frame(self.combat_controls_frame, bg=SURFACE_COLOR)
        turn_nav_frame.pack(fill=tk.X)
        self.btn_prev_turn = ttk.Button(turn_nav_frame, text=_t("btn_prev_turn"), command=self.prev_turn_gui, state=tk.DISABLED)
        self.btn_prev_turn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ToolTip(self.btn_prev_turn, "Torna al turno precedente (Alt+Freccia Sinistra)")
        self.btn_next_turn = ttk.Button(turn_nav_frame, text=_t("btn_next_turn"), command=self.next_turn_gui, state=tk.DISABLED, style="Primary.TButton")
        self.btn_next_turn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))
        ToolTip(self.btn_next_turn, "Passa al turno successivo (Alt+Freccia Destra)")
        
        # Container Player Listbox (espandibile verticalmente)
        list_frame = tk.Frame(tab_combat, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.combat_list_frame = list_frame
        list_frame.pack(fill=tk.BOTH, expand=True, side=tk.TOP, pady=(0, 2))

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.player_listbox = tk.Listbox(
            list_frame, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=FONT_MAIN, height=6,
            selectbackground=ACCENT_GOLD, selectforeground=TEXT_DARK,
            selectmode=tk.EXTENDED,
            borderwidth=0, relief="flat", highlightthickness=0, yscrollcommand=scrollbar.set
        )
        self.player_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.player_listbox.yview)
        self.player_listbox.bind("<Double-Button-1>", self.on_player_double_clicked)
        self.player_listbox.bind("<Alt-Double-Button-1>", self.open_private_chat_from_list)
        self.player_listbox.bind("<Button-3>", self.show_player_context_menu)
        self.player_listbox.bind("<<ListboxSelect>>", self.on_player_selected)

        # Barra Azioni Rapide Inline per Entità Selezionata (separata da npc_actions_frame)
        self.selected_entity_quick_bar = tk.Frame(tab_combat, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=5, pady=3)
        self.selected_entity_quick_bar.pack(fill=tk.X, side=tk.TOP, pady=(0, 2))
        tk.Label(self.selected_entity_quick_bar, text="ΔHP:", font=FONT_SMALL, bg=SURFACE_COLOR, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=(0, 3))
        self.quick_hp_var = tk.StringVar(value="5")
        self.quick_hp_entry = ttk.Entry(self.selected_entity_quick_bar, textvariable=self.quick_hp_var, width=4, justify="center")
        self.quick_hp_entry.pack(side=tk.LEFT, padx=(0, 4))
        ToolTip(self.quick_hp_entry, "Quantità di Danno o Cura rapida da applicare ai combattenti selezionati")
        self.btn_quick_dmg = ttk.Button(self.selected_entity_quick_bar, text="-HP", width=4, style="Danger.TButton", command=lambda: self._apply_quick_bar_hp(-1))
        self.btn_quick_dmg.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_quick_dmg, "Infliggi danno rapido (assorbe Temp HP, aggiorna scheda e segnala Concentrazione)")
        self.btn_quick_heal = ttk.Button(self.selected_entity_quick_bar, text="+HP", width=4, style="Success.TButton", command=lambda: self._apply_quick_bar_hp(1))
        self.btn_quick_heal.pack(side=tk.LEFT, padx=1)
        ToolTip(self.btn_quick_heal, "Applica cura rapida ai combattenti selezionati")
        self.btn_quick_conds = ttk.Button(self.selected_entity_quick_bar, text="🩹", width=3, style="Dark.TButton", command=self.open_conditions_dialog)
        self.btn_quick_conds.pack(side=tk.RIGHT, padx=(2, 0))
        ToolTip(self.btn_quick_conds, "Gestisci Condizioni ed Effetti a Tempo")
        self.btn_quick_sheet = ttk.Button(self.selected_entity_quick_bar, text="📋", width=3, style="Dark.TButton", command=self.view_player_sheet)
        self.btn_quick_sheet.pack(side=tk.RIGHT, padx=(2, 0))
        ToolTip(self.btn_quick_sheet, "Apri Scheda / Statblock completo")
        self.btn_quick_center = ttk.Button(self.selected_entity_quick_bar, text="🎯", width=3, style="Dark.TButton", command=self.center_on_selected_player)
        self.btn_quick_center.pack(side=tk.RIGHT, padx=(2, 0))
        ToolTip(self.btn_quick_center, "Centra la mappa sull'entità selezionata")

        # Badge Bilanciamento 5e
        self.lbl_encounter_diff = tk.Label(tab_combat, text=_t("lbl_balance_waiting"), font=FONT_SMALL, bg=SURFACE_COLOR_ALT, fg=TEXT_MUTED, padx=6, pady=2, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.lbl_encounter_diff.pack(fill=tk.X, side=tk.TOP, pady=(0, 2))

        # Azioni Rapide PNG Selezionato ([UX-M08] Container ad altezza limitata con scroll)
        self.npc_actions_frame = ttk.LabelFrame(tab_combat, text=_t("npc_actions_header"))
        self.npc_actions_frame.pack(fill=tk.X, side=tk.TOP, pady=(0, 2))
        self.npc_actions_canvas = tk.Canvas(self.npc_actions_frame, height=105, bg=SURFACE_COLOR, highlightthickness=0)
        self.npc_actions_scroll = ttk.Scrollbar(self.npc_actions_frame, orient="vertical", command=self.npc_actions_canvas.yview)
        self.npc_actions_inner = ttk.Frame(self.npc_actions_canvas)
        self.npc_actions_inner.bind(
            "<Configure>",
            lambda e: self.npc_actions_canvas.configure(scrollregion=self.npc_actions_canvas.bbox("all"))
        )
        self._npc_actions_win_id = self.npc_actions_canvas.create_window((0, 0), window=self.npc_actions_inner, anchor="nw")
        self.npc_actions_canvas.bind(
            "<Configure>",
            lambda e: self.npc_actions_canvas.itemconfigure(self._npc_actions_win_id, width=max(1, e.width))
        )
        self.npc_actions_canvas.configure(yscrollcommand=self.npc_actions_scroll.set)
        self.npc_actions_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.npc_actions_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_npc_wheel(ev):
            if ev.delta:
                self.npc_actions_canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")
            elif getattr(ev, "num", None) == 4:
                self.npc_actions_canvas.yview_scroll(-1, "units")
            elif getattr(ev, "num", None) == 5:
                self.npc_actions_canvas.yview_scroll(1, "units")

        def _bind_npc_wheel(_ev):
            self.npc_actions_canvas.bind_all("<MouseWheel>", _on_npc_wheel)
            self.npc_actions_canvas.bind_all("<Button-4>", _on_npc_wheel)
            self.npc_actions_canvas.bind_all("<Button-5>", _on_npc_wheel)

        def _unbind_npc_wheel(_ev):
            self.npc_actions_canvas.unbind_all("<MouseWheel>")
            self.npc_actions_canvas.unbind_all("<Button-4>")
            self.npc_actions_canvas.unbind_all("<Button-5>")

        self.npc_actions_canvas.bind("<Enter>", _bind_npc_wheel)
        self.npc_actions_canvas.bind("<Leave>", _unbind_npc_wheel)
        
        # Griglia 1: Regia Combattimento & Visibilità (2x2 compatta)
        combat_grid = tk.Frame(tab_combat, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=5, pady=3)
        combat_grid.pack(fill=tk.X, side=tk.TOP, pady=(0, 2))
        combat_grid.columnconfigure(0, weight=1)
        combat_grid.columnconfigure(1, weight=1)

        self.btn_combat = ttk.Button(combat_grid, text=_t("btn_start_combat"), command=self.toggle_combat, style='Gold.TButton')
        self.btn_combat.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 2))

        self.btn_mass_npc_initiative = ttk.Button(combat_grid, text=_t("btn_roll_all_npcs"), command=self.roll_all_npcs_initiative, style='Primary.TButton')
        self.btn_mass_npc_initiative.grid(row=1, column=0, sticky="ew", padx=(0, 2), pady=(0, 2))

        self.btn_hide_reveal = ttk.Button(combat_grid, text=_t("btn_hide_reveal"), command=self.toggle_hide_reveal, style='Dark.TButton')
        self.btn_hide_reveal.grid(row=1, column=1, sticky="ew", padx=(2, 0), pady=(0, 2))

        self.btn_split_loot = ttk.Button(combat_grid, text=_t("btn_split_loot"), command=self.split_loot_dialog, style="Gold.TButton")
        self.btn_split_loot.grid(row=2, column=0, columnspan=2, sticky="ew")
        
        # Griglia 2: Schieramento Incontri & Creazione PNG (2x2 in basso)
        spawn_grid = tk.Frame(tab_combat, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=5, pady=3)
        self.spawn_grid = spawn_grid
        spawn_grid.pack(fill=tk.X, side=tk.BOTTOM)
        spawn_grid.columnconfigure(0, weight=1)
        spawn_grid.columnconfigure(1, weight=1)

        self.btn_campaign_encounter = ttk.Button(spawn_grid, text=_t("btn_deploy_prepared"), command=self.deploy_campaign_encounter_dialog, style='Gold.TButton')
        self.btn_campaign_encounter.grid(row=0, column=0, sticky="ew", padx=(0, 2), pady=(0, 3))

        self.btn_encounter_builder = ttk.Button(spawn_grid, text=_t("btn_encounter_builder", default="⚔️ Encounter Builder"), command=self.open_encounter_builder, style="Primary.TButton")
        self.btn_encounter_builder.grid(row=0, column=1, sticky="ew", padx=(2, 0), pady=(0, 3))

        self.btn_add_npc = ttk.Button(spawn_grid, text=_t("btn_add_manual_npc"), command=self.add_npc, style="Dark.TButton")
        self.btn_add_npc.grid(row=1, column=0, sticky="ew", padx=(0, 2))

        self.btn_import_local_pc = ttk.Button(spawn_grid, text=_t("btn_import_local_pc", default="🧙 Importa PG Locale"), command=self.open_import_party_character_dialog, style="Primary.TButton")
        self.btn_import_local_pc.grid(row=1, column=1, sticky="ew", padx=(2, 0))

        # Tab 3 ("Bestiario" - Scheda di Primo Livello)
        self.tab_bestiario = ttk.Frame(self.right_notebook)
        self.right_notebook.add(self.tab_bestiario, text=_t("tab_bestiary"))

        self.bestiary_panel = DMBestiaryPanel(self.tab_bestiario, self)
        self.bestiary_panel.pack(fill=tk.BOTH, expand=True)

        # Alias per compatibilità retroattiva con metodi esistenti e test
        self.lbl_bestiary_header = self.bestiary_panel.lbl_bestiary_header
        self.bestiario_search_var = self.bestiary_panel.bestiario_search_var
        self.btn_bestiary_search = self.bestiary_panel.btn_bestiary_search
        self.bestiario_listbox = self.bestiary_panel.bestiario_listbox
        self.bestiario_preview = self.bestiary_panel.bestiario_preview
        self.btn_bestiary_spawn = self.bestiary_panel.btn_bestiary_spawn
        self.btn_bestiary_full = self.bestiary_panel.btn_bestiary_full
        self.bestiario_results = self.bestiary_panel.bestiario_results

        # Tab 4 ("Mondo" - Organizzato in 3 Card Tematiche)
        tab_world = ttk.Frame(self.right_notebook, padding=6)
        self.tab_world = tab_world
        self.right_notebook.add(tab_world, text=_t("tab_world"))
        
        # CARD 1: Campagna Attiva & Narrazione Live
        camp_card = tk.Frame(tab_world, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=8)
        camp_card.pack(fill=tk.X, pady=(0, 8))

        self.lbl_campaign_name = tk.Label(camp_card, text=_t("campaign_none"), font=FONT_BOLD, 
                                          bg=SURFACE_COLOR_ALT, fg=ACCENT_GOLD, padx=8, pady=4, 
                                          highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.lbl_campaign_name.pack(fill=tk.X, pady=(0, 6))

        flow_btn_box = tk.Frame(camp_card, bg=SURFACE_COLOR)
        flow_btn_box.pack(fill=tk.X, pady=(0, 4))
        self.btn_live_flow = ttk.Button(flow_btn_box, text=_t("btn_live_flow", default="🧭 Flusso Live"), command=self.open_live_flow_controller, style='Gold.TButton')
        self.btn_live_flow.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        self.btn_chronicle = ttk.Button(flow_btn_box, text=_t("btn_session_chronicle", default="📜 Recap Sessione"), command=self.open_session_chronicle_dialog, style='Info.TButton')
        self.btn_chronicle.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))
        
        self.btn_journal = ttk.Button(camp_card, text=_t("btn_campaign_journal", default="📓 Diario di Gruppo PG"), command=self.open_campaign_journal_dialog, style='Gold.TButton')
        self.btn_journal.pack(fill=tk.X, pady=(0, 4))
        
        self.btn_switch_scene = ttk.Button(camp_card, text=_t("btn_switch_scene"), command=self.switch_campaign_scene_dialog, style='Dark.TButton')
        self.btn_switch_scene.pack(fill=tk.X)
        
        # CARD 2: Tempo, Calendario & Meteo
        time_card = tk.Frame(tab_world, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=8)
        time_card.pack(fill=tk.X, pady=(0, 8))

        self.lbl_time_mgmt = tk.Label(time_card, text=_t("time_mgmt_header"), font=FONT_HEADER, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_time_mgmt.pack(anchor="w", pady=(0, 2))
        self.lbl_time = tk.Label(time_card, text="", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR)
        self.lbl_time.pack(anchor="w", pady=(0, 6))
        
        time_btn_frame = tk.Frame(time_card, bg=SURFACE_COLOR)
        time_btn_frame.pack(fill=tk.X, pady=(0, 6))
        self.btn_add_1h = ttk.Button(time_btn_frame, text=_t("time_add_1h"), command=lambda: self.advance_time(1), style="Dark.TButton")
        self.btn_add_1h.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        self.btn_add_8h = ttk.Button(time_btn_frame, text=_t("time_add_8h"), command=lambda: self.advance_time(8, is_rest=True), style="Dark.TButton")
        self.btn_add_8h.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        self.btn_add_1d = ttk.Button(time_btn_frame, text=_t("time_add_1d"), command=lambda: self.advance_time(24, is_rest=True), style="Dark.TButton")
        self.btn_add_1d.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))
        
        self.btn_calendar = ttk.Button(time_card, text=_t("btn_open_calendar"), command=self.open_calendar_dialog, style='Info.TButton')
        self.btn_calendar.pack(fill=tk.X, pady=(0, 8))

        self.lbl_weather_hdr = tk.Label(time_card, text=_t("weather_header"), font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD)
        self.lbl_weather_hdr.pack(anchor="w", pady=(0, 3))
        self.weather_var = tk.StringVar(value=_t("weather_clear"))
        self.weather_combo = ttk.Combobox(time_card, textvariable=self.weather_var, values=[_t("weather_clear"), _t("weather_rain"), _t("weather_storm"), _t("weather_snow"), _t("weather_fog"), _t("weather_darkness")], state="readonly")
        self.weather_combo.pack(fill=tk.X)
        self.weather_combo.bind("<<ComboboxSelected>>", self.on_weather_changed)
        
        # CARD 3: Luoghi & Viaggio (senza bottone Manuali ridondante: già su toolbar e Strumenti)
        world_grid_card = tk.Frame(tab_world, bg=SURFACE_COLOR, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=8)
        world_grid_card.pack(fill=tk.X)
        world_grid_card.columnconfigure(0, weight=1)
        world_grid_card.columnconfigure(1, weight=1)

        tk.Label(world_grid_card, text="🌍 Luoghi & Viaggio", font=FONT_BOLD, bg=SURFACE_COLOR, fg=ACCENT_GOLD).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        self.btn_quests = ttk.Button(world_grid_card, text=_t("btn_open_quests"), command=self.open_quest_dialog, style='Info.TButton')
        self.btn_quests.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=(0, 4))
        
        self.btn_shops = ttk.Button(world_grid_card, text=_t("btn_open_shops"), command=self.open_shop_dialog, style='Info.TButton')
        self.btn_shops.grid(row=1, column=1, sticky="ew", padx=(3, 0), pady=(0, 4))
        
        self.btn_travel = ttk.Button(world_grid_card, text=_t("btn_travel_panel"), command=self.open_travel_panel, style='Primary.TButton')
        self.btn_travel.grid(row=2, column=0, columnspan=2, sticky="ew")
        
        # Tab 5 ("Audio/Sfx")
        tab_audio = ttk.Frame(self.right_notebook, padding=5)
        self.tab_audio = tab_audio
        self.right_notebook.add(tab_audio, text=_t("tab_audio_sfx"))
        self.build_audio_tab(tab_audio)
        self.setup_player_context_menu()

        # Scorciatoia universale Command Palette (Ctrl+K) e Sidebar (Ctrl+B)
        self.master.bind("<Control-k>", self.open_command_palette)
        self.master.bind("<Control-n>", lambda e: self.open_live_flow_controller())
        self.master.bind("<Control-N>", lambda e: self.open_live_flow_controller())
        self.master.bind("<Control-K>", self.open_command_palette)
        self.master.bind("<Control-b>", self.toggle_sidebar)
        self.master.bind("<Control-B>", self.toggle_sidebar)
        # Scorciatoia Schermo Intero (F11 / Esc) e Progressione Turni (Alt+Destra / Alt+Sinistra)
        self.master.bind("<F11>", self.toggle_fullscreen)
        self.master.bind("<Escape>", self.exit_fullscreen)
        self.master.bind("<Alt-Right>", self._on_shortcut_next_turn)
        self.master.bind("<Alt-Left>", self._on_shortcut_prev_turn)
        # Scorciatoie Navigazione Mappa (Spazio, H, P)
        self.master.bind("<KeyPress-space>", self._on_space_key_press)
        self.master.bind("<KeyRelease-space>", self._on_space_key_release)
        self.master.bind("<h>", self._on_shortcut_pan_key)
        self.master.bind("<H>", self._on_shortcut_pan_key)
        self.master.bind("<p>", self._on_shortcut_pan_key)
        self.master.bind("<P>", self._on_shortcut_pan_key)

    def _on_dm_token_double_click(self, token_name):
        self.on_map_token_selected(token_name)
        self.view_player_sheet()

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
            p_names = [p.name for p in self.server.game_state.get_all_players()]
            self._command_palette_win = CommandPaletteDialog(
                self.master,
                map_canvas=self.map_canvas,
                on_action=self._handle_command_palette_action,
                is_dm=True,
                player_names=p_names
            )
        except Exception as e:
            print("Error opening CommandPaletteDialog in DM_GUI:", e)
        return "break"

    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not getattr(self, "is_fullscreen", False)
        self.master.attributes("-fullscreen", self.is_fullscreen)
        if hasattr(self, "btn_fullscreen"):
            self.btn_fullscreen.config(text="🗗" if self.is_fullscreen else "⛶")
        if self.is_fullscreen:
            self.show_toast(_t("toast_fullscreen_on"), title=_t("menu_fullscreen"), toast_type="info")
        else:
            self.show_toast(_t("toast_fullscreen_off"), title=_t("menu_fullscreen"), toast_type="info")

    def toggle_3d_dice(self):
        self.enable_3d_dice = not getattr(self, "enable_3d_dice", True)
        status_msg = _t("dice_3d_enabled_toast") if self.enable_3d_dice else _t("dice_3d_disabled_toast")
        if hasattr(self, "show_toast"):
            self.show_toast(status_msg, title="🎲 Dadi 3D", toast_type="gold" if self.enable_3d_dice else "info")

    def trigger_3d_dice_roll(self, formula: str, result: dict, player_name: str = "DM", reason: str = ""):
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
            print(f"[DM_GUI] Errore animazione Dadi 3D: {e}")

    def exit_fullscreen(self, event=None):
        if getattr(self, "is_fullscreen", False):
            self.is_fullscreen = False
            self.master.attributes("-fullscreen", False)
            if hasattr(self, "btn_fullscreen"):
                self.btn_fullscreen.config(text="⛶")
            self.show_toast(_t("toast_fullscreen_off"), title=_t("menu_fullscreen"), toast_type="info")
        else:
            self._deactivate_all_map_tools(except_tool=None)

    def toggle_sidebar(self, event=None):
        """Comprime o espande la barra laterale destra del DM (Ctrl+B)."""
        self.sidebar_collapsed = not getattr(self, "sidebar_collapsed", False)
        if self.sidebar_collapsed:
            if hasattr(self, "right_panel") and self.right_panel:
                self.right_panel.grid_remove()
            if hasattr(self, "main_frame") and self.main_frame:
                self.main_frame.columnconfigure(2, weight=0, minsize=0)
            if hasattr(self, "btn_hud_toggle_sidebar") and self.btn_hud_toggle_sidebar:
                self.btn_hud_toggle_sidebar.configure(text="◀", style="Hud.TButton")
        else:
            if hasattr(self, "main_frame") and self.main_frame:
                self.main_frame.columnconfigure(2, weight=0, minsize=360)
            if hasattr(self, "right_panel") and self.right_panel:
                self.right_panel.grid()
            if hasattr(self, "btn_hud_toggle_sidebar") and self.btn_hud_toggle_sidebar:
                self.btn_hud_toggle_sidebar.configure(text="▶", style="HudGold.TButton")
        return self.sidebar_collapsed

    def _deactivate_all_map_tools(self, except_tool=None):
        """Disattiva tutti gli strumenti mappa mutualmente esclusivi eccetto quello attivo."""
        if except_tool != "pan" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "pan_mode", False):
            self.map_canvas.toggle_pan_mode(False)
        if hasattr(self, "btn_pan") and self.btn_pan and except_tool != "pan":
            self.btn_pan.configure(style="Hud.TButton")

        if except_tool != "ruler" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "ruler_mode", False):
            self.map_canvas.toggle_ruler_mode(False)
        if hasattr(self, "btn_ruler") and self.btn_ruler and except_tool != "ruler":
            self.btn_ruler.configure(style="Hud.TButton")

        if except_tool != "pen" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "pen_mode", False):
            self.map_canvas.toggle_pen_mode(False)
        if hasattr(self, "btn_pen") and self.btn_pen and except_tool != "pen":
            self.btn_pen.configure(style="Tool.TButton")

        if except_tool != "terrain" and getattr(self, "terrain_paint_mode", False):
            self.terrain_paint_mode = False
            if hasattr(self, "btn_terrain"):
                self.btn_terrain.config(style="Tool.TButton")

        if except_tool != "door" and getattr(self, "door_mode_var", None) and self.door_mode_var.get():
            self.door_mode_var.set(False)
        if except_tool != "room_pin" and getattr(self, "room_pin_mode_var", None) and self.room_pin_mode_var.get():
            self.room_pin_mode_var.set(False)
        if except_tool != "teleport" and getattr(self, "teleport_mode_var", None) and self.teleport_mode_var.get():
            self.teleport_mode_var.set(False)

        if except_tool != "aoe" and getattr(self, "aoe_mode", False):
            self.aoe_mode = False
            self.aoe_params = None
            self._aoe_pending_origin = None
        if except_tool != "aoe" and getattr(self, "map_canvas", None) and getattr(self.map_canvas, "aoe_preview_params", None):
            self.map_canvas.aoe_preview_params = None
            self.map_canvas._last_aoe_preview_hex = None
            self.map_canvas._last_aoe_preview_world_ft = None
            self.map_canvas._last_aoe_preview_result = None
            self.map_canvas.delete("aoe_preview")

        if except_tool != "fow" and getattr(self, "fow_mode_var", None):
            move_lbl = _t("fow_mode_move")
            if self.fow_mode_var.get() != move_lbl:
                self.fow_mode_var.set(move_lbl)

        if except_tool not in ("pan", "ruler", "pen") and getattr(self, "map_canvas", None):
            try:
                cur = "crosshair" if except_tool in ("terrain", "door", "room_pin", "teleport", "aoe") else ("dotbox" if except_tool == "fow" else "")
                self.map_canvas.config(cursor=cur)
            except Exception:
                pass

    def _on_canvas_tool_mode_changed(self, active_tool):
        if active_tool == "escape":
            self._deactivate_all_map_tools(except_tool=None)
            return
        if active_tool in ("pan", "ruler", "pen"):
            self._deactivate_all_map_tools(except_tool=active_tool)
        if hasattr(self, "btn_pan") and self.btn_pan:
            self.btn_pan.configure(style="HudActive.TButton" if getattr(self.map_canvas, "pan_mode", False) else "Hud.TButton")
        if hasattr(self, "btn_ruler") and self.btn_ruler:
            self.btn_ruler.configure(style="HudActive.TButton" if getattr(self.map_canvas, "ruler_mode", False) else "Hud.TButton")
        if hasattr(self, "btn_pen") and self.btn_pen:
            self.btn_pen.configure(style="Accent.TButton" if getattr(self.map_canvas, "pen_mode", False) else "Tool.TButton")

    def _on_dm_wall_toggle(self, q, r):
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs or not isinstance(getattr(gs, "current_map", None), dict):
            return
        from server.rules.map_interaction import handle_toggle_wall_request
        handle_toggle_wall_request({"q": q, "r": r}, None, gs)
        self.redraw_map_and_players()
        if hasattr(self, "_sync_player_display_window"):
            self._sync_player_display_window()

    def _on_dm_cover_toggle(self, q, r, cover_type):
        if cover_type not in ("half_cover", "three_quarters_cover"):
            return
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs or not isinstance(getattr(gs, "current_map", None), dict):
            return
        with gs.lock:
            cur_map = gs.current_map
            if getattr(self.map_canvas, "map_data", None) is not cur_map:
                lst = cur_map.setdefault(cover_type, [])
                pos = [q, r]
                if pos in lst:
                    lst.remove(pos)
                else:
                    lst.append(pos)
            map_snapshot = dict(cur_map)
        gs._trigger_gui_update()
        from common.network_utils import broadcast
        broadcast(gs, make_map_data_update_broadcast(map_snapshot))
        self.redraw_map_and_players()
        if hasattr(self, "_sync_player_display_window"):
            self._sync_player_display_window()

    def _on_dm_draw(self, points, color):
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs:
            return
        from server.rules.map_interaction import handle_draw_request
        handle_draw_request({"points": points, "color": color}, None, gs)
        gs._trigger_gui_update()
        if hasattr(self, "_sync_player_display_window"):
            self._sync_player_display_window()

    def _on_dm_checktool_toggled(self, tool_name):
        var_map = {
            "teleport": getattr(self, "teleport_mode_var", None),
            "door": getattr(self, "door_mode_var", None),
            "room_pin": getattr(self, "room_pin_mode_var", None),
        }
        v = var_map.get(tool_name)
        if v is not None and v.get():
            self._deactivate_all_map_tools(except_tool=tool_name)
        elif getattr(self, "map_canvas", None):
            try:
                self.map_canvas.config(cursor="")
            except Exception:
                pass

    def _on_fow_mode_selected(self, event=None):
        if not getattr(self, "fow_mode_var", None):
            return
        mode_str = self.fow_mode_var.get()
        is_brush = mode_str in ("Cancella Nebbia", "Erase Fog", _t("fow_mode_erase"), "Disegna Nebbia", "Draw Fog", _t("fow_mode_draw"))
        if is_brush:
            self._deactivate_all_map_tools(except_tool="fow")
        elif getattr(self, "map_canvas", None):
            try:
                self.map_canvas.config(cursor="")
            except Exception:
                pass

    def toggle_pan_mode(self):
        if self.map_canvas and hasattr(self.map_canvas, "toggle_pan_mode"):
            will_activate = not getattr(self.map_canvas, "pan_mode", False)
            if will_activate:
                self._deactivate_all_map_tools(except_tool="pan")
            is_active = self.map_canvas.toggle_pan_mode()
            if hasattr(self, "btn_pan") and self.btn_pan:
                self.btn_pan.configure(style="HudActive.TButton" if is_active else "Hud.TButton")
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

    def _handle_command_palette_action(self, action_type, payload):
        if action_type == "action" and payload == "toggle_fullscreen":
            self.toggle_fullscreen()
            return
        if action_type == "roll":
            formula = payload.strip()
            if formula.startswith("/roll"):
                formula = formula[5:].strip()
            elif formula.startswith("/r"):
                formula = formula[2:].strip()
            formula = formula or "1d20"
            from common.dice import roll_dice
            res = roll_dice(formula)
            from common.protocol import make_chat_broadcast
            from server.network import broadcast
            crit_badge = ""
            if res.get("is_crit"):
                crit_badge = " 🌟 SUCCESSO CRITICO! (20 Naturale)"
                if hasattr(self, "show_toast"):
                    self.show_toast(f"20 NATURALE su {formula} (Totale: {res['total']})!", title="🌟 Successo Critico!", toast_type="gold")
            elif res.get("is_fumble"):
                crit_badge = " 💀 FALLIMENTO CRITICO! (1 Naturale)"
                if hasattr(self, "show_toast"):
                    self.show_toast(f"1 NATURALE su {formula} (Totale: {res['total']})!", title="💀 Fallimento Critico!", toast_type="danger")
            msg = f"🎲 [DM Tiro Rapido] {formula} -> Risultato: {res['total']} ({res['rolls']}){crit_badge}"
            broadcast(self.server.game_state, make_chat_broadcast("DM", msg))
            self.log_to_chat(f"[DM]: {msg}")
        elif action_type == "center_token":
            if self.map_canvas and hasattr(self.map_canvas, "center_on_token"):
                self.map_canvas.center_on_token(payload)
        elif action_type == "action":
            if payload == "open_manuals":
                self.open_manuals_dialog()
            elif payload == "toggle_ruler":
                self.toggle_ruler_mode()
            elif payload == "toggle_pan":
                self.toggle_pan_mode()
            elif payload == "open_aoe":
                self.open_aoe_dialog()
            elif payload == "open_sheet":
                self.view_player_sheet()
            elif payload == "center_map" and self.map_canvas:
                self.map_canvas.center_view()

    # ------------------------------------------------------------------
    # AUDIO: libreria di tracce caricate dal DM
    # ------------------------------------------------------------------
    def build_audio_tab(self, parent):
        self.soundboard_panel = DMSoundboardPanel(parent, self)
        self.soundboard_panel.pack(fill=tk.BOTH, expand=True)

        # Alias per compatibilità retroattiva con attributi di test e controller
        self.lbl_audio_lib = self.soundboard_panel.lbl_audio_lib
        self.lbl_audio_desc = self.soundboard_panel.lbl_audio_desc
        self.btn_import_audio = self.soundboard_panel.btn_import_audio
        self.audio_tree = self.soundboard_panel.audio_tree
        self.audio_loop_var = self.soundboard_panel.audio_loop_var
        self.audio_dm_listen_var = self.soundboard_panel.audio_dm_listen_var
        self.audio_volume_var = self.soundboard_panel.audio_volume_var
        self.audio_now_playing = self.soundboard_panel.audio_now_playing

    @staticmethod
    def _format_duration(seconds):
        return DMSoundboardPanel._format_duration(seconds)

    def refresh_audio_list(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.refresh_audio_list()

    def _selected_track(self):
        if hasattr(self, 'soundboard_panel'):
            return self.soundboard_panel._selected_track()
        return None

    def import_audio_tracks(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.import_audio_tracks()

    def rename_audio_track(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.rename_audio_track()

    def toggle_audio_category(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.toggle_audio_category()

    def remove_audio_track(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.remove_audio_track()

    def play_selected_audio(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.play_selected_audio()

    def stop_audio(self, channel="all"):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.stop_audio(channel)

    def share_audio_link(self):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.share_audio_link()

    def play_audio(self, url):
        if hasattr(self, 'soundboard_panel'):
            self.soundboard_panel.play_audio(url)

    def on_ping_callback(self, clicked_hex):
        broadcast(self.server.game_state, make_ping_broadcast(clicked_hex.q, clicked_hex.r, "red"))
        self.map_canvas.draw_ping(clicked_hex.q, clicked_hex.r, "red")

    def open_map_downloader(self):
        win = MapDownloaderDialog(self.master)
        win.grab_set()

    def open_srd_importer(self):
        try:
            from server.compendium_ui import CompendiumDialog
            win = CompendiumDialog(self.master, on_import_callback=self.handle_srd_import, is_dm=True)
            win.grab_set()
        except ImportError as e:
            messagebox.showerror("Errore", f"Impossibile aprire il compendio: {e}")

    def open_encounter_builder(self):
        try:
            from server.encounter_builder_ui import EncounterBuilderDialog
            win = EncounterBuilderDialog(self.master, self.server.game_state, on_start_encounter_callback=self.handle_encounter_start)
            win.grab_set()
        except ImportError as e:
            from common.messagebox import messagebox
            messagebox.showerror("Errore", f"Impossibile aprire il builder: {e}")
            
    def handle_encounter_start(self, monsters):
        added_names = []
        for m in monsters:
            try:
                qty_val = max(1, int(m.get("qty", m.get("count", m.get("quantity", 1))) or 1))
            except (ValueError, TypeError):
                qty_val = 1
            for i in range(qty_val):
                name = m["name"]
                if qty_val > 1:
                    name = f"{name} {i+1}"
                npc = Player(name, None, None)
                npc.hp = m["hp"]
                npc.max_hp = m["hp"]
                
                attrs = extract_and_normalize_attributes(m.get("attributes"), m["name"])
                dex_val = attrs.get("DES", 10)
                npc.initiative = m.get("initiative") if m.get("initiative") is not None else (dex_val - 10) // 2
                
                ac = normalize_ac_value(m.get("ac", m.get("armor_class", 10)))
                npc.ac = ac
                npc.is_npc = True
                speed_val, speed_disp, speed_unit = normalize_speed_value(m.get("speed", 30))
                npc.speed = speed_val
                npc.speed_unit = speed_unit
                npc.size = normalize_size_value(m.get("size"))
                npc.damage_resistances = normalize_damage_list(m.get("damage_resistances", m.get("resistances", [])))
                npc.damage_immunities = normalize_damage_list(m.get("damage_immunities", m.get("immunities", [])))
                npc.damage_vulnerabilities = normalize_damage_list(m.get("damage_vulnerabilities", m.get("vulnerabilities", [])))
                leg_res, leg_act, has_lair = extract_legendary_stats(m)
                npc.legendary_resistances_max = leg_res
                npc.legendary_resistances_current = leg_res
                npc.legendary_actions_max = leg_act
                npc.legendary_actions_current = leg_act
                npc.has_lair_actions = has_lair
                npc.has_darkvision = extract_darkvision_flag(m)

                npc.full_sheet = {
                    "name": npc.name,
                    "char_class": "Mostro/NPC",
                    "is_npc": True,
                    "level": 1,
                    "hp_current": npc.hp,
                    "hp_max": npc.max_hp,
                    "ac": ac,
                    "speed": speed_val,
                    "speed_display": speed_disp,
                    "speed_unit": speed_unit,
                    "attributes": attrs,
                    "cr": str(m.get("cr", "1")),
                    "size": m.get("size", "Medium"),
                    "actions": m.get("actions", []),
                    "features": m.get("features", m.get("special_abilities", [])),
                    "damage_resistances": npc.damage_resistances,
                    "damage_immunities": npc.damage_immunities,
                    "damage_vulnerabilities": npc.damage_vulnerabilities,
                    "legendary_resistances_max": leg_res,
                    "legendary_actions_max": leg_act,
                    "has_lair_actions": has_lair
                }
                from server.dm_campaign_session_mixin import find_free_spawn_hex
                anchor_hex = getattr(getattr(self, "map_canvas", None), "_last_clicked_hex", None)
                npc.position = find_free_spawn_hex(self.server.game_state, anchor_hex=anchor_hex, exclude_name=npc.name)
                self.server.game_state.add_player(npc)
                broadcast(self.server.game_state, make_player_joined(npc.to_dict()))
                added_names.append(name)
                
        self.log_to_chat(f"[SISTEMA] Incontro caricato. Aggiunti {len(added_names)} NPC: {', '.join(added_names)}")

    def spawn_png_dialog(self):
        try:
            from server.compendium_ui import CompendiumDialog
            win = CompendiumDialog(
                self.master,
                on_import_callback=self.on_monster_spawned,
                is_dm=True,
                initial_category="Mostri",
                monsters_only=True,
                action_label="➕ Schiera sulla Mappa"
            )
            win.grab_set()
        except ImportError as e:
            from common.messagebox import messagebox
            messagebox.showerror("Errore", f"Impossibile aprire il compendio: {e}")

    def on_monster_spawned(self, item_data, category):
        base_name = item_data.get("name", "Mostro")
        new_name = GameState.allocate_unique_entity_name(self.server.game_state, base_name, prefer_unnumbered=True)

        # SRD stats extraction
        hp = item_data.get("hit_points", item_data.get("hp", 10))
        ac = normalize_ac_value(item_data.get("armor_class", item_data.get("ac", 10)))
        speed_val, speed_disp, speed_unit = normalize_speed_value(item_data.get("speed", 30))

        attrs = extract_and_normalize_attributes(item_data, base_name)
        dex_val = attrs.get("DES", 10)
        initiative = item_data.get("initiative")
        if initiative is None or initiative == 0:
            initiative = (dex_val - 10) // 2
            
        npc = Player(new_name, None, None)
        npc.hp = hp
        npc.max_hp = hp
        npc.ac = ac
        npc.is_npc = True
        npc.initiative = initiative
        npc.speed = speed_val
        npc.speed_unit = speed_unit
        npc.size = normalize_size_value(item_data.get("size"))
        npc.damage_resistances = normalize_damage_list(item_data.get("damage_resistances", item_data.get("resistances", [])))
        npc.damage_immunities = normalize_damage_list(item_data.get("damage_immunities", item_data.get("immunities", [])))
        npc.damage_vulnerabilities = normalize_damage_list(item_data.get("damage_vulnerabilities", item_data.get("vulnerabilities", [])))
        leg_res, leg_act, has_lair = extract_legendary_stats(item_data)
        npc.legendary_resistances_max = leg_res
        npc.legendary_resistances_current = leg_res
        npc.legendary_actions_max = leg_act
        npc.legendary_actions_current = leg_act
        npc.has_lair_actions = has_lair
        npc.has_darkvision = extract_darkvision_flag(item_data)
        
        npc.full_sheet = {
            "name": npc.name,
            "char_class": "Mostro/NPC",
            "is_npc": True,
            "level": 1,
            "hp_current": npc.hp,
            "hp_max": npc.max_hp,
            "ac": ac,
            "speed": speed_val,
            "speed_display": speed_disp,
            "speed_unit": speed_unit,
            "attributes": attrs,
            "cr": str(item_data.get("challenge_rating", item_data.get("cr", "1"))),
            "size": item_data.get("size", "Medium"),
            "actions": item_data.get("actions", []),
            "features": item_data.get("features", item_data.get("special_abilities", [])),
            "damage_resistances": npc.damage_resistances,
            "damage_immunities": npc.damage_immunities,
            "damage_vulnerabilities": npc.damage_vulnerabilities,
            "legendary_resistances_max": leg_res,
            "legendary_actions_max": leg_act,
            "has_lair_actions": has_lair
        }
        
        from server.dm_campaign_session_mixin import find_free_spawn_hex
        anchor_hex = getattr(getattr(self, "map_canvas", None), "_last_clicked_hex", None)
        npc.position = find_free_spawn_hex(self.server.game_state, anchor_hex=anchor_hex, exclude_name=npc.name)
        self.server.game_state.add_player(npc)
        
        from common.protocol import make_player_joined, make_game_state
        broadcast(self.server.game_state, make_player_joined(npc.to_dict()))
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
        
        self.log_to_chat(f"[SISTEMA] Mostro '{npc.name}' spawnato sulla mappa.")
        self.server.game_state._trigger_gui_update()

    def handle_srd_import(self, entity_data, category=None):
        name = entity_data.get("name", "Mostro")
        npc = Player(name, None, None)
        npc.hp = entity_data.get("hp", entity_data.get("hit_points", 10))
        npc.max_hp = npc.hp
        
        attrs = extract_and_normalize_attributes(entity_data, name)
        dex_val = attrs.get("DES", 10)
        initiative = entity_data.get("initiative")
        if initiative is None or initiative == 0:
            initiative = (dex_val - 10) // 2
        npc.initiative = initiative
        
        ac = normalize_ac_value(entity_data.get("ac", entity_data.get("armor_class", 10)))
        npc.ac = ac
        npc.is_npc = True
        speed_val, speed_disp, speed_unit = normalize_speed_value(entity_data.get("speed", 30))
        npc.speed = speed_val
        npc.speed_unit = speed_unit
        npc.size = normalize_size_value(entity_data.get("size"))
        npc.damage_resistances = normalize_damage_list(entity_data.get("damage_resistances", entity_data.get("resistances", [])))
        npc.damage_immunities = normalize_damage_list(entity_data.get("damage_immunities", entity_data.get("immunities", [])))
        npc.damage_vulnerabilities = normalize_damage_list(entity_data.get("damage_vulnerabilities", entity_data.get("vulnerabilities", [])))
        leg_res, leg_act, has_lair = extract_legendary_stats(entity_data)
        npc.legendary_resistances_max = leg_res
        npc.legendary_resistances_current = leg_res
        npc.legendary_actions_max = leg_act
        npc.legendary_actions_current = leg_act
        npc.has_lair_actions = has_lair
        npc.has_darkvision = extract_darkvision_flag(entity_data)

        # Add basic full sheet data from SRD
        npc.full_sheet = {
            "name": npc.name,
            "char_class": "Mostro/NPC",
            "is_npc": True,
            "level": 1,
            "hp_current": npc.hp,
            "hp_max": npc.max_hp,
            "ac": ac,
            "speed": speed_val,
            "speed_display": speed_disp,
            "speed_unit": speed_unit,
            "attributes": attrs,
            "cr": str(entity_data.get("challenge_rating", entity_data.get("cr", "1"))),
            "size": entity_data.get("size", "Medium"),
            "actions": entity_data.get("actions", []),
            "features": entity_data.get("features", entity_data.get("special_abilities", "")),
            "damage_resistances": npc.damage_resistances,
            "damage_immunities": npc.damage_immunities,
            "damage_vulnerabilities": npc.damage_vulnerabilities,
            "legendary_resistances_max": leg_res,
            "legendary_actions_max": leg_act,
            "has_lair_actions": has_lair
        }
        
        from server.dm_campaign_session_mixin import find_free_spawn_hex
        anchor_hex = getattr(getattr(self, "map_canvas", None), "_last_clicked_hex", None)
        npc.position = find_free_spawn_hex(self.server.game_state, anchor_hex=anchor_hex, exclude_name=npc.name)
        self.server.game_state.add_player(npc)
        broadcast(self.server.game_state, make_player_joined(npc.to_dict()))
        self.log_to_chat(f"[SISTEMA] NPC '{npc.name}' importato dal SRD e aggiunto.")

    def remove_entity(self):
        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        player = self.server.game_state.find_player(player_name)
        if not player: return
        
        if messagebox.askyesno("Conferma Rimuovi", f"Rimuovere {player_name} dal gioco?"):
            self.server.game_state.remove_player(player_name)
            broadcast(self.server.game_state, make_player_left(player_name))
            self.log_to_chat(f"[SISTEMA] {player_name} è stato rimosso dal DM.")
            self.server.game_state._trigger_gui_update()

    def toggle_player_combat_status(self):
        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        player = self.server.game_state.find_player(player_name)
        if not player: return

        if not self.server.game_state.combat_active:
            messagebox.showinfo("Combattimento", "Nessun combattimento in corso.")
            return

        current_status = getattr(player, 'in_combat', False)
        player.in_combat = not current_status
        
        current_turn_p = self.server.game_state.get_current_turn_player()

        if player.in_combat:
            # Entering combat mid-fight
            import random
            if player.conn is None:
                if getattr(player, "initiative_bonus", None) is None:
                    player.initiative_bonus = player.initiative
                player.initiative = random.randint(1, 20) + player.get_initiative_bonus()
                self.log_to_chat(f"[COMBAT] {player.name} (NPC) entra in combattimento con iniziativa: {player.initiative}")
                broadcast(self.server.game_state, make_player_stats_update(player.name, player.hp, player.max_hp, player.initiative, player.conditions, getattr(player, "temp_hp", 0)))
            else:
                send_message(player.conn, make_request_initiative())
                self.log_to_chat(f"[COMBAT] Richiesta iniziativa a {player.name} entrato mid-combat.")
        else:
            self.log_to_chat(f"[COMBAT] {player.name} rimosso dal combattimento.")
            
        # Re-sort and adjust turn index
        with self.server.game_state.lock:
            self.server.game_state.players.sort(key=lambda p: (getattr(p, 'in_combat', True), p.initiative), reverse=True)
            if current_turn_p:
                combatants = [p for p in self.server.game_state.players if getattr(p, 'in_combat', True)]
                try:
                    self.server.game_state.turn_index = combatants.index(current_turn_p)
                except ValueError:
                    self.server.game_state.turn_index = 0

        self.server.game_state._trigger_gui_update()
        from common.protocol import make_game_state
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))

    def toggle_party_status(self):
        player_name = self.get_player_name_from_listbox()
        if not player_name: return
        player = self.server.game_state.find_player(player_name)
        if not player: return

        current_status = getattr(player, 'is_party_member', False)
        player.is_party_member = not current_status
        self.server.game_state._trigger_gui_update()

    def clear_aoes(self):
        self.server.game_state.clear_aoes()
        from common.protocol import make_game_state
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))

    def toggle_combat(self):
        if not self.server.game_state.combat_active:
            self.open_combat_config()
        else:
            if messagebox.askyesno(_t("msg_combat_end_title", default="Fine Combattimento"), _t("msg_combat_end_confirm", default="Vuoi terminare il combattimento?")):
                ended_round = getattr(self.server.game_state, "round_number", 1)
                self.server.game_state.end_combat()
                self._auto_restore_scene_music()
                self.server.game_state.add_calendar_event(f"Combattimento Terminato al Round {ended_round}")
                self.log_to_chat("[SISTEMA] Fine Combattimento.")
                from common.protocol import make_chat_broadcast, make_game_state
                broadcast(self.server.game_state, make_chat_broadcast("Sistema", "Fine Combattimento."))
                broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))

    def open_combat_config(self, initiator_name=None):
        return dm_open_combat_config(self, initiator_name=initiator_name)

    def roll_all_npcs_initiative(self):
        """Tira automaticamente l'iniziativa (1d20 + mod DES) per tutti i mostri/PNG."""
        from common.protocol import make_player_stats_update, make_chat_broadcast, make_game_state
        import random
        rolled_count = 0
        updates_to_broadcast = []
        with self.server.game_state.lock:
            for p in self.server.game_state.players:
                # Solo Mostri/PNG non hanno una connessione client attiva né il flag PG locale
                if not getattr(p, "conn", None) and not getattr(p, "is_party_member", False):
                    if hasattr(p, "get_initiative_bonus"):
                        dex_mod = p.get_initiative_bonus()
                    else:
                        dex_mod = 0
                        if getattr(p, "full_sheet", None):
                            attr = p.full_sheet.get("attributes", {})
                            if "DES" in attr:
                                try:
                                    dex_mod = (int(attr["DES"]) - 10) // 2
                                except (ValueError, TypeError):
                                    pass
                    d20 = random.randint(1, 20)
                    p.initiative = d20 + dex_mod
                    rolled_count += 1
                    updates_to_broadcast.append(make_player_stats_update(p.name, p.hp, p.max_hp, p.initiative, getattr(p, "conditions", []), getattr(p, "temp_hp", 0)))
            if self.server.game_state.combat_active:
                self.server.game_state.players.sort(key=lambda p: (getattr(p, 'in_combat', True), p.initiative), reverse=True)

        for u_msg in updates_to_broadcast:
            broadcast(self.server.game_state, u_msg)
                
        if rolled_count > 0:
            self.server.game_state._trigger_gui_update()
            broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
            msg = f"🎲 Iniziativa tirata automaticamente per tutti i {rolled_count} Mostri/PNG!"
            self.log_to_chat(f"[COMBAT] {msg}")
            broadcast(self.server.game_state, make_chat_broadcast("Sistema", msg))
        else:
            self.log_to_chat("[COMBAT] Nessun Mostro/PNG presente per tirare l'iniziativa.")

    def next_turn_gui(self):
        from server.rules.combat import advance_combat_turn
        advance_combat_turn(self.server.game_state)

    def prev_turn_gui(self):
        self.server.game_state.prev_turn()
        self._announce_turn()

    def _announce_turn(self):
        player = self.server.game_state.get_current_turn_player()
        if player:
            msg = f"Round {self.server.game_state.round_number} - Turno di {player.name}!"
            self.log_to_chat(f"[COMBAT] {msg}")
            broadcast(self.server.game_state, make_chat_broadcast("Sistema", msg))
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))

    def roll_dice_dialog(self):
        formula = simpledialog.askstring("Tira Dadi", "Inserisci formula (es: 2d6+1):")
        if formula:
            reason = simpledialog.askstring("Motivo", "Motivo del tiro (facoltativo):") or ""
            from common.dice import roll_dice
            try:
                result = roll_dice(formula)
                crit_badge = ""
                if result.get("is_crit"):
                    crit_badge = " 🌟 SUCCESSO CRITICO! (20 Naturale)"
                    if hasattr(self, "show_toast"):
                        self.show_toast(f"20 NATURALE su {reason or formula} (Totale: {result['total']})!", title="🌟 Successo Critico!", toast_type="gold")
                elif result.get("is_fumble"):
                    crit_badge = " 💀 FALLIMENTO CRITICO! (1 Naturale)"
                    if hasattr(self, "show_toast"):
                        self.show_toast(f"1 NATURALE su {reason or formula} (Totale: {result['total']})!", title="💀 Fallimento Critico!", toast_type="danger")
                log_msg = f"DM tira {formula} {'(' + reason + ')' if reason else ''}: {result['rolls']} + {result['modifier']} = {result['total']}{crit_badge}"
                self.log_to_chat(f"[ROLL] {log_msg}")
                broadcast(self.server.game_state, make_dice_roll_result("DM", formula, reason, result))
                self.trigger_3d_dice_roll(formula, result, "DM", reason)
            except Exception as e:
                messagebox.showerror("Errore Dadi", str(e))

    def toggle_fow(self):
        if not self.server.game_state.current_map: return
        cur_map = self.server.game_state.current_map
        cur_map["fow_enabled"] = self.fow_enabled_var.get()
        self.redraw_map_and_players()
        broadcast(self.server.game_state, make_fow_update_broadcast(
            cur_map.get("fow_revealed", []), [], fow_enabled=cur_map["fow_enabled"]
        ))
        broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
        
    def reveal_all_fow(self):
        if not self.server.game_state.current_map: return
        self.server.game_state.current_map["fow_draft"] = self.server.game_state.current_map.get("hexes", [])[:]
        self.redraw_map_and_players()
        self.show_toast("Tutta la mappa rivelata nella bozza. Clicca 'Invia ai Giocatori' per applicare.", title="☁️ Nebbia di Guerra", toast_type="info")

    def hide_all_fow(self):
        if not self.server.game_state.current_map: return
        self.server.game_state.current_map["fow_draft"] = []
        self.redraw_map_and_players()
        self.show_toast("Tutta la mappa coperta nella bozza. Clicca 'Invia ai Giocatori' per applicare.", title="☁️ Nebbia di Guerra", toast_type="info")

    def advance_time(self, hours, is_rest=False):
        gs = self.server.game_state
        gs.time_hour += hours
        while gs.time_hour >= 24:
            gs.time_hour -= 24
            gs.time_day += 1
            gs.travel_hours_today = 0  # Nuovo giorno, reset ore marcia
            while gs.time_day > 30:
                gs.time_day -= 30
                gs.time_month += 1
                while gs.time_month > 12:
                    gs.time_month -= 12
                    gs.time_year += 1
            
        if is_rest and hours >= 8:
            gs.travel_hours_today = 0
            self.log_to_chat(f"Il party ha completato un Riposo Lungo! (Giorno {gs.time_day})")
            gs.add_calendar_event("Il party ha completato un Riposo Lungo")
            slow_heal = bool((getattr(gs, "automation_settings", {}) or {}).get("opt_slow_natural_healing", False))
            from common.character_schema import restore_entity_rest_resources, recover_hit_dice_pools
            for p in gs.players:
                is_npc_flag = getattr(p, "is_npc", False) or (isinstance(getattr(p, "full_sheet", None), dict) and p.full_sheet.get("is_npc"))
                is_party_ent = bool(getattr(p, "is_party_member", False) or getattr(p, "is_companion", False) or getattr(p, "conn", None) is not None)
                if is_npc_flag or not is_party_ent:
                    continue
                if not slow_heal:
                    p.hp = p.max_hp
                p.temp_hp = 0
                p.death_saves = {"successes": 0, "failures": 0}
                p.death_save_successes = 0
                p.death_save_failures = 0
                p.exhaustion_level = max(0, getattr(p, "exhaustion_level", 0) - 1)
                conds = [c for c in getattr(p, "conditions", []) if not c.startswith("Sfinimento") and c not in ("Incosciente", "Unconscious", "Stabilizzato", "Stabilized")]
                if p.exhaustion_level > 0:
                    conds.append(f"Sfinimento (Liv. {p.exhaustion_level})")
                p.conditions = conds
                restore_entity_rest_resources(p, rest_type="long")
                if p.full_sheet:
                    p.full_sheet["hp_current"] = p.hp
                    p.full_sheet["temp_hp"] = 0
                    p.full_sheet["death_saves"] = {"successes": 0, "failures": 0}
                    p.full_sheet["exhaustion_level"] = p.exhaustion_level
                    p.full_sheet["conditions"] = list(conds)
                    recover_hit_dice_pools(p.full_sheet, fraction=0.5)
            if hasattr(self, "sync_local_party_characters_to_manager"):
                self.sync_local_party_characters_to_manager()
            from common.protocol import make_game_state
            from server.network import broadcast
            broadcast(gs, make_game_state(gs.get_state_dict()))
            if hasattr(gs, "_trigger_gui_update"):
                gs._trigger_gui_update()
        elif is_rest and hours >= 1:
            from common.character_schema import restore_entity_rest_resources
            for p in gs.players:
                is_npc_flag = getattr(p, "is_npc", False) or (isinstance(getattr(p, "full_sheet", None), dict) and p.full_sheet.get("is_npc"))
                is_party_ent = bool(getattr(p, "is_party_member", False) or getattr(p, "is_companion", False) or getattr(p, "conn", None) is not None)
                if is_npc_flag or not is_party_ent:
                    continue
                restore_entity_rest_resources(p, rest_type="short")
                if p.full_sheet:
                    p.full_sheet["hp_current"] = p.hp
            if hasattr(self, "sync_local_party_characters_to_manager"):
                self.sync_local_party_characters_to_manager()
            self.log_to_chat(f"⛺ Il party ha completato un Riposo Breve (+{hours}h)! (Giorno {gs.time_day})")
            gs.add_calendar_event("Il party ha completato un Riposo Breve")
            from common.protocol import make_game_state
            from server.network import broadcast
            broadcast(gs, make_game_state(gs.get_state_dict()))
            if hasattr(gs, "_trigger_gui_update"):
                gs._trigger_gui_update()
        else:
            self.log_to_chat(f"Il tempo avanza di {hours} ore.")
        
        if hasattr(self, "session_ledger") and self.session_ledger:
            self.session_ledger.record_time_advance(
                hours=hours,
                new_date={"year": gs.time_year, "month": gs.time_month, "day": gs.time_day, "hour": gs.time_hour},
                new_weather=getattr(gs, "weather", "Sereno")
            )
        gs._trigger_gui_update()
        broadcast(gs, make_game_state(gs.get_state_dict()))

    def _apply_weather_change(self, raw_or_canonical_weather: str, trigger_redraw: bool = False):
        """Unifica aggiornamento meteo/oscurità D&D 5e su GameState, UI, chat e rete."""
        gs = self.server.game_state
        from common.i18n import WEATHER_EN_TO_IT, translate_weather
        from common.protocol import make_chat_broadcast, make_game_state
        from server.network import broadcast

        raw_str = str(raw_or_canonical_weather or "Sereno").strip()
        canonical = WEATHER_EN_TO_IT.get(raw_str, raw_str) or "Sereno"
        gs.weather = canonical
        weather_icons = {
            "Sereno": "☀️", "Pioggia": "🌧️", "Tempesta": "⛈️", "Neve": "❄️", "Nebbia": "🌫️", "Oscurità": "🌑",
            "Clear": "☀️", "Rain": "🌧️", "Storm": "⛈️", "Snow": "❄️", "Fog": "🌫️", "Darkness": "🌑"
        }
        w_icon = weather_icons.get(canonical, "🌤️")
        disp_weather = translate_weather(canonical)
        if hasattr(self, "weather_var") and self.weather_var is not None:
            self.weather_var.set(disp_weather)
        if canonical in ("Oscurità", "Darkness"):
            msg = f"{w_icon} Filtro Oscurità D&D 5e attivato! (Svantaggio all'attacco per chi non vede, Vantaggio per chi possiede Scurovisione)"
        else:
            msg = f"{w_icon} Il clima cambia in: {disp_weather}"
        self.log_to_chat(msg)
        broadcast(gs, make_chat_broadcast("Sistema", msg))
        if hasattr(self, "session_ledger") and self.session_ledger:
            self.session_ledger.current_weather = canonical
        gs._trigger_gui_update()
        broadcast(gs, make_game_state(gs.get_state_dict()))
        self.update_state()
        if trigger_redraw and hasattr(self, "redraw_map_and_players"):
            self.redraw_map_and_players()

    def on_weather_changed(self, event=None):
        raw_val = self.weather_var.get()
        from common.i18n import WEATHER_EN_TO_IT
        canonical = WEATHER_EN_TO_IT.get(raw_val.strip(), raw_val.strip())
        DM_GUI._apply_weather_change(self, canonical, trigger_redraw=(canonical in ("Oscurità", "Darkness")))

    def _show_weather_fast_menu(self, event=None):
        """Menu rapido al click sul pill Meteo/Oscurità nella top bar."""
        from common.i18n import translate_weather
        menu = tk.Menu(
            self.master,
            tearoff=0,
            bg=SURFACE_COLOR,
            fg=TEXT_COLOR,
            activebackground=ACCENT_GOLD,
            activeforeground=TEXT_DARK,
        )
        for canonical, icon in (
            ("Sereno", "☀️"),
            ("Pioggia", "🌧️"),
            ("Tempesta", "⛈️"),
            ("Neve", "❄️"),
            ("Nebbia", "🌫️"),
            ("Oscurità", "🌑"),
        ):
            menu.add_command(
                label=f"{icon} {translate_weather(canonical)}",
                command=lambda w=canonical: DM_GUI._apply_weather_change(self, w, trigger_redraw=True),
            )
        if event is not None:
            menu.tk_popup(event.x_root, event.y_root)
        elif hasattr(self, "top_status_weather_lbl"):
            lbl = self.top_status_weather_lbl
            menu.tk_popup(lbl.winfo_rootx(), lbl.winfo_rooty() + lbl.winfo_height())

    def _broadcast_fow_update(self):
        if self.server.game_state.current_map:
            cur_map = self.server.game_state.current_map
            if "fow_draft" not in cur_map:
                cur_map["fow_draft"] = cur_map.get("fow_revealed", []).copy()
            cur_map["fow_revealed"] = cur_map["fow_draft"].copy()
            fow_rev = cur_map["fow_revealed"]
            fow_draft = cur_map["fow_draft"]
            fow_enabled = cur_map.get("fow_enabled", False)
            broadcast(self.server.game_state, make_fow_update_broadcast(fow_rev, fow_draft, fow_enabled=fow_enabled))
            self.log_to_chat("[SISTEMA] Nebbia di Guerra sincronizzata con i giocatori.")

    def on_token_drop(self, token_name, q, r):
        player = self.server.game_state.find_player(token_name)
        if player:
            command_handlers["MOVE_REQUEST"]({"to": [q, r], "is_dm_force": True}, player, self.server.game_state)

    def on_tokens_group_drop(self, moves):
        """Muove in blocco più token selezionati applicando la forzatura DM."""
        handler = command_handlers.get("MOVE_REQUEST")
        if not handler:
            return
        for token_name, q, r in (moves or []):
            player = self.server.game_state.find_player(token_name)
            if player:
                handler({"to": [q, r], "is_dm_force": True}, player, self.server.game_state)

    def on_hex_right_clicked(self, event, clicked_hex, token_name):
        if token_name:
            # Seleziona il token nella listbox in base al nome
            for i in range(self.player_listbox.size()):
                name = self.get_player_name_from_listbox(i)
                if name == token_name:
                    self.player_listbox.selection_clear(0, "end")
                    self.player_listbox.selection_set(i)
                    self.player_listbox.activate(i)
                    self.on_player_selected(None)
                    break
                    
            # Apri il menu contestuale gia' esistente per i player
            try:
                self.player_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.player_menu.grab_release()
        else:
            # Menu contestuale della mappa (hex vuoto)
            map_menu = tk.Menu(self.master, tearoff=0)
            selected_name = self.get_player_name_from_listbox()
            if selected_name:
                map_menu.add_command(
                    label=f"📍 Muovi qui '{selected_name}'",
                    command=lambda n=selected_name, h=clicked_hex: self.move_selected_token_to_hex(n, h)
                )
                map_menu.add_separator()
            map_menu.add_command(label="Imposta Punto di Spawn", command=lambda: self.set_spawn_point(clicked_hex))
            
            cur_map = getattr(self.server.game_state, "current_map", None)
            traps = cur_map.get("traps", []) if cur_map else []
            trap_here = next((t for t in traps if t.get("q") == clicked_hex.q and t.get("r") == clicked_hex.r), None)
            
            if trap_here:
                map_menu.add_command(label=f"🗑️ Rimuovi Trappola ({trap_here.get('name', 'Trappola')})", 
                                    command=lambda: self.remove_trap_at(clicked_hex))
                if trap_here.get("triggered", False):
                    map_menu.add_command(label="🔄 Resetta Trappola (Riattiva)", 
                                        command=lambda: self.reset_trap_at(clicked_hex))
            else:
                map_menu.add_command(label="⚠️ Piazza Trappola 5e...", command=lambda: self.open_place_trap_dialog(clicked_hex))

            # Menu Terreno Difficile al volo D&D 5e
            diff_menu = tk.Menu(map_menu, tearoff=0)
            diff_terrain = cur_map.setdefault("difficult_terrain", {}) if cur_map else {}
            pos_key = f"{clicked_hex.q},{clicked_hex.r}"
            current_t = diff_terrain.get(pos_key)

            diff_menu.add_command(label="💩 Fango / Melma (x2 Movimento)", command=lambda: self.set_difficult_terrain_at(clicked_hex, "fango"))
            diff_menu.add_command(label="🧊 Ghiaccio / Scivoloso (TS Des o Prono, Svantaggio)", command=lambda: self.set_difficult_terrain_at(clicked_hex, "ghiaccio"))
            diff_menu.add_command(label="🌿 Rovi / Spine (1d4 Danno, Svantaggio)", command=lambda: self.set_difficult_terrain_at(clicked_hex, "rovi"))
            diff_menu.add_command(label="🪨 Macerie / Rocce (x2 Movimento)", command=lambda: self.set_difficult_terrain_at(clicked_hex, "macerie"))
            diff_menu.add_command(label="🌊 Palude / Acqua Profonda (x2 Movimento, Svantaggio)", command=lambda: self.set_difficult_terrain_at(clicked_hex, "palude"))
            if current_t:
                diff_menu.add_separator()
                diff_menu.add_command(label=f"🗑️ Rimuovi Terreno Difficile ({str(current_t).capitalize()})", command=lambda: self.remove_difficult_terrain_at(clicked_hex))

            map_menu.add_cascade(label=f"🌾 Terreno Difficile{' (' + str(current_t).capitalize() + ')' if current_t else ''}...", menu=diff_menu)
            map_menu.add_separator()
            map_menu.add_command(label="🌑 Piazza Sfera di Oscurità Magica (R=3)", command=lambda: self.place_darkness_sphere_at(clicked_hex))

            try:
                map_menu.tk_popup(event.x_root, event.y_root)
            finally:
                map_menu.grab_release()

    def set_spawn_point(self, clicked_hex):
        if not self.server.game_state.current_map: return
        self.server.game_state.current_map["spawn_point"] = [clicked_hex.q, clicked_hex.r]
        self.log_to_chat(f"[SISTEMA] Punto di spawn impostato a [{clicked_hex.q}, {clicked_hex.r}].")
        from server.network import broadcast
        broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))

    def move_selected_token_to_hex(self, target_name, clicked_hex):
        """Sposta esplicitamente un token sull'esagono selezionato dal menu contestuale."""
        gs = getattr(getattr(self, "server", None), "game_state", None)
        cur_map = getattr(gs, "current_map", None) if gs else None
        if not target_name or not cur_map:
            return
        target_p = gs.find_player(target_name) if hasattr(gs, "find_player") else None
        prev_pos = list(target_p.position) if (target_p and getattr(target_p, "position", None)) else None
        new_pos = [clicked_hex.q, clicked_hex.r]
        if gs.move_player(target_name, new_pos):
            from server.network import broadcast
            if (
                target_p is not None
                and isinstance(cur_map, dict)
                and cur_map.get("fow_enabled", False)
            ):
                from server.rules.movement import is_party_fow_viewer
                from common.network_utils import _extract_rev_set
                if (
                    not is_party_fow_viewer(target_p)
                    and getattr(target_p, "layer", "token") != "gm"
                    and not getattr(target_p, "is_hidden", False)
                    and not getattr(target_p, "in_pocket_dimension", False)
                ):
                    rev_set = _extract_rev_set(cur_map)
                    was_vis = bool(prev_pos and len(prev_pos) >= 2 and (prev_pos[0], prev_pos[1]) in rev_set)
                    now_vis = (new_pos[0], new_pos[1]) in rev_set
                    if was_vis and not now_vis:
                        from common.protocol import make_player_left
                        broadcast(gs, make_player_left(target_p.name))
                    elif not was_vis and now_vis and hasattr(gs, "sanitize_player_for_players"):
                        from common.protocol import make_player_joined
                        broadcast(gs, make_player_joined(gs.sanitize_player_for_players(target_p)))
            broadcast(gs, make_player_move(target_name, new_pos))
            self.redraw_map_and_players()
            self.log_to_chat(f"[VTT] Token '{target_name}' spostato in [{clicked_hex.q}, {clicked_hex.r}].")

    def set_difficult_terrain_at(self, clicked_hex, terrain_type="fango", broadcast_now=True):
        """Imposta un tipo di terreno difficile al volo su un esagono e sincronizza tutti i client."""
        if not getattr(self.server.game_state, "current_map", None): return False
        cur_map = self.server.game_state.current_map
        diff_terrain = cur_map.setdefault("difficult_terrain", {})
        pos_key = f"{clicked_hex.q},{clicked_hex.r}"
        if isinstance(diff_terrain, dict) and diff_terrain.get(pos_key) == terrain_type:
            return False
        diff_terrain[pos_key] = terrain_type

        if broadcast_now:
            from server.network import broadcast
            broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
            self.server.game_state._trigger_gui_update()
            self.log_to_chat(f"[TERRENO] Applicato terreno difficile ({terrain_type.capitalize()}) a [{clicked_hex.q}, {clicked_hex.r}].")
            self.redraw_map_and_players()
        return True

    def remove_difficult_terrain_at(self, clicked_hex, broadcast_now=True):
        """Rimuove il terreno difficile da un esagono al volo e sincronizza i client."""
        if not getattr(self.server.game_state, "current_map", None): return False
        cur_map = self.server.game_state.current_map
        diff_terrain = cur_map.get("difficult_terrain", {})
        pos_key = f"{clicked_hex.q},{clicked_hex.r}"
        changed = False
        if isinstance(diff_terrain, dict) and pos_key in diff_terrain:
            del diff_terrain[pos_key]
            changed = True
        pos_tup = [clicked_hex.q, clicked_hex.r]
        if isinstance(diff_terrain, list) and pos_tup in diff_terrain:
            diff_terrain.remove(pos_tup)
            changed = True

        if broadcast_now:
            from server.network import broadcast
            broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
            self.server.game_state._trigger_gui_update()
            self.log_to_chat(f"[TERRENO] Rimosso terreno difficile a [{clicked_hex.q}, {clicked_hex.r}].")
            self.redraw_map_and_players()
        return changed

    def toggle_terrain_paint_tool(self):
        """Attiva o disattiva la modalità pennello per dipingere terreni difficili al volo sulla mappa."""
        if getattr(self, "terrain_paint_mode", False):
            self.terrain_paint_mode = False
            self.btn_terrain.config(style="Tool.TButton")
            self.log_to_chat("[SISTEMA] Modalità pennello terreno difficile disattivata.")
            return

        menu = tk.Menu(self.master, tearoff=0)
        types = [
            ("fango", "💩 Fango (x2 Movimento)"),
            ("ghiaccio", "🧊 Ghiaccio (TS Des CD10 o Prono)"),
            ("rovi", "🌿 Rovi (1d4 Danno da Spine)"),
            ("macerie", "🪨 Macerie (x2 Movimento)"),
            ("palude", "🌊 Palude (x2 Movimento, Svantaggio)"),
            ("clear", "🗑️ Cancella Terreno (Gomma)")
        ]
        def pick_brush(t):
            self._deactivate_all_map_tools(except_tool="terrain")
            self.active_terrain_brush = t
            self.terrain_paint_mode = True
            self.btn_terrain.config(style="Primary.TButton")
            self.log_to_chat(f"[SISTEMA] Pennello terreno difficile attivo: {t.capitalize()}. Clicca o trascina sulle caselle della mappa per applicare.")

        for code, label in types:
            menu.add_command(label=label, command=lambda c=code: pick_brush(c))

        bx = self.btn_terrain.winfo_rootx() + self.btn_terrain.winfo_width()
        by = self.btn_terrain.winfo_rooty()
        menu.tk_popup(bx, by)

    def toggle_darkness_filter(self):
        """Attiva o disattiva istantaneamente il filtro di Oscurità ambientale sulla mappa (D&D 5e)."""
        gs = self.server.game_state
        cur_w = str(getattr(gs, "weather", "Sereno")).strip().lower()
        new_w = "Sereno" if cur_w in ("oscurita", "oscurità", "darkness", "buio") else "Oscurità"
        DM_GUI._apply_weather_change(self, new_w, trigger_redraw=True)

    def place_darkness_sphere_at(self, clicked_hex, radius=3):
        """Piazza un'area di Oscurità Magica (AoE) centrata sull'esagono selezionato."""
        aoes = self.server.game_state.active_aoes
        aoe_entry = {
            "type": "sfera",
            "size": radius,
            "origin": [clicked_hex.q, clicked_hex.r],
            "color": "#09090b",
            "name": "Oscurità Magica",
            "creator": "DM"
        }
        aoes.append(aoe_entry)
        from common.protocol import make_game_state, make_chat_broadcast
        from server.network import broadcast
        self.server.game_state._trigger_gui_update()
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
        broadcast(self.server.game_state, make_chat_broadcast("Sistema", f"🌑 Una sfera di Oscurità Magica (Raggio={radius}) avvolge le coordinate [{clicked_hex.q}, {clicked_hex.r}]!"))
        self.redraw_map_and_players()

    def _show_door_management_menu(self, door, clicked_hex):
        menu = tk.Menu(self.master, tearoff=0)
        cur_st = door.get("state", "closed").upper()
        menu.add_command(label=f"🚪 Porta a [{clicked_hex.q}, {clicked_hex.r}] (Stato: {cur_st})", state="disabled")
        menu.add_separator()
        
        def set_state(st):
            door["state"] = st
            from server.network import broadcast
            from server.rules.movement import refresh_party_fow
            broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
            broadcast(self.server.game_state, make_chat_broadcast("Sistema", f"🚪 Porta a ({clicked_hex.q}, {clicked_hex.r}) impostata su '{st.upper()}' dal DM."))
            if refresh_party_fow(self.server.game_state):
                broadcast(self.server.game_state, make_fow_update_broadcast(self.server.game_state.current_map["fow_revealed"], self.server.game_state.current_map["fow_draft"]))
            self.server.game_state._trigger_gui_update()
            self.redraw_map_and_players()

        menu.add_command(label="🔓 Imposta: Aperta", command=lambda: set_state("open"))
        menu.add_command(label="🚪 Imposta: Chiusa", command=lambda: set_state("closed"))
        menu.add_command(label="🔒 Imposta: Serrata (a Chiave)", command=lambda: set_state("locked"))
        menu.add_command(label="🚪S Imposta: Segreta (Nascosta ai PG)", command=lambda: set_state("secret"))
        menu.add_separator()
        
        def set_dc():
            cur_dc = door.get("dc", 15)
            new_dc = simpledialog.askinteger("CD Serratura", "Inserisci CD per scassinare la porta (1-30):", initialvalue=cur_dc, minvalue=1, maxvalue=30)
            if new_dc is not None:
                door["dc"] = new_dc
                from server.network import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
                self.server.game_state._trigger_gui_update()

        def rename_door():
            cur_name = door.get("name", "Porta")
            new_name = simpledialog.askstring("Rinomina Porta", "Inserisci il nome della porta (es. Porta di Ferro, Cancello):", initialvalue=cur_name)
            if new_name:
                door["name"] = new_name
                from server.network import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
                self.server.game_state._trigger_gui_update()

        def delete_door():
            if messagebox.askyesno("Elimina Porta", f"Rimuovere questa porta a [{clicked_hex.q}, {clicked_hex.r}]?"):
                doors = self.server.game_state.current_map.get("doors", [])
                if door in doors:
                    doors.remove(door)
                from server.network import broadcast
                from server.rules.movement import refresh_party_fow
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
                broadcast(self.server.game_state, make_chat_broadcast("Sistema", f"🚪 Porta a ({clicked_hex.q}, {clicked_hex.r}) rimossa dal DM."))
                if refresh_party_fow(self.server.game_state):
                    broadcast(self.server.game_state, make_fow_update_broadcast(self.server.game_state.current_map["fow_revealed"], self.server.game_state.current_map["fow_draft"]))
                self.server.game_state._trigger_gui_update()
                self.redraw_map_and_players()

        def set_break_dc():
            cur_bdc = door.get("break_dc", door.get("dc", 15) + 2)
            new_bdc = simpledialog.askinteger("CD Sfondare", "Inserisci CD per sfondare la porta con Forza (1-30):", initialvalue=cur_bdc, minvalue=1, maxvalue=30)
            if new_bdc is not None:
                door["break_dc"] = new_bdc
                from server.network import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
                self.server.game_state._trigger_gui_update()

        def set_key_name():
            cur_key = door.get("key_name", "")
            new_key = simpledialog.askstring("Chiave Richiesta", "Nome dell'oggetto chiave che apre questa porta (es. Chiave di Ferro):", initialvalue=cur_key)
            if new_key is not None:
                door["key_name"] = new_key.strip()
                from server.network import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
                self.server.game_state._trigger_gui_update()

        menu.add_command(label=f"🔑 Imposta CD Scassinamento (Attuale: {door.get('dc', 15)})...", command=set_dc)
        menu.add_command(label=f"🔨 Imposta CD Sfondare con Forza (Attuale: {door.get('break_dc', door.get('dc', 15) + 2)})...", command=set_break_dc)
        menu.add_command(label=f"🗝️ Assegna Nome Chiave (Attuale: '{door.get('key_name', '') or 'Nessuna'}')...", command=set_key_name)
        menu.add_command(label=f"🏷️ Rinomina (Attuale: {door.get('name', 'Porta')})...", command=rename_door)
        menu.add_separator()
        menu.add_command(label="🗑️ Rimuovi Porta", command=delete_door)

        try:
            x = self.master.winfo_pointerx()
            y = self.master.winfo_pointery()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def open_room_pin_dialog(self, pin, clicked_hex):
        return dm_open_room_pin_dialog(self, pin, clicked_hex)

    def _show_time_fast_menu(self, event=None):
        menu = tk.Menu(self.master, tearoff=0)
        menu.add_command(label="⏱️ Avanzamento Rapido Tempo (Orologio Campagna)", state="disabled")
        menu.add_separator()
        
        def adv(seconds=0, minutes=0, hours=0, label="", is_rest=False):
            if hours > 0:
                self.advance_time(hours, is_rest=(is_rest or hours >= 8))
            else:
                self.server.game_state.advance_game_time(seconds=seconds, minutes=minutes)
                from common.protocol import make_game_state
                from server.network import broadcast
                broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
                self.server.game_state._trigger_gui_update()
                self.log_to_chat(f"⏱️ Il tempo avanza di {label}.")

        menu.add_command(label="+6 Secondi (1 Round)", command=lambda: adv(seconds=6, label="6 secondi (1 round)"))
        menu.add_command(label="+1 Minuto (10 Round)", command=lambda: adv(minutes=1, label="1 minuto"))
        menu.add_command(label="+10 Minuti (Esplorazione Stanza)", command=lambda: adv(minutes=10, label="10 minuti"))
        menu.add_command(label="+1 Ora (Riposo Breve)", command=lambda: adv(hours=1, is_rest=True, label="1 ora (Riposo Breve)"))
        menu.add_command(label="+8 Ore (Riposo Lungo)", command=lambda: adv(hours=8, is_rest=True, label="8 ore (Riposo Lungo)"))
        menu.add_separator()
        menu.add_command(label="📅 Apri Calendario di Harptos...", command=self.open_calendar_dialog)

        try:
            x = self.master.winfo_pointerx()
            y = self.master.winfo_pointery()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def start_dm_breath_weapon_targeting(self, actor_name=None):
        """Avvia il targeting AoE interattivo per l'Arma a Soffio del token Draconide selezionato dal DM."""
        from common.aoe_geometry import get_dragonborn_breath_aoe_spec
        from common.starter_equipment import resolve_character_racial_features

        target_name = actor_name or self.get_selected_player_name()
        if not target_name:
            self.show_toast("Seleziona prima un token Draconide.", title="🐲 Arma a Soffio", toast_type="warning")
            return False
        actor = self.server.game_state.find_player(target_name)
        if not actor:
            return False
        if "breath_weapon" not in resolve_character_racial_features(actor):
            self.show_toast(f"{actor.name} non possiede il privilegio razziale Arma a Soffio.", title="🐲 Arma a Soffio", toast_type="warning")
            return False
        origin_pos = list(actor.position[:2]) if isinstance(getattr(actor, "position", None), (list, tuple)) and len(actor.position) >= 2 else [0, 0]
        spec = get_dragonborn_breath_aoe_spec(actor)
        self._deactivate_all_map_tools(except_tool="aoe")
        self.aoe_mode = True
        self.aoe_params = {
            "mode": "breath_weapon",
            "actor_name": actor.name,
            "origin": origin_pos,
            "area_shape": spec["shape"],
        }
        if getattr(self, "map_canvas", None):
            self.map_canvas._last_aoe_preview_result = None
            self.map_canvas._last_aoe_preview_world_ft = None
            self.map_canvas.aoe_preview_params = {
                "engine": "tactical_aoe",
                "type": spec["shape"],
                "shape": spec["shape"],
                "origin": origin_pos,
                "origin_entity_name": actor.name,
                "length_ft": spec["length_ft"],
                "width_ft": spec["width_ft"],
                "cone_half_angle_deg": spec["cone_half_angle_deg"],
                "color": spec["color"],
                "label": f"Arma a Soffio di {actor.name} ({spec['ancestry']} - {spec['damage_type']})",
                "save_label": f"{spec['damage_dice']} | TS {spec['save_ability']} CD {spec['save_dc']}",
                "cancel_on_right_click": True,
            }
            try:
                self.map_canvas.config(cursor="tcross")
            except Exception:
                pass
            self.map_canvas._draw_aoe_preview()
        self.show_toast(
            f"Scegli la direzione per l'Arma a Soffio di {actor.name} ({spec['area_it']}). Click DX / ESC per annullare.",
            title="🐲 Arma a Soffio (DM)",
            toast_type="info",
        )
        return True

    def on_hex_clicked(self, clicked_hex):
        if not self.server.game_state.current_map: return

        if getattr(self, "aoe_mode", False) and getattr(self, "aoe_params", None):
            params = dict(self.aoe_params)
            if params.get("mode") == "breath_weapon":
                from common.aoe_geometry import map_coord_to_world_feet, resolve_direction_angle_deg
                from server.rules.class_abilities import handle_class_feature_request
                origin_pos = list(params.get("origin") or [0, 0])
                preview_res = getattr(getattr(self, "map_canvas", None), "_last_aoe_preview_result", None)
                direction_deg = getattr(preview_res, "direction_deg", None) if preview_res is not None else None
                if direction_deg is None:
                    g_type = self.server.game_state.current_map.get("grid_type", "hex")
                    try:
                        ox_ft, oy_ft = map_coord_to_world_feet(origin_pos, grid_type=g_type)
                        direction_deg = resolve_direction_angle_deg(
                            (ox_ft, oy_ft),
                            target_point=[clicked_hex.q, clicked_hex.r],
                            grid_type=g_type,
                        )
                    except ValueError:
                        self.show_toast("Clicca una direzione valida attorno al token.", title="🐲 Direzione Non Valida", toast_type="warning")
                        return
                dm_actor = type("DMCaster", (), {"name": "DM", "role": "DM", "conn": None, "conditions": []})()
                handle_class_feature_request(
                    {
                        "feature": "breath_weapon",
                        "actor_name": params.get("actor_name"),
                        "origin": origin_pos,
                        "direction_deg": round(float(direction_deg), 4),
                        "target_point": [clicked_hex.q, clicked_hex.r],
                        "area_shape": params.get("area_shape"),
                    },
                    dm_actor,
                    self.server.game_state,
                )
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
                self.redraw_map_and_players()
                return

            aoe_type = params.get("type", "sfera")
            sel_caster_name = self.get_selected_player_name()
            sel_caster = self.server.game_state.find_player(sel_caster_name) if sel_caster_name else None
            if aoe_type in ("cono", "linea"):
                if sel_caster and getattr(sel_caster, "position", None):
                    origin_pt = list(sel_caster.position[:2])
                    target_pt = [clicked_hex.q, clicked_hex.r]
                elif getattr(self, "_aoe_pending_origin", None) is None:
                    self._aoe_pending_origin = [clicked_hex.q, clicked_hex.r]
                    self.show_toast("Origine impostata! Clicca ora la direzione/bersaglio.", title="🔥 AoE Direzionale", toast_type="info")
                    return
                else:
                    origin_pt = list(self._aoe_pending_origin)
                    target_pt = [clicked_hex.q, clicked_hex.r]
                    self._aoe_pending_origin = None
                aoe_data = {
                    "type": aoe_type,
                    "origin": origin_pt,
                    "target": target_pt,
                    "size": params.get("size", 3),
                    "color": params.get("color", "#EF4444"),
                }
            else:
                aoe_data = {
                    "type": aoe_type,
                    "origin": [clicked_hex.q, clicked_hex.r],
                    "size": params.get("size", 3),
                    "color": params.get("color", "#EF4444"),
                }
            for k in ("req_save", "stat", "dc", "dmg", "half", "concentration", "name"):
                if k in params:
                    aoe_data[k] = params[k]
            caster_obj = sel_caster if sel_caster else type("DMCaster", (), {"name": "DM", "role": "DM", "conn": None, "conditions": []})()
            from server.rules.map_interaction import handle_create_aoe_request
            handle_create_aoe_request({"aoe_data": aoe_data}, caster_obj, self.server.game_state)
            self.aoe_mode = False
            self._aoe_pending_origin = None
            if getattr(self, "map_canvas", None):
                self.map_canvas.aoe_preview_params = None
                self.map_canvas.delete("aoe_preview")
                try:
                    self.map_canvas.config(cursor="")
                except Exception:
                    pass
            self.redraw_map_and_players()
            self.show_toast(f"AoE ({aoe_type}) piazzata a [{clicked_hex.q}, {clicked_hex.r}]!", title="🔥 Area d'Effetto", toast_type="success")
            return

        if getattr(self, "terrain_paint_mode", False):
            brush = getattr(self, "active_terrain_brush", "fango")
            if brush == "clear":
                self.remove_difficult_terrain_at(clicked_hex)
            else:
                self.set_difficult_terrain_at(clicked_hex, brush)
            return
        
        if getattr(self, "door_mode_var", None) and self.door_mode_var.get():
            doors = self.server.game_state.current_map.setdefault("doors", [])
            target_door = next((d for d in doors if d.get("q") == clicked_hex.q and d.get("r") == clicked_hex.r), None)
            if target_door:
                self._show_door_management_menu(target_door, clicked_hex)
            else:
                doors.append({"q": clicked_hex.q, "r": clicked_hex.r, "state": "closed", "name": "Porta in Legno", "dc": 15, "break_dc": 17, "key_name": ""})
                from server.network import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
                broadcast(self.server.game_state, make_chat_broadcast("Sistema", f"🚪 Il DM ha posizionato una Porta Chiusa a ({clicked_hex.q}, {clicked_hex.r})."))
                self.server.game_state._trigger_gui_update()
                self.redraw_map_and_players()
                self.show_toast(f"Porta posizionata a [{clicked_hex.q}, {clicked_hex.r}]", title="🚪 Nuova Porta", toast_type="success")
            return

        if getattr(self, "room_pin_mode_var", None) and self.room_pin_mode_var.get():
            pins = self.server.game_state.current_map.setdefault("room_pins", [])
            target_pin = next((p for p in pins if p.get("q") == clicked_hex.q and p.get("r") == clicked_hex.r), None)
            self.open_room_pin_dialog(target_pin, clicked_hex)
            return

        if getattr(self, "teleport_mode_var", None) and self.teleport_mode_var.get():
            pos_key = f"{clicked_hex.q},{clicked_hex.r}"
            teleports = self.server.game_state.current_map.setdefault("teleports", {})
            tp_changed = False
            if pos_key in teleports:
                if messagebox.askyesno("Teletrasporto", "Rimuovere questo teletrasporto?"):
                    del teleports[pos_key]
                    tp_changed = True
            else:
                target_map = simpledialog.askstring("Teletrasporto", "Inserisci il nome del file mappa (es. taverna.json):")
                if target_map:
                    teleports[pos_key] = target_map
                    tp_changed = True
            if tp_changed:
                self.server.game_state._trigger_gui_update()
                self.redraw_map_and_players()
                if hasattr(self, "_sync_player_display_window"):
                    self._sync_player_display_window()
                from common.protocol import make_map_data_update_broadcast
                from common.network_utils import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(self.server.game_state.current_map))
            return
            
        mode_str = self.fow_mode_var.get()
        mode = "move"
        if mode_str in ("Cancella Nebbia", "Erase Fog", _t("fow_mode_erase")): mode = "reveal"
        elif mode_str in ("Disegna Nebbia", "Draw Fog", _t("fow_mode_draw")): mode = "hide"

        # Se non si sta dipingendo la nebbia, un click su una spilla esistente apre le sue note
        pins = self.server.game_state.current_map.get("room_pins", [])
        pin_under_click = next((p for p in pins if p.get("q") == clicked_hex.q and p.get("r") == clicked_hex.r), None)
        if pin_under_click and mode == "move":
            self.open_room_pin_dialog(pin_under_click, clicked_hex)
            return
        
        map_hexes = {Hex(q, r) for q, r in self.server.game_state.current_map.get("hexes", [])}
        if map_hexes and clicked_hex not in map_hexes: return
        
        if mode in ("reveal", "hide"):
            self._paint_fow_at(clicked_hex, mode, map_hexes=map_hexes, redraw_now=True)
            return
        # In modalità "move", un click singolo su cella vuota non teletrasporta più accidentalmente il token selezionato:
        # usare Drag & Drop sul canvas oppure Tasto Destro -> "📍 Muovi qui '<nome>'".
        return

    def _paint_fow_at(self, clicked_hex, mode, map_hexes=None, redraw_now=True):
        """Applica il pennello Nebbia di Guerra (reveal/hide) rispettando grid_type della mappa."""
        cur_map = getattr(self.server.game_state, "current_map", None)
        if not isinstance(cur_map, dict) or mode not in ("reveal", "hide"):
            return False
        if map_hexes is None:
            map_hexes = {Hex(q, r) for q, r in cur_map.get("hexes", [])}
        if map_hexes and clicked_hex not in map_hexes:
            return False

        grid_type = cur_map.get("grid_type", "hex")
        drafted = {Hex(h[0], h[1]) for h in cur_map.get("fow_draft", cur_map.get("fow_revealed", []))}
        changed = False
        brush_rad = self.fow_brush_radius_var.get() if hasattr(self, "fow_brush_radius_var") else 0
        if brush_rad > 0:
            target_hexes = get_sphere_hexes(clicked_hex, brush_rad, grid_type=grid_type)
        else:
            target_hexes = [clicked_hex]

        for h in target_hexes:
            if not map_hexes or h in map_hexes:
                if mode == "reveal" and h not in drafted:
                    drafted.add(h)
                    changed = True
                elif mode == "hide" and h in drafted:
                    drafted.remove(h)
                    changed = True

        if changed:
            cur_map["fow_draft"] = [[h.q, h.r] for h in drafted]
            if redraw_now:
                self.redraw_map_and_players()
        return changed

    def _on_hex_drag_paint(self, dragged_hex):
        """Dipinge Nebbia di Guerra o Terreno Difficile in continuo durante il trascinamento (<B1-Motion>)."""
        cur_map = getattr(self.server.game_state, "current_map", None)
        if not isinstance(cur_map, dict):
            return
        if getattr(self, "terrain_paint_mode", False):
            brush = getattr(self, "active_terrain_brush", "fango")
            changed = (
                self.remove_difficult_terrain_at(dragged_hex, broadcast_now=False)
                if brush == "clear"
                else self.set_difficult_terrain_at(dragged_hex, brush, broadcast_now=False)
            )
            if changed:
                self._drag_paint_terrain_dirty = True
                self.redraw_map_and_players()
            return

        mode_str = self.fow_mode_var.get() if hasattr(self, "fow_mode_var") else ""
        if mode_str in ("Cancella Nebbia", "Erase Fog", _t("fow_mode_erase")):
            self._paint_fow_at(dragged_hex, "reveal", redraw_now=True)
        elif mode_str in ("Disegna Nebbia", "Draw Fog", _t("fow_mode_draw")):
            self._paint_fow_at(dragged_hex, "hide", redraw_now=True)

    def _on_hex_drag_paint_end(self):
        """Finalizza e sincronizza in rete eventuali modifiche dipinte durante il trascinamento."""
        if getattr(self, "_drag_paint_terrain_dirty", False):
            self._drag_paint_terrain_dirty = False
            cur_map = getattr(self.server.game_state, "current_map", None)
            if isinstance(cur_map, dict):
                from server.network import broadcast
                broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
                self.server.game_state._trigger_gui_update()
                self.redraw_map_and_players()
    
    def redraw_map_and_players(self):
        map_data = self.server.game_state.current_map
        players_data = {}
        for p in self.server.game_state.get_all_players():
            players_data[p.name] = {
                "position": p.position,
                "hp": p.hp,
                "hp_max": p.max_hp,
                "is_party_member": getattr(p, "is_party_member", False),
                "is_companion": getattr(p, "is_companion", False),
                "conditions": list(getattr(p, "conditions", [])),
                "size": getattr(p, "size", getattr(p, "size_mult", 1)),
                "size_mult": getattr(p, "size_mult", 1),
                "layer": getattr(p, "layer", "token"),
                "elevation": getattr(p, "elevation", 0),
                "active_effects": list(getattr(p, "active_effects", [])),
                "condition_durations": dict(getattr(p, "condition_durations", {})),
                "temp_hp": getattr(p, "temp_hp", 0),
                "ac": getattr(p, "ac", 10),
                "in_pocket_dimension": getattr(p, "in_pocket_dimension", False),
                "concentrating_on": getattr(p, "concentrating_on", None),
                "in_combat": getattr(p, "in_combat", True),
                "aura_radius": getattr(p, "aura_radius", 0),
                "aura_color": getattr(p, "aura_color", "yellow"),
                "light_radius": getattr(p, "light_radius", 0),
                "light_color": getattr(p, "light_color", "#FFD700"),
                "avatar_b64": getattr(p, "avatar_b64", None) or (p.full_sheet.get("avatar_b64") if isinstance(getattr(p, "full_sheet", None), dict) else None),
                "is_hidden": getattr(p, "is_hidden", False),
                "legendary_resistances_max": getattr(p, "legendary_resistances_max", 0),
                "legendary_actions_max": getattr(p, "legendary_actions_max", 0),
                "vision_radius": getattr(p, "vision_radius", 6),
                "has_darkvision": getattr(p, "has_darkvision", None),
                "full_sheet": getattr(p, "full_sheet", None),
            }
        turn_player = self.server.game_state.get_current_turn_player()
        turn_name = turn_player.name if turn_player else ""
        is_player_view = bool(getattr(self, "dm_player_view_var", None) and self.dm_player_view_var.get())
        view_name = ""
        if is_player_view:
            sel_pname = self.get_player_name_from_listbox()
            if sel_pname and sel_pname in players_data:
                view_name = sel_pname
            else:
                party_fallback = next(
                    (
                        pname for pname, pdata in players_data.items()
                        if pdata.get("is_party_member") or pdata.get("is_companion")
                    ),
                    None,
                )
                view_name = party_fallback or (next(iter(players_data), "") if players_data else "__PLAYER_VIEW__")
        if hasattr(self, "map_canvas") and self.map_canvas is not None:
            self.map_canvas.is_dm = not is_player_view
        
        time_hour = getattr(self.server.game_state, "time_hour", 12)
        time_minute = getattr(self.server.game_state, "time_minute", 0)
        weather = getattr(self.server.game_state, "weather", "Sereno")
        combat_active = getattr(self.server.game_state, "combat_active", False)
        combat_order = [p.name for p in self.server.game_state.players] if combat_active else []
        round_number = getattr(self.server.game_state, "round_number", 1)
        
        auto_day_night = True
        if hasattr(self.server.game_state, "automation_settings") and isinstance(self.server.game_state.automation_settings, dict):
            auto_day_night = self.server.game_state.automation_settings.get("auto_day_night_cycle", True)

        self._update_map_scale_pill()
        self._update_map_env_pill()
        try:
            self._sync_player_display_window()
        except Exception:
            pass
        self.map_canvas.update_data(
            map_data, 
            players_data, 
            player_name=view_name, 
            turn_player_name=turn_name, 
            aoes_data=getattr(self.server.game_state, "active_aoes", []),
            time_hour=time_hour,
            weather=weather,
            combat_active=combat_active,
            combat_order=combat_order,
            round_number=round_number,
            time_minute=time_minute,
            auto_day_night=auto_day_night
        )

    def _update_map_env_pill(self):
        if not hasattr(self, "top_status_env_lbl"):
            return
        cur_map = getattr(self.server.game_state, "current_map", None) if hasattr(self, "server") and hasattr(self.server, "game_state") else None
        is_outdoor = cur_map.get("outdoor", True) if isinstance(cur_map, dict) else True
        if is_outdoor:
            self.top_status_env_lbl.config(
                text=_t("map_env_outdoor"),
                fg=ACCENT_GREEN
            )
        else:
            self.top_status_env_lbl.config(
                text=_t("map_env_indoor"),
                fg="#818CF8"
            )

    def update_canvas(self):
        self.redraw_map_and_players()

    def toggle_map_outdoor(self):
        cur_map = getattr(self.server.game_state, "current_map", None) if hasattr(self, "server") and hasattr(self.server, "game_state") else None
        if not cur_map or not isinstance(cur_map, dict):
            return
        cur_val = cur_map.get("outdoor", True)
        cur_map["outdoor"] = not cur_val
        new_val = cur_map["outdoor"]
        
        env_label = _t("map_env_outdoor") if new_val else _t("map_env_indoor")
        msg = _t("map_env_switched", env=env_label)
        self.log_to_chat(msg, sender="Sistema", color="#10B981" if new_val else "#818CF8")
        
        from server.network import broadcast
        broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
        broadcast(self.server.game_state, make_chat_broadcast("Sistema", msg))
        
        self._update_map_env_pill()
        self.update_canvas()

    def _update_map_scale_pill(self):
        if not hasattr(self, "top_status_scale_lbl"):
            return
        from common.i18n import get_map_scale_info
        cur_map = getattr(self.server.game_state, "current_map", None) if hasattr(self, "server") and hasattr(self.server, "game_state") else None
        info = get_map_scale_info(cur_map)
        per_hex = info["per_hex"]
        per_hex_str = str(int(per_hex)) if per_hex == int(per_hex) else f"{per_hex:g}"
        self.top_status_scale_lbl.config(
            text=f"🗺️ {info['scale_name']}: 1 hex = {per_hex_str} {info['unit_label']}"
        )

    def _show_map_scale_menu(self, event=None):
        menu = tk.Menu(self.master, tearoff=0)
        menu.add_command(
            label="⚔️ Combattimento (1 hex = 5 ft / 1.5 m)",
            command=lambda: self._set_active_map_scale("combat")
        )
        menu.add_command(
            label="🧭 Esplorazione / POI (1 hex = 1 mi / 1.5 km)",
            command=lambda: self._set_active_map_scale("exploration")
        )
        menu.add_command(
            label="🌍 Mondo / Regione (1 hex = 6 mi / 9 km)",
            command=lambda: self._set_active_map_scale("world")
        )
        menu.add_separator()
        menu.add_command(
            label="📏 Scala Personalizzata...",
            command=lambda: self._set_active_map_scale("custom")
        )
        try:
            x = event.x_root if event else self.top_status_scale_lbl.winfo_rootx()
            y = event.y_root if event else (self.top_status_scale_lbl.winfo_rooty() + self.top_status_scale_lbl.winfo_height())
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _set_active_map_scale(self, scale_type: str):
        if not hasattr(self, "server") or not getattr(self.server.game_state, "current_map", None):
            return
        cur_map = self.server.game_state.current_map
        if scale_type == "custom":
            from common.i18n import get_distance_unit
            u_default = "m" if get_distance_unit() == "m" else "ft"
            val_str = simpledialog.askstring(
                "Scala Mappa Personalizzata",
                "Inserisci la distanza per 1 esagono (es. '10 ft', '3 m', '24 mi', '36 km'):",
                initialvalue=f"10 {u_default}",
                parent=self.master
            )
            if not val_str:
                return
            parts = val_str.strip().replace(",", ".").split()
            try:
                val_num = float(parts[0])
            except (ValueError, IndexError):
                messagebox.showerror("Errore", "Valore numerico non valido per la scala.")
                return
            u_custom = parts[1].lower() if len(parts) > 1 and parts[1].lower() in ("ft", "m", "mi", "km") else u_default
            cur_map["map_scale_type"] = "custom"
            cur_map["hex_scale_value"] = val_num
            cur_map["hex_scale_unit"] = u_custom
        else:
            cur_map["map_scale_type"] = scale_type
            cur_map.pop("hex_scale_value", None)
            cur_map.pop("hex_scale_unit", None)

        self._update_map_scale_pill()
        self.redraw_map_and_players()
        from server.network import broadcast
        broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
        from common.i18n import get_map_scale_info
        info = get_map_scale_info(cur_map)
        per_hex = info["per_hex"]
        per_hex_str = str(int(per_hex)) if per_hex == int(per_hex) else f"{per_hex:g}"
        self.show_toast(
            f"Scala mappa aggiornata: {info['scale_name']} (1 hex = {per_hex_str} {info['unit_label']})",
            title="Scala Mappa",
            toast_type="info"
        )

    def _show_grid_type_menu(self, event=None):
        menu = tk.Menu(self.master, tearoff=0, bg=SURFACE_COLOR, fg=TEXT_COLOR, font=self.default_font)
        menu.add_command(label=_t("grid_hex"), command=lambda: self.set_map_grid_type("hex"))
        menu.add_command(label=_t("grid_square"), command=lambda: self.set_map_grid_type("square"))
        menu.add_command(label=_t("grid_none"), command=lambda: self.set_map_grid_type("none"))
        try:
            x = event.x_root if event else self.top_status_grid_lbl.winfo_rootx()
            y = event.y_root if event else (self.top_status_grid_lbl.winfo_rooty() + self.top_status_grid_lbl.winfo_height())
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def set_map_grid_type(self, grid_type):
        if not hasattr(self, "server") or not getattr(self.server, "game_state", None):
            return
        if not getattr(self.server.game_state, "current_map", None):
            return
        cur_map = self.server.game_state.current_map
        cur_map["grid_type"] = grid_type
        grid_names = {"hex": _t("grid_hex"), "square": _t("grid_square"), "none": _t("grid_none")}
        name_str = grid_names.get(grid_type, grid_type)
        if hasattr(self, "top_status_grid_lbl"):
            self.top_status_grid_lbl.config(text=f"🌐 {_t('grid_type_menu')}: {name_str}")
        self.redraw_map_and_players()
        from server.network import broadcast
        broadcast(self.server.game_state, make_map_data_update_broadcast(cur_map))
        self.show_toast(f"Tipo griglia impostato a: {name_str}", title=_t("grid_type_menu"), toast_type="info")

    def set_selected_player_size(self, size_name):
        player_name = self.get_selected_player_name()
        if not player_name:
            return
        player = self.server.game_state.find_player(player_name)
        if player:
            player.size = size_name
            self.server.game_state._trigger_gui_update()
            from common.protocol import make_game_state
            from server.network import broadcast
            broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
            self.redraw_map_and_players()
            self.show_toast(f"Dimensioni di {player_name}: {size_name.title()}", title="Token Size", toast_type="info")

    def toggle_selected_player_gm_layer(self):
        player_name = self.get_selected_player_name()
        if not player_name:
            return
        player = self.server.game_state.find_player(player_name)
        if player:
            cur_layer = getattr(player, "layer", "token")
            new_layer = "gm" if cur_layer != "gm" else "token"
            player.layer = new_layer
            self.server.game_state._trigger_gui_update()
            from common.protocol import make_game_state
            from server.network import broadcast
            broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
            self.redraw_map_and_players()
            status_text = "spostato nel LIVELLO GM (invisibile ai giocatori)" if new_layer == "gm" else "spostato nel LIVELLO TOKEN (visibile)"
            self.show_toast(f"{player_name} {status_text}", title="GM Layer", toast_type="info")

    def toggle_whiteboard_pen(self):
        if not self.map_canvas: return
        will_activate = not getattr(self.map_canvas, "pen_mode", False)
        if will_activate:
            self._deactivate_all_map_tools(except_tool="pen")
        is_active = self.map_canvas.toggle_pen_mode()
        if hasattr(self, "btn_pen"):
            self.btn_pen.config(style="Accent.TButton" if is_active else "Tool.TButton")
        self.show_toast("Modalità Penna Disegno: " + ("Attiva" if is_active else "Disattivata"), title="Lavagna", toast_type="info")

    def clear_whiteboard_drawings(self):
        if not messagebox.askyesno(_t("tool_clear_drawings"), "Cancellare tutti i disegni a mano libera dalla mappa?"):
            return
        if self.map_canvas:
            self.map_canvas.clear_drawings()
        if hasattr(self, "server") and hasattr(self.server, "game_state"):
            self.server.game_state.drawn_lines = []
            from server.network import broadcast
            broadcast(self.server.game_state, make_clear_drawings_broadcast())
            self.server.game_state._trigger_gui_update()
        self.show_toast("Disegni mappa cancellati", title="Lavagna", toast_type="info")

    def export_session_log(self):
        log_text = ""
        if hasattr(self, "chat_tabs"):
            for tname, txt_widget in self.chat_tabs.items():
                content = txt_widget.get("1.0", tk.END).strip()
                if content:
                    log_text += f"\n\n--- [TAB: {tname}] ---\n\n" + content

        if not log_text.strip():
            messagebox.showinfo(_t("export_log_title"), _t("export_log_empty"))
            return

        from tkinter import filedialog
        from datetime import datetime
        default_filename = f"Session_Log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        filepath = filedialog.asksaveasfilename(
            title=_t("menu_export_session_log"),
            initialfile=default_filename,
            filetypes=[("Markdown (*.md)", "*.md"), ("HTML (*.html)", "*.html"), ("Text (*.txt)", "*.txt")]
        )
        if not filepath:
            return

        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        campaign_name = getattr(self.server.game_state, 'active_campaign', None)
        campaign_str = campaign_name.name if campaign_name else "D&D Session"

        if filepath.endswith(".html"):
            safe_campaign = html.escape(str(campaign_str))
            safe_log = html.escape(str(log_text))
            safe_title = html.escape(str(_t('export_log_title')))
            html_content = f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<title>{safe_title} - {safe_campaign}</title>
<style>
body {{ background-color: #121316; color: #E5E7EB; font-family: 'Segoe UI', Tahoma, sans-serif; padding: 24px; line-height: 1.6; }}
h1 {{ color: #F59E0B; border-bottom: 2px solid #D97706; padding-bottom: 8px; }}
.meta {{ color: #9CA3AF; font-size: 0.9em; margin-bottom: 20px; }}
.log-box {{ background-color: #1A1B1E; border: 1px solid #374151; border-radius: 8px; padding: 18px; white-space: pre-wrap; font-family: 'Consolas', monospace; }}
</style>
</head>
<body>
<h1>📜 {safe_title} - {safe_campaign}</h1>
<div class="meta">Esportato il: {now_str} • D&D OmniCompanion</div>
<div class="log-box">{safe_log}</div>
</body>
</html>"""
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(html_content)
        else:
            md_content = f"""# 📜 {_t('export_log_title')} - {campaign_str}
**Data Esportazione:** {now_str}
**Piattaforma:** D&D OmniCompanion

---

```
{log_text}
```
"""
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(md_content)

        messagebox.showinfo(_t("export_log_title"), _t("export_log_saved").format(path=filepath))

    def open_calendar_dialog(self):
        try:
            from components.calendar_ui import CalendarDialog
            win = CalendarDialog(self.master, self.server.game_state, is_dm=True, network_or_server=self.server)
            win.grab_set()
        except ImportError as e:
            from common.messagebox import messagebox
            messagebox.showerror("Errore", f"Impossibile aprire il calendario: {e}")

    def open_quest_dialog(self):
        try:
            from components.quest_ui import QuestLogDialog
            QuestLogDialog(self.master, self.server.game_state, is_dm=True, network_or_server=self.server)
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire il diario: {e}")

    def open_shop_dialog(self):
        try:
            from components.shop_ui import ShopDialog
            ShopDialog(self.master, self.server.game_state, is_dm=True, network_or_server=self.server)
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire i negozi: {e}")

    def open_travel_panel(self):
        return dm_open_travel_panel(self)

    def update_state(self):
        self.update_player_list()

    def update_player_list(self):
        current_selection = self.player_listbox.curselection()
        prev_names = getattr(self, "_listbox_player_names", [])
        selected_names = [
            prev_names[idx] for idx in current_selection
            if 0 <= idx < len(prev_names) and prev_names[idx] is not None
        ]
        try:
            prev_yview = self.player_listbox.yview()
        except Exception:
            prev_yview = (0.0, 1.0)
        self.player_listbox.delete(0, tk.END)
        
        gs = self.server.game_state
        time_str = f"{gs.time_hour:02d}:00"
        if 6 <= gs.time_hour < 12: period = _t("period_morning")
        elif 12 <= gs.time_hour < 18: period = _t("period_afternoon")
        elif 18 <= gs.time_hour < 22: period = _t("period_evening")
        else: period = _t("period_night")
        
        months = ["", "Hammer", "Alturiak", "Ches", "Tarsakh", "Mirtul", "Kythorn", "Flamerule", "Eleasis", "Eleint", "Marpenoth", "Uktar", "Nightal"]
        month_name = months[gs.time_month] if hasattr(gs, 'time_month') and 1 <= gs.time_month <= 12 else "Mese Sconosciuto"
        
        self.lbl_time.config(text=f"{gs.time_day} {month_name} {getattr(gs, 'time_year', 1492)} - {time_str} ({period})")
        if hasattr(self, "weather_var") and self.weather_var.get() != translate_weather(gs.weather):
            self.weather_var.set(translate_weather(gs.weather))
            
        if hasattr(self, "lbl_campaign_name"):
            active_c = getattr(gs, "active_campaign", None)
            c_text = _t("campaign_active", name=active_c.name) if active_c else _t("campaign_none")
            self.lbl_campaign_name.config(text=c_text)
            
        # Aggiorna pillole status in alto
        if hasattr(self, "top_status_time_lbl"):
            time_icon = "☀️" if 6 <= gs.time_hour < 18 else "🌙"
            self.top_status_time_lbl.config(text=f"{time_icon} {time_str} ({period})")
        if hasattr(self, "top_status_weather_lbl"):
            weather_icons = {"Sereno": "🌤️", "Pioggia": "🌧️", "Tempesta": "⛈️", "Neve": "❄️", "Nebbia": "🌫️", "Oscurità": "🌑",
                             "Clear": "🌤️", "Rain": "🌧️", "Storm": "⛈️", "Snow": "❄️", "Fog": "🌫️", "Darkness": "🌑"}
            w_icon = weather_icons.get(gs.weather, "🌤️")
            self.top_status_weather_lbl.config(text=f"{w_icon} {translate_weather(gs.weather)}")
            
        if self.server.game_state.combat_active:
            # Mostra banner combattimento
            self.combat_controls_frame.pack(fill=tk.X, side=tk.TOP, pady=(0, 5), before=self.combat_list_frame)
            self.btn_combat.config(text=_t("btn_end_combat"), style='Danger.TButton')
            self.lbl_round.config(text=_t("lbl_round_num", round=self.server.game_state.round_number))
            self.btn_prev_turn.config(state=tk.NORMAL)
            self.btn_next_turn.config(state=tk.NORMAL)
            if hasattr(self, "top_status_combat_lbl"):
                self.top_status_combat_lbl.config(text=_t("status_in_combat", round=self.server.game_state.round_number), fg=ACCENT_RED)
        else:
            self.combat_controls_frame.pack_forget()
            self.btn_combat.config(text=_t("btn_start_combat"), style='Gold.TButton')
            self.lbl_round.config(text="Round: -")
            self.btn_prev_turn.config(state=tk.DISABLED)
            self.btn_next_turn.config(state=tk.DISABLED)
            if hasattr(self, "top_status_combat_lbl"):
                self.top_status_combat_lbl.config(text=_t("status_exploration"), fg=TEXT_MUTED)

        if hasattr(self, "top_status_automation_lbl") and hasattr(self.server, "game_state"):
            mode = getattr(self.server.game_state, "automation_mode", "full")
            mode_data = {
                "manual": ("🎲 Tavolo", ACCENT_GOLD),
                "hybrid": ("⚖️ Ibrido", ACCENT_BLUE),
                "full": ("⚡ Full Auto", ACCENT_GREEN),
                "tactical": ("⚡ Full Auto", ACCENT_GREEN)
            }
            txt, color = mode_data.get(mode, ("⚖️ Ibrido", ACCENT_BLUE))
            self.top_status_automation_lbl.config(text=txt, fg=color)

        if hasattr(self, "update_pending_actions_ui"):
            self.update_pending_actions_ui()

        # Calcolo Difficoltà Incontro (D&D 5e DMG p.82)
        if hasattr(self, "lbl_encounter_diff") and self.server.game_state:
            from common.encounter_calc import calculate_encounter_difficulty
            party_members = [p for p in self.server.game_state.players if getattr(p, "is_party_member", False)]
            party_levels = []
            for p in party_members:
                lvl = 1
                if getattr(p, "full_sheet", None):
                    lvl = p.full_sheet.get("level", 1) or 1
                party_levels.append(int(lvl))
            
            monsters = [p for p in self.server.game_state.players if not getattr(p, "is_party_member", False) and getattr(p, "in_combat", True)]
            monster_crs = []
            for m in monsters:
                cr = 1
                if getattr(m, "full_sheet", None):
                    raw_cr = m.full_sheet.get("cr")
                    cr = raw_cr if raw_cr not in (None, "") else 1
                monster_crs.append(cr)
                
            if party_levels and monster_crs:
                calc_res = calculate_encounter_difficulty(party_levels, monster_crs)
                diff = calc_res["difficulty"]
                eff_xp = calc_res["adjusted_xp"]
                diff_colors = {
                    "Facile": "#51CF66",
                    "Medio": "#339AF0",
                    "Difficile": "#FF922B",
                    "Mortale": "#FF6B6B"
                }
                c = diff_colors.get(diff, ACCENT_GOLD)
                self.lbl_encounter_diff.config(text=f"⚔️ Bilanciamento: {diff} ({eff_xp} XP eff.)", fg=c)
            else:
                self.lbl_encounter_diff.config(text="⚔️ Bilanciamento 5e: Nessun nemico", fg=TEXT_MUTED)

        if self.server.game_state:
            self._listbox_player_names = []
            players = self.server.game_state.get_all_players()
            if not self.server.game_state.combat_active:
                party = sorted([p for p in players if getattr(p, "is_party_member", False)], key=lambda p: p.initiative, reverse=True)
                npcs = sorted([p for p in players if not getattr(p, "is_party_member", False)], key=lambda p: p.initiative, reverse=True)
                
                ordered_list = []
                ordered_list.append(("--- PARTY ---", None))
                for p in party: ordered_list.append((p, "party"))
                ordered_list.append(("--- NPC ---", None))
                for p in npcs: ordered_list.append((p, "npc"))

                for i, item in enumerate(ordered_list):
                    if isinstance(item[0], str):
                        self._listbox_player_names.append(None)
                        self.player_listbox.insert(tk.END, item[0])
                        self.player_listbox.itemconfig(i, {'bg': SURFACE_COLOR, 'fg': TEXT_MUTED})
                    else:
                        p = item[0]
                        self._listbox_player_names.append(p.name)
                        display_text = self._format_dm_player_row(p, prefix="  ", is_turn=False, in_combat=True)
                        self.player_listbox.insert(tk.END, display_text)
                        self.player_listbox.itemconfig(i, {'bg': SURFACE_COLOR, 'fg': TEXT_COLOR})
            else:
                curr_turn_p = self.server.game_state.get_current_turn_player()
                for i, p in enumerate(players): 
                    self._listbox_player_names.append(p.name)
                    in_combat = getattr(p, 'in_combat', True) if self.server.game_state.combat_active else True
                    is_turn = bool(self.server.game_state.combat_active and in_combat and curr_turn_p and p.name == curr_turn_p.name)
                    
                    prefix = "➡️ " if is_turn else "  "
                    display_text = self._format_dm_player_row(p, prefix=prefix, is_turn=is_turn, in_combat=in_combat)
                        
                    self.player_listbox.insert(tk.END, display_text)
                    
                    if is_turn:
                        self.player_listbox.itemconfig(i, {'bg': '#D4AF37', 'fg': 'black'})
                    elif not in_combat and self.server.game_state.combat_active:
                        self.player_listbox.itemconfig(i, {'bg': SURFACE_COLOR, 'fg': TEXT_MUTED})
                    else:
                        self.player_listbox.itemconfig(i, {'bg': SURFACE_COLOR, 'fg': TEXT_COLOR})

        if selected_names:
            for r_idx, row_nm in enumerate(getattr(self, "_listbox_player_names", [])):
                if row_nm in selected_names:
                    try:
                        self.player_listbox.selection_set(r_idx)
                    except tk.TclError:
                        pass
        elif current_selection:
            try:
                self.player_listbox.selection_set(current_selection[0])
            except tk.TclError:
                pass
        if prev_yview:
            try:
                self.player_listbox.yview_moveto(prev_yview[0])
            except Exception:
                pass

    def _format_dm_player_row(self, p, prefix="  ", is_turn=False, in_combat=True):
        """Format a single DM player/entity listbox line with HP, temp HP, concentration, ready, and turn economy badges."""
        cond_list = list(getattr(p, "conditions", []) or [])
        conds = f" {{{', '.join(cond_list)}}}" if cond_list else ""
        hidden_str = "[N] " if getattr(p, "is_hidden", False) else ""
        conc_spell = getattr(p, "concentrating_on", None)
        conc_str = f" 🔮[Conc: {conc_spell}]" if conc_spell else ""
        has_ready = bool(getattr(p, "readied_action_data", None)) or any(
            str(c).strip().lower() == "azione preparata" for c in cond_list
        )
        ready_str = " ⏳[Prep]" if has_ready else ""
        if not in_combat and self.server.game_state.combat_active:
            return f"  {hidden_str}{p.name} [{_t('not_in_combat')}]{conc_str}{ready_str}{conds}"
        temp_hp = int(getattr(p, "temp_hp", 0) or 0)
        temp_str = f"+{temp_hp}" if temp_hp > 0 else ""
        init_badge = _t('sheet_init_badge')
        econ_str = ""
        if is_turn and self.server.game_state.combat_active:
            a_mark = "❌" if getattr(p, "has_acted_this_turn", False) else "✔"
            b_mark = "❌" if getattr(p, "bonus_action_used_this_turn", False) else "✔"
            r_mark = "❌" if getattr(p, "has_reacted_this_turn", False) else "✔"
            econ_str = f" [A:{a_mark} B:{b_mark} R:{r_mark}]"
        return f"{prefix}{hidden_str}{p.name} (HP: {p.hp}{temp_str}/{p.max_hp}) [{init_badge}: {p.initiative}]{econ_str}{conc_str}{ready_str}{conds}"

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
                msg = self.gui_queue.get_nowait()
                try:
                    msg_type = msg.get("type") if isinstance(msg, dict) else None
                    if msg_type == "UPDATE_STATE":
                        self.update_player_list()
                        self.redraw_map_and_players()
                    elif msg_type in ("PENDING_DAMAGE_PROMPT", "PENDING_DOOR_PROMPT", "PENDING_LEGENDARY_RES_PROMPT"):
                        self.update_pending_actions_ui()
                    elif msg_type == "LOG_MESSAGE":
                        self.log_to_chat(msg.get("payload"))
                    elif msg_type == "SHOW_COMBAT_CONFIG":
                        self.open_combat_config(msg.get("payload", {}).get("initiator"))
                    elif msg_type == "PRIVATE_MESSAGE_RECEIVED":
                        payload = msg.get("payload", {})
                        player_name, text = payload.get("from"), payload.get("text")
                        if player_name and text:
                            self.create_chat_tab(player_name)
                            self.log_to_chat(text, tab_name=player_name, sender=player_name, color="#5865F2")
                    elif msg_type == "PING_BROADCAST":
                        payload = msg.get("payload", {})
                        self.map_canvas.draw_ping(payload.get("q"), payload.get("r"), payload.get("color", "yellow"))
                    elif msg_type == "CUSTOM_SPELL_REQUEST":
                        self.prompt_custom_spell_approval(msg.get("player"), msg.get("spell"))
                    elif msg_type == "JOURNAL_APPROVAL_REQUEST":
                        self.prompt_journal_approval(msg.get("player"), msg.get("field_name"), msg.get("content"), msg.get("title"))
                    elif msg_type == "CURRENCY_REQUEST":
                        safe_after(self.master, 10, self.prompt_currency_approval, msg.get("player"), msg.get("coin"), msg.get("amount"), msg.get("reason"))
                    elif msg_type == "ITEM_APPROVAL_REQUEST":
                        safe_after(self.master, 10, self.prompt_item_approval, msg.get("player"), msg.get("item"), msg.get("slot_idx"))
                    elif msg_type == "DICE_ROLL_RESULT":
                        p = msg.get("payload", {})
                        self.trigger_3d_dice_roll(p.get("formula", "1d20"), p.get("result", {}), p.get("player", "Qualcuno"), p.get("reason", ""))
                    elif msg_type == "BLIND_ROLL_RESULT":
                        p = msg.get("payload", {})
                        self.trigger_3d_dice_roll(p.get("formula", "1d20"), p.get("result", {}), p.get("player", "Giocatore"), p.get("reason", "🙈 Tiro Segreto"))
                except Exception as item_exc:
                    print(f"[DM GUI process_queue item error]: {item_exc}")
        except queue.Empty:
            pass
        finally:
            if not getattr(self, "_is_closing", False):
                try:
                    self._process_queue_job = safe_after(self.master, 100, self.process_queue)
                except Exception:
                    pass

    def on_closing(self):
        if messagebox.askokcancel(_t("menu_exit"), _t("confirm_exit_server")):
            self._is_closing = True
            cancel_all_after_timers(self.master)
            self._process_queue_job = None
            self._autosave_job = None
            try:
                unregister_language_listener(self.on_language_changed)
            except Exception:
                pass
            try:
                unregister_unit_listener(self.on_unit_changed)
            except Exception:
                pass
            if hasattr(self, 'audio_manager'):
                try: self.audio_manager.stop("all")
                except Exception: pass
            if hasattr(self, 'voice_client'):
                self.voice_client.stop()
            if getattr(self, "player_display_window", None) is not None:
                try:
                    self.player_display_window.destroy()
                except Exception:
                    pass
                self.player_display_window = None
            try:
                self.sync_local_party_characters_to_manager()
            except Exception:
                pass
            self.server.stop()
            self.master.destroy()

    def share_text_handout(self):
        TextHandoutDialog(self)

    def share_image_handout(self):
        filepath = filedialog.askopenfilename(
            title="Seleziona Immagine da Condividere",
            filetypes=[("Immagini", "*.png;*.jpg;*.jpeg;*.gif;*.bmp")]
        )
        if not filepath:
            return
            
        try:
            # Downscale image to avoid huge payloads
            img = Image.open(filepath)
            img.thumbnail((800, 800))
            
            buffered = BytesIO()
            fmt = img.format if img.format else "PNG"
            img.save(buffered, format=fmt)
            img_b64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
            
            title = simpledialog.askstring("Titolo Handout", "Inserisci il titolo dell'immagine:", parent=self.master)
            if title is None:
                return
            title = title.strip() or "Handout Condiviso"
                
            from common.network_utils import broadcast
            
            broadcast(self.server.game_state, make_handout_broadcast(title, img_b64))
            messagebox.showinfo("Successo", "Immagine condivisa con tutti i giocatori connessi!")
            
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile condividere l'immagine:\n{e}")

    def open_map_editor(self):
        existing = getattr(self, "_map_editor_window", None)
        if isinstance(existing, tk.Toplevel):
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except Exception:
                pass
        self._map_editor_window = MapEditorWindow(self.master)
        return self._map_editor_window

    def create_chat_tab(self, name):
        if name in self.chat_tabs: return
        tab_frame = ttk.Frame(self.notebook)
        text_widget = scrolledtext.ScrolledText(tab_frame, state='disabled', wrap=tk.WORD, bg=SURFACE_COLOR, 
fg=TEXT_COLOR, borderwidth=0, highlightthickness=0, font=FONT_MAIN)
        text_widget.pack(fill=tk.BOTH, expand=True)
        self.notebook.add(tab_frame, text=name)
        self.chat_tabs[name] = text_widget
        
        # Configure tags for Dark Fantasy / Discord-like format
        text_widget.tag_config("timestamp", foreground=TEXT_MUTED, font=("Segoe UI", 8))
        text_widget.tag_config("sender", font=FONT_BOLD, foreground=ACCENT_GOLD)
        text_widget.tag_config("text", foreground=TEXT_COLOR, font=FONT_MAIN)
        
    def _can_handle_dm_shortcut(self, event=None):
        """Evita di attivare scorciatoie DM mentre si digita in campi di testo."""
        try:
            focus_widget = event.widget if event and getattr(event, "widget", None) else self.master.focus_get()
            if focus_widget and focus_widget.winfo_class() in ("Entry", "Text", "TEntry", "Combobox", "TCombobox", "Spinbox", "TSpinbox"):
                return False
        except Exception:
            pass
        return True

    def _on_shortcut_next_turn(self, event=None):
        if self._can_handle_dm_shortcut(event) and self.server.game_state.combat_active:
            self.next_turn_gui()
            return "break"

    def _on_shortcut_prev_turn(self, event=None):
        if self._can_handle_dm_shortcut(event) and self.server.game_state.combat_active:
            self.prev_turn_gui()
            return "break"

    def _is_dm_hex_click_priority(self):
        """Restituisce True quando uno strumento mappa del DM ha precedenza sul drag delle pedine."""
        if getattr(self, "aoe_mode", False) or getattr(self, "terrain_paint_mode", False):
            return True
        for var_name in ("door_mode_var", "room_pin_mode_var", "teleport_mode_var"):
            v = getattr(self, var_name, None)
            if v is not None and v.get():
                return True
        fow_v = getattr(self, "fow_mode_var", None)
        if fow_v is not None:
            mode_str = fow_v.get()
            if mode_str in ("Cancella Nebbia", "Erase Fog", _t("fow_mode_erase"), "Disegna Nebbia", "Draw Fog", _t("fow_mode_draw")):
                return True
        return False

    def on_map_token_selected(self, token_name):
        """Sincronizza la selezione del token cliccato sulla mappa con la player_listbox."""
        if not token_name or not hasattr(self, "player_listbox"):
            return
        for idx in range(self.player_listbox.size()):
            if self.get_player_name_from_listbox(idx) == token_name:
                self.player_listbox.selection_clear(0, tk.END)
                self.player_listbox.selection_set(idx)
                self.player_listbox.activate(idx)
                self.player_listbox.see(idx)
                self.on_player_selected(None)
                break

    def center_on_selected_player(self):
        """Centra la visuale della mappa sull'entità selezionata nella lista."""
        name = self.get_player_name_from_listbox()
        if not name or not getattr(self, "map_canvas", None):
            return
        try:
            self.map_canvas.center_on_token(name)
        except Exception:
            pass

    def on_player_double_clicked(self, event=None):
        """Doppio clic su combattente: centra la mappa e apre la scheda/statblock (Alt+DoppioClic per chat)."""
        name = self.get_player_name_from_listbox()
        if not name:
            return
        self.center_on_selected_player()
        self.view_player_sheet()

    def apply_dm_hp_delta(self, player_name, delta, trigger_gui=True, log_change=True):
        """Applica una variazione HP DM rispettando temp_hp, sincronia full_sheet e avvisi di Concentrazione."""
        player = self.server.game_state.find_player(player_name)
        if not player:
            return None
        conc_warning = None
        zero_hit_msg = None
        with self.server.game_state.lock:
            old_hp = int(getattr(player, "hp", 0) or 0)
            if delta < 0:
                dmg = abs(int(delta))
                temp = int(getattr(player, "temp_hp", 0) or 0)
                absorbed = min(temp, dmg)
                player.temp_hp = temp - absorbed
                rem = dmg - absorbed
                player.hp = max(0, old_hp - rem)
                if rem > 0 and getattr(player, "concentrating_on", None):
                    dc = max(10, rem // 2)
                    conc_warning = f"🔮 [CONCENTRAZIONE] {player.name} mantiene '{player.concentrating_on}'? Richiesto TS Costituzione CD {dc}!"
                if player.hp == 0 and old_hp > 0:
                    conds = list(getattr(player, "conditions", []) or [])
                    if "Incosciente" not in conds:
                        conds.append("Incosciente")
                    player.conditions = conds
                    zero_hit_msg = f"💀 [SISTEMA] {player.name} è sceso a 0 HP ed è ora Incosciente!"
            else:
                player.hp = min(player.max_hp, old_hp + int(delta))
                if old_hp == 0 and player.hp > 0:
                    conds = [c for c in (getattr(player, "conditions", []) or []) if c != "Incosciente"]
                    player.conditions = conds
            if isinstance(getattr(player, "full_sheet", None), dict):
                player.full_sheet["hp_current"] = player.hp
                player.full_sheet["temp_hp"] = getattr(player, "temp_hp", 0)
                player.full_sheet["conditions"] = list(getattr(player, "conditions", []) or [])
        from common.protocol import make_player_stats_update
        broadcast(self.server.game_state, make_player_stats_update(
            player.name, player.hp, player.max_hp, player.initiative,
            getattr(player, "conditions", []), getattr(player, "temp_hp", 0)
        ))
        if log_change:
            self.log_to_chat(f"[SISTEMA] HP di {player.name} aggiornati a {player.hp}/{player.max_hp} ({delta:+d})")
        if conc_warning:
            self.log_to_chat(conc_warning)
        if zero_hit_msg:
            self.log_to_chat(zero_hit_msg)
        if trigger_gui:
            self.server.game_state._trigger_gui_update()
        return player

    def _apply_quick_bar_hp(self, sign):
        """Applica rapidamente danno o cura dalla barra inline usando il valore in quick_hp_var."""
        try:
            amount = abs(int(self.quick_hp_var.get().strip()))
        except Exception:
            self.show_toast("Inserisci un numero intero valido nella casella ΔHP.", title="⚠️ Valore non valido", toast_type="warning")
            return
        if amount <= 0:
            return
        names = self.get_selected_player_names()
        if not names:
            p_name = self.get_player_name_from_listbox()
            if p_name:
                names = [p_name]
        if not names:
            self.show_toast("Seleziona prima un combattente dalla lista o dalla mappa.", title="⚠️ Nessuna Selezione", toast_type="warning")
            return
        delta = sign * amount
        updated = []
        for idx, p_name in enumerate(names):
            p = self.apply_dm_hp_delta(p_name, delta, trigger_gui=(idx == len(names) - 1), log_change=(len(names) == 1))
            if p:
                updated.append(f"{p.name}: {p.hp}/{p.max_hp}")
        if len(names) > 1 and updated:
            self.log_to_chat(f"🩹 [SISTEMA] HP rapidi ({delta:+d}) applicati a: {', '.join(updated)}")

    def open_private_chat_from_list(self, event):
        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        player = self.server.game_state.find_player(player_name)
        if player is not None and getattr(player, "conn", None) is None:
            return self.view_player_sheet()
        self.create_chat_tab(player_name)
        for i, tab in enumerate(self.notebook.tabs()):
            if self.notebook.tab(i, "text") == player_name: self.notebook.select(i); break
        self.chat_entry.focus_set()

    def open_private_chat_from_context(self):
        self.open_private_chat_from_list(None)

    def show_player_context_menu(self, event):
        try:
            index = self.player_listbox.nearest(event.y)
            display_text = self.player_listbox.get(index)
            if display_text.startswith("---"): return
            self.player_listbox.selection_clear(0, tk.END)
            self.player_listbox.selection_set(index)
            self.player_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.player_menu.grab_release()

    def _sync_player_display_window(self):
        """Aggiorna la finestra separata Mappa Giocatori (Secondo Schermo) dal punto di vista sicuro dei giocatori."""
        win = getattr(self, "player_display_window", None)
        canvas = getattr(self, "player_display_canvas", None)
        if not win or not canvas:
            return
        try:
            if not win.winfo_exists():
                self.player_display_window = None
                self.player_display_canvas = None
                return
        except Exception:
            self.player_display_window = None
            self.player_display_canvas = None
            return

        gs = self.server.game_state
        state_safe = gs.get_state_dict(is_dm=False)
        players_list = state_safe.get("players", [])
        if isinstance(players_list, list):
            players_dict = {p.get("name"): p for p in players_list if isinstance(p, dict) and p.get("name")}
        elif isinstance(players_list, dict):
            players_dict = players_list
        else:
            players_dict = {}

        canvas.is_dm = False
        combat_active = bool(state_safe.get("combat_active", False))
        combat_order = []
        if combat_active:
            in_c = [
                p for p in players_dict.values()
                if isinstance(p, dict) and p.get("name") and p.get("in_combat", True)
            ]
            in_c.sort(key=lambda x: float(x.get("initiative", 0) or 0), reverse=True)
            combat_order = [p["name"] for p in in_c]
        auto_dn = bool((state_safe.get("automation_settings") or {}).get("auto_day_night_cycle", True))
        canvas.update_data(
            state_safe.get("map"),
            players_dict,
            player_name="",
            turn_player_name=state_safe.get("turn_player_name", ""),
            aoes_data=state_safe.get("active_aoes", []),
            time_hour=state_safe.get("time_hour", 12),
            weather=state_safe.get("weather", "Sereno"),
            combat_active=combat_active,
            combat_order=combat_order,
            round_number=state_safe.get("round_number", 1),
            time_minute=state_safe.get("time_minute", 0),
            auto_day_night=auto_dn,
        )

    def open_player_display_window(self):
        """Apre o porta in primo piano la finestra Mappa Giocatori di sola lettura per secondo schermo / TV da tavolo."""
        existing = getattr(self, "player_display_window", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    self._sync_player_display_window()
                    return existing
            except Exception:
                pass

        from components.ui_components import HexMapCanvas

        win = tk.Toplevel(self.master)
        win.title("🗺️ Schermo Giocatori • Tavolo dal Vivo (Vista Sicura)")
        win.geometry("1024x720")
        apply_modern_window_style(win)

        toolbar = tk.Frame(win, bg=SURFACE_COLOR, padx=8, pady=4)
        toolbar.pack(fill=tk.X)
        tk.Label(
            toolbar,
            text="🖥️ Vista Giocatori (Livello GM, PNG Nascosti e Bozze FoW esclusi)",
            font=FONT_SMALL,
            bg=SURFACE_COLOR,
            fg=ACCENT_GOLD,
        ).pack(side=tk.LEFT)

        def _toggle_fs(_ev=None):
            try:
                cur = bool(win.attributes("-fullscreen"))
                win.attributes("-fullscreen", not cur)
            except Exception:
                pass

        ttk.Button(toolbar, text="⛶ Schermo Intero (F11)", command=_toggle_fs).pack(side=tk.RIGHT, padx=2)
        ttk.Button(toolbar, text="🔄 Sincronizza", command=self._sync_player_display_window).pack(side=tk.RIGHT, padx=2)

        canvas = HexMapCanvas(win, bg=BG_COLOR)
        canvas.is_dm = False
        canvas.can_move_token_callback = lambda *a, **kw: False
        canvas.on_token_drop_callback = None
        canvas.on_hex_click_callback = None
        canvas.pack(fill=tk.BOTH, expand=True)

        self.player_display_window = win
        self.player_display_canvas = canvas

        def _close_display():
            self.player_display_window = None
            self.player_display_canvas = None
            try:
                win.destroy()
            except Exception:
                pass

        win.bind("<F11>", _toggle_fs)
        win._on_escape_close = _close_display
        win.protocol("WM_DELETE_WINDOW", _close_display)
        self._sync_player_display_window()
        return win

    def _on_dm_sheet_changed(self, player_name, log_msg=None):
        """Propaga le modifiche dal vivo dalla scheda DM a client, tracker e persistenza PG locale."""
        if log_msg:
            self.log_to_chat(log_msg)
        if hasattr(self, "sync_local_party_characters_to_manager"):
            try:
                self.sync_local_party_characters_to_manager(target_name=player_name)
            except Exception:
                pass
        from common.protocol import make_game_state
        from server.network import broadcast
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict(is_dm=False)))
        self.server.game_state._trigger_gui_update()

    def roll_selected_death_save(self):
        """Tira un Death Save (5e RAW) per il PG selezionato nel menu/lista giocatori."""
        import random

        name = self.get_selected_player_name() if hasattr(self, "get_selected_player_name") else None
        if not name:
            messagebox.showwarning("Selezione", "Seleziona prima un personaggio dalla mappa o dalla lista.", parent=self.master)
            return None
        gs = self.server.game_state
        target = next((p for p in gs.players if p.name == name), None)
        if not target:
            return None

        roll = random.randint(1, 20)
        ds = getattr(target, "death_saves", None)
        if not isinstance(ds, dict):
            ds = {"successes": 0, "failures": 0}
            target.death_saves = ds
        conds = list(getattr(target, "conditions", []) or [])

        if roll == 20:
            target.hp = max(1, int(getattr(target, "hp", 0) or 0))
            ds["successes"] = 0
            ds["failures"] = 0
            conds = [c for c in conds if c not in ("Incosciente", "Unconscious", "Stabilizzato", "Stabilized", "Privo di Sensi")]
            outcome = f"🌟 NAT 20! {target.name} torna cosciente con 1 PF!"
        elif roll == 1:
            ds["failures"] = min(3, int(ds.get("failures", 0) or 0) + 2)
            outcome = f"💥 NAT 1! {target.name} subisce 2 Fallimenti Morte ({ds['failures']}/3)!"
        elif roll >= 10:
            ds["successes"] = min(3, int(ds.get("successes", 0) or 0) + 1)
            outcome = f"✅ Death Save ({roll}): {target.name} ottiene 1 Successo ({ds['successes']}/3)."
        else:
            ds["failures"] = min(3, int(ds.get("failures", 0) or 0) + 1)
            outcome = f"❌ Death Save ({roll}): {target.name} subisce 1 Fallimento ({ds['failures']}/3)."

        if ds.get("successes", 0) >= 3 and int(getattr(target, "hp", 0) or 0) <= 0:
            if "Stabilizzato" not in conds:
                conds.append("Stabilizzato")
            outcome += " [Stabilizzato]"
        if ds.get("failures", 0) >= 3 and int(getattr(target, "hp", 0) or 0) <= 0:
            conds = [c for c in conds if c not in ("Incosciente", "Unconscious", "Stabilizzato", "Stabilized", "Privo di Sensi")]
            if "Morto" not in conds:
                conds.append("Morto")
            outcome += " [MORTO 💀]"

        target.conditions = conds
        if isinstance(getattr(target, "full_sheet", None), dict):
            target.full_sheet["hp_current"] = target.hp
            target.full_sheet["death_saves"] = dict(ds)
            target.full_sheet["conditions"] = list(conds)

        self._on_dm_sheet_changed(target.name, f"💀 {outcome}")
        return outcome

    def view_player_sheet(self):
        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        player = self.server.game_state.find_player(player_name)
        
        if not player or not player.full_sheet:
            messagebox.showinfo("Nessuna Scheda", f"Nessuna scheda disponibile per {player_name}.")
            return
            
        DMPlayerSheetViewer(
            self.master,
            player_name,
            player.full_sheet,
            game_state=self.server.game_state,
            on_change_callback=lambda msg=None: self._on_dm_sheet_changed(player_name, msg),
        )

    def open_campaign_starter_kit_dialog(self):
        CampaignStarterKitDialog(self)

    def open_automation_settings_dialog(self):
        return dm_open_automation_settings_dialog(self)

    def open_optional_rules_tools_dialog(self, initial_tab: int = 0):
        from server.dm_optional_tools import open_optional_rules_tools_dialog
        return open_optional_rules_tools_dialog(self, initial_tab=initial_tab)

    def open_dungeon_settlement_generator_dialog(self):
        return self.open_optional_rules_tools_dialog(initial_tab=3)

    def update_pending_actions_ui(self):
        return dm_update_pending_actions_ui(self)

    def apply_pending_damage_gui(self, pending_id, action):
        return dm_apply_pending_damage_gui(self, pending_id, action)

    def apply_pending_damage_custom_gui(self, pending_id, default_amount):
        return dm_apply_pending_damage_custom_gui(self, pending_id, default_amount)

    def resolve_pending_door_gui(self, pending_id, outcome):
        return dm_resolve_pending_door_gui(self, pending_id, outcome)

    def resolve_pending_legendary_resistance_gui(self, pending_id, decision):
        return dm_resolve_pending_legendary_resistance_gui(self, pending_id, decision)

    def batch_resolve_pending_actions(self, decision="approve", category="all"):
        return dm_batch_resolve_pending_actions(self, decision=decision, category=category)

    def open_assign_item_dialog(self, prefill_item=None):
        return dm_open_assign_item_dialog(self, prefill_item=prefill_item)

    def open_modify_hp_dialog(self):
        return dm_open_modify_hp_dialog(self)

    def open_conditions_dialog(self):
        return dm_open_conditions_dialog(self)

    def open_aura_dialog(self):
        return dm_open_aura_dialog(self)

    def get_selected_player_name(self):
        sel = self.player_listbox.curselection()
        if not sel:
            canvas_sel = getattr(self.map_canvas, "selected_tokens", set())
            if canvas_sel:
                return next(iter(canvas_sel))
            return None
        return self.get_player_name_from_listbox(sel[0])

    def get_selected_player_names(self):
        sel = self.player_listbox.curselection()
        names = []
        for idx in sel:
            name = self.get_player_name_from_listbox(idx)
            if name and name not in names:
                names.append(name)
        canvas_sel = getattr(self.map_canvas, "selected_tokens", set())
        for cn in canvas_sel:
            if cn not in names:
                names.append(cn)
        return names

    def roll_group_initiative(self):
        names = self.get_selected_player_names()
        if not names:
            self.show_toast("Seleziona almeno un token.", title="Iniziativa Gruppo", toast_type="warning")
            return
        import random
        from common.protocol import make_player_stats_update
        from common.network_utils import broadcast
        rolled = []
        for name in names:
            p = self.server.game_state.find_player(name)
            if p:
                if getattr(p, "initiative_bonus", None) is None:
                    sheet = getattr(p, "full_sheet", {}) or {}
                    attrs = sheet.get("attributes", {})
                    if "DES" in attrs or "DEX" in attrs:
                        des = attrs.get("DES", attrs.get("DEX", 10))
                        p.initiative_bonus = (int(des) - 10) // 2
                    else:
                        p.initiative_bonus = p.initiative
                init_bonus = p.get_initiative_bonus()
                roll = random.randint(1, 20)
                p.initiative = roll + init_bonus
                rolled.append(f"{p.name}: {p.initiative}")
                broadcast(self.server.game_state, make_player_stats_update(p.name, p.hp, p.max_hp, p.initiative, getattr(p, "conditions", []), getattr(p, "temp_hp", 0)))
        self.server.game_state._trigger_gui_update()
        summary = ", ".join(rolled)
        self.log_to_chat(f"⚡ [INIZIATIVA GRUPPO] {summary}")
        self.show_toast(f"Iniziativa tirata per {len(names)} creature!", title="Iniziativa Gruppo", toast_type="success")

    def delete_selected_group(self):
        names = self.get_selected_player_names()
        if not names:
            self.show_toast("Nessun token selezionato.", title="Elimina Gruppo", toast_type="warning")
            return
        if not messagebox.askyesno("Elimina Gruppo", f"Vuoi davvero eliminare le {len(names)} pedine selezionate dalla mappa?", parent=self.master):
            return
        from common.protocol import make_player_left
        from common.network_utils import broadcast
        for name in list(names):
            p = self.server.game_state.find_player(name)
            if p:
                self.server.game_state.remove_player(p)
                broadcast(self.server.game_state, make_player_left(p.name))
        if hasattr(self.map_canvas, "selected_tokens"):
            self.map_canvas.selected_tokens.clear()
        self.server.game_state._trigger_gui_update()
        self.show_toast(f"Rimosse {len(names)} pedine dalla mappa.", title="Elimina Gruppo", toast_type="info")

    def target_selected_player(self):
        target_name = self.get_selected_player_name()
        if target_name:
            self.map_canvas.set_target(target_name)

    def grapple_selected_player(self):
        target_name = self.get_selected_player_name()
        if not target_name: return
        attacker = self.server.game_state.get_current_turn_player()
        if not attacker:
            players = [p for p in self.server.game_state.players if p.name != target_name]
            attacker = players[0] if players else None
        if not attacker:
            self.show_toast("Nessun attaccante disponibile per la lotta!", title="🤼 Lotta", toast_type="warning")
            return
        from server.rules.combat import handle_grapple_request
        handle_grapple_request({"target_name": target_name}, attacker, self.server.game_state)

    def shove_selected_player(self, option="prone"):
        target_name = self.get_selected_player_name()
        if not target_name: return
        attacker = self.server.game_state.get_current_turn_player()
        if not attacker:
            players = [p for p in self.server.game_state.players if p.name != target_name]
            attacker = players[0] if players else None
        if not attacker:
            self.show_toast("Nessun attaccante disponibile per la spinta!", title="💨 Spinta", toast_type="warning")
            return
        from server.rules.combat import handle_shove_request
        handle_shove_request({"target_name": target_name, "option": option}, attacker, self.server.game_state)

    def open_elevation_dialog(self):
        target_name = self.get_selected_player_name()
        if not target_name:
            self.show_toast("Seleziona prima un token o entità dalla lista o dalla mappa.", title="Quota 3D", toast_type="warning")
            return
        player = self.server.game_state.find_player(target_name)
        if not player:
            return

        current_elev = getattr(player, "elevation", 0)

        dialog = tk.Toplevel(self.master)
        dialog.title(f"📐 Quota 3D & Altitudine: {target_name}")
        dialog.geometry("380x310")
        dialog.configure(bg=SURFACE_COLOR)
        dialog.transient(self.master)
        dialog.grab_set()

        lbl_title = tk.Label(dialog, text=f"📐 Quota Tattica 3D: {target_name}", font=FONT_HEADER, bg=SURFACE_COLOR, fg=TEXT_COLOR)
        lbl_title.pack(pady=(12, 4))

        lbl_cur = tk.Label(dialog, text=f"Altitudine Attuale: {current_elev} ft ({round(current_elev*0.3048, 1)} m)", font=FONT_MAIN, bg=SURFACE_COLOR, fg=TEXT_MUTED)
        lbl_cur.pack(pady=(0, 10))

        frame_input = tk.Frame(dialog, bg=SURFACE_COLOR)
        frame_input.pack(pady=5)

        tk.Label(frame_input, text="Nuova Quota (ft):", font=FONT_BOLD, bg=SURFACE_COLOR, fg=TEXT_COLOR).pack(side=tk.LEFT, padx=5)
        ent_elev = tk.Entry(frame_input, font=FONT_MAIN, width=8, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, insertbackground=TEXT_COLOR)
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
                from server.rules.character import handle_set_elevation_request
                dummy_player = type("Dummy", (), {"name": "DM", "role": "DM", "conn": None})()
                handle_set_elevation_request({"elevation": new_v, "target_name": target_name, "is_fall": is_f}, dummy_player, self.server.game_state)
                dialog.destroy()
            except ValueError:
                pass

        btn_row = tk.Frame(dialog, bg=SURFACE_COLOR)
        btn_row.pack(side=tk.BOTTOM, pady=12)
        tk.Button(btn_row, text="✔ Applica Quota", font=FONT_BOLD, bg=ACCENT_GOLD, fg=TEXT_DARK, padx=10, command=confirm).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_row, text="Annulla", font=FONT_MAIN, bg=SURFACE_COLOR_ALT, fg=TEXT_COLOR, padx=8, command=dialog.destroy).pack(side=tk.LEFT, padx=5)

    def open_light_source_dialog(self):
        return dm_open_light_source_dialog(self)

    def open_boss_config_dialog(self):
        return dm_open_boss_config_dialog(self)

    def open_spend_legendary_action_dialog(self):
        return dm_open_spend_legendary_action_dialog(self)

    def open_set_token_image_dialog(self):
        target_name = self.get_selected_player_name()
        if not target_name:
            messagebox.showinfo("Seleziona Token", "Seleziona prima un token o entità dalla lista o dalla mappa.", parent=self.master)
            return
        player = self.server.game_state.find_player(target_name)
        if not player:
            return

        from common.image_utils import open_avatar_file_dialog
        b64, path = open_avatar_file_dialog(parent=self.master)
        if b64:
            player.avatar_b64 = b64
            if isinstance(getattr(player, "full_sheet", None), dict):
                player.full_sheet["avatar_b64"] = b64
                player.full_sheet["avatar_path"] = path
            self.server.game_state._trigger_gui_update()
            from common.protocol import make_game_state
            from common.network_utils import broadcast
            broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
            self.show_toast(f"Token di '{target_name}' aggiornato sulla mappa!", title="Token Mappa", toast_type="success")

    def open_place_trap_dialog(self, clicked_hex):
        return dm_open_place_trap_dialog(self, clicked_hex)

    def remove_trap_at(self, clicked_hex):
        return dm_remove_trap_at(self, clicked_hex)

    def reset_trap_at(self, clicked_hex):
        return dm_reset_trap_at(self, clicked_hex)


    def split_loot_dialog(self):
        amount = simpledialog.askinteger("Dividi Denaro", "Quante Monete d'Oro (MO) vuoi distribuire?", parent=self.master, minvalue=1)
        if amount:
            if hasattr(self.server, "send_loot_split"):
                self.server.send_loot_split(amount)
            else:
                messagebox.showerror("Errore", "Funzione non supportata dal server attuale.")

    def open_action_dialog(self):
        target_name = self.get_player_name_from_listbox()
        if not target_name: return
        target_player = self.server.game_state.find_player(target_name)
        if not target_player: return

        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        apply_modern_window_style(win)
        win.title(f"Azione su {target_name}")
        win.minsize(300, 300)

        ttk.Label(win, text="Tipo di Azione:").pack(pady=(10, 0))
        action_var = tk.StringVar(value="damage")
        frame_radio = ttk.Frame(win)
        frame_radio.pack(pady=5)
        ttk.Radiobutton(frame_radio, text="Danno", variable=action_var, value="damage").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(frame_radio, text="Cura", variable=action_var, value="heal").pack(side=tk.LEFT, padx=10)

        ttk.Label(win, text="Formula (es. 1d8+3 oppure 5):").pack(pady=(10, 0))
        formula_entry = ttk.Entry(win)
        formula_entry.pack(pady=5, padx=20, fill=tk.X)

        ttk.Label(win, text="Motivo (Opzionale):").pack(pady=(10, 0))
        reason_entry = ttk.Entry(win)
        reason_entry.pack(pady=5, padx=20, fill=tk.X)

        def submit():
            action_type = action_var.get()
            formula = formula_entry.get().strip()
            reason = reason_entry.get().strip()
            
            if not formula:
                messagebox.showerror("Errore", "Inserisci una formula valida.")
                return
                
            from common.dice import roll_dice
            try:
                result = roll_dice(formula)
                total = result['total']
                
                from server.rules.combat import apply_damage, _apply_hp_change
                dmg_note_str = ""
                with self.server.game_state.lock:
                    if action_type == "damage":
                        final_dmg, note_mult, temp_abs, _ = apply_damage(target_player, total, "Normale", self.server.game_state)
                        action_text = "infliggendo danni"
                        if final_dmg != total or temp_abs > 0 or note_mult:
                            dmg_note_str = f" -> {final_dmg} effettivi ({temp_abs} su Temp HP){note_mult}"
                    elif action_type == "heal":
                        _apply_hp_change(target_player, getattr(target_player, "hp", 0) + total, self.server.game_state)
                        action_text = "curando"

                log_msg = f"DM usa '{reason}' su {target_name} {action_text}: {total} (Tiro: {formula} = {result['rolls']}+{result['modifier']}){dmg_note_str}"
                self.log_to_chat(f"[COMBAT] {log_msg}")
                broadcast(self.server.game_state, make_chat_broadcast("Sistema", log_msg))

                self.server.game_state._trigger_gui_update()
                broadcast(self.server.game_state, make_player_stats_update(target_player.name, target_player.hp, target_player.max_hp, target_player.initiative, getattr(target_player, "conditions", []), getattr(target_player, "temp_hp", 0)))
                win.destroy()
            except ValueError as e:
                messagebox.showerror("Errore Dadi", str(e))

        ttk.Button(win, text="Esegui Azione", command=submit, style="Primary.TButton").pack(pady=20)

    def send_dm_chat(self):
        text = self.chat_entry.get().strip()
        if not text: return
        try: active_tab_name = self.notebook.tab(self.notebook.select(), "text")
        except tk.TclError: return
        
        if active_tab_name == "Sistema":
            broadcast(self.server.game_state, make_chat_broadcast("DM", text))
            self.log_to_chat(text, tab_name="Sistema", sender="DM", color="#EB459E")
        else:
            target_player = self.server.game_state.find_player(active_tab_name)
            if target_player:
                if target_player.conn:
                    send_message(target_player.conn, make_chat_broadcast("DM", text, is_whisper=True))
                    self.log_to_chat(text, tab_name=active_tab_name, sender="DM", color="#EB459E")
                else:
                    messagebox.showerror("Errore", f"L'entità '{active_tab_name}' è offline o è un NPC.")
            else: messagebox.showerror("Errore", f"Entità '{active_tab_name}' non trovata.")
        self.chat_entry.delete(0, tk.END)

    def log_to_chat(self, message, tab_name="Sistema", sender="DM", color="white"):
        text_widget = self.chat_tabs.get(tab_name)
        if not text_widget: return
        text_widget.config(state="normal")
        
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
            
        text_widget.config(state="disabled")
        text_widget.see(tk.END)

    def add_npc(self):
        CustomNPCDialog(self)

    def toggle_hide_reveal(self):
        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        with self.server.game_state.lock:
            player = self.server.game_state.find_player(player_name)
            if not player: return
            player.is_hidden = not getattr(player, "is_hidden", False)
            is_hid = player.is_hidden
        self.server.game_state._trigger_gui_update()
        broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
        self.log_to_chat(f"[SISTEMA] {player_name} è ora {'nascosto' if is_hid else 'visibile'}.")

    def on_player_selected(self, event=None):
        actions_host = getattr(self, "npc_actions_inner", None) or getattr(self, "npc_actions_frame", None)
        if actions_host is None:
            return
        for widget in actions_host.winfo_children():
            widget.destroy()
        if getattr(self, "npc_actions_canvas", None) is not None and actions_host is getattr(self, "npc_actions_inner", None):
            try:
                self.npc_actions_canvas.yview_moveto(0)
            except Exception:
                pass

        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        with self.server.game_state.lock:
            player = self.server.game_state.find_player(player_name)
            if not player or not getattr(player, "full_sheet", None): return

            from common.srd_offline import normalize_npc_actions
            actions = normalize_npc_actions(player.full_sheet.get("actions", []))
            if not actions:
                srd_rec = get_monster_offline(player_name)
                if srd_rec and srd_rec.get("actions"):
                    actions = normalize_npc_actions(srd_rec.get("actions", []))
                    player.full_sheet["actions"] = actions
                    if "features" not in player.full_sheet and srd_rec.get("special_abilities"):
                        player.full_sheet["features"] = srd_rec.get("special_abilities")

            from server.dm_monster_engine import sync_monster_spellcasting_to_sheet
            if "innate_spells" not in player.full_sheet and "spell_slots" not in player.full_sheet:
                sync_monster_spellcasting_to_sheet(player)

            innate_sp = dict(player.full_sheet.get("innate_spells") or {})
            slot_sp = dict(player.full_sheet.get("spell_slots") or {})
            lair_acts = list(player.full_sheet.get("lair_actions") or [])
            mythic_acts = list(player.full_sheet.get("mythic_actions") or [])
            has_lair = getattr(player, "has_lair_actions", False)

        has_renderable_slots = isinstance(slot_sp, dict) and any(
            isinstance(v, dict) and (v.get("spells") or int(v.get("max", 0) or 0) > 0)
            for v in slot_sp.values()
        )
        if not actions and not innate_sp and not has_renderable_slots and not has_lair and not mythic_acts:
            ttk.Label(actions_host, text="Nessuna azione SRD registrata", font=FONT_SMALL).pack(pady=2)
            return

        for act in actions:
            act_name = act.get("name", "Azione") if isinstance(act, dict) else str(act).split(".")[0].strip()
            lbl_btn = f"⚔️ {act_name} (1-Click)" if "multiatt" in act_name.lower() else act_name
            btn = ttk.Button(actions_host, text=lbl_btn,
                             command=lambda a=act, n=player_name: self.roll_npc_action(n, a))
            btn.pack(fill=tk.X, pady=1)
            tip_text = format_monster_action_tooltip(act, player_name)
            ToolTip(btn, tip_text)

        from server.dm_monster_engine import entity_has_keyword as _ehk_b
        if "beholder" in player_name.lower() or _ehk_b(player, "raggi oculari", "eye rays", "cono antimagia", "antimagic cone"):
            ttk.Button(
                actions_host,
                text="👁️ Beholder: Tira 3 Raggi Oculari",
                command=lambda n=player_name: self.roll_beholder_rays_gui(n),
            ).pack(fill=tk.X, pady=1)
            ttk.Button(
                actions_host,
                text="🚫 Beholder: Toggle Cono Antimagia",
                command=lambda n=player_name: self.toggle_beholder_cone_gui(n),
            ).pack(fill=tk.X, pady=1)

        if isinstance(innate_sp, dict) and innate_sp:
            ttk.Label(actions_host, text="✨ Incantesimi Innati:", font=FONT_SMALL).pack(anchor="w", pady=(4, 1))
            for sp_name, sp_val in innate_sp.items():
                if isinstance(sp_val, dict):
                    mx_i = int(sp_val.get("max", 0) or 0)
                    cur_i = sp_val.get("current", sp_val.get("cur", mx_i))
                    freq = "A Volontà" if mx_i <= 0 else f"{cur_i}/{mx_i}"
                else:
                    freq = str(sp_val)
                btn_sp = ttk.Button(actions_host, text=f"✨ {sp_name} ({freq})",
                                    command=lambda s=sp_name, n=player_name: self.cast_monster_spell_gui(n, s, None))
                btn_sp.pack(fill=tk.X, pady=1)

        if has_renderable_slots:
            is_pc_entity = bool(getattr(player, "conn", None) or getattr(player, "is_party_member", False))
            slot_hdr = "📜 Slot Incantesimi:" if is_pc_entity else "📜 Slot Incantesimi Mostro:"
            ttk.Label(actions_host, text=slot_hdr, font=FONT_SMALL).pack(anchor="w", pady=(4, 1))
            for lvl_k, s_info in sorted(slot_sp.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 99):
                if not isinstance(s_info, dict):
                    continue
                cur_sl = int(s_info.get("current", s_info.get("cur", 0)) or 0)
                max_sl = int(s_info.get("max", 0) or 0)
                spells_in_lvl = s_info.get("spells") or []
                if spells_in_lvl:
                    for sp_name in spells_in_lvl[:6]:
                        btn_sl = ttk.Button(actions_host, text=f"Lv{lvl_k} ({cur_sl}/{max_sl}): {sp_name}",
                                            command=lambda s=sp_name, lv=int(lvl_k) if str(lvl_k).isdigit() else 1, n=player_name: self.cast_monster_spell_gui(n, s, lv))
                        btn_sl.pack(fill=tk.X, pady=1)
                elif max_sl > 0:
                    def _spend_pc_slot(lk=lvl_k, n=player_name):
                        with self.server.game_state.lock:
                            ent = self.server.game_state.find_player(n)
                            if not ent or not isinstance(getattr(ent, "full_sheet", None), dict):
                                return
                            sl = (ent.full_sheet.get("spell_slots") or {}).get(lk)
                            if not isinstance(sl, dict):
                                return
                            c = int(sl.get("current", sl.get("cur", 0)) or 0)
                            m = int(sl.get("max", 0) or 0)
                            if c <= 0:
                                return
                            sl["current"] = c - 1
                        self._on_dm_sheet_changed(n, f"✨ [Tavolo] {n} consuma uno Slot Incantesimo Lv.{lk} ({c - 1}/{m}).")
                        self.on_player_selected(None)

                    ttk.Button(
                        actions_host,
                        text=f"✨ Consuma Slot Lv.{lvl_k} ({cur_sl}/{max_sl})",
                        command=_spend_pc_slot,
                    ).pack(fill=tk.X, pady=1)

        if getattr(player, "has_lair_actions", False) or lair_acts:
            ttk.Label(actions_host, text="🏰 Azioni di Tana:", font=FONT_SMALL).pack(anchor="w", pady=(4, 1))
            if lair_acts:
                for la in lair_acts:
                    la_name = la.get("name", "Azione di Tana") if isinstance(la, dict) else str(la).split(".")[0].strip()
                    btn_la = ttk.Button(actions_host, text=f"🏰 {la_name}",
                                        command=lambda l_n=la_name, n=player_name: self.execute_lair_action_gui(n, l_n))
                    btn_la.pack(fill=tk.X, pady=1)
            else:
                ttk.Button(actions_host, text="🏰 Attiva Azione di Tana (Init 20)",
                           command=lambda n=player_name: self.execute_lair_action_gui(n, "Impulso della Tana")).pack(fill=tk.X, pady=1)

        if getattr(player, "mythic_phase_active", False) and mythic_acts:
            ttk.Label(actions_host, text="🔱 Azioni Mitiche (Sbloccate):", font=FONT_SMALL).pack(anchor="w", pady=(4, 1))
            for ma in mythic_acts:
                ma_name = ma.get("name", "Azione Mitica") if isinstance(ma, dict) else str(ma).split(".")[0].strip()
                btn_ma = ttk.Button(actions_host, text=f"🔱 {ma_name}",
                                    command=lambda a=ma, n=player_name: self.roll_npc_action(n, a))
                btn_ma.pack(fill=tk.X, pady=1)
            
    def roll_npc_action(self, npc_name, action_dict):
        from common.dice import roll_dice
        from server.dm_monster_engine import mark_monster_ability_used, execute_monster_multiattack
        import re
        if isinstance(action_dict, str):
            act_name = action_dict.split(".")[0].strip()
            desc = action_dict
            atk_bonus = None
            dmg_dice = None
        else:
            act_name = action_dict.get("name", "Azione")
            desc = action_dict.get("desc", "")
            atk_bonus = action_dict.get("attack_bonus")
            dmg_dice = action_dict.get("damage_dice")

        monster_obj = self.server.game_state.find_player(npc_name) if hasattr(self, "server") else None
        if monster_obj and "multiatt" in str(act_name).lower():
            res = execute_monster_multiattack(monster_obj, game_state=self.server.game_state)
            if res.get("ok"):
                self.log_to_chat(f"[COMBAT] {res['summary']}")
                return
        already_exp, rech_note = mark_monster_ability_used(monster_obj, action_dict) if monster_obj else (False, "")
        if already_exp:
            from common.messagebox import messagebox
            if not messagebox.askyesno("Abilità Scarica", f"{rech_note}\nVuoi usarla ugualmente (forzatura DM)?", parent=self.master):
                return

        msg = f"{npc_name} usa {act_name}!"
        if rech_note:
            msg += f"\n{rech_note}"
        
        if atk_bonus is None:
            m_atk = re.search(r'([+-]\d+)\s+to\s+hit', desc, re.I)
            if m_atk:
                try:
                    atk_bonus = int(m_atk.group(1))
                except (ValueError, TypeError):
                    pass

        if not dmg_dice:
            m_dmg = re.search(r'\(([0-9]+d[0-9]+(?:\s*[+-]\s*[0-9]+)?)\)', desc)
            if m_dmg:
                dmg_dice = m_dmg.group(1).replace(" ", "")

        tgt_name = getattr(getattr(self, "map_canvas", None), "current_target_name", None)
        if atk_bonus is not None and monster_obj is not None and tgt_name and tgt_name != npc_name:
            tgt_obj = self.server.game_state.find_player(tgt_name) if hasattr(self, "server") else None
            if tgt_obj is not None:
                from server.rules.combat import handle_attack_request
                dmg_type = (action_dict.get("damage_type") if isinstance(action_dict, dict) else None) or "Tagliente"
                handle_attack_request(
                    {
                        "target_name": tgt_name,
                        "weapon_name": act_name,
                        "hit_bonus": int(atk_bonus),
                        "damage_formula": dmg_dice or "1d4",
                        "damage_type": dmg_type,
                    },
                    monster_obj,
                    self.server.game_state,
                )
                self.update_player_list()
                self.redraw_map_and_players()
                return

        if atk_bonus is not None:
            mod_str = f"+{atk_bonus}" if int(atk_bonus) >= 0 else str(atk_bonus)
            try:
                res = roll_dice(f"1d20{mod_str}")
                msg += f"\nTiro per Colpire: {res['total']} (Dado: {res['rolls'][0]})"
            except Exception:
                pass

        if dmg_dice:
            try:
                res = roll_dice(dmg_dice)
                msg += f"\nDanni: {res['total']} (Dadi: {res['rolls']})"
            except Exception:
                pass
            
        self.log_to_chat(f"[COMBAT] {msg}")
        from common.protocol import make_chat_broadcast
        broadcast(self.server.game_state, make_chat_broadcast("DM", msg))

    def cast_monster_spell_gui(self, monster_name, spell_name, slot_level=None):
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs:
            return
        monster = gs.find_player(monster_name)
        if not monster:
            return
        from server.dm_monster_engine import cast_monster_spell
        ok, msg = cast_monster_spell(monster, spell_name, gs, slot_level=slot_level)
        if not ok:
            messagebox.showwarning("Incantesimo Mostro", msg, parent=self.master)
        else:
            self.on_player_selected()

    def execute_lair_action_gui(self, boss_name, action_name):
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs:
            return
        boss = gs.find_player(boss_name)
        if not boss:
            return
        from server.dm_monster_engine import execute_lair_action
        ok, msg = execute_lair_action(boss, action_name, gs)
        if not ok:
            messagebox.showwarning("Azione di Tana", msg, parent=self.master)

    def roll_beholder_rays_gui(self, beholder_name):
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs:
            return
        b = gs.find_player(beholder_name)
        if not b:
            return
        from server.dm_monster_engine import roll_beholder_eye_rays
        res = roll_beholder_eye_rays(b, game_state=gs, count=3)
        self.log_to_chat(f"[MONSTER] {res['summary']}")

    def toggle_beholder_cone_gui(self, beholder_name):
        gs = getattr(getattr(self, "server", None), "game_state", None)
        if not gs:
            return
        b = gs.find_player(beholder_name)
        if not b:
            return
        from server.dm_monster_engine import toggle_antimagic_cone
        cones = getattr(gs, "antimagic_cones", {}) or {}
        is_on = beholder_name in cones
        now_on = toggle_antimagic_cone(b, gs, active=(not is_on), direction_deg=float(getattr(b, "facing_angle", 0.0) or 0.0))
        self.log_to_chat(f"[MONSTER] Cono Antimagia di {beholder_name}: {'ATTIVO' if now_on else 'SPENTO'}")

    def toggle_mute(self):
        if not hasattr(self, 'voice_client'):
            return
        self.voice_client.is_muted = not self.voice_client.is_muted
        if self.voice_client.is_muted:
            self.btn_mute.config(fg="red", text=" 🔇 ")
        else:
            self.btn_mute.config(fg="white", text=" 🎤 ")

    def toggle_deafen(self):
        if not hasattr(self, 'voice_client'):
            return
        self.voice_client.is_deafened = not self.voice_client.is_deafened
        if self.voice_client.is_deafened:
            self.btn_deafen.config(fg="red", text=" 🔇 ")
        else:
            self.btn_deafen.config(fg="white", text=" 🎧 ")

    def search_bestiario(self):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel.search_bestiario()
            self.bestiario_results = self.bestiary_panel.bestiario_results

    def _search_bestiario_thread(self, query, initial_results):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel._search_bestiario_thread(query, initial_results)

    def _update_bestiario_list(self, results):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel._update_bestiario_list(results)
            self.bestiario_results = self.bestiary_panel.bestiario_results

    def _on_bestiario_selected(self, event=None):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel._on_bestiario_selected(event)

    def open_bestiario_manual_entry(self):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel.open_bestiario_manual_entry()

    def spawn_bestiario(self):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel.spawn_bestiario()

    def _spawn_bestiario_thread(self, index_selezionato):
        if hasattr(self, 'bestiary_panel'):
            self.bestiary_panel._spawn_bestiario_thread(index_selezionato)


    def open_set_owner_dialog(self):
        player_name = self.get_player_name_from_listbox()
        if player_name is not None and not isinstance(player_name, str):
            player_name = DM_GUI.get_player_name_from_listbox(self)
        if not player_name: return
        player = self.server.game_state.find_player(player_name)
        
        if not player: return
        
        from tkinter import simpledialog
        owner = simpledialog.askstring("Imposta Proprietario", f"Chi controlla {player_name}? (Nome esatto del giocatore, vuoto per DM):", parent=self.master, initialvalue=getattr(player, 'owner', '') or '')
        if owner is not None:
            with self.server.game_state.lock:
                player.owner = owner.strip() if owner.strip() else None
            self.server.game_state._trigger_gui_update()
            from common.protocol import make_game_state
            from server.network import broadcast
            broadcast(self.server.game_state, make_game_state(self.server.game_state.get_state_dict()))
            self.log_to_chat(f"[SISTEMA] Proprietario di {player_name} impostato a {player.owner or 'DM'}.")



    def open_loot_generator_dialog(self):
        from server.dm_generators import LootGeneratorDialog
        LootGeneratorDialog(self.master, self.server.game_state)

    def open_random_npc_dialog(self):
        from server.dm_generators import RandomNPCDialog
        RandomNPCDialog(self.master, self.server.game_state)

    def toggle_inspiration(self):
        sel_name = self.get_selected_player_name()
        if not sel_name: return
        p = self.server.game_state.find_player(sel_name)
        if not p: return
        
        cur = getattr(p, "has_inspiration", False)
        new_val = not cur
        p.has_inspiration = new_val
        if p.full_sheet:
            p.full_sheet["has_inspiration"] = new_val
            
        if new_val:
            msg = f"🌟 {p.name} ha ricevuto l'Ispirazione dal Dungeon Master!"
        else:
            msg = f"☆ L'Ispirazione di {p.name} è stata rimossa dal Dungeon Master."
            
        broadcast(self.server.game_state, make_chat_broadcast("Sistema", msg))
        self.log_to_chat(f"[ISPIRAZIONE] {msg}")
        
        if getattr(p, "conn", None):
            send_message(p.conn, make_update_inspiration(new_val))
            
        self.server.game_state._trigger_gui_update()
        messagebox.showinfo("Ispirazione", f"Ispirazione per {p.name}: {'CONCESSA (⭐)' if new_val else 'RIMOSSA'}", parent=self.master)

    def toggle_fow_quick_tool(self):
        """Abilita la Nebbia di Guerra e cicla rapidamente lo strumento Nebbia (Muovi -> Cancella -> Disegna)."""
        modes = [_t("fow_mode_move"), _t("fow_mode_erase"), _t("fow_mode_draw")]
        cur_mode = self.fow_mode_var.get()
        if not self.fow_enabled_var.get():
            self.fow_enabled_var.set(True)
            self.toggle_fow()
            next_mode = _t("fow_mode_erase")
        else:
            try:
                idx = (modes.index(cur_mode) + 1) % len(modes)
                next_mode = modes[idx]
            except ValueError:
                next_mode = modes[0]
        self.fow_mode_var.set(next_mode)
        is_fow_brush = next_mode != _t("fow_mode_move")
        if is_fow_brush:
            self._deactivate_all_map_tools(except_tool="fow")
        elif self.map_canvas:
            self.map_canvas.config(cursor="")
        self.show_toast(
            f"Modalità Nebbia: {next_mode} (Nebbia {'Attiva' if self.fow_enabled_var.get() else 'Disattivata'})",
            title="☁️ Nebbia di Guerra",
            toast_type="gold" if is_fow_brush else "info"
        )

    def quick_roll_dm_die(self, sides, event=None):
        """Tira rapidamente 1dX dalla barra sopra la chat DM (Shift+Click=Vantaggio, Ctrl+Click=Svantaggio su d20)."""
        from common.dice import roll_dice
        from common.protocol import make_chat_broadcast
        from server.network import broadcast
        state = getattr(event, "state", 0) if event else 0
        is_shift = bool(state & 0x0001)
        is_ctrl = bool(state & 0x0004)
        formula = f"1d{sides}"
        adv_tag = ""
        if sides == 20 and (is_shift or is_ctrl):
            r1 = roll_dice("1d20")["total"]
            r2 = roll_dice("1d20")["total"]
            chosen = max(r1, r2) if is_shift else min(r1, r2)
            adv_tag = " [Vantaggio]" if is_shift else " [Svantaggio]"
            res = {
                "total": chosen,
                "rolls": [r1, r2],
                "is_crit": (chosen == 20),
                "is_fumble": (chosen == 1)
            }
        else:
            res = roll_dice(formula)

        crit_badge = ""
        if res.get("is_crit"):
            crit_badge = " 🌟 SUCCESSO CRITICO! (20 Naturale)"
            self.show_toast(f"20 NATURALE su {formula}{adv_tag}!", title="🌟 Successo Critico!", toast_type="gold")
        elif res.get("is_fumble"):
            crit_badge = " 💀 FALLIMENTO CRITICO! (1 Naturale)"
            self.show_toast(f"1 NATURALE su {formula}{adv_tag}!", title="💀 Fallimento Critico!", toast_type="danger")

        msg = f"🎲 [DM Tiro Rapido] {formula}{adv_tag} -> Risultato: {res['total']} ({res['rolls']}){crit_badge}"
        broadcast(self.server.game_state, make_chat_broadcast("DM", msg))
        self.log_to_chat(msg, tab_name="Sistema", sender="DM", color="#EB459E")

    def toggle_ruler_mode(self):
        will_activate = not getattr(self.map_canvas, "ruler_mode", False)
        if will_activate:
            self._deactivate_all_map_tools(except_tool="ruler")
        active = self.map_canvas.toggle_ruler_mode()
        style = "HudActive.TButton" if active else "Hud.TButton"
        if hasattr(self, 'btn_ruler') and self.btn_ruler:
            self.btn_ruler.configure(style=style)
        msg = "Righello attivato: clicca e trascina sulla mappa per misurare la distanza." if active else "Righello disattivato."
        self.show_toast(msg, title="📏 Righello", toast_type="info" if active else "secondary")

    def open_aoe_dialog(self):
        win = tk.Toplevel(self.master)
        win.transient(self.master)
        win.grab_set()
        win.title(_t("aoe_dialog_title", default="Piazza Area d'Effetto (AoE)"))
        win.minsize(360, 380)
        apply_modern_window_style(win)

        ttk.Label(win, text=_t("aoe_shape", default="Forma Area:"), font=FONT_BOLD).pack(pady=5)
        type_var = tk.StringVar(value="sfera")
        frame_radio = ttk.Frame(win)
        frame_radio.pack()
        ttk.Radiobutton(frame_radio, text=_t("aoe_sphere", default="Sfera"), variable=type_var, value="sfera").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(frame_radio, text=_t("aoe_cube", default="Cubo"), variable=type_var, value="cubo").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(frame_radio, text=_t("aoe_cone", default="Cono"), variable=type_var, value="cono").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(frame_radio, text=_t("aoe_line", default="Linea"), variable=type_var, value="linea").pack(side=tk.LEFT, padx=3)

        ttk.Label(win, text=_t("aoe_size_hexes", default="Raggio / Lunghezza (esagoni):"), font=FONT_BOLD).pack(pady=5)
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
            ttk.Radiobutton(color_frame, text=cname, variable=color_var, value=cval).pack(side=tk.LEFT, padx=2)

        ttk.Separator(win, orient="horizontal").pack(fill="x", pady=8)

        req_save_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(win, text=_t("aoe_save_auto_npc", default="Richiede Tiro Salvezza (Auto-roll per NPC)"), variable=req_save_var).pack(pady=2)

        save_frame = ttk.Frame(win)
        save_frame.pack(pady=4)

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

        def submit():
            try: sz = int(size_entry.get())
            except (ValueError, TypeError): sz = 3
            self._deactivate_all_map_tools(except_tool="aoe")
            self.aoe_mode = True
            dc = 10
            if req_save_var.get():
                try: dc = int(dc_entry.get())
                except (ValueError, TypeError): dc = 10

            self.aoe_params = {
                "type": type_var.get(), "size": sz, "color": color_var.get(),
                "req_save": req_save_var.get(), "stat": stat_var.get(), "dc": dc,
                "dmg": dmg_entry.get(), "half": half_var.get()
            }
            if getattr(self, "map_canvas", None):
                sel_name = self.get_selected_player_name()
                sel_p = self.server.game_state.find_player(sel_name) if sel_name else None
                origin_p = list(sel_p.position[:2]) if (sel_p and getattr(sel_p, "position", None)) else None
                self.map_canvas.aoe_preview_params = {
                    "type": type_var.get(), "size": sz, "color": color_var.get(), "origin": origin_p
                }
                self.map_canvas._draw_aoe_preview()
            messagebox.showinfo("AoE", _t("aoe_click_map_prompt", default="Clicca sulla mappa per confermare il bersaglio / centro dell'area d'effetto."), parent=win)
            win.destroy()

        ttk.Button(win, text=_t("btn_confirm_select_center", default="Conferma & Seleziona Centro"), command=submit, style="Primary.TButton").pack(pady=10)

    def _auto_play_battle_music(self):
        try:
            active_c = getattr(self.server.game_state, "active_campaign", None)
            combat_track = None
            if active_c and getattr(active_c, "combat_music", None):
                c_m = active_c.combat_music
                tr_id = c_m.get("id") if isinstance(c_m, dict) else c_m
                combat_track = self.server.game_state.audio_library.get_track(tr_id)
            if not combat_track:
                for tr in self.server.game_state.audio_library.list_tracks():
                    name_l = tr["name"].lower()
                    if any(k in name_l for k in ["battaglia", "combat", "battle", "boss", "combattimento", "lotta"]):
                        combat_track = tr
                        break
            if combat_track:
                self._previous_music = getattr(self.server.game_state, "current_music", None)
                msg = make_audio_track_play(combat_track["id"], combat_track["name"], combat_track["ext"], combat_track["size"], channel="music", loop=True, volume=0.8)
                self.server.game_state.current_music = msg
                broadcast(self.server.game_state, msg)
                if getattr(self, "audio_dm_listen_var", None) and self.audio_dm_listen_var.get():
                    self.audio_manager.play(self.server.game_state.audio_library.get_path(combat_track["id"]), channel="music", loop=True, volume=0.8, name=combat_track["name"])
                if hasattr(self, "audio_now_playing"):
                    self.audio_now_playing.config(text=f"In riproduzione: ⚔️ {combat_track['name']} (loop)")
                self.log_to_chat(f"[SOUNDSCAPE] ⚔️ Colonna sonora di combattimento: {combat_track['name']}")
        except Exception as e:
            print(f"[SOUNDSCAPE] Errore musica combattimento: {e}")

    def _auto_restore_scene_music(self):
        try:
            prev = getattr(self, "_previous_music", None)
            if prev:
                self.server.game_state.current_music = prev
                broadcast(self.server.game_state, prev)
                t_id = prev["data"]["track_id"]
                t_name = prev["data"]["name"]
                if getattr(self, "audio_dm_listen_var", None) and self.audio_dm_listen_var.get():
                    self.audio_manager.play(self.server.game_state.audio_library.get_path(t_id), channel="music", loop=prev["data"].get("loop", True), volume=prev["data"].get("volume", 0.8), name=t_name)
                if hasattr(self, "audio_now_playing"):
                    self.audio_now_playing.config(text=f"In riproduzione: 🎵 {t_name}")
                self.log_to_chat(f"[SOUNDSCAPE] 🎵 Musica di scena ripristinata: {t_name}")
                self._previous_music = None
            else:
                broadcast(self.server.game_state, make_audio_stop("music"))
                self.audio_manager.stop("music")
                self.server.game_state.current_music = None
                if hasattr(self, "audio_now_playing"):
                    self.audio_now_playing.config(text="In riproduzione: -")
        except Exception as e:
            print(f"[SOUNDSCAPE] Errore ripristino musica: {e}")

    def open_manuals_dialog(self, initial_query=""):
        try:
            from client.manuals_ui import ManualsDialog
            def on_share(text):
                from common.protocol import make_chat_broadcast
                from server.network import broadcast
                self.log_to_chat(text, tab_name="Sistema")
                broadcast(self.server.game_state, make_chat_broadcast("Manuali 5e", text))
            ManualsDialog(self.master, share_callback=on_share, initial_query=initial_query)
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire i manuali: {e}")


if __name__ == "__main__":
    root = tk.Tk()
    DM_GUI(root)
    root.mainloop()
