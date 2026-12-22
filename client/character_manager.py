import os
from common.file_utils import atomic_save_json, load_json, get_writable_dir
from common.character_schema import (
    restore_entity_rest_resources,
    sync_hit_dice_pools,
    spend_hit_dice_from_pools,
    recover_hit_dice_pools,
    get_class_hit_die_str,
)

CHARACTER_FILE = os.path.join(get_writable_dir(), "client_data", "characters.json")

CONTAINERS = {
    "backpack": {
        "id": "backpack",
        "icon": "🎒",
        "name_it": "Zaino",
        "name_en": "Backpack",
        "max_capacity": None,
        "extradimensional": False,
        "affects_char_weight": True,
    },
    "equipped": {
        "id": "equipped",
        "icon": "⚔️",
        "name_it": "Equipaggiato / Addosso",
        "name_en": "Equipped / On Person",
        "max_capacity": None,
        "extradimensional": False,
        "affects_char_weight": True,
    },
    "bag_of_holding": {
        "id": "bag_of_holding",
        "icon": "🔮",
        "name_it": "Borsa Conservante",
        "name_en": "Bag of Holding",
        "max_capacity": 500.0,
        "extradimensional": True,
        "affects_char_weight": False,
    },
    "haversack": {
        "id": "haversack",
        "icon": "✨",
        "name_it": "Zaino Pratico di Heward",
        "name_en": "Heward's Handy Haversack",
        "max_capacity": 120.0,
        "extradimensional": True,
        "affects_char_weight": False,
    },
    "mount": {
        "id": "mount",
        "icon": "🐴",
        "name_it": "Sacca da Sella / Cavalcatura",
        "name_en": "Saddlebag / Mount",
        "max_capacity": None,
        "extradimensional": False,
        "affects_char_weight": False,
    }
}

LIGHT_PRESETS = {
    "torch": {
        "id": "torch",
        "icon": "🕯️",
        "name_it": "Torcia",
        "name_en": "Torch",
        "bright_radius": 4,  # 20 ft / 6 m
        "dim_radius": 4,     # 20 ft / 6 m
        "total_radius": 8,   # 40 ft / 12 m
        "color": "#FFD700"
    },
    "hooded_lantern": {
        "id": "hooded_lantern",
        "icon": "🏮",
        "name_it": "Lanterna a Cappuccio",
        "name_en": "Hooded Lantern",
        "bright_radius": 6,  # 30 ft / 9 m
        "dim_radius": 6,     # 30 ft / 9 m
        "total_radius": 12,  # 60 ft / 18 m
        "color": "#FFA500"
    },
    "dim_hooded": {
        "id": "dim_hooded",
        "icon": "🌑",
        "name_it": "Lanterna Schermata (Luce Fioca 1.5m)",
        "name_en": "Hooded Lantern (Dim 5 ft)",
        "bright_radius": 0,
        "dim_radius": 1,     # 5 ft / 1.5 m
        "total_radius": 1,
        "color": "#FF8C00"
    },
    "light_spell": {
        "id": "light_spell",
        "icon": "✨",
        "name_it": "Incantesimo Luce",
        "name_en": "Light Spell",
        "bright_radius": 4,  # 20 ft / 6 m
        "dim_radius": 4,     # 20 ft / 6 m
        "total_radius": 8,   # 40 ft / 12 m
        "color": "#66D9E8"
    }
}

class Character:

    def __init__(self, name="Nuovo Personaggio", campaign="Nessuna Campagna", race="", char_class="", subclass="", level=1):
        self.id = os.urandom(4).hex() # Unique ID
        self.name = name
        self.campaign = campaign
        self.race = race
        self.char_class = char_class
        self.subclass = subclass
        self.subclasses = {}
        self.level = int(level or 1)
        self.proficiency_bonus = 2 + (max(1, self.level) - 1) // 4
        self.exp = 0
        self.alignment = ""
        self.background = ""
        self.background_feature_name = ""
        self.background_feature_desc = ""
        self.personality_trait = ""
        self.ideal = ""
        self.bond = ""
        self.flaw = ""
        self.personal_quest = ""
        self.secret = ""
        self.party_tie = ""
        self.trinket = ""
        self.backstory = ""
        self.avatar_b64 = ""
        self.avatar_path = ""
        
        # Statistiche Base
        self.attributes = {"FOR": 10, "DES": 10, "COS": 10, "INT": 10, "SAG": 10, "CAR": 10}
        
        # Valori di Combattimento
        self.hp_max = 10
        self.hp_current = 10
        self.temp_hp = 0
        self.ac = 10
        self.initiative = 0
        from common.i18n import get_distance_unit
        self.speed_unit = get_distance_unit()
        self.speed = 9 if self.speed_unit == "m" else 30
        self.proficiency_bonus = 2 + (max(1, self.level) - 1) // 4
        self.hit_dice_total = max(1, self.level)
        self.hit_dice_current = max(1, self.level)
        self.hit_dice_type = "d8"
        self.hit_dice_pools = {self.hit_dice_type: {"total": self.hit_dice_total, "current": self.hit_dice_current}}
        self.exhaustion_level = 0
        self.damage_resistances = []
        self.damage_immunities = []
        self.damage_vulnerabilities = []
        from common.character_schema import compute_barbarian_rage_max
        _init_rage = compute_barbarian_rage_max(self)
        self.class_resources = {
            "second_wind": True,
            "action_surge": True,
            "rage_current": _init_rage,
            "rage_max": _init_rage,
        }
        self.custom_resources = []
        self.size = "medium"
        self.death_saves = {"successes": 0, "failures": 0}
        self.currency = {"MR": 0, "MA": 0, "ME": 0, "MO": 0, "MP": 0}
        self.hotbar = [""] * 10
        self.last_position = None
        self.backpack_dropped = False
        self.active_light = None
        
        # Testo libero / Griglia
        self.inventory_grid = [None] * 25 # Griglia 5x5
        self.inventory = []
        self.features = ""
        self.spell_slots = {str(i): {"max": 0, "current": 0} for i in range(1, 10)}
        self.flexible_casting_slots = {}
        self.pact_slots = {"max": 0, "current": 0, "level": 0}
        self.armor_proficiencies = []
        self.weapon_proficiencies = []
        self.tool_proficiencies = []
        self.spellbook = []
        self._weapons_explicit = False
        self._weapons = []
        self.has_inspiration = False
        self.journal_notes = ""
        self.notes = ""
        self.skills = {
            "Acrobazia": 0, "Addestrare Animali": 0, "Arcano": 0, "Atletica": 0,
            "Furtività": 0, "Indagare": 0, "Inganno": 0, "Intimidire": 0,
            "Intrattenere": 0, "Intuizione": 0, "Medicina": 0, "Natura": 0,
            "Percezione": 0, "Persuasione": 0, "Prestidigitazione": 0,
            "Religione": 0, "Sopravvivenza": 0, "Storia": 0
        }
        self.travel_role = "Nessuna"
        self.marching_order = "Centro"
        self.features_list = []
        self.conditions = []
        self.active_effects = []
        self.starting_kit_applied = False
        self.campaign_starter_received = False
        self.saving_throw_proficiencies = []
        self.subrace = ""
        self.origin_place = ""
        self.high_elf_cantrip = ""
        self.draconic_ancestry = ""
        self.half_elf_bonuses = []
        self.has_darkvision = None
        self.senses = ""
        self.traits = []
        self.inspiration = False
        self.classes = {}
        self.portent_dice = []
        self.lucky_points = 0
        self.relentless_endurance_used = False
        self.arcane_recovery_used = False
        self.natural_recovery_used = False
        self.arcane_ward_hp = 0
        self.active_metamagic = None
        self.wild_shape = {
            "active": False,
            "beast_name": "",
            "beast_hp": 0,
            "beast_max_hp": 0,
            "original_hp": 10,
            "original_max_hp": 10,
            "original_ac": 10,
            "original_speed": 30,
            "original_attributes": {}
        }
        self.sorcery_points_current = 0
        self.sorcery_points_max = 0
        self.superiority_dice_current = 0
        self.superiority_dice_max = 0
        self.superiority_die_type = "d8"
        self.feats = []
        self.spell_points_current = 0
        self.spell_points_max = 0
        self.bardic_inspiration_die = None
        self.relentless_rage_uses = 0
        self._extra_fields = {}

    def short_rest(self, hd_to_spend=1, attune_idx: int = None, die_counts: dict = None):
        """Spende Dadi Vita (XdY + Mod COS, con supporto pool multiclasse) per recuperare HP e ricarica privilegi da riposo breve (PHB p.186, DMG p.138)."""
        if attune_idx is not None:
            self.attune_on_short_rest(attune_idx)
        spent_map = spend_hit_dice_from_pools(self, hd_to_spend, die_counts=die_counts)
        actual_spend = sum(spent_map.values())

        cos_mod = self.get_modifier("COS")
        recovered = 0
        import random
        for die_key, n_dice in spent_map.items():
            d_s = str(die_key).lower().replace("d", "").strip()
            sides = int(d_s) if d_s.isdigit() else 8
            for _ in range(max(0, int(n_dice or 0))):
                roll = random.randint(1, sides)
                recovered += max(1, roll + cos_mod)

        self.hp_current = min(self.hp_max, self.hp_current + recovered)
        if not hasattr(self, "class_resources") or not isinstance(self.class_resources, dict):
            self.class_resources = {}
        restore_entity_rest_resources(self, "short")

        # Canto di Riposo (Song of Rest - Bardo Lv 2+, PHB p. 54): cura extra se spende almeno 1 Dado Vita
        if actual_spend > 0:
            from common.dnd5e_tables import entity_get_class_level
            bard_lvl = entity_get_class_level(self, "bardo", "bard")
            if bard_lvl >= 2:
                sor_sides = 6 if bard_lvl < 9 else (8 if bard_lvl < 13 else (10 if bard_lvl < 17 else 12))
                sor_heal = random.randint(1, sor_sides)
                recovered += sor_heal
                self.hp_current = min(self.hp_max, self.hp_current + sor_heal)

        self.relentless_rage_uses = 0
        
        # Regola D&D 5e RAW (PHB p. 164): Warlock ricarica gli slot di Magia del Patto a Riposo Breve,
        # SENZA mai ricaricare gli slot tradizionali (Mago/Chierico/Stregone/ecc.) in caso di multiclasse.
        pact = getattr(self, "pact_slots", None)
        if isinstance(pact, dict) and pact.get("max", 0) > 0:
            pact["current"] = pact.get("max", 0)
        else:
            from common.dnd5e_tables import entity_get_class_level
            war_lvl = entity_get_class_level(self, "warlock")
            other_caster = any(
                entity_get_class_level(self, *keys) > 0
                for keys in (("mago", "wizard"), ("chierico", "cleric"), ("stregone", "sorcerer"), ("bardo", "bard"), ("druido", "druid"), ("paladino", "paladin"), ("ranger",), ("artefice", "artificer"))
            )
            c_class = str(getattr(self, "char_class", "")).strip().lower()
            if (war_lvl > 0 or "warlock" in c_class) and not other_caster:
                for lvl, slot in getattr(self, "spell_slots", {}).items():
                    try: slot_lvl = int(lvl)
                    except (ValueError, TypeError): slot_lvl = 1
                    if slot_lvl <= 5:
                        if isinstance(slot, dict) and "current" in slot:
                            slot["current"] = slot.get("max", 0)
                        elif isinstance(slot, list) and len(slot) >= 2:
                            slot[0] = slot[1]
                    
        return recovered

    def long_rest(self):
        if self.is_in_wild_shape():
            self.revert_wild_shape()
        self.hp_current = self.hp_max
        self.temp_hp = 0
        from common.feats_and_classes import evaluate_armor_sleep, init_or_get_arcane_ward_hp
        sleep_eval = evaluate_armor_sleep(self)
        _hd_frac = sleep_eval["hd_fraction"]
        recover_hit_dice_pools(self, fraction=_hd_frac)
        self.death_saves = {"successes": 0, "failures": 0}
        if not sleep_eval["blocks_exhaustion_recovery"]:
            self.exhaustion_level = max(0, getattr(self, "exhaustion_level", 0) - 1)
        self.arcane_ward_hp = None
        init_or_get_arcane_ward_hp(self)
        self.flexible_casting_slots = {}
        for lvl in self.spell_slots:
            if isinstance(self.spell_slots[lvl], dict) and "current" in self.spell_slots[lvl]:
                self.spell_slots[lvl]["current"] = self.spell_slots[lvl]["max"]
            elif isinstance(self.spell_slots[lvl], list) and len(self.spell_slots[lvl]) > 1:
                self.spell_slots[lvl][0] = self.spell_slots[lvl][1]
        if isinstance(getattr(self, "pact_slots", None), dict) and self.pact_slots.get("max", 0) > 0:
            self.pact_slots["current"] = self.pact_slots["max"]
        lvl = getattr(self, "level", 1) or 1
        from common.character_schema import (
            compute_barbarian_rage_max,
            compute_barbarian_rage_max_for_level,
            has_explicit_rage_feature,
        )
        from common.dnd5e_tables import entity_get_class_level
        barb_lvl = entity_get_class_level(self, "barbar", "barbarian")
        if not hasattr(self, "class_resources") or not isinstance(self.class_resources, dict):
            self.class_resources = {}
        if barb_lvl > 0:
            max_rage = compute_barbarian_rage_max_for_level(barb_lvl)
        elif has_explicit_rage_feature(self):
            max_rage = compute_barbarian_rage_max(self)
        else:
            max_rage = 0
        self.class_resources["rage_current"] = max_rage
        self.class_resources["rage_max"] = max_rage
        restore_entity_rest_resources(self, "long")

        # Ripristina Tenacia Implacabile (Mezzorco), Talento Fortunato, Portento (Divinatore) e Cariche Oggetti Magici
        self.relentless_endurance_used = False
        self.arcane_recovery_used = False
        self.natural_recovery_used = False
        self.relentless_rage_uses = 0
        self.sorcery_points_current = self.sorcery_points_max
        from common.dnd5e_tables import calculate_spell_points_max
        sp_m = calculate_spell_points_max(self)
        if sp_m > 0:
            self.spell_points_max = sp_m
            self.spell_points_current = sp_m
        else:
            self.spell_points_current = getattr(self, "spell_points_max", 0)
        self.superiority_dice_current = self.superiority_dice_max
        if self.has_lucky_feat():
            self.lucky_points = 3
        sub_low = str(getattr(self, "subclass", "")).lower()
        feats_str = self._get_all_features_text()
        if any(k in sub_low or k in feats_str for k in ("divinazione", "divination", "portento", "portent")) and lvl >= 2:
            import random
            num_portent = 3 if lvl >= 14 else 2
            self.portent_dice = [random.randint(1, 20) for _ in range(num_portent)]
        self.recharge_magic_items()

    def _get_all_features_text(self) -> str:
        parts = [str(getattr(self, "features", "") or "")]
        for f in (getattr(self, "features_list", []) or []):
            if isinstance(f, dict):
                parts.append(f"{f.get('name', '')} {f.get('desc', '')}")
            else:
                parts.append(str(f))
        for ft in (getattr(self, "feats", []) or []):
            if isinstance(ft, dict):
                parts.append(f"{ft.get('name', '')} {ft.get('desc', '')}")
            else:
                parts.append(str(ft))
        for t in (getattr(self, "traits", []) or []):
            parts.append(str(t))
        return " ".join(parts).lower()

    def has_feat(self, *aliases: str) -> bool:
        """Verifica se il personaggio possiede un talento specifico per alias."""
        txt = self._get_all_features_text()
        return any(str(a).lower() in txt for a in aliases if a)

    def get_tough_bonus_hp(self) -> int:
        """Talento Robusto (Tough, PHB p. 170): +2 PF Max per livello."""
        if self.has_feat("robusto", "tough"):
            lvl = max(1, int(getattr(self, "level", 1) or 1))
            return 2 * lvl
        return 0

    def get_effective_max_hp(self) -> int:
        """Restituisce i PF massimi effettivi includendo Robusto (Tough) e Sfinimento Lv 4+ (PHB p. 291)."""
        base = int(getattr(self, "hp_max", 10) or 10)
        if self.has_feat("robusto", "tough") and not getattr(self, "_tough_applied", False):
            base += self.get_tough_bonus_hp()
        exh = int(getattr(self, "exhaustion_level", 0) or 0)
        if exh >= 4:
            base = max(1, base // 2)
        return base

    def get_proficiency_bonus(self) -> int:
        """Bonus di Competenza 5e RAW basato sul livello totale (incluso multiclasse)."""
        from common.dnd5e_tables import entity_get_total_level
        lvl = max(1, entity_get_total_level(self))
        return 2 + (lvl - 1) // 4

    def get_alert_initiative_bonus(self) -> int:
        """Talento Allerta (Alert, PHB p. 165): +5 all'Iniziativa."""
        return 5 if self.has_feat("allerta", "alert") else 0

    def get_initiative_bonus(self) -> int:
        """Calcola il modificatore di Iniziativa RAW (mod DES + TudoFare/Atleta + Allerta + Sottoclassi)."""
        mod = self.get_modifier("DES")
        from common.feats_and_classes import get_jack_or_remarkable_bonus
        from common.subclass_and_race_rules import get_subclass_initiative_bonus
        mod += get_jack_or_remarkable_bonus(self, "INIT", is_proficient=False)
        sub_b, _ = get_subclass_initiative_bonus(self)
        mod += sub_b
        mod += self.get_alert_initiative_bonus()
        return mod

    def has_elemental_adept(self, damage_type: str = "") -> bool:
        """Talento Adepto Elementale (Elemental Adept, PHB p. 166)."""
        from common.dnd5e_tables import entity_has_elemental_adept
        return entity_has_elemental_adept(self, damage_type)

    def spend_spell_points(self, spell_level: int) -> tuple:
        """Spende Punti Incantesimo (DMG p. 288) per lanciare un incantesimo di livello 1-9."""
        from common.dnd5e_tables import SPELL_POINT_COST, calculate_spell_points_max
        s_lvl = int(spell_level or 1)
        if s_lvl <= 0:
            return True, "Trucchetto: 0 punti incantesimo spesi."
        cost = SPELL_POINT_COST.get(s_lvl, 99)
        if getattr(self, "spell_points_max", 0) <= 0:
            self.spell_points_max = calculate_spell_points_max(self)
            self.spell_points_current = self.spell_points_max
        cur = int(getattr(self, "spell_points_current", 0) or 0)
        if cur < cost:
            return False, f"Punti Incantesimo insufficienti ({cur}/{cost} richiesti per liv. {s_lvl})."
        self.spell_points_current = cur - cost
        return True, f"Spesi {cost} Punti Incantesimo (Liv. {s_lvl}). Rimasti: {self.spell_points_current}/{self.spell_points_max}."

    def has_halfling_luck(self) -> bool:
        """Verifica se il personaggio possiede il tratto razziale Fortuna dell'Halfling (ritira gli 1 naturali sul d20)."""
        race_low = str(getattr(self, "race", "") or "").lower()
        if "halfling" in race_low:
            return True
        txt = self._get_all_features_text()
        return any(k in txt for k in ("fortuna dell'halfling", "fortunato (halfling)", "halfling luck"))

    def has_great_weapon_fighting(self) -> bool:
        """Verifica se il personaggio possiede lo Stile di Combattimento: Combattere con Armi Possenti (ritira 1 e 2 ai danni)."""
        txt = self._get_all_features_text()
        return any(k in txt for k in ("combattere con armi possenti", "great weapon fighting", "armi possenti:"))

    def has_two_weapon_fighting_style(self) -> bool:
        """Verifica se il personaggio possiede lo Stile di Combattimento: Combattere con Due Armi (+Mod ai danni secondari)."""
        txt = self._get_all_features_text()
        return any(k in txt for k in ("combattere con due armi", "two-weapon fighting", "due armi:"))

    # --- D&D 5e RAW Class & Race Features ---
    def has_jack_of_all_trades(self) -> bool:
        """Tuttofare (Jack of All Trades - Bardo 2+ PHB p. 54)."""
        c_class = str(getattr(self, "char_class", "")).lower()
        classes = getattr(self, "classes", {})
        lvl = getattr(self, "level", 1) or 1
        for ck, cv in classes.items():
            if any(k in str(ck).lower() for k in ("bardo", "bard")):
                return int(cv) >= 2
        return any(k in c_class for k in ("bardo", "bard")) and int(lvl) >= 2

    def has_reliable_talent(self) -> bool:
        """Talento Affidabile (Reliable Talent - Ladro 11+ PHB p. 96)."""
        c_class = str(getattr(self, "char_class", "")).lower()
        classes = getattr(self, "classes", {})
        lvl = getattr(self, "level", 1) or 1
        for ck, cv in classes.items():
            if any(k in str(ck).lower() for k in ("ladro", "rogue")):
                return int(cv) >= 11
        return any(k in c_class for k in ("ladro", "rogue")) and int(lvl) >= 11

    def get_crit_threshold(self) -> int:
        """Restituisce la soglia minima del d20 per il colpo critico (Campione 19-20 / 18-20 PHB p. 72)."""
        sub_low = str(getattr(self, "subclass", "")).lower()
        feats_txt = self._get_all_features_text()
        lvl = getattr(self, "level", 1) or 1
        is_champion = any(k in sub_low or k in feats_txt for k in ("campione", "champion", "critico migliorato", "improved critical"))
        if is_champion:
            f_lvl = lvl
            for ck, cv in getattr(self, "classes", {}).items():
                if any(k in str(ck).lower() for k in ("guerriero", "fighter")):
                    f_lvl = int(cv)
            if f_lvl >= 15:
                return 18
            elif f_lvl >= 3:
                return 19
        return 20

    def get_brutal_critical_dice(self) -> int:
        """Restituisce il numero di dadi danno arma aggiuntivi sui colpi critici in mischia (Barbaro / Mezzorco)."""
        extra_dice = 0
        race_low = str(getattr(self, "race", "")).lower()
        feats_txt = self._get_all_features_text()
        if "mezzorco" in race_low or "half-orc" in race_low or "attacchi selvaggi" in feats_txt or "savage attacks" in feats_txt:
            extra_dice += 1

        c_class = str(getattr(self, "char_class", "")).lower()
        barb_lvl = 0
        for ck, cv in getattr(self, "classes", {}).items():
            if any(k in str(ck).lower() for k in ("barbaro", "barbarian")):
                barb_lvl = max(barb_lvl, int(cv))
        if barb_lvl == 0 and any(k in c_class for k in ("barbaro", "barbarian")):
            barb_lvl = int(getattr(self, "level", 1) or 1)
        if barb_lvl >= 17:
            extra_dice += 3
        elif barb_lvl >= 13:
            extra_dice += 2
        elif barb_lvl >= 9:
            extra_dice += 1
        return extra_dice

    def is_in_wild_shape(self) -> bool:
        """Verifica se il personaggio è attualmente trasformato in Forma Selvatica."""
        ws = getattr(self, "wild_shape", None)
        return isinstance(ws, dict) and bool(ws.get("active", False))

    def enter_wild_shape(self, beast_name: str, beast_hp: int, beast_ac: int, beast_speed: int = 30, beast_attributes: dict = None) -> tuple:
        """Trasforma il Druido in Forma Selvatica secondo D&D 5e RAW (PHB p. 66)."""
        if self.is_in_wild_shape():
            return False, "Il personaggio è già in Forma Selvatica."
        if beast_hp <= 0:
            return False, "I PV della bestia devono essere maggiori di 0."
        
        orig_attrs = dict(self.attributes)
        ws_data = {
            "active": True,
            "beast_name": beast_name,
            "beast_hp": int(beast_hp),
            "beast_max_hp": int(beast_hp),
            "original_hp": int(self.hp_current),
            "original_max_hp": int(self.hp_max),
            "original_ac": int(self.ac),
            "original_speed": int(self.speed),
            "original_attributes": orig_attrs
        }
        self.wild_shape = ws_data
        self.hp_current = int(beast_hp)
        self.hp_max = int(beast_hp)
        self.ac = int(beast_ac)
        self.speed = int(beast_speed)
        if beast_attributes and isinstance(beast_attributes, dict):
            for k in ("FOR", "DES", "COS", "STR", "DEX", "CON"):
                if k in beast_attributes:
                    self.attributes[k] = beast_attributes[k]
        return True, f"Trasformazione in {beast_name} completata ({beast_hp} PV, CA {beast_ac})."

    def revert_wild_shape(self, excess_damage: int = 0) -> tuple:
        """Ritorna alla forma normale del Druido gestendo il danno in eccesso (PHB p. 66)."""
        if not self.is_in_wild_shape():
            return False, "Il personaggio non è in Forma Selvatica."
        ws = self.wild_shape
        orig_hp = ws.get("original_hp", self.hp_current)
        orig_max = ws.get("original_max_hp", self.hp_max)
        orig_ac = ws.get("original_ac", 10)
        orig_speed = ws.get("original_speed", 30)
        orig_attrs = ws.get("original_attributes", {})
        
        if orig_attrs:
            self.attributes.update(orig_attrs)
        self.hp_max = orig_max
        self.ac = orig_ac
        self.speed = orig_speed
        
        eff_excess = max(0, int(excess_damage))
        self.hp_current = max(0, orig_hp - eff_excess)
        beast_name = ws.get("beast_name", "Bestia")
        ws["active"] = False
        ws["beast_hp"] = 0
        return True, f"Ritorno alla forma originale da {beast_name}. PV attuali: {self.hp_current}/{self.hp_max}."

    def get_temporary_spell_slots(self, slot_level: int = None):
        """Restituisce gli slot incantesimo temporanei creati da Fonte di Magia (PHB p. 101)."""
        raw_flex = getattr(self, "flexible_casting_slots", None)
        slots = getattr(self, "spell_slots", None) or {}
        cleaned = {}
        if isinstance(raw_flex, dict):
            for k, v in raw_flex.items():
                lvl_s = str(k).strip()
                try:
                    cnt = int(v or 0)
                except (ValueError, TypeError):
                    cnt = 0
                if cnt <= 0:
                    continue
                sl_o = slots.get(lvl_s)
                if isinstance(sl_o, dict):
                    cur = max(0, int(sl_o.get("current", 0) or 0))
                elif isinstance(sl_o, list) and sl_o:
                    cur = max(0, int(sl_o[0] or 0))
                else:
                    cur = 0
                eff = min(cnt, cur)
                if eff > 0:
                    cleaned[lvl_s] = eff
        if slot_level is not None:
            return int(cleaned.get(str(slot_level), 0))
        return cleaned

    def _consume_temp_slot_if_any(self, slot_level: int) -> bool:
        """Consuma uno slot temporaneo di Fonte di Magia (se presente) prima di quelli permanenti."""
        lvl_s = str(slot_level)
        flex = getattr(self, "flexible_casting_slots", None)
        if not isinstance(flex, dict):
            return False
        cur_temp = int(flex.get(lvl_s, 0) or 0)
        if cur_temp <= 0:
            flex.pop(lvl_s, None)
            return False
        slots = getattr(self, "spell_slots", None) or {}
        sl_o = slots.get(lvl_s)
        rem_cur = 0
        if isinstance(sl_o, dict):
            rem_cur = max(0, int(sl_o.get("current", 0) or 0))
        elif isinstance(sl_o, list) and sl_o:
            rem_cur = max(0, int(sl_o[0] or 0))
        new_temp = min(cur_temp - 1, rem_cur)
        if new_temp > 0:
            flex[lvl_s] = new_temp
        else:
            flex.pop(lvl_s, None)
        return True

    def convert_slot_to_sorcery_points(self, slot_level: int) -> tuple:
        """Fonte di Magia (Stregone PHB p. 101): Converte uno slot incantesimo (1-5) o Slot Patto di pari livello in Punti Stregoneria."""
        s_lvl = int(slot_level)
        if not (1 <= s_lvl <= 5):
            return False, "È possibile convertire solo slot incantesimo dal 1° al 5° cerchio."
        lvl_str = str(s_lvl)
        cur_slots = 0
        if isinstance(self.spell_slots.get(lvl_str), dict):
            cur_slots = int(self.spell_slots[lvl_str].get("current", 0) or 0)
        elif isinstance(self.spell_slots.get(lvl_str), list) and len(self.spell_slots[lvl_str]) >= 2:
            cur_slots = int(self.spell_slots[lvl_str][0] or 0)

        pact = getattr(self, "pact_slots", None)
        use_pact_slot = False
        if cur_slots <= 0:
            if (
                isinstance(pact, dict)
                and int(pact.get("current", 0) or 0) > 0
                and int(pact.get("level", 0) or 0) == s_lvl
            ):
                use_pact_slot = True
            else:
                return False, f"Nessuno slot incantesimo di {s_lvl}° cerchio disponibile."
        
        sp_cur = getattr(self, "sorcery_points_current", 0) or 0
        sp_max = getattr(self, "sorcery_points_max", 0) or getattr(self, "level", 1) or 1
        if sp_cur >= sp_max:
            return False, f"Punti Stregoneria già al massimo ({sp_max}/{sp_max})."

        if use_pact_slot:
            pact["current"] = max(0, int(pact.get("current", 0) or 0) - 1)
            src_label = f"Slot Patto di {s_lvl}° cerchio"
        else:
            if isinstance(self.spell_slots.get(lvl_str), dict):
                self.spell_slots[lvl_str]["current"] -= 1
            elif isinstance(self.spell_slots.get(lvl_str), list):
                self.spell_slots[lvl_str][0] -= 1
            self._consume_temp_slot_if_any(s_lvl)
            src_label = f"Slot di {s_lvl}° cerchio"

        new_sp = min(sp_max, sp_cur + s_lvl)
        gained = new_sp - sp_cur
        self.sorcery_points_current = new_sp
        self.sorcery_points_max = sp_max
        return True, f"{src_label} convertito in {gained} Punti Stregoneria (Totale: {new_sp}/{sp_max})."

    def convert_sorcery_points_to_slot(self, slot_level: int) -> tuple:
        """Fonte di Magia (Stregone PHB p. 101): Crea uno slot incantesimo temporaneo (1-5) spendendo Punti Stregoneria."""
        s_lvl = int(slot_level)
        cost_map = {1: 2, 2: 3, 3: 5, 4: 6, 5: 7}
        if s_lvl not in cost_map:
            return False, "È possibile creare slot solo dal 1° al 5° cerchio."
        cost = cost_map[s_lvl]
        sp_cur = getattr(self, "sorcery_points_current", 0) or 0
        if sp_cur < cost:
            return False, f"Punti Stregoneria insufficienti: necessari {cost} PE, disponibili {sp_cur}."
        
        lvl_str = str(s_lvl)
        if not hasattr(self, "spell_slots"):
            self.spell_slots = {str(i): {"max": 0, "current": 0} for i in range(1, 10)}
        slot_obj = self.spell_slots.get(lvl_str)
        if isinstance(slot_obj, dict):
            slot_obj["current"] = max(0, int(slot_obj.get("current", 0) or 0)) + 1
        elif isinstance(slot_obj, list) and len(slot_obj) >= 2:
            slot_obj[0] = max(0, int(slot_obj[0] or 0)) + 1
        else:
            self.spell_slots[lvl_str] = {"max": 0, "current": 1}

        if not hasattr(self, "flexible_casting_slots") or not isinstance(self.flexible_casting_slots, dict):
            self.flexible_casting_slots = {}
        self.flexible_casting_slots[lvl_str] = max(0, int(self.flexible_casting_slots.get(lvl_str, 0) or 0)) + 1

        self.sorcery_points_current = sp_cur - cost
        return True, f"Creato 1 slot incantesimo temporaneo di {s_lvl}° cerchio (Spesi {cost} Punti Stregoneria, residui: {self.sorcery_points_current}; svanisce al Riposo Lungo)."

    def use_metamagic(self, metamagic_name: str, cost: int) -> tuple:
        """Spende Punti Stregoneria per applicare un'opzione di Metamagia (PHB p. 101)."""
        c = max(1, int(cost))
        sp_cur = getattr(self, "sorcery_points_current", 0) or 0
        if sp_cur < c:
            return False, f"Punti Stregoneria insufficienti per {metamagic_name} (richiesti: {c}, attuali: {sp_cur})."
        self.sorcery_points_current = sp_cur - c
        self.active_metamagic = str(metamagic_name or "").strip().lower()
        return True, f"Metamagia '{metamagic_name}' attivata (-{c} Punti Stregoneria, rimasti: {self.sorcery_points_current})."

    def attune_on_short_rest(self, slot_index: int) -> tuple:
        """DMG p. 138: Completa la sintonia con un oggetto in inventario durante il Riposo Breve."""
        from common.feats_and_classes import attune_item_short_rest
        return attune_item_short_rest(self, int(slot_index))

    def _recover_short_rest_spell_slots(self, slots_to_regain: dict, class_level: int, feature_label: str) -> tuple:
        """Helper condiviso per recuperare slot standard (1°-5°) senza toccare Pact Magic né slot flessibili."""
        if not isinstance(slots_to_regain, dict):
            return False, f"{feature_label}: selezione slot non valida."
        import math
        max_total_levels = math.ceil(max(1, int(class_level)) / 2)

        parsed_requests = {}
        total_requested = 0
        spell_slots = getattr(self, "spell_slots", {}) or {}
        for lvl_k, count in slots_to_regain.items():
            try:
                l_int = int(lvl_k)
                cnt = int(count)
            except (ValueError, TypeError):
                continue
            if cnt <= 0:
                continue
            if l_int < 1 or l_int >= 6:
                return False, f"{feature_label} può ripristinare solo slot dal 1° al 5° livello."
            slot = spell_slots.get(str(l_int))
            if isinstance(slot, dict):
                s_max = int(slot.get("max", 0) or 0)
                s_cur = int(slot.get("current", 0) or 0)
            elif isinstance(slot, list) and len(slot) >= 2:
                s_cur = int(slot[0] or 0)
                s_max = int(slot[1] or 0)
            else:
                s_max, s_cur = 0, 0
            missing = max(0, s_max - s_cur)
            if s_max <= 0:
                return False, f"{feature_label}: nessuno slot standard di {l_int}° livello disponibile per il recupero."
            if cnt > missing:
                return False, f"{feature_label}: richiesti {cnt} slot di {l_int}° livello, ma ne mancano solo {missing}."
            parsed_requests[str(l_int)] = parsed_requests.get(str(l_int), 0) + cnt
            total_requested += l_int * cnt

        if total_requested <= 0:
            return False, "Nessuno slot selezionato per il recupero."
        if total_requested > max_total_levels:
            return False, f"Livelli slot richiesti ({total_requested}) superano il massimo consentito ({max_total_levels})."

        for lvl_str, cnt in parsed_requests.items():
            slot = spell_slots.get(lvl_str)
            if isinstance(slot, dict):
                slot["current"] = int(slot.get("current", 0) or 0) + cnt
            elif isinstance(slot, list) and len(slot) >= 2:
                slot[0] = int(slot[0] or 0) + cnt

        return True, f"{feature_label} completato: recuperati {total_requested} livelli di slot."

    def arcane_recovery(self, slots_to_regain: dict) -> tuple:
        """Recupero Arcano (Mago PHB p. 115): Recupera slot incantesimo fino a ceil(Livello Mago / 2) al Riposo Breve 1/giorno."""
        from common.character_schema import get_arcane_recovery_wizard_level
        w_lvl = get_arcane_recovery_wizard_level(self)
        if w_lvl < 1:
            return False, "Recupero Arcano richiede il privilegio di classe del Mago (Lv 1+)."
        if getattr(self, "arcane_recovery_used", False):
            return False, "Recupero Arcano è già stato utilizzato oggi (si ricarica al Riposo Lungo)."

        ok, msg = self._recover_short_rest_spell_slots(slots_to_regain, w_lvl, "Recupero Arcano")
        if ok:
            self.arcane_recovery_used = True
        return ok, msg

    def natural_recovery(self, slots_to_regain: dict) -> tuple:
        """Recupero Naturale (Druido Circolo della Terra Lv 2+, PHB p. 68): Recupera slot fino a ceil(Livello Druido / 2) al Riposo Breve 1/giorno."""
        from common.character_schema import get_natural_recovery_druid_level
        dr_lvl = get_natural_recovery_druid_level(self)
        if dr_lvl < 2:
            return False, "Recupero Naturale richiede un Druido del Circolo della Terra (Lv 2+)."
        if getattr(self, "natural_recovery_used", False):
            return False, "Recupero Naturale è già stato utilizzato oggi (si ricarica al Riposo Lungo)."

        ok, msg = self._recover_short_rest_spell_slots(slots_to_regain, dr_lvl, "Recupero Naturale")
        if ok:
            self.natural_recovery_used = True
            for res in getattr(self, "custom_resources", []) or []:
                if isinstance(res, dict) and str(res.get("name", "")).strip().lower() in ("recupero naturale", "natural recovery"):
                    res["current"] = 0
        return ok, msg

    def spend_superiority_die(self) -> tuple:
        """Spende e tira 1 Dado di Superiorità (Maestro della Battaglia PHB p. 73)."""
        cur = getattr(self, "superiority_dice_current", 0) or 0
        if cur <= 0:
            return False, 0, "Dadi di Superiorità esauriti."
        self.superiority_dice_current = cur - 1
        die_type = getattr(self, "superiority_die_type", "d8")
        sides = int(str(die_type).replace("d", "")) if str(die_type).replace("d", "").isdigit() else 8
        import random
        roll_res = random.randint(1, sides)
        return True, roll_res, f"Speso 1 dado [{die_type}]: risultato {roll_res} (Rimasti: {self.superiority_dice_current}/{getattr(self, 'superiority_dice_max', 4)})."


    def has_lucky_feat(self) -> bool:
        """Verifica se il personaggio possiede il talento Fortunato (Lucky - 3 punti fortuna per riposo lungo)."""
        for f in (getattr(self, "features_list", []) or []):
            if isinstance(f, dict):
                nm = str(f.get("name", "")).strip().lower()
                if nm in ("fortunato", "lucky", "talento: fortunato"):
                    return True
        txt = self._get_all_features_text()
        return "punti fortuna" in txt or "luck points" in txt or "talento: fortunato" in txt

    def use_portent_die(self, index: int = 0):
        """Consuma e restituisce uno dei dadi di Portento pre-tirati dal Mago Divinatore (PHB p. 116)."""
        if not hasattr(self, "portent_dice") or not isinstance(self.portent_dice, list) or not self.portent_dice:
            return None
        if 0 <= index < len(self.portent_dice):
            return self.portent_dice.pop(index)
        return self.portent_dice.pop(0)

    def use_lucky_point(self) -> bool:
        """Spende 1 Punto Fortuna del talento Fortunato (PHB p. 167)."""
        pts = int(getattr(self, "lucky_points", 0) or 0)
        if pts <= 0:
            return False
        self.lucky_points = pts - 1
        return True

    def use_item_charge(self, slot_index: int, cost: int = 1) -> tuple:
        """Spende cariche da un oggetto magico nell'inventario a griglia."""
        from common.item_modifiers import use_item_charge_dict
        grid = getattr(self, "inventory_grid", []) or []
        if not (0 <= slot_index < len(grid)) or not isinstance(grid[slot_index], dict):
            return False, "Slot inventario vuoto o non valido."
        return use_item_charge_dict(grid[slot_index], cost=cost)

    def recharge_magic_items(self) -> list:
        """Ricarica tutti gli oggetti magici dotati di cariche nell'inventario (es. al Riposo Lungo)."""
        from common.item_modifiers import recharge_item_dict
        messages = []
        for it in (getattr(self, "inventory_grid", []) or []):
            if isinstance(it, dict):
                msg = recharge_item_dict(it)
                if msg:
                    messages.append(msg)
        return messages

    def add_class_level(self, target_class: str, add_levels: int = 1) -> tuple:
        """
        Aggiunge livelli nella classe specificata gestendo il Multiclasse D&D 5e RAW (PHB p. 163-165):
        - Verifica prerequisiti di caratteristica (min 13 nella classe attuale e nella nuova)
        - Aggiorna il dizionario 'classes', la stringa 'char_class' e il livello totale
        - Ricalcola gli slot incantesimo secondo la Tabella Multiclasse se applicabile
        """
        from common.character_schema import (
            check_multiclass_prerequisites,
            calculate_multiclass_spell_slots,
            calculate_pact_magic_slots,
            compute_character_proficiencies,
        )
        t_cls = str(target_class or self.char_class or "Guerriero").strip()
        if not hasattr(self, "classes") or not isinstance(self.classes, dict) or not self.classes:
            base_c = str(self.char_class or t_cls).split("/")[0].strip()
            self.classes = {base_c: max(1, int(getattr(self, "level", 1) or 1))}

        ok, msg = check_multiclass_prerequisites(self, t_cls)
        if not ok:
            return False, msg

        pools_before = sync_hit_dice_pools(self, allow_scalar_override=True)
        matched_key = next((k for k in self.classes if k.lower() == t_cls.lower()), t_cls)
        levels_added = max(1, int(add_levels))
        self.classes[matched_key] = int(self.classes.get(matched_key, 0)) + levels_added
        self.level = min(20, sum(self.classes.values()))
        self.proficiency_bonus = 2 + (self.level - 1) // 4
        new_die = get_class_hit_die_str(matched_key, getattr(self, "hit_dice_type", "d8") or "d8")
        entry = pools_before.setdefault(new_die, {"total": 0, "current": 0})
        entry["total"] += levels_added
        entry["current"] += levels_added
        self.hit_dice_pools = pools_before
        self.hit_dice_total = self.level
        self.hit_dice_current = sum(v.get("current", 0) for v in pools_before.values())
        sync_hit_dice_pools(self, allow_scalar_override=False)

        if len(self.classes) > 1:
            self.char_class = " / ".join(f"{k} {v}" for k, v in self.classes.items())
        else:
            self.char_class = matched_key

        old_slots = self.spell_slots if isinstance(getattr(self, "spell_slots", None), dict) else {}
        flex_slots = getattr(self, "flexible_casting_slots", None)
        if not isinstance(flex_slots, dict):
            flex_slots = {}
        mc_slots = calculate_multiclass_spell_slots(self.classes, getattr(self, "subclass", ""))
        if any(v["max"] > 0 for v in mc_slots.values()):
            merged_slots = {}
            for k, new_val in mc_slots.items():
                new_max = int(new_val.get("max", 0) or 0)
                old_entry = old_slots.get(str(k), {})
                if isinstance(old_entry, dict):
                    old_max = int(old_entry.get("max", 0) or 0)
                    old_cur = int(old_entry.get("current", old_max) or 0)
                elif isinstance(old_entry, list) and len(old_entry) >= 2:
                    old_cur = int(old_entry[0] or 0)
                    old_max = int(old_entry[1] or 0)
                else:
                    old_max, old_cur = 0, 0
                temp_c = max(0, int(flex_slots.get(str(k), 0) or 0))
                delta = max(0, new_max - old_max)
                new_cur = 0 if (new_max == 0 and temp_c == 0) else min(new_max + temp_c, max(0, old_cur) + delta)
                merged_slots[str(k)] = {"max": new_max, "current": new_cur}
            self.spell_slots = merged_slots
        old_pact = self.pact_slots if isinstance(getattr(self, "pact_slots", None), dict) else {}
        pact_info = calculate_pact_magic_slots(self.classes)
        if pact_info.get("max", 0) > 0:
            new_pmax = int(pact_info.get("max", 0) or 0)
            old_pmax = int(old_pact.get("max", 0) or 0)
            old_pcur = int(old_pact.get("current", old_pmax) or 0)
            pdelta = max(0, new_pmax - old_pmax)
            pact_info["current"] = min(new_pmax, max(0, old_pcur) + pdelta)
            self.pact_slots = pact_info
        self.proficiency_bonus = self.get_proficiency_bonus()

        profs = compute_character_proficiencies(self)
        self.armor_proficiencies = list(dict.fromkeys(list(getattr(self, "armor_proficiencies", []) or []) + profs["armor"]))
        self.weapon_proficiencies = list(dict.fromkeys(list(getattr(self, "weapon_proficiencies", []) or []) + profs["weapons"]))
        self.tool_proficiencies = list(dict.fromkeys(list(getattr(self, "tool_proficiencies", []) or []) + profs["tools"]))

        from common.dnd5e_tables import entity_get_class_level
        f_lvl = entity_get_class_level(self, "guerriero", "fighter")
        if f_lvl >= 2:
            cr = getattr(self, "class_resources", None)
            if not isinstance(cr, dict):
                cr = {}
                self.class_resources = cr
            expected_as_max = 2 if f_lvl >= 17 else 1
            old_as_max = int(cr.get("action_surge_max", 0) or 0)
            if old_as_max == 0 and ("action_surge" in cr or cr.get("action_surge_current") is not None):
                old_as_max = 1
            old_as_cur = cr.get("action_surge_current")
            if old_as_cur is None:
                old_as_cur = 1 if cr.get("action_surge", True) else 0
            else:
                old_as_cur = int(old_as_cur)
            cr["action_surge_max"] = expected_as_max
            new_as_cur = min(expected_as_max, old_as_cur + max(0, expected_as_max - old_as_max))
            cr["action_surge_current"] = new_as_cur
            cr["action_surge"] = new_as_cur > 0
            cr.setdefault("second_wind", True)
            for res in getattr(self, "custom_resources", []) or []:
                if isinstance(res, dict) and str(res.get("name", "")).strip().lower() in ("azione impetuosa", "azione furente", "action surge"):
                    r_old_max = int(res.get("max", 0) or 0)
                    r_old_cur = int(res.get("current", r_old_max) or 0)
                    if expected_as_max > r_old_max:
                        res["max"] = expected_as_max
                        res["current"] = min(expected_as_max, r_old_cur + (expected_as_max - r_old_max))

        b_lvl = entity_get_class_level(self, "barbar", "barbarian")
        if b_lvl >= 1:
            from common.character_schema import compute_barbarian_rage_max_for_level
            cr = getattr(self, "class_resources", None)
            if not isinstance(cr, dict):
                cr = {}
                self.class_resources = cr
            expected_r_max = compute_barbarian_rage_max_for_level(b_lvl)
            old_r_max = int(cr.get("rage_max", 0) or 0)
            old_r_cur = int(cr.get("rage_current", 0) or 0)
            cr["rage_max"] = expected_r_max
            if old_r_max > 0:
                cr["rage_current"] = min(expected_r_max, max(0, old_r_cur) + max(0, expected_r_max - old_r_max))
            else:
                cr["rage_current"] = expected_r_max
            for res in getattr(self, "custom_resources", []) or []:
                if isinstance(res, dict) and str(res.get("name", "")).strip().lower() in ("ira", "rage", "ira (rage)", "ira barbarica", "barbarian rage"):
                    r_old_max = int(res.get("max", 0) or 0)
                    r_old_cur = int(res.get("current", r_old_max) or 0)
                    if expected_r_max > r_old_max:
                        res["max"] = expected_r_max
                        res["current"] = min(expected_r_max, r_old_cur + (expected_r_max - r_old_max))

        return True, f"Livello acquisito in {matched_key} (Totale: Liv. {self.level})."

    def auto_populate_class_resources(self):
        """Popola le risorse 5e note per ogni classe posseduta (multiclasse e singola) secondo PHB p. 164."""
        if getattr(self, "custom_resources", None):
            return
        self.custom_resources = []
        from common.dnd5e_tables import entity_get_class_level
        car_val = self.get_effective_attribute("CAR") if hasattr(self, "get_effective_attribute") else int(self.attributes.get("CAR", self.attributes.get("CHA", 10)))
        car_mod = max(1, (car_val - 10) // 2)

        barb_lvl = entity_get_class_level(self, "barbar", "barbarian")
        monk_lvl = entity_get_class_level(self, "monac", "monk")
        bard_lvl = entity_get_class_level(self, "bard", "bardo")
        druid_lvl = entity_get_class_level(self, "druid", "druido")
        pal_lvl = entity_get_class_level(self, "paladin", "paladino")
        cler_lvl = entity_get_class_level(self, "cleric", "chierico")
        f_lvl = entity_get_class_level(self, "fighter", "guerrier")
        sorc_lvl = entity_get_class_level(self, "sorcerer", "stregon")
        war_lvl = entity_get_class_level(self, "warlock")

        if barb_lvl >= 1:
            rage = 2 if barb_lvl < 3 else (3 if barb_lvl < 6 else (4 if barb_lvl < 12 else (5 if barb_lvl < 17 else (6 if barb_lvl < 20 else 99))))
            self.custom_resources.append({"name": "Ira (Rage)", "current": rage, "max": rage, "reset_on": "long"})
        if monk_lvl >= 2:
            self.custom_resources.append({"name": "Punti Ki", "current": monk_lvl, "max": monk_lvl, "reset_on": "short"})
        if bard_lvl >= 1:
            rst = "short" if bard_lvl >= 5 else "long"
            self.custom_resources.append({"name": "Ispirazione Bardica", "current": car_mod, "max": car_mod, "reset_on": rst})
        if druid_lvl >= 2:
            self.custom_resources.append({"name": "Forma Selvatica", "current": 2, "max": 2, "reset_on": "short"})
        if pal_lvl >= 1:
            self.custom_resources.append({"name": "Mani Curative (Lay on Hands)", "current": pal_lvl * 5, "max": pal_lvl * 5, "reset_on": "long"})

        # Canale di Divinità condiviso in multiclasse Chierico + Paladino (PHB p. 164: max non si somma!)
        cd_cler = (1 if cler_lvl < 6 else (2 if cler_lvl < 18 else 3)) if cler_lvl >= 2 else 0
        cd_pal = 1 if pal_lvl >= 3 else 0
        cd_uses = max(cd_cler, cd_pal)
        if cd_uses > 0:
            self.custom_resources.append({"name": "Canale di Divinità", "current": cd_uses, "max": cd_uses, "reset_on": "short"})

        if f_lvl >= 1:
            self.custom_resources.append({"name": "Secondo Fiato (Second Wind)", "current": 1, "max": 1, "reset_on": "short"})
            if f_lvl >= 2:
                act = 2 if f_lvl >= 17 else 1
                self.custom_resources.append({"name": "Azione Impetuosa (Action Surge)", "current": act, "max": act, "reset_on": "short"})
            if f_lvl >= 9:
                ind_uses = 1 if f_lvl < 13 else (2 if f_lvl < 17 else 3)
                self.custom_resources.append({"name": "Indomito (Indomitable)", "current": ind_uses, "max": ind_uses, "reset_on": "long"})
        if sorc_lvl >= 2:
            self.custom_resources.append({"name": "Punti Stregoneria", "current": sorc_lvl, "max": sorc_lvl, "reset_on": "long"})
        if war_lvl >= 11:
            for min_l, s_l in ((11, 6), (13, 7), (15, 8), (17, 9)):
                if war_lvl >= min_l:
                    self.custom_resources.append({"name": f"Arcanum Mistico ({s_l}° liv)", "current": 1, "max": 1, "reset_on": "long"})
        race_low = str(getattr(self, "race", "") or "").strip().lower()
        if "draconid" in race_low or "dragonborn" in race_low:
            if not any(isinstance(r, dict) and str(r.get("name", "")).strip().lower() in ("arma a soffio", "breath weapon") for r in self.custom_resources):
                self.custom_resources.append({
                    "name": "Arma a Soffio",
                    "current": 1,
                    "max": 1,
                    "reset_on": "short",
                    "origin": "racial",
                    "racial_feature": "breath_weapon",
                })

    def set_high_elf_cantrip(self, cantrip_name: str) -> tuple:
        """
        Imposta o sostituisce il trucchetto razziale da Mago dell'Alto Elfo (PHB p. 23).
        Sostituisce SOLO la voce con origin='racial' e racial_feature='high_elf_cantrip',
        preservando incantesimi di classe e scelte manuali.
        """
        from common.starter_equipment import (
            _build_high_elf_cantrip_grant,
            resolve_character_racial_features,
            validate_high_elf_cantrip_choice,
        )
        if "high_elf_cantrip" not in resolve_character_racial_features(self):
            return False, "Il personaggio non possiede il privilegio Trucchetto Elfico (Alto Elfo)."
        ok, res = validate_high_elf_cantrip_choice(cantrip_name)
        if not ok:
            return False, res
        canon_it = res
        grant = _build_high_elf_cantrip_grant(canon_it)
        if not isinstance(getattr(self, "spellbook", None), list):
            self.spellbook = []
        replaced = False
        new_book = []
        for sp in self.spellbook:
            if (
                isinstance(sp, dict)
                and str(sp.get("origin", "")).strip().lower() == "racial"
                and str(sp.get("racial_feature", "")).strip().lower() == "high_elf_cantrip"
            ):
                if not replaced:
                    new_book.append(grant)
                    replaced = True
                continue
            new_book.append(sp)
        if not replaced:
            new_book.append(grant)
        self.spellbook = new_book
        self.high_elf_cantrip = canon_it
        return True, f"Trucchetto razziale dell'Alto Elfo impostato su '{canon_it}' (Intelligenza)."

    def get_breath_weapon_stats(self) -> dict:
        """Restituisce i parametri ufficiali D&D 5e 2014 dell'Arma a Soffio del Draconide (PHB p. 34)."""
        from common.character_schema import compute_dragonborn_breath_weapon_stats
        return compute_dragonborn_breath_weapon_stats(self)

    def use_breath_weapon(self) -> dict:
        """
        Consuma 1 uso dell'Arma a Soffio (riposo breve o lungo) e tira i danni 2d6..5d6
        senza toccare slot incantesimo, Pact Magic, Flexible Casting o Punti Stregoneria.
        """
        from common.starter_equipment import resolve_character_racial_features
        if "breath_weapon" not in resolve_character_racial_features(self):
            return {"ok": False, "reason": "Il personaggio non possiede il privilegio Arma a Soffio (Draconide)."}
        if not isinstance(getattr(self, "custom_resources", None), list):
            self.custom_resources = []
        res_entry = next(
            (
                r for r in self.custom_resources
                if isinstance(r, dict)
                and (
                    str(r.get("racial_feature", "") or "").strip().lower() == "breath_weapon"
                    or str(r.get("name", "") or "").strip().lower() in ("arma a soffio", "breath weapon")
                )
            ),
            None,
        )
        if res_entry is None:
            res_entry = {
                "name": "Arma a Soffio",
                "current": 1,
                "max": 1,
                "reset_on": "short",
                "origin": "racial",
                "racial_feature": "breath_weapon",
            }
            self.custom_resources.append(res_entry)
        cur_uses = int(res_entry.get("current", 0) or 0)
        if cur_uses <= 0:
            return {"ok": False, "reason": "Arma a Soffio già utilizzata (si ricarica con un Riposo Breve o Lungo)."}
        res_entry["current"] = cur_uses - 1

        stats = self.get_breath_weapon_stats()
        dice_n = int(stats["damage_dice"].split("d")[0])
        import random
        rolls = [random.randint(1, 6) for _ in range(dice_n)]
        total = sum(rolls)
        return {
            "ok": True,
            "rolls": rolls,
            "total": total,
            **stats,
            "uses_remaining": res_entry["current"],
            "uses_max": int(res_entry.get("max", 1) or 1),
        }

    def get_item_modifiers(self):
        """Calcola tutti i modificatori passivi derivanti dagli oggetti (equipaggiati e sintonizzati) secondo D&D 5e RAW."""
        from common.item_modifiers import calculate_character_item_modifiers
        return calculate_character_item_modifiers(self)

    def get_attunement_bonuses(self):
        """Calcola i modificatori passivi derivanti dagli oggetti sintonizzati (retrocompatibilità)."""
        mods = self.get_item_modifiers()
        return {
            "bonus_ac": mods.get("bonus_ac", 0),
            "bonus_saves": mods.get("bonus_saves", 0),
            "bonus_stats": mods.get("bonus_stats", {}),
            "set_stats": mods.get("set_stats", {})
        }

    def get_spell_dc_bonus(self) -> int:
        """Restituisce il bonus magico alla CD degli incantesimi conferito dagli oggetti."""
        mods = self.get_item_modifiers()
        return mods.get("bonus_spell_dc", 0)

    def get_spell_attack_bonus(self) -> int:
        """Restituisce il bonus magico al tiro per colpire con incantesimi conferito dagli oggetti."""
        mods = self.get_item_modifiers()
        return mods.get("bonus_spell_attack", 0)

    def get_effective_attribute(self, attr_name):
        from common.item_modifiers import canonical_stat_key
        canon = canonical_stat_key(attr_name)
        base = int(self.attributes.get(canon, 10))
        mods = self.get_item_modifiers()
        if canon in mods.get("set_stats", {}):
            base = max(base, mods["set_stats"][canon])
        if canon in mods.get("bonus_stats", {}):
            base += mods["bonus_stats"][canon]
        return base

    def get_modifier(self, attr_name: str) -> int:
        """Calcola il modificatore d'abilità per la caratteristica richiesta considerando attributi effettivi (oggetti magici, sintonizzazione)."""
        from common.item_modifiers import canonical_stat_key
        canonical = canonical_stat_key(attr_name)
        val = self.get_effective_attribute(canonical)
        return (val - 10) // 2

    def get_effective_ac(self):
        """Restituisce la CA effettiva calcolata da recalculate_ac() considerando armature magiche, scudi e sintonizzazioni."""
        return self.recalculate_ac()

    def get_effective_save_bonus(self, stat_name):
        from common.item_modifiers import canonical_stat_key
        canonical = canonical_stat_key(stat_name)
        stat_val = self.get_effective_attribute(canonical)
        mod = (stat_val - 10) // 2
        mods = self.get_item_modifiers()
        save_bonus = mod + mods.get("bonus_saves", 0)
        prof_saves = [canonical_stat_key(s) for s in getattr(self, "saving_throw_proficiencies", [])]
        from common.dnd5e_tables import entity_get_class_level
        has_diamond_soul = (entity_get_class_level(self, "monaco", "monk") >= 14) or self.has_feat("anima di diamante", "diamond soul")
        if canonical in prof_saves or has_diamond_soul:
            lvl = getattr(self, "level", 1) or 1
            pb = 2 + (max(1, int(lvl)) - 1) // 4
            save_bonus += pb
        return save_bonus

    def recalculate_ac(self):
        """Ricalcola dinamicamente la CA conforme a D&D 5e RAW considerando armature magiche (+1/+2/+3), scudi e oggetti."""
        from common.item_modifiers import compute_effective_ac
        self.ac = compute_effective_ac(self)
        return self.ac

    def check_has_darkvision(self) -> bool:
        """Determina se il personaggio possiede Scurovisione secondo le regole D&D 5e."""
        if getattr(self, "has_darkvision", None) is not None:
            return bool(self.has_darkvision)
        conds = [str(c).lower() for c in getattr(self, "conditions", [])]
        if any("scurovisione" in c or "darkvision" in c for c in conds):
            return True
        race = str(getattr(self, "race", "")).lower()
        dv_races = (
            "elfo", "elf", "nano", "dwarf", "mezzelfo", "half-elf", "mezzorco", 
            "half-orc", "gnomo", "gnome", "tiefling", "drow", "duergar", "aasimar", 
            "tabaxi", "coboldo", "kobold", "bugbear", "hobgoblin", "orco", "orc", 
            "goblin", "genasi del fuoco", "fire genasi", "genasi della terra", "earth genasi",
            "tritone", "triton"
        )
        if any(r in race for r in dv_races):
            return True
        senses = str(getattr(self, "senses", "")).lower()
        if "scurovisione" in senses or "darkvision" in senses:
            return True
        features_list = getattr(self, "features", [])
        if isinstance(features_list, str):
            features_list = [features_list]
        elif not isinstance(features_list, (list, tuple, set)):
            features_list = []
        feats = [str(f).lower() for f in features_list]
        if any("scurovisione" in f or "darkvision" in f for f in feats):
            return True
        traits = [str(t).lower() for t in getattr(self, "traits", [])]
        if any("scurovisione" in t or "darkvision" in t for t in traits):
            return True
        return getattr(self, "vision_radius", 6) > 6

    def update_class_resources_for_level(self, new_level: int):
        """Aggiorna le risorse di classe scalabili usando i livelli reali per singola classe (PHB p. 164)."""
        from common.dnd5e_tables import entity_get_class_level
        if new_level and (not getattr(self, "classes", None)):
            self.level = int(new_level)
        elif new_level and isinstance(getattr(self, "classes", None), dict) and len(self.classes) == 1:
            sole_cls = next(iter(self.classes))
            self.classes[sole_cls] = max(int(self.classes[sole_cls] or 1), int(new_level))
            self.level = sum(int(v or 0) for v in self.classes.values())
        if not hasattr(self, "custom_resources") or not isinstance(self.custom_resources, list):
            self.custom_resources = []

        res_dict = {r.get("name"): r for r in self.custom_resources if isinstance(r, dict)}
        monk_lvl = entity_get_class_level(self, "monaco", "monk")
        barb_lvl = entity_get_class_level(self, "barbar", "barbarian")
        pal_lvl = entity_get_class_level(self, "paladin", "paladino")
        cler_lvl = entity_get_class_level(self, "chieric", "cleric")
        f_lvl = entity_get_class_level(self, "guerrier", "fighter")
        druid_lvl = entity_get_class_level(self, "druid", "druido")
        bard_lvl = entity_get_class_level(self, "bard", "bardo")
        sorc_lvl = entity_get_class_level(self, "stregon", "sorcerer")
        war_lvl = entity_get_class_level(self, "warlock")

        if monk_lvl > 0:
            ki = res_dict.get("Punti Ki") or res_dict.get("Ki")
            if ki:
                ki["max"] = monk_lvl
                ki["current"] = min(ki["max"], ki.get("current", monk_lvl))
            elif monk_lvl >= 2:
                self.custom_resources.append({"name": "Punti Ki", "current": monk_lvl, "max": monk_lvl, "reset_on": "short"})
        if barb_lvl > 0:
            max_r = 2 if barb_lvl < 3 else (3 if barb_lvl < 6 else (4 if barb_lvl < 12 else (5 if barb_lvl < 17 else (6 if barb_lvl < 20 else 99))))
            rage = res_dict.get("Ire") or res_dict.get("Ira") or res_dict.get("Rage") or res_dict.get("Ira (Rage)")
            if rage:
                rage["max"] = max_r
                rage["current"] = min(max_r, rage.get("current", max_r))
            else:
                self.custom_resources.append({"name": "Ira (Rage)", "current": max_r, "max": max_r, "reset_on": "long"})
        if pal_lvl > 0:
            loh = res_dict.get("Imposizione delle Mani") or res_dict.get("Mani Curative") or res_dict.get("Mani Curative (Lay on Hands)")
            if loh:
                loh["max"] = pal_lvl * 5
                loh["current"] = min(loh["max"], loh.get("current", loh["max"]))
            else:
                self.custom_resources.append({"name": "Mani Curative (Lay on Hands)", "current": pal_lvl * 5, "max": pal_lvl * 5, "reset_on": "long"})

        cd_cler = (1 if cler_lvl < 6 else (2 if cler_lvl < 18 else 3)) if cler_lvl >= 2 else 0
        cd_pal = 1 if pal_lvl >= 3 else 0
        cd_uses = max(cd_cler, cd_pal)
        if cd_uses > 0:
            ch = res_dict.get("Canale di Divinità") or res_dict.get("Incanalare Divinità")
            if ch:
                ch["max"] = cd_uses
                ch["current"] = min(cd_uses, ch.get("current", cd_uses))
            else:
                self.custom_resources.append({"name": "Canale di Divinità", "current": cd_uses, "max": cd_uses, "reset_on": "short"})

        if f_lvl > 0:
            act = 2 if f_lvl >= 17 else 1
            asurge = res_dict.get("Azione Impetuosa (Action Surge)") or res_dict.get("Azione Impetuosa") or res_dict.get("Action Surge")
            if asurge:
                asurge["max"] = act
                asurge["current"] = min(act, asurge.get("current", act))
            elif f_lvl >= 2:
                self.custom_resources.append({"name": "Azione Impetuosa (Action Surge)", "current": act, "max": act, "reset_on": "short"})
            ind_uses = 1 if f_lvl < 13 else (2 if f_lvl < 17 else 3)
            ind = res_dict.get("Indomito (Indomitable)") or res_dict.get("Indomito") or res_dict.get("Indomitable")
            if ind:
                ind["max"] = ind_uses
                ind["current"] = min(ind_uses, ind.get("current", ind_uses))
            elif f_lvl >= 9:
                self.custom_resources.append({"name": "Indomito (Indomitable)", "current": ind_uses, "max": ind_uses, "reset_on": "long"})
        if druid_lvl >= 2 and not res_dict.get("Forma Selvatica"):
            self.custom_resources.append({"name": "Forma Selvatica", "current": 2, "max": 2, "reset_on": "short"})
        if bard_lvl >= 5:
            binsp = res_dict.get("Ispirazione Bardica") or res_dict.get("Bardic Inspiration")
            if binsp:
                binsp["reset_on"] = "short"
        if sorc_lvl >= 2:
            sp = res_dict.get("Punti Stregoneria") or res_dict.get("Sorcery Points")
            if sp:
                sp["max"] = sorc_lvl
                sp["current"] = min(sp["max"], sp.get("current", sp["max"]))
            else:
                self.custom_resources.append({"name": "Punti Stregoneria", "current": sorc_lvl, "max": sorc_lvl, "reset_on": "long"})
        if war_lvl >= 11:
            for min_lvl, slot_lvl in ((11, 6), (13, 7), (15, 8), (17, 9)):
                if war_lvl >= min_lvl:
                    name = f"Arcanum Mistico ({slot_lvl}° liv)"
                    if name not in res_dict:
                        self.custom_resources.append({"name": name, "current": 1, "max": 1, "reset_on": "long"})

    def get_carried_weight(self) -> float:
        """
        Calcola il peso totale trasportato sul corpo dal personaggio (in lbs).
        Delega alla funzione condivisa in common.character_schema.compute_carried_weight_from_sheet.
        """
        from common.character_schema import compute_carried_weight_from_sheet
        sheet_data = {
            "currency": getattr(self, "currency", {}),
            "inventory_grid": getattr(self, "inventory_grid", []),
        }
        return compute_carried_weight_from_sheet(
            sheet_data,
            backpack_dropped=getattr(self, "backpack_dropped", False),
        )

    def find_ammunition(self, weapon_name: str, include_empty: bool = False):
        """Trova le munizioni corrispondenti a un'arma (es. frecce per archi, dardi per balestre)."""
        w_lower = str(weapon_name).lower()
        target_ammo = None
        if any(k in w_lower for k in ["arco", "bow"]):
            target_ammo = ["frecc", "arrow"]
        elif any(k in w_lower for k in ["balestra", "crossbow"]):
            target_ammo = ["dard", "bolt"]
        elif any(k in w_lower for k in ["fionda", "sling"]):
            target_ammo = ["proiettil", "bullet", "sassi"]
            
        if not target_ammo:
            return None, None
            
        empty_match = (None, None)
        for idx, it in enumerate(getattr(self, "inventory_grid", [])):
            if not it or not isinstance(it, dict):
                continue
            nm = str(it.get("name", "")).lower()
            try:
                qty = int(it.get("qty", 0))
            except (ValueError, TypeError):
                qty = 0
            if any(t in nm for t in target_ammo):
                if qty > 0:
                    return it, idx
                elif empty_match[0] is None:
                    empty_match = (it, idx)
        if include_empty and empty_match[0] is not None:
            return empty_match
        return None, None

    def get_container_contents_weight(self, container_key: str) -> float:
        """Restituisce la somma dei pesi degli oggetti collocati in uno specifico contenitore."""
        tot = 0.0
        for item in getattr(self, "inventory_grid", []):
            if not item or not isinstance(item, dict):
                continue
            if item.get("_coins_synced") and hasattr(self, "currency") and isinstance(self.currency, dict) and sum(max(0, int(v)) for v in self.currency.values() if isinstance(v, (int, float, str)) and str(v).isdigit()) > 0:
                continue
            c = item.get("container")
            if not c:
                itype = str(item.get("type", "")).strip().lower()
                c = "equipped" if itype in ("arma", "armatura", "scudo", "weapon", "armor", "shield") else "backpack"
            if c == container_key:
                try:
                    w = float(item.get("weight", 0.0) or 0.0)
                    if w <= 0.0 and item.get("name"):
                        from common.starter_equipment import lookup_standard_weight
                        w = lookup_standard_weight(item.get("name", ""))
                    qty = int(item.get("qty", 1) or 1)
                    tot += w * qty
                except (ValueError, TypeError):
                    pass
        return round(tot, 2)

    def get_encumbrance_status(self) -> dict:
        """
        Calcola lo scaglione di ingombro secondo la Regola Variante 5e (PHB p. 176):
        - Normale: fino a FOR * 5 lbs
        - Ingombrato: fino a FOR * 10 lbs (-10 ft / -3 m velocità)
        - Gravemente Ingombrato: fino a FOR * 15 lbs (-20 ft / -6 m velocità, Svantaggio prove/attacchi FOR/DES/COS)
        - Sovraccarico: oltre FOR * 15 lbs (Velocità ridotta a 0)
        """
        size_mults = {
            "tiny": 0.5, "minuscola": 0.5, "piccolissima": 0.5,
            "small": 1.0, "piccola": 1.0,
            "medium": 1.0, "media": 1.0,
            "large": 2.0, "grande": 2.0,
            "huge": 4.0, "enorme": 4.0,
            "gargantuan": 8.0, "mastodontica": 8.0
        }
        sz = str(getattr(self, "size", "medium") or "medium").lower().strip()
        size_mult = size_mults.get(sz, 1.0)
        from common.subclass_and_race_rules import get_powerful_build_multiplier
        size_mult *= get_powerful_build_multiplier(self)
        
        strength = max(1, self.get_effective_attribute("FOR"))
        limit_normal = strength * 5.0 * size_mult
        limit_encumbered = strength * 10.0 * size_mult
        limit_max = strength * 15.0 * size_mult
        
        carried = self.get_carried_weight()
        backpack_dropped = getattr(self, "backpack_dropped", False)
        
        if carried <= limit_normal:
            tier = "normal"
            penalty_ft = 0
            penalty_m = 0.0
            disadvantage = False
            color = "#10B981"
        elif carried <= limit_encumbered:
            tier = "encumbered"
            penalty_ft = 10
            penalty_m = 3.0
            disadvantage = False
            color = "#F59E0B"
        elif carried <= limit_max:
            tier = "heavily_encumbered"
            penalty_ft = 20
            penalty_m = 6.0
            disadvantage = True
            color = "#EF4444"
        else:
            tier = "overloaded"
            penalty_ft = 999
            penalty_m = 999.0
            disadvantage = True
            color = "#DC2626"
            
        boh_weight = self.get_container_contents_weight("bag_of_holding")
        haversack_weight = self.get_container_contents_weight("haversack")
        mount_weight = self.get_container_contents_weight("mount")
        backpack_weight = self.get_container_contents_weight("backpack")
        
        return {
            "tier": tier,
            "carried_weight": carried,
            "limit_normal": limit_normal,
            "limit_encumbered": limit_encumbered,
            "limit_max": limit_max,
            "speed_penalty_ft": penalty_ft,
            "speed_penalty_m": penalty_m,
            "disadvantage": disadvantage,
            "color": color,
            "backpack_dropped": backpack_dropped,
            "backpack_weight": backpack_weight,
            "boh_weight": boh_weight,
            "boh_max": 500.0,
            "boh_overloaded": (boh_weight > 500.0),
            "haversack_weight": haversack_weight,
            "mount_weight": mount_weight
        }

    def get_effective_speed(self) -> int | float:
        """
        Calcola la velocità di movimento effettiva del personaggio (in ft o m)
        applicando bonus magici degli oggetti, le penalità dell'Ingombro (PHB p. 176) e dell'Affaticamento (Exhaustion).
        """
        base_speed = float(getattr(self, "speed", 30) or 30)
        unit = getattr(self, "speed_unit", "ft")
        mods = self.get_item_modifiers() if hasattr(self, "get_item_modifiers") else {}
        bonus_spd = float(mods.get("bonus_speed", 0))
        if unit == "m" and abs(bonus_spd) >= 5.0:
            bonus_spd = round(bonus_spd * 0.3, 1)
        base_speed += bonus_spd
        from common.feats_and_classes import get_entity_speed_bonus_ft, get_armor_nonproficiency_penalties
        class_feat_ft = get_entity_speed_bonus_ft(self)
        str_pen_ft = get_armor_nonproficiency_penalties(self).get("str_speed_penalty", 0)
        net_ft = class_feat_ft - str_pen_ft
        if unit == "m":
            base_speed += round(net_ft * 0.3, 1)
        else:
            base_speed += net_ft
        self._speed_bonuses_applied = bool(net_ft != 0)
        enc = self.get_encumbrance_status()
        
        if enc["tier"] == "overloaded":
            return 0 if unit == "ft" else 0.0
            
        penalty = enc["speed_penalty_m"] if unit == "m" else enc["speed_penalty_ft"]
        eff = max(0.0, base_speed - penalty)
        
        exh = int(getattr(self, "exhaustion_level", 0) or 0)
        if exh >= 5:
            return 0 if unit == "ft" else 0.0
        elif exh >= 2:
            eff = eff / 2.0
            
        return int(round(eff)) if unit == "ft" else round(eff, 1)

    def toggle_drop_backpack(self) -> bool:
        """Inverte lo stato dello zaino (a terra vs indossato)."""
        self.backpack_dropped = not getattr(self, "backpack_dropped", False)
        return self.backpack_dropped

    def toggle_light(self, preset_key: str = "torch") -> tuple[bool, str, dict]:
        """
        Attiva o spegne la sorgente di luce portatile (Torcia, Lanterna, Incantesimo Luce).
        Restituisce (is_active, stato_testo, preset_dict).
        """
        if getattr(self, "active_light", None):
            old = self.active_light
            self.active_light = None
            return False, "spenta", old
        preset = LIGHT_PRESETS.get(preset_key, LIGHT_PRESETS["torch"])
        self.active_light = preset.copy()
        return True, "accesa", self.active_light

    def get_light_specs(self) -> tuple[int, str]:
        """Restituisce (raggio_totale_esagoni, colore_esadecimale)."""
        if not getattr(self, "active_light", None):
            return 0, "#FFD700"
        return self.active_light.get("total_radius", 0), self.active_light.get("color", "#FFD700")

    def spend_hit_die_single(self, die_type: str = None) -> dict:
        """
        Spende 1 singolo Dado Vita D&D 5e (1dY + Mod COS) secondo le regole RAW del Riposo Breve (PHB p. 186).
        Supporta pool multiclasse per tipo di dado ('d10', 'd6', ...) e aggiorna i totali.
        """
        pools = sync_hit_dice_pools(self, allow_scalar_override=True)
        chosen_die = None
        if die_type:
            req = str(die_type).lower().strip()
            if not req.startswith("d") and req.isdigit():
                req = f"d{req}"
            if req not in pools or pools[req]["current"] <= 0:
                return {"success": False, "reason": f"Nessun Dado Vita {req} rimasto"}
            chosen_die = req
        else:
            for dk, pv in pools.items():
                if pv.get("current", 0) > 0:
                    chosen_die = dk
                    break
        if not chosen_die:
            return {"success": False, "reason": "Nessun Dado Vita rimasto"}

        pools[chosen_die]["current"] -= 1
        self.hit_dice_pools = pools
        self.hit_dice_total = sum(v["total"] for v in pools.values())
        self.hit_dice_current = sum(v["current"] for v in pools.values())
        cos_mod = self.get_modifier("COS")

        die_str = chosen_die.lower().replace("d", "")
        sides = int(die_str) if die_str.isdigit() else 8

        import random
        roll = random.randint(1, sides)
        healed = max(1, roll + cos_mod)
        old_hp = self.hp_current
        self.hp_current = min(self.hp_max, self.hp_current + healed)
        actual_gain = self.hp_current - old_hp

        return {
            "success": True,
            "die": f"1d{sides}",
            "die_type": chosen_die,
            "roll": roll,
            "con_mod": cos_mod,
            "healed": healed,
            "actual_gain": actual_gain,
            "hp_current": self.hp_current,
            "hp_max": self.hp_max,
            "hit_dice_left": self.hit_dice_current,
            "hit_dice_total": self.hit_dice_total,
            "hit_dice_pools": pools,
        }

    @property
    def weapons(self):
        return self._weapons

    @weapons.setter
    def weapons(self, value):
        self._weapons_explicit = True
        self._weapons = value if isinstance(value, list) else []

    def sync_weapons_from_inventory(self):
        """
        Riconcilia gli oggetti di tipo Arma presenti in inventory_grid (qty > 0) con self.weapons
        usando `source_item_id` stabile (fallback 1-a-1 per nome per righe legacy senza ID).
        - Non crea duplicati su sincronizzazioni ripetute.
        - Rimuove le righe `synced_from_inventory=True` il cui oggetto sorgente è stato eliminato o ha qty <= 0.
        - Preserva armi manuali (`synced_from_inventory=False`), `proficient_override`, `grip`, nomi/proprietà custom.
        - Mantiene invariata la verifica reale di competenza D&D 5e (TASK-044).
        """
        import re
        from common.character_schema import ensure_inventory_item_id
        from common.item_modifiers import extract_magic_bonus
        from common.feats_and_classes import is_proficient_with_weapon

        if not hasattr(self, "_weapons") or not isinstance(self._weapons, list):
            self._weapons = []
        current_weapons = self._weapons

        active_weapon_items = []
        seen_ids = set()
        for it in (getattr(self, "inventory_grid", []) or []):
            if not it or not isinstance(it, dict):
                continue
            raw_qty = it.get("qty", 1)
            try:
                qty = int(1 if raw_qty is None else raw_qty)
            except (ValueError, TypeError):
                qty = 1
            if qty <= 0:
                continue
            itype = str(it.get("type", "")).strip().lower()
            iname = str(it.get("name", "")).strip()
            if not iname:
                continue
            if itype not in ("arma", "weapon", "arma da mischia", "arma a distanza", "arma semplice", "arma da guerra"):
                continue
            item_id = ensure_inventory_item_id(it, seen_ids)
            active_weapon_items.append((item_id, it, iname, itype))

        active_ids = {iid for iid, _, _, _ in active_weapon_items}

        # Indicizza le righe esistenti per source_item_id e le righe legacy senza source_item_id per nome
        existing_by_source_id = {}
        legacy_by_name = {}
        for w in current_weapons:
            if not isinstance(w, dict):
                continue
            sid = str(w.get("source_item_id", "") or "").strip()
            if sid:
                if sid not in existing_by_source_id:
                    existing_by_source_id[sid] = w
            elif w.get("name"):
                nm = str(w.get("name", "")).strip().lower()
                legacy_by_name.setdefault(nm, []).append(w)

        matched_weapons = set()
        new_synced_rows = []
        # Associa gli oggetti inventario attivi alle righe esistenti o creane di nuove
        for item_id, it, iname, itype in active_weapon_items:
            norm_nm = iname.lower()
            desc = str(it.get("desc", "") or "")
            desc_l = desc.lower()
            w_props = [p for p in (itype, str(it.get("properties", "") or ""), str(it.get("category", "") or ""), desc) if p]
            calc_prof = is_proficient_with_weapon(self, iname, w_props)

            m_bonus = int(it.get("bonus", 0) or 0)
            if m_bonus == 0:
                m_bonus = extract_magic_bonus(iname) or extract_magic_bonus(desc)

            matched_w = existing_by_source_id.get(item_id)
            if matched_w is not None and id(matched_w) in matched_weapons:
                matched_w = None

            if matched_w is None and norm_nm in legacy_by_name:
                while legacy_by_name[norm_nm]:
                    cand = legacy_by_name[norm_nm].pop(0)
                    if id(cand) not in matched_weapons:
                        matched_w = cand
                        matched_w["source_item_id"] = item_id
                        existing_by_source_id[item_id] = matched_w
                        break

            if matched_w is not None:
                matched_weapons.add(id(matched_w))
                if m_bonus > 0 and int(matched_w.get("bonus", 0) or 0) == 0:
                    matched_w["bonus"] = m_bonus
                if "proficient_override" in matched_w:
                    matched_w["proficient"] = bool(matched_w["proficient_override"])
                else:
                    eff_props = [
                        p for p in (
                            *w_props,
                            str(matched_w.get("type", "") or ""),
                            str(matched_w.get("properties", "") or ""),
                        ) if p
                    ]
                    matched_w["proficient"] = is_proficient_with_weapon(self, iname, eff_props)
                matched_w.setdefault("synced_from_inventory", True)
                continue

            # Estrai dado danno dalla descrizione o dal campo damage (es. '1d8', '2d6', '1d12')
            d_match = re.search(r'\b(\d+d\d+)\b', desc_l)
            if not d_match and it.get("damage"):
                d_match = re.search(r'\b(\d+d\d+)\b', str(it.get("damage")).lower())
            dmg_dice = d_match.group(1) if d_match else str(it.get("damage_dice", "1d8"))

            # Estrai tipo di danno
            dmg_type = str(it.get("damage_type", ""))
            if not dmg_type:
                dmg_src = f"{desc_l} {str(it.get('damage', '')).lower()}"
                if "taglient" in dmg_src or "slashing" in dmg_src:
                    dmg_type = "Tagliente"
                elif "perforant" in dmg_src or "piercing" in dmg_src:
                    dmg_type = "Perforante"
                elif "contundent" in dmg_src or "bludgeoning" in dmg_src or "schiacciant" in dmg_src:
                    dmg_type = "Contundente"
                else:
                    dmg_type = "Tagliente"

            is_ranged = any(k in norm_nm or k in desc_l for k in ["arco", "balestra", "fionda", "cerbottana", "gittata", "munizioni", "ranged"])
            is_finesse = any(k in norm_nm or k in desc_l for k in ["stocco", "pugnale", "scimitarra", "spada corta", "frusta", "accurata", "finesse"])
            w_type = "Distanza (Munizioni)" if is_ranged else ("Mischia (Accurata)" if is_finesse else "Mischia")
            ability = "DES" if (is_ranged or is_finesse) else "FOR"

            new_w = {
                "name": iname,
                "type": w_type,
                "ability": ability,
                "damage_dice": dmg_dice,
                "damage_type": dmg_type,
                "bonus": m_bonus,
                "proficient": calc_prof,
                "synced_from_inventory": True,
                "source_item_id": item_id,
            }
            new_synced_rows.append(new_w)
            existing_by_source_id[item_id] = new_w
            matched_weapons.add(id(new_w))

        # Costruisci lista riconciliata: preserva righe manuali e righe sincronizzate ancora attive
        reconciled = []
        seen_reconciled_ids = set()
        for w in current_weapons:
            if not isinstance(w, dict):
                continue
            sid = str(w.get("source_item_id", "") or "").strip()
            if w.get("synced_from_inventory"):
                if sid:
                    if sid not in active_ids or sid in seen_reconciled_ids:
                        continue
                    seen_reconciled_ids.add(sid)
                elif id(w) not in matched_weapons:
                    # Riga synced_from_inventory senza oggetto corrispondente nell'inventario attivo -> rimuovi
                    continue
            reconciled.append(w)

        reconciled.extend(new_synced_rows)

        # Aggiorna la competenza anche per armi sincronizzate residue senza override
        for w in reconciled:
            if not isinstance(w, dict) or not w.get("synced_from_inventory") or "proficient_override" in w:
                continue
            if str(w.get("source_item_id", "") or "").strip() in active_ids:
                continue
            wp = [str(w.get("type", "") or ""), str(w.get("properties", "") or "")]
            w["proficient"] = is_proficient_with_weapon(self, w.get("name", ""), wp)

        self._weapons = reconciled


    def to_dict(self):
        import copy
        from common.character_schema import normalize_character_dict
        raw = {}
        extra = self.__dict__.get("_extra_fields")
        if isinstance(extra, dict):
            for ek, ev in extra.items():
                if isinstance(ek, str) and not ek.startswith("_"):
                    raw[ek] = copy.deepcopy(ev)
        for k, v in self.__dict__.items():
            if k.startswith("_"):
                continue
            raw[k] = copy.deepcopy(v)
        has_grid_items = any(isinstance(it, dict) for it in (getattr(self, "inventory_grid", []) or []))
        if (
            self.__dict__.get("_weapons_explicit", False)
            or len(self._weapons) > 0
            or getattr(self, "starting_kit_applied", False)
            or has_grid_items
        ):
            raw["weapons"] = copy.deepcopy(self._weapons)
        raw["proficiency_bonus"] = self.get_proficiency_bonus()
        return normalize_character_dict(raw)
    
    @staticmethod
    def from_dict(data):
        import copy
        from common.character_schema import normalize_character_dict
        has_explicit_weapons = isinstance(data, dict) and "weapons" in data and isinstance(data.get("weapons"), list)
        norm_data = normalize_character_dict(data) if isinstance(data, dict) else {}
        c = Character()
        c._extra_fields = {}
        _alias_keys = {"armor_class", "character_class", "class_name", "current_hp", "gp", "hp", "max_hp", "stats"}
        for key, value in norm_data.items():
            if key == "_extra_fields":
                if isinstance(value, dict):
                    for ek, ev in value.items():
                        if isinstance(ek, str) and ek != "_extra_fields" and not hasattr(c, ek) and ek not in _alias_keys:
                            c._extra_fields[ek] = copy.deepcopy(ev)
                continue
            if hasattr(c, key):
                setattr(c, key, value)
            elif isinstance(key, str) and not key.startswith("_") and key not in _alias_keys:
                c._extra_fields[key] = copy.deepcopy(value)
        if isinstance(data, dict):
            raw_extra = data.get("_extra_fields")
            if isinstance(raw_extra, dict):
                for ek, ev in raw_extra.items():
                    if isinstance(ek, str) and ek != "_extra_fields" and not hasattr(c, ek) and ek not in _alias_keys and ek not in c._extra_fields:
                        c._extra_fields[ek] = copy.deepcopy(ev)
            for ek, ev in data.items():
                if not isinstance(ek, str) or ek == "_extra_fields" or ek.startswith("_") or ek in _alias_keys:
                    continue
                if not hasattr(c, ek) and ek not in norm_data and ek not in c._extra_fields:
                    c._extra_fields[ek] = copy.deepcopy(ev)
        c.proficiency_bonus = c.get_proficiency_bonus()
        # inventory_grid è la fonte autorevole (legacy inventory già migrato da normalize_character_dict)
        if not hasattr(c, "inventory_grid") or not isinstance(c.inventory_grid, list):
            c.inventory_grid = [None] * 25
        else:
            while len(c.inventory_grid) < 25:
                c.inventory_grid.append(None)
        c.inventory = []
        
        if not hasattr(c, "spell_slots"):
            c.spell_slots = {str(i): {"max": 0, "current": 0} for i in range(1, 10)}
        else:
            # Upgrade old format to new format
            for i in range(1, 10):
                lvl = str(i)
                if lvl in c.spell_slots and isinstance(c.spell_slots[lvl], list):
                    c.spell_slots[lvl] = {"max": c.spell_slots[lvl][1], "current": c.spell_slots[lvl][0]}
                elif lvl not in c.spell_slots:
                    c.spell_slots[lvl] = {"max": 0, "current": 0}

        if not hasattr(c, "spellbook") or not isinstance(c.spellbook, list):
            # Try to migrate from spell_list if it exists
            if hasattr(c, "spell_list") and isinstance(c.spell_list, list):
                c.spellbook = c.spell_list
            else:
                c.spellbook = []
        if hasattr(c, "spell_list"):
            delattr(c, "spell_list")

        if not hasattr(c, "skills"):
            c.skills = {
                "Acrobazia": 0, "Addestrare Animali": 0, "Arcano": 0, "Atletica": 0,
                "Furtività": 0, "Indagare": 0, "Inganno": 0, "Intimidire": 0,
                "Intrattenere": 0, "Intuizione": 0, "Medicina": 0, "Natura": 0,
                "Percezione": 0, "Persuasione": 0, "Prestidigitazione": 0,
                "Religione": 0, "Sopravvivenza": 0, "Storia": 0
            }
        
        if not hasattr(c, "hotbar") or not isinstance(c.hotbar, list) or len(c.hotbar) != 10:
            c.hotbar = [""] * 10
            
        if not hasattr(c, "weapons") or not isinstance(c.weapons, list):
            c.weapons = []
            
        if not hasattr(c, "has_inspiration"):
            c.has_inspiration = False
            
        if not hasattr(c, "journal_notes"):
            c.journal_notes = ""
            
        if not hasattr(c, "temp_hp"):
            c.temp_hp = 0
        if not hasattr(c, "exhaustion_level"):
            c.exhaustion_level = 0
        if not hasattr(c, "damage_resistances"):
            c.damage_resistances = []
        if not hasattr(c, "damage_immunities"):
            c.damage_immunities = []
        if not hasattr(c, "damage_vulnerabilities"):
            c.damage_vulnerabilities = []
        if not hasattr(c, "class_resources") or not isinstance(c.class_resources, dict):
            from common.character_schema import compute_barbarian_rage_max
            _r_init = compute_barbarian_rage_max(c)
            c.class_resources = {
                "second_wind": True,
                "action_surge": True,
                "rage_current": _r_init,
                "rage_max": _r_init,
            }
        if not hasattr(c, "custom_resources") or not isinstance(c.custom_resources, list):
            c.custom_resources = []
            c.auto_populate_class_resources()
        if not hasattr(c, "active_effects") or not isinstance(c.active_effects, list):
            c.active_effects = []
        if not hasattr(c, "size") or not c.size:
            c.size = "medium"
        if not hasattr(c, "travel_role"):
            c.travel_role = "Nessuna"
        if not hasattr(c, "marching_order"):
            c.marching_order = "Centro"
        if not hasattr(c, "backpack_dropped"):
            c.backpack_dropped = bool(data.get("backpack_dropped", False))
        if not hasattr(c, "active_light"):
            c.active_light = data.get("active_light", None)

        if "speed_unit" not in data or data.get("speed_unit") not in ("ft", "m"):
            try:
                c.speed_unit = "m" if float(getattr(c, "speed", 30)) <= 12 else "ft"
            except (ValueError, TypeError):
                c.speed_unit = "ft"
            
        explicit_kit_flag = isinstance(data, dict) and "starting_kit_applied" in data
        has_explicit_inventory = isinstance(data, dict) and "inventory_grid" in data
        if (
            not getattr(c, "starting_kit_applied", False)
            and not explicit_kit_flag
            and not has_explicit_inventory
            and not has_explicit_weapons
            and getattr(c, "char_class", None)
            and getattr(c, "level", 1) == 1
        ):
            has_real_items = any(it and it.get("name") != "Zaino Base" for it in c.inventory_grid)
            if not has_real_items and len(getattr(c, "spellbook", [])) == 0:
                from common.starter_equipment import apply_class_and_race_starter_kit
                apply_class_and_race_starter_kit(c)

        c.sync_weapons_from_inventory()

        # Se la lista armi è vuota E non era stata esplicitamente fornita né lo starter kit era già stato applicato,
        # crea armi base compatibili (retrocompatibilità PG legacy senza campo weapons).
        if len(c.weapons) == 0 and not has_explicit_weapons and not getattr(c, "starting_kit_applied", False):
            from common.feats_and_classes import is_proficient_with_weapon
            c_cls = getattr(c, "char_class", "").lower()
            if any(k in c_cls for k in ["mago", "wizard", "stregone", "sorcerer", "warlock"]):
                c._weapons = [
                    {"name": "Bastone Ferrato", "type": "Mischia", "ability": "FOR", "damage_dice": "1d6", "damage_type": "Contundente", "bonus": 0, "proficient": is_proficient_with_weapon(c, "Bastone Ferrato"), "synced_from_inventory": False},
                    {"name": "Pugnale", "type": "Mischia/Lancio", "ability": "DES", "damage_dice": "1d4", "damage_type": "Perforante", "bonus": 0, "proficient": is_proficient_with_weapon(c, "Pugnale"), "synced_from_inventory": False}
                ]
            elif any(k in c_cls for k in ["ladro", "rogue", "ranger", "bardo", "bard"]):
                c._weapons = [
                    {"name": "Stocco", "type": "Mischia (Accurata)", "ability": "DES", "damage_dice": "1d8", "damage_type": "Perforante", "bonus": 0, "proficient": is_proficient_with_weapon(c, "Stocco"), "synced_from_inventory": False},
                    {"name": "Arco Corto", "type": "Distanza (80/320 ft)", "ability": "DES", "damage_dice": "1d6", "damage_type": "Perforante", "bonus": 0, "proficient": is_proficient_with_weapon(c, "Arco Corto"), "synced_from_inventory": False}
                ]
            else:
                c._weapons = [
                    {"name": "Spada Lunga", "type": "Mischia (Versatile 1d10)", "ability": "FOR", "damage_dice": "1d8", "damage_type": "Tagliente", "bonus": 0, "proficient": is_proficient_with_weapon(c, "Spada Lunga"), "synced_from_inventory": False},
                    {"name": "Balestra Leggera", "type": "Distanza (80/320 ft)", "ability": "DES", "damage_dice": "1d8", "damage_type": "Perforante", "bonus": 0, "proficient": is_proficient_with_weapon(c, "Balestra Leggera"), "synced_from_inventory": False}
                ]
        c._weapons_explicit = bool(has_explicit_weapons or getattr(c, "starting_kit_applied", False) or len(c._weapons) > 0)

        return c

class CharacterManager:
    def __init__(self):
        self.characters = []
        self.load_characters()
        
    def _resolve_character_file(self):
        return os.environ.get("DND_CHARACTERS_PATH") or CHARACTER_FILE

    def load_characters(self):
        char_file = self._resolve_character_file()
        data = load_json(char_file, default=[])
        if isinstance(data, list):
            self.characters = [Character.from_dict(d) for d in data if isinstance(d, dict)]
        else:
            self.characters = []

    def save_characters(self):
        char_file = self._resolve_character_file()
        atomic_save_json(char_file, [c.to_dict() for c in self.characters], indent=4, create_backup=True)
            
    def add_character(self, character):
        self.characters.append(character)
        self.save_characters()
        
    def update_character(self, character):
        for i, c in enumerate(self.characters):
            if c.id == character.id:
                self.characters[i] = character
                break
        self.save_characters()
        
    def delete_character(self, character):
        self.characters = [c for c in self.characters if c.id != character.id]
        self.save_characters()

    def get_character_by_id(self, char_id):
        for c in self.characters:
            if c.id == char_id:
                return c
        return None


    def get_character_by_name(self, name):
        for c in self.characters:
            if c.name == name:
                return c
        return None

    def get_or_create(self, name):
        c = self.get_character_by_name(name)
        if not c:
            c = Character(name=name)
            self.add_character(c)
        return c

    def set_active(self, name):
        self.active_character = self.get_or_create(name)
        return self.active_character
