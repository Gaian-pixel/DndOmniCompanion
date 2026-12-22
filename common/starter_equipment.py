# common/starter_equipment.py
"""
Modulo per la gestione dell'equipaggiamento iniziale, delle armi, delle armature
e degli incantesimi base per classe, razza e campagna (D&D 5e).
"""

# Equipaggiamento iniziale standard D&D 5e per ogni classe
CLASS_STARTING_KITS = {
    "Guerriero": {
        "ac_base": 16, # Cotta di Maglia
        "ac_shield": 2, # Scudo
        "items": [
            {"name": "Cotta di Maglia", "type": "Armatura", "qty": 1, "desc": "Armatura pesante. CA 16.", "weight": 55.0},
            {"name": "Spada Lunga", "type": "Arma", "qty": 1, "desc": "1d8 (versatile 1d10) danni taglienti.", "weight": 3.0},
            {"name": "Scudo", "type": "Scudo", "qty": 1, "desc": "+2 CA quando impugnato.", "weight": 6.0},
            {"name": "Balestra Leggera", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, gittata 24/96m.", "weight": 5.0},
            {"name": "Dardi da Balestra", "type": "Munizioni", "qty": 20, "desc": "Munizioni per balestra.", "weight": 0.075},
            {"name": "Zaino da Esploratore", "type": "Equipaggiamento", "qty": 1, "desc": "Sacco a pelo, acciarino, 10 torce, 10 razioni e corda 15m.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Mago": {
        "ac_base": 10, # 10 + Des
        "ac_shield": 0,
        "items": [
            {"name": "Pugnale", "type": "Arma", "qty": 1, "desc": "1d4 danni perforanti, accurata, leggera.", "weight": 1.0},
            {"name": "Focus Arcano (Bacchetta)", "type": "Focus", "qty": 1, "desc": "Canalizzatore magico per incantesimi.", "weight": 1.0},
            {"name": "Grimorio del Mago", "type": "Oggetto", "qty": 1, "desc": "Tomo contenente tutti gli incantesimi trascritti dal mago.", "weight": 3.0},
            {"name": "Borsa dei Componenti", "type": "Equipaggiamento", "qty": 1, "desc": "Borsello con componenti materiali per incantesimi.", "weight": 2.0},
            {"name": "Zaino da Studioso", "type": "Equipaggiamento", "qty": 1, "desc": "Libro di nozioni, inchiostro, penna d'oca, pergamene, razioni.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Ladro": {
        "ac_base": 11, # Corazza di cuoio 11 + Des
        "ac_shield": 0,
        "items": [
            {"name": "Corazza di Cuoio", "type": "Armatura", "qty": 1, "desc": "Armatura leggera. CA 11 + mod Destrezza.", "weight": 10.0},
            {"name": "Stocco", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, accurata.", "weight": 2.0},
            {"name": "Arco Corto", "type": "Arma", "qty": 1, "desc": "1d6 danni perforanti, gittata 24/96m.", "weight": 2.0},
            {"name": "Frecce", "type": "Munizioni", "qty": 20, "desc": "Frecce per arco corto o lungo.", "weight": 0.05},
            {"name": "Due Pugnali", "type": "Arma", "qty": 2, "desc": "1d4 danni perforanti ciascuno.", "weight": 1.0},
            {"name": "Strumenti da Scasso", "type": "Strumenti", "qty": 1, "desc": "Grimaldelli per forzare serrature e disinnescare trappole.", "weight": 1.0},
            {"name": "Zaino da Scassinatore", "type": "Equipaggiamento", "qty": 1, "desc": "Piede di porco, martello, 10 chiodi, corda 15m, razioni.", "weight": 12.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 15, "desc": "Monete iniziali (15 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Chierico": {
        "ac_base": 14, # Cotta a Scaglie 14 + max 2 Des
        "ac_shield": 2, # Scudo
        "items": [
            {"name": "Cotta a Scaglie", "type": "Armatura", "qty": 1, "desc": "Armatura media. CA 14 + mod Destrezza (max +2).", "weight": 45.0},
            {"name": "Mazza da Guerra", "type": "Arma", "qty": 1, "desc": "1d6 danni schiaccianti.", "weight": 4.0},
            {"name": "Scudo con Emblema", "type": "Scudo", "qty": 1, "desc": "+2 CA quando impugnato.", "weight": 6.0},
            {"name": "Balestra Leggera", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, gittata 24/96m.", "weight": 5.0},
            {"name": "Dardi da Balestra", "type": "Munizioni", "qty": 20, "desc": "Munizioni per balestra.", "weight": 0.075},
            {"name": "Simbolo Sacro", "type": "Focus", "qty": 1, "desc": "Amuleto consacrato della divinità.", "weight": 1.0},
            {"name": "Zaino da Sacerdote", "type": "Equipaggiamento", "qty": 1, "desc": "Coperta, candele, incensiere, vesti, razioni, borraccia.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Barbaro": {
        "ac_base": 10, # Difesa senz'armatura: 10 + Des + Cos
        "ac_shield": 0,
        "items": [
            {"name": "Ascia Bipenne", "type": "Arma", "qty": 1, "desc": "1d12 danni taglienti, pesante, due mani.", "weight": 7.0},
            {"name": "Due Asce da Lancio", "type": "Arma", "qty": 2, "desc": "1d6 danni taglienti ciascuna, gittata 6/18m.", "weight": 2.0},
            {"name": "Quattro Giavellotti", "type": "Arma", "qty": 4, "desc": "1d6 danni perforanti ciascuno, gittata 9/36m.", "weight": 2.0},
            {"name": "Zaino da Esploratore", "type": "Equipaggiamento", "qty": 1, "desc": "Sacco a pelo, torce, razioni, acciarino, corda 15m.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Bardo": {
        "ac_base": 11, # Corazza di cuoio 11 + Des
        "ac_shield": 0,
        "items": [
            {"name": "Corazza di Cuoio", "type": "Armatura", "qty": 1, "desc": "Armatura leggera. CA 11 + mod Destrezza.", "weight": 10.0},
            {"name": "Stocco", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, accurata.", "weight": 2.0},
            {"name": "Pugnale", "type": "Arma", "qty": 1, "desc": "1d4 danni perforanti.", "weight": 1.0},
            {"name": "Liuto", "type": "Strumento", "qty": 1, "desc": "Strumento musicale e focus per incantesimi del bardo.", "weight": 2.0},
            {"name": "Zaino da Intrattenitore", "type": "Equipaggiamento", "qty": 1, "desc": "Costume, candele, razioni, borraccia.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 15, "desc": "Monete iniziali (15 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Druido": {
        "ac_base": 11, # Cuoio 11 + Des
        "ac_shield": 2, # Scudo di legno
        "items": [
            {"name": "Corazza di Cuoio", "type": "Armatura", "qty": 1, "desc": "Armatura leggera. CA 11 + mod Destrezza.", "weight": 10.0},
            {"name": "Scudo di Legno", "type": "Scudo", "qty": 1, "desc": "+2 CA quando impugnato (non di metallo).", "weight": 5.0},
            {"name": "Scimitarra", "type": "Arma", "qty": 1, "desc": "1d6 danni taglienti, accurata, leggera.", "weight": 3.0},
            {"name": "Focus Druidico", "type": "Focus", "qty": 1, "desc": "Bastone di tasso o ramoscello di vischio.", "weight": 1.0},
            {"name": "Zaino da Esploratore", "type": "Equipaggiamento", "qty": 1, "desc": "Sacco a pelo, razioni, borraccia, corda 15m.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Monaco": {
        "ac_base": 10, # Senz'armatura: 10 + Des + Sag
        "ac_shield": 0,
        "items": [
            {"name": "Spada Corta", "type": "Arma", "qty": 1, "desc": "1d6 danni perforanti, accurata, leggera.", "weight": 2.0},
            {"name": "Dieci Dardi", "type": "Arma", "qty": 10, "desc": "1d4 danni perforanti ciascuno, gittata 6/18m.", "weight": 0.25},
            {"name": "Zaino da Esploratore", "type": "Equipaggiamento", "qty": 1, "desc": "Sacco a pelo, razioni, borraccia, acciarino.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 5, "desc": "Monete iniziali (5 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Paladino": {
        "ac_base": 16, # Cotta di maglia
        "ac_shield": 2, # Scudo
        "items": [
            {"name": "Cotta di Maglia", "type": "Armatura", "qty": 1, "desc": "Armatura pesante. CA 16.", "weight": 55.0},
            {"name": "Spada Lunga", "type": "Arma", "qty": 1, "desc": "1d8 (versatile 1d10) danni taglienti.", "weight": 3.0},
            {"name": "Scudo con Emblema", "type": "Scudo", "qty": 1, "desc": "+2 CA quando impugnato.", "weight": 6.0},
            {"name": "Cinque Giavellotti", "type": "Arma", "qty": 5, "desc": "1d6 danni perforanti ciascuno, gittata 9/36m.", "weight": 2.0},
            {"name": "Simbolo Sacro", "type": "Focus", "qty": 1, "desc": "Emblema consacrato.", "weight": 1.0},
            {"name": "Zaino da Sacerdote", "type": "Equipaggiamento", "qty": 1, "desc": "Coperta, candele, incensiere, vesti, razioni.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Ranger": {
        "ac_base": 14, # Cotta a Scaglie 14 + max 2 Des
        "ac_shield": 0,
        "items": [
            {"name": "Cotta a Scaglie", "type": "Armatura", "qty": 1, "desc": "Armatura media. CA 14 + mod Destrezza (max +2).", "weight": 45.0},
            {"name": "Due Spade Corte", "type": "Arma", "qty": 2, "desc": "1d6 danni perforanti ciascuna, accurate, leggere.", "weight": 2.0},
            {"name": "Arco Lungo", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, gittata 45/180m, pesante, due mani.", "weight": 2.0},
            {"name": "Frecce", "type": "Munizioni", "qty": 20, "desc": "Faretra con 20 frecce.", "weight": 0.05},
            {"name": "Zaino da Esploratore", "type": "Equipaggiamento", "qty": 1, "desc": "Sacco a pelo, corda 15m, torce, razioni, borraccia.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Stregone": {
        "ac_base": 10, # 10 + Des
        "ac_shield": 0,
        "items": [
            {"name": "Balestra Leggera", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, gittata 24/96m.", "weight": 5.0},
            {"name": "Dardi da Balestra", "type": "Munizioni", "qty": 20, "desc": "Munizioni per balestra.", "weight": 0.075},
            {"name": "Due Pugnali", "type": "Arma", "qty": 2, "desc": "1d4 danni perforanti ciascuno.", "weight": 1.0},
            {"name": "Focus Arcano (Cristallo)", "type": "Focus", "qty": 1, "desc": "Focus arcano per incanalare la magia innata.", "weight": 1.0},
            {"name": "Zaino da Esploratore Sotterraneo", "type": "Equipaggiamento", "qty": 1, "desc": "Torce, acciarino, razioni, corda 15m.", "weight": 12.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Warlock": {
        "ac_base": 11, # Corazza di cuoio 11 + Des
        "ac_shield": 0,
        "items": [
            {"name": "Corazza di Cuoio", "type": "Armatura", "qty": 1, "desc": "Armatura leggera. CA 11 + mod Destrezza.", "weight": 10.0},
            {"name": "Balestra Leggera", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, gittata 24/96m.", "weight": 5.0},
            {"name": "Dardi da Balestra", "type": "Munizioni", "qty": 20, "desc": "Munizioni per balestra.", "weight": 0.075},
            {"name": "Due Pugnali", "type": "Arma", "qty": 2, "desc": "1d4 danni perforanti ciascuno.", "weight": 1.0},
            {"name": "Focus Arcano (Verga)", "type": "Focus", "qty": 1, "desc": "Canale del patto con l'entità ultraterrena.", "weight": 2.0},
            {"name": "Zaino da Studioso", "type": "Equipaggiamento", "qty": 1, "desc": "Libro, inchiostro, penna, pergamene, razioni.", "weight": 10.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    },
    "Artefice": {
        "ac_base": 14, # Corazza a Scaglie 14 + Des (max 2)
        "ac_shield": 0,
        "items": [
            {"name": "Corazza a Scaglie", "type": "Armatura", "qty": 1, "desc": "Armatura media. CA 14 + mod Destrezza (max 2).", "weight": 45.0},
            {"name": "Balestra Leggera", "type": "Arma", "qty": 1, "desc": "1d8 danni perforanti, gittata 24/96m.", "weight": 5.0},
            {"name": "Dardi da Balestra", "type": "Munizioni", "qty": 20, "desc": "Munizioni per balestra.", "weight": 0.075},
            {"name": "Due Pugnali", "type": "Arma", "qty": 2, "desc": "1d4 danni perforanti ciascuno.", "weight": 1.0},
            {"name": "Strumenti da Scasso", "type": "Strumenti", "qty": 1, "desc": "Grimaldelli per serrature.", "weight": 1.0},
            {"name": "Strumenti da Fabbro", "type": "Strumenti", "qty": 1, "desc": "Attrezzi per forgiare e incantare oggetti.", "weight": 8.0},
            {"name": "Zaino da Esploratore Sotterraneo", "type": "Equipaggiamento", "qty": 1, "desc": "Torce, acciarino, razioni, corda 15m.", "weight": 12.0},
            {"name": "Monete d'Oro", "type": "Valuta", "qty": 10, "desc": "Monete iniziali (10 MO).", "weight": 0.02, "_coins_synced": True}
        ]
    }
}

# Incantesimi e Trucchetti iniziali per classe (Livello 1)
CLASS_STARTING_SPELLS = {
    "Mago": {
        "slots_lvl1": 2,
        "spells": [
            {"name": "Dardo di Fuoco", "level": 0, "time": "1 Azione", "range": "36m", "desc": "Scaglia un dardo infuocato: tiro per colpire a distanza, 1d10 danni da fuoco."},
            {"name": "Raggio di Gelo", "level": 0, "time": "1 Azione", "range": "18m", "desc": "1d8 danni da freddo e riduce la velocità del bersaglio di 3m fino al prossimo turno."},
            {"name": "Mano Magica", "level": 0, "time": "1 Azione", "range": "9m", "desc": "Crea una mano spettrale che può manipolare oggetti fino a 4.5kg."},
            {"name": "Dardo Incantato", "level": 1, "time": "1 Azione", "range": "36m", "desc": "Crea 3 dardi luminosi che colpiscono automaticamente infliggendo 1d4+1 danni da forza ciascuno."},
            {"name": "Scudo", "level": 1, "time": "1 Reazione", "range": "Personale", "desc": "Conferisce +5 CA fino all'inizio del tuo prossimo turno e annulla i dardi incantati."},
            {"name": "Armatura Magica", "level": 1, "time": "1 Azione", "range": "Contatto", "desc": "La CA base di una creatura consenziente senz'armatura diventa 13 + mod Destrezza per 8 ore."},
            {"name": "Mani Brucianti", "level": 1, "time": "1 Azione", "range": "Cono 4.5m", "desc": "Fiamme escono dalle tue dita infliggendo 3d6 danni da fuoco (TS Destrezza dimezza)."},
            {"name": "Sonno", "level": 1, "time": "1 Azione", "range": "27m", "desc": "Addormenta creature per un totale di 5d8 Punti Ferita per 1 minuto senza tiro salvezza."},
            {"name": "Individuazione del Magico", "level": 1, "time": "1 Azione (Rituale)", "range": "Personale", "desc": "Percepisci la presenza e la scuola della magia entro 9m per 10 minuti."}
        ]
    },
    "Chierico": {
        "slots_lvl1": 2,
        "spells": [
            {"name": "Fiamma Sacra", "level": 0, "time": "1 Azione", "range": "18m", "desc": "Radiazione luminosa discende sul nemico: 1d8 danni radiosi (TS Destrezza nega)."},
            {"name": "Guida", "level": 0, "time": "1 Azione", "range": "Contatto", "desc": "Il bersaglio aggiunge 1d4 a una prova di caratteristica a sua scelta entro 1 minuto."},
            {"name": "Taumaturgia", "level": 0, "time": "1 Azione", "range": "9m", "desc": "Manifesta piccoli prodigi sovrannaturali, sussurri ultraterreni o amplifica la voce."},
            {"name": "Cura Ferite", "level": 1, "time": "1 Azione", "range": "Contatto", "desc": "Una creatura recupera 1d8 + mod Saggezza Punti Ferita."},
            {"name": "Parola Guaritrice", "level": 1, "time": "1 Azione Bonus", "range": "18m", "desc": "Cura a distanza una creatura visibile per 1d4 + mod Saggezza Punti Ferita."},
            {"name": "Benedizione", "level": 1, "time": "1 Azione", "range": "9m", "desc": "Fino a 3 creature aggiungono 1d4 a tutti i tiri per colpire e tiri salvezza per 1 minuto (Concentrazione)."},
            {"name": "Scudo della Fede", "level": 1, "time": "1 Azione Bonus", "range": "18m", "desc": "Un campo scintillante circonda una creatura conferendo +2 CA per 10 minuti."}
        ]
    },
    "Stregone": {
        "slots_lvl1": 2,
        "spells": [
            {"name": "Dardo di Fuoco", "level": 0, "time": "1 Azione", "range": "36m", "desc": "Scaglia fiamme per 1d10 danni da fuoco a distanza."},
            {"name": "Luce", "level": 0, "time": "1 Azione", "range": "Contatto", "desc": "Un oggetto tocca emette luce intensa per 6m e fioca per altri 6m per 1 ora."},
            {"name": "Illusione Minore", "level": 0, "time": "1 Azione", "range": "9m", "desc": "Crea un suono o un'immagine ottica statica entro un cubo di 1.5m per 1 minuto."},
            {"name": "Spruzzo Velenoso", "level": 0, "time": "1 Azione", "range": "3m", "desc": "Proietta gas nocivo infliggendo 1d12 danni da veleno (TS Costituzione nega)."},
            {"name": "Dardo Incantato", "level": 1, "time": "1 Azione", "range": "36m", "desc": "3 dardi da 1d4+1 danni da forza ciascuno infallibili."},
            {"name": "Onda Tonante", "level": 1, "time": "1 Azione", "range": "Cubo 4.5m", "desc": "2d8 danni da tuono e spinge indietro di 3m le creature che falliscono il TS Costituzione."}
        ]
    },
    "Warlock": {
        "pact_slots": {"max": 1, "level": 1},
        "spells": [
            {"name": "Deflagrazione Occulta", "level": 0, "time": "1 Azione", "range": "36m", "desc": "Un raggio di energia crepitante infligge 1d10 danni da forza a distanza."},
            {"name": "Tocco Gelido", "level": 0, "time": "1 Azione", "range": "36m", "desc": "1d8 danni necrotici e impedisce al bersaglio di recuperare PF fino al prossimo turno."},
            {"name": "Sortilegio", "level": 1, "time": "1 Azione Bonus", "range": "27m", "desc": "Maledice un nemico: subisce 1d6 danni necrotici extra ogni volta che lo colpisci."},
            {"name": "Braccia di Hadar", "level": 1, "time": "1 Azione", "range": "Raggio 3m", "desc": "Tentacoli oscuri infliggono 2d6 danni da forza e negano le reazioni (TS Forza)."}
        ]
    },
    "Bardo": {
        "slots_lvl1": 2,
        "spells": [
            {"name": "Beffa Crudele", "level": 0, "time": "1 Azione", "range": "18m", "desc": "Insulti intrisi di magia infliggono 1d4 psichici e svantaggio al prossimo attacco (TS Saggezza)."},
            {"name": "Luci Danzanti", "level": 0, "time": "1 Azione", "range": "36m", "desc": "Crea fino a 4 luci simili a torce o lanterne che si muovono a tuo comando."},
            {"name": "Cura Ferite", "level": 1, "time": "1 Azione", "range": "Contatto", "desc": "Ripristina 1d8 + mod Carisma Punti Ferita."},
            {"name": "Risata Incontenibile di Tasha", "level": 1, "time": "1 Azione", "range": "9m", "desc": "La creatura cade prona, incapace di agire e colta da riso compulsivo (TS Saggezza)."},
            {"name": "Sonno", "level": 1, "time": "1 Azione", "range": "27m", "desc": "Addormenta 5d8 PF di creature per 1 minuto."},
            {"name": "Onda Tonante", "level": 1, "time": "1 Azione", "range": "Cubo 4.5m", "desc": "2d8 danni da tuono in un'area cubica di 4.5m."}
        ]
    },
    "Druido": {
        "slots_lvl1": 2,
        "spells": [
            {"name": "Randello Magico", "level": 0, "time": "1 Azione Bonus", "range": "Contatto", "desc": "Un bastone o clava diventa magico, usa Saggezza per colpire e infligge 1d8 + mod Sag."},
            {"name": "Produrre Fiamma", "level": 0, "time": "1 Azione", "range": "Personale/9m", "desc": "Una fiamma appare nella tua mano fa luce o può essere lanciata per 1d8 danni da fuoco."},
            {"name": "Cura Ferite", "level": 1, "time": "1 Azione", "range": "Contatto", "desc": "Ripristina 1d8 + mod Saggezza Punti Ferita."},
            {"name": "Intralciare", "level": 1, "time": "1 Azione", "range": "27m", "desc": "Erbe e viticci trattengono le creature in un quadrato di 6m (TS Forza)."},
            {"name": "Bacche Benefiche", "level": 1, "time": "1 Azione", "range": "Contatto", "desc": "Crea 10 bacche magiche: ciascuna cura 1 PF e fornisce nutrimento per un giorno intero."}
        ]
    },
    "Artefice": {
        "slots_lvl1": 2,
        "spells": [
            {"name": "Guida", "level": 0, "time": "1 Azione", "range": "Contatto", "desc": "+1d4 a una prova di caratteristica."},
            {"name": "Mano Magica", "level": 0, "time": "1 Azione", "range": "9m", "desc": "Mano spettrale che manipola oggetti fino a 4.5kg."},
            {"name": "Cura Ferite", "level": 1, "time": "1 Azione", "range": "Contatto", "desc": "Cura 1d8 + mod Intelligenza PF."},
            {"name": "Ritirata Rapida", "level": 1, "time": "1 Azione Bonus", "range": "Personale", "desc": "Azione di Scatto come azione bonus."}
        ]
    }
}

# Aliasing bilingue per classi (Italiano <-> Inglese)
_CLASS_NAME_ALIASES = {
    "Fighter": "Guerriero",
    "Wizard": "Mago",
    "Rogue": "Ladro",
    "Cleric": "Chierico",
    "Barbarian": "Barbaro",
    "Bard": "Bardo",
    "Paladin": "Paladino",
    "Ranger": "Ranger",
    "Druid": "Druido",
    "Monk": "Monaco",
    "Sorcerer": "Stregone",
    "Warlock": "Warlock",
    "Artificer": "Artefice"
}
for _en, _it in _CLASS_NAME_ALIASES.items():
    if _it in CLASS_STARTING_KITS and _en not in CLASS_STARTING_KITS:
        CLASS_STARTING_KITS[_en] = CLASS_STARTING_KITS[_it]
    if _it in CLASS_STARTING_SPELLS and _en not in CLASS_STARTING_SPELLS:
        CLASS_STARTING_SPELLS[_en] = CLASS_STARTING_SPELLS[_it]

def _format_it_spell_title(name: str) -> str:
    """Normalizza le particelle italiane maiuscole provenienti da SPELL_EN_TO_IT (es. 'Dardo Di Fuoco' -> 'Dardo di Fuoco')."""
    txt = str(name or "").strip()
    for cap_tok, low_tok in ((" Di ", " di "), (" Dei ", " dei "), (" Del ", " del "), (" Delle ", " delle "), (" Della ", " della "), (" Degli ", " degli ")):
        txt = txt.replace(cap_tok, low_tok)
    return txt


_WIZARD_CANTRIPS_CACHE = None


def get_supported_wizard_cantrips():
    """
    Restituisce i trucchetti (livello 0) supportati della lista del Mago dal catalogo offline SRD/5e
    come lista di dict: {'name_it', 'name_en', 'time', 'range', 'desc'}.
    """
    global _WIZARD_CANTRIPS_CACHE
    if _WIZARD_CANTRIPS_CACHE is not None:
        return [dict(c) for c in _WIZARD_CANTRIPS_CACHE]
    from common.srd_offline import SPELL_EN_TO_IT, get_all_spells_offline

    results = []
    seen_en = set()
    for sp in get_all_spells_offline():
        if not isinstance(sp, dict):
            continue
        try:
            lvl_i = int(sp.get("level_int", 99))
        except (ValueError, TypeError):
            continue
        if lvl_i != 0:
            continue
        sp_cls = str(sp.get("class", "") or sp.get("dnd_class", "")).lower()
        if "wizard" not in sp_cls and "mago" not in sp_cls:
            continue
        en_name = str(sp.get("name", "") or "").strip()
        if not en_name or en_name.lower() in seen_en:
            continue
        seen_en.add(en_name.lower())
        raw_it = SPELL_EN_TO_IT.get(en_name.lower(), sp.get("name_it", en_name))
        it_name = _format_it_spell_title(raw_it)
        results.append({
            "name_it": it_name,
            "name_en": en_name,
            "time": str(sp.get("casting_time", "1 Azione") or "1 Azione").replace("1 action", "1 Azione").replace("1 minute", "1 minuto"),
            "range": str(sp.get("range", "9m") or "9m"),
            "desc": str(sp.get("desc", "") or ""),
        })
    results.sort(key=lambda c: c["name_it"].lower())
    _WIZARD_CANTRIPS_CACHE = results
    return [dict(c) for c in results]


def validate_high_elf_cantrip_choice(choice: str):
    """
    Valida che la scelta per il trucchetto razziale dell'Alto Elfo appartenga alla lista
    supportata dei trucchetti del Mago (PHB 2014 p. 23).
    Ritorna `(ok: bool, canonical_name_it_or_error: str)`.
    """
    raw = str(choice or "").strip()
    if not raw:
        return False, "Seleziona un trucchetto valido dalla lista del Mago."
    clean = raw.replace("(Razza)", "").replace("(Race)", "").strip().lower()
    if "(" in clean and clean.endswith(")"):
        clean_base = clean.split("(", 1)[0].strip()
    else:
        clean_base = clean
    for entry in get_supported_wizard_cantrips():
        it_low = entry["name_it"].lower()
        en_low = entry["name_en"].lower()
        if clean in (it_low, en_low) or clean_base in (it_low, en_low):
            return True, entry["name_it"]
    return False, f"'{raw}' non è un trucchetto valido nella lista supportata del Mago (PHB p. 23)."


def _build_high_elf_cantrip_grant(choice: str = ""):
    ok, canon_name = validate_high_elf_cantrip_choice(choice or "Luce")
    if not ok:
        canon_name = "Luce"
    info = next((c for c in get_supported_wizard_cantrips() if c["name_it"].lower() == canon_name.lower()), None)
    if info and info["name_it"].lower() != "luce":
        desc_txt = f"Tratto Trucchetto Elfico (Alto Elfo, Intelligenza): {info['desc']}".strip()
        time_txt = info["time"]
        range_txt = info["range"]
    else:
        canon_name = "Luce"
        desc_txt = "Tratto Trucchetto Elfico (Alto Elfo): un oggetto toccato emette luce intensa per 6m e fioca per altri 6m per 1 ora."
        time_txt = "1 Azione"
        range_txt = "Contatto"
    return {
        "name": f"{canon_name} (Razza)",
        "name_base": canon_name,
        "level": 0,
        "time": time_txt,
        "range": range_txt,
        "desc": desc_txt,
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "high_elf_cantrip",
        "source_race": "Alto Elfo",
        "spellcasting_ability": "INT",
    }


# Registro unificato delle feature razziali (tipizzazione semantica: 'racial_spell' vs 'racial_combat_ability')
RACIAL_FEATURE_REGISTRY = {
    "high_elf_cantrip": {
        "name": "Luce (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "Contatto",
        "desc": "Tratto Trucchetto Elfico (Alto Elfo): un oggetto toccato emette luce intensa per 6m e fioca per altri 6m per 1 ora.",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "high_elf_cantrip",
        "source_race": "Alto Elfo",
        "spellcasting_ability": "INT",
    },
    "drow_magic": {
        "name": "Luci Danzanti (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "36m",
        "desc": "Tratto Magia Drow (Elfo Oscuro): crea fino a 4 luci simili a torce o sfere fluttuanti che si muovono a comando.",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "drow_magic",
        "source_race": "Elfo Oscuro (Drow)",
        "spellcasting_ability": "CAR",
    },
    "natural_illusionist": {
        "name": "Illusione Minore (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "9m",
        "desc": "Tratto Illusione Naturale (Gnomo delle Foreste): crea un suono o un'immagine illusoria.",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "natural_illusionist",
        "source_race": "Gnomo delle Foreste",
        "spellcasting_ability": "INT",
    },
    "infernal_legacy": {
        "name": "Taumaturgia (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "9m",
        "desc": "Tratto Eredità Infernale: manifesta prodigi soprannaturali e amplifica la voce.",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "infernal_legacy",
        "source_race": "Tiefling",
        "spellcasting_ability": "CAR",
    },
    "levistus_legacy": {
        "name": "Raggio di Gelo (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "18m",
        "desc": "Tratto Stirpe di Levistus (Tiefling): un raggio gelido infligge 1d8 danni da freddo e riduce la velocità di 3m.",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "levistus_legacy",
        "source_race": "Stirpe di Levistus",
        "spellcasting_ability": "CAR",
    },
    "mephistopheles_legacy": {
        "name": "Mano Magica (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "9m",
        "desc": "Tratto Stirpe di Mephistopheles (Tiefling): evoca una mano spettrale che manipola oggetti a distanza.",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "mephistopheles_legacy",
        "source_race": "Stirpe di Mephistopheles",
        "spellcasting_ability": "CAR",
    },
    "breath_weapon": {
        "name": "Arma a Soffio",
        "action_cost": "1 Azione",
        "save_dc_ability": "COS",
        "reset_on": "short",
        "uses_max": 1,
        "desc": "Tratto Ascendenza Draconica (PHB p. 34): esala energia elementale (2d6/3d6/4d6/5d6 ai liv. 1/6/11/16; CD = 8 + COS + PB; 1/riposo breve o lungo).",
        "origin": "racial",
        "feature_type": "racial_combat_ability",
        "racial_feature": "breath_weapon",
        "source_race": "Draconide",
    },
    "aasimar_light": {
        "name": "Luce (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "Contatto",
        "desc": "Tratto Luce Divina (Aasimar): un oggetto toccato emette luce intensa per 6m e fioca per altri 6m per 1 ora (Carisma).",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "aasimar_light",
        "source_race": "Aasimar",
        "spellcasting_ability": "CAR",
    },
    "fire_genasi_magic": {
        "name": "Produrre Fiamma (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "Personale/9m",
        "desc": "Tratto Portatore della Fiamma (Genasi del Fuoco): genera una fiamma che illumina o infligge 1d8 danni da fuoco (Costituzione).",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "fire_genasi_magic",
        "source_race": "Genasi del Fuoco",
        "spellcasting_ability": "COS",
    },
    "water_genasi_magic": {
        "name": "Modellare Acqua (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "9m",
        "desc": "Tratto Richiamo dell'Onda (Genasi dell'Acqua): manipola fino a un cubo di 1.5m di acqua (Costituzione).",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "water_genasi_magic",
        "source_race": "Genasi dell'Acqua",
        "spellcasting_ability": "COS",
    },
    "yuanti_innate_spellcasting": {
        "name": "Spruzzo Velenoso (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "3m",
        "desc": "Tratto Lancio Innato (Yuan-ti Purosangue): proietta gas nocivo infliggendo 1d12 danni da veleno (TS Costituzione, Carisma).",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "yuanti_innate_spellcasting",
        "source_race": "Yuan-ti Purosangue",
        "spellcasting_ability": "CAR",
    },
    "fairy_magic": {
        "name": "Artificio Druidico (Razza)",
        "level": 0,
        "time": "1 Azione",
        "range": "9m",
        "desc": "Tratto Magia Fatata (Fata): crea piccoli effetti naturali e sensoriali (Carisma).",
        "origin": "racial",
        "feature_type": "racial_spell",
        "racial_feature": "fairy_magic",
        "source_race": "Fata",
        "spellcasting_ability": "CAR",
    },
}

# Solo incantesimi razziali veri e propri (esclude capacità di combattimento come 'breath_weapon' — TASK-049)
RACIAL_SPELL_FEATURE_GRANTS = {
    k: v for k, v in RACIAL_FEATURE_REGISTRY.items() if v.get("feature_type") == "racial_spell"
}

# Solo capacità razziali di combattimento non-incantesimo (es. Arma a Soffio del Draconide)
RACIAL_COMBAT_ABILITY_GRANTS = {
    k: v for k, v in RACIAL_FEATURE_REGISTRY.items() if v.get("feature_type") == "racial_combat_ability"
}

# Mapping retrocompatibile indicizzato esclusivamente per razze base con incantesimi propri e sottorazze specifiche.
# Le chiavi generiche "Elfo", "Gnomo" (AUD-008a) e "Draconide"/"Dragonborn" (TASK-049) sono state rimosse.
RACE_STARTING_SPELLS = {
    "Tiefling": [dict(RACIAL_SPELL_FEATURE_GRANTS["infernal_legacy"])],
    "Stirpe di Levistus": [dict(RACIAL_SPELL_FEATURE_GRANTS["levistus_legacy"])],
    "Stirpe di Mephistopheles": [dict(RACIAL_SPELL_FEATURE_GRANTS["mephistopheles_legacy"])],
    "Alto Elfo": [dict(RACIAL_SPELL_FEATURE_GRANTS["high_elf_cantrip"])],
    "High Elf": [dict(RACIAL_SPELL_FEATURE_GRANTS["high_elf_cantrip"])],
    "Elfo Oscuro (Drow)": [dict(RACIAL_SPELL_FEATURE_GRANTS["drow_magic"])],
    "Drow": [dict(RACIAL_SPELL_FEATURE_GRANTS["drow_magic"])],
    "Gnomo delle Foreste": [dict(RACIAL_SPELL_FEATURE_GRANTS["natural_illusionist"])],
    "Forest Gnome": [dict(RACIAL_SPELL_FEATURE_GRANTS["natural_illusionist"])],
    "Aasimar": [dict(RACIAL_SPELL_FEATURE_GRANTS["aasimar_light"])],
    "Genasi del Fuoco": [dict(RACIAL_SPELL_FEATURE_GRANTS["fire_genasi_magic"])],
    "Fire Genasi": [dict(RACIAL_SPELL_FEATURE_GRANTS["fire_genasi_magic"])],
    "Genasi dell'Acqua": [dict(RACIAL_SPELL_FEATURE_GRANTS["water_genasi_magic"])],
    "Water Genasi": [dict(RACIAL_SPELL_FEATURE_GRANTS["water_genasi_magic"])],
    "Yuan-ti Purosangue": [dict(RACIAL_SPELL_FEATURE_GRANTS["yuanti_innate_spellcasting"])],
    "Yuan-ti Pureblood": [dict(RACIAL_SPELL_FEATURE_GRANTS["yuanti_innate_spellcasting"])],
    "Fata": [dict(RACIAL_SPELL_FEATURE_GRANTS["fairy_magic"])],
    "Fairy": [dict(RACIAL_SPELL_FEATURE_GRANTS["fairy_magic"])],
}

_SUBRACE_EN_TO_IT_ALIASES = {
    "high elf": "Alto Elfo",
    "wood elf": "Elfo dei Boschi",
    "dark elf": "Elfo Oscuro (Drow)",
    "drow": "Elfo Oscuro (Drow)",
    "hill dwarf": "Nano delle Colline",
    "mountain dwarf": "Nano delle Montagne",
    "gray dwarf": "Nano Grigio (Duergar)",
    "grey dwarf": "Nano Grigio (Duergar)",
    "duergar": "Nano Grigio (Duergar)",
    "lightfoot halfling": "Halfling Piedelesto",
    "stout halfling": "Halfling Tozzo",
    "ghostwise halfling": "Halfling Spettrale",
    "rock gnome": "Gnomo delle Rocce",
    "forest gnome": "Gnomo delle Foreste",
    "deep gnome": "Gnomo del Profondo (Svirfneblin)",
    "svirfneblin": "Gnomo del Profondo (Svirfneblin)",
}


def resolve_character_racial_features(char_or_dict):
    """
    Risolve la lista canonica di `racial_features` possedute da un personaggio
    in base a razza base, sottorazza specifica e tratti/origini espliciti.
    - Non inferisce mai tratti di sottorazza da 'Elfo'/'Elf' o 'Gnomo'/'Gnome' generici.
    - Ignora i blocchi di anteprima catalogo ('Sottorazze & Varianti:').
    - Preserva le origini personalizzate di Tasha senza rimuovere né duplicare feature.
    """
    from common.races_data import RACES
    from common.i18n import translate_race
    from common.character_schema import _SUBRACE_PREVIEW_BLOCK_RE

    is_obj = not isinstance(char_or_dict, dict)

    def _get(key, default=None):
        if not is_obj:
            return char_or_dict.get(key, default)
        val = getattr(char_or_dict, key, None)
        if val is not None and val != "":
            return val
        fs = getattr(char_or_dict, "full_sheet", None)
        if isinstance(fs, dict) and key in fs:
            return fs.get(key, default)
        return default if val is None else val

    raw_race = str(_get("race", "") or "").strip()
    raw_sub = str(_get("subrace", "") or "").strip()
    race_low = raw_race.lower()
    sub_low = raw_sub.lower()

    # Espandi stringhe combinate IT/EN (es. 'High Elf', 'Drow', 'Forest Gnome', 'Svirfneblin')
    canon_race = translate_race(raw_race, "it") if raw_race else ""
    canon_sub = raw_sub
    if canon_race not in RACES:
        if any(k in race_low for k in ("alto elfo", "high elf")):
            canon_race, canon_sub = "Elfo", "Alto Elfo"
        elif any(k in race_low for k in ("elfo dei boschi", "wood elf")):
            canon_race, canon_sub = "Elfo", "Elfo dei Boschi"
        elif any(k in race_low for k in ("elfo oscuro", "dark elf", "drow")):
            canon_race, canon_sub = "Elfo", "Elfo Oscuro (Drow)"
        elif any(k in race_low for k in ("gnomo delle foreste", "forest gnome")):
            canon_race, canon_sub = "Gnomo", "Gnomo delle Foreste"
        elif any(k in race_low for k in ("gnomo delle rocce", "rock gnome")):
            canon_race, canon_sub = "Gnomo", "Gnomo delle Rocce"
        elif any(k in race_low for k in ("gnomo del profondo", "deep gnome", "svirfneblin")):
            canon_race, canon_sub = "Gnomo", "Gnomo del Profondo (Svirfneblin)"
        elif any(k in race_low for k in ("nano delle colline", "hill dwarf")):
            canon_race, canon_sub = "Nano", "Nano delle Colline"
        elif any(k in race_low for k in ("nano delle montagne", "mountain dwarf")):
            canon_race, canon_sub = "Nano", "Nano delle Montagne"
        elif any(k in race_low for k in ("nano grigio", "gray dwarf", "grey dwarf", "duergar")):
            canon_race, canon_sub = "Nano", "Nano Grigio (Duergar)"
        elif "mezzelf" in race_low or "half-elf" in race_low or "half elf" in race_low:
            canon_race = "Mezzelfo"
        elif "mezzorc" in race_low or "half-orc" in race_low or "half orc" in race_low:
            canon_race = "Mezzorco"
        elif "draconid" in race_low or "dragonborn" in race_low:
            canon_race = "Draconide"
        elif "tiefling" in race_low:
            canon_race = "Tiefling"
        elif "elf" in race_low and not any(k in race_low for k in ("eladrin", "shadar-kai", "shadar kai")):
            canon_race = "Elfo"
        elif "gnom" in race_low:
            canon_race = "Gnomo"

    if canon_sub:
        cs_l = canon_sub.lower()
        if cs_l in _SUBRACE_EN_TO_IT_ALIASES:
            canon_sub = _SUBRACE_EN_TO_IT_ALIASES[cs_l]
        elif canon_race in RACES:
            for sk in RACES[canon_race].get("subraces", {}):
                if sk.lower() == cs_l:
                    canon_sub = sk
                    break

    feats = []
    if canon_race in RACES:
        r_info = RACES[canon_race]
        feats.extend(r_info.get("racial_features", []))
        if canon_sub:
            sub_info = r_info.get("subraces", {}).get(canon_sub)
            if isinstance(sub_info, dict):
                feats.extend(sub_info.get("racial_features", []))

    # Raccogli tratti/feature espliciti ripulendo l'anteprima catalogo 'Sottorazze & Varianti:'
    explicit_blobs = []
    for key_lst in ("racial_features", "traits", "features_list"):
        vals = _get(key_lst, None)
        if isinstance(vals, (list, tuple, set)):
            for entry in vals:
                if isinstance(entry, dict):
                    explicit_blobs.append(f"{entry.get('name', '')} {entry.get('desc', '')}".lower())
                else:
                    explicit_blobs.append(str(entry or "").lower())
    raw_feat_str = str(_get("features", "") or "")
    if raw_feat_str:
        stripped = _SUBRACE_PREVIEW_BLOCK_RE.sub("", raw_feat_str).lower()
        explicit_blobs.append(stripped)
    explicit_text = " | ".join(explicit_blobs)

    # Aggiungi feature esplicite già presenti in racial_features
    raw_rf = _get("racial_features", None)
    if isinstance(raw_rf, (list, tuple, set)):
        for rf in raw_rf:
            rf_s = str(rf or "").strip()
            if rf_s and rf_s not in feats:
                feats.append(rf_s)

    # Varianti Mezzelfo (SCAG / PHB): solo se esplicitamente indicate in subrace o tratti
    if canon_race == "Mezzelfo":
        combo_he = f"{sub_low} | {explicit_text}"
        if any(k in combo_he for k in ("variante alto elfo", "high elf variant", "trucchetto elfico", "high elf cantrip", "high_elf_cantrip")):
            feats.append("high_elf_cantrip")
        elif any(k in combo_he for k in ("variante drow", "drow half-elf", "drow variant", "magia drow", "drow magic", "drow_magic")):
            feats.append("drow_magic")

    # Fallback legacy per Elfo/Gnomo/Tiefling senza subrace ma con tratto esplicito (ripulito dai blocchi preview)
    if not canon_sub and explicit_text:
        if canon_race == "Elfo":
            if any(k in explicit_text for k in ("trucchetto elfico", "high elf cantrip", "high_elf_cantrip")):
                feats.append("high_elf_cantrip")
            elif any(k in explicit_text for k in ("magia drow", "drow magic", "drow_magic")):
                feats.append("drow_magic")
        elif canon_race == "Gnomo":
            if any(k in explicit_text for k in ("illusione naturale", "natural illusionist", "natural_illusionist")):
                feats.append("natural_illusionist")
        elif canon_race == "Tiefling":
            if "stirpe di levistus" in explicit_text or "bloodline of levistus" in explicit_text:
                feats = [f for f in feats if f != "infernal_legacy"]
                feats.append("levistus_legacy")
            elif "stirpe di mephistopheles" in explicit_text or "stirpe di mefistofele" in explicit_text or "bloodline of mephistopheles" in explicit_text:
                feats = [f for f in feats if f != "infernal_legacy"]
                feats.append("mephistopheles_legacy")

    # Stirpi Tiefling (MToF): Levistus / Mephistopheles sostituiscono Taumaturgia di Asmodeus/Zariel
    if canon_race == "Tiefling":
        if "levistus" in sub_low:
            feats = [f for f in feats if f != "infernal_legacy"]
            feats.append("levistus_legacy")
        elif "mephistopheles" in sub_low or "mefistofele" in sub_low:
            feats = [f for f in feats if f != "infernal_legacy"]
            feats.append("mephistopheles_legacy")

    # Razze esotiche 2014 supportate nel catalogo (common/srd_exotic_races.py)
    if "aasimar" in race_low:
        feats.append("aasimar_light")
    elif ("genasi" in race_low and any(k in race_low or k in sub_low for k in ("fuoco", "fire"))):
        feats.append("fire_genasi_magic")
    elif ("genasi" in race_low and any(k in race_low or k in sub_low for k in ("acqua", "water"))):
        feats.append("water_genasi_magic")
    elif "yuan-ti" in race_low or "yuanti" in race_low:
        feats.append("yuanti_innate_spellcasting")
    elif race_low in ("fata", "fairy"):
        feats.append("fairy_magic")

    # Deduplica preservando l'ordine
    return list(dict.fromkeys(feats))


def resolve_racial_starting_spells(char_or_dict):
    """Restituisce copie degli incantesimi razziali veri concessi dalle feature possedute (esclude combat abilities)."""
    is_obj = not isinstance(char_or_dict, dict)
    raw_he = None
    if is_obj:
        raw_he = getattr(char_or_dict, "high_elf_cantrip", None)
        if not raw_he:
            fs = getattr(char_or_dict, "full_sheet", None)
            if isinstance(fs, dict):
                raw_he = fs.get("high_elf_cantrip", "")
    else:
        raw_he = char_or_dict.get("high_elf_cantrip", "")
    he_choice = str(raw_he or "").strip()
    grants = []
    for feat_id in resolve_character_racial_features(char_or_dict):
        if feat_id == "high_elf_cantrip":
            grants.append(_build_high_elf_cantrip_grant(he_choice))
            continue
        tpl = RACIAL_SPELL_FEATURE_GRANTS.get(feat_id)
        if tpl:
            grants.append(dict(tpl))
    return grants


def resolve_racial_combat_abilities(char_or_dict):
    """Restituisce copie delle capacità razziali di combattimento non-incantesimo (es. Arma a Soffio)."""
    grants = []
    for feat_id in resolve_character_racial_features(char_or_dict):
        tpl = RACIAL_COMBAT_ABILITY_GRANTS.get(feat_id)
        if tpl:
            grants.append(dict(tpl))
    return grants

RACE_DEFAULT_SKILLS = {
    "Elfo": ["Percezione"],
    "Elf": ["Percezione"],
    "Mezzorco": ["Intimidire"],
    "Half-Orc": ["Intimidire"]
}

# Competenze nelle Abilità (Skills) standard 5e per ogni classe
CLASS_DEFAULT_SKILLS = {
    "Guerriero": ["Atletica", "Percezione"],
    "Fighter": ["Atletica", "Percezione"],
    "Ladro": ["Furtività", "Acrobazia", "Prestidigitazione", "Indagare"],
    "Rogue": ["Furtività", "Acrobazia", "Prestidigitazione", "Indagare"],
    "Mago": ["Arcano", "Storia"],
    "Wizard": ["Arcano", "Storia"],
    "Chierico": ["Religione", "Intuizione"],
    "Cleric": ["Religione", "Intuizione"],
    "Barbaro": ["Atletica", "Percezione"],
    "Barbarian": ["Atletica", "Percezione"],
    "Bardo": ["Intrattenere", "Inganno", "Persuasione"],
    "Bard": ["Intrattenere", "Inganno", "Persuasione"],
    "Paladino": ["Atletica", "Persuasione"],
    "Paladin": ["Atletica", "Persuasione"],
    "Ranger": ["Sopravvivenza", "Furtività", "Percezione"],
    "Druido": ["Natura", "Sopravvivenza"],
    "Druid": ["Natura", "Sopravvivenza"],
    "Monaco": ["Acrobazia", "Atletica"],
    "Monk": ["Acrobazia", "Atletica"],
    "Stregone": ["Arcano", "Inganno"],
    "Sorcerer": ["Arcano", "Inganno"],
    "Warlock": ["Arcano", "Inganno"],
    "Artefice": ["Arcano", "Indagare"],
    "Artificer": ["Arcano", "Indagare"]
}

# Equipaggiamento iniziale predefinito della campagna (impostato dal Master)
DEFAULT_CAMPAIGN_STARTER_KIT = [
    {
        "name": "Pozione di Cura",
        "type": "Consumabile",
        "qty": 2,
        "desc": "Ripristina 2d4 + 2 Punti Ferita quando bevuta.",
        "weight": 1.0
    },
    {
        "name": "Mappa della Regione",
        "type": "Documento",
        "qty": 1,
        "desc": "Mappa geografica dei territori della campagna consegnata dal Dungeon Master.",
        "weight": 0.5
    },
    {
        "name": "Lettera di Ingaggio del Master",
        "type": "Documento",
        "qty": 1,
        "desc": "La pergamena con il sigillo ufficiale che vi affida l'incarico iniziale della campagna.",
        "weight": 0.1
    },
    {
        "name": "Borsa di Monete Extra",
        "type": "Valuta",
        "qty": 15,
        "desc": "15 Monete d'Oro fornite dal Master come fondo iniziale per la spedizione.",
        "weight": 0.3
    }
]

CAMPAIGN_STARTER_FILE = "campaign_starter_kit.json"

def get_campaign_starter_kit():
    """Carica l'equipaggiamento iniziale della campagna dal file o usa quello di default."""
    from common.file_utils import load_json
    data = load_json(CAMPAIGN_STARTER_FILE, default=None)
    if isinstance(data, list) and len(data) > 0:
        return data
    return [item.copy() for item in DEFAULT_CAMPAIGN_STARTER_KIT]

def save_campaign_starter_kit(items):
    """Salva la lista di oggetti configurata dal DM per l'equipaggiamento della campagna."""
    try:
        from common.file_utils import atomic_save_json
        atomic_save_json(CAMPAIGN_STARTER_FILE, items, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print("Errore salvataggio starter kit campagna:", e)
        return False

def calculate_initial_ac(char_class, attributes, has_shield=False):
    """Calcola la Classe Armatura (CA) iniziale secondo le regole di D&D 5e RAW."""
    des = attributes.get("DES", attributes.get("DEX", 10))
    cos = attributes.get("COS", attributes.get("CON", 10))
    sag = attributes.get("SAG", attributes.get("WIS", 10))
    
    des_mod = (int(des) - 10) // 2
    cos_mod = (int(cos) - 10) // 2
    sag_mod = (int(sag) - 10) // 2
    
    shield_bonus = 2 if has_shield else 0
    c_lower = str(char_class).lower().strip()
    
    if any(k in c_lower for k in ["guerriero", "fighter", "paladino", "paladin"]):
        return 16 + shield_bonus # Cotta di maglia (AC fissa 16) + eventuale scudo
    elif any(k in c_lower for k in ["chierico", "cleric", "ranger", "artefice", "artificer"]):
        return 14 + min(2, des_mod) + shield_bonus # Cotta a scaglie 14 + max 2 Des (penalità negativa ammessa)
    elif any(k in c_lower for k in ["ladro", "rogue", "bardo", "bard", "warlock", "druido", "druid"]):
        return 11 + des_mod + shield_bonus # Cuoio 11 + Des
    elif any(k in c_lower for k in ["barbaro", "barbarian"]):
        return 10 + des_mod + cos_mod + shield_bonus # Difesa Senz'armatura: 10 + Des + Cos
    elif any(k in c_lower for k in ["monaco", "monk"]):
        return 10 + des_mod + sag_mod # Difesa Senz'armatura: 10 + Des + Sag (senza scudo)
    else:
        # Mago, Stregone, Wizard, Sorcerer
        return 10 + des_mod

def apply_class_and_race_starter_kit(char_obj_or_dict):
    """
    Assegna equipaggiamento, armi, armature e incantesimi iniziali 
    in base alla classe e alla razza del personaggio.
    Funziona sia con un oggetto Character che con un dizionario full_sheet.
    """
    is_obj = not isinstance(char_obj_or_dict, dict)
    
    def get_attr(key, default=None):
        if is_obj:
            return getattr(char_obj_or_dict, key, default)
        return char_obj_or_dict.get(key, default)
        
    def set_attr(key, value):
        if is_obj:
            setattr(char_obj_or_dict, key, value)
        else:
            char_obj_or_dict[key] = value

    char_class = get_attr("char_class", "") or get_attr("character_class", "")
    race = get_attr("race", "")
    attributes = get_attr("attributes", {})
    already_applied = bool(get_attr("starting_kit_applied", False))
    
    # 1. Equipaggiamento di classe (eseguito una sola volta; idempotente su chiamate ripetute)
    kit_info = CLASS_STARTING_KITS.get(char_class)
    if kit_info and not already_applied:
        items = [item.copy() for item in kit_info["items"]]
        has_shield = kit_info.get("ac_shield", 0) > 0
        
        # Inserisci gli oggetti nella griglia inventario
        grid = get_attr("inventory_grid", [None] * 25)
        if not isinstance(grid, list):
            grid = [None] * 25
        
        # Pulisci o aggiungi (se c'era solo il placeholder "Zaino Base", rimuovilo)
        cleaned_grid = []
        for it in grid:
            if it and it.get("name") != "Zaino Base":
                cleaned_grid.append(it)
                
        # Aggiungi i nuovi oggetti (contrassegna armature e scudi come equipaggiati)
        for item in items:
            itype = str(item.get("type", "")).lower()
            iname = str(item.get("name", "")).lower()
            if itype in ("armatura", "armor", "scudo", "shield") or "scudo" in iname or "shield" in iname or any(k in iname for k in ["corazza", "cotta", "cuoio", "maglia", "piastre", "imbottita", "scaglie"]):
                item["container"] = "equipped"
            cleaned_grid.append(item)
            
        # Riempi fino ad almeno 25 slot
        while len(cleaned_grid) < 25:
            cleaned_grid.append(None)
            
        set_attr("inventory_grid", cleaned_grid)
        
        # Riporta e assegna le monete del kit nella tabella valute
        cur = get_attr("currency", {})
        if not isinstance(cur, dict):
            cur = {"MR": 0, "MA": 0, "ME": 0, "MO": 0, "MP": 0}
        for itm in items:
            if itm.get("type") == "Valuta" or "monet" in itm.get("name", "").lower():
                cur["MO"] = cur.get("MO", 0) + itm.get("qty", 10)
                itm["_coins_synced"] = True
        set_attr("currency", cur)
        
        # Calcola e imposta la Classe Armatura (CA)
        computed_ac = calculate_initial_ac(char_class, attributes, has_shield=has_shield)
        set_attr("ac", computed_ac)

    # 2. Incantesimi di classe e razza (risoluzione per feature canonica + dedup per nome e provenienza)
    spellbook = get_attr("spellbook", [])
    if not isinstance(spellbook, list):
        spellbook = []
        
    existing_spell_names = {
        str(s.get("name", "")).strip().lower()
        for s in spellbook
        if isinstance(s, dict) and s.get("name")
    }
    existing_racial_keys = {
        (
            str(s.get("origin", "")).strip().lower(),
            str(s.get("racial_feature", "")).strip().lower(),
            int(s.get("level", 0) or 0),
        )
        for s in spellbook
        if isinstance(s, dict) and str(s.get("origin", "")).strip().lower() == "racial" and s.get("racial_feature")
    }
    
    # Determina la mappa classi effettiva per il calcolo indipendente di Pact Magic vs Spellcasting
    from common.character_schema import calculate_multiclass_spell_slots, calculate_pact_magic_slots
    raw_classes = get_attr("classes", None)
    try:
        total_lvl = max(1, int(get_attr("level", 1) or 1))
    except (ValueError, TypeError):
        total_lvl = 1
    if isinstance(raw_classes, dict) and raw_classes:
        classes_map = dict(raw_classes)
    elif char_class:
        classes_map = {str(char_class).split("/")[0].strip(): total_lvl}
    else:
        classes_map = {}

    # Aggiungi incantesimi di classe (senza duplicare quelli già presenti)
    primary_cls = str(char_class).split("/")[0].strip() if char_class else ""
    class_spells_info = CLASS_STARTING_SPELLS.get(char_class) or CLASS_STARTING_SPELLS.get(primary_cls)
    if class_spells_info and not already_applied:
        for sp in class_spells_info.get("spells", []):
            sp_nm_low = str(sp.get("name", "")).strip().lower()
            if sp_nm_low and sp_nm_low not in existing_spell_names:
                spellbook.append(sp.copy())
                existing_spell_names.add(sp_nm_low)

    # Inizializza / aggiorna Pact Magic (Warlock) separatamente dagli slot Incantesimi standard (AUD-008b)
    calc_pact = calculate_pact_magic_slots(classes_map)
    if calc_pact.get("max", 0) > 0:
        cur_pact = get_attr("pact_slots", None)
        if isinstance(cur_pact, dict) and int(cur_pact.get("max", 0) or 0) > 0:
            old_pmx = max(0, int(cur_pact.get("max", 0) or 0))
            old_pcur = max(0, int(cur_pact.get("current", old_pmx) if cur_pact.get("current") is not None else old_pmx))
            new_pmx = max(old_pmx, int(calc_pact["max"]))
            new_plvl = max(int(cur_pact.get("level", 0) or 0), int(calc_pact["level"]))
            new_pcur = min(new_pmx, old_pcur + max(0, new_pmx - old_pmx))
            set_attr("pact_slots", {"max": new_pmx, "current": new_pcur, "level": new_plvl})
        else:
            set_attr("pact_slots", dict(calc_pact))

    # Inizializza slot Incantesimi standard solo per classi incantatrici non-Warlock
    spell_slots = get_attr("spell_slots", None)
    if not isinstance(spell_slots, dict):
        spell_slots = {str(i): {"max": 0, "current": 0} for i in range(1, 10)}
    for i_s in range(1, 10):
        l_k = str(i_s)
        if l_k not in spell_slots:
            spell_slots[l_k] = {"max": 0, "current": 0}

    is_multiclassed = len(classes_map) > 1
    subclass_str = str(get_attr("subclass", "") or "")
    if is_multiclassed or total_lvl > 1:
        mc_slots = calculate_multiclass_spell_slots(classes_map, subclass_str)
        if any(v.get("max", 0) > 0 for v in mc_slots.values()):
            for l_k, calc_ent in mc_slots.items():
                new_mx = int(calc_ent.get("max", 0) or 0)
                cur_ent = spell_slots.get(l_k)
                if isinstance(cur_ent, dict):
                    old_mx = max(0, int(cur_ent.get("max", 0) or 0))
                    old_cur = max(0, int(cur_ent.get("current", old_mx) if cur_ent.get("current") is not None else old_mx))
                    if new_mx > old_mx:
                        cur_ent["max"] = new_mx
                        cur_ent["current"] = min(new_mx, old_cur + (new_mx - old_mx)) if old_mx > 0 else new_mx
                else:
                    spell_slots[l_k] = {"max": new_mx, "current": new_mx}
    elif class_spells_info and not already_applied:
        slots_count = int(class_spells_info.get("slots_lvl1", 0) or 0)
        if slots_count > 0:
            if "1" not in spell_slots or not isinstance(spell_slots["1"], dict):
                spell_slots["1"] = {"max": slots_count, "current": slots_count}
            else:
                spell_slots["1"]["max"] = max(int(spell_slots["1"].get("max", 0) or 0), slots_count)
                spell_slots["1"]["current"] = spell_slots["1"]["max"]

    set_attr("spell_slots", spell_slots)
        
    # Aggiungi incantesimi/tratti razziali solo per feature effettivamente possedute (AUD-008a / TASK-049)
    for sp in resolve_racial_starting_spells(char_obj_or_dict):
        sp_nm_low = str(sp.get("name", "")).strip().lower()
        r_key = (
            str(sp.get("origin", "racial")).strip().lower(),
            str(sp.get("racial_feature", "")).strip().lower(),
            int(sp.get("level", 0) or 0),
        )
        if sp_nm_low not in existing_spell_names and r_key not in existing_racial_keys:
            spellbook.append(dict(sp))
            existing_spell_names.add(sp_nm_low)
            if r_key[1]:
                existing_racial_keys.add(r_key)

    # Aggiungi risorse per capacità razziali di combattimento (es. Arma a Soffio 1/riposo breve — TASK-049)
    combat_abs = resolve_racial_combat_abilities(char_obj_or_dict)
    if combat_abs:
        cust_res = get_attr("custom_resources", None)
        if not isinstance(cust_res, list):
            cust_res = []
        existing_res_names = {
            str(r.get("name", "")).strip().lower()
            for r in cust_res
            if isinstance(r, dict)
        }
        existing_res_feats = {
            str(r.get("racial_feature", "")).strip().lower()
            for r in cust_res
            if isinstance(r, dict) and r.get("racial_feature")
        }
        for ab in combat_abs:
            ab_name = str(ab.get("name", "")).strip()
            ab_feat = str(ab.get("racial_feature", "")).strip().lower()
            if ab_name.lower() not in existing_res_names and ab_feat not in existing_res_feats:
                u_max = max(1, int(ab.get("uses_max", 1) or 1))
                cust_res.append({
                    "name": ab_name,
                    "current": u_max,
                    "max": u_max,
                    "reset_on": str(ab.get("reset_on", "short")),
                    "origin": "racial",
                    "racial_feature": ab.get("racial_feature", ""),
                })
                existing_res_names.add(ab_name.lower())
                if ab_feat:
                    existing_res_feats.add(ab_feat)
        set_attr("custom_resources", cust_res)

    # Aggiungi competenze abilità iniziali di classe se non ancora definite
    skills = get_attr("skills", None)
    if isinstance(skills, dict) and not already_applied:
        total_p = sum(skills.values()) if skills else 0
        if total_p == 0 and char_class in CLASS_DEFAULT_SKILLS:
            for sk in CLASS_DEFAULT_SKILLS[char_class]:
                if sk in skills:
                    skills[sk] = 2 if char_class in ["Ladro", "Rogue"] and sk in ["Furtività", "Prestidigitazione"] else 1
        if race in RACE_DEFAULT_SKILLS:
            for r_sk in RACE_DEFAULT_SKILLS[race]:
                if r_sk in skills and skills[r_sk] == 0:
                    skills[r_sk] = 1
        set_attr("skills", skills)

    set_attr("spellbook", spellbook)
    set_attr("starting_kit_applied", True)
    return char_obj_or_dict

def apply_campaign_starter_kit(char_obj_or_dict, campaign_items=None):
    """
    Assegna l'equipaggiamento iniziale della campagna (deciso dal DM)
    al personaggio.
    """
    if campaign_items is None:
        campaign_items = get_campaign_starter_kit()
        
    is_obj = not isinstance(char_obj_or_dict, dict)
    
    def get_attr(key, default=None):
        if is_obj:
            return getattr(char_obj_or_dict, key, default)
        return char_obj_or_dict.get(key, default)
        
    def set_attr(key, value):
        if is_obj:
            setattr(char_obj_or_dict, key, value)
        else:
            char_obj_or_dict[key] = value

    grid = get_attr("inventory_grid", [None] * 25)
    if not isinstance(grid, list):
        grid = [None] * 25

    # Cerca slot vuoti dove inserire gli oggetti della campagna
    for item in campaign_items:
        placed = False
        for i in range(len(grid)):
            if grid[i] is None:
                grid[i] = item.copy()
                placed = True
                break
        if not placed:
            grid.append(item.copy())

    set_attr("inventory_grid", grid)
    set_attr("campaign_starter_received", True)
    return char_obj_or_dict

# Pesi standard D&D 5e (RAW) per oggetti ed equipaggiamento comune (in lbs)
STANDARD_ITEM_WEIGHTS = {
    # Armature & Scudi
    "imbottita": 8.0, "cuoio": 10.0, "corazza di cuoio": 10.0, "armatura di cuoio": 10.0, "cuoio borchiato": 13.0,
    "armatura di pelle": 12.0, "corazza di pelle": 12.0, "giaco di maglia": 20.0, "cotta a scaglie": 45.0, "corazza di piastre": 65.0,
    "cotta di maglia": 55.0, "corazza a strisce": 60.0, "armatura di piastre": 65.0,
    "armatura a piastre": 65.0, "scudo": 6.0, "scudo con emblema": 6.0,
    # Armi
    "pugnale": 1.0, "due pugnali": 2.0, "stocco": 2.0, "spada corta": 2.0, "due spade corte": 4.0,
    "spada lunga": 3.0, "spadone": 6.0, "spada a due mani": 6.0, "scimitarra": 3.0,
    "ascia": 4.0, "ascia da battaglia": 4.0, "ascia bipenne": 7.0, "ascia da lancio": 2.0,
    "martello da guerra": 2.0, "maglio": 10.0, "mazza": 4.0, "mazza da guerra": 4.0,
    "giavellotto": 2.0, "giavellotti": 6.0, "cinque giavellotti": 10.0, "lancia": 3.0,
    "alabarda": 6.0, "giusarma": 6.0, "giusarma / alabarda": 6.0, "randello": 2.0, "bastone ferrato": 4.0,
    "arco corto": 2.0, "arco lungo": 2.0, "balestra leggera": 5.0, "balestra pesante": 18.0,
    "balestra a mano": 3.0, "frecce": 1.0, "freccia": 0.05, "frecce (20)": 1.0, "dardo": 0.25, "dardi": 1.5, "dardo da balestra": 0.075, "dardi da balestra": 1.5, "dardi da balestra (20)": 1.5, "dieci dardi": 1.5, "faretra": 1.0,
    # Attrezzi, Zaini & Equipaggiamento (D&D 5e RAW PHB p. 151)
    "zaino da esploratore": 59.0, "zaino da studioso": 11.0, "zaino da scassinatore": 47.5,
    "zaino da sacerdote": 25.0, "zaino da intrattenitore": 38.0, "zaino da diplomatico": 36.0,
    "zaino da esploratore sotterraneo": 61.5, "zaino": 5.0, "sacco a pelo": 7.0,
    "borsa conservante": 15.0, "bag of holding": 15.0,
    "corda di canapa (15m)": 10.0, "corda": 5.0, "torcia": 1.0, "torce (10)": 10.0, "lanterna": 2.0,
    "lanterna a occhio di bue": 2.0, "olio (fiaschetta)": 1.0, "fiaschetta d'olio": 1.0,
    "acciarino": 1.0, "razione": 2.0, "razioni": 10.0, "razioni (10 giorni)": 20.0,
    "borraccia": 5.0, "piede di porco": 5.0, "martello": 3.0, "chiodi da roccia": 2.5,
    "strumenti da scasso": 1.0, "borsa dei componenti": 2.0, "grimorio del mago": 3.0,
    "grimorio": 3.0, "focus arcano": 1.0, "simbolo sacro": 1.0, "borsa da guaritore": 3.0,
    "pozione di guarigione": 0.5, "pozione": 0.5, "antidoto": 0.1, "monete d'oro": 0.2
}

def lookup_standard_weight(item_name: str) -> float:
    """Restituisce il peso standard D&D 5e in lbs per un oggetto in base al nome."""
    if not item_name or not isinstance(item_name, str):
        return 0.0
    name_clean = item_name.strip().lower()
    
    # Ricerca esatta
    if name_clean in STANDARD_ITEM_WEIGHTS:
        return STANDARD_ITEM_WEIGHTS[name_clean]
        
    # Ricerca parziale ordinata per lunghezza chiave decrescente e confini di parola
    import re
    for k in sorted(STANDARD_ITEM_WEIGHTS.keys(), key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", name_clean):
            return STANDARD_ITEM_WEIGHTS[k]
            
    return 1.0  # Peso simbolico di default se oggetto comune non censito



# --- CONTENUTI DETTAGLIATI DEI PACK INIZIALI 5E (SPACCHETTABILI) ---
STARTER_PACK_CONTENTS = {
    "zaino da esploratore": [
        {"name": "Sacco a Pelo", "type": "Equipaggiamento", "qty": 1, "weight": 7.0, "container": "backpack", "desc": "Un caldo sacco a pelo per riposare all'aperto."},
        {"name": "Acciarino", "type": "Equipaggiamento", "qty": 1, "weight": 1.0, "container": "backpack", "desc": "Pietra focaia e acciarino per accendere fuochi."},
        {"name": "Torce", "type": "Consumabile", "qty": 10, "weight": 1.0, "container": "backpack", "desc": "10 torce. Ciascuna brucia per 1 ora illuminando 6m di luce intensa e 6m fioca."},
        {"name": "Razioni da Viaggio", "type": "Consumabile", "qty": 10, "weight": 2.0, "container": "backpack", "desc": "10 razioni giornaliere di cibo secco e nutriente."},
        {"name": "Corda di Canapa (15m)", "type": "Equipaggiamento", "qty": 1, "weight": 10.0, "container": "backpack", "desc": "Corda resistente da 15 metri (50 ft)."},
        {"name": "Borraccia", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Contiene fino a 2 litri d'acqua fresca."}
    ],
    "zaino da studioso": [
        {"name": "Libro di Nozioni", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Tomo di appunti accademici e teoria."},
        {"name": "Inchiostro e Penna d'Oca", "type": "Equipaggiamento", "qty": 1, "weight": 0.5, "container": "backpack", "desc": "Boccetta di inchiostro nero e penna."},
        {"name": "Fogli di Pergamena", "type": "Consumabile", "qty": 10, "weight": 0.1, "container": "backpack", "desc": "10 fogli di pergamena vergine per appunti o incantesimi."},
        {"name": "Borsa di Sabbia", "type": "Equipaggiamento", "qty": 1, "weight": 1.0, "container": "backpack", "desc": "Per asciugare l'inchiostro fresco."},
        {"name": "Razioni da Viaggio", "type": "Consumabile", "qty": 5, "weight": 2.0, "container": "backpack", "desc": "5 razioni giornaliere di cibo."},
        {"name": "Borraccia", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Contiene fino a 2 litri d'acqua."}
    ],
    "zaino da scassinatore": [
        {"name": "Piede di Porco", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Fornisce vantaggio alle prove di Forza per forzare porte e casse."},
        {"name": "Martello", "type": "Equipaggiamento", "qty": 1, "weight": 3.0, "container": "backpack", "desc": "Martello compatto da carpentiere."},
        {"name": "Chiodi da Roccia", "type": "Consumabile", "qty": 10, "weight": 0.25, "container": "backpack", "desc": "10 chiodi per ancoraggi e scalata."},
        {"name": "Corda di Canapa (15m)", "type": "Equipaggiamento", "qty": 1, "weight": 10.0, "container": "backpack", "desc": "Corda resistente da 15 metri."},
        {"name": "Candele", "type": "Consumabile", "qty": 5, "weight": 0.1, "container": "backpack", "desc": "5 candele. Ciascuna brucia per 1 ora (1.5m luce intensa)."},
        {"name": "Razioni da Viaggio", "type": "Consumabile", "qty": 5, "weight": 2.0, "container": "backpack", "desc": "5 razioni giornaliere di cibo."},
        {"name": "Acciarino", "type": "Equipaggiamento", "qty": 1, "weight": 1.0, "container": "backpack", "desc": "Per accendere il fuoco."}
    ],
    "zaino da sacerdote": [
        {"name": "Coperta", "type": "Equipaggiamento", "qty": 1, "weight": 3.0, "container": "backpack", "desc": "Coperta pesante di lana."},
        {"name": "Candele", "type": "Consumabile", "qty": 10, "weight": 0.1, "container": "backpack", "desc": "10 candele benedette."},
        {"name": "Acciarino", "type": "Equipaggiamento", "qty": 1, "weight": 1.0, "container": "backpack", "desc": "Per accendere candele e fuochi."},
        {"name": "Incensiere", "type": "Equipaggiamento", "qty": 1, "weight": 2.0, "container": "backpack", "desc": "Incensiere per riti sacri con incenso."},
        {"name": "Vesti da Cerimonia", "type": "Equipaggiamento", "qty": 1, "weight": 4.0, "container": "backpack", "desc": "Abiti sacri della propria fede."},
        {"name": "Razioni da Viaggio", "type": "Consumabile", "qty": 2, "weight": 2.0, "container": "backpack", "desc": "2 razioni di cibo."},
        {"name": "Borraccia", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Borraccia d'acqua."}
    ],
    "zaino da esploratore sotterraneo": [
        {"name": "Piede di Porco", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Vantaggio alle prove di Forza per forzare aperture."},
        {"name": "Martello", "type": "Equipaggiamento", "qty": 1, "weight": 3.0, "container": "backpack", "desc": "Martello da esplorazione."},
        {"name": "Chiodi da Roccia", "type": "Consumabile", "qty": 10, "weight": 0.25, "container": "backpack", "desc": "10 chiodi di metallo."},
        {"name": "Torce", "type": "Consumabile", "qty": 10, "weight": 1.0, "container": "backpack", "desc": "10 torce da dungeon."},
        {"name": "Acciarino", "type": "Equipaggiamento", "qty": 1, "weight": 1.0, "container": "backpack", "desc": "Acciarino e pietra focaia."},
        {"name": "Razioni da Viaggio", "type": "Consumabile", "qty": 10, "weight": 2.0, "container": "backpack", "desc": "10 razioni nutrienti."},
        {"name": "Borraccia", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Borraccia da 2 litri."},
        {"name": "Corda di Canapa (15m)", "type": "Equipaggiamento", "qty": 1, "weight": 10.0, "container": "backpack", "desc": "Corda da 15 metri."}
    ],
    "zaino da intrattenitore": [
        {"name": "Sacco a Pelo", "type": "Equipaggiamento", "qty": 1, "weight": 7.0, "container": "backpack", "desc": "Sacco a pelo da viaggio."},
        {"name": "Costumi di Scena", "type": "Equipaggiamento", "qty": 2, "weight": 4.0, "container": "backpack", "desc": "Due completi teatrali appariscenti."},
        {"name": "Candele", "type": "Consumabile", "qty": 5, "weight": 0.1, "container": "backpack", "desc": "5 candele."},
        {"name": "Razioni da Viaggio", "type": "Consumabile", "qty": 5, "weight": 2.0, "container": "backpack", "desc": "5 razioni di cibo."},
        {"name": "Borraccia", "type": "Equipaggiamento", "qty": 1, "weight": 5.0, "container": "backpack", "desc": "Borraccia per bevande."},
        {"name": "Trucchi e Cosmetici", "type": "Equipaggiamento", "qty": 1, "weight": 1.0, "container": "backpack", "desc": "Set per trucco e travestimento rapido."}
    ]
}

def get_pack_contents(pack_name: str):
    """Restituisce la lista di oggetti contenuti in uno zaino/kit iniziale 5e se apribile, altrimenti None."""
    if not pack_name or not isinstance(pack_name, str):
        return None
    p_lower = pack_name.strip().lower()
    for k, v in STARTER_PACK_CONTENTS.items():
        if k in p_lower:
            return [it.copy() for it in v]
    return None
