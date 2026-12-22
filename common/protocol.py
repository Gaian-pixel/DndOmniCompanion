# protocol.py
import uuid
from typing import TypedDict, Any, Optional, Dict, List

# ==============================================================================
# TYPED DICTIONARIES PER LA VALIDAZIONE STATICA DEL PROTOCOLLO (mypy / IDE)
# ==============================================================================

class ProtocolMessage(TypedDict):
    type: str
    data: Dict[str, Any]

class JoinData(TypedDict, total=False):
    name: str
    position: Optional[List[int]]
    password: Optional[str]

class ChatData(TypedDict, total=False):
    text: str
    sender: Optional[str]
    is_whisper: Optional[bool]

class WhisperData(TypedDict):
    to: str
    text: str

class RollRequestData(TypedDict):
    formula: str
    reason: str

class MoveRequestData(TypedDict):
    to: List[int]

class TargetedActionData(TypedDict):
    target_name: str
    action_type: str
    formula: str
    reason: str
    damage_type: str

class PingData(TypedDict):
    q: int
    r: int
    color: str

class AttackRequestData(TypedDict):
    target_name: str
    weapon_name: str
    hit_bonus: int
    damage_formula: str
    damage_type: str

class PromptSaveData(TypedDict):
    stat: str
    dc: int
    damage_formula: str
    half_on_success: bool
    source_name: str
    damage_type: str

class SaveResultData(TypedDict):
    stat: str
    roll_total: int
    is_crit: bool
    is_fail: bool
    dc: int
    damage_formula: str
    half_on_success: bool
    source_name: str
    damage_type: str

class PromptReactionData(TypedDict):
    reaction_type: str
    source_name: str
    target_name: str
    details: Dict[str, Any]

class ReactionResponseData(TypedDict):
    reaction_type: str
    accepted: bool
    source_name: str
    target_name: str
    details: Dict[str, Any]

class ResolveAoEData(TypedDict):
    aoe_index: int
    stat: str
    dc: int
    damage_formula: str
    half_on_success: bool
    damage_type: str

class DoorRequestData(TypedDict, total=False):
    q: int
    r: int
    state: Optional[str]
    method: str
    key_item: Optional[str]

class RoomPinData(TypedDict):
    pin: Dict[str, Any]
    action: str

class BlindRollData(TypedDict):
    formula: str
    reason: str

class AutomationSettingsData(TypedDict):
    mode: str
    settings: Dict[str, Any]

class ApplyPendingDamageData(TypedDict, total=False):
    pending_id: str
    action: str
    custom_amount: Optional[int]

class ResolvePendingDoorData(TypedDict):
    pending_id: str
    outcome: str

# --- Messaggi Client -> Server ---
def make_join(
    name: str,
    position: Optional[List[int]] = None,
    password: Optional[str] = None,
    known_asset_hashes: Optional[List[str]] = None,
) -> ProtocolMessage:
    data: Dict[str, Any] = {"name": name}
    if position:
        data["position"] = position
    if password:
        data["password"] = str(password)
    if known_asset_hashes and isinstance(known_asset_hashes, (list, tuple, set)):
        clean_hashes = [str(h) for h in list(known_asset_hashes)[:64] if isinstance(h, str) and h]
        if clean_hashes:
            data["known_asset_hashes"] = clean_hashes
    return {"type": "JOIN", "data": data}

def make_chat(text: str) -> ProtocolMessage:
    return {"type": "CHAT", "data": {"text": text}}

def make_whisper(to: str, text: str) -> ProtocolMessage:
    return {"type": "WHISPER", "data": {"to": to, "text": text}}

def make_roll_request(formula, reason=""):
    return {"type": "ROLL_REQUEST", "data": {"formula": formula, "reason": reason}}

def make_move_request(x, y):
    return {"type": "MOVE_REQUEST", "data": {"to": [x, y]}}

def make_targeted_action_request(target_name, action_type, formula, reason="", damage_type="Tagliente"):
    return {"type": "TARGETED_ACTION_REQUEST", "data": {
        "target_name": target_name,
        "action_type": action_type,
        "formula": formula,
        "reason": reason,
        "damage_type": damage_type
    }}

def make_ping_request(q, r, color="yellow"):
    return {"type": "PING_REQUEST", "data": {"q": q, "r": r, "color": color}}

# --- Messaggi Server -> Client ---
def make_simple_reply(text):
    return {"type": "SIMPLE_REPLY", "data": {"text": text}}

def make_error_reply(text):
    return {"type": "ERROR_REPLY", "data": {"text": text}}

def make_chat_broadcast(sender, text, is_whisper=False):
    return {"type": "CHAT_BROADCAST", "data": {"sender": sender, "text": text, "is_whisper": is_whisper}}

def make_ping_broadcast(q, r, color="yellow"):
    return {"type": "PING_BROADCAST", "data": {"q": q, "r": r, "color": color}}

def make_game_state(state_dict):
    return {"type": "GAME_STATE", "data": state_dict}

def make_player_joined(player_dict):
    return {"type": "PLAYER_JOINED", "data": player_dict}

def make_player_left(player_name):
    return {"type": "PLAYER_LEFT", "data": {"name": player_name}}

def make_player_move(player_name, position, movement_spent_this_turn=None):
    d = {"name": player_name, "position": position}
    if movement_spent_this_turn is not None:
        d["movement_spent_this_turn"] = int(movement_spent_this_turn)
    return {"type": "PLAYER_MOVE", "data": d}

def make_dice_roll_result(player_name, formula, reason, result):
    return {"type": "DICE_ROLL_RESULT", "data": {
        "player_name": player_name,
        "formula": formula,
        "reason": reason,
        "result": result
    }}

def make_update_stats_request(hp, max_hp, initiative, conditions=None, temp_hp=None, light_radius=None, light_color=None, name=None, elevation=None):
    if isinstance(hp, str) and not hp.lstrip("-").isdigit() and isinstance(conditions, int):
        name, hp, max_hp, _, initiative, conditions, temp_hp = hp, max_hp, initiative, conditions, temp_hp, None, None
    d = {"hp": hp, "max_hp": max_hp, "initiative": initiative}
    if conditions is not None: d["conditions"] = conditions
    else: d["conditions"] = []
    if temp_hp is not None: d["temp_hp"] = temp_hp
    if light_radius is not None: d["light_radius"] = light_radius
    if light_color is not None: d["light_color"] = light_color
    if elevation is not None: d["elevation"] = int(elevation)
    if name is not None: d["name"] = name
    return {"type": "UPDATE_STATS_REQUEST", "data": d}

def make_player_stats_update(player_name, hp, max_hp, initiative, conditions=None, temp_hp=0, light_radius=None, light_color=None, active_effects=None, elevation=None, death_saves=None, ac=None):
    if conditions is None: conditions = []
    d = {"name": player_name, "hp": hp, "max_hp": max_hp, "initiative": initiative, "conditions": conditions, "temp_hp": temp_hp}
    if light_radius is not None: d["light_radius"] = light_radius
    if light_color is not None: d["light_color"] = light_color
    if active_effects is not None: d["active_effects"] = active_effects
    if elevation is not None: d["elevation"] = int(elevation)
    if death_saves is not None: d["death_saves"] = death_saves
    if ac is not None and not isinstance(ac, bool): d["ac"] = int(ac)
    return {"type": "PLAYER_STATS_UPDATE", "data": d}


def make_update_full_sheet_request(character_data):
    return {"type": "UPDATE_FULL_SHEET_REQUEST", "data": {"character": character_data}}

def make_receive_item(item_dict):
    return {"type": "RECEIVE_ITEM", "data": {"item": item_dict}}

def make_give_item_request(target_name, item_dict, slot_idx=None):
    payload = {"target_name": target_name, "item": item_dict}
    if slot_idx is not None:
        payload["slot_idx"] = slot_idx
    return {"type": "GIVE_ITEM_REQUEST", "data": payload}

def make_request_asset_resync(missing_hashes=None):
    return {"type": "REQUEST_ASSET_RESYNC", "data": {"hashes": list(missing_hashes or [])}}

def make_create_aoe_request(aoe_data):
    return {"type": "CREATE_AOE_REQUEST", "data": {"aoe_data": aoe_data}}

def make_clear_aoes_request():
    return {"type": "CLEAR_AOES_REQUEST", "data": {}}

def make_set_travel_role_request(role, marching_order="Centro"):
    return {"type": "SET_TRAVEL_ROLE_REQUEST", "data": {"role": role, "marching_order": marching_order}}

def make_start_combat_request(initiator_name=None):
    return {"type": "START_COMBAT_REQUEST", "data": {"initiator": initiator_name}}

def make_end_turn_request():
    return {"type": "END_TURN_REQUEST", "data": {}}

def make_dash_request():
    return {"type": "DASH_REQUEST", "data": {}}

def make_disengage_request():
    return {"type": "DISENGAGE_REQUEST", "data": {}}

def make_dodge_request():
    return {"type": "DODGE_REQUEST", "data": {}}

def make_help_request(target_name):
    return {"type": "HELP_REQUEST", "data": {"target_name": target_name}}

def make_ready_action_request(trigger_text, readied_action, is_spell=False):
    return {
        "type": "READY_ACTION_REQUEST",
        "data": {
            "trigger_text": str(trigger_text or ""),
            "readied_action": str(readied_action or ""),
            "is_spell": bool(is_spell)
        }
    }

def make_trigger_readied_action_request(target_name=None):
    return {
        "type": "TRIGGER_READIED_ACTION_REQUEST",
        "data": {"target_name": target_name}
    }

def make_short_rest_request(hd_spent=1, hp_recovered=0, die_counts=None):
    payload = {"hd_spent": hd_spent, "hp_recovered": hp_recovered}
    if isinstance(die_counts, dict) and die_counts:
        payload["die_counts"] = dict(die_counts)
    return {"type": "SHORT_REST_REQUEST", "data": payload}

def make_opportunity_alert(target_name, message=None):
    return {"type": "OPPORTUNITY_ALERT", "data": {"target_name": target_name, "message": message}}

def make_request_initiative():
    return {"type": "REQUEST_INITIATIVE", "data": {}}

def make_submit_initiative(initiative_total):
    return {"type": "SUBMIT_INITIATIVE", "data": {"initiative": initiative_total}}

def make_attack_request(target_name, weapon_name, hit_bonus, damage_formula, damage_type="Tagliente", cover="auto", **kwargs):
    d = {
        "target_name": target_name, "weapon_name": weapon_name,
        "hit_bonus": hit_bonus, "damage_formula": damage_formula,
        "damage_type": damage_type, "cover": cover
    }
    d.update(kwargs)
    return {"type": "ATTACK_REQUEST", "data": d}


def make_force_save_request(targets, stat, dc, damage_formula, half_on_success, damage_type="Fuoco"):
    return {"type": "FORCE_SAVE_REQUEST", "data": {
        "targets": targets, "stat": stat, "dc": dc, "damage_formula": damage_formula,
        "half_on_success": half_on_success, "damage_type": damage_type
    }}

def make_prompt_save(
    stat,
    dc,
    damage_formula,
    half_on_success,
    source_name,
    damage_type="Fuoco",
    has_advantage=False,
    has_disadvantage=False,
):
    payload = {
        "stat": stat,
        "dc": dc,
        "damage_formula": damage_formula,
        "half_on_success": half_on_success,
        "source_name": source_name,
        "damage_type": damage_type,
    }
    if has_advantage:
        payload["has_advantage"] = True
    if has_disadvantage:
        payload["has_disadvantage"] = True
    return {"type": "PROMPT_SAVE", "data": payload}

def make_save_result(stat, roll_total, is_crit, is_fail, dc, damage_formula, half_on_success, source_name, damage_type="Fuoco"):
    return {"type": "SAVE_RESULT", "data": {
        "stat": stat, "roll_total": roll_total, "is_crit": is_crit, "is_fail": is_fail,
        "dc": dc, "damage_formula": damage_formula, "half_on_success": half_on_success,
        "source_name": source_name, "damage_type": damage_type
    }}

def make_handout_broadcast(title, image_b64=None, content=None):
    return {"type": "HANDOUT_BROADCAST", "data": {"title": title, "image_b64": image_b64, "content": content}}

def make_toggle_wall_request(q, r):
    return {"type": "TOGGLE_WALL_REQUEST", "data": {"q": q, "r": r}}

def make_fow_update_broadcast(fow_revealed, fow_draft, fow_enabled=None, players=None):
    data = {"fow_revealed": fow_revealed, "fow_draft": fow_draft}
    if fow_enabled is not None:
        data["fow_enabled"] = fow_enabled
    if players is not None:
        data["players"] = players
    return {"type": "FOW_UPDATE_BROADCAST", "data": data}

def make_map_data_update_broadcast(map_data):
    return {"type": "MAP_DATA_UPDATE", "data": {"map": map_data}}

def make_combat_state_update_broadcast(combat_active, turn_index, round_number, active_aoes, turn_player_name=""):
    return {"type": "COMBAT_STATE_UPDATE", "data": {
        "combat_active": combat_active,
        "turn_index": turn_index,
        "round_number": round_number,
        "active_aoes": active_aoes,
        "turn_player_name": turn_player_name
    }}

def make_audio_play_broadcast(url_or_name):
    return {"type": "AUDIO_PLAY_BROADCAST", "data": {"url": url_or_name}}

def make_custom_spell_request(spell_dict):
    return {"type": "CUSTOM_SPELL_REQUEST", "data": {"spell": spell_dict}}

def make_custom_spell_response(player_name, spell_dict, approved, reason=""):
    return {"type": "CUSTOM_SPELL_RESPONSE", "data": {"player_name": player_name, "spell": spell_dict, "approved": approved, "reason": reason}}

def make_campaign_starter_granted(items, full_sheet=None):
    return {"type": "CAMPAIGN_STARTER_GRANTED", "data": {"items": items, "full_sheet": full_sheet}}

# --- Tracce audio caricate dal DM ---
def make_audio_track_play(track_id, name, ext, size, channel="music", loop=False, volume=1.0):
    return {"type": "AUDIO_TRACK_PLAY", "data": {"track_id": track_id, "name": name, "ext": ext, "size": size,
                                                  "channel": channel, "loop": loop, "volume": volume}}

def make_audio_stop(channel="all"):
    return {"type": "AUDIO_STOP", "data": {"channel": channel}}

def make_audio_track_request(track_id):
    return {"type": "AUDIO_TRACK_REQUEST", "data": {"track_id": track_id}}

def make_audio_track_chunk(track_id, index, total, data_b64, ext=None):
    return {"type": "AUDIO_TRACK_CHUNK", "data": {"track_id": track_id, "index": index, "total": total, "data": data_b64, "ext": ext}}

def make_update_inspiration(has_inspiration: bool):
    return {"type": "UPDATE_INSPIRATION", "data": {"has_inspiration": has_inspiration}}

def make_give_gold_request(target_name: str, amount: int):
    return {"type": "GIVE_GOLD_REQUEST", "data": {"target_name": target_name, "amount": amount}}

def make_currency_request(coin: str, amount: int, reason: str = ""):
    return {"type": "CURRENCY_REQUEST", "data": {"coin": coin, "amount": amount, "reason": reason}}

def make_currency_response(player_name: str, coin: str, amount: int, approved: bool, reason: str = ""):
    return {"type": "CURRENCY_RESPONSE", "data": {"player_name": player_name, "coin": coin, "amount": amount, "approved": approved, "reason": reason}}

def make_item_approval_request(item: dict, slot_idx: int = None):
    return {"type": "ITEM_APPROVAL_REQUEST", "data": {"item": item, "slot_idx": slot_idx}}

def make_item_approval_response(player_name: str, item: dict, slot_idx: int, approved: bool, reason: str = ""):
    return {"type": "ITEM_APPROVAL_RESPONSE", "data": {"player_name": player_name, "item": item, "slot_idx": slot_idx, "approved": approved, "reason": reason}}

def make_journal_approval_request(field_name: str, content: str, title: str = ""):
    return {"type": "JOURNAL_APPROVAL_REQUEST", "data": {"field_name": field_name, "content": content, "title": title}}

def make_journal_approval_response(player_name: str, field_name: str, content: str, approved: bool, reason: str = ""):
    return {"type": "JOURNAL_APPROVAL_RESPONSE", "data": {"player_name": player_name, "field_name": field_name, "content": content, "approved": approved, "reason": reason}}

def make_clear_drawings_request():
    return {"type": "CLEAR_DRAWINGS_REQUEST", "data": {}}

def make_clear_drawings_broadcast():
    return {"type": "CLEAR_DRAWINGS_BROADCAST", "data": {}}

# --- Porte Interattive & Spille di Mappa ---
def make_toggle_door_request(q: int, r: int, state: str = None, method: str = "lockpick", key_item: str = None):
    return {"type": "TOGGLE_DOOR_REQUEST", "data": {"q": q, "r": r, "state": state, "method": method, "key_item": key_item}}

def make_room_pin_request(pin_dict: dict, action: str = "add"):
    return {"type": "ROOM_PIN_REQUEST", "data": {"pin": pin_dict, "action": action}}

def make_blind_roll_request(formula: str, reason: str = ""):
    return {"type": "BLIND_ROLL_REQUEST", "data": {"formula": formula, "reason": reason}}

# --- Reazioni 5e & Risoluzione AoE ---
def make_prompt_reaction(reaction_type: str, source_name: str, target_name="", details: dict = None):
    if isinstance(target_name, dict) and details is None:
        # Backward-compatibility: tolerate legacy 3-arg calls where `details` was passed positionally
        details = target_name
        target_name = ""
    return {"type": "PROMPT_REACTION", "data": {
        "reaction_type": reaction_type,
        "source_name": source_name,
        "target_name": target_name or "",
        "details": details or {}
    }}

def make_reaction_response(reaction_type: str, accepted: bool, source_name: str, target_name: str, details: dict = None):
    return {"type": "REACTION_RESPONSE", "data": {
        "reaction_type": reaction_type,
        "accepted": accepted,
        "source_name": source_name,
        "target_name": target_name,
        "details": details or {}
    }}

def make_resolve_aoe_request(aoe_index: int, stat: str, dc: int, damage_formula: str, half_on_success: bool = True, damage_type: str = "Fuoco"):
    return {"type": "RESOLVE_AOE_REQUEST", "data": {
        "aoe_index": aoe_index,
        "stat": stat,
        "dc": dc,
        "damage_formula": damage_formula,
        "half_on_success": half_on_success,
        "damage_type": damage_type
    }}

# --- Modalità Gestione Campagna (Tavolo Tradizionale vs Full Automation) ---
def make_set_automation_mode_request(mode: str, settings: dict = None):
    return {"type": "SET_AUTOMATION_MODE_REQUEST", "data": {"mode": mode, "settings": settings or {}}}

def make_automation_settings_broadcast(mode: str, settings: dict):
    return {"type": "AUTOMATION_SETTINGS_BROADCAST", "data": {"mode": mode, "settings": settings}}

def make_apply_pending_damage_request(pending_id: str, action: str = "apply", custom_amount: int = None):
    return {"type": "APPLY_PENDING_DAMAGE_REQUEST", "data": {"pending_id": pending_id, "action": action, "custom_amount": custom_amount}}

def make_resolve_pending_door_request(pending_id: str, outcome: str = "open"):
    return {"type": "RESOLVE_PENDING_DOOR_REQUEST", "data": {"pending_id": pending_id, "outcome": outcome}}

# --- Registro Missioni (Quest Log) & Documenti Condivisi (Handouts) ---
def make_quest_list_update(quests: list):
    return {"type": "QUEST_LIST_UPDATE", "data": {"quests": quests}}

def make_quest_action_request(action: str, quest_data: dict):
    return {"type": "QUEST_ACTION_REQUEST", "data": {"action": action, "quest": quest_data}}

def make_handout_share_broadcast(title: str, content: str, image_path: str = "", sender: str = "Dungeon Master", image_b64: str = ""):
    data = {
        "title": title,
        "content": content,
        "image_path": image_path,
        "sender": sender,
    }
    if image_b64:
        data["image_b64"] = image_b64
    return {"type": "HANDOUT_SHARE_BROADCAST", "data": data}

def make_legendary_action_request(boss_name: str, action_name: str = "Azione Leggendaria", cost: int = 1):
    return {"type": "LEGENDARY_ACTION_REQUEST", "data": {
        "boss_name": boss_name,
        "action_name": action_name,
        "cost": cost
    }}

def make_apply_effect_request(target_name: str, effect: Dict[str, Any]) -> ProtocolMessage:
    return {"type": "APPLY_EFFECT_REQUEST", "data": {
        "target_name": target_name,
        "effect": effect
    }}

def make_remove_effect_request(target_name: str, effect_id_or_name: str) -> ProtocolMessage:
    return {"type": "REMOVE_EFFECT_REQUEST", "data": {
        "target_name": target_name,
        "effect_id": effect_id_or_name
    }}

def make_summon_companion_request(companion_type: str, template_key: str, custom_name: str = "", ranger_level: int = 1, ranger_pb: int = 2) -> ProtocolMessage:
    return {"type": "SUMMON_COMPANION_REQUEST", "data": {
        "companion_type": companion_type,
        "template_key": template_key,
        "custom_name": custom_name,
        "ranger_level": ranger_level,
        "ranger_pb": ranger_pb
    }}

def make_dismiss_familiar_request(companion_name: str, action: str = "pocket") -> ProtocolMessage:
    return {"type": "DISMISS_FAMILIAR_REQUEST", "data": {
        "companion_name": companion_name,
        "action": action
    }}

def make_deliver_touch_spell_request(familiar_name: str, target_name: str, spell_name: str, action_type: str = "damage", formula: str = "1d8", damage_type: str = "Fulmine") -> ProtocolMessage:
    return {"type": "DELIVER_TOUCH_SPELL_REQUEST", "data": {
        "familiar_name": familiar_name,
        "target_name": target_name,
        "spell_name": spell_name,
        "action_type": action_type,
        "formula": formula,
        "damage_type": damage_type
    }}

def make_set_travel_params_request(biome: str, danger: str = "moderate", pace: str = "Normale", terrain: str = "Foresta") -> ProtocolMessage:
    return {"type": "SET_TRAVEL_PARAMS_REQUEST", "data": {
        "biome": biome,
        "danger": danger,
        "pace": pace,
        "terrain": terrain
    }}

def make_set_watch_shifts_request(shifts: Dict[Any, str], has_campfire: bool = True) -> ProtocolMessage:
    return {"type": "SET_WATCH_SHIFTS_REQUEST", "data": {
        "shifts": shifts,
        "has_campfire": has_campfire
    }}

def make_resolve_night_camp_request(consume_rations: bool = True) -> ProtocolMessage:
    return {"type": "RESOLVE_NIGHT_CAMP_REQUEST", "data": {
        "consume_rations": consume_rations
    }}

def make_generate_encounter_request(biome: str, danger: str = "moderate", is_night: bool = False, force_category: Optional[str] = None) -> ProtocolMessage:
    return {"type": "GENERATE_ENCOUNTER_REQUEST", "data": {
        "biome": biome,
        "danger": danger,
        "is_night": is_night,
        "force_category": force_category
    }}

def make_shove_request(target_name: str, option: str = "prone") -> ProtocolMessage:
    return {"type": "SHOVE_REQUEST", "data": {
        "target_name": target_name,
        "option": option
    }}

def make_grapple_request(target_name: str) -> ProtocolMessage:
    return {"type": "GRAPPLE_REQUEST", "data": {
        "target_name": target_name
    }}

def make_set_elevation_request(elevation: int, target_name: Optional[str] = None) -> ProtocolMessage:
    d = {"elevation": int(elevation)}
    if target_name:
        d["target_name"] = str(target_name)
    return {"type": "SET_ELEVATION_REQUEST", "data": d}

def make_journal_sync(journal_dict: Dict[str, Any]) -> ProtocolMessage:
    return {"type": "JOURNAL_SYNC", "data": {"journal": journal_dict}}

def make_journal_update_request(session_index: int, title: str, prose: str, dm_notes: str = "") -> ProtocolMessage:
    return {"type": "JOURNAL_UPDATE_REQUEST", "data": {
        "session_index": session_index,
        "title": title,
        "prose": prose,
        "dm_notes": dm_notes
    }}

def make_new_journal_session_request(title: str = "") -> ProtocolMessage:
    return {"type": "NEW_JOURNAL_SESSION_REQUEST", "data": {"title": title}}

def make_conclude_journal_session_request() -> ProtocolMessage:
    return {"type": "CONCLUDE_JOURNAL_SESSION_REQUEST", "data": {}}

def make_lay_on_hands_request(target_name: str, amount: int = 5, mode: str = "heal", cure_condition: Optional[str] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"target_name": target_name, "amount": amount, "mode": mode}
    if cure_condition: d["cure_condition"] = cure_condition
    if actor_name: d["actor_name"] = actor_name
    return {"type": "LAY_ON_HANDS_REQUEST", "data": d}

def make_reckless_attack_request(active: bool = True, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"active": bool(active)}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "RECKLESS_ATTACK_REQUEST", "data": d}

def make_bardic_inspiration_request(action: str = "grant", target_name: Optional[str] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"action": action}
    if target_name: d["target_name"] = target_name
    if actor_name: d["actor_name"] = actor_name
    return {"type": "BARDIC_INSPIRATION_REQUEST", "data": d}

def make_turn_undead_request(dc: Optional[int] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {}
    if dc is not None: d["dc"] = int(dc)
    if actor_name: d["actor_name"] = actor_name
    return {"type": "TURN_UNDEAD_REQUEST", "data": d}

def make_divine_intervention_request(actor_name: Optional[str] = None) -> ProtocolMessage:
    return {"type": "DIVINE_INTERVENTION_REQUEST", "data": {"actor_name": actor_name} if actor_name else {}}

def make_indomitable_request(stat: str = "COS", dc: int = 10, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"stat": stat, "dc": int(dc)}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "INDOMITABLE_REQUEST", "data": d}

def make_maneuver_request(maneuver: str, target_name: Optional[str] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"maneuver": maneuver}
    if target_name: d["target_name"] = target_name
    if actor_name: d["actor_name"] = actor_name
    return {"type": "MANEUVER_REQUEST", "data": d}

def make_hide_request(as_bonus_action: bool = False, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"as_bonus_action": bool(as_bonus_action)}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "HIDE_REQUEST", "data": d}

def make_cunning_action_request(sub_action: str = "dash", actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"sub_action": sub_action}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "CUNNING_ACTION_REQUEST", "data": d}

def make_ki_ability_request(ability: str = "flurry", target_name: Optional[str] = None, sub_mode: str = "dash", actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"ability": ability, "sub_mode": sub_mode}
    if target_name: d["target_name"] = target_name
    if actor_name: d["actor_name"] = actor_name
    return {"type": "KI_ABILITY_REQUEST", "data": d}

def make_mystic_arcanum_request(level: int, spell_name: Optional[str] = None, target_name: Optional[str] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"level": int(level)}
    if spell_name: d["spell_name"] = spell_name
    if target_name: d["target_name"] = target_name
    if actor_name: d["actor_name"] = actor_name
    return {"type": "MYSTIC_ARCANUM_REQUEST", "data": d}

def _attach_request_id(payload: Dict[str, Any], extra: Dict[str, Any]) -> None:
    """Attach a default correlation/idempotency request_id unless explicitly suppressed with None."""
    if "request_id" not in extra:
        payload["request_id"] = uuid.uuid4().hex[:12]
    elif extra.get("request_id") is None:
        payload.pop("request_id", None)
    else:
        payload["request_id"] = str(extra.get("request_id") or uuid.uuid4().hex[:12])


def make_cast_special_spell_request(spell_name: str, cast_level: int = 1, target_name: Optional[str] = None, targets: Optional[List[str]] = None, casting_time: str = "action", has_verbal: bool = True, base_level: Optional[int] = None, actor_name: Optional[str] = None, **extra: Any) -> ProtocolMessage:
    d: Dict[str, Any] = {"spell_name": spell_name, "cast_level": int(cast_level), "casting_time": casting_time, "has_verbal": bool(has_verbal)}
    if base_level is not None: d["base_level"] = int(base_level)
    if target_name: d["target_name"] = target_name
    if targets: d["targets"] = targets
    if actor_name: d["actor_name"] = actor_name
    d.update(extra)
    _attach_request_id(d, extra)
    return {"type": "CAST_SPECIAL_SPELL_REQUEST", "data": d}

def make_toggle_non_lethal_request(non_lethal: Optional[bool] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {}
    if non_lethal is not None: d["non_lethal"] = bool(non_lethal)
    if actor_name: d["actor_name"] = actor_name
    return {"type": "TOGGLE_NON_LETHAL_REQUEST", "data": d}

def make_healer_feat_request(target_name: str, mode: str = "heal", actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"target_name": target_name, "mode": mode}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "HEALER_FEAT_REQUEST", "data": d}

def make_inspiring_leader_request(actor_name: Optional[str] = None) -> ProtocolMessage:
    return {"type": "INSPIRING_LEADER_REQUEST", "data": {"actor_name": actor_name} if actor_name else {}}

def make_frightful_presence_request(dc: int = 16, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"dc": int(dc)}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "FRIGHTFUL_PRESENCE_REQUEST", "data": d}

def make_swallow_request(target_name: str, release: bool = False, damage_formula: Optional[str] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"target_name": target_name, "release": bool(release)}
    if damage_formula: d["damage_formula"] = damage_formula
    if actor_name: d["actor_name"] = actor_name
    return {"type": "SWALLOW_REQUEST", "data": d}

def make_dmg_maneuver_request(maneuver: str, target_name: str, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"maneuver": maneuver, "target_name": target_name}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "DMG_MANEUVER_REQUEST", "data": d}

def make_madness_request(target_name: str, tier: str = "short", actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"target_name": target_name, "tier": tier}
    if actor_name: d["actor_name"] = actor_name
    return {"type": "MADNESS_REQUEST", "data": d}

def make_apply_poison_disease_request(target_name: str, kind: str = "poison", name: str = "", dc: Optional[int] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"target_name": target_name, "kind": kind, "name": name}
    if dc is not None: d["dc"] = int(dc)
    return {"type": "APPLY_POISON_DISEASE_REQUEST", "data": d}

def make_chase_dash_request(actor_name: Optional[str] = None) -> ProtocolMessage:
    return {"type": "CHASE_DASH_REQUEST", "data": {"actor_name": actor_name} if actor_name else {}}

def make_survival_tick_request(event: str = "day_pass", fed_players: Optional[List[str]] = None, watered_players: Optional[List[str]] = None, dc: Optional[int] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"event": event, "fed_players": fed_players or [], "watered_players": watered_players or []}
    if dc is not None: d["dc"] = int(dc)
    return {"type": "SURVIVAL_TICK_REQUEST", "data": d}

def make_mount_request(mount_name: Optional[str] = None, dismount: bool = False, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"dismount": bool(dismount)}
    if mount_name: d["mount_name"] = mount_name
    if actor_name: d["actor_name"] = actor_name
    return {"type": "MOUNT_REQUEST", "data": d}

def make_surprise_request(target_name: str, surprised: bool = True) -> ProtocolMessage:
    return {"type": "SURPRISE_REQUEST", "data": {"target_name": target_name, "surprised": bool(surprised)}}

def make_submerged_breath_request(action: str = "toggle_submerged", submerged: Optional[bool] = None, rounds: int = 1, actor_name: Optional[str] = None) -> ProtocolMessage:
    d: Dict[str, Any] = {"action": action, "rounds": int(rounds)}
    if submerged is not None: d["submerged"] = bool(submerged)
    if actor_name: d["actor_name"] = actor_name
    return {"type": "SUBMERGED_BREATH_REQUEST", "data": d}

def make_escape_grapple_request(grappler_name: Optional[str] = None) -> ProtocolMessage:
    return {"type": "ESCAPE_GRAPPLE_REQUEST", "data": {"grappler_name": grappler_name} if grappler_name else {}}

def make_dispel_magic_request(target_name: Optional[str] = None, slot_level: int = 3, dispel_aoe: bool = False, aoe_index: int = 0) -> ProtocolMessage:
    d: Dict[str, Any] = {"slot_level": int(slot_level), "dispel_aoe": bool(dispel_aoe), "aoe_index": int(aoe_index)}
    if target_name: d["target_name"] = target_name
    return {"type": "DISPEL_MAGIC_REQUEST", "data": d}

def make_identify_spell_request(spell_name: str, spell_level: int = 1, on_class_spell_list: bool = False) -> ProtocolMessage:
    return {"type": "IDENTIFY_SPELL_REQUEST", "data": {"spell_name": spell_name, "spell_level": int(spell_level), "on_class_spell_list": bool(on_class_spell_list)}}


def make_downtime_request(activity: str, days: int = 5, skill_bonus: int = 0, cost_gp: float = 0.0, **extra: Any) -> ProtocolMessage:
    payload: Dict[str, Any] = {
        "activity": activity,
        "days": int(days),
        "skill_bonus": int(skill_bonus),
        "cost_gp": float(cost_gp),
    }
    payload.update(extra)
    return {"type": "DOWNTIME_REQUEST", "data": payload}


def make_class_feature_request(feature: str, action: str = "activate", **extra: Any) -> ProtocolMessage:
    payload: Dict[str, Any] = {"feature": feature, "action": action}
    payload.update(extra)
    _attach_request_id(payload, extra)
    return {"type": "CLASS_FEATURE_REQUEST", "data": payload}


def make_optional_rule_action_request(action: str, **extra: Any) -> ProtocolMessage:
    payload: Dict[str, Any] = {"action": action}
    payload.update(extra)
    return {"type": "OPTIONAL_RULE_ACTION_REQUEST", "data": payload}


def make_resolve_legendary_resistance_request(pending_id: str, decision: str = "use") -> ProtocolMessage:
    return {"type": "RESOLVE_LEGENDARY_RESISTANCE_REQUEST", "data": {"pending_id": pending_id, "decision": decision}}


def make_stand_up_request() -> ProtocolMessage:
    return {"type": "STAND_UP_REQUEST", "data": {}}


def make_buy_item_request(shop_name: str, item_name: str) -> ProtocolMessage:
    return {"type": "BUY_ITEM_REQUEST", "data": {"shop_name": shop_name, "item_name": item_name}}


def make_death_save_request(manual_roll: Optional[int] = None, actor_name: Optional[str] = None) -> ProtocolMessage:
    payload: Dict[str, Any] = {}
    if manual_roll is not None:
        payload["manual_roll"] = int(manual_roll)
    if actor_name:
        payload["actor_name"] = actor_name
    return {"type": "DEATH_SAVE_REQUEST", "data": payload}








