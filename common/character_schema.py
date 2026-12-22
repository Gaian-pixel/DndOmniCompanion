"""
character_schema.py - Schema canonico e normalizzatore per le schede personaggio di D&D OmniCompanion.
Unifica e garantisce la coerenza tra:
1. Oggetto 'Character' (client desktop)
2. Dizionario 'full_sheet' in 'Player' (server DM)
3. Dizionari salvati in 'client_data/characters.json' e nei file campagna/sessione.
Risolve alla radice tutti i disallineamenti di chiavi (char_class vs class_name, hp vs hp_current,
stats vs attributes, currency vs gp) garantendo retrocompatibilità al 100%.
"""

import copy
import re
from typing import Dict, Any, Optional, Tuple, List

# Mapping Caratteristiche IT <-> EN
STAT_IT_TO_EN = {
    "FOR": "STR",
    "DES": "DEX",
    "COS": "CON",
    "INT": "INT",
    "SAG": "WIS",
    "CAR": "CHA",
}

STAT_EN_TO_IT = {
    "STR": "FOR",
    "DEX": "DES",
    "CON": "COS",
    "INT": "INT",
    "WIS": "SAG",
    "CHA": "CAR",
}

CANONICAL_STATS_IT = ["FOR", "DES", "COS", "INT", "SAG", "CAR"]
CANONICAL_STATS_EN = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]

# Mapping Valuta D&D 5e (Monete di Rame, Argento, Electrum, Oro, Platino)
COIN_KEYS_IT = ["MR", "MA", "ME", "MO", "MP"]
COIN_IT_TO_EN = {"MR": "cp", "MA": "sp", "ME": "ep", "MO": "gp", "MP": "pp"}
COIN_EN_TO_IT = {"cp": "MR", "sp": "MA", "ep": "ME", "gp": "MO", "pp": "MP"}

def calculate_modifier(score: Any) -> int:
    """Calcola il modificatore D&D 5e RAW: floor((punteggio - 10) / 2)."""
    try:
        val = int(score)
        return (val - 10) // 2
    except (ValueError, TypeError):
        return 0

def canonical_stat_name(stat: str, lang: str = "it") -> str:
    """Restituisce il nome canonico della caratteristica nella lingua richiesta ('it' o 'en')."""
    s = str(stat).strip().upper()
    if lang.lower() == "en":
        return STAT_IT_TO_EN.get(s, s if s in CANONICAL_STATS_EN else "STR")
    return STAT_EN_TO_IT.get(s, s if s in CANONICAL_STATS_IT else "FOR")

def ensure_inventory_item_id(item: Any, seen_ids: Optional[set] = None) -> Optional[str]:
    """
    Garantisce che un dizionario oggetto d'inventario possieda un `item_id` stabile e univoco
    (`itm_<12hex>`). Non modifica valori non-dict.
    """
    if not isinstance(item, dict):
        return None
    import uuid
    raw_id = item.get("item_id")
    cur_id = str(raw_id).strip() if isinstance(raw_id, str) else ""
    if not cur_id or (seen_ids is not None and cur_id in seen_ids):
        cur_id = f"itm_{uuid.uuid4().hex[:12]}"
        while seen_ids is not None and cur_id in seen_ids:
            cur_id = f"itm_{uuid.uuid4().hex[:12]}"
        item["item_id"] = cur_id
    else:
        item["item_id"] = cur_id
    if seen_ids is not None:
        seen_ids.add(cur_id)
    return cur_id


DRACONIC_ANCESTRY_TABLE: Dict[str, Dict[str, str]] = {
    "Nero": {"name_en": "Black", "damage_type": "Acido", "damage_type_en": "Acid", "area_shape": "line", "area_it": "Linea 1,5x9 m (5x30 ft)", "area_en": "5 by 30 ft. line", "save_ability": "DES"},
    "Blu": {"name_en": "Blue", "damage_type": "Fulmine", "damage_type_en": "Lightning", "area_shape": "line", "area_it": "Linea 1,5x9 m (5x30 ft)", "area_en": "5 by 30 ft. line", "save_ability": "DES"},
    "Ottone": {"name_en": "Brass", "damage_type": "Fuoco", "damage_type_en": "Fire", "area_shape": "line", "area_it": "Linea 1,5x9 m (5x30 ft)", "area_en": "5 by 30 ft. line", "save_ability": "DES"},
    "Bronzo": {"name_en": "Bronze", "damage_type": "Fulmine", "damage_type_en": "Lightning", "area_shape": "line", "area_it": "Linea 1,5x9 m (5x30 ft)", "area_en": "5 by 30 ft. line", "save_ability": "DES"},
    "Rame": {"name_en": "Copper", "damage_type": "Acido", "damage_type_en": "Acid", "area_shape": "line", "area_it": "Linea 1,5x9 m (5x30 ft)", "area_en": "5 by 30 ft. line", "save_ability": "DES"},
    "Oro": {"name_en": "Gold", "damage_type": "Fuoco", "damage_type_en": "Fire", "area_shape": "cone", "area_it": "Cono 4,5 m (15 ft)", "area_en": "15 ft. cone", "save_ability": "DES"},
    "Verde": {"name_en": "Green", "damage_type": "Veleno", "damage_type_en": "Poison", "area_shape": "cone", "area_it": "Cono 4,5 m (15 ft)", "area_en": "15 ft. cone", "save_ability": "COS"},
    "Rosso": {"name_en": "Red", "damage_type": "Fuoco", "damage_type_en": "Fire", "area_shape": "cone", "area_it": "Cono 4,5 m (15 ft)", "area_en": "15 ft. cone", "save_ability": "DES"},
    "Argento": {"name_en": "Silver", "damage_type": "Freddo", "damage_type_en": "Cold", "area_shape": "cone", "area_it": "Cono 4,5 m (15 ft)", "area_en": "15 ft. cone", "save_ability": "COS"},
    "Bianco": {"name_en": "White", "damage_type": "Freddo", "damage_type_en": "Cold", "area_shape": "cone", "area_it": "Cono 4,5 m (15 ft)", "area_en": "15 ft. cone", "save_ability": "COS"},
}


def normalize_draconic_ancestry(raw: Any) -> str:
    """Normalizza l'ascendenza draconica (IT/EN) in una chiave canonica di DRACONIC_ANCESTRY_TABLE, o '' se assente."""
    txt = str(raw or "").strip()
    if not txt:
        return ""
    low = txt.lower()
    for it_key, info in DRACONIC_ANCESTRY_TABLE.items():
        if low == it_key.lower() or low == info["name_en"].lower():
            return it_key
    for it_key, info in DRACONIC_ANCESTRY_TABLE.items():
        if re.search(rf"\b(?:{re.escape(it_key.lower())}|{re.escape(info['name_en'].lower())})\b", low):
            return it_key
    return ""


def compute_dragonborn_breath_weapon_stats(char_or_dict: Any) -> Dict[str, Any]:
    """
    Calcola i parametri ufficiali D&D 5e 2014 dell'Arma a Soffio del Draconide (PHB p. 34):
    - CD = 8 + mod COS (effettivo) + bonus di competenza (livello totale)
    - Danni: 2d6 (lv 1-5), 3d6 (lv 6-10), 4d6 (lv 11-15), 5d6 (lv 16-20)
    - Area e TS determinati dall'Ascendenza Draconica (10 draghi PHB)
    - Recupero: Riposo Breve o Lungo (mai legato agli slot incantesimo)
    """
    from common.dnd5e_tables import entity_get_total_level
    from common.item_modifiers import get_effective_attribute_from_dict

    is_dict = isinstance(char_or_dict, dict)

    def _g(k, default=None):
        if is_dict:
            return char_or_dict.get(k, default)
        fs = getattr(char_or_dict, "full_sheet", None)
        val = getattr(char_or_dict, k, None)
        if val is not None and val != "":
            return val
        if isinstance(fs, dict) and k in fs:
            return fs.get(k, default)
        return default

    raw_anc = _g("draconic_ancestry", "") or _g("subrace", "")
    anc_key = normalize_draconic_ancestry(raw_anc) or "Rosso"
    anc_info = DRACONIC_ANCESTRY_TABLE[anc_key]

    try:
        total_lvl = max(1, min(20, int(entity_get_total_level(char_or_dict) or _g("level", 1) or 1)))
    except (ValueError, TypeError):
        total_lvl = 1
    pb = 2 + (total_lvl - 1) // 4

    try:
        con_score = int(get_effective_attribute_from_dict(char_or_dict, "COS"))
    except Exception:
        attrs = _g("attributes", {}) if isinstance(_g("attributes", {}), dict) else {}
        stats = _g("stats", {}) if isinstance(_g("stats", {}), dict) else {}
        try:
            con_score = int(attrs.get("COS", stats.get("CON", 10)) or 10)
        except (ValueError, TypeError):
            con_score = 10
    con_mod = (con_score - 10) // 2
    save_dc = 8 + con_mod + pb
    dice_count = 5 if total_lvl >= 16 else (4 if total_lvl >= 11 else (3 if total_lvl >= 6 else 2))

    return {
        "ancestry": anc_key,
        "ancestry_en": anc_info["name_en"],
        "damage_type": anc_info["damage_type"],
        "damage_type_en": anc_info["damage_type_en"],
        "damage_dice": f"{dice_count}d6",
        "area_shape": anc_info["area_shape"],
        "area_it": anc_info["area_it"],
        "area_en": anc_info["area_en"],
        "save_ability": anc_info["save_ability"],
        "save_dc": save_dc,
        "con_mod": con_mod,
        "proficiency_bonus": pb,
        "reset_on": "short",
    }


def normalize_character_dict(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Normalizza qualsiasi dizionario di scheda personaggio (vecchio formato, parziale o di rete)
    popolando e sincronizzando tutte le chiavi canoniche e i loro sinonimi.
    Garantisce che il dizionario contenga campi coerenti per client e server.
    """
    if not isinstance(data, dict):
        data = {}
    clean = copy.deepcopy(data)

    # 1. Nome & Identità
    clean["name"] = str(clean.get("name") or "Nuovo Personaggio").strip()
    
    # Classe: unifica char_class, class_name, character_class
    cls = (
        clean.get("char_class") or
        clean.get("class_name") or
        clean.get("character_class") or
        ""
    )
    clean["char_class"] = str(cls).strip()
    clean["class_name"] = str(cls).strip()
    clean["character_class"] = str(cls).strip()

    clean["race"] = str(clean.get("race") or "").strip()
    clean["subrace"] = str(clean.get("subrace") or "").strip()
    clean["origin_place"] = str(clean.get("origin_place") or "").strip()
    clean["high_elf_cantrip"] = str(clean.get("high_elf_cantrip") or "").strip()
    clean["draconic_ancestry"] = normalize_draconic_ancestry(clean.get("draconic_ancestry", ""))
    clean["subclass"] = str(clean.get("subclass") or "").strip()
    if not isinstance(clean.get("subclasses"), dict):
        clean["subclasses"] = {}
    
    # Livello (1-20)
    try:
        lvl = int(clean.get("level") or 1)
        clean["level"] = max(1, min(20, lvl))
    except (ValueError, TypeError):
        clean["level"] = 1

    clean["background"] = str(clean.get("background") or "").strip()
    clean["alignment"] = str(clean.get("alignment") or "").strip()

    # 2. Caratteristiche (Sincronizza 'attributes' IT e 'stats' EN)
    raw_attrs = clean.get("attributes")
    raw_stats = clean.get("stats")

    norm_attrs: Dict[str, int] = {}
    norm_stats: Dict[str, int] = {}

    for it_k, en_k in STAT_IT_TO_EN.items():
        val = 10
        # Cerca valore in attributes (IT)
        if isinstance(raw_attrs, dict) and it_k in raw_attrs:
            try: val = int(raw_attrs[it_k])
            except (ValueError, TypeError): val = 10
        # O in stats (EN)
        elif isinstance(raw_stats, dict) and en_k in raw_stats:
            try: val = int(raw_stats[en_k])
            except (ValueError, TypeError): val = 10
        # O direttamente a livello radice (es. clean["FOR"] o clean["STR"])
        elif it_k in clean:
            try: val = int(clean[it_k])
            except (ValueError, TypeError): val = 10
        elif en_k in clean:
            try: val = int(clean[en_k])
            except (ValueError, TypeError): val = 10

        norm_attrs[it_k] = val
        norm_stats[en_k] = val

    clean["attributes"] = norm_attrs
    clean["stats"] = norm_stats

    # 3. Punti Ferita (Sincronizza hp_current, hp, current_hp e hp_max, max_hp)
    hp_cur_candidates = [
        clean.get("hp_current"),
        clean.get("hp"),
        clean.get("current_hp")
    ]
    hp_cur = 10
    for cand in hp_cur_candidates:
        if cand is not None:
            try:
                hp_cur = int(cand)
                break
            except (ValueError, TypeError):
                continue

    hp_max_candidates = [
        clean.get("hp_max"),
        clean.get("max_hp")
    ]
    hp_max = 10
    for cand in hp_max_candidates:
        if cand is not None:
            try:
                hp_max = int(cand)
                break
            except (ValueError, TypeError):
                continue

    # Clamping e garanzie
    hp_max = max(1, hp_max)
    hp_cur = max(0, min(hp_max, hp_cur))

    clean["hp_current"] = hp_cur
    clean["hp"] = hp_cur
    clean["current_hp"] = hp_cur

    clean["hp_max"] = hp_max
    clean["max_hp"] = hp_max

    try:
        clean["temp_hp"] = max(0, int(clean.get("temp_hp") or 0))
    except (ValueError, TypeError):
        clean["temp_hp"] = 0

    # 4. Classe Armatura (Sincronizza ac e armor_class)
    ac_val = clean.get("ac") if clean.get("ac") is not None else clean.get("armor_class", 10)
    try:
        ac_int = int(ac_val)
    except (ValueError, TypeError):
        ac_int = 10
    clean["ac"] = ac_int
    clean["armor_class"] = ac_int

    # 5. Iniziativa & Velocità & Competenza
    try:
        clean["initiative"] = int(clean.get("initiative") or 0)
    except (ValueError, TypeError):
        clean["initiative"] = 0

    speed_val = clean.get("speed")
    try:
        clean["speed"] = float(speed_val) if speed_val is not None else 9.0
    except (ValueError, TypeError):
        clean["speed"] = 9.0

    lvl = clean["level"]
    clean["proficiency_bonus"] = 2 + (lvl - 1) // 4

    # 6. Valuta (Sincronizza dict 'currency' e intero 'gp')
    curr_dict = clean.get("currency")
    if not isinstance(curr_dict, dict):
        curr_dict = {}

    norm_currency = {}
    for k in COIN_KEYS_IT:
        v = curr_dict.get(k)
        if v is None:
            en_alt = COIN_IT_TO_EN.get(k)
            v = curr_dict.get(en_alt, 0)
        try:
            norm_currency[k] = max(0, int(v or 0))
        except (ValueError, TypeError):
            norm_currency[k] = 0

    # Sincronizza 'gp' con 'MO'
    gp_direct = clean.get("gp")
    if gp_direct is not None:
        try:
            gp_int = max(0, int(gp_direct))
            if norm_currency["MO"] == 0 and gp_int > 0:
                norm_currency["MO"] = gp_int
        except (ValueError, TypeError):
            pass

    clean["currency"] = norm_currency
    clean["gp"] = norm_currency["MO"]

    if "hit_dice_type" in clean and clean.get("hit_dice_type"):
        clean["hit_dice_type"] = str(clean["hit_dice_type"])
    else:
        clean["hit_dice_type"] = ""
    try:
        clean["hit_dice_total"] = max(1, int(clean.get("hit_dice_total") or lvl))
    except (ValueError, TypeError):
        clean["hit_dice_total"] = lvl
    try:
        clean["hit_dice_current"] = max(0, int(clean.get("hit_dice_current") if clean.get("hit_dice_current") is not None else clean["hit_dice_total"]))
    except (ValueError, TypeError):
        clean["hit_dice_current"] = clean["hit_dice_total"]

    # 8. Inventario a Griglia (unica fonte autorevole, minimo 25 slot) + migrazione legacy 'inventory'
    grid = clean.get("inventory_grid")
    if not isinstance(grid, list):
        grid = [None] * 25
    else:
        while len(grid) < 25:
            grid.append(None)

    seen_item_ids: set = set()
    # Traccia gli item_id originali già presenti in grid prima di generare nuovi ID
    orig_grid_ids: set = set()
    orig_grid_no_id_trinkets: List[Dict[str, Any]] = []
    for it in grid:
        if isinstance(it, dict):
            raw_gid = it.get("item_id")
            if isinstance(raw_gid, str) and raw_gid.strip():
                orig_grid_ids.add(raw_gid.strip())
            elif str(it.get("type", "") or "").strip().lower() == "cimelio":
                orig_grid_no_id_trinkets.append(it)
            ensure_inventory_item_id(it, seen_item_ids)

    legacy_inv = clean.get("inventory")
    trinket_txt = str(clean.get("trinket", "") or "").strip()

    def _append_to_grid(new_it: Dict[str, Any]) -> None:
        ensure_inventory_item_id(new_it, seen_item_ids)
        for g_i in range(len(grid)):
            if grid[g_i] is None:
                grid[g_i] = new_it
                return
        grid.append(new_it)

    if isinstance(legacy_inv, str) and legacy_inv.strip():
        already_migrated = any(
            isinstance(it, dict) and str(it.get("name", "") or "").strip().lower() == "vecchio inv."
            and str(it.get("desc", "") or "").strip() == legacy_inv.strip()
            for it in grid
        )
        if not already_migrated:
            _append_to_grid({
                "name": "Vecchio Inv.",
                "type": "Misto",
                "desc": legacy_inv.strip(),
                "qty": 1,
                "container": "backpack",
            })
    elif isinstance(legacy_inv, list) and len(legacy_inv) > 0:
        matched_trinket_indices: set = set()
        for leg_it in legacy_inv:
            if isinstance(leg_it, str):
                s_val = leg_it.strip()
                if not s_val:
                    continue
                _append_to_grid({
                    "name": s_val,
                    "type": "Misto",
                    "desc": s_val,
                    "qty": 1,
                    "container": "backpack",
                })
                continue
            if not isinstance(leg_it, dict):
                continue

            raw_lid = leg_it.get("item_id")
            lid = raw_lid.strip() if isinstance(raw_lid, str) and raw_lid.strip() else ""
            # 1. Assorbi solo se lo stesso item_id è già presente nella griglia
            if lid and lid in orig_grid_ids:
                continue

            # 2. Assorbi solo il mirror storico AUD-007 del cimelio iniziale (entrambi senza item_id,
            #    o il mirror legacy privo di item_id che combacia esattamente con il cimelio in griglia)
            if (
                not lid
                and trinket_txt
                and str(leg_it.get("type", "") or "").strip().lower() == "cimelio"
                and str(leg_it.get("desc", "") or "").strip() == trinket_txt
                and int(leg_it.get("qty", 1) or 1) == 1
            ):
                leg_name = str(leg_it.get("name", "") or "").strip()
                absorbed = False
                for g_i, g_it in enumerate(grid):
                    if g_i in matched_trinket_indices or not isinstance(g_it, dict):
                        continue
                    if (
                        str(g_it.get("type", "") or "").strip().lower() == "cimelio"
                        and g_it in orig_grid_no_id_trinkets
                        and str(g_it.get("name", "") or "").strip() == leg_name
                        and str(g_it.get("desc", "") or "").strip() == trinket_txt
                        and int(g_it.get("qty", 1) or 1) == 1
                    ):
                        # Se entrambi avevano origine senza item_id, o quello in grid è lo stesso cimelio
                        # iniziale del wizard privo di item_id distinto, collassa 1-a-1
                        matched_trinket_indices.add(g_i)
                        absorbed = True
                        break
                if absorbed:
                    continue

            migrated_it = copy.deepcopy(leg_it)
            migrated_it.setdefault("container", "backpack")
            migrated_it.setdefault("qty", 1)
            _append_to_grid(migrated_it)

    clean["inventory_grid"] = grid
    clean["inventory"] = []

    # 9. Slot Incantesimi (1..9 con max e current)
    slots = clean.get("spell_slots")
    if not isinstance(slots, dict):
        slots = {}
    norm_slots = {}
    for i in range(1, 10):
        lvl_str = str(i)
        slot_data = slots.get(lvl_str)
        if isinstance(slot_data, dict):
            s_max = slot_data.get("max", 0)
            s_cur = slot_data.get("current", s_max)
            norm_slots[lvl_str] = {"max": max(0, int(s_max or 0)), "current": max(0, int(s_cur or 0))}
        elif isinstance(slot_data, list) and len(slot_data) >= 2:
            norm_slots[lvl_str] = {"max": max(0, int(slot_data[1] or 0)), "current": max(0, int(slot_data[0] or 0))}
        else:
            norm_slots[lvl_str] = {"max": 0, "current": 0}
    clean["spell_slots"] = norm_slots

    # 9b. Slot temporanei creati con Fonte di Magia (Flexible Casting, PHB p. 101)
    raw_flex = clean.get("flexible_casting_slots")
    norm_flex: Dict[str, int] = {}
    if isinstance(raw_flex, dict):
        for fk, fv in raw_flex.items():
            fk_s = str(fk).strip()
            if fk_s not in norm_slots:
                continue
            try:
                cnt = int(fv or 0)
            except (ValueError, TypeError):
                cnt = 0
            if cnt > 0:
                clamped = min(cnt, norm_slots[fk_s]["current"])
                if clamped > 0:
                    norm_flex[fk_s] = clamped
    for i in range(1, 10):
        lvl_str = str(i)
        overflow = max(0, norm_slots[lvl_str]["current"] - norm_slots[lvl_str]["max"])
        if overflow > norm_flex.get(lvl_str, 0):
            norm_flex[lvl_str] = overflow
    clean["flexible_casting_slots"] = norm_flex

    # 10. Spellbook / Lista Incantesimi
    if not isinstance(clean.get("spellbook"), list):
        clean["spellbook"] = clean.get("spell_list", []) if isinstance(clean.get("spell_list"), list) else []

    # 11. Abilità & Competenze Tiri Salvezza
    if not isinstance(clean.get("skills"), dict):
        clean["skills"] = {}
    if not isinstance(clean.get("saving_throw_proficiencies"), list):
        clean["saving_throw_proficiencies"] = []

    # 5b. PHB: Ladro Lv 15+ Mente Sfuggente (Slippery Mind -> Competenza TS SAG)
    #     e Barbaro Lv 20 Campione Primordiale (+4 FOR/+4 COS fino a 24, una tantum)
    _cls_map = clean.get("classes") if isinstance(clean.get("classes"), dict) else {}
    if not _cls_map and clean.get("char_class"):
        _cls_map = {str(clean.get("char_class")): int(clean.get("level", 1) or 1)}
    _rogue_lvl = sum(int(v or 0) for k, v in _cls_map.items() if "ladr" in str(k).lower() or "rogue" in str(k).lower())
    _barb_lvl = sum(int(v or 0) for k, v in _cls_map.items() if "barbar" in str(k).lower())
    if _rogue_lvl >= 15:
        _profs_upper = {str(p).upper() for p in clean["saving_throw_proficiencies"]}
        if "SAG" not in _profs_upper and "WIS" not in _profs_upper:
            clean["saving_throw_proficiencies"].append("SAG")
    if _barb_lvl >= 20 and not clean.get("primal_champion_applied"):
        clean["primal_champion_applied"] = True
        for _it_k, _en_k in (("FOR", "STR"), ("COS", "CON")):
            _cur_v = int(clean["attributes"].get(_it_k, clean["stats"].get(_en_k, 10)) or 10)
            _new_v = min(24, _cur_v + 4)
            clean["attributes"][_it_k] = _new_v
            clean["stats"][_en_k] = _new_v

    # 12. Tratti, Condizioni e Risorse
    if not isinstance(clean.get("conditions"), list):
        clean["conditions"] = []

    raw_features = clean.get("features", "")
    raw_features_list = clean.get("features_list")
    if isinstance(raw_features_list, list) and len(raw_features_list) > 0:
        clean["features_list"] = raw_features_list
    elif isinstance(raw_features, list):
        clean["features_list"] = raw_features
    else:
        clean["features_list"] = []

    if isinstance(raw_features, str) and raw_features.strip():
        clean["features"] = raw_features
    elif isinstance(raw_features, list) and len(raw_features) > 0:
        clean["features"] = "\n\n".join(
            f"• {f.get('name', '')}: {f.get('desc', '')}".strip(": ") if isinstance(f, dict) else f"• {f}"
            for f in raw_features
        )
    elif len(clean["features_list"]) > 0:
        clean["features"] = "\n\n".join(
            f"• {f.get('name', '')}: {f.get('desc', '')}".strip(": ") if isinstance(f, dict) else f"• {f}"
            for f in clean["features_list"]
        )
    else:
        clean["features"] = ""

    insp = bool(clean.get("has_inspiration", clean.get("inspiration", False)))
    clean["inspiration"] = insp
    clean["has_inspiration"] = insp
    if not isinstance(clean.get("death_saves"), dict):
        clean["death_saves"] = {"successes": 0, "failures": 0}

    # 13. Multiclasse & Risorse Speciali 5e (Portento, Fortunato, Tenacia Implacabile)
    raw_classes = clean.get("classes")
    if isinstance(raw_classes, dict) and raw_classes:
        norm_classes = {}
        for c_name, c_lvl in raw_classes.items():
            if c_name:
                try:
                    norm_classes[str(c_name).strip()] = max(1, int(c_lvl))
                except (ValueError, TypeError):
                    pass
        if norm_classes:
            clean["classes"] = norm_classes
            total_c_lvl = sum(norm_classes.values())
            if total_c_lvl >= 1:
                clean["level"] = max(1, min(20, total_c_lvl))
                clean["proficiency_bonus"] = 2 + (clean["level"] - 1) // 4
    else:
        primary_cls = clean.get("char_class", "").split("/")[0].strip()
        if primary_cls:
            clean["classes"] = {primary_cls: clean["level"]}
        else:
            clean["classes"] = {}

    sync_hit_dice_pools(
        clean,
        allow_scalar_override=not (isinstance(data.get("hit_dice_pools"), dict) and len(data.get("hit_dice_pools")) > 1),
    )

    if not isinstance(clean.get("portent_dice"), list):
        clean["portent_dice"] = []
    try:
        clean["lucky_points"] = max(0, int(clean.get("lucky_points") or 0))
    except (ValueError, TypeError):
        clean["lucky_points"] = 0
    clean["relentless_endurance_used"] = bool(clean.get("relentless_endurance_used", False))
    clean["arcane_recovery_used"] = bool(clean.get("arcane_recovery_used", False))
    clean["natural_recovery_used"] = bool(clean.get("natural_recovery_used", False))

    # 14. Risorse e Privilegi di Classe Specifici 5e RAW
    # Forma Selvatica (Wild Shape - Druido PHB p. 66)
    ws = clean.get("wild_shape")
    if not isinstance(ws, dict):
        ws = {
            "active": False,
            "beast_name": "",
            "beast_hp": 0,
            "beast_max_hp": 0,
            "original_attributes": {},
            "original_ac": clean.get("ac", 10),
            "original_speed": clean.get("speed", 30)
        }
    else:
        ws.setdefault("active", False)
        ws.setdefault("beast_name", "")
        ws.setdefault("beast_hp", 0)
        ws.setdefault("beast_max_hp", 0)
        ws.setdefault("original_attributes", {})
        ws.setdefault("original_ac", clean.get("ac", 10))
        ws.setdefault("original_speed", clean.get("speed", 30))
    clean["wild_shape"] = ws

    # Punti Stregoneria (Fonte di Magia - Stregone PHB p. 101)
    cls_str_low = str(clean.get("char_class", "")).lower()
    sub_str_low = str(clean.get("subclass", "")).lower()
    classes_map = clean.get("classes", {})
    sorc_lvl = 0
    for c_k, c_v in classes_map.items():
        if any(k in str(c_k).lower() for k in ("stregone", "sorcerer")):
            sorc_lvl = max(sorc_lvl, int(c_v))
    if sorc_lvl == 0 and any(k in cls_str_low for k in ("stregone", "sorcerer")):
        sorc_lvl = clean["level"]

    if sorc_lvl >= 2:
        sp_max = max(sorc_lvl, int(clean.get("sorcery_points_max") or sorc_lvl))
        raw_sp_cur = clean.get("sorcery_points_current")
        raw_sp_max = clean.get("sorcery_points_max")
        if raw_sp_cur is None or (raw_sp_cur == 0 and (raw_sp_max is None or raw_sp_max == 0)):
            sp_cur = sp_max
        else:
            sp_cur = int(raw_sp_cur)
        clean["sorcery_points_max"] = sp_max
        clean["sorcery_points_current"] = max(0, min(sp_max, sp_cur))
    else:
        clean["sorcery_points_max"] = int(clean.get("sorcery_points_max") or 0)
        clean["sorcery_points_current"] = int(clean.get("sorcery_points_current") or 0)

    # Dadi di Superiorità (Maestro della Battaglia - Guerriero PHB p. 73)
    is_battlemaster = any(k in sub_str_low for k in ("maestro della battaglia", "battle master", "battlemaster"))
    if is_battlemaster:
        f_lvl = clean["level"]
        for c_k, c_v in classes_map.items():
            if any(k in str(c_k).lower() for k in ("guerriero", "fighter")):
                f_lvl = int(c_v)
        sup_max = 4 if f_lvl < 7 else (5 if f_lvl < 15 else 6)
        sup_die = "d8" if f_lvl < 10 else ("d10" if f_lvl < 18 else "d12")
        raw_sup_cur = clean.get("superiority_dice_current")
        raw_sup_max = clean.get("superiority_dice_max")
        if raw_sup_cur is None or (raw_sup_cur == 0 and (raw_sup_max is None or raw_sup_max == 0)):
            sup_cur = sup_max
        else:
            sup_cur = int(raw_sup_cur)
        clean["superiority_dice_max"] = sup_max
        clean["superiority_dice_current"] = max(0, min(sup_max, sup_cur))
        clean["superiority_die_type"] = sup_die
    else:
        clean["superiority_dice_max"] = int(clean.get("superiority_dice_max") or 0)
        clean["superiority_dice_current"] = int(clean.get("superiority_dice_current") or 0)
        clean["superiority_die_type"] = clean.get("superiority_die_type", "d8")

    # Punti Incantesimo Opzionali (Spell Points - DMG p. 288)
    from common.dnd5e_tables import calculate_spell_points_max
    sp_opt_max = calculate_spell_points_max(clean)
    if sp_opt_max > 0:
        raw_opt_cur = clean.get("spell_points_current")
        raw_opt_max = clean.get("spell_points_max")
        if raw_opt_cur is None or (raw_opt_cur == 0 and (raw_opt_max is None or raw_opt_max == 0)):
            opt_cur = sp_opt_max
        else:
            opt_cur = int(raw_opt_cur or 0)
        clean["spell_points_max"] = sp_opt_max
        clean["spell_points_current"] = max(0, min(sp_opt_max, opt_cur))
    else:
        clean["spell_points_max"] = int(clean.get("spell_points_max") or 0)
        clean["spell_points_current"] = int(clean.get("spell_points_current") or 0)

    if not isinstance(clean.get("feats"), list):
        clean["feats"] = []

    # 15. Slot Magia del Patto (Warlock) separati dagli slot Incantesimi (PHB p. 164)
    raw_pact = clean.get("pact_slots")
    calc_pact = calculate_pact_magic_slots(clean.get("classes", {}))
    if isinstance(raw_pact, dict) and (raw_pact.get("max", 0) or calc_pact["max"] == 0):
        p_max = max(0, int(raw_pact.get("max", 0) or 0))
        p_cur = max(0, min(p_max, int(raw_pact.get("current", p_max) if raw_pact.get("current") is not None else p_max)))
        p_lvl = max(0, min(5, int(raw_pact.get("level", calc_pact.get("level", 1) if p_max > 0 else 0) or 0)))
        if calc_pact["max"] > p_max:
            delta_p = calc_pact["max"] - p_max
            p_max = calc_pact["max"]
            p_lvl = calc_pact["level"]
            p_cur = min(p_max, max(0, p_cur) + delta_p)
        elif calc_pact["level"] > p_lvl and calc_pact["max"] > 0:
            p_lvl = calc_pact["level"]
        clean["pact_slots"] = {"max": p_max, "current": p_cur, "level": p_lvl}
    else:
        clean["pact_slots"] = dict(calc_pact)

    # 16. Competenze Armature, Armi e Strumenti derivate (PHB p. 164 Multiclasse & Razze/Sottoclassi)
    computed_profs = compute_character_proficiencies(clean)
    for pk, sk in (("armor", "armor_proficiencies"), ("weapons", "weapon_proficiencies"), ("tools", "tool_proficiencies")):
        existing_list = clean.get(sk)
        if not isinstance(existing_list, list):
            existing_list = []
        merged = list(dict.fromkeys([str(x) for x in existing_list if x] + computed_profs[pk]))
        clean[sk] = merged

    # 17. Risorse di Classe (Action Surge Lv 17+ = 2 usi, Rage, Second Wind) e Custom Resources
    fighter_lvl = 0
    barb_lvl = 0
    for c_k, c_v in clean.get("classes", {}).items():
        c_low = str(c_k).lower()
        try:
            c_int = max(0, int(c_v or 0))
        except (ValueError, TypeError):
            c_int = 0
        if "guerrier" in c_low or "fighter" in c_low:
            fighter_lvl = max(fighter_lvl, c_int)
        if "barbar" in c_low:
            barb_lvl = max(barb_lvl, c_int)

    as_max = 2 if fighter_lvl >= 17 else (1 if fighter_lvl >= 2 else 0)
    raw_cr = clean.get("class_resources")
    cr = copy.deepcopy(raw_cr) if isinstance(raw_cr, dict) else {}
    cr["second_wind"] = bool(cr.get("second_wind", True))

    has_explicit_as_cur = ("action_surge_current" in cr and cr.get("action_surge_current") is not None)
    if as_max > 0:
        if has_explicit_as_cur:
            try:
                as_cur = max(0, min(as_max, int(cr.get("action_surge_current") or 0)))
            except (ValueError, TypeError):
                as_cur = as_max
            # Se era al massimo precedente (es. 1/1 -> upgrade a Lv 17), aggiorna a 2/2
            try:
                prev_max = int(cr.get("action_surge_max") or 0)
            except (ValueError, TypeError):
                prev_max = 0
            if 0 < prev_max < as_max and as_cur == prev_max and bool(cr.get("action_surge", True)):
                as_cur = as_max
        else:
            prev_bool = cr.get("action_surge")
            as_cur = as_max if (True if prev_bool is None else bool(prev_bool)) else 0
        cr["action_surge_max"] = as_max
        cr["action_surge_current"] = as_cur
        cr["action_surge"] = (as_cur > 0)
    else:
        cr["action_surge_max"] = int(cr.get("action_surge_max") or 0)
        cr["action_surge_current"] = int(cr.get("action_surge_current") or 0)
        if "action_surge" in cr:
            cr["action_surge"] = bool(cr["action_surge"])
        else:
            cr["action_surge"] = (fighter_lvl == 0)

    if barb_lvl > 0:
        rage_by_lvl = compute_barbarian_rage_max_for_level(barb_lvl)
        has_rmax_key = "rage_max" in cr and cr.get("rage_max") is not None
        try:
            old_rmax = int(cr.get("rage_max") or 0)
        except (ValueError, TypeError):
            old_rmax = 0
        eff_rmax = max(rage_by_lvl, old_rmax)
        if "rage_current" in cr and cr.get("rage_current") is not None:
            try:
                raw_rcur = int(cr.get("rage_current") or 0)
            except (ValueError, TypeError):
                raw_rcur = eff_rmax
            if old_rmax > 0:
                if eff_rmax > old_rmax:
                    r_cur = min(eff_rmax, max(0, raw_rcur) + (eff_rmax - old_rmax))
                else:
                    r_cur = max(0, min(eff_rmax, raw_rcur))
            elif has_rmax_key and old_rmax == 0 and raw_rcur == 0:
                r_cur = eff_rmax
            else:
                r_cur = max(0, min(eff_rmax, raw_rcur))
        else:
            r_cur = eff_rmax
        cr["rage_max"] = eff_rmax
        cr["rage_current"] = r_cur
    elif has_explicit_rage_feature(clean):
        try:
            raw_rmax = int(cr.get("rage_max") or 0)
        except (ValueError, TypeError):
            raw_rmax = 0
        eff_rmax = raw_rmax if raw_rmax > 0 else compute_barbarian_rage_max(clean)
        try:
            r_cur = int(cr.get("rage_current", eff_rmax) if cr.get("rage_current") is not None else eff_rmax)
        except (ValueError, TypeError):
            r_cur = eff_rmax
        cr["rage_max"] = max(0, eff_rmax)
        cr["rage_current"] = max(0, min(cr["rage_max"], r_cur))
    else:
        cr["rage_max"] = 0
        cr["rage_current"] = 0
    clean["class_resources"] = cr

    if not isinstance(clean.get("custom_resources"), list):
        clean["custom_resources"] = []
    elif as_max > 0:
        for res_item in clean["custom_resources"]:
            if not isinstance(res_item, dict):
                continue
            r_low = str(res_item.get("name", "")).lower()
            if any(k in r_low for k in ("azione impetuosa", "azione furente", "action surge")):
                try:
                    old_m = int(res_item.get("max", 1) or 1)
                except (ValueError, TypeError):
                    old_m = 1
                try:
                    cur_v = int(res_item.get("current", old_m) if res_item.get("current") is not None else old_m)
                except (ValueError, TypeError):
                    cur_v = old_m
                if old_m < as_max:
                    res_item["max"] = as_max
                    if cur_v == old_m and not has_explicit_as_cur:
                        cur_v = as_max
                res_item["current"] = max(0, min(int(res_item.get("max", as_max) or as_max), cur_v))
                if not has_explicit_as_cur:
                    cr["action_surge_current"] = res_item["current"]
                    cr["action_surge"] = (res_item["current"] > 0)

    # 18. TASK-049: Migra 'Arma a Soffio (Razza)' legacy fuori da spellbook in custom_resources (1/riposo breve)
    _race_l = str(clean.get("race", "") or "").strip().lower()
    if "draconid" in _race_l or "dragonborn" in _race_l:
        if isinstance(clean.get("spellbook"), list):
            clean["spellbook"] = [
                sp for sp in clean["spellbook"]
                if not (
                    isinstance(sp, dict)
                    and (
                        str(sp.get("racial_feature", "") or "").strip().lower() == "breath_weapon"
                        or str(sp.get("name", "") or "").strip().lower() in ("arma a soffio (razza)", "breath weapon (race)")
                    )
                )
            ]
        has_bw_res = any(
            isinstance(r, dict)
            and (
                str(r.get("racial_feature", "") or "").strip().lower() == "breath_weapon"
                or str(r.get("name", "") or "").strip().lower() in ("arma a soffio", "breath weapon")
            )
            for r in clean["custom_resources"]
        )
        if not has_bw_res:
            clean["custom_resources"].append({
                "name": "Arma a Soffio",
                "current": 1,
                "max": 1,
                "reset_on": "short",
                "origin": "racial",
                "racial_feature": "breath_weapon",
            })

    if isinstance(clean.get("_extra_fields"), dict):
        clean["_extra_fields"] = {
            k: copy.deepcopy(v)
            for k, v in clean["_extra_fields"].items()
            if k not in clean and k != "_extra_fields"
        }

    return clean


# Tabella Slot Incantesimo Multiclasse (PHB p. 165)
MULTICLASS_SPELL_SLOTS_TABLE = {
    1:  {1: 2},
    2:  {1: 3},
    3:  {1: 4, 2: 2},
    4:  {1: 4, 2: 3},
    5:  {1: 4, 2: 3, 3: 2},
    6:  {1: 4, 2: 3, 3: 3},
    7:  {1: 4, 2: 3, 3: 3, 4: 1},
    8:  {1: 4, 2: 3, 3: 3, 4: 2},
    9:  {1: 4, 2: 3, 3: 3, 4: 3, 5: 1},
    10: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2},
    11: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1},
    12: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1},
    13: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1},
    14: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1},
    15: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1},
    16: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1},
    17: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1, 9: 1},
    18: {1: 4, 2: 3, 3: 3, 4: 3, 5: 3, 6: 1, 7: 1, 8: 1, 9: 1},
    19: {1: 4, 2: 3, 3: 3, 4: 3, 5: 3, 6: 2, 7: 1, 8: 1, 9: 1},
    20: {1: 4, 2: 3, 3: 3, 4: 3, 5: 3, 6: 2, 7: 2, 8: 1, 9: 1},
}


def check_class_multiclass_prereq(class_name: str, attrs: Dict[str, int]) -> bool:
    """Verifica i prerequisiti di caratteristica 5e RAW (PHB p. 163) per una singola classe."""
    c_low = str(class_name or "").strip().lower()
    str_v = int(attrs.get("FOR", attrs.get("STR", 10)))
    dex_v = int(attrs.get("DES", attrs.get("DEX", 10)))
    int_v = int(attrs.get("INT", 10))
    wis_v = int(attrs.get("SAG", attrs.get("WIS", 10)))
    cha_v = int(attrs.get("CAR", attrs.get("CHA", 10)))

    if any(k in c_low for k in ("barbaro", "barbarian")):
        return str_v >= 13
    if any(k in c_low for k in ("bardo", "bard", "stregone", "sorcerer", "warlock")):
        return cha_v >= 13
    if any(k in c_low for k in ("chierico", "cleric", "druido", "druid")):
        return wis_v >= 13
    if any(k in c_low for k in ("guerriero", "fighter")):
        return str_v >= 13 or dex_v >= 13
    if any(k in c_low for k in ("monaco", "monk", "ranger")):
        return dex_v >= 13 and wis_v >= 13
    if any(k in c_low for k in ("paladino", "paladin")):
        return str_v >= 13 and cha_v >= 13
    if any(k in c_low for k in ("ladro", "rogue")):
        return dex_v >= 13
    if any(k in c_low for k in ("mago", "wizard", "artefice", "artificer")):
        return int_v >= 13
    return True


def check_multiclass_prerequisites(character_or_dict: Any, target_class: str) -> tuple:
    """
    Verifica i prerequisiti di Multiclasse D&D 5e (PHB p. 163):
    Per qualificarsi in una nuova classe, il personaggio deve soddisfare i prerequisiti
    di punteggio di caratteristica sia per la classe attuale sia per la nuova classe.
    Ritorna: (ok: bool, messaggio: str)
    """
    if isinstance(character_or_dict, dict):
        attrs = character_or_dict.get("attributes", {})
        cur_classes = list((character_or_dict.get("classes") or {}).keys())
        if not cur_classes and character_or_dict.get("char_class"):
            cur_classes = [character_or_dict["char_class"]]
    else:
        attrs = getattr(character_or_dict, "attributes", {})
        cur_classes = list((getattr(character_or_dict, "classes", None) or {}).keys())
        if not cur_classes and getattr(character_or_dict, "char_class", ""):
            cur_classes = [getattr(character_or_dict, "char_class")]

    target_norm = str(target_class or "").strip()
    # Se sta salendo di livello in una classe che possiede già, non serve il controllo multiclasse
    if any(target_norm.lower() == str(c).strip().lower() for c in cur_classes):
        return True, "Avanzamento nella classe già posseduta."

    for existing_cls in cur_classes:
        if not check_class_multiclass_prereq(existing_cls, attrs):
            return False, f"Prerequisiti di caratteristica (min 13) non soddisfatti per la classe attuale '{existing_cls}' (PHB p. 163)."

    if not check_class_multiclass_prereq(target_norm, attrs):
        return False, f"Prerequisiti di caratteristica (min 13) non soddisfatti per la nuova classe '{target_norm}' (PHB p. 163)."

    return True, "Prerequisiti Multiclasse soddisfatti."


def filter_non_stacking_multiclass_features(character_or_dict: Any, new_features: List[str]) -> Tuple[List[str], List[str]]:
    """
    PHB p. 164 Regole Multiclasse di non-cumulabilità:
    - Attacco Extra (base): non si somma tra due classi diverse (solo Guerriero 11/20 sblocca 3°/4° attacco).
    - Difesa Senza Armatura: se già posseduta (Barbaro o Monaco), una seconda fonte non sostituisce la prima.
    - Incanalare Divinità: non aggiunge usi extra rispetto al massimo singolo (nota informativa).
    Ritorna: (filtered_features, skipped_notes)
    """
    is_d = isinstance(character_or_dict, dict)
    raw_txt = (character_or_dict.get("features", "") if is_d else getattr(character_or_dict, "features", "")) or ""
    flist = (character_or_dict.get("features_list", []) if is_d else getattr(character_or_dict, "features_list", [])) or []
    blob = (str(raw_txt) + " " + " ".join(str(x.get("name", "")) for x in flist if isinstance(x, dict))).lower()

    has_extra_attack = ("attacco extra" in blob or "extra attack" in blob)
    has_unarmored = ("difesa senza armatura" in blob or "unarmored defense" in blob)

    kept: List[str] = []
    notes: List[str] = []
    for fname in (new_features or []):
        f_low = str(fname or "").lower()
        is_upgraded_fighter_ea = any(k in f_low for k in ("(2)", "(3)", "2 attacchi extra", "3 attacchi extra", "three attacks", "four attacks"))
        if ("attacco extra" in f_low or "extra attack" in f_low) and has_extra_attack and not is_upgraded_fighter_ea:
            notes.append(f"{fname} (Già posseduto da altra classe — non si somma, PHB p. 164)")
            continue
        if ("difesa senza armatura" in f_low or "unarmored defense" in f_low) and has_unarmored:
            notes.append(f"{fname} (Già posseduta — non cumulabile in multiclasse, PHB p. 164)")
            continue
        kept.append(fname)
    return kept, notes


def calculate_pact_magic_slots(classes_dict: Dict[str, int]) -> Dict[str, int]:
    """Calcola separatamente gli slot di Magia del Patto del Warlock (ricarica a Riposo Breve, PHB p. 106/164)."""
    warlock_level = 0
    for cls_name, lvl in (classes_dict or {}).items():
        if "warlock" in str(cls_name or "").strip().lower():
            warlock_level += max(0, int(lvl or 0))
    if warlock_level <= 0:
        return {"max": 0, "current": 0, "level": 0}
    pact_slot_lvl = min(5, (warlock_level + 1) // 2)
    pact_count = 1 if warlock_level == 1 else (2 if warlock_level <= 10 else (3 if warlock_level <= 16 else 4))
    return {"max": pact_count, "current": pact_count, "level": pact_slot_lvl}


def calculate_multiclass_spell_slots(classes_dict: Dict[str, int], subclass_str: str = "", include_pact: bool = False) -> Dict[str, Dict[str, int]]:
    """
    Calcola gli slot incantesimo tradizionali (Incantesimi / Riposo Lungo) per un personaggio
    secondo le regole D&D 5e RAW (PHB p. 164-165), mantenendo separata la Magia del Patto Warlock.
    """
    eff_caster_level = 0
    sub_low = str(subclass_str or "").lower()

    for cls_name, lvl in (classes_dict or {}).items():
        c_low = str(cls_name).strip().lower()
        c_lvl = max(0, int(lvl or 0))
        if c_lvl <= 0 or "warlock" in c_low:
            continue
        if any(k in c_low for k in ("bardo", "bard", "chierico", "cleric", "druido", "druid", "mago", "wizard", "stregone", "sorcerer")):
            eff_caster_level += c_lvl
        elif any(k in c_low for k in ("paladino", "paladin", "ranger")):
            # In singola classe Paladino/Ranger ottengono incantesimi dal liv. 2; in multiclasse contano metà per difetto
            if len(classes_dict) == 1 and c_lvl == 1:
                eff_caster_level += 0
            else:
                eff_caster_level += (c_lvl // 2)
        elif any(k in c_low for k in ("artefice", "artificer")):
            eff_caster_level += ((c_lvl + 1) // 2)
        elif any(k in c_low for k in ("guerriero", "fighter", "ladro", "rogue")):
            if any(k in sub_low for k in ("cavaliere mistico", "eldritch knight", "mistificatore arcano", "arcane trickster")):
                eff_caster_level += (c_lvl // 3)

    eff_caster_level = min(20, eff_caster_level)
    base_slots = MULTICLASS_SPELL_SLOTS_TABLE.get(eff_caster_level, {})

    result = {}
    for s_lvl in range(1, 10):
        max_s = int(base_slots.get(s_lvl, 0))
        result[str(s_lvl)] = {"max": max_s, "current": max_s}

    if include_pact:
        pact = calculate_pact_magic_slots(classes_dict)
        if pact["max"] > 0 and str(pact["level"]) in result:
            result[str(pact["level"])]["max"] += pact["max"]
            result[str(pact["level"])]["current"] += pact["max"]

    return result


# Tabella Competenze Iniziali vs Multiclasse (PHB p. 45-119, p. 164)
_CLASS_START_PROFS = {
    "barbar": {"armor": ["light", "medium", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "bard": {"armor": ["light"], "weapons": ["simple", "hand crossbow", "longsword", "rapier", "shortsword"], "tools": ["Strumento Musicale"]},
    "chieric": {"armor": ["light", "medium", "shields"], "weapons": ["simple"], "tools": []},
    "cleric": {"armor": ["light", "medium", "shields"], "weapons": ["simple"], "tools": []},
    "druid": {"armor": ["light", "medium", "shields"], "weapons": ["club", "dagger", "dart", "javelin", "mace", "quarterstaff", "scimitar", "sickle", "sling", "spear"], "tools": ["Borsa da Erborista"]},
    "guerrier": {"armor": ["light", "medium", "heavy", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "fighter": {"armor": ["light", "medium", "heavy", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "monac": {"armor": [], "weapons": ["simple", "shortsword"], "tools": ["Strumento Artigiano o Musicale"]},
    "monk": {"armor": [], "weapons": ["simple", "shortsword"], "tools": ["Strumento Artigiano o Musicale"]},
    "paladin": {"armor": ["light", "medium", "heavy", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "ranger": {"armor": ["light", "medium", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "ladr": {"armor": ["light"], "weapons": ["simple", "hand crossbow", "longsword", "rapier", "shortsword"], "tools": ["Arnesi da Scasso"]},
    "rogue": {"armor": ["light"], "weapons": ["simple", "hand crossbow", "longsword", "rapier", "shortsword"], "tools": ["Arnesi da Scasso"]},
    "stregon": {"armor": [], "weapons": ["dagger", "dart", "sling", "quarterstaff", "light crossbow"], "tools": []},
    "sorcerer": {"armor": [], "weapons": ["dagger", "dart", "sling", "quarterstaff", "light crossbow"], "tools": []},
    "warlock": {"armor": ["light"], "weapons": ["simple"], "tools": []},
    "mag": {"armor": [], "weapons": ["dagger", "dart", "sling", "quarterstaff", "light crossbow"], "tools": []},
    "wizard": {"armor": [], "weapons": ["dagger", "dart", "sling", "quarterstaff", "light crossbow"], "tools": []},
    "artef": {"armor": ["light", "medium", "shields"], "weapons": ["simple"], "tools": ["Arnesi da Scasso", "Arnesi da Inventore"]},
    "artificer": {"armor": ["light", "medium", "shields"], "weapons": ["simple"], "tools": ["Arnesi da Scasso", "Arnesi da Inventore"]},
}

_CLASS_MULTICLASS_PROFS = {
    "barbar": {"armor": ["shields"], "weapons": ["simple", "martial"], "tools": []},
    "bard": {"armor": ["light"], "weapons": [], "tools": ["Strumento Musicale"]},
    "chieric": {"armor": ["light", "medium", "shields"], "weapons": [], "tools": []},
    "cleric": {"armor": ["light", "medium", "shields"], "weapons": [], "tools": []},
    "druid": {"armor": ["light", "medium", "shields"], "weapons": [], "tools": []},
    "guerrier": {"armor": ["light", "medium", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "fighter": {"armor": ["light", "medium", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "monac": {"armor": [], "weapons": ["simple", "shortsword"], "tools": []},
    "monk": {"armor": [], "weapons": ["simple", "shortsword"], "tools": []},
    "paladin": {"armor": ["light", "medium", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "ranger": {"armor": ["light", "medium", "shields"], "weapons": ["simple", "martial"], "tools": []},
    "ladr": {"armor": ["light"], "weapons": [], "tools": ["Arnesi da Scasso"]},
    "rogue": {"armor": ["light"], "weapons": [], "tools": ["Arnesi da Scasso"]},
    "warlock": {"armor": ["light"], "weapons": ["simple"], "tools": []},
    "artef": {"armor": ["light", "medium", "shields"], "weapons": [], "tools": ["Arnesi da Scasso"]},
    "artificer": {"armor": ["light", "medium", "shields"], "weapons": [], "tools": ["Arnesi da Scasso"]},
}


_SUBRACE_PREVIEW_BLOCK_RE = re.compile(
    r"🌿\s*(?:Sottorazze\s*&\s*Varianti|Subraces\s*&\s*Variants):[\s\S]*?(?=\n\n(?:Tratti classe:|Class Features:|---)|\Z)",
    re.IGNORECASE,
)

_CLASS_PREVIEW_BLOCK_RE = re.compile(
    r"🔮\s*(?:Archetipi\s+Futuri\s*\(Sottoclassi\)|Future\s+Archetypes\s*\(Subclasses\)):[\s\S]*?(?=\n\n(?:Tratti classe:|Class Features:|---)|\Z)",
    re.IGNORECASE,
)

_EXPLICIT_RAGE_NAMES = frozenset({
    "ira",
    "rage",
    "ira (rage)",
    "ira barbarica",
    "barbarian rage",
    "furia barbarica",
})

_EXPLICIT_RAGE_TEXT_RE = re.compile(
    r"\b(?:ira\s+barbarica|barbarian\s+rage)\b",
    re.IGNORECASE,
)

_WEAPON_MASTER_RE = re.compile(
    r"(?:(?<!great\s)(?<!polearm\s)\bweapon\s+master\b|\bmaestro\s+d(?:'|elle\s+)armi(?!\s+(?:possenti|astate|su\s+asta))\b)",
    re.IGNORECASE,
)

# Canonical bilingual PHB 2014 weapons: ordered longest/most specific first.
# Tuples of (canonical_key, category, tuple_of_aliases).
_CANONICAL_WEAPONS_TABLE: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    # Special
    ("unarmed", "simple", ("colpo senz'armi", "attacco senz'armi", "senz'armi", "unarmed strike", "unarmed")),
    ("improvised", "improvised", ("arma improvvisata", "improvvisat", "improvised weapon", "improvised")),
    # Martial melee (specific first)
    ("greatsword", "martial", ("spada a due mani", "spadone", "greatsword")),
    ("longsword", "martial", ("spada lunga", "longsword", "spada del sole", "sun blade", "moonblade", "blackrazor", "vendicatrice sacra", "holy avenger", "vorpal", "defender", "difensore")),
    ("shortsword", "martial", ("spada corta", "spade corte", "shortsword")),
    ("greataxe", "martial", ("ascia bipenne", "bipenne", "greataxe", "asce bipenni")),
    ("battleaxe", "martial", ("ascia da battaglia", "battleaxe", "asce da battaglia")),
    ("warhammer", "martial", ("martello da guerra", "warhammer", "whelm", "dwarven thrower", "lancianano")),
    ("war pick", "martial", ("piccone da guerra", "war pick")),
    ("morningstar", "martial", ("stella del mattino", "morningstar")),
    ("flail", "martial", ("mazzafrusto", "mazzeranga", "correggiato", "flail")),
    ("halberd", "martial", ("alabarda", "halberd")),
    ("glaive", "martial", ("falcione", "giusarma", "glaive")),
    ("lance", "martial", ("lancia da cavaliere", "lance")),
    ("pike", "martial", ("picca", "pike")),
    ("maul", "martial", ("maglio", "maul", "hammer of thunderbolts")),
    ("rapier", "martial", ("stocco", "rapier")),
    ("scimitar", "martial", ("scimitarra", "scimitar", "scimitarre")),
    ("trident", "martial", ("tridente", "trident", "wave")),
    ("whip", "martial", ("frusta", "whip")),
    # Martial ranged
    ("hand crossbow", "martial", ("balestra a mano", "hand crossbow")),
    ("heavy crossbow", "martial", ("balestra pesante", "heavy crossbow")),
    ("longbow", "martial", ("arco lungo", "longbow", "oathbow")),
    ("blowgun", "martial", ("cerbottana", "blowgun")),
    ("net", "martial", ("rete", "net")),
    # Simple melee (specific first)
    ("greatclub", "simple", ("randello pesante", "randello grande", "clava pesante", "greatclub")),
    ("handaxe", "simple", ("ascia da lancio", "asce da lancio", "ascia da mano", "ascia leggera", "accetta", "handaxe")),
    ("light hammer", "simple", ("martello leggero", "martelli leggeri", "light hammer")),
    ("quarterstaff", "simple", ("bastone ferrato", "quarterstaff")),
    ("club", "simple", ("randello", "clava", "club")),
    ("dagger", "simple", ("pugnale", "pugnali", "dagger")),
    ("javelin", "simple", ("giavellotto", "giavellotti", "javelin")),
    ("mace", "simple", ("mazza da guerra", "mazza", "mace")),
    ("sickle", "simple", ("falcetto", "sickle")),
    ("spear", "simple", ("lancia", "lance corte", "spear")),
    # Simple ranged
    ("light crossbow", "simple", ("balestra leggera", "light crossbow")),
    ("shortbow", "simple", ("arco corto", "shortbow")),
    ("sling", "simple", ("fionda", "sling")),
    ("dart", "simple", ("dardo", "dardi", "dart")),
)


def canonicalize_weapon_key(weapon_name: str, weapon_props: Optional[List[str]] = None) -> Tuple[Optional[str], str]:
    """
    Risolve nome/proprietà di un'arma (IT/EN) in (chiave_canonica_PHB, categoria).
    categoria in {'simple', 'martial', 'improvised', 'unknown'}.
    """
    w_low = str(weapon_name or "").strip().lower()
    if w_low:
        for canon_key, cat, aliases in _CANONICAL_WEAPONS_TABLE:
            for alias in aliases:
                if alias in w_low:
                    return canon_key, cat
        # Fallback for generic 'ascia' / 'axe' (PHB Handaxe when not Battleaxe/Greataxe)
        if re.search(r"\b(?:ascia|asce|axe|axes)\b", w_low):
            return "handaxe", "simple"
        # Fallback for generic 'spada' / 'sword' -> Longsword (martial) unless specified
        if re.search(r"\b(?:spada|sword)\b", w_low):
            return "longsword", "martial"
    props_blob = " ".join(str(p or "").lower() for p in (weapon_props or []))
    if any(k in props_blob for k in ("marzial", "martial", "da guerra")):
        return None, "martial"
    if any(k in props_blob for k in ("semplic", "simple")):
        return None, "simple"
    return None, "unknown"


def _extract_weapon_master_profs(text_sources: List[str]) -> Tuple[bool, List[str]]:
    """
    Riconosce il talento Weapon Master / Maestro d'Armi evitando falsi positivi
    con Great Weapon Master (Maestro d'Armi Possenti) e Polearm Master (Maestro delle Armi su Asta).
    Ritorna (has_weapon_master, specific_weapon_keys).
    """
    found = False
    specific: List[str] = []
    for raw in text_sources:
        s = str(raw or "")
        if not s:
            continue
        for m in _WEAPON_MASTER_RE.finditer(s):
            found = True
            tail = s[m.end():m.end() + 140]
            m_paren = re.match(r"\s*\(([^)]+)\)", tail)
            if m_paren:
                inner = m_paren.group(1).strip()
                parts = re.split(r"[,;/]|\be\b|\band\b", inner, flags=re.IGNORECASE)
                for part in parts:
                    p_clean = part.strip().lower()
                    if not p_clean or p_clean in ("weapon master", "maestro d'armi", "maestro delle armi"):
                        continue
                    c_key, _ = canonicalize_weapon_key(p_clean)
                    if c_key and c_key not in specific:
                        specific.append(c_key)
    return found, specific


def has_dwarven_toughness(char_or_dict: Any) -> bool:
    """
    Verifica se il personaggio possiede Tenacia Nanica / Dwarven Toughness (+1 PF max/livello, PHB p. 20).
    Gestisce sia personaggi moderni con `subrace` esplicita sia personaggi legacy senza `subrace`,
    evitando falsi positivi causati dal testo catalogo 'Sottorazze & Varianti' di RACES['Nano']['desc'].
    """
    def _g(k, default=None):
        if isinstance(char_or_dict, dict):
            return char_or_dict.get(k, default)
        return getattr(char_or_dict, k, default)

    subrace_low = str(_g("subrace", "") or "").strip().lower()
    race_low = str(_g("race", "") or "").strip().lower()

    if subrace_low:
        if "colline" in subrace_low or "hill" in subrace_low:
            return True
        if any(k in subrace_low for k in ("montagn", "mountain", "duergar", "grigio", "gray", "grey")):
            return False
        # Any other explicit subrace cannot implicitly be Hill Dwarf
        return False

    if "colline" in race_low or "hill dwarf" in race_low or ("hill" in race_low and ("nano" in race_low or "dwarf" in race_low)):
        return True
    if any(k in race_low for k in ("montagn", "mountain", "duergar")):
        return False

    # Legacy fallback when subrace is empty
    dt_keys = ("tenacia nanica", "robustezza nanica", "dwarven toughness")
    traits = _g("traits", []) or []
    if isinstance(traits, (list, tuple, set)):
        for t in traits:
            t_low = str(t or "").lower()
            if any(k in t_low for k in dt_keys):
                return True

    feats_raw = str(_g("features", "") or "")
    if feats_raw:
        stripped = _SUBRACE_PREVIEW_BLOCK_RE.sub("", feats_raw).lower()
        if any(k in stripped for k in dt_keys):
            return True

    flist = _g("features_list", []) or []
    if isinstance(flist, list) and flist:
        fl_texts = []
        for entry in flist:
            if isinstance(entry, dict):
                fl_texts.append(f"{entry.get('name', '')} {entry.get('desc', '')}".lower())
            else:
                fl_texts.append(str(entry or "").lower())
        has_catalog_preview = any("nano delle montagne (+2" in t or "mountain dwarf (+2" in t for t in fl_texts)
        for t in fl_texts:
            if has_catalog_preview and ("nano delle colline (+1 saggezza" in t or "hill dwarf (+1 wisdom" in t):
                continue
            if any(k in t for k in dt_keys):
                return True

    return False


def compute_barbarian_rage_max_for_level(barb_lvl: int) -> int:
    """Ritorna il numero massimo di usi di Ira Barbarica per livello da Barbaro (PHB p. 48)."""
    try:
        lvl = int(barb_lvl or 0)
    except (ValueError, TypeError):
        return 0
    if lvl <= 0:
        return 0
    if lvl >= 20:
        return 99
    if lvl >= 17:
        return 6
    if lvl >= 12:
        return 5
    if lvl >= 6:
        return 4
    if lvl >= 3:
        return 3
    return 2


def has_explicit_rage_feature(char_or_dict: Any) -> bool:
    """Verifica se un personaggio possiede Ira Barbarica (livello Barbaro o privilegio esplicito)."""
    from common.dnd5e_tables import entity_get_class_level, _extract_attr_or_key

    if entity_get_class_level(char_or_dict, "barbar", "barbarian") >= 1:
        return True

    def _check_named_entries(entries: Any) -> bool:
        if not isinstance(entries, (list, tuple, set)):
            return False
        for item in entries:
            if isinstance(item, dict):
                nm = str(item.get("name", "") or "").strip().lower()
                if nm in _EXPLICIT_RAGE_NAMES or _EXPLICIT_RAGE_TEXT_RE.search(nm):
                    return True
                desc = str(item.get("desc", "") or "").strip()
                if desc and _EXPLICIT_RAGE_TEXT_RE.search(desc):
                    return True
            else:
                s_val = str(item or "").strip().lower()
                if s_val in _EXPLICIT_RAGE_NAMES or _EXPLICIT_RAGE_TEXT_RE.search(s_val):
                    return True
        return False

    if _check_named_entries(_extract_attr_or_key(char_or_dict, "custom_resources", None)):
        return True
    if _check_named_entries(_extract_attr_or_key(char_or_dict, "features_list", None)):
        return True
    if _check_named_entries(_extract_attr_or_key(char_or_dict, "traits", None)):
        return True
    if _check_named_entries(_extract_attr_or_key(char_or_dict, "feats", None)):
        return True

    feats_raw = str(_extract_attr_or_key(char_or_dict, "features", "") or "")
    if feats_raw:
        stripped = _CLASS_PREVIEW_BLOCK_RE.sub("", feats_raw)
        if _EXPLICIT_RAGE_TEXT_RE.search(stripped):
            return True
    return False


def compute_barbarian_rage_max(char_or_dict: Any) -> int:
    """Calcola gli usi massimi di Ira per Barbaro (o risorsa esplicita alternativa); 0 per tutti gli altri."""
    from common.dnd5e_tables import entity_get_class_level, _extract_attr_or_key

    barb_lvl = entity_get_class_level(char_or_dict, "barbar", "barbarian")
    if barb_lvl > 0:
        return compute_barbarian_rage_max_for_level(barb_lvl)
    if has_explicit_rage_feature(char_or_dict):
        cr = _extract_attr_or_key(char_or_dict, "class_resources", None)
        if isinstance(cr, dict):
            try:
                rm = int(cr.get("rage_max") or 0)
            except (ValueError, TypeError):
                rm = 0
            if rm > 0:
                return rm
        cust = _extract_attr_or_key(char_or_dict, "custom_resources", None)
        if isinstance(cust, list):
            for item in cust:
                if isinstance(item, dict):
                    nm = str(item.get("name", "") or "").strip().lower()
                    if nm in _EXPLICIT_RAGE_NAMES or _EXPLICIT_RAGE_TEXT_RE.search(nm):
                        try:
                            cm = int(item.get("max") or 0)
                        except (ValueError, TypeError):
                            cm = 0
                        if cm > 0:
                            return cm
        return 2
    return 0


def get_arcane_recovery_wizard_level(char_or_dict: Any) -> int:
    """Ritorna il livello da Mago valido per Recupero Arcano (PHB p. 115), altrimenti 0."""
    from common.dnd5e_tables import entity_get_class_level
    return int(entity_get_class_level(char_or_dict, "mago", "wizard") or 0)


def has_arcane_recovery(char_or_dict: Any) -> bool:
    """True solo se il personaggio possiede almeno 1 livello da Mago."""
    return get_arcane_recovery_wizard_level(char_or_dict) >= 1


def get_natural_recovery_druid_level(char_or_dict: Any) -> int:
    """Ritorna il livello da Druido valido per Recupero Naturale (Circolo della Terra Lv 2+, PHB p. 68), altrimenti 0."""
    from common.dnd5e_tables import entity_get_class_level, _extract_attr_or_key

    dr_lvl = int(entity_get_class_level(char_or_dict, "druido", "druid") or 0)
    if dr_lvl < 2:
        return 0

    subclasses = _extract_attr_or_key(char_or_dict, "subclasses", None)
    if isinstance(subclasses, dict):
        for ck, cv in subclasses.items():
            c_low = str(ck or "").lower()
            if "druido" in c_low or "druid" in c_low:
                sv_low = str(cv or "").strip().lower()
                if sv_low:
                    return dr_lvl if ("terra" in sv_low or "land" in sv_low) else 0

    subclass_low = str(_extract_attr_or_key(char_or_dict, "subclass", "") or "").strip().lower()
    if subclass_low:
        if "terra" in subclass_low or "land" in subclass_low:
            return dr_lvl
        return 0

    # Legacy fallback when both subclasses['Druido'] and subclass are empty.
    nr_keys = ("circolo della terra", "circle of the land", "recupero naturale", "natural recovery")

    cust = _extract_attr_or_key(char_or_dict, "custom_resources", None)
    if isinstance(cust, list):
        for item in cust:
            if isinstance(item, dict):
                nm = str(item.get("name", "") or "").strip().lower()
                if nm in ("recupero naturale", "natural recovery"):
                    return dr_lvl

    traits = _extract_attr_or_key(char_or_dict, "traits", None)
    if isinstance(traits, (list, tuple, set)):
        for t in traits:
            t_low = str(t or "").lower()
            if any(k in t_low for k in nr_keys):
                return dr_lvl

    feats_raw = str(_extract_attr_or_key(char_or_dict, "features", "") or "")
    if feats_raw:
        stripped = _CLASS_PREVIEW_BLOCK_RE.sub("", feats_raw).lower()
        if any(k in stripped for k in nr_keys):
            return dr_lvl

    flist = _extract_attr_or_key(char_or_dict, "features_list", None)
    if isinstance(flist, list) and flist:
        fl_texts = []
        for entry in flist:
            if isinstance(entry, dict):
                fl_texts.append(f"{entry.get('name', '')} {entry.get('desc', '')}".lower())
            else:
                fl_texts.append(str(entry or "").lower())
        has_catalog_preview = any("circolo della luna (" in t or "circle of the moon (" in t for t in fl_texts)
        for t in fl_texts:
            if has_catalog_preview and ("circolo della terra (" in t or "circle of the land (" in t):
                continue
            if any(k in t for k in nr_keys):
                return dr_lvl

    return 0


def has_natural_recovery(char_or_dict: Any) -> bool:
    """True solo per Druido del Circolo della Terra Lv 2+."""
    return get_natural_recovery_druid_level(char_or_dict) >= 2


def compute_character_proficiencies(char_or_dict: Any) -> Dict[str, list]:
    """Calcola competenze in armature, armi e strumenti (Classe iniziale, Multiclasse PHB p.164, Sottoclasse, Razza, Talenti)."""
    def _g(k, default=None):
        if isinstance(char_or_dict, dict):
            return char_or_dict.get(k, default)
        return getattr(char_or_dict, k, default)

    armor = set()
    weapons = set()
    tools = []

    classes = _g("classes", {})
    if not isinstance(classes, dict) or not classes:
        cls_primary = str(_g("char_class", "") or "").split("/")[0].strip()
        classes = {cls_primary: int(_g("level", 1) or 1)} if cls_primary else {}

    for idx, cls_name in enumerate(classes.keys()):
        c_low = str(cls_name or "").lower()
        table = _CLASS_START_PROFS if idx == 0 else _CLASS_MULTICLASS_PROFS
        for key, profs in table.items():
            if key in c_low:
                armor.update(profs["armor"])
                weapons.update(profs["weapons"])
                for tl in profs["tools"]:
                    if tl not in tools:
                        tools.append(tl)
                break

    sub_parts = [str(_g("subclass", "") or "")]
    subclasses_map = _g("subclasses", None)
    if isinstance(subclasses_map, dict):
        sub_parts.extend(str(v or "") for v in subclasses_map.values())
    sub_low = " ".join(sub_parts).lower()
    if any(k in sub_low for k in ("vita", "life", "tempesta", "tempest", "guerra", "war", "natura", "nature", "forgia", "forge", "ordine", "order")):
        armor.update(["light", "medium", "heavy"])
        if any(k in sub_low for k in ("tempesta", "tempest", "guerra", "war")):
            weapons.add("martial")
    if any(k in sub_low for k in ("valore", "valor", "collegio delle spade", "college of swords", "hexblade", "lama maledetta")):
        armor.update(["medium", "shields"])
        weapons.add("martial")
    if any(k in sub_low for k in ("fabbro da battaglia", "battle smith")):
        weapons.add("martial")
    if any(k in sub_low for k in ("cantore della lama", "bladesing")):
        armor.add("light")

    race_low = str(_g("race", "") or "").lower()
    subrace_low = str(_g("subrace", "") or "").lower()
    feat_txt_raw = str(_g("features", "") or "")
    feat_txt = " ".join(str(f.get("name", f) if isinstance(f, dict) else f).lower() for f in (_g("feats", []) or []))
    feat_txt += " " + feat_txt_raw.lower()
    if "nano" in race_low or "dwarf" in race_low:
        weapons.update(["battleaxe", "handaxe", "light hammer", "warhammer"])
        if "montagn" in race_low or "mountain" in race_low or "montagn" in subrace_low or "mountain" in subrace_low:
            armor.update(["light", "medium"])
    is_half_elf = ("mezzelf" in race_low or "half-elf" in race_low or "half elf" in race_low)
    has_elf_weapon_training = any(k in feat_txt for k in ("armi elfiche", "elf weapon training", "elven weapon training"))
    if ("elf" in race_low or "drow" in race_low) and (not is_half_elf or has_elf_weapon_training):
        if "drow" in race_low or "drow" in subrace_low or "oscuro" in subrace_low:
            weapons.update(["rapier", "shortsword", "hand crossbow"])
        else:
            weapons.update(["longsword", "shortsword", "shortbow", "longbow"])
    if "githyanki" in race_low:
        weapons.update(["shortsword", "longsword", "greatsword"])
    if "hobgoblin" in race_low:
        armor.add("light")

    feats = _g("feats", []) or []
    feat_sources = [str(f.get("name", f) if isinstance(f, dict) else f) for f in feats]
    flist = _g("features_list", []) or []
    for f in flist:
        if isinstance(f, dict):
            feat_sources.append(f"{f.get('name', '')} {f.get('desc', '')}")
        else:
            feat_sources.append(str(f))
    if feat_txt_raw:
        feat_sources.append(feat_txt_raw)

    if "lightly armored" in feat_txt or "armature leggere" in feat_txt:
        armor.add("light")
    if "moderately armored" in feat_txt or "armature medie" in feat_txt:
        armor.update(["medium", "shields"])
    if "heavily armored" in feat_txt or "armature pesanti" in feat_txt:
        armor.add("heavy")
    has_wm, wm_weapons = _extract_weapon_master_profs(feat_sources)
    if has_wm:
        if wm_weapons:
            weapons.update(wm_weapons)
        else:
            weapons.update(["simple", "martial"])

    return {"armor": sorted(armor), "weapons": sorted(weapons), "tools": tools}


def consume_spell_or_pact_slot(sheet_or_char: Any, min_level: int, prefer_pact: bool = True) -> Tuple[bool, str]:
    """Consuma uno slot Incantesimo o Magia del Patto di livello >= min_level (PHB p. 164)."""
    lvl_req = max(1, min(9, int(min_level or 1)))
    is_dict = isinstance(sheet_or_char, dict)
    if (
        not is_dict
        and getattr(sheet_or_char, "spell_slots", None) is None
        and getattr(sheet_or_char, "pact_slots", None) is None
        and isinstance(getattr(sheet_or_char, "full_sheet", None), dict)
    ):
        sheet_or_char = sheet_or_char.full_sheet
        is_dict = True
    pact = sheet_or_char.get("pact_slots") if is_dict else getattr(sheet_or_char, "pact_slots", None)
    slots = sheet_or_char.get("spell_slots") if is_dict else getattr(sheet_or_char, "spell_slots", None)

    def _try_pact():
        if isinstance(pact, dict) and pact.get("current", 0) > 0 and pact.get("level", 0) >= lvl_req:
            pact["current"] -= 1
            return True, f"Slot Patto Warlock (Lv {pact['level']}°, rimasti {pact['current']}/{pact['max']})"
        return False, ""

    def _try_standard():
        if isinstance(slots, dict):
            for s_lvl in range(lvl_req, 10):
                s_key = str(s_lvl)
                s_info = slots.get(s_key)
                consumed = False
                rem = 0
                mx = 0
                if isinstance(s_info, dict) and s_info.get("current", 0) > 0:
                    s_info["current"] -= 1
                    rem = s_info["current"]
                    mx = s_info.get("max", 0)
                    consumed = True
                elif isinstance(s_info, list) and len(s_info) >= 2 and s_info[0] > 0:
                    s_info[0] -= 1
                    rem = s_info[0]
                    mx = s_info[1]
                    consumed = True
                if consumed:
                    flex = sheet_or_char.get("flexible_casting_slots") if is_dict else getattr(sheet_or_char, "flexible_casting_slots", None)
                    if isinstance(flex, dict) and s_key in flex:
                        new_t = min(max(0, int(flex.get(s_key, 0) or 0) - 1), max(0, int(rem)))
                        if new_t > 0:
                            flex[s_key] = new_t
                        else:
                            flex.pop(s_key, None)
                    return True, f"Slot Incantesimo {s_lvl}° livello (rimasti {rem}/{mx})"
        return False, ""

    if prefer_pact:
        ok, msg = _try_pact()
        if ok:
            return True, msg
        return _try_standard()
    else:
        ok, msg = _try_standard()
        if ok:
            return True, msg
        return _try_pact()


def restore_entity_rest_resources(entity_or_sheet: Any, rest_type: str = "short") -> List[str]:
    """
    Unifica il ripristino delle risorse di classe/incantesimi su Riposo Breve ("short")
    e Riposo Lungo ("long") per Player, Character o dizionari full_sheet (D&D 5e RAW).
    Restituisce la lista descrittiva delle risorse ripristinate.
    """
    if entity_or_sheet is None:
        return []

    is_dict = isinstance(entity_or_sheet, dict)
    obj = None if is_dict else entity_or_sheet
    if is_dict:
        sheet = entity_or_sheet
    elif isinstance(getattr(entity_or_sheet, "full_sheet", None), dict):
        sheet = entity_or_sheet.full_sheet
    elif hasattr(entity_or_sheet, "__dict__"):
        sheet = entity_or_sheet.__dict__
    else:
        sheet = None

    rest_norm = "long" if str(rest_type or "short").strip().lower() in ("long", "lungo", "complete") else "short"
    restored: List[str] = []

    from common.dnd5e_tables import entity_get_class_level
    src = obj if obj is not None else sheet
    fighter_lvl = entity_get_class_level(src, "guerriero", "fighter")
    barb_lvl = entity_get_class_level(src, "barbar", "barbarian")
    war_lvl = entity_get_class_level(src, "warlock")
    other_caster = any(
        entity_get_class_level(src, *keys) > 0
        for keys in (
            ("mago", "wizard"), ("chierico", "cleric"), ("stregone", "sorcerer"),
            ("bardo", "bard"), ("druido", "druid"), ("paladino", "paladin"),
            ("ranger",), ("artefice", "artificer"),
        )
    )

    as_max = 2 if fighter_lvl >= 17 else (1 if fighter_lvl >= 2 else 0)
    if sheet is not None:
        cr = sheet.get("class_resources")
        if not isinstance(cr, dict):
            cr = {}
            sheet["class_resources"] = cr
        cr["second_wind"] = True
        if fighter_lvl >= 2:
            cr["action_surge_max"] = as_max
            cr["action_surge_current"] = as_max
            cr["action_surge"] = True
            restored.append(f"Azione Furente ({as_max}/{as_max})")
        elif fighter_lvl == 1:
            cr["action_surge_max"] = 0
            cr["action_surge_current"] = 0
            cr["action_surge"] = False
        else:
            cr.setdefault("action_surge_max", 0)
            cr.setdefault("action_surge_current", 0)
            cr["action_surge"] = True

    _short_reset_flags = (
        "hexblade_curse_used", "fey_presence_used", "misty_escape_used",
        "entropic_ward_used", "illusory_self_used",
    )
    if obj is not None:
        obj.action_surge_used_this_turn = False
        obj.relentless_rage_uses = 0
        for _sf in _short_reset_flags:
            if hasattr(obj, _sf):
                setattr(obj, _sf, False)
        if hasattr(obj, "hexblade_curse_target"):
            obj.hexblade_curse_target = None
    if sheet is not None:
        if "relentless_rage_uses" in sheet:
            sheet["relentless_rage_uses"] = 0
        for _sf in _short_reset_flags:
            if _sf in sheet:
                sheet[_sf] = False
        if "hexblade_curse_target" in sheet:
            sheet["hexblade_curse_target"] = None

    # Warlock Pact Magic Slots (PHB p. 164): sempre a Riposo Breve e Lungo
    pact = sheet.get("pact_slots") if sheet is not None else None
    if isinstance(pact, dict) and int(pact.get("max", 0) or 0) > 0:
        pact_max = int(pact.get("max", 0) or 0)
        pact["current"] = pact_max
        if obj is not None:
            obj.pact_slots_max = pact_max
            obj.pact_slots_current = pact_max
            obj.pact_slot_level = int(pact.get("level", getattr(obj, "pact_slot_level", 0)) or 0)
        restored.append(f"Magia del Patto ({pact_max}/{pact_max})")
    elif (war_lvl > 0 or (sheet and "warlock" in str(sheet.get("char_class", "")).lower())) and not other_caster:
        slots = sheet.get("spell_slots") if sheet is not None else None
        if isinstance(slots, dict):
            for sl_lvl, sl_info in slots.items():
                try:
                    lvl_i = int(sl_lvl)
                except (ValueError, TypeError):
                    continue
                if lvl_i <= 5:
                    if isinstance(sl_info, dict) and int(sl_info.get("max", 0) or 0) > 0:
                        sl_info["current"] = int(sl_info.get("max", 0) or 0)
                    elif isinstance(sl_info, list) and len(sl_info) >= 2 and int(sl_info[1] or 0) > 0:
                        sl_info[0] = int(sl_info[1] or 0)

    # Dadi di Superiorità (Battle Master: ricarica a Riposo Breve/Lungo)
    sup_max = int((sheet or {}).get("superiority_dice_max", 0) or 0)
    if sup_max > 0:
        sheet["superiority_dice_current"] = sup_max
        if obj is not None and hasattr(obj, "superiority_dice_current"):
            obj.superiority_dice_current = sup_max
        restored.append(f"Dadi di Superiorità ({sup_max}/{sup_max})")

    # Risorse personalizzate (short reset su Short Rest; tutte su Long Rest)
    res_list = sheet.get("custom_resources") if sheet is not None else None
    if isinstance(res_list, list):
        for res_item in res_list:
            if not isinstance(res_item, dict):
                continue
            r_name = str(res_item.get("name", "") or "")
            r_low = r_name.lower()
            if as_max > 0 and any(k in r_low for k in ("azione impetuosa", "azione furente", "action surge")):
                res_item["max"] = max(int(res_item.get("max", 1) or 1), as_max)
            rst = str(res_item.get("reset_on", "long") or "long").strip().lower()
            if rest_norm == "long" or rst in ("short", "breve", "both"):
                r_max = int(res_item.get("max", 0) or 0)
                res_item["current"] = r_max
                restored.append(f"{r_name or 'Risorsa'} ({r_max}/{r_max})")

    if rest_norm == "long":
        if sheet is not None:
            cr = sheet.get("class_resources")
            if isinstance(cr, dict):
                src_entity = obj if obj is not None else sheet
                if barb_lvl > 0:
                    max_rage = compute_barbarian_rage_max_for_level(barb_lvl)
                elif has_explicit_rage_feature(src_entity):
                    max_rage = compute_barbarian_rage_max(src_entity)
                else:
                    max_rage = 0
                cr["rage_max"] = max_rage
                cr["rage_current"] = max_rage
                if max_rage > 0:
                    restored.append(f"Ira Barbarica ({max_rage}/{max_rage})")

            slots = sheet.get("spell_slots")
            if isinstance(slots, dict):
                for sl_data in slots.values():
                    if isinstance(sl_data, dict):
                        sl_data["current"] = int(sl_data.get("max", 0) or 0)
                    elif isinstance(sl_data, list) and len(sl_data) >= 2:
                        sl_data[0] = int(sl_data[1] or 0)
            sheet["flexible_casting_slots"] = {}
            if obj is not None and hasattr(obj, "flexible_casting_slots"):
                obj.flexible_casting_slots = {}

            sp_sorc_max = int(sheet.get("sorcery_points_max", 0) or 0)
            if sp_sorc_max > 0:
                sheet["sorcery_points_current"] = sp_sorc_max
                if obj is not None and hasattr(obj, "sorcery_points_current"):
                    obj.sorcery_points_current = sp_sorc_max
                restored.append(f"Punti Stregoneria ({sp_sorc_max}/{sp_sorc_max})")

            sp_opt_max = int(sheet.get("spell_points_max", 0) or 0)
            if sp_opt_max > 0:
                sheet["spell_points_current"] = sp_opt_max
                if obj is not None and hasattr(obj, "spell_points_current"):
                    obj.spell_points_current = sp_opt_max

            if fighter_lvl >= 9:
                ind_max = 3 if fighter_lvl >= 17 else (2 if fighter_lvl >= 13 else 1)
                sheet["indomitable_uses"] = ind_max
                if obj is not None:
                    obj.indomitable_uses = ind_max

            ma = sheet.get("mystic_arcanum")
            if isinstance(ma, dict):
                for k in list(ma.keys()):
                    ma[k] = True

            if "cleave_used" in sheet or (obj is not None and hasattr(obj, "cleave_used")):
                sheet["cleave_used"] = False
                if obj is not None:
                    obj.cleave_used = False
            if "relentless_endurance_used" in sheet or (obj is not None and hasattr(obj, "relentless_endurance_used")):
                sheet["relentless_endurance_used"] = False
                if obj is not None:
                    obj.relentless_endurance_used = False
            if "arcane_recovery_used" in sheet or (obj is not None and hasattr(obj, "arcane_recovery_used")):
                sheet["arcane_recovery_used"] = False
                if obj is not None:
                    obj.arcane_recovery_used = False
            if "natural_recovery_used" in sheet or (obj is not None and hasattr(obj, "natural_recovery_used")):
                sheet["natural_recovery_used"] = False
                if obj is not None:
                    obj.natural_recovery_used = False
            if "benign_transposition_used" in sheet or (obj is not None and hasattr(obj, "benign_transposition_used")):
                sheet["benign_transposition_used"] = False
                if obj is not None:
                    obj.benign_transposition_used = False

    return restored


def compute_carried_weight_from_sheet(sheet: dict, backpack_dropped: bool = False) -> float:
    """Calcola il peso totale trasportato (lbs) da una scheda personaggio 5e.
    Regole 5e RAW:
    - 50 monete = 1 lb.
    - container == "equipped": grava sempre sul PG.
    - container == "backpack": grava solo se backpack_dropped == False.
    - container in ("bag_of_holding", "haversack", "mount"): non grava sul PG.
    """
    if not isinstance(sheet, dict):
        return 0.0

    total = 0.0
    currency = sheet.get("currency")
    has_currency_coins = False
    if isinstance(currency, dict):
        coin_count = 0
        for v in currency.values():
            try:
                val = max(0, int(v))
                coin_count += val
            except (ValueError, TypeError):
                pass
        has_currency_coins = coin_count > 0
        total += round(coin_count / 50.0, 2)

    dropped = bool(backpack_dropped or sheet.get("backpack_dropped", False))
    for item in (sheet.get("inventory_grid") or []):
        if not item or not isinstance(item, dict):
            continue
        if item.get("_coins_synced") and has_currency_coins:
            continue
        try:
            w = float(item.get("weight", 0.0) or 0.0)
            if w <= 0.0 and item.get("name"):
                from common.starter_equipment import lookup_standard_weight
                w = lookup_standard_weight(item.get("name", ""))
            qty = int(item.get("qty", 1) or 1)
            item_weight = w * qty
        except (ValueError, TypeError):
            continue

        c = item.get("container")
        if not c:
            itype = str(item.get("type", "")).strip().lower()
            c = "equipped" if itype in ("arma", "armatura", "scudo", "weapon", "armor", "shield") else "backpack"

        if c == "equipped":
            total += item_weight
        elif c == "backpack":
            if not dropped:
                total += item_weight
        elif c in ("bag_of_holding", "haversack", "mount"):
            pass
        else:
            if not dropped:
                total += item_weight

    return round(total, 2)


CLASS_HIT_DICE_STR_MAP: Dict[str, str] = {
    "barbaro": "d12", "barbarian": "d12",
    "guerriero": "d10", "fighter": "d10",
    "paladino": "d10", "paladin": "d10",
    "ranger": "d10",
    "bardo": "d8", "bard": "d8",
    "chierico": "d8", "cleric": "d8",
    "druido": "d8", "druid": "d8",
    "monaco": "d8", "monk": "d8",
    "ladro": "d8", "rogue": "d8",
    "warlock": "d8",
    "artefice": "d8", "artificer": "d8",
    "mago": "d6", "wizard": "d6",
    "stregone": "d6", "sorcerer": "d6",
}


def get_class_hit_die_str(class_name: str, default: str = "d8") -> str:
    """Restituisce il tipo di Dado Vita ('d12', 'd10', 'd8', 'd6') associato a una classe 5e."""
    low = str(class_name or "").strip().lower()
    if low in CLASS_HIT_DICE_STR_MAP:
        return CLASS_HIT_DICE_STR_MAP[low]
    for key, die_s in CLASS_HIT_DICE_STR_MAP.items():
        if key in low:
            return die_s
    return default


def _die_sort_key(die_str: str) -> int:
    s = str(die_str or "d8").lower().replace("d", "").strip()
    return int(s) if s.isdigit() else 8


def _get_hd_attr(obj: Any, key: str, default: Any = None) -> Any:
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def _set_hd_attr(obj: Any, key: str, value: Any) -> None:
    if isinstance(obj, dict):
        obj[key] = value
    else:
        setattr(obj, key, value)


def sync_hit_dice_pools(target: Any, allow_scalar_override: bool = True) -> Dict[str, Dict[str, int]]:
    """Sincronizza hit_dice_pools ({'d10': {'total': N, 'current': C}, ...}) con classes/level/hit_dice_*."""
    if target is None or not (isinstance(target, dict) or hasattr(target, "__dict__")):
        return {}

    classes = _get_hd_attr(target, "classes", None)
    lvl = max(1, int(_get_hd_attr(target, "level", 1) or 1))
    raw_type = str(_get_hd_attr(target, "hit_dice_type", "") or "").strip().lower()
    if not raw_type.startswith("d") or not raw_type[1:].isdigit():
        raw_type = ""
    raw_total = _get_hd_attr(target, "hit_dice_total", None)
    raw_cur = _get_hd_attr(target, "hit_dice_current", None)
    raw_pools = _get_hd_attr(target, "hit_dice_pools", None)

    # Calcola i totali attesi per taglia dado dalle classi (PHB p. 163)
    expected: Dict[str, int] = {}
    primary_die = raw_type or "d8"
    if isinstance(classes, dict) and classes:
        cls_sum = 0
        first_die = None
        for c_name, c_lvl in classes.items():
            try:
                lv = max(1, int(c_lvl or 1))
            except (ValueError, TypeError):
                lv = 1
            d_str = get_class_hit_die_str(str(c_name))
            if first_die is None:
                first_die = d_str
            expected[d_str] = expected.get(d_str, 0) + lv
            cls_sum += lv
        if first_die:
            primary_die = first_die
        # Se un test ha sovrascritto esplicitamente hit_dice_total > sum(classes), rispettalo senza interferire col level-up
        if allow_scalar_override and len(expected) == 1 and raw_total is not None:
            try:
                rt = int(raw_total)
                if rt > cls_sum:
                    only_d = raw_type or next(iter(expected.keys()))
                    expected = {only_d: rt}
                    primary_die = only_d
            except (ValueError, TypeError):
                pass
    else:
        c_cls = str(_get_hd_attr(target, "char_class", "") or "").strip()
        inferred = get_class_hit_die_str(c_cls, raw_type or "d8") if c_cls else (raw_type or "d8")
        primary_die = raw_type or inferred
        tot_fallback = max(1, int(raw_total or lvl))
        expected = {primary_die: tot_fallback}

    exp_sum = sum(expected.values())
    old_clean: Dict[str, Dict[str, int]] = {}
    if isinstance(raw_pools, dict):
        for k, v in raw_pools.items():
            dk = str(k).lower().strip()
            if not dk.startswith("d"):
                dk = f"d{dk}" if dk.isdigit() else ""
            if not dk or not isinstance(v, dict):
                continue
            try:
                ot = max(0, int(v.get("total", 0) or 0))
                oc = max(0, min(ot, int(v.get("current", ot) if v.get("current") is not None else ot)))
                old_clean[dk] = {"total": ot, "current": oc}
            except (ValueError, TypeError):
                pass

    pools: Dict[str, Dict[str, int]] = {}
    ordered_dice = sorted(expected.keys(), key=_die_sort_key, reverse=True)
    leveled_from_stale_scalar = False
    if old_clean and set(old_clean.keys()).issubset(set(ordered_dice)):
        old_sum = sum(v["total"] for v in old_clean.values())
        old_cur_sum = sum(v["current"] for v in old_clean.values())
        if all(old_clean.get(d, {}).get("total") == expected[d] for d in ordered_dice):
            for d in ordered_dice:
                pools[d] = {"total": expected[d], "current": old_clean[d]["current"]}
        elif old_sum <= exp_sum:
            # Progressione di livello: preserva gli spenti precedenti e aggiungi solo i nuovi dadi
            for d in ordered_dice:
                et = expected[d]
                prev_e = old_clean.get(d, {"total": 0, "current": 0})
                delta = max(0, et - prev_e["total"])
                nc = max(0, min(et, prev_e["current"] + delta))
                pools[d] = {"total": et, "current": nc}
            if exp_sum > old_sum and raw_cur is not None:
                try:
                    if int(raw_cur) == old_cur_sum:
                        leveled_from_stale_scalar = True
                except (ValueError, TypeError):
                    pass
        else:
            old_clean = {}

    if not pools:
        rem_cur = exp_sum if raw_cur is None else max(0, min(exp_sum, int(raw_cur)))
        # Distribuisci partendo dal dado primario poi decrescente
        dist_order = [primary_die] + [d for d in ordered_dice if d != primary_die] if primary_die in expected else ordered_dice
        for d in dist_order:
            et = expected[d]
            take = min(et, rem_cur)
            rem_cur -= take
            pools[d] = {"total": et, "current": take}
        pools = {d: pools[d] for d in ordered_dice}

    if allow_scalar_override and raw_cur is not None and not leveled_from_stale_scalar:
        try:
            target_cur = max(0, min(exp_sum, int(raw_cur)))
        except (ValueError, TypeError):
            target_cur = sum(v["current"] for v in pools.values())
        cur_sum = sum(v["current"] for v in pools.values())
        if target_cur < cur_sum:
            to_remove = cur_sum - target_cur
            for d in reversed(ordered_dice):
                drop = min(pools[d]["current"], to_remove)
                pools[d]["current"] -= drop
                to_remove -= drop
                if to_remove <= 0:
                    break
        elif target_cur > cur_sum:
            to_add = target_cur - cur_sum
            for d in ordered_dice:
                room = pools[d]["total"] - pools[d]["current"]
                add = min(room, to_add)
                pools[d]["current"] += add
                to_add -= add
                if to_add <= 0:
                    break

    total_cur = sum(v["current"] for v in pools.values())
    _set_hd_attr(target, "hit_dice_pools", pools)
    _set_hd_attr(target, "hit_dice_total", exp_sum)
    _set_hd_attr(target, "hit_dice_current", total_cur)
    _set_hd_attr(target, "hit_dice_type", primary_die)
    return pools


def spend_hit_dice_from_pools(
    target: Any,
    hd_spent: int = 1,
    die_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, int]:
    """Consuma Dadi Vita da hit_dice_pools (per tipo specifico o pool disponibili) e aggiorna i totali."""
    pools = sync_hit_dice_pools(target, allow_scalar_override=True)
    spent_map: Dict[str, int] = {}
    if isinstance(die_counts, dict) and die_counts:
        for raw_d, raw_n in die_counts.items():
            dk = str(raw_d).lower().strip()
            if not dk.startswith("d"):
                dk = f"d{dk}" if dk.isdigit() else ""
            try:
                need = max(0, int(raw_n or 0))
            except (ValueError, TypeError):
                need = 0
            if dk in pools and need > 0 and pools[dk]["current"] > 0:
                take = min(pools[dk]["current"], need)
                pools[dk]["current"] -= take
                spent_map[dk] = spent_map.get(dk, 0) + take
    remaining = max(0, int(hd_spent or 0) - sum(spent_map.values()))
    if remaining > 0:
        for dk in sorted(pools.keys(), key=_die_sort_key, reverse=True):
            if pools[dk]["current"] > 0:
                take = min(pools[dk]["current"], remaining)
                pools[dk]["current"] -= take
                spent_map[dk] = spent_map.get(dk, 0) + take
                remaining -= take
                if remaining <= 0:
                    break
    _set_hd_attr(target, "hit_dice_pools", pools)
    _set_hd_attr(target, "hit_dice_total", sum(v["total"] for v in pools.values()))
    _set_hd_attr(target, "hit_dice_current", sum(v["current"] for v in pools.values()))
    return spent_map


def recover_hit_dice_pools(target: Any, fraction: float = 0.5) -> int:
    """Recupera fino a max(1, total * fraction) Dadi Vita nei pool (PHB p. 186) e aggiorna hit_dice_current."""
    pools = sync_hit_dice_pools(target, allow_scalar_override=True)
    total = sum(v["total"] for v in pools.values())
    if total <= 0:
        return 0
    budget = max(1, int(total * fraction)) if fraction < 0.5 else max(1, total // 2)
    recovered = 0
    for dk in sorted(pools.keys(), key=_die_sort_key, reverse=True):
        missing = pools[dk]["total"] - pools[dk]["current"]
        if missing > 0:
            add = min(missing, budget - recovered)
            pools[dk]["current"] += add
            recovered += add
            if recovered >= budget:
                break
    _set_hd_attr(target, "hit_dice_pools", pools)
    _set_hd_attr(target, "hit_dice_total", total)
    _set_hd_attr(target, "hit_dice_current", sum(v["current"] for v in pools.values()))
    return recovered


def format_hit_dice_summary(target: Any) -> str:
    """Formatta in modo compatto i Dadi Vita singoli o multiclasse (es. '3/5 (2/3 d10 + 1/2 d6)')."""
    pools = sync_hit_dice_pools(target, allow_scalar_override=True)
    cur = sum(v["current"] for v in pools.values())
    tot = sum(v["total"] for v in pools.values())
    if len(pools) <= 1:
        only_d = next(iter(pools.keys()), str(_get_hd_attr(target, "hit_dice_type", "d8") or "d8"))
        return f"{cur}/{tot} ({only_d})"
    breakdown = " + ".join(f"{v['current']}/{v['total']} {k}" for k, v in pools.items())
    return f"{cur}/{tot} ({breakdown})"



