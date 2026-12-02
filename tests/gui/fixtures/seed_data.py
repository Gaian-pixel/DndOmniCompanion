"""Deterministic isolated seed data for autonomous GUI testing (zero production mutation)."""

from __future__ import annotations

from typing import Dict, List


def make_seed_characters() -> List[dict]:
    return [
        {
            "id": "seed_hero_alpha",
            "name": "HeroAlpha",
            "char_class": "Guerriero",
            "level": 3,
            "race": "Umano",
            "campaign": "Bastione di Ferro",
            "ac": 16,
            "hp_max": 28,
            "hp_current": 28,
            "temp_hp": 0,
            "initiative": 2,
            "speed": 30,
            "attributes": {"FOR": 16, "DES": 14, "COS": 14, "INT": 10, "SAG": 12, "CAR": 10},
            "weapons": [
                {"name": "Spada Lunga", "atk": "+5", "dmg": "1d8+3", "dmg_type": "Tagliente"},
                {"name": "Arco Corto", "atk": "+4", "dmg": "1d6+2", "dmg_type": "Perforante"},
            ],
            "inventory_grid": [
                {"name": "Spada Lunga", "type": "Arma", "qty": 1, "equipped": True, "container": "equipped"},
                {"name": "Pozione di Guarigione", "type": "Pozione", "qty": 2, "container": "backpack"},
                None, None, None, None, None, None,
            ],
            "currency": {"MO": 50, "MA": 20, "MR": 0, "ME": 0, "MP": 0},
            "notes": "Seed Hero Alpha",
        },
        {
            "id": "seed_hero_beta",
            "name": "HeroBeta",
            "char_class": "Mago",
            "level": 3,
            "race": "Elfo",
            "campaign": "Accademia Arcana",
            "ac": 13,
            "hp_max": 18,
            "hp_current": 18,
            "temp_hp": 0,
            "initiative": 3,
            "speed": 30,
            "attributes": {"FOR": 8, "DES": 16, "COS": 12, "INT": 16, "SAG": 12, "CAR": 10},
            "spell_slots": {
                "1": {"max": 4, "current": 4},
                "2": {"max": 2, "current": 2},
            },
            "spellbook": [
                {"name": "Dardo Incantato", "level": 1, "prepared": True},
                {"name": "Scudo (Shield)", "level": 1, "prepared": True},
            ],
            "currency": {"MO": 40, "MA": 0, "MR": 0, "ME": 0, "MP": 0},
        "notes": "Seed Hero Beta",
        },
    ]


def make_regression_characters() -> List[dict]:
    """Controlled deterministic character fixture for visual & preview regression tests."""
    return [
        {
            "id": "reg_char_aldric",
            "name": "Aldric Vanguard",
            "char_class": "Paladino",
            "level": 5,
            "race": "Umano",
            "campaign": "Bastione di Ferro",
            "ac": 18,
            "hp_max": 38,
            "hp_current": 38,
            "temp_hp": 0,
            "initiative": 1,
            "speed": 30,
            "speed_unit": "ft",
            "attributes": {"FOR": 18, "DES": 12, "COS": 14, "INT": 10, "SAG": 13, "CAR": 16},
            "weapons": [
                {"name": "Spada Lunga", "atk": "+7", "dmg": "1d8+4", "dmg_type": "Tagliente"},
                {"name": "Giavellotto", "atk": "+7", "dmg": "1d6+4", "dmg_type": "Perforante"},
                {"name": "Martello da Guerra", "atk": "+7", "dmg": "1d8+4", "dmg_type": "Contundente"},
            ],
            "spellbook": [
                {"name": "Benedizione", "level": 1, "prepared": True},
                {"name": "Punizione Collerica", "level": 1, "prepared": True},
            ],
            "inventory_grid": [
                {"name": "Armatura a Piastre", "type": "Armatura", "qty": 1, "equipped": True},
                {"name": "Pozione di Guarigione", "type": "Pozione", "qty": 2, "equipped": False},
                None, None,
            ],
            "currency": {"MO": 75, "MA": 10, "MR": 0, "ME": 0, "MP": 0},
            "notes": "Controlled Paladin fixture",
        },
        {
            "id": "reg_char_lyra",
            "name": "Lyra Starweaver",
            "char_class": "Mago",
            "level": 4,
            "race": "Elfo",
            "campaign": "Accademia Arcana",
            "ac": 13,
            "hp_max": 27,
            "hp_current": 27,
            "temp_hp": 0,
            "initiative": 3,
            "speed": 30,
            "speed_unit": "ft",
            "attributes": {"FOR": 8, "DES": 16, "COS": 14, "INT": 18, "SAG": 12, "CAR": 10},
            "weapons": [
                {"name": "Pugnale", "atk": "+5", "dmg": "1d4+3", "dmg_type": "Perforante"},
            ],
            "spellbook": [
                {"name": "Dardo Incantato", "level": 1, "prepared": True},
                {"name": "Scudo", "level": 1, "prepared": True},
                {"name": "Passo Velato", "level": 2, "prepared": True},
                {"name": "Palla di Fuoco", "level": 3, "prepared": False},
            ],
            "inventory_grid": [
                {"name": "Libro degli Incantesimi", "type": "Focus", "qty": 1, "equipped": True},
                None, None, None,
            ],
            "currency": {"MO": 60, "MA": 0, "MR": 0, "ME": 0, "MP": 0},
            "notes": "Controlled Wizard fixture",
        },
        {
            "id": "reg_char_bram",
            "name": "Bram Ironshield",
            "char_class": "Chierico",
            "level": 3,
            "race": "Nano",
            "campaign": "Monti Tuonanti",
            "ac": 17,
            "hp_max": 24,
            "hp_current": 24,
            "temp_hp": 0,
            "initiative": 0,
            "speed": 25,
            "speed_unit": "ft",
            "attributes": {"FOR": 14, "DES": 10, "COS": 16, "INT": 10, "SAG": 16, "CAR": 12},
            "weapons": [
                {"name": "Mazza", "atk": "+4", "dmg": "1d6+2", "dmg_type": "Contundente"},
                {"name": "Balestra Leggera", "atk": "+2", "dmg": "1d8", "dmg_type": "Perforante"},
            ],
            "spellbook": [
                {"name": "Parola Guaritrice", "level": 1, "prepared": True},
                {"name": "Benevolenza", "level": 1, "prepared": True},
                {"name": "Arma Spirituale", "level": 2, "prepared": True},
            ],
            "inventory_grid": [
                {"name": "Simbolo Sacro", "type": "Focus", "qty": 1, "equipped": True},
                {"name": "Razioni", "type": "Oggetto", "qty": 3, "equipped": False},
                {"name": "Corda di Canapa", "type": "Oggetto", "qty": 1, "equipped": False},
                None,
            ],
            "currency": {"MO": 35, "MA": 5, "MR": 0, "ME": 0, "MP": 0},
            "notes": "Controlled Cleric fixture",
        },
    ]


def make_seed_map(name: str = "Radura di Phandalin") -> dict:
    hexes = []
    for q in range(-3, 5):
        for r in range(-3, 5):
            hexes.append([q, r])
    return {
        "name": name,
        "grid_type": "hex",
        "hex_size": 36,
        "scale_type": "combat",
        "map_scale_type": "combat",
        "hexes": hexes,
        "walls": [[2, 0], [2, 1]],
        "doors": [{"q": 1, "r": 1, "open": False, "locked": False, "secret": False}],
        "fow_enabled": False,
        "fow_revealed": [],
        "spawn_point": [0, 0],
        "room_pins": [{"q": 0, "r": -1, "title": "Ingresso Radura", "text": "Zona sicura di partenza."}],
        "loots": [{"q": -1, "r": 1, "name": "Forziere Isolato", "gold": 15, "items": [{"name": "Torcia", "qty": 2}]}],
    }


def make_seed_campaign(name: str = "Campagna Test Isolata") -> Dict[str, object]:
    return {
        "name": name,
        "description": "Campagna isolata per test GUI automatici.",
        "level_range": "1-3",
        "dm_notes": "Note di test DM.",
        "start_date": {"year": 1492, "month": 1, "day": 1, "hour": 8},
        "start_weather": "Sereno",
        "starting_map_file": "maps/radura_test.json",
        "scenes": [
            {
                "name": "Radura Iniziale",
                "map_file": "maps/radura_test.json",
                "description": "Scena di test VTT.",
            }
        ],
        "encounters": [
            {
                "name": "Imboscata Goblin",
                "description": "Due esploratori goblin tra gli alberi.",
                "monsters": [
                    {"name": "Goblin Esploratore", "hp": 7, "max_hp": 7, "ac": 15, "initiative": 2, "cr": "1/4", "xp": 50}
                ],
            }
        ],
        "quests": [
            {"title": "Scorta il Carro", "status": "Attiva", "description": "Raggiungi Phandalin."}
        ],
        "npcs": [],
        "factions": [],
        "handouts": [],
        "starter_kit": [],
    }
