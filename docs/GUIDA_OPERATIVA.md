# D&D OmniCompanion — Guida Operativa e Manuale di Sistema

> 🌐 **Lingua / Language**: 🇮🇹 **[Italiano (GUIDA_OPERATIVA.md)](GUIDA_OPERATIVA.md)** | 🇬🇧 **[English (OPERATIONAL_GUIDE.md)](OPERATIONAL_GUIDE.md)**
> 📖 **Manuale Utente Passo-Passo**: Consulta anche la **[Guida Completa all'Utilizzo (GUIDA_ALL_UTILIZZO.md)](GUIDA_ALL_UTILIZZO.md)**.

Benvenuto nel manuale operativo e architetturale di **D&D OmniCompanion**, il Virtual Tabletop (VTT) e motore di gestione campagna sviluppato in Python per Dungeons & Dragons 5a Edizione.

---

## Indice dei Contenuti
1. [Architettura e Modello di Rete](#1-architettura-e-modello-di-rete)
2. [Prerequisiti, Download e Avvio Rapido](#2-prerequisiti-download-e-avvio-rapido)
3. [Panoramica Interfaccia Utente e Layout](#3-panoramica-interfaccia-utente-e-layout)
4. [Operazioni del Dungeon Master (DM)](#4-operazioni-del-dungeon-master-dm)
   - [Stili di Gestione della Campagna (DM Agency vs Full Automation) e Barra Decisioni](#stili-di-gestione-della-campagna-dm-agency-vs-full-automation-e-barra-decisioni)
   - [Gestione Mappe, Griglia Multi-Scala e Righello](#gestione-mappe-griglia-multi-scala-e-righello)
   - [Porte, Serrature e Scasso RAW 5e](#porte-serrature-e-scasso-raw-5e)
   - [Spille di Stanza del Dungeon (Room Pins) e Boxed Text](#spille-di-stanza-del-dungeon-room-pins-e-boxed-text)
   - [Tiri Segreti del DM (Blind Rolls: /broll, /gmroll)](#tiri-segreti-del-dm-blind-rolls-broll-gmroll)
   - [Nebbia di Guerra, Illuminazione Dinamica e Line of Sight](#nebbia-di-guerra-illuminazione-dinamica-e-line-of-sight)
   - [Trappole, Pericoli e Portali (Teletrasporti)](#trappole-pericoli-e-portali-teletrasporti)
   - [Gestione Combattimento e Bilanciatore Incontri Live](#gestione-combattimento-e-bilanciatore-incontri-live)
   - [Bestiario Mostri e Indicizzatore PDF Offline](#bestiario-mostri-e-indicizzatore-pdf-offline)
   - [Handout e Condivisione Indizi](#handout-e-condivisione-indizi)
   - [Campagne, Scene, Negozi e Quest](#campagne-scene-negozi-e-quest)
   - [Gestione Party e Divisione Bottino](#gestione-party-e-divisione-bottino)
   - [Soundboard Audio](#soundboard-audio)
5. [Operazioni del Giocatore (Player)](#5-operazioni-del-giocatore-player)
   - [Wizard di Creazione e Progressione Personaggio](#wizard-di-creazione-e-progressione-personaggio)
   - [Scheda Personaggio Interattiva](#scheda-personaggio-interattiva)
   - [Sintonia con Oggetti Magici (Attunement `🔮`) e Ispirazione DM](#sintonia-con-oggetti-magici-attunement--e-ispirazione-dm)
   - [Azioni di Combattimento ed Economia del Turno Contestuale](#azioni-di-combattimento-ed-economia-del-turno-contestuale)
   - [Automazione dei Tiri Salvezza contro la Morte](#automazione-dei-tiri-salvezza-contro-la-morte)
   - [Inventario, Ingombro e Approvazione DM Online](#inventario-ingombro-e-approvazione-dm-online)
   - [Grimorio e Gestione Slot Incantesimo](#grimorio-e-gestione-slot-incantesimo)
   - [Scambi Peer-to-Peer tra Giocatori](#scambi-peer-to-peer-tra-giocatori)
   - [Macro Hotbar Rapida](#macro-hotbar-rapida)
   - [Famigli, Compagni Animali e Creature Evocate 5e RAW](#famigli-compagni-animali-e-creature-evocate-5e-raw)
   - [Sistema di Viaggio e Ordine di Marcia](#sistema-di-viaggio-e-ordine-di-marcia)
6. [Motore delle Meccaniche e Automazioni D&D 5e](#6-motore-delle-meccaniche-e-automazioni-dd-5e)
   - [Successi Critici (20 Naturale) e Fallimenti Critici (1 Naturale)](#successi-critici-20-naturale-e-fallimenti-critici-1-naturale)
   - [Calcolo di Vantaggio e Svantaggio](#calcolo-di-vantaggio-e-svantaggio)
   - [Reazioni RAW e Incantesimo Scudo (*Shield*)](#reazioni-raw-e-incantesimo-scudo-shield)
   - [Tratti Speciali: Evasione e Attacco Furtivo](#tratti-speciali-evasione-e-attacco-furtivo)
   - [Sistema di Copertura Dinamica](#sistema-di-copertura-dinamica)
   - [Attacchi di Opportunità](#attacchi-di-opportunità)
   - [Prove di Concentrazione](#prove-di-concentrazione)
   - [Assorbimento Danni, Resistenze e Ira Barbarica](#assorbimento-danni-resistenze-e-ira-barbarica)
   - [Riposi e Dadi Vita](#riposi-e-dadi-vita)
7. [Comunicazione e Voice Chat](#7-comunicazione-e-voice-chat)
   - [Chat Ricca Stile Discord](#chat-ricca-stile-discord)
   - [Sussurri Privati](#sussurri-privati)
   - [Voice Chat UDP Integrata](#voice-chat-udp-integrata)
8. [Riferimento Comandi Chat e Scorciatoie](#8-riferimento-comandi-chat-e-scorciatoie)
9. [Internazionalizzazione Bilingue (IT / EN) e Unità di Misura (ft / m)](#9-internazionalizzazione-bilingue-it--en-e-unità-di-misura-ft--m)
10. [Suite di Test e Quality Assurance](#10-suite-di-test-e-quality-assurance)

---

## 1. Architettura e Modello di Rete

D&D OmniCompanion è strutturato attorno a un'architettura Client-Server asincrona che combina la gestione affidabile dello stato via TCP con lo streaming vocale a bassa latenza via UDP.

```mermaid
flowchart TD
    subgraph Server["Server (DM Host)"]
        DM_GUI["DM GUI (dm_gui.py)"]
        DM_Auto["Automation Panel & Dock (dm_automation_panel.py)"]
        DM_Travel["Travel & Marching Order (dm_travel_dialog.py)"]
        DM_Entity["Entity & Token Dialogs (dm_entity_dialogs.py)"]
        S_Core["Game Server (server.py)"]
        S_Rules["Rules Engine (server/rules/*.py)"]
        S_Voice["Voice Server (voice_server.py: UDP 53912)"]
        S_State["GameState (common/game_state.py)"]
        S_PDF["PDF Manual Indexer (common/pdf_manuals_indexer.py)"]
    end

    subgraph Client1["Player Client 1"]
        C1_GUI["Player GUI (client.py)"]
        C1_Char["Character Manager & Sheet"]
        C1_Voice["Voice Client (voice_client.py)"]
    end

    subgraph Client2["Player Client 2"]
        C2_GUI["Player GUI (client.py)"]
        C2_Char["Character Manager & Sheet"]
        C2_Voice["Voice Client (voice_client.py)"]
    end

    S_Core <-->|TCP: Pacchetti JSON con Prefisso Lunghezza| C1_GUI
    S_Core <-->|TCP: Pacchetti JSON con Prefisso Lunghezza| C2_GUI
    S_Voice <-->|UDP: Pacchetti Audio PCM Grezzi| C1_Voice
    S_Voice <-->|UDP: Pacchetti Audio PCM Grezzi| C2_Voice
    DM_GUI --> DM_Auto
    DM_GUI --> DM_Travel
    DM_GUI --> DM_Entity
    DM_GUI --> S_Core
    S_Core --> S_Rules
    S_Rules --> S_State
```

### Sottosistemi Principali
* **`common/network_utils.py` & `common/protocol.py`**: Framing binario con prefisso di lunghezza a 4 byte su stream socket TCP, per garantire zero frammentazione dei pacchetti JSON indipendentemente dalla latenza o dalla dimensione del payload. Il modulo `protocol.py` include una **tipizzazione statica rigorosa del protocollo (`TypedDict`)** per garantire contratti di payload robusti tra client e server, l'**Isolamento di Rete del GM Layer** (i broadcast di `GAME_STATE`, `PLAYER_JOINED` e `PLAYER_MOVE` escludono automaticamente i token con `layer == "gm"` per i socket dei giocatori) e i messaggi per lavagna tattica, blind rolls (`/broll`), gestione porte e narrazione stanze.
* **`server/dm_automation_panel.py`, `dm_travel_dialog.py`, `dm_entity_dialogs.py`**: Moduli specializzati decongestionati dal controller centrale `dm_gui.py`:
  * `dm_automation_panel.py`: gestisce i 3 profili di conduzione (`🎲 Tavolo Tradizionale`, `⚖️ Ibrido Assistito`, `⚡ Full Automation`), gli 11 toggle granulari e la **Barra Fluttuante delle Decisioni DM in Sospeso** (*Pending Actions Dock*).
  * `dm_travel_dialog.py`: dialoghi interattivi per la marcia via terra, consumo razioni, ruoli di viaggio e ordine di marcia del party.
  * `dm_entity_dialogs.py`: configurazione avanzata di taglia token (da Minuscola a Mastodontica), aure magiche e attributi contestuali.
* **`common/hex_utils.py`**: Motore matematico per griglie geometriche:
  * Sistema di coordinate cubiche ($q, r, s$ con $q + r + s = 0$) con `HexLayout` per griglie esagonali, raycasting Line of Sight (LoS), proiezioni di coni ($60^\circ / 90^\circ$), sfere e linee rette AoE.
  * `SquareLayout` per griglie a scacchiera/quadrate e conversione pixel $\leftrightarrow$ griglia.
  * Funzione polimorfica `grid_distance(a, b, grid_type)` con supporto per metrica di Chebyshev (regola ufficiale D&D 5e per caselle diagonali su griglie quadrate), distanza cubica per esagoni e distanza euclidea per griglie libere (`none`/`gridless`).
* **`server/voice_server.py` & `client/voice_client.py`**: Server di broadcast e client streaming vocale UDP in tempo reale. Su sistemi Windows, il socket UDP è configurato con `SIO_UDP_CONNRESET` per intercettare gli errori ICMP Port Unreachable ed evitare che la disconnessione anomala di singoli client interrompa il loop `recvfrom` del server.
* **`client/client.py`**: Interfaccia principale e loop messaggi asincrono protetto da blocco `try...finally` in `process_queue`, garantendo la riprogrammazione ininterrotta a intervalli regolari (`self.master.after(100, ...)`) a fronte di qualsiasi payload imprevisto.
* **`server/rules/`**: Moduli di regole 5e disaccoppiati:
  * `combat.py`: iniziativa, attacchi, critici automatici entro 5ft su bersagli Incoscienti/Paralizzati, copertura e linea di vista con porte chiuse (`get_effective_map_walls`), resistenze e vulnerabilità bilingue, aure dinamiche (*Aura di Protezione* del Paladino e *Spiriti Guardiani*), azione *Preparare* (`READY_ACTION_REQUEST` / `TRIGGER_READIED_ACTION_REQUEST`), sopravvivenza a 0 PV (*Tenacia Implacabile* e *Interdizione alla Morte*), prompt per reazioni (*Scudo*, *Assorbire Elementi*, *Controincantesimo*, *Deviare Proiettili*, attacchi di opportunità) con bypass blocco turno (`is_reaction=True`), Evasione e Attacco Furtivo.
  * `movement.py`: movimento esagonale, validazione anti-cheat (verifica privilegi DM con socket di rete attivo), salvaguardia condizioni e PF temporanei sulle trappole, FoW, terreni difficili e teletrasporti tra mappe.
  * `character.py`: assorbimento danni, PV temporanei, prove di concentrazione (TS COS), 0 HP, morte istantanea, TS morte e riposi.
  * `chat.py`: chat Discord-style, formule dadi, critici Nat20/Nat1, sussurri privati e blind rolls (`/broll`, `/gmroll`).
  * `map_interaction.py`: ping, righello, porte interattive, serrature/scasso con arnesi, spille di stanza (*Room Pins*) e narrazione al tavolo.
  * `inventory.py`, `common/item_modifiers.py` & `client/character_manager.py`: scambi P2P, negozi, valuta (50 monete = 1 lb), approvazione DM, sintonia magica (`🔮`), calcolo automatico dei modificatori di CA/statistiche/TS/CD degli oggetti magici equipaggiati e sintonizzati, gestione cariche e ricarica all'alba (DMG p. 141), contenitori per singolo oggetto (`🎒 Zaino`, `⚔️ Addosso`, `🔮 Borsa Conservante`, `✨ Zaino Pratico`, `🐴 Cavalcatura`), tattica "Sfila lo Zaino a Terra" (PHB p. 190) e Regola Variante di Ingombro 5e (PHB p. 176) con penalità dinamica alla velocità effettiva.
  * `audio.py`: gestione broadcast audio e soundboard.
* **`common/character_schema.py` & `client/sheet_panels/*.py`**: Architettura modulare della Scheda Personaggio e schema dati 5e. Include il motore di validazione prerequisiti e calcolo slot per il **Multiclasse** (`check_multiclass_prerequisites`, `calculate_multiclass_spell_slots`), **Portento** del Mago Divinatore, talento **Fortunato** (*Lucky*), e i 6 pannelli specializzati (`combat_panel.py` con Attacco Poderoso `-5/+10` e Mano Secondaria TWF, `spells_panel.py` con scaling formule Upcast e Lancio Rituale, `inventory_panel.py`, `stats_panel.py`, `features_panel.py`, `notes_panel.py`).
* **`components/statblock_view.py` (`StatblockCardView`)**: Componente grafico modulare per il rendering Dark Fantasy 5e fedele al formato cartaceo dei manuali. Gestisce tre modalità polimorfiche: **Mostri/PNG** (badge CA/PV/Velocità, tabella caratteristiche, tiri salvezza, abilità, resistenze, tratti, azioni, reazioni, azioni leggendarie), **Oggetti Magici** (rarità, categoria, sintonia e proprietà) e **Incantesimi** (livello, scuola, tempo di lancio, gittata, componenti, durata e scaling superiore). Include pulsanti di azione primari contestuali e scrollbar automatica.
* **`common/srd_offline.py`**: Livello di normalizzazione dati e compendio offline. Include `normalize_ac_value` e `normalize_speed_value` per depurare i payload da artefatti e dizionari annidati (`[{}]`), parsing di stringhe complesse per movimenti multipli (volo, nuoto, scavo, scalata), conversione numerica di Gradi di Sfida frazionari (`"1/8"`, `"1/4"`, `"1/2"`), e arricchimento delle statistiche base di mostri importati da PDF o API esterne.
* **`common/file_utils.py`**: Gestione trasparente e multipiattaforma dei percorsi di filesystem (`get_base_dir()`, `get_writable_dir()`, `ensure_writable_dir()`). Separa rigorosamente le risorse read-only bundled dell'applicazione (dataset SRD, manuali base, mappe e campagne) dai dati utente dinamici e persistenti (`client_data`, impostazioni, manuali indicizzati in runtime), garantendo compatibilità sia da sorgente Python che all'interno di pacchetti standalone compilati (PyInstaller).
* **`common/i18n.py`**: Dizionario di traduzione bilingue in tempo reale (`IT`/`EN`), conversione unità Imperiale/Metrica (`ft`/`mi` $\leftrightarrow$ `m`/`km`), localizzazione taglie creature, GM layer, strumenti lavagna e motore di calcolo per scale mappa e tempi di viaggio.

---

## 2. Prerequisiti, Download e Avvio Rapido

### 📦 Download Eseguibili Standalone Precompilati (Windows & Linux)
Per eseguire D&D OmniCompanion senza dover installare Python o gestire ambienti virtuali, è possibile scaricare direttamente i pacchetti completi dalla sezione ufficiale [GitHub Releases](https://github.com/Gaian-pixel/DndOmniCompanion/releases):
* **Windows (64-bit)**: Scarica `DndOmniCompanion-v*-win64.zip`, estrai l'archivio in una cartella a piacere ed esegui `DndOmniCompanion.exe`.
* **Linux (x86_64)**: Scarica `DndOmniCompanion-v*-linux-x64.tar.gz`, estrai l'archivio (`tar -xzf ...`) ed esegui lo script di avvio `./run.sh` (oppure il binario nativo `./DndOmniCompanion`).

---

### 💻 Esecuzione da Codice Sorgente (Python)

#### Requisiti di Sistema
* **Python 3.9+** (testato e verificato fino a Python 3.14).
* **Dipendenze di Sistema Linux (Ubuntu/Debian)**:
  Per la grafica GUI Tkinter e il supporto audio/voice streaming:
  ```bash
  sudo apt-get update && sudo apt-get install -y python3-tk libportaudio2 libsndfile1
  ```
* **Installazione Dipendenze Python**:
  ```bash
  pip install -r requirements.txt
  ```
  *(Nota: `sounddevice` e `numpy` sono utilizzati per lo streaming vocale in tempo reale. In ambienti headless, server container o privi di scheda audio fisica, l'applicazione supporta automaticamente la variabile d'ambiente `DND_MOCK_AUDIO=1`).*

#### Avvio dell'Applicazione
* **Su Windows**:
  ```bash
  python main.py
  ```
* **Su Linux**:
  ```bash
  chmod +x run_linux.sh
  ./run_linux.sh
  # oppure: python3 main.py
  ```

Apparirà il selettore del ruolo del **Launcher unificato**:
1. **Dungeon Master**: Avvia il server Host DM sulle porte predefinite `5000` (TCP) e `53912` (UDP) e apre la plancia del DM (con Campagna, Editor Campagna o Sessione Rapida).
2. **Giocatore**: Cliccando su *"⚔️ Unisciti a Partita"*, si apre immediatamente la finestra modale per inserire/selezionare l'IP del server (con storico dei server recenti e pulsante rapido `🖥️ Locale (127.0.0.1)`) e scegliere il personaggio; il client si avvia già connesso ed entra direttamente nella sessione.
3. **Gestione Offline & Wizard Guidato**: Gestione completa schede personaggio e creazione guidata livello 1 senza richiedere alcuna connessione di rete.

---

### 🛠️ Script di Build e Rilascio CI/CD Multipiattaforma

* **Script di Build Locale (`build_release.py`)**:
  Compila l'applicazione con PyInstaller creando la distribuzione standalone `dist/DndOmniCompanion`:
  - **Su Windows**: include tutte le risorse (`srd_data`, `manuals`, `campaigns`, `audio_library`, `maps`), le dipendenze native e genera `DndOmniCompanion-v*-win64.zip`.
  - **Su Linux**: genera l'eseguibile binario ELF nativo, crea lo script `run.sh` con permessi di esecuzione `0755` e confeziona l'archivio `DndOmniCompanion-v*-linux-x64.tar.gz`.
* **Verifica CI GitHub Actions (`.github/workflows/ci.yml`)**:
  Attivata su push verso `main`, `dev/**`, `feat/**` e sulle pull request (`ubuntu-latest`, Python `3.11` con `xvfb`, `python3-tk` e librerie audio native). Esegue `py_compile` su tutti i moduli e test, verifica statica `pyflakes` (nomi non definiti, star import ed errori di sintassi) e l'intera suite headless `unittest discover tests -v` con `DND_MOCK_AUDIO=1` e isolamento temporaneo tramite `DND_SETTINGS_PATH` / `DND_CHARACTERS_PATH`.
* **Automazione GitHub Actions (`.github/workflows/release.yml`)**:
  Ad ogni push di un tag `v*` (o dispatch manuale), GitHub Actions esegue parallelamente i runner `windows-latest` e `ubuntu-latest`, installando i pacchetti nativi di sistema, eseguendo `build_release.py` e allegando automaticamente i file scaricabili alla GitHub Release tramite `softprops/action-gh-release@v2`.
* **Separazione Percorsi Read-Only e Writable (`common/file_utils.py`)**:
  - `get_base_dir()`: individua la cartella dei dati immutabili distribuiti con l'applicazione (cartella del codice sorgente o `_internal`/cartella di bundle PyInstaller).
  - `get_writable_dir()`: restituisce e garantisce la presenza delle cartelle scrivibili dall'utente (`client_data`, database, log, cache manuali indicizzati), assicurando la persistenza dei dati e prevenendo errori di permessi quando l'applicazione è installata in cartelle protette di sistema.

---

## 3. Panoramica Interfaccia Utente e Layout

Sia l'interfaccia DM che quella Giocatore sono realizzate con **ttkbootstrap** in stile dark fantasy moderno, organizzate in un layout a 3 colonne ispirato ai moderni VTT e a Discord:

| Colonna | Componente | Scopo |
|---|---|---|
| **Toolbar Sinistra** | Striscia Icone Compatta | Strumenti mappa contestuali (`👆` Seleziona/Centra, `📏` Righello Multi-Scala, `💥` Area d'Effetto, `📍` Ping, `📖` Manuali, `🚪` Teletrasporto, `☁️` Nebbia di Guerra) con tooltip. |
| **Viewport Centrale** | `HexMapCanvas` | Canvas esagonale infinito con zoom e pan, **Initiative Ribbon HUD** in alto al centro durante il combattimento, **HUD Glassmorphism Zoom/Centra** in basso a sinistra, Nebbia di Guerra dinamica, aloni di luce, aure, token, badge condizioni, muri e vettori righello. |
| **Sidebar Destra** | Notebook a Tab | Schede per Chat / Log Dadi, Controlli Vocali, Hero Summary Card & Economia Turno, Tracker Party & PNG, Mondo & Calendario, Bestiario e Audio/SFX. |

* **Tavolozza Comandi Rapida (`Ctrl+K`)**: Premi `Ctrl+K` in qualsiasi momento per cercare regole 5e, mostri, incantesimi, token sulla mappa o eseguire tiri `/roll` istantanei.

### Architettura Mono-Finestra (Single-Window & Decoupled Frame Pattern)

D&D OmniCompanion implementa un pattern architetturale disaccoppiato che consente di utilizzare i componenti dell'interfaccia sia come frame integrati in-place sia come finestre di dialogo indipendenti (`Toplevel`):

1. **Pattern `*Frame` vs `*Dialog`**:
   * I componenti principali dell'interfaccia sono ingegnerizzati ereditando da `ttk.Frame` (o `tk.Frame`), accettando un contenitore `parent` generico e separando la logica di presentazione dal container di primo livello:
     * `CharacterManagerFrame` (in `client/character_manager_ui.py`) $\leftrightarrow$ `CharacterManagerDialog`
     * `CharacterCreationWizardFrame` (in `client/character_creation_wizard.py`) $\leftrightarrow$ `CharacterCreationWizardDialog`
     * `CharacterSheetFrame` (in `client/character_sheet_ui.py`) $\leftrightarrow$ `CharacterSheetDialog`
     * `CampaignEditorFrame` (in `server/campaign_editor_ui.py`) $\leftrightarrow$ `CampaignEditorDialog`
   * I corrispondenti `*Dialog` fungono da leggeri wrapper che creano un `tk.Toplevel`, istanziano il rispettivo `*Frame` ed espongono i metodi delegati, garantendo piena retrocompatibilità.

2. **Navigazione In-Place nel Launcher (`main.py`)**:
   * Il launcher unificato gestisce la navigazione tra le schermate tramite un container a vista singola. Quando l'utente seleziona un'opzione (es. Gestione Personaggi o Editor Campagna), il pannello di selezione iniziale viene nascosto (`pack_forget()`) e viene montato il relativo `*Frame`.
   * Un banner persistente in alto (`_build_banner()`) fornisce il pulsante `[ ← Torna al Menu Principale ]` per smontare il frame attivo e ripristinare il selettore dei ruoli.

3. **Center Overlay e Ciclo di Vita Dock/Detach nel Client VTT (`client/client.py`)**:
   * **Center Overlay**: La Scheda PG viene montata dinamicamente come un overlay centrale (`_sheet_overlay_frame`) posizionato sopra il viewport della mappa con `place()`, corredato di barra del titolo con pulsanti `[ ◱ Stacca Finestra ]` e `✖`.
   * **Scorciatoie Globali**: I tasti **`C`** (toggle overlay / riaggancia) ed **`Esc`** (chiudi overlay se attivo) sono agganciati alla toplevel principale (`<c>`, `<C>`, `<Escape>`).
   * **Stacco (`detach_character_sheet()`)**: Distrugge il frame overlay interno, crea un nuovo `tk.Toplevel` (`_sheet_window`), istanzia `CharacterSheetFrame` nella nuova finestra e aggiunge il pulsante `[ ◰ Riaggancia alla Mappa ]`.
   * **Riaggancio (`dock_character_sheet()`)**: Chiude in modo pulito la finestra staccata e ricrea l'overlay centrale sulla mappa, garantendo la totale continuità dello stato del personaggio.

---

## 4. Operazioni del Dungeon Master (DM)

### Stili di Gestione della Campagna (DM Agency vs Full Automation) e Barra Decisioni
Il server implementa un'architettura granulare per arbitrare il livello di automazione delle regole 5e, disaccoppiata in `server/dm_automation_panel.py` e integrata nel `GameState`:
* **Modello Dati**:
  * `GameState.automation_profile`: memorizza il profilo globale attivo (`"traditional"`, `"hybrid"`, `"full"`).
  * `GameState.automation_toggles`: dizionario di 11 flag booleani indipendenti (`auto_attack_damage`, `auto_aoe_damage`, `auto_concentration`, `auto_advantage_disadvantage`, `auto_critical_damage`, `auto_traps`, `auto_turn_economy`, `auto_spell_slots`, `auto_encumbrance`, `auto_death_saves`, `auto_weather_effects`).
* **Profili Operativi**:
  * **`🎲 Tavolo Tradizionale`**: Mantiene il controllo completo nelle mani del DM. Gli attacchi e le magie calcolano i valori matematici ma non alterano i PV senza l'approvazione del Master; le porte e i tiri salvezza lasciano spazio alla narrazione; nessun muro invisibile blocca i token.
  * **`⚖️ Ibrido Assistito`**: Ideale per la maggior parte dei tavoli. Risolve automaticamente le regole complesse (coperture, resistenze, condizioni, formule) e inoltra le richieste critiche (danni ai PG, eventi di morte) alla barra decisioni.
  * **`⚡ Full Automation`**: Modalità videogioco tattico. Danni sottratti istantaneamente, turni rigidamente bloccati per chi non è attivo, reazioni e trappole automatiche.
* **Barra Decisioni DM in Sospeso (*Pending Actions Dock*)**:
  * Un componente dock flottante semi-trasparente posizionato in basso al centro della schermata del DM.
  * Quando un'azione richiede arbitraggio, viene generata una card con anteprima e pulsanti di risoluzione a 1-click: `[ ✅ Applica ]`, `[ ✂️ Dimezza ]`, `[ ✏️ Modifica ]`, `[ ❌ Nega ]`.

### Gestione Mappe, Griglia Multi-Scala e Righello
* **Caricamento Mappe**: Vai su `File -> Carica Mappa`. Formati supportati: `.png`, `.jpg`, `.jpeg`, `.json`.
* **Motore Multi-Griglia (Esagonale, Quadrata, Senza Griglia)**:
  * **Griglia Esagonale (`hex`)**: coordinate cubiche e orientamento flat-topped/pointy-topped.
  * **Griglia a Scacchiera / Quadrata (`square`)**: mappatura matriciale e calcolo distanze con metrica di Chebyshev standard D&D 5e (le diagonali contano come 1 passo standard da 5 ft).
  * **Senza Griglia (`none` / `gridless`)**: sopprime la griglia grafica per mappe illustrative; il movimento calcola la distanza euclidea reale.
  * **Selettore Rapido Griglia (`📐 Griglia`)**: pulsante dinamico sulla barra superiore del DM per cambiare in tempo reale la tipologia di griglia della mappa attiva.
* **Motore Mappa Multi-Scala (DMG p. 14)**:
  * **Scala Combattimento** (`hex_size=30` o `60`): $1\text{ hex} = 5\text{ ft}$ ($1.5\text{ m}$).
  * **Scala Esplorazione / Provincia** (`hex_size=35`): $1\text{ hex} = 1\text{ mi}$ ($1.5\text{ km}$, $\sim 20\text{ min}$ di marcia/hex).
  * **Scala Mondo / Regione** (`hex_size=15`): $1\text{ hex} = 6\text{ mi}$ ($9\text{ km}$, $2\text{ ore}$ di marcia/hex; $4\text{ hex} = 1\text{ giorno}$).
  * **Scala Personalizzata**: Qualsiasi valore di distanza e unità (`ft`, `m`, `mi`, `km`) per esagono.
  * **Selettore Rapido Scala (`📏 Scala`)**: Clicca sul badge della scala nella barra superiore del DM per cambiare al volo la scala della mappa attiva e trasmetterla in tempo reale a tutti i giocatori connessi.
* **Editor Mappe**: Scegli `Strumenti -> Editor Mappe` per configurare raggio celle, tipo di griglia (`grid_type`), offset, scala, muri statici, trappole, portali e luci.

### Porte, Serrature e Scasso RAW 5e
* **Stati Porte**: `open` (aperta), `closed` (chiusa), `locked` (chiusa a chiave con CD), `secret` (segreta), `barred` (sbarrata dall'interno).
* **Meccanica di Scasso RAW (PHB p. 154)**:
  * Richiede *Arnesi da Scasso* nell'inventario del PG.
  * Prova di Destrezza con bonus competenza contro la CD della serratura.
  * Supporto per tentativi di forzatura con prova di Forza (Atletica) e apertura magica con incantesimo *Scassinare* (*Knock*).
* **Integrazione con i Profili di Automazione**: Con il profilo *Tradizionale*, il tentativo di scasso richiede l'arbitraggio del DM nella barra decisioni per descrivere l'esito narrativo o applicare imprevisti.

### Spille di Stanza del Dungeon (Room Pins) e Boxed Text
* **Spille Interattive (`[ 📌 ]`)**: Il DM può posizionare spille numerate o titolate sulla mappa collegate ai paragrafi dell'avventura.
* **Boxed Text Narrativo**: Riquadro formattato di narrazione ambientale che il DM può leggere a voce o trasmettere istantaneamente con un click (**`📢 Leggi al Tavolo`**) in chat come pergamena condivisa.
* **Note Segrete del DM**: Area protetta per trappole celate, tattiche dei mostri, tesori nascosti e CD di investigazione, visibile esclusivamente al Master.

### Tiri Segreti del DM (Blind Rolls: `/broll`, `/gmroll`)
* **Comandi Chat**: `/broll <formula> [motivo]` o `/gmroll <formula> [motivo]`.
* **Sicurezza Anti-Metagame**: Il server calcola il tiro con il motore matematico di `common/dice.py`. Il valore del dado, i modificatori e il totale sono inviati via TCP solo al socket del DM (`BLIND_ROLL_DM_NOTIFY`). Il giocatore riceve una notifica di avvenuto invio senza conoscere il numero uscito.

### Nebbia di Guerra, Pennello Manuale, Luci e Line of Sight
* **Nebbia di Guerra Dinamica (FoW)**: Il canvas nasconde automaticamente le celle inesplorate ai giocatori.
* **Pennello Manuale FoW (`Raggio: 0, 1, 2, 3`)**: Nel pannello FoW (`[ ☁️ ]`), il DM può selezionare un raggio circolare e cliccare sulla mappa con tasto sinistro (scopri) o tasto destro (nascondi) per dipingere o ripristinare la nebbia su gruppi di celle contigue.
* **Visione Condivisa del Party**: Man mano che un token del party si muove, le celle entro il suo raggio visivo vengono rivelate.
* **Illuminazione Dinamica**: I token che portano fonti di luce (es. Torce: 20 ft intensa / 20 ft fioca; Lanterne: 30 ft intensa / 30 ft fioca) illuminano dinamicamente in tempo reale.
* **Filtro Oscurità (`[ 🌑 ]`) & Oscurità Magica**:
  * Toggle a 1-click sulla toolbar del DM (`[ 🌑 ]`) o comando chat `/darkness` / `/oscurita`: immerge l'intera mappa nell'oscurità totale (`#000000`).
  * Regole di visibilità dinamica: le celle non illuminate da torce/lanterne o scurovisione appaiono oscurate.
  * Sfere di Oscurità Magica: posizionabili con click destro sulla mappa $\rightarrow$ `🌑 Piazza Sfera di Oscurità Magica (R=3)`. La normale Scurovisione non penetra l'oscurità magica (PHB p. 194-195).
* **Line of Sight Reale (LoS)**: Il raycasting geometrico valuta la linea di tiro/vista bloccandola contro i muri (`wall_hexes`).

### Taglie Creature e Livello Nascosto DM (GM Layer)
* **Taglie Ufficiali 5e**: Supporto nativo per le 6 taglie (**Minuscola**, **Piccola**, **Media**, **Grande**, **Enorme**, **Mastodontica**), con scalatura visiva automatica del raggio token sul canvas da $0.5\times$ a $3.5\times$. Configurazione rapida con click destro sul token $\rightarrow$ `Taglia Creatura (Size)`.
* **Livello Nascosto DM (GM Layer)**:
  * Consente di nascondere token mostri o trappole ai client giocatori.
  * Rendering DM: token semitrasparente con anello viola tratteggiato e badge `[GM]`.
  * Filtro Sicurezza Rete: a livello di protocollo TCP (`network_utils.py` e `game_state.py`), i pacchetti `GAME_STATE`, `PLAYER_JOINED` e `PLAYER_MOVE` escludono integralmente le entità con `layer == "gm"` per i socket dei giocatori, garantendo zero fughe di metagame.
  * Attivazione/disattivazione rapida con click destro sul token $\rightarrow$ `👁️ Livello DM (GM Layer)`.

### Trappole, Terreni Difficili, Pericoli e Portali (Teletrasporti)
* **Trappole**: Quando un token entra in un esagono trappola, il server:
  1. Confronta la Percezione Passiva con la CD di Individuazione della trappola.
  2. Se attivata, calcola il danno e richiede al giocatore un Tiro Salvezza su Destrezza.
  3. Rivela visivamente la trappola sulla mappa con un avviso in chat.
* **Terreni Difficili e Pericolosi (Hazard)**:
  * 5 tipologie con texture e colori distintivi: **Fango** (`mud`), **Ghiaccio Scivoloso** (`ice`), **Rovi Spinosi** (`briars`), **Macerie** (`rubble`), **Palude Profonda** (`swamp`).
  * **Movimento Rallentato**: Il calcolo di percorso (`hex_linedraw`) applica costo di movimento $\times 2$ (cumulativo con la condizione `Prono`).
  * **Pericoli all'Ingresso**: Entrare in un esagono di Ghiaccio richiede un Tiro Salvezza su Destrezza con CD 10 per non cadere Prono; entrare nei Rovi infligge automaticamente $1d4$ danni perforanti con avviso in chat.
  * **Applicazione al Volo e Pennello DM**: Il DM può applicare terreni con click destro sull'esagono $\rightarrow$ `🌾 Terreno Difficile...` oppure tramite il pannello pennello `[ 🪨 ]` sulla toolbar sinistra (raggio 0, 1, 2 con selezione tipologia).
* **Portali e Teletrasporti**: Cliccando su `[ 🚪 ]` nella toolbar del DM è possibile associare una coordinata esagonale (es. `5,5`) a un file mappa di destinazione (es. `dungeon_level2.json`). Quando un token calpesta l'esagono, il server trasferisce automaticamente il party sulla nuova mappa.

### Gestione Combattimento e Bilanciatore Incontri Live
1. **Avvio del Combattimento**: Clicca su **Inizia Combattimento** nel tab `Iniziativa & PG`.
2. **Iniziativa Mostri di Massa**: Il DM può cliccare su **🎲 Tira Iniziativa Mostri** per tirare istantaneamente l'iniziativa di tutti i mostri nello scontro applicando i modificatori di Destrezza.
3. **Rotazione dei Turni**: Usa **Prossimo Turno ⏩** o **⏪ Turno Precedente** per avanzare nell'ordine d'iniziativa. Il token attivo è evidenziato con un doppio anello dorato sulla mappa e nel **Ribbon HUD** superiore.
4. **Tracciatore Durata Effetti & Tiri Salvezza Save-Ends (5e RAW)**:
   * **Presets Ufficiali 5e**: Accessibili dal dialogo stati/condizioni pedina, con durate in round (*Benedizione*, *Ira*, *Scudo*, *Velocità*, *Invisibilità*...) ed effetti Save-Ends (*Blocca Persone*, *Anatema*, *Cecità*, *Risata di Tasha*, *Lentezza*, *Paura*, *Avvelenato*).
   * **Risoluzione Automatica a Fine Turno**: Al termine del turno di ciascun combattente, il server interroga gli effetti Save-Ends. Se il giocatore è connesso riceve il prompt interattivo con il modificatore TS corretto; per mostri/PNG il server calcola e tira automaticamente. Il superamento della CD rimuove immediatamente l'effetto e la condizione.
   * **Badge HUD & Token**: Indicatori pill con round residui o CD (*✨8r*, *🧊CD14*, *🛡️1r*) visualizzati in tempo reale sia sulle card dell'Initiative Ribbon superiore che sui badge token.
   * **Rottura Concentrazione Globale**: Se l'incantatore perde la concentrazione, tutti gli effetti mantenuti collegati su qualsiasi bersaglio della mappa decadono istantaneamente.
5. **Calcolatore Difficoltà Incontri Live (DMG p. 82)**:
   * Il pannello DM somma dinamicamente i livelli dei giocatori e i Gradi di Sfida (CR) dei mostri.
   * Calcola gli XP rettificati usando i moltiplicatori 5e per numero di mostri (da $1.5\times$ a $4\times$).
   * Mostra in tempo reale la difficoltà: **Banale**, **Facile**, **Medio**, **Difficile** o **Mortale**.
6. **Meccaniche Boss e Azioni Leggendarie**:
   * **Resistenze Leggendarie**: I mostri dotati di resistenze leggendarie (es. 3/giorno) possono trasformare un Tiro Salvezza fallito in un successo con 1 click.
   * **Azioni Leggendarie**: Spendi punti azione leggendaria fuori dal turno del boss, con reset automatico all'inizio di ogni round.
7. **Multi-Selezione Token ed Operazioni di Gruppo del DM**:
   * **Supporto Esteso Tkinter (`selectmode=tk.EXTENDED`)**: La listbox del DM supporta selezioni multiple combinate tramite `Ctrl+Click` o `Shift+Click`.
   * **Selezione su Canvas**: L'evento `_on_canvas_click` su `MapCanvas` intercetta `Ctrl + Click Sinistro`, aggiungendo o rimuovendo il token dal set `self.selected_tokens`. Sul canvas viene renderizzato un anello dorato tratteggiato (`#F59E0B`) attorno a tutte le pedine selezionate.
   * **Iniziativa di Gruppo (`roll_group_initiative`)**: Tira simultaneamente l'iniziativa per tutte le entità selezionate con un click sul pulsante `[ 🎲 Iniziativa Gruppo ]`.
   * **Modifica PV Bulk (`open_modify_hp_dialog`)**: Applica danni o cure di gruppo specificando un importo relativo (`+10`, `-5`) o assoluto a tutti i token selezionati.
   * **Eliminazione di Gruppo (`delete_selected_group`)**: Rimuove contestualmente tutti i token selezionati con popup di conferma.

### Bestiario Mostri, Compendio Split View e Indicizzatore PDF Offline
* **Compendio & SRD Split View (`server/compendium_ui.py`)**:
  * **Architettura Master-Detail**: pannello diviso tramite `ttk.PanedWindow` orizzontale o contenitore a griglia a 2 colonne. La colonna di sinistra ospita la barra di ricerca, i controlli di filtraggio rapido (CR, tipo creatura, rarità) e la `ttk.Treeview`/`tk.Listbox` con indicazione del numero di risultati. La colonna di destra ospita l'istanza di `StatblockCardView` con scrolling reattivo e canvas dedicato.
  * **Rendering Statblock 5e Integrato**: renderizza attributi numerici e descrittivi estratti dalle API o dai manuali PDF con tipografia ad alto contrasto dark fantasy.
  * **Spawning ed Integrazione di Rete**: il pulsante primario richiama `on_monster_spawned` su `DM_GUI`, instanziando l'entità come `Player` (`is_party_member=False`) con coordinate sull'ultimo esagono cliccato o al centro del viewport e trasmettendo il broadcast `PLAYER_JOINED` e `PLAYER_STATS_UPDATE` a tutti i client connessi.
* **Pannello Bestiario DM (`server/dm_bestiary_panel.py`)**:
  * Componente integrato nella sidebar destra del DM. Include pulsanti di filtraggio rapido per Grado di Sfida (*Tutti, 0-1/2, 1-4, 5-9, 10-14, 15-19, 20+*) e Tipo Creatura (*Drago, Non Morto, Umanoide...*).
  * **Mini-Statblock e Preview Reattiva**: visualizza istantaneamente un sommario completo con badge CA/HP/Velocità e tabella caratteristiche essenziali, mantenendo retrocompatibilità completa con `self.bestiario_preview`.
  * **Spawning Diretto**: doppio click su qualsiasi mostro per schierarlo all'istante sulla mappa senza dover aprire finestre secondarie.
* **Pipeline di Normalizzazione Dati (`common/srd_offline.py`)**:
  * `normalize_ac_value`: converte rappresentazioni eterogenee (interi, dizionari con chiavi `'value'`/`'type'`, liste di dizionari JSON grezze) in stringhe eleganti conformi ai manuali (es. `18 (armatura a piastre)`).
  * `normalize_speed_value`: parsa dizionari con chiavi `"walk"`, `"fly"`, `"swim"`, `"burrow"`, `"climb"`, garantendo una visualizzazione multi-movimento chiara sia nella scheda DM che su mappa.
* **Indicizzatore PDF Offline (`common/pdf_manuals_indexer.py`)**: Cerca istantaneamente offline all'interno dei manuali PDF ufficiali indicizzati nella cache `manuals/pdf_index_cache.json`.

### Handout e Condivisione Indizi
* Apri `Strumenti -> Condividi Documento testuale` o `Condividi Immagine (Handout)`.
* Trasmette immediatamente a tutti i client connessi una finestra modale in stile pergamena o l'illustrazione condivisa.

### Campagne, Scene, Negozi e Quest
* **Gestore Campagne e Scene**: Prepara gli incontri in anticipo come "Scene" collegate a mappe e mostri specifici.
* **Sistema Negozi ed Economia**: Apri empori di mercanti dove i giocatori possono consultare merci e acquistare equipaggiamento.
* **Quest Log**: Traccia missioni Attive, Completate e Fallite con ricompense.

### Diario Narrativo di Campagna Continuativo (Multi-Session Journal)
* **Memoria Multi-Sessione**: accessibile dal menu `File -> 📖 Diario Narrativo di Campagna...` o dal pulsante `[ 📖 Diario ]` nella card campagna. Salva e preserva la cronistoria cumulativa di tutte le sessioni giocate.
* **Cattura Eventi Automatica**: il motore registra in tempo reale combattimenti, mostri uccisi, eroi a 0 PF, bottini raccolti, scassi/trappole e riposi.
* **Sintesi Narrativa RPG Immersiva**: genera prosa fluida articolata in capitoli tematici senza filastrocche o freddi tabulati.
* **Note Private DM & Anti-Metagame**: tab riservato per segreti di trama del Master, rigorosamente omesso dalle trasmissioni di rete verso i giocatori.
* **Sincronizzazione in Tempo Reale**: pulsante `📢 Trasmetti ai Giocatori` per inviare la cronaca aggiornata a tutto il tavolo.
* **Esportazione Multipla**: Pergamena dark fantasy HTML con supporto stampa, Markdown completo (.md) e formattazione rapida per Discord/WhatsApp.

### Gestione Party e Divisione Bottino
* **Separazione Party vs PNG**: Fuori dal combattimento, la lista del DM separa `--- MEMBRI DEL PARTY ---` e `--- PNG & MOSTRI ---`.
* **Dividi Denaro**: Clicca su **💰 Dividi Denaro** e inserisci l'ammontare di Monete d'Oro (MO) da dividere equamente tra tutti i membri del party.

### Soundboard Audio
* Il tab `Audio / SFX` fornisce pulsanti di broadcast immediato per musiche d'ambiente ed effetti sonori riprodotti in sincronia sui client.

### Lavagna Tattica Condivisa (Whiteboard) ed Esportazione Session Log
* **Lavagna Tattica Condivisa (`[ ✏️ ]` / `[ 🗑️ ]`)**: disegno a mano libera condiviso broadcastato in real-time a tutti i client. Pulsante di pulizia immediata con notifica TCP di reset.
* **Esportazione Registro di Sessione (`File -> 📜 Esporta Registro di Sessione...`)**: esporta l'intero transcript della sessione (tiri, attacchi, chat, sussurri) in formato Markdown (`.md`) o HTML.

---

## 5. Operazioni del Giocatore (Player)

### Wizard di Creazione e Progressione Personaggio
* **UI Stile Baldur's Gate in 5 Passi**:
  * **Passo 1: Razza**: Selezione delle 9 razze canoniche 5e con matrice statistiche, longevità, sensori speciali, resistenze e sinergie. Include il **Compendio Comparativo Avanzato Master-Detail (`[ 📊 Tabella Comparativa ]`)** con ricerca live, filtri tematici a 1-click (`[Tutte]`, `[🛡️ Resistenze]`, `[👁️ Scurovisione]`, `[🏃 Taglia Piccola]`, `[⚔️ Mischia]`, `[✨ Magiche]`), tabella master a 6 colonne con scroll bidirezionale, anteprima reattiva a destra (lore, resistenze, sinergie, tratti completi e sottorazze) e selezione a doppio click.
  * **Passo 2: Classe**: Selezione delle 12 classi canoniche 5e con Dado Vita ($1\text{d6}$–$1\text{d12}$), Caratteristiche Primarie, Tiri Salvezza, Ruolo, consigli Quick Build ed equipaggiamento di partenza. Include il **Compendio Comparativo Classi** con filtri per categoria (`[Tutte]`, `[Marziali]`, `[Incantatori]`, `[Ibridi]`, `[Esperti]`).
  * **Passo 3: Caratteristiche**: Standard Array, Point Buy (27 punti) o Tiro Dadi (4d6 drop lowest) con applicazione automatica dei bonus razziali.
  * **Passo 4: Background**: Competenze, lingue ed equipaggiamento di background.
  * **Passo 5: Dettagli, Avatar & Token**: Assegnazione nome, divinità, note e caricamento dell'avatar.
* **Avatar Personaggio & Generazione Automatica Token su Mappa**:
  * L'immagine caricata per il personaggio (o per PNG e mostri dal DM) viene automaticamente trasformata nel **Token Grafico Tattico renderizzato sul Canvas Mappa**, con ritaglio circolare antialiased, anello colorato coordinato alla fazione/classe e scalatura automatica in base alla Taglia della creatura (da *Minuscola* $0.5\times$ a *Mastodontica* $3.5\times$).
* **Wizard di Level-Up & Multiclasse (PHB Cap. 6)**:
  * Consente di salire di livello nella classe primaria o acquisire livelli in una qualsiasi delle 12 classi 5e previa verifica automatica dei prerequisiti di caratteristica (`min 13`).
  * Calcola automaticamente la tabella degli **Slot Incantatore Multiclasse** (PHB p. 165) combinando incantatori pieni, mezzi e terzi, mantenendo separata la *Magia del Patto* del Warlock.
  * Calcola l'aumento dei PV (tiro del Dado Vita della classe scelta o media fissa).
  * Recupera automaticamente dal compendio SRD i privilegi di classe del nuovo livello e popola sia `features` che `features_list` con sincronizzazione immediata sul modello dati per scongiurare qualsiasi perdita di capacità al salvataggio della scheda.
  * Gestisce gli Aumenti dei Punteggi di Caratteristica (ASI) o Talenti, imponendo il **tetto massimo di 20** per i punteggi di caratteristica ed escludendo la selezione duplicata nella modalità +1/+1.
  * Ricalcola istantaneamente il bonus di competenza ($2 + \lfloor(\text{Livello Totale}-1)/4\rfloor$) e aggiorna tiri salvezza, prove di abilità e attacchi.
  * Sblocca le progressioni di slot incantesimo aggiornate, includendo le tabelle dedicate per **Artefice** (2 slot al 1° livello) e **Terzi Incantatori** (*Cavaliere Mistico* e *Mistificatore Arcano* dal 3° livello).

### Scheda Personaggio Interattiva (Pannelli Modulari)
Organizzata in schede chiare coordinate da `CharacterSheetFrame`:
* **Tab Combattimento & Statistiche (`stats_panel.py`)**: PV attuali/massimi con barra proporzionale, PV Temporanei, CA dinamica comprensiva di oggetti magici, Velocità, Iniziativa, Condizioni attive, Tiri contro la Morte, Dadi Vita, le 6 caratteristiche base (con eventuali override magici come *Amuleto della Salute* o *Cintura dei Giganti*), Tiri Salvezza e tutte le 18 Abilità con Competenza/Maestria, oltre a barra rapida per **Portento** (`2d20`/`3d20`) e **Fortunato** (`3/3`).
* **Tab Armi & Attacchi (`combat_panel.py`)**: Gestione armi equipaggiate, tiri rapidi per colpire/danni (con *Fortuna dell'Halfling* e *Combattere con Armi Possenti*), toggle **Attacco Poderoso (`-5 TxC / +10 Danni`)** e pulsante **Mano Secondaria (`🗡️ 2ª Mano`)**.
* **Tab Inventario (`inventory_panel.py`)**: Inventario con pesi, quantità, oggetti sintonizzati (`🔮` max 3), contatore e spesa **Cariche Oggetti Magici (`⚡ X/Y`)** con regola `1d20` sull'ultima carica (DMG p. 141), Borsa delle Monete e peso totale rispetto alla capacità di carico ($\text{FOR} \times 15\text{ lbs}$).
* **Tab Grimorio (`spells_panel.py`)**: Slot incantesimo di livello 1–9 con contatori attuali/massimi, ricerca incantesimi, dialog modale di **Upcasting con scaling automatico delle formule di dado** e opzione **Lancio come Rituale (`+10 min, 0 slot`)**.
* **Tab Privilegi & Diario (`features_panel.py`, `notes_panel.py`)**: Tratti razziali, privilegi di classe, tracciatore **Risorse di Classe Speciali** e note personali in Markdown.

### Sistema Risorse di Classe Speciali
* **Automazione di Classe**: All'atto della creazione o level-up, il sistema popola automaticamente le risorse caratteristiche della classe scelta (es. *Punti Ki*, *Ira*, *Ispirazione Bardica*, *Forma Selvatica*, *Canale di Divinità*, *Azione Impetuosa*, *Secondo Fiato*, *Punti Stregoneria*, *Imposizione delle Mani*).
* **Contatori Interattivi**: Controlli `[-]` / `[+]` per spendere o ripristinare cariche istantaneamente.
* **Risorse Custom**: Possibilità di aggiungere risorse arbitrarie con Nome, Massimo e Regola di Recupero (*Riposo Breve* vs *Riposo Lungo*).
* **Recupero Automatico**: Durante un Riposo Breve o Lungo, il motore aggiorna le sole risorse congruenti con la tipologia di riposo effettuato.

### Sintonia con Oggetti Magici (Attunement `🔮`) e Ispirazione DM
* **Sintonia Magica (DMG p. 136)**:
  * Tracciamento rigoroso del vincolo a un massimo di **3 oggetti magici sintonizzati** per personaggio.
  * Gli oggetti sintonizzati applicano automaticamente i modificatori alle statistiche, alla CA e ai tiri per colpire/danni.
  * Il tentativo di sintonizzare un quarto oggetto richiede prima di interrompere una sintonia esistente durante un riposo breve.
* **Ispirazione del DM**:
  * Badge di stato visibile nella testata della scheda e nella summary card (`✨`).
  * Il DM può conferirla con 1 click o revocarla.
  * Il giocatore può spendere l'Ispirazione per applicare automaticamente Vantaggio (`2d20kh1`) al prossimo tiro per colpire, tiro salvezza o prova.

### Azioni di Combattimento ed Economia del Turno Contestuale
Il pannello **Economia Turno** del Giocatore si adatta automaticamente allo stato del combattimento:
* **Fuori dal Combattimento (`🧭 Modalità Esplorazione - Movimento Libero`)**:
  * I badge (`⚡ Azione`, `✨ Bonus`, `🛡️ Reazione`) restano in modalità `Libera (Esplorazione)` e non vengono mai bloccati quando ci si muove, si attacca o si lanciano incantesimi fuori dal combattimento.
  * La barra del movimento mostra la velocità per singolo spostamento (`👟 Velocità: 30 ft / 9 m (Libero)`).
* **Durante il Combattimento (`Economia Turno`)**:
  1. **Notifica del Turno**: Appaiono il banner visivo, la freccia `▼` sull'**Initiative Ribbon HUD** e il toast ("È IL TUO TURNO!"). Tutte le risorse del turno si resettano automaticamente tramite `TURN_ECONOMY_UPDATE`.
  2. **Movimento**: Clicca sull'esagono di destinazione (il percorso è validato rispetto alla velocità residua; la condizione `Prono` raddoppia il costo di movimento).
  3. **Menu Azione**: Clicca su `Azione` per scegliere le azioni standard 5e (**Attacco**, **Lancia Incantesimo / AoE**, **Scatto**, **Disimpegno**, **Schivata**, **Aiuto**).
  4. **Termina Turno**: Clicca su `Termina Turno` per passare l'iniziativa al combattente successivo.

### Automazione dei Tiri Salvezza contro la Morte
* Se inizi il tuo turno a **0 PV**:
  * Si apre automaticamente la richiesta di Tiro Salvezza contro la Morte (eseguibile anche con `/tsmorte`, `/deathsave` o `/ds`).
  * **20 Naturale**: Recuperi immediatamente 1 PV e rimuovi la condizione `Incosciente`.
  * **Tiro $\ge 10$**: +1 Successo (a 3 successi ottieni la condizione `Stabilizzato`).
  * **Tiro $< 10$**: +1 Fallimento.
  * **1 Naturale**: Conta come **2 Fallimenti** (a 3 fallimenti ottieni la condizione `Morto`).
* **Subire Danni a 0 PV**: Subire danni a 0 PV assegna automaticamente **1 fallimento** ai tiri contro la morte (o **2 fallimenti** se l'attacco subito è un Colpo Critico).
  * **Morte Permanente & Spoglie del Cadavere**: Al terzo fallimento accumulato, il personaggio riceve lo status `💀 Morto`; il server genera automaticamente un token cadavere interattivo sul terreno di scontro con bottino ed equipaggiamento recuperabile dal party.
  * **Cure a 0 PV**: Ricevere una guarigione a 0 PV ripristina i Punti Ferita, azzera completamente i successi e fallimenti dei tiri salvezza contro la morte, e rimuove all'istante le condizioni `Incosciente` e `Stabilizzato`.
  * **Morte Istantanea**: Un danno in eccesso pari o superiore ai PV Massimi causa la morte istantanea immediata.

### Inventario, Ingombro e Approvazione DM (Online & Offline)
* **Regole di Approvazione Master Anti-Cheat (Online & Offline)**:
  * **Blocco Aggiunta/Rimozione Autonoma da SRD**: I giocatori non possono inserire o rimuovere arbitrariamente oggetti nell'inventario o incantesimi nel grimorio tramite il compendio SRD senza l'approvazione del Dungeon Master.
  * Questa regola architetturale è attiva **sia durante le sessioni multiplayer connesse, sia in modalità offline durante la gestione del personaggio**, prevenendo qualsiasi alterazione arbitraria delle schede. Ogni richiesta genera un evento di approvazione formale inviato al server (`ITEM_APPROVAL_REQUEST` / `SPELL_APPROVAL_REQUEST`).
* **Sincronizzazione Valute & Peso Reale Corretto**:
  * **Sincronizzazione Bidirezionale**: Le monete (`MR`, `MA`, `ME`, `MO`, `MP`) sono sincronizzate in tempo reale tra la borsa nell'inventario e la tabella superiore delle valute.
  * **Calcolo Dinamico del Peso**: Il peso totale dell'inventario somma fedelmente tutti gli oggetti fisici trasportati e il peso reale delle monete secondo la regola ufficiale 5e ($50\text{ monete} = 1\text{ lb}$).
* **Gestione Contenitori & Spazi Extradimensionali**:
  * Collocazione immediata a `🎒 Zaino`, `⚔️ Equipaggiato`, `🔮 Borsa Conservante`, `✨ Zaino Pratico`, o `🐴 Cavalcatura`. Il carico all'interno di borse extradimensionali (fino a 500 lbs) non grava sul peso corporeo del personaggio.
* **Materiali di Consumo Spendibili & Pozioni di Cura (`[-1]` / `[+1]`)**:
  * Pulsanti inline direttamente sulla riga dell'oggetto per munizioni, pozioni, torce e razioni per spendere o reintegrare cariche con 1 click. L'uso di pozioni o rimedi curativi aggiorna immediatamente i PV numerici e la barra sulla scheda e sincronizza i dati con il server di gioco.
* **Scambi Peer-to-Peer Sicuri (Anti-Duplicazione)**:
  * Il trasferimento diretto di oggetti o monete tra giocatori svuota preventivamente lo slot nell'inventario del mittente prima dell'invio del pacchetto di rete, eliminando qualsiasi vulnerabilità di duplicazione di oggetti in condizioni di latenza.
* **Diario e Note con Markdown & Convalida Master**:
  * Il diario di campagna e le note personali supportano il rendering visivo nativo in Markdown (`**grassetto**`, `*corsivo*`, elenchi, titoli). Le modifiche richiedono la convalida del Master per garantire l'integrità della cronologia di gioco.

### Grimorio, Gestione Slot e Spell Upcasting
* Aggiungi incantesimi tramite il browser SRD integrato.
* **Upcasting Automatico**: Cliccando su **Lancia** su un incantesimo di 1° livello o superiore, si apre un dialog modale con gli slot disponibili dal livello base al 9°. Selezionando uno slot superiore, il server deduce lo slot appropriato e annuncia in chat sia il livello base sia il livello dell'upcast.
* Il **Riposo Lungo** ripristina tutti gli slot incantesimo al massimo.

### Esportazione Scheda Personaggio (PDF Ufficiale & JSON)
* **Pulsante `📥 Esporta Scheda...`**:
  * **PDF Ufficiale**: Richiede in input di selezionare il file modello PDF vuoto (es. `dnd_blankcharactersheet_it.pdf`) e compila direttamente la scheda a 3 pagine con tutte le statistiche, abilità con cerchietti di competenza, dadi vita, armi, monete, inventario, note e grimorio. Pronto per la stampa o l'archiviazione.
  * **JSON**: File strutturato per backup, migrazione o modifiche testuali.

### Scambi Peer-to-Peer tra Giocatori
* Trasferisci oggetti e monete d'oro direttamente a un compagno di gruppo dalla scheda inventario.

### Macro Hotbar Rapida
* 10 slot rapidi personalizzabili nella parte inferiore del pannello giocatore (**Click Destro** per configurare, **Click Sinistro** per eseguire).

### Diario Narrativo di Campagna & Note Personali
* Accessibile da `Libreria -> 📖 Diario Narrativo di Campagna...` o tramite il pulsante rapido `[ 📓 ]` nella toolbar verticale di sinistra.
* Sfoglia tutte le sessioni giocate della campagna con la prosa ufficiale del DM e gli eventi salienti.
* Tab `✏️ Memorie Personali`: appunti personali dell'eroe per ciascuna sessione con salvataggio persistente locale (`[ 💾 Salva Memorie ]`).
* Esportazione in pergamena HTML, Markdown o copia istantanea per Discord/WhatsApp.

### Famigli, Compagni Animali e Creature Evocate 5e RAW
Accessibile direttamente dal pulsante `🐾` sulla **Hero Summary Card** della VTT per tutti i giocatori:
* **Famigli (Find Familiar / Trova Famiglio - PHB p. 240 & Patto della Catena)**:
  * **Catalogo Forme**: Forme standard (*Gufo* con Picchiata/Flyby e Scurovisione 120 ft, *Pipistrello* con Vista Cieca 60 ft, *Gatto*, *Falco*, *Corvo*, *Serpente*, *Rospo*, *Ragno*) e forme speciali Warlock (*Diavoletto / Imp*, *Pseudodrago*).
  * **Regola 5e RAW sugli Attacchi**: I famigli standard **non possono compiere attacchi** (l'azione di attacco è bloccata a livello server); possono invece compiere l'azione Aiuto, Schivata, Scatto o erogare incantesimi. I famigli del Patto della Catena possono invece attaccare.
  * **Tasca Dimensionale (Pocket Dimension)**: Il padrone può congedare temporaneamente il famiglio in una tasca extradimensionale (diventa invisibile e scompare dalla mappa per i giocatori) e richiamarlo in qualsiasi momento riapparendo entro 9m (30 ft / 6 esagoni).
  * **Erogazione Incantesimi a Contatto (Touch Spell Delivery)**: Il padrone può selezionare un incantesimo a contatto (*Stretta Folgorante*, *Cura Ferite*, ecc.) dal menu del famiglio; se il famiglio si trova entro 30m (100 ft / 20 esagoni) dal padrone e il bersaglio è a contatto (1 esagono) dal famiglio, quest'ultimo spende la propria **Reazione** per erogare l'effetto direttamente al bersaglio.
  * **Sensi Condivisi (Shared Senses)**: Modalità attivabile per vedere e sentire attraverso i sensi del famiglio entro 30m (100 ft).
* **Compagni Animali del Ranger (Beast Master / Tasha's Primal Companion)**:
  * **Catalogo Bestie**: *Lupo* (Tattiche di Branco e sbilanciamento Prono con TS Forza CD 11), *Pantera* (Balzo/Pounce e attacco bonus), *Cinghiale* (Tenacia/Relentless a 0 PV), *Serpente Gigante* (Portata 3m / 10 ft e alto danno da veleno), *Mastino* (cavalcatura per Piccola taglia).
  * **Scaling Statistiche Automatico 5e RAW**:
    * **Classe Armatura (CA)**: CA base + Bonus di Competenza (PB) del Ranger.
    * **Punti Ferita Massimi**: $\max(\text{PV base}, 4 \times \text{Livello Ranger})$.
    * **Tiri per Colpire e Danni**: Aggiungono il PB del Ranger.
* **Creature Evocate (Conjuration & Necromancy)**:
  * *Scheletro*, *Zombi*, *Lupo Fatato*, *Spirito Fatato*.
  * **Legame con la Concentrazione**: Le evocazioni legate alla concentrazione svaniscono istantaneamente dalla mappa non appena l'incantatore perde la concentrazione o scende a 0 HP.
  * **Nessun Cadavere/Loot Residuo**: Alla morte a 0 HP, i famigli e le creature evocate svaniscono in un soffio di spirito o si dissolvono, senza creare forzieri o spoglie sulla mappa.

### Sistema di Viaggio, Hex-Crawl, Accampamento & Incontri per Bioma (5e RAW)
* **Andature di Marcia e Distanze 5e (PHB p. 182)**:
  * **Lenta**: $2\text{ miglia/ora}$ ($18\text{ miglia/giorno}$), $+5$ bonus alla Percezione Passiva; consente al gruppo o all'esploratore di avanzare **Furtivamente**.
  * **Normale**: $3\text{ miglia/ora}$ ($24\text{ miglia/giorno}$).
  * **Veloce**: $4\text{ miglia/ora}$ ($30\text{ miglia/giorno}$), $-5$ penalità alla Percezione Passiva; caccia e foraggiamento disabilitate; $-5$ alle prove di navigazione del Navigatore.
* **Biomi & Navigazione Hex-Crawl**:
  * 8 Biomi integrati: *Foresta*, *Pianura/Strade*, *Palude*, *Montagna*, *Deserto*, *Sottosuolo*, *Costiero*, *Tundra*.
  * Prove di Saggezza (Sopravvivenza) del Navigatore contro la CD del terreno (da CD 10 per le Pianure a CD 20 per Deserto e Sottosuolo) per evitare lo smarrimento del gruppo.
  * Caccia e Raccolta cibo (CD 15/20) con incremento razioni trovate in base alla Saggezza.
  * Marcia Forzata: superate le 8 ore di marcia giornaliera, ogni ora addizionale impone un Tiro Salvezza su Costituzione a tutti i membri del gruppo ($\text{CD} = 10 + \text{ore oltre le 8}$); il fallimento assegna 1 livello di Sfinimento.
* **Generatore Incontri per Bioma & Livello di Pericolo**:
  * 4 Gradi di Pericolo: *Basso / Civilizzato* (soglia incontro d20 $\ge 18$), *Medio / Terre Selvagge* ($\ge 15$), *Alto / Terre Ostili* ($\ge 12$), *Estremo / Letale* ($\ge 9$).
  * Eventi suddivisi in 4 categorie autentiche 5e:
    * **Combattimento**: Mostri ed imboscate con calcolo del numero, Grado di Sfida (CR), CD Furtività e distanza iniziale in esagoni. Il DM può schierare istantaneamente le creature sulla mappa tattica con 1 click (`on_monster_spawned`).
    * **Incontri Sociali**: Carovane di mercanti, eremiti, guide locali, pellegrini e pattuglie con dicerie e scambi.
    * **Scoperte & Punti d'Interesse**: Santuari antichi, sorgenti termali curative, rifugi protetti, casse e relitti abbandonati con bottino.
    * **Pericoli Ambientali**: Frane, sabbie mobili, miasmi velenosi, ponti crollati e tempeste con Tiri Salvezza 5e associati.
* **Accampamento & Turni di Guardia Notturna (Night Watch Shifts)**:
  * 8 ore di Riposo Lungo strutturate in 4 turni da 2 ore (*Prima Notte*, *Mezzanotte*, *Cuore della Notte*, *Alba*).
  * Rispetto rigoroso dei tempi 5e RAW: i dormienti possono fare al massimo 2 ore di guardia (1 turno); i personaggi con **Trance Elfica** meditano solo 4 ore e possono coprire fino a 4 ore di guardia (2 turni).
  * Calcolo in tempo reale della **Percezione Passiva Efficace** delle sentinelle al buio: penalità di svantaggio ($-5\text{ PP}$) in assenza di Scurovisione o falò.
  * Simulazione Notturna: in caso di incontro ostile, la sentinella attiva confronta la propria PP con la Furtività dei nemici. Se la sentinella nota il pericolo, lancia l'allarme e il gruppo si sveglia senza sorpresa; se l'insidia supera la sentinella (o in assenza di guardia), scatta l'**Imboscata Notturna** (il gruppo viene assalito nel sonno con condizioni *Incosciente* e *Prono*). Se la notte scorre tranquilla, il Riposo Lungo cura tutti i PV, ripristina gli slot e riduce lo sfinimento.

---

## 6. Motore delle Meccaniche e Automazioni D&D 5e

### Successi Critici (20 Naturale) e Fallimenti Critici (1 Naturale)
Il motore dei dadi (`roll_dice_detailed`) analizza tutti i tiri di `d20` (inclusi Vantaggio `2d20kh1` e Svantaggio `2d20kl1`):
* **Tiri per Colpire (Attacchi)**:
  * **20 Naturale (`🌟 CRITICO NATURALE 20!`)**: Colpisce automaticamente a prescindere dalla CA del bersaglio e raddoppia tutti i dadi di danno sommando una sola volta i modificatori fissi.
  * **1 Naturale (`💀 FALLIMENTO CRITICO!`)**: Manca automaticamente a prescindere dal bonus di attacco.
  * **Colpi Critici Automatici su Bersagli Incoscienti / Paralizzati (PHB p. 291-292)**: Qualsiasi tiro per colpire a segno entro 5 piedi (1 casella) contro un bersaglio con condizione *Incosciente* o *Paralizzato* diventa automaticamente un Colpo Critico con dadi di danno raddoppiati.
* **Tiri Salvezza, Prove di Abilità e Tiri `1d20` Generici**:
  * Evidenzia `🌟 20 NATURALE!` (oro) e `💀 1 NATURALE!` (cremisi) nel log di chat e invia una notifica toast `CRITICAL_ROLL_BROADCAST` a tutti i client connessi.

### Calcolo di Vantaggio e Svantaggio
Il motore di combattimento calcola dinamicamente vantaggio e svantaggio in base allo stato dei token, alle condizioni ambientali e al terreno:
* **L'attaccante ottiene Vantaggio se**:
  * L'attaccante è `Invisibile`.
  * Il bersaglio è `Trattenuto`, `Paralizzato`, `Incosciente`, `Accecato` o `Pietrificato`.
  * Il bersaglio è `Prono` E l'attacco è in mischia (distanza $\le 1$ esagono).
  * Il bersaglio è intrappolato in un terreno instabile o vincolante (**Rovi Spinosi** o **Fango Profondo**).
  * L'attaccante è immerso nel buio ma è in grado di vedere il bersaglio (tramite **Scurovisione** o perché il bersaglio porta una **fonte di luce attiva** come una Torcia/Lanterna), mentre il bersaglio non vede l'attaccante.
* **L'attaccante subisce Svantaggio se**:
  * L'attaccante è `Accecato`, `Avvelenato`, `Trattenuto` o `Prono`.
  * Il bersaglio è `Prono` E l'attacco è a distanza (distanza $> 1$ esagono).
  * Il bersaglio è `Invisibile`.
  * Il bersaglio ha effettuato l'azione `Schivata` (Dodge).
  * L'attaccante si trova su una superficie scivolosa o instabile (**Ghiaccio**, **Palude**, **Macerie**).
  * **Filtro Oscurità Totale**: L'attaccante non può vedere il bersaglio nel buio.
  * **Condizioni Atmosferiche e Meteo**:
    * **Tempesta** o **Nebbia Fitta**: Svantaggio su tutti gli attacchi a distanza con gittata $> 1$ esagono per scarsa visibilità e venti impetuosi.
    * **Pioggia Battente**: Svantaggio sugli attacchi a distanza con gittata lunga $\ge 4$ esagoni.
    * **Tormenta di Neve**: Svantaggio sugli attacchi a distanza con gittata lunga $\ge 3$ esagoni.
* **Oscurità Magica**: La normale Scurovisione non penetra le sfere di oscurità magica; chiunque si trovi all'interno o attacchi verso l'interno è considerato accecato (PHB p. 194-195).
* **Annullamento Reciproco**: Se sono presenti contemporaneamente fonti di vantaggio e di svantaggio (inclusa la reciproca cecità nel buio totale tra creature prive di scurovisione), queste si annullano producendo un tiro normale, con motivazione dettagliata registrata nel log di combattimento.

### Reazioni RAW e Incantesimo Scudo (*Shield*)
* **Gestione Reazioni (PHB p. 190)**: Monitoraggio centralizzato della spesa della reazione per ciascun combattente.
* **Incantesimo Scudo (*Shield*)**:
  * Evento scatenante (*trigger*): un attacco a segno o un lancio di *Dardo Incantato* contro un bersaglio con la magia memorizzata/preparata e slot $\ge 1$.
  * Il client del difensore riceve una richiesta asincrona di reazione con countdown.
  * In caso di conferma: consumo della reazione, deduzione slot di 1° livello e incremento retroattivo $+5$ CA. Se il nuovo valore di CA supera il tiro per colpire dell'attaccante, l'evento viene ricalcolato come mancato prima dell'assegnazione dei danni.

### Tratti Speciali: Evasione e Attacco Furtivo
* **Evasione (Ladro lv 7+ / Monaco lv 7+)**:
  * Su effetti ad area basati su TS Destrezza (es. *Palla di Fuoco*), il modulo `server/rules/combat.py` applica la riduzione automatica: TS superato = 0 danni; TS fallito = metà danno.
* **Attacco Furtivo (Ladro)**:
  * Riconoscimento automatico delle condizioni 5e (arma accurata o a distanza, vantaggio al tiro OPPURE alleato entro 1 esagono e assenza di svantaggio, 1 volta per round).
  * Applicazione automatica dei dadi bonus scalati per livello (da $1d6$ a $10d6$) nel calcolo del pacchetto di danno.

### Sistema di Copertura Dinamica
* Se un'altra creatura o un ostacolo si trova direttamente sul raggio esagonale tra attaccante e bersaglio, il bersaglio ottiene automaticamente **Mezza Copertura (+2 CA)**.

### Attacchi di Opportunità & Reazioni Fuori Turno
* Quando un token esce dalla portata di mischia (1 esagono) di un nemico adiacente senza aver usato l'azione **Disimpegno**, il server rileva l'apertura di un attacco di opportunità e avvisa il difensore.
* **Bypass del Blocco Turno (`is_reaction=True`)**: Le reazioni legittime (come Attacchi di Opportunità e incantesimo *Scudo*) scavalcano il blocco rigido del turno (`strict_turn_lock`), consentendo di reagire immediatamente durante lo svolgimento del movimento avversario.

### Prove di Concentrazione
* Quando una creatura con la condizione `Concentrazione` subisce danni, il server richiede automaticamente un Tiro Salvezza su Costituzione:
  $$\text{CD} = \max(10, \lfloor\text{Danni} / 2\rfloor)$$
* In caso di fallimento, `Concentrazione` viene rimossa automaticamente e annunciata in chat.

### Assorbimento Danni, Resistenze e Ira Barbarica
* **Punti Ferita Temporanei (Temp HP)**: Assorbono i danni prima che vengano ridotti i PV effettivi.
* **Tipi di Danno e Resistenze Bilingue**: Dimezzamento (resistenza), azzeramento (immunità) o raddoppio (vulnerabilità) calcolati automaticamente tramite mappatura bidirezionale italiano/inglese (`fuoco` $\leftrightarrow$ `fire`, `tagliente` $\leftrightarrow$ `slashing`, `radioso` $\leftrightarrow$ `radiant`, ecc.).
* **Ira Barbarica**: Applica resistenza ai danni contundenti, perforanti e taglienti quando l'Ira è attiva.

### Copertura Tattica 5e RAW (PHB p. 196)
Il motore di combattimento supporta sia la determinazione geometrica automatica sia l'override esplicito della copertura scelta da attaccante o DM:
* **Copertura Automatica**: Traccia la linea di vista (`hex_linedraw`) tra attaccante e difensore calcolando muri, porte chiuse o serrate (`get_effective_map_walls`), ostacoli di mezza copertura e creature interposte (escludendo dal calcolo i token morti e quelli posizionati sul layer GM). Le porte chiuse bloccano interamente la linea di vista per gli attacchi a distanza.
* **Mezza Copertura (`half`)**: $+2$ alla CA del bersaglio e $+2$ ai suoi Tiri Salvezza su Destrezza.
* **Tre Quarti di Copertura (`three_quarters`)**: $+5$ alla CA del bersaglio e $+5$ ai suoi Tiri Salvezza su Destrezza.
* **Copertura Totale (`total`)**: Il bersaglio non può essere preso di mira direttamente da attacchi o incantesimi; l'attacco viene completamente bloccato.

### Concentrazione Rigorosa e Spell Upcasting (PHB p. 201-204)
* **Concentrazione Unica**: Il Grimorio rileva se la magia da lanciare richiede concentrazione. Se il personaggio ha già lo status `"Concentrazione"`, la concentrazione precedente viene automaticamente interrotta e notificata in chat con broadcast a tutti i client, impedendo concentrazioni multiple illegali.
* **Tiri Salvezza su Concentrazione**: Subire danni mentre si è concentrati attiva automaticamente un Tiro Salvezza su Costituzione con $\text{CD} = \max(10, \lfloor\text{Danni}/2\rfloor)$. In caso di fallimento, la concentrazione cade e le AoE persistenti collegate vengono rimosse dalla mappa.
* **Spell Upcasting**: Il client consente di selezionare uno slot di livello $\ge$ a quello base della magia, deducendo la risorsa scelta e notificando il livello effettivo in chat.

### Azioni Leggendarie, Risveglio Mitico e Azioni di Tana (MM p. 11 / MOoT)
* **Azioni Leggendarie & Guardia Incapacitato**: Fino a 3 azioni spendibili per round solo al termine del turno di un'altra creatura, bloccate se il boss è incapacitato (`is_incapacitated_entity`). Il server invia promemoria al DM a fine turno altrui e ripristina le cariche all'inizio del turno del boss.
* **Azioni di Tana (Iniziativa 20) & Effetti Regionali**: Le creature con flag `has_lair_actions = True` innescano `trigger_lair_actions_if_crossed` all'Iniziativa 20 (perdendo i pareggi e tracciando `lair_last_action` contro ripetizioni consecutive) con gestione degli Effetti Regionali attivi (`active_regional_effects`).
* **Resistenza Leggendaria Interattiva & Boss Mitici**: Con `opt_legendary_res_prompt` attivo, i TS falliti emettono `PENDING_LEGENDARY_RES_PROMPT` / `RESOLVE_LEGENDARY_RESISTANCE_REQUEST` per consentire al DM `[Usa Resistenza Leggendaria]` o `[Accetta Fallimento]`. A 0 PF un boss `is_mythic` attiva `check_and_trigger_mythic_awakening` (Fase 2).
* **Incantesimi Mostri Innati/Slot & Tratti MM (`server/dm_monster_engine.py`)**: Parser e pulsanti UI per incantesimi Innati e a Slot, tratti *Sciame* (immunità condizioni e divisore danno a metà PF), *Movimento Incorporeo* (muri e `1d10` Forza a fine turno), immunità *Metamorfosi* per *Mutaforma*, *Trasferimento Danno*, *Esplosione Finale*, *Pietrificazione* in 2 fasi, *Scalare Ragno* e *Respirare Sott'Acqua*.

### Registro Missioni (Quest Log) e Documenti Condivisi (Handouts)
* **Quest Log Sincronizzato**: Gestito tramite pacchetti `QUEST_ACTION_REQUEST` (azioni: `add`, `complete`, `delete`) e broadcast `QUEST_LIST_UPDATE`. Lo stato delle missioni e le ricompense sono sempre sincronizzati tra tutti i client connessi.
* **Handout su Pergamena**: Il DM può trasmettere pergamene di testo e illustrazioni tramite `HANDOUT_SHARE_REQUEST` con broadcast globale `HANDOUT_SHARE_BROADCAST`, aprendo istantaneamente il visualizzatore pergamena su tutti i client.

### Riposo Breve Interattivo e Dadi Vita (PHB p. 186)
* **Spesa Dadi Vita Singoli (`ShortRestDialog`)**: Permette al giocatore di spendere un singolo dado alla volta ($1\text{dY} + \text{Mod COS}$, min 1 recuperato) visualizzando in tempo reale la barra della salute, oppure spendere tutti i dadi residui.
* **Riposo Lungo**: Ripristina tutti i PV, tutti gli Slot Incantesimo, riduce di 1 livello l'indebolimento e recupera fino a metà dei Dadi Vita totali ($\max(1, \lfloor\text{Totale}/2\rfloor)$ come da regole RAW 5e).

---

## 7. Comunicazione e Voice Chat

### Chat Ricca Stile Discord
* Vista messaggi formattata con timestamp, tag colore distinti per annunci DM, log di combattimento, tiri di danno, critici e messaggi dei giocatori.

### Sussurri Privati
* Usa `/w <NomePersonaggio> <Messaggio>` (o `/whisper`, `/sussurra`).
* I sussurri sono instradati esclusivamente tra mittente e destinatario con prefisso `[🔒 Sussurro]`.

### Voice Chat UDP Integrata
* Trasmissione audio a bassa latenza direttamente all'interno del VTT senza software esterni.
* Controlli di muto microfono (`[ 🎤 ]`) e disattivazione audio (`[ 🎧 ]`) integrati nella barra della chat.

---

## 8. Riferimento Comandi Chat e Scorciatoie

### Comandi Chat

| Comando | Descrizione | Esempio |
|---|---|---|
| `/roll <expr>` o `/r <expr>` | Tira dadi con aritmetica | `/roll 2d6+4`, `/r 1d20+7` |
| `/w <nome> <msg>` | Invia un sussurro privato | `/w Gildor Guarda dietro di te` |
| `/whisper <nome> <msg>` | Alias per sussurro privato | `/whisper DM Ho trovato la chiave` |
| `/sussurra <nome> <msg>` | Alias italiano per sussurro | `/sussurra Elidor Ho 3 slot rimasti` |
| `/manuale <termine>` | Ricerca rapida nei manuali PDF 5e indicizzati | `/manuale fireball`, `/manuale stealth` |
| `/rule <termine>` | Alias per ricerca manuali | `/rule grappling` |
| `/broll <expr> [motivo]` | Esegue un tiro segreto visibile solo al DM | `/broll 1d20+5 furtività` |
| `/gmroll <expr> [motivo]` | Alias per tiro segreto al DM | `/gmroll 1d20+3 percezione` |
| `/tsmorte`, `/deathsave`, `/ds` | Esegue un Tiro Salvezza contro la Morte | `/ds` |
| `/vision <nome> <raggio>` | Solo DM: imposta il raggio di scurovisione | `/vision Gildor 12` |
| `/darkness`, `/oscurita` | Solo DM: attiva o disattiva il filtro oscurità globale sulla mappa | `/darkness`, `/oscurita` |
| `/weather <cond>`, `/meteo <cond>` | Solo DM: imposta il meteo dinamico (`clear`, `rain`, `storm`, `snow`, `fog`, `darkness`) | `/weather storm`, `/meteo nebbia` |

### Controlli Canvas e Scorciatoie

| Azione | Controllo | Descrizione |
|---|---|---|
| **Scheda PG (Overlay/Dock)** | `C` | Mostra / Nascondi la Scheda Personaggio (Center Overlay / Riaggancia). |
| **Chiudi Scheda / Overlay** | `Esc` | Chiude la Scheda Personaggio o l'Overlay aperto. |
| **Schermo Intero** | `F11` | Attiva / Disattiva la modalità Schermo Intero (Fullscreen). |
| **Tavolozza Comandi** | `Ctrl + K` | Apre la ricerca universale per regole, mostri, incantesimi, token e tiri. |
| **Pan Mappa** | Click Destro + Trascina o Click Centrale + Trascina | Navigazione fluida dell'inquadratura. |
| **Zoom Mappa** | Rotellina Mouse Su / Giù | Zoom avanti/indietro centrato sul cursore. |
| **Muovi Token** | Click Sinistro + Trascina su Token | Muove il token attivo lungo percorsi esagonali validi. |
| **Ping Mappa** | Click Centrale su Esagono (o `[ 📍 ]`) | Invia un indicatore ping animato a tutti i giocatori. |
| **Misura Distanza** | Clicca `[ 📏 ]` poi Trascina | Distanza multi-scala in esagoni, `ft`/`m` o `mi`/`km` + tempo di viaggio. |
| **Seleziona / Centra** | Clicca `[ 👆 ]` poi Clicca Token | Centra la visuale / seleziona il token. |
| **Posiziona AoE** | Clicca `[ 💥 ]` poi Clicca Esagono Origine | Mostra l'anteprima e posiziona il template dell'incantesimo. |
| **Terreni Difficili** | Clicca `[ 🪨 ]` sulla toolbar sinistra | Apre il popup pennello per dipingere Fango, Ghiaccio, Rovi, Macerie, Palude. |
| **Toggle Oscurità** | Clicca `[ 🌑 ]` sulla toolbar sinistra | Attiva/disattiva con 1-click l'oscurità totale della mappa con regole di visione 5e. |

---

## 9. Internazionalizzazione Bilingue (IT / EN) e Unità di Misura (ft / m)

D&D OmniCompanion offre localizzazione bilingue live e doppio sistema di misurazione:
* **Lingua (`🌐 Lingua / Language`)**: Passa a runtime tra **Italiano 🇮🇹** e **English 🇬🇧** senza riavviare server o client.
* **Unità di Misura (`📏 Unità di Misura` / `📏 Distance Units`)**: Passa a runtime tra **Imperiale (`Piedi / Miglia - ft / mi`)** e **Metrico (`Metri / Chilometri - m / km`)**. Converte automaticamente velocità dei personaggi, barre movimento, scale mappa e letture del righello ($5\text{ ft} = 1.5\text{ m}$).

---

## 10. Motore di Dadi 3D Poliedrici Nativo su Canvas

D&D OmniCompanion include un renderer tridimensionale vettoriale poliedrico nativo ([`components/dice_3d_canvas.py`](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/components/dice_3d_canvas.py)) disegnato direttamente sopra il canvas della mappa tattica, **senza dipendenze esterne** (zero GPU/OpenGL richieste, pura matematica standard Python e Tkinter):

* **Geometria Poliedrica RAW 5e**:
  * **d4**: Tetraedro regolare (4 vertici, 4 facce triangolari).
  * **d6**: Cubo regolare (8 vertici, 6 facce quadrate, facce opposte che sommano a 7).
  * **d8**: Ottaedro regolare (6 vertici, 8 facce triangolari, facce opposte che sommano a 9).
  * **d10**: Trapezoedro pentagonale (12 vertici, 10 facce aquilone numerate 0-9).
  * **d12**: Dodecaedro regolare (20 vertici, 12 facce pentagonali, facce opposte che sommano a 13).
  * **d20**: Icosaedro regolare (12 vertici, 20 facce triangolari, facce opposte che sommano a 21).
  * **d100 (Zocchihedron sferico autentico)**: Modello a 92 vertici e 100 facce planari numerate 1-100 con coppie opposte a somma 101, esattamente come il vero d100 di Lou Zocchi. Un unico dado singolo che rotola ed esibisce direttamente il risultato.
* **Rendering Sovrapposto Trasparente Senza Oscurare la Mappa**:
  * I dadi vengono disegnati direttamente sopra il canvas della mappa tattica ([`HexMapCanvas`](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/components/ui_components.py#L15)) tramite tag `dice_3d`: non viene creato alcun canvas opaco né rettangolo di sfondo oscurante. Miniature, griglia, nebbia di guerra e dungeon restano visibili al 100% sotto il lancio.
  * Ombra di contatto a terra semitrasparente tramite stipple (`stipple="gray50"`).
  * Intercettazione eventi trasparente: i click sui dadi o sul banner fermano o chiudono il roll, mentre i click sul resto della mappa continuano a controllare liberamente token, righello e navigazione.
* **Illuminazione e Shading Dark Fantasy**:
  * Shading Lambertiano con calcolo dinamico del vettore normale di ogni faccia rispetto a una sorgente di luce direzionale virtuale in alto a sinistra.
  * Riflessi speculari metallici, beveled edge dorati (`#D4AF37`) e Z-sorting (*Painter's algorithm*) per prevenire artefatti grafici durante le rotazioni complesse.
  * Ombra proiettata variabile sul tavolo: si espande e si attenua quando il dado rimbalza in alto ($Z > 0$) e si restringe a contatto con la superficie ($Z = 0$).
* **Fisica Balistica ed Assestamento Matematico**:
  * Simulazione cinematica con gravità ($980\text{ px/s}^2$), coefficiente di rimbalzo elastico e decelerazione angolare con attrito.
  * **Slerp di Orientamento**: Al termine del rotolamento balistico, il dado converge via interpolazione sferica (quaternioni) esattamente sull'orientamento in cui la faccia corrispondente al risultato del tiro punta verso la telecamera (+Z) con la numerazione orientata verticalmente.
* **Effetti Visivi e Audio Speciali**:
  * **20 Naturale (Successo Critico)**: Aspetto oro luminoso (`#D97706`), scritte dorate, alone pulsante e bagliore trionfale.
  * **1 Naturale (Fallimento Critico)**: Aspetto ossidiana/sangue cupo (`#7F1D1D`), alone vermiglio cupo.
  * **Vantaggio e Svantaggio**: Entrambi i d20 rotolano simultaneamente a schermo; all'arresto, il dado scartato si attenua in grigio ferro opaco con etichetta `(scartato)`.
  * **SFX Audio Nativo**: Generazione autonoma in memoria e riproduzione non bloccante di file audio WAV con tre micro-impatti acustici di rotolamento dadi.
* **Controlli Utente**:
  * Pulsante rapido `🎲` nella barra laterale sinistra del client e del server per attivare/disattivare i dadi 3D al volo.
  * Banner HUD fluttuante in basso con riepilogo del tiro, chiusura rapida tramite pulsante `[ ✕ ]` o chiusura automatica dopo 4.5s. Click durante il lancio per saltare immediatamente all'arresto.

---

## 11. Targeting Tattico, Fiancheggiamento (DMG p. 251) e Manovre RAW 5e

D&D OmniCompanion include un'infrastruttura completa di puntamento, calcolo geometrico delle linee di tiro e manovre corpo a corpo RAW 5e:

* **Targeting Tattico con Reticolo e Raycasting della Copertura**:
  * Puntamento rapido con `Shift + Click Sinistro`, click su miniature nemiche o menu contestuale `🎯 Bersaglia Token`.
  * Rendering canvas nativo con reticolo a 4 mirini, anello pulsante e linea tratteggiata codificata per colore con raycasting dinamico degli ostacoli e delle coperture (`HexMapCanvas._draw_targeting_system`).
  * Calcolo automatico della mezza copertura (+2 CA), tre quarti (+5 CA) o blocco totale LoS lungo il tragitto esagonale o squadrato.
  * HUD Bersaglio nei Controlli PG con pulsante di sgancio `[ ✕ ]` e pre-selezione istantanea nell'azione di attacco.
* **Fiancheggiamento Opzionale (DMG p. 251)**:
  * Controllato dall'impostazione DM `enable_flanking` (`automation_settings`), configurabile nel pannello automazioni del DM.
  * Verifica geometrica del vettore opposto ($2 \cdot q_{\text{bersaglio}} - q_{\text{attaccante}}, 2 \cdot r_{\text{bersaglio}} - r_{\text{attaccante}}$) tra due alleati coscienti in mischia ($dist \le 1$ casella). Conferisce Vantaggio automatico all'attacco corpo a corpo.
* **Manovre di Lotta & Spinta RAW 5e (PHB p. 195)**:
  * Messaggi di protocollo `SHOVE_REQUEST` (`make_shove_request`) e `GRAPPLE_REQUEST` (`make_grapple_request`).
  * Pulsanti dedicati nei Controlli Giocatore `[ 🤼 Lotta ]` e `[ 💨 Spingi ]`, comandi chat `/lotta`, `/grapple`, `/spingi`, `/shove` e opzioni nel menu contestuale del DM.
  * Risoluzione contese di Forza (Atletica) vs Forza (Atletica) o Destrezza (Acrobazia), applicazione condizioni *Prono* o *Afferrato*, arretramento con controllo collisione contro i muri della mappa e gestione automatica di Ira barbarica, Indebolimento e Incapacitazione.
* **Spazio Tattico 3D & Risoluzione Cadute RAW (PHB p. 183 & p. 191)**:
  * Attributo `elevation` (in piedi) per tutti i token con sincronizzazione di rete (`SET_ELEVATION_REQUEST`, `make_set_elevation_request`).
  * Distanza 3D euclidea su griglia (`grid_distance_3d`, `distance_3d_feet`) per portata armi, incantesimi e attacchi in mischia.
  * Funzione `resolve_falling`: $1\text{d6}$ contundente per ogni 10 ft (max 20d6), atterraggio *Prono*, mitigazione automatica per *Caduta Lenta del Monaco* (5 x livello) e *Caduta Morbida*.
  * Caduta automatica su perdita di volo per creature prive di volo stazionario quando ridotte a 0 HP o rese Prono/Incoscienti.
* **Concentration Tethers & Interruzione a Catena**:
  * Rendering canvas vettoriale non bloccante (`_draw_concentration_tethers`): fasci eterei violacei e smeraldo con rune magiche collegati tra caster in Concentrazione e bersagli/AoE attivi.
  * Pulizia a cascata in `drop_concentration`: rimozione istantanea degli effetti collegati, dissoluzione AoE persistenti e precipitazione al suolo di creature sorrette in volo dall'incantesimo.
* **Integrazione Meccaniche Avanzate RAW 5e & Distribuzione Automatica XP**:
  * **Punizione Divina (*Divine Smite*)**: integrazione nel protocollo `make_attack_request` (`smite_slot`), calcolo dinamico in `server/rules/combat.py` (`+2d8` base + `1d8`/slot, +`1d8` vs Undead/Fiend, raddoppiato sui colpi critici).
  * **Forma Selvatica (*Wild Shape*)**: tracking pool `beast_hp_current`/`max` in `Character` e schema JSON; in `apply_damage` i colpi intaccano per primi i PV della bestia, con spillover automatico dell'eccesso sui PV del Druido e annullamento della forma senza svenimento ingiustificato.
  * **Fonte di Magia & Metamagia**: gestione pool `sorcery_points_current`/`max` con tassi di cambio RAW (slot $\leftrightarrow$ SP) e dialogo `open_font_of_magic_dialog()`.
  * **Recupero Arcano (*Arcane Recovery*)**: integrazione in `vitals_panel.py` e `ShortRestDialog` con calcolo slot recuperabili fino a $\lceil \text{Livello}/2 \rceil$ (max 5° livello).
  * **Tuttofare (*Jack of All Trades*) & Talento Affidabile (*Reliable Talent*)**: integrazione in `dice.roll_dice(..., reliable_talent=True)` (floor del d20 a 10 per prove competenti) e `has_jack_of_all_trades()` ($+\lfloor\text{PB}/2\rfloor$).
  * **Colpo Stordente (*Stunning Strike*) & Dadi di Superiorità**: parametro `use_stunning_strike` in attacco con TS COS vs Ki DC ($8 + \text{PB} + \text{SAG}$) e tracciamento pool `superiority_dice_current`/`max`.
  * **Ricarica Mostri (*Recharge X-6*), Danni Periodici & Rigenerazione**: roll automatico `1d6` all'inizio del turno in `GameState.next_turn()` per ripristinare le abilità dei mostri, tick danni persistenti e rigenerazione tipo Troll/Vampiro inibita da fuoco o acido.
  * **Distribuzione Automatica XP Selezionabile (`auto_distribute_xp`)**: opzione configurabile nel pannello automazioni del DM (`dm_automation_panel.py`) e in `GameState.automation_settings`. Al termine del combattimento (`end_combat`), calcola il bottino XP dai Gradi di Sfida (CR) dei mostri sconfitti, divide la ricompensa tra i membri coscienti/vivi del party, aggiorna le schede e invia avviso in chat se viene raggiunta la soglia per il nuovo livello (PHB p. 15, `XP_LEVEL_THRESHOLDS`).
  * **Copertura Completa Manuali 5e PHB/DMG/MM & XGtE/TCE (`common/dnd5e_tables.py`, `common/feats_and_classes.py`, `server/rules/class_abilities.py`, `server/rules/downtime.py`, `server/dm_monster_engine.py`, `server/dm_optional_tools.py`, `server/dm_generators.py`)**:
    * **Privilegi PHB Classi, Sottoclassi, Capstone, Talenti & Equipaggiamento**: *Attacco Irruento*, *Percezione del Pericolo*, *Ira Implacabile*, *Ira Persistente*, *Campione Primordiale*, *Totem dell'Orso*, *Ispirazione Bardica*, *Canto di Riposo*, *Scacciare/Distruggere Non Morti*, *Intervento Divino*, *Furia Distruttiva*, *Colpo Guidato*, *Indomito*, *Sopravvissuto*, *Manovre Maestro di Battaglia*, *Uccisore di Colossi*, *Azione Scaltra & Nascondersi*, *Schivata Prodigiosa* (`UNCANNY_DODGE`), *Mente Sfuggente*, *Ki* (`Raffica/Difesa Paziente/Passo del Vento`), *Anima di Diamante*, *Imposizione delle Mani*, *Aura di Coraggio/Protezione*, *Punizione Divina Migliorata*, *Egida Arcana*, *Plasmare Incantesimi*, separazione Pact Magic Warlock su Riposo Breve, *Benedizione dell'Oscuro*, *Arcanum Mistico* (6°-9° liv.), *Suppliche Occulte*, Talenti completi (*Sentinella*, *Maestro d'Armi Astate*, *Incantatore da Guerra*, *Maestro delle Armature Pesanti*, *Robusto*, *Allerta*, *Fortunato*, *Duellante Difensivo*, *Attaccante Selvaggio*, *Adepto Elementale*, *Esperto di Balestre*, *Cecchino Magico*, *Guaritore*, *Condottiero Ispiratore*), penalità armatura senza competenza, Sintonia su Riposo Breve (`<= 3` / scaling Artificiere, prerequisiti, anti-duplicati), accumulo munizioni magiche e Downtime & Stile di Vita.
    * **Sottoclassi, Razze, Metamagia & Talenti PHB/XGtE/TCE (`common/subclass_and_race_rules.py`, `common/spell_effects_engine.py`)**: Enforcement server per Metamagia (8 opzioni), tabella d100 Magia Selvaggia, incantesimi/AoE a runtime, filtro multiclasse non cumulativo, Origini Personalizzate TCE, tratti razziali (*Tortle* CA 17, *Corporatura Possente* 2x, *Agilità Halfling*, *Coraggioso/Astuzia Gnomesca/Retaggio Fatato/Resistenza Magica*), poteri di sottoclasse (*Berserker*, *Zelota*, *Gloom Stalker*, *Spadaccino*, *Assassino*, *Divinazione/Evocazione/Illusione/Necromanzia/Magia Bellica*, *Hexblade*, *Mano Aperta/Ombra*, *Lampo di Genio*) e Talenti (*Osservatore* +5 PP, *Precisione Elfica* 3d20, *Frantumatore/Perforatore/Laceratore*, *Mobile*, *Duellante Difensivo*, Sinergie Strumenti XGtE).
    * **Regole Combattimento/Movimento/Magia & Tratti Mostri MM (`dm_monster_engine.py`)**: Attraversamento spazi occupati (terreno difficile alleati, blocco ostili con eccezioni Taglia/Halfling/Incorporeo/Oltrepassare-Capovolta, Spremere e Salto), Sorpresa (Round 1), Colpi Non Letali, Trascinamento afferrati, *Dardo Incantato* vs *Scudo*, Multi-raggio, Regola Azione Bonus, Silenzio/Verbali, Combattimento Subacqueo & Soffocamento, Cavalcatura sincronizzata, Azioni di Tana & Effetti Regionali, guardia Incapacitato, conferma DM Resistenza Leggendaria, Risveglio Mitico, Incantesimi Mostri, **Parser & Esecutore Multiattacco 1-Click**, **Tenacia dei Non Morti**, **Risucchio di Vita & Forza**, **Ruggine/Corrosione Metallo**, **Cono Antimagia & 3 Raggi Oculari Beholder**, **Sguardo Pietrificante** inizio turno e tutti i tratti MM.
    * **Regole Opzionali Selezionabili DMG/XGtE/TCE (`dm_automation_panel.py`, 30 opzioni) & Sistemi DMG (`server/dm_dmg_systems.py`)**: `opt_cleaving`, `opt_massive_damage` (*System Shock*), `opt_lingering_injuries`, `opt_madness` (Breve/Lunga/Indefinita), `opt_rest_variant` (`standard`/`epic_heroism`/`gritty_realism`), `opt_dmg_maneuvers` (*Disarm/Overrun/Tumble/Shove Aside*), `opt_spell_points`, `opt_hunger_thirst_weather`, `opt_facing`, `opt_init_variant` (`standard`/`side`/`speed_factor`), `opt_morale`, `opt_hero_points`, `opt_honor_sanity`, `opt_fear_horror`, `opt_marking`, `opt_climb_bigger`, `opt_hitting_cover`, `opt_healing_surges`, `opt_slow_natural_healing`, `opt_falling_xge_tce`, `opt_armor_sleep_xge`, `opt_legendary_res_prompt`, `opt_wild_magic_surge`, `opt_tasha_custom_origin`, `opt_mob_attacks`, `opt_scroll_mishap`, `opt_potion_miscibility`, `opt_social_loyalty`, `opt_naval_vehicles`, `opt_xgte_downtime_complications`, oltre al Tab 5 Calcolatori DMG (CR p. 274, Mob Attacks p. 250, Pozioni/Pergamene p. 140, Sociale/Lealtà p. 93/245, Veicoli Navali p. 119, Sopravvivenza/Pericoli Terre Selvagge), Downtime XGtE completo e generatori procedurali.

---

## 12. Suite di Test e Quality Assurance

Il progetto include una suite consolidata nella cartella `tests/` con **772 test automatizzati** distribuiti su **83 moduli `unittest`** che passano al 100% con 0 errori (inclusi `tests/test_ui_smoke.py`, `tests/test_e2e_gui.py` con wrapper `unittest`, `tests/test_phase6_release_readiness.py`, le 5 suite Phase 7 `tests/test_phase7_*.py` e tutte le 4 suite GUI/E2E reali Phase 8 `tests/test_phase8_canvas_hud_interactions.py`, `tests/test_phase8_player_hud_combat_gui.py`, `tests/test_phase8_sheet_shop_quest_gui.py` e `tests/test_phase8_dm_studio_editor_gui.py` tramite `python -X utf8 scripts/autonomous_dev_loop.py --verify`), affiancati da 2 simulazioni multiplayer (`tests/simulate_game_session.py`, `tests/simulate_4player_campaign.py`), coprendo unit test headless, flussi GUI reali multi-risoluzione (`1024x720`–`1920x1080`), test di integrazione gameplay, UX, Workflows A-D, Scenari realistici A-E, migrazione release `v0.5.0->v0.6.0` e socket TCP reali Phase 3, 3.5, 4, 4.5, 5, 5B, 5C, 6, 7 e 8 (`tests/test_gameplay_integration_e2e.py`, `tests/test_phase5b_scenarios_e2e.py`, `tests/test_phase5c_vtt_e2e.py`, `tests/test_phase6_release_readiness.py`, `tests/test_phase7_*.py`, `tests/test_phase8_*.py`), copertura completa regole 2014 PHB/DMG/MM & XGtE/TCE e 30 opzioni selezionabili dal DM (`test_block1_wiring.py` .. `test_block6_monster_manual.py`, `test_phb_dmg_mm_complete.py`, `test_full_5e_phb_dmg_mm.py`), meccaniche avanzate 5e RAW (Smite, Wild Shape, Fonte di Magia, Recupero Arcano, Reliable Talent, Tuttofare, Critici Brutali, Colpo Stordente, Dadi Superiorità, Scaling Trucchetti, Ricarica Mostri, Auto XP), modificatori automatici da equipaggiamento, simulazione fisica dei dadi 3D, combattimento tattico, spazio 3D ed elevazione, flusso di login rapido, compagni/famigli, viaggi e accampamento, smoke test della GUI e architettura mono-finestra (`1211`/`1211` chiavi i18n simmetriche IT/EN):

```powershell
# 0. Esegui il gate CI/autonomo isolato completo (dir protette + 196 py_compile + 0 pyflakes + 83 moduli unittest / 772 test)
python -X utf8 scripts/autonomous_dev_loop.py --verify

# 1. Esegui l'intera suite di unit test direttamente (772 casi unittest su 83 moduli con 0 fallimenti)
$env:DND_MOCK_AUDIO="1"; python -m unittest discover tests

# 1a. Esegui la suite Phase 3..5 Integrità Gameplay, UX, Workflows A-D e E2E Loopback TCP Multiplayer (21 test)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_gameplay_integration_e2e.py

# 1a2. Esegui le suite Phase 5B Scenari Realistici A-E e Phase 5C VTT (18 test)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phase5b_scenarios_e2e.py tests/test_phase5c_vtt_e2e.py

# 1b. Esegui le suite complete PHB / DMG (Selezionabile DM) / XGtE / TCE / MM
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phb_dmg_mm_complete.py tests/test_full_5e_phb_dmg_mm.py

# 2. Esegui la suite specifica per meccaniche avanzate RAW 5e e distribuzione automatica XP
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_raw_5e_advanced_features.py

# 2. Esegui la suite per meccaniche avanzate 5e RAW (Multiclasse, Aura Paladino, Spiriti Guardiani, Preparare, Attacco Poderoso, Reazioni, Portento, Cariche)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_missing_5e_features.py

# 3. Esegui la suite per il calcolo automatico dei modificatori degli oggetti magici
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_item_modifiers.py

# 4. Esegui la suite per spoglie mostri, recupero 50% munizioni e multi-selezione
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_table_and_loot_automation.py

# 2. Esegui la suite specifica per Quota 3D, Cadute RAW 5e e Concentration Tethers
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_elevation_and_concentration.py

# 3. Esegui la suite specifica per il combattimento tattico, fiancheggiamento e manovre RAW
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_tactical_combat.py

# 4. Esegui la suite specifica per il motore di dadi 3D poliedrici
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_3d_dice.py

# 5. Esegui il test del flusso di connessione rapido e storico server
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_join_game.py
```

# 2. Esegui la suite regole autentiche RAW 5e (Porte, Scasso, Spille Stanza, Reazioni, Scudo, Evasione, Furtivo, Blind Rolls)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_authentic_5e.py

# 3. Esegui i test dell'architettura Mono-Finestra (In-place frames, canvas overlay, docking/detaching, hotkeys C/Esc)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_mono_finestra.py

# 4. Esegui i moduli GUI smoke / E2E direttamente (inclusi in unittest discovery e --verify)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests.test_ui_smoke tests.test_e2e_gui

# 5. Esegui la simulazione multiplayer end-to-end completa (53 fasi)
$env:DND_MOCK_AUDIO="1"; python tests/simulate_game_session.py

# 6. Esegui i test del sistema campagne
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_campaign_system.py

# 7. Esegui la simulazione live campagna 4 giocatori + DM (11 fasi: join, trappole, combattimento a turni, AdO, morte/spoglie, scambi P2P, level-up, riposo breve)
$env:DND_MOCK_AUDIO="1"; python tests/simulate_4player_campaign.py
```

Tutte le suite di test passano con **0 errori**, garantendo l'affidabilità end-to-end su socket di rete, meccaniche di combattimento e rendering grafico.

### 12.1 Test Automatici Desktop della GUI (`tests/gui/`)

Per verificare la GUI desktop reale (mouse, tastiera e screenshot) sull'applicazione non modificata in directory temporanee isolate (senza alterare `client_data/`, `campaigns/` o `manuals/`), installa `requirements-gui-test.txt` ed esegui il runner dedicato:

```powershell
# Installa le dipendenze per i test GUI desktop (PyAutoGUI, Pillow, NumPy)
python -m pip install -r requirements-gui-test.txt

# Esegui tutti i 6 scenari GUI E2E + esplorazione automatica con report Markdown/JSON
python -X utf8 -m tests.gui.runner --all --explore --steps 12

# Verifica rapida unit + PoC live (< 12s)
python -X utf8 -m unittest tests.test_gui_automation_framework -v
```

Consulta [GUI_TESTING.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/docs/GUI_TESTING.md) per dettagli su architettura, copertura scenari e percorso dei report (`tests/gui/reports/results/latest_report.md`).

