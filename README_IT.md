# D&D OmniCompanion 🐉🎲

> 🌐 **Language / Lingua**: 🇬🇧 **[English (README.md)](README.md)** | 🇮🇹 **[Italiano (README_IT.md)](README_IT.md)**

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Ruleset: D&D 5e](https://img.shields.io/badge/ruleset-D%26D%205e-red.svg)](https://dnd.wizards.com/)
[![UI: ttkbootstrap](https://img.shields.io/badge/ui-ttkbootstrap-orange.svg)](https://ttkbootstrap.readthedocs.io/)
[![Multiplayer: TCP/UDP](https://img.shields.io/badge/networking-TCP%20%2B%20UDP-green.svg)]()
[![Tests: Passing](https://img.shields.io/badge/tests-772%2F772%20superati-brightgreen.svg)]()
[![Localization: IT / EN](https://img.shields.io/badge/i18n-Italiano%20%7C%20English-blueviolet.svg)]()
[![Units: Imperial / Metric](https://img.shields.io/badge/units-ft%2Fmi%20%7C%20m%2Fkm-informational.svg)]()
[![Version](https://img.shields.io/badge/release-v0.6.0--alpha-gold.svg)](https://github.com/Gaian-pixel/DndOmniCompanion/releases)

**D&D OmniCompanion** è un Virtual Tabletop (VTT) Client-Server all-in-one e un motore di gestione campagne per **Dungeons & Dragons 5a Edizione**, sviluppato in Python. Progettato sia per sessioni al tavolo in presenza sia per il gioco online da remoto, unisce l'automazione completa delle regole D&D 5e, una mappa esagonale interattiva ad alte prestazioni, chat vocale UDP in tempo reale e una suite completa di strumenti per il Dungeon Master.

---

## 📚 Documentazione e Guide

| Documento | 🇮🇹 Versione Italiana | 🇬🇧 English Version |
|---|---|---|
| **README Principale** | [README_IT.md](README_IT.md) | [README.md](README.md) |
| **Guida all'Utilizzo (Manuale Utente)** | [docs/GUIDA_ALL_UTILIZZO.md](docs/GUIDA_ALL_UTILIZZO.md) | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| **Guida Operativa & Architettura di Sistema** | [docs/GUIDA_OPERATIVA.md](docs/GUIDA_OPERATIVA.md) | [docs/OPERATIONAL_GUIDE.md](docs/OPERATIONAL_GUIDE.md) |
| **Regole Homebrew / Campagna** | [manuals/Regole_Personalizzate_Campagna.md](manuals/Regole_Personalizzate_Campagna.md) | [manuals/Custom_Campaign_Rules.md](manuals/Custom_Campaign_Rules.md) |

---

## 🌟 Caratteristiche Principali

### 🎲 Motore di Dadi 3D Poliedrici Nativo (Zero Dipendenze Esterne)
* **Geometria Poliedrica RAW 5e Completa**: Modelli 3D vettoriali per **d4**, **d6**, **d8**, **d10**, **d12**, **d20** e l'autentico **Zocchihedron d100 sferico** (92 vertici, 100 facce planari numerate 1–100 con coppie opposte a somma 101, un unico dado singolo a schermo).
* **Telecamera Prospettica da Tavolo**: Punto di vista assonometrico con convergenza prospettica e rotazioni fluide via slerp di quaternioni.
* **Rendering Sovrapposto Senza Mascherare la Mappa**: I dadi rotolano direttamente sul canvas della mappa tattica tramite rendering tag-based (`tags="dice_3d"`). Griglia, miniature dei personaggi, nebbia di guerra e dungeon restano visibili al 100% sotto i dadi!
* **Ombra di Contatto Morbida & Shading Dark Fantasy**: Ombra di contatto semitrasparente (`stipple="gray50"`), shading Lambertiano direzionale con riflessi speculari metallici e bordi smussati dorati.
* **Card HUD Galleggiante**: Banner compatto posizionato in basso sullo schermo con dettagli del tiro, dadi scartati per Vantaggio/Svantaggio e pulsante di chiusura immediata `[ ✕ ]` (o chiusura automatica dopo 4.5s).
* **Zero Dipendenze Esterne**: Pura libreria standard Python (`math`, `random`, `wave`, `struct`, `tkinter`). Nessun bisogno di OpenGL o Pygame.

### 🚀 Flusso Diretto "Unisciti a Partita" & Storico Server
* **Scelta Immediata del Server**: Cliccando su `[ ⚔️ Unisciti a Partita ]` nel launcher, si apre subito la finestra di connessione senza dover navigare nella barra superiore.
* **Cronologia IP & Preset Locale**: Memorizza automaticamente i server recenti in `client_data/settings.json`, con pulsante rapido `[ 🖥️ Locale (127.0.0.1) ]` e supporto a porte custom (`host:port`).
* **Selezione Eroe & Connessione Automatica**: Seleziona il personaggio ed entra subito in sessione già connesso e registrato.
* **Pulsante Rapido di Riconnessione**: Se la connessione cade, un pulsante `[ 🔗 Connetti ]` compare direttamente nel pannello comandi.

### 🖥️ Esperienza e Architettura Mono-Finestra (Single-Window & Center Overlay)
* **Launcher Unificato In-Place**: Tutte le sezioni del launcher (*Gestione Personaggi*, *Wizard Creazione Guidata PG* ed *Editor Campagna*) vengono renderizzate direttamente in-place all'interno della stessa finestra principale, provviste di una comoda barra superiore `[ ← Torna al Menu Principale ]`, azzerando la moltiplicazione di finestre secondarie.
* **Scheda PG come Center Overlay nel VTT**: Nel client di gioco, la Scheda del Personaggio si apre direttamente come un raffinato overlay fluttuante al centro della mappa (`Center Overlay`), attivabile con un click su `📋 Scheda PG` o premendo il tasto rapido **`C`**.
* **Chiusura Rapida con `Esc`**: L'overlay si chiude all'istante premendo **`Esc`** o cliccando la `✖` in alto a destra, tornando subito al controllo totale della mappa tattica.
* **Aggancio / Sgancio Flessibile (Docking / Detaching)**:
  * Pulsante **`[ ◱ Stacca Finestra ]`**: Converte all'istante l'overlay in una finestra Tkinter fluttuante e indipendente, ideale per setup multi-monitor o per chi preferisce visualizzare scheda e canvas affiancati.
  * Pulsante **`[ ◰ Riaggancia alla Mappa ]`**: Riaggancia immediatamente la scheda staccata all'interno del VTT principale come overlay centrale senza perdere modifiche né stato.

### 🗺️ Virtual Tabletop (VTT) Multi-Griglia & Multi-Scala
* **Supporto Multi-Griglia (Esagonale, Quadrata, Senza Griglia)**:
  * **Griglia Esagonale (`hex`)**: La classica griglia tattica esagonale per avventure e dungeon.
  * **Griglia a Scacchiera / Quadrata (`square`)**: Standard D&D 5e con **distanza di Chebyshev** (le diagonali contano come un passo da 5 ft / 1.5 m).
  * **Senza Griglia (`none` / `gridless`)**: Mappe libere senza reticolo con distanze euclidee reali in pixel.
  * **Selettore Griglia Live (`📐 Griglia: ...`)**: Il DM può cambiare la griglia al volo con 1 click.
* **Navigazione Fluida e HUD Moderni**: Canvas infinito con zoom centrato sul cursore, panning con tasto destro/centrale, **HUD Glassmorphism** in basso a sinistra per zoom/centratura rapida e **Initiative Ribbon HUD** in alto al centro durante i combattimenti.
* **Sistema Multi-Scala (DMG p. 14) & Righello Intelligente (`[ 📏 ]`)**:
  * Supporta 4 scale mappa selezionabili in tempo reale dal DM (`📏 Scala`): **Combattimento** ($5\text{ ft} / 1.5\text{ m}$), **Esplorazione** ($1\text{ mi} / 1.5\text{ km}$, $\sim 20\text{ min/hex}$), **Mondo** ($6\text{ mi} / 9\text{ km}$, $2\text{ h/hex}$), e **Scala Personalizzata**.
  * Il **Righello (`[ 📏 ]`)** calcola automaticamente la distanza nella scala e nella griglia della mappa attiva, mostrando tempi di viaggio stimati per marce e viaggi.
* **Doppio Sistema di Unità di Misura (`📏 Unità di Misura`)**: Passaggio istantaneo a runtime tra **Sistema Imperiale (`ft / mi`)** e **Sistema Metrico (`m / km`)**, con conversione automatica di velocità del PG, distanze di movimento, righello e gittate.
* **Taglie Creature (Dimensioni Token)**: Scalatura visiva sul canvas per le 6 categorie 5e (da *Minuscola* $0.5\times$ a *Mastodontica* $3.5\times$) con menu rapido click destro.
* **Livello Nascosto DM (GM Layer)**: Schiera mostri in imboscata o elementi segreti visibili solo al DM (semitrasparenti con anello viola e badge `[GM]`). Isolamento a livello di rete TCP (`GAME_STATE`, `PLAYER_JOINED`, `PLAYER_MOVE`) che impedisce qualunque fuga di dati verso i client dei giocatori.
* **Nebbia di Guerra Dinamica (FoW) & Pennello Manuale**: Esplorazione con Line of Sight (LoS) automatica dei token, visione condivisa del party, scurovisione (`/vision`) e **Pennello Manuale FoW** (raggio 0–3) per rivelare o nascondere stanze con precisione.
* **Terreni Difficili & Pericolosi (D&D 5e)**: Gestione completa di 5 tipologie di terreno (Fango, Ghiaccio, Rovi, Macerie, Palude) con raddoppio del costo di movimento per cella calcolato lungo la traiettoria (`hex_linedraw`), penalità aumentata se Prono (+1), pericoli istantanei (TS Des CD 10 sul Ghiaccio o Prono, 1d4 danni perforanti sui Rovi), pennello DM rapido `[ 🪨 ]`, menu tasto destro ed Editor Mappe con salvataggio JSON.
* **Filtri Atmosferici, Meteo & Oscurità Dinamica**:
  * 6 condizioni ambientali animate: **Sereno**, **Pioggia**, **Tempesta** (fulmini e vento), **Neve** (fiocchi e brina), **Nebbia** (banchi di nebbia volumetrici) e **Oscurità** (buio profondo e vignettatura).
  * Ciclo orario (Giorno, Tramonto, Alba, Notte) con badge HUD reattivo.
  * Luce dinamica di torce e lanterne (`light_radius > 0`) che rischiara l'oscurità squarciando le tenebre con un bagliore dorato.
  * Toggle rapido del DM `[ 🌑 ]` per attivare o disattivare il filtro Oscurità con 1 click o tramite comandi chat (`/darkness`, `/meteo Oscurità`).
* **Lavagna Tattica Condivisa (`[ ✏️ ]` / `[ 🧹 ]`)**: Disegno a mano libera in tempo reale sincronizzato tra DM e giocatori, con pulsante di cancellazione rapida.
* **Sorgenti di Luce Dinamiche & Illuminazione Portatile (PHB p. 183)**:
  * **Pulsante Rapido HUD `[ 🕯️ ]`**: Presente nella Hero Summary Card per accendere o spegnere all'istante la fonte di luce.
  * **Preset Ufficiali D&D 5e**: Menu contestuale (click destro) con **Torcia** ($20\text{ ft}$ intensa / $20\text{ ft}$ fioca, raggio 8 esagoni, bagliore ambra), **Lanterna a Cappuccio** ($30\text{ ft} / 30\text{ ft}$, raggio 12 esagoni), **Lanterna Schermata** (fascio ristretto $5\text{ ft}$, raggio 1 esagono) e **Incantesimo Luce** ($20\text{ ft} / 20\text{ ft}$, raggio 8 esagoni con aura ciano).
  * **Sincronizzazione FoW**: L'accensione della luce estende istantaneamente il raggio di scoperta della Nebbia di Guerra calcolato su $\max(\text{vision\_radius}, \text{light\_radius})$.
* **Template Incantesimi ad Area (`[ 💥 ]`)**: Sfere, Coni ($60^\circ / 90^\circ$), Linee e Sfere di Oscurità Magica con anteprima geometrica sulla griglia.
* **Ping Animato sulla Mappa**: Click centrale (o strumento `[ 📍 ]`) per inviare un indicatore visivo animato a tutti i giocatori.
* **Badge Visivi delle Condizioni sui Token**: Rendering visuale sul canvas esagonale di icone badge bilingui ad alto contrasto per tutti gli status 5e (`💀` Morto, `💤` Incosciente, `🧎` Prono, `🧠` Concentrazione, `🛡️` Schivata, `🤝` Aiuto, `🟢` Avvelenato, `🙈` Accecato, `⚡` Paralizzato, `🕸️` Trattenuto, `⛓️` Afferrato, `👻` Invisibile, `😱` Spaventato, `💫` Stordito, `🩹` Stabilizzato, `🔇` Sordo, `💖` Incantato, `🗿` Pietrificato, `🔥` Ira).

### ⚔️ Motore di Combattimento D&D 5e & Economia del Turno
* **Economia del Turno Contestuale (Esplorazione vs Combattimento)**:
  * **Fuori dal Combattimento (`🧭 Modalità Esplorazione - Movimento Libero`)**: I giocatori si muovono, attaccano e lanciano incantesimi liberamente senza consumare o bloccare i badge di turno; la barra movimento indica la velocità per singolo spostamento.
  * **In Combattimento (`Economia Turno`)**: Tracciamento rigoroso e sincronizzato con il server di **⚡ Azione**, **✨ Azione Bonus**, **🛡️ Reazione** e **👟 Movimento**, con reset automatico all'inizio del proprio turno e a inizio/fine scontro.
* **Successi Critici (`🌟 20 Naturale`) e Fallimenti Critici (`💀 1 Naturale`)**:
  * **Tiri per Colpire**: `20 Naturale` colpisce sempre e raddoppia automaticamente tutti i dadi di danno; `1 Naturale` manca automaticamente.
  * **Tiri Salvezza, Prove di Abilità/Caratteristica e Tiri `1d20`**: Evidenziazione dorata/cremisi in chat e notifiche Toast broadcast (`CRITICAL_ROLL_BROADCAST`) a tutto il tavolo.
* **Copertura Tattica D&D 5e RAW (PHB p. 196)**:
  * **Selettore Rapido nei Dialoghi di Attacco e TS**: Possibilità di selezionare la copertura del bersaglio tra:
    * `Copertura Automatica`: Calcolo geometrico tramite algoritmo Bresenham esagonale (`hex_linedraw`) per ostacoli, muri, porte chiuse o serrate (`get_effective_map_walls`) e creature frapposte (escludendo cadaveri e token sul layer GM).
    * `Nessuna Copertura`: CA normale.
    * `Mezza Copertura`: $+2$ alla CA del bersaglio e $+2$ ai suoi Tiri Salvezza su Destrezza.
    * `Tre Quarti di Copertura`: $+5$ alla CA del bersaglio e $+5$ ai suoi Tiri Salvezza su Destrezza.
    * `Copertura Totale`: Il bersaglio non può essere bersagliato direttamente; attacco bloccato automaticamente.
* **Modificatori Ambientali di Combattimento (Meteo & Terreni Difficili)**:
  * **Meteo (DMG p. 109-110)**: Tempesta violenta e Nebbia fitta impongono Svantaggio agli attacchi a distanza (> 1 esagono); pioggia battente e bufere di neve impongono Svantaggio a lunga gittata.
  * **Terreni Difficili**: Attaccare da superfici instabili (Ghiaccio, Macerie, Palude, Fango) impone Svantaggio; attaccare nemici intralciati nei Rovi o bloccati nel Fango conferisce **Vantaggio**.
  * **Regole Oscurità e Scurovisione (PHB p. 194-195)**: Attaccare dalle tenebre con Scurovisione (o contro un bersaglio che impugna una torcia) conferisce **Vantaggio** (*Attaccante Celato*); attaccare un bersaglio che non si vede impone **Svantaggio**; nell'oscurità totale reciproca vantaggio e svantaggio si annullano. Nota: i Dragonidi non possiedono scurovisione innata secondo il RAW 5e.
* **Attacchi di Opportunità & Reazioni Fuori Turno Automatizzati**: Rileva quando un combattente esce dalla portata di mischia ostile senza aver usato *Disimpegno*, consentendo alle reazioni legittime di scavalcare il blocco turni con `is_reaction=True`.
* **Colpi Critici Automatici su Bersagli Incoscienti / Paralizzati (PHB p. 291-292)**: Qualsiasi attacco a segno entro 5 piedi (1 casella) contro un bersaglio con condizione *Incosciente* o *Paralizzato* diventa automaticamente un Colpo Critico con raddoppio dei dadi di danno.
* **Tracciatore Durata Effetti & Tiri Salvezza Save-Ends (5e RAW)**:
  * **Libreria Presets & Effetti Custom**: Presets ufficiali 5e (*Benedizione*, *Anatema*, *Ira*, *Scudo*, *Velocità*, *Blocca Persone*, *Cecità*, *Risata di Tasha*, *Lentezza*, *Paura*, *Avvelenato*, *Invisibilità*...) ed effetti personalizzati configurabili con durata in round e CD di salvataggio.
  * **Risoluzione Automatica Save-Ends a Fine Turno**: Prompt interattivo per giocatori connessi con modificatore TS della scheda, oppure tiro calcolato dal server per mostri/PNG. Con successo al tiro, l'effetto e la condizione associata decadono immediatamente con annuncio in chat.
  * **Scadenza a Round e Inizio Turno**: Decremento automatico e rimozione degli effetti scaduti con avviso in chat.
  * **Interruzione Concentrazione Globale**: Se l'incantatore perde la concentrazione, tutti gli effetti mantenuti collegati su qualsiasi bersaglio della mappa (*Benedizione*, *Blocca Persone*, *Velocità*...) cadono istantaneamente.
  * **Indicatori Visivi**: Mini-badge pill con round residui o CD (*✨8r*, *🧊CD14*, *🛡️1r*) visualizzati in tempo reale sulle card dell'Initiative Ribbon superiore e sui token del canvas.
* **Resistenze e Vulnerabilità ai Danni Bilingue**: Mappatura bidirezionale automatica tra tipi di danno in italiano e inglese (`fuoco` $\leftrightarrow$ `fire`, `radioso` $\leftrightarrow$ `radiant`, `tagliente` $\leftrightarrow$ `slashing`, ecc.) applicando fedelmente il dimezzamento o il raddoppio dei danni.
* **Concentrazione Rigorosa & Upcasting (PHB p. 201-204)**:
  * Lanciando un nuovo incantesimo a concentrazione dal Grimorio, la concentrazione precedente viene interrotta automaticamente e notificata in chat al gruppo.
  * Subire danni mentre si è concentrati innesca automaticamente un Tiro Salvezza su Costituzione ($\text{CD} = \max(10, \lfloor\text{Danni}/2\rfloor)$); se fallisce, l'incantesimo cade e le AoE collegate vengono rimosse.
  * **Upcasting**: Possibilità di lanciare magie con slot di livello superiore scalando la potenza dell'effetto.
* **Tiri Salvezza contro la Morte Persistenti, Danni a 0 PV e Morte Istantanea (PHB p. 197)**:
  * Gestione completa a 0 PV: subire danni a 0 PV assegna 1 fallimento (o 2 fallimenti in caso di colpo critico subito).
  * L'accumulo di 3 fallimenti assegna lo stato permanente di *Morto* (`💀`) e genera un cadavere interattivo sul terreno di scontro con bottino perquisibile.
  * Ricevere cure a 0 PV ripristina la salute, azzera immediatamente i successi/fallimenti dei tiri contro la morte e rimuove gli stati *Incosciente* e *Stabilizzato*.
  * Morte Istantanea automatica se il danno residuo in eccesso è $\ge \text{PV Massimi}$.
* **Meccaniche Boss RAW (MM p. 11)**:
  * **Azioni Leggendarie**: Fino a 3 azioni a round spendibili al termine del turno di un'altra creatura, promemoria automatici al DM, e ripristino delle cariche all'inizio del turno del boss.
  * **Azioni di Tana (Iniziativa 20)**: Notifica e attivazione automatica all'Iniziativa 20 per i boss con tana attiva.
  * **Resistenze Leggendarie**: Fino a 3/giorno per trasformare un fallimento al TS in successo.
* **Aure Tattiche Dinamiche (*Aura di Protezione* del Paladino & *Spiriti Guardiani*)**:
  * **Aura di Protezione del Paladino (PHB p. 85)**: I Paladini coscienti di livello 6+ conferiscono automaticamente $+\text{Mod CAR}$ ($\ge +1$) a tutti i Tiri Salvezza a sé stessi e agli alleati entro 10 ft / 2 esagoni (estesa a 30 ft / 6 esagoni al livello 18).
  * **Spiriti Guardiani (*Spirit Guardians*, PHB p. 278)**: Le creature ostili che iniziano il proprio turno entro 15 ft (3 esagoni) dall'incantatore in concentrazione subiscono automaticamente un Tiro Salvezza su Saggezza per `3d8` danni radiosi (metà se superato).
* **Azione Preparare (*Ready Action* - PHB p. 193)**:
  * Pulsante dedicato **`[ ⏱️ Prepara ]`** / **`[ ⚡ Innesca ]`** nella barra Economia Turno del VTT per dichiarare l'innesco (*trigger*) e l'azione preparata (Attacco, Movimento o Incantesimo).
  * Preparare un incantesimo attiva automaticamente la **Concentrazione**; innescare l'azione preparata fuori turno consuma la **`🛡️ Reazione`** del personaggio.
* **Reazioni Difensive Avanzate (*Scudo*, *Assorbire Elementi*, *Controincantesimo*, *Deviare Proiettili*)**:
  * Prompt interattivi di reazione per **Scudo** (`+5 CA` con ricalcolo retroattivo da colpito a mancato), **Assorbire Elementi** (dimezza il danno elementale subito e conferisce `+1d6` danni elementali al prossimo attacco in mischia), **Controincantesimo** (interrompe il lancio nemico entro 60 ft) e **Deviare Proiettili** del Monaco (riduce il danno da armi a distanza di `1d10 + Mod DES + Livello Monaco`).
* **Attacco Poderoso Marziale (`-5/+10`) & Combattere con Due Armi (PHB p. 195)**:
  * **Toggle Attacco Poderoso (`[ ⚡ Attacco Poderoso -5/+10 ]`)**: Applica `-5` al tiro per colpire e `+10` ai danni per i talenti *Maestro d'Armi Possenti (GWM)* e *Tiratore Scelto (Sharpshooter)*.
  * **Attacco Mano Secondaria (`[ 🗡️ 2ª Mano ]`)**: Pulsante dedicato per l'attacco con l'arma secondaria (Azione Bonus) che omette il modificatore positivo di caratteristica dai danni, salvo possesso dello stile *Combattere con Due Armi*.
* **Sopravvivenza a 0 PV & Manipolazione Dadi (RAW 5e)**:
  * **Tenacia Implacabile (Mezzorco) & Interdizione alla Morte (*Death Ward*)**: Impedisce automaticamente di scendere a `0 PV` (lasciando il personaggio a `1 PV`) se il colpo non uccide sul colpo, consumando il privilegio/incantesimo.
  * **Fortuna dell'Halfling (*Fortunato*)**: Ritira automaticamente gli `1` naturali sui dadi `d20` di attacchi, prove e tiri salvezza (`reroll_ones_d20=True`).
  * **Combattere con Armi Possenti (*Great Weapon Fighting*)**: Ritira automaticamente gli `1` e i `2` sui dadi di danno delle armi da mischia a due mani o versatili (`gwf_reroll=True`).
  * **Portento del Mago Divinatore & Talento Fortunato (*Lucky*)**: Generazione automatica al Riposo Lungo di `2d20` (`3d20` al livello 14) dadi Portento e `3` Punti Fortuna, spendibili con 1 click dall'intestazione della Scheda PG.
* **Punizione Divina del Paladino (*Divine Smite* - PHB p. 85)**:
  * Menu a tendina dedicato nell'interfaccia armi per selezionare lo slot incantesimo (1°–5° livello) prima di sferrare l'attacco.
  * All'impatto con arma da mischia, consuma lo slot selezionato aggiungendo `+2d8` danni radiosi per uno slot di 1° livello, più `+1d8` per ogni livello di slot superiore (massimo `5d8`).
  * Bonus addizionale di `+1d8` danni radiosi contro **Non Morti** (*Undead*) e **Immondi** (*Fiend*) (massimo `6d8`).
  * In caso di Colpo Critico, tutti i dadi di Punizione Divina vengono raddoppiati (`4d8`–`12d8`).
* **Colpo Stordente del Monaco (PHB p. 79) & Dadi di Superiorità del Battle Master (PHB p. 73)**:
  * **Colpo Stordente**: Checkbox rapido nella barra armi per spendere 1 Punto Ki su un colpo a segno con arma da mischia; il bersaglio deve superare un TS su Costituzione contro la CD Ki del Monaco ($8 + \text{PB} + \text{Mod SAG}$) o subire la condizione *Stordito* fino alla fine del turno successivo del monaco.
  * **Dadi di Superiorità & Manovre**: Tracciamento nativo del pool di dadi (`d8`, `d10`, `d12`), pulsante rapido di spesa con notifica in chat e recupero completo sia al Riposo Breve sia al Riposo Lungo.
* **Critico Migliorato (Campione 19-20 / 18-20) & Dadi Critico Brutale (PHB p. 49, 72, 73)**:
  * **Critico Migliorato del Guerriero Campione**: Riconoscimento automatico del colpo critico su un risultato di 19–20 al 3° livello e 18–20 al 15° livello.
  * **Critico Brutale del Barbaro & Attacchi Selvaggi del Mezzorco**: Aggiunta automatica di 1, 2 o 3 dadi di danno dell'arma addizionali quando si mette a segno un colpo critico con un'arma da mischia.
* **Tracciamento Attacco Extra nell'Economia del Turno (PHB p. 72, 79, 85, 91)**:
  * Riconoscimento automatico del numero di attacchi concessi per Azione in base alla classe e al livello (fino a 4 attacchi per il Guerriero di 20° livello).
  * L'azione di attacco scala il contatore di attacchi residui per il turno attivo prima di consumare l'Azione complessiva.
* **Ricarica Abilità Mostri (Monster Recharge X-6, MM p. 11), Danni Continui & Rigenerazione**:
  * **Ricarica Automatica a Inizio Turno**: Tiro automatico di `1d6` all'inizio del turno del mostro per ricaricare soffi e abilità speciali con soglia (es. *Recharge 5-6* o *Recharge 6*), con annuncio pubblico nella chat di combattimento.
  * **Danni Continui & Rigenerazione Mostri**: Applicazione automatica a inizio turno dei tick di danno periodico e gestione della rigenerazione (Troll 10 PF, Vampiro 20 PF) con sospensione intelligente se la creatura ha subito danni da fuoco o acido.

### 🧙‍♂️ Creazione Personaggio, Scheda PG & Progressione
* **Wizard Stile Baldur's Gate con Compendi Comparativi Master-Detail**:
  * **Compendio Comparativo Razze Master-Detail (9 Razze Canoniche 5e)**: Accessibile con il pulsante `[ 📊 Tabella Comparativa ]` nel Passo 1 del Wizard:
    * **Ricerca e Filtri Rapidi**: Ricerca istantanea su qualsiasi campo e filtri a pulsante (`[Tutte (9)]`, `[🛡️ Resistenze]`, `[👁️ Scurovisione]`, `[🏃 Taglia Piccola]`, `[⚔️ Mischia / Forza]`, `[✨ Magiche / Carisma]`).
    * **Layout Split-View Master-Detail**: Tabella comparativa a sinistra (6 colonne: Razza con icona, Bonus, Tratti Chiave, Resistenze & Difese, Taglia/Vel., Classi Consigliate) e Scheda Anteprima reattiva a destra.
    * **Dati Meccanici & Lore RAW 5e**: Censimento completo delle difese passive (Resistenza Infernale al Fuoco, Resilienza Nanica vs Veleno, Retaggio Fatato con Immunità al Sonno Magico, Astuzia Gnomesca vs Magia, Tenacia Implacabile a 1 PF, Fortunato), Sinergie e Classi ideali, longevità, tutti i tratti con spiegazione delle meccaniche e sottorazze con selezione rapida a doppio click.
  * **Compendio Comparativo Classi (12 Classi Canoniche 5e)**: Accessibile nel Passo 2 con filtri per categoria (`[Tutte]`, `[Marziali]`, `[Incantatori]`, `[Ibridi]`, `[Esperti]`), Dadi Vita (d6–d12), Caratteristiche Primarie, Tiri Salvezza, Ruolo nel party, consigli Quick Build, anteprima equipaggiamento iniziale e sottoclassi.
  * **Level-Up Assistito & Multiclasse (PHB Cap. 6)**: Recupero automatico di privilegi di classe, dadi vita e progressioni slot incantesimo dal Compendio SRD 5e, inclusi Artefice (slot dal 1° livello) e Terzi Incantatori (Cavaliere Mistico / Mistificatore Arcano dal 3° livello). Supporto **Multiclasse** completo con selettore classe al Level-Up, validazione automatica dei prerequisiti di caratteristica (minimo 13 nelle statistiche primarie della classe attuale e di quella scelta) e calcolo automatico della **Tabella Slot Incantatore Multiclasse** combinata con la *Magia del Patto* del Warlock. Include cap rigido a 20 per i punteggi di caratteristica ASI, controllo anti-duplicazione e sincronizzazione persistente dei privilegi in `features_list`.
* **Modificatori Automatici degli Oggetti Magici & Cariche (`common/item_modifiers.py` & DMG p. 141)**:
  * **Calcolo Automatico da Equipaggiamento e Sintonia**: Rileva e applica in tempo reale i bonus degli oggetti magici equipaggiati e sintonizzati alla CA (armature e scudi magici `+1/+2/+3`, *Bracciali della Difesa*, *Mantello/Anello della Protezione*, *Veste dell'Arcimago*, *Bastone del Potere*), i punteggi di caratteristica fissati (*Amuleto della Salute* COS 19, *Fascia dell'Intelletto* INT 19, *Guanti del Potere Orchesco* FOR 19, *Cintura della Forza dei Giganti* FOR 21–29), CD e bonus attacco incantesimi (*Verga del Custode del Patto*, *Bacchetta del Mago da Guerra*), Tiri Salvezza e velocità (*Stivali della Velocità*, *Stivali del Passo e del Balzo*).
  * **Cariche degli Oggetti Magici & Ricarica all'Alba**: Tracciamento delle cariche (`charges_current` / `charges_max`) nell'inventario con spesa a 1 click (`⚡ Usa 1 Carica`), controllo automatico **`1d20` DMG p. 141** all'esaurimento dell'ultima carica (con rottura all'`1` naturale) e ricarica automatica tramite formula dadi (es. `1d6+4`) al Riposo Lungo.
* **Scaling Automatico Formule in Upcast & Lancio Rituale (PHB p. 201-202)**:
  * **Scaling Dadi in Upcast**: Lanciare un incantesimo di danno o cura con uno slot superiore scala automaticamente la formula dei dadi (`+1dX` per ogni livello di slot sopra il base).
  * **Lancio come Rituale (`🕯️ Lancia come Rituale`)**: Gli incantesimi dotati del tag Rituale possono essere lanciati aggiungendo `+10 minuti` **senza consumare alcuno slot incantesimo**.
* **Avatar Personaggio & Generazione Automatica Token sulla Mappa**:
  * Possibilità per i giocatori (e per il DM con PNG e mostri) di caricare un'immagine per il proprio personaggio.
  * L'immagine caricata diventa automaticamente il **Token visivo renderizzato sulla mappa tattica**, con ritaglio circolare ad alta definizione, bordo colorato coordinato e scalatura dinamica in base alla Taglia della creatura (da *Minuscola* a *Mastodontica*).
* **Regole di Approvazione Master Anti-Cheat & Integrità Scheda (Online & Offline)**:
  * **Blocco Aggiunta/Rimozione Autonoma da SRD**: I giocatori non possono inserire o rimuovere arbitrariamente oggetti dall'inventario o incantesimi dal grimorio tramite l'SRD compendium senza l'approvazione del Dungeon Master.
  * Tale regola vige rigorosamente **sia durante le sessioni connesse, sia in modalità offline**, garantendo la totale integrità delle schede e prevenendo alterazioni non autorizzate.
  * **Diario e Note con Markdown & Approvazione DM**: Rendering visivo integrato per il testo formattato in Markdown (`**grassetto**`, `*corsivo*`, elenchi puntati, intestazioni) e richiesta di convalida del Master per il salvataggio delle cronache di campagna.
  * **Visualizzazione Riorganizzata di Tratti & Privilegi**: Chiara separazione tra tratti razziali biologici, privilegi di classe attivi e risorse spendibili.
* **Inventario, Monete, Contenitori e Consumabili Spendibili**:
  * **Sincronizzazione Valute & Peso Corretto**: Calcolo dinamico e veritiero del peso reale dell'inventario comprensivo del peso delle monete ($50\text{ monete} = 1\text{ lb}$) con sincronizzazione automatica bidirezionale tra gli oggetti fisici e la tabella superiore delle valute (`MR`, `MA`, `ME`, `MO`, `MP`).
  * **Gestione Contenitori Comoda**: Assegnazione immediata degli oggetti a `🎒 Zaino`, `⚔️ Equipaggiato`, `🔮 Borsa Conservante`, `✨ Zaino Pratico`, o `🐴 Cavalcatura`, con peso proprio vs peso trasportato.
  * **Materiali di Consumo Spendibili**: Pulsanti rapidi `[-1]` / `[+1]` sulla riga di munizioni (frecce, quadrelli), razioni, torce e pozioni per spendere risorse al volo durante l'avventura, con sincronizzazione istantanea di PV e server all'uso di pozioni o rimedi curativi.
* **Spesa Dadi Vita nel Riposo Breve (RAW PHB p. 186)**:
  * Dialogo modale interattivo `ShortRestDialog` con anteprima PV attuali/massimi, barra salute progressiva e dadi vita rimasti.
  * Pulsante per **spendere 1 singolo Dado Vita** alla volta ($1\text{dY} + \text{Mod COS}$, min 1 recuperato), aggiornando istantaneamente la scheda e la chat.
  * Pulsante per spendere tutti i dadi vita disponibili o concludere il riposo.
  * Al Riposo Lungo vengono ripristinati tutti i PV e recuperati fino a metà dei Dadi Vita massimi ($\max(1, \lfloor\text{Totale}/2\rfloor)$).
* **Sistema Risorse di Classe Speciali (RAW 5e)**:
  * Tracciamento dinamico e ricarica automatica al Riposo Breve/Lungo di Punti Ki, Cariche di Ira barbarica, Ispirazione Bardica, Usi di Forma Selvatica, Canale di Divinità, Azione Impetuosa e Secondo Fiato.
  * **Forma Selvatica del Druido (*Wild Shape* - PHB p. 66)**: Dialogo dedicato con selezione forma bestiale (Lupo, Orso, Cinghiale, Falco o bestie custom). Assegna un pool di Punti Ferita temporanei separato (`beast_hp`), CA, velocità e statistiche fisiche della bestia. I danni vengono assorbiti prioritariamente dalla forma animale; al raggiungimento di 0 PV, la forma decade e i danni eccedenti si trasferiscono automaticamente ai PV reali del Druido, prevenendo lo svenimento a meno che i danni residui non azzerino anche la salute base del druido.
  * **Fonte di Magia & Metamagia dello Stregone (PHB p. 101)**: Finestra di dialogo interattiva `✨ Fonte di Magia` per la conversione bidirezionale tra slot incantesimo e Punti Stregoneria (SP) secondo i costi RAW (1°=2, 2°=3, 3°=5, 4°=6, 5°=7 SP), oltre alla spesa punti per le opzioni di Metamagia con ripristino al Riposo Lungo.
  * **Recupero Arcano (*Arcane Recovery* - PHB p. 115)**: Pulsante dedicato nel dialogo di Riposo Breve per Maghi e Druidi del Circolo della Terra, consentendo di recuperare slot incantesimo spesi fino a un livello combinato pari a $\lceil \text{Livello}/2 \rceil$ (massimo slot di 5° livello) una volta al giorno, resettandosi al Riposo Lungo.
  * **Tuttofare del Bardo (*Jack of All Trades* - PHB p. 54)**: Aggiunta automatica di metà del Bonus di Competenza arrotondato per difetto ($+\lfloor\text{PB}/2\rfloor$) a tutte le prove di abilità e caratteristica prive di competenza e al tiro di Iniziativa per Bardi di 2° livello o superiore.
  * **Talento Affidabile del Ladro (*Reliable Talent* - PHB p. 96)**: Per Ladri di livello 11+, qualsiasi tiro di d20 pari a 9 o inferiore su prove di abilità in cui il personaggio è competente viene automaticamente convertito in un 10 prima dell'applicazione dei modificatori.
  * **Scaling Danni dei Trucchetti per Livello (PHB p. 201)**: Moltiplicazione automatica dei dadi di danno dei cantrip d'attacco in base al livello complessivo del personaggio (1 dado ai liv 1–4, 2 dadi ai liv 5–10, 3 dadi ai liv 11–16, 4 dadi ai liv 17+).
  * **Validazione Limite Incantesimi Preparati (PHB p. 201)**: Calcolo ed esposizione nel Grimorio del tetto massimo di magie preparabili ($\text{Livello} + \text{Modificatore Caratteristica}$) per Chierico, Druido, Mago, Paladino e Artefice, differenziati dalle classi a incantesimi conosciuti.
* **Hero Summary Card & Scheda Interattiva**:
  * Card riassuntiva sempre visibile nella sidebar con barra PV reattiva, CA, Velocità effettiva (in `ft` o `m`), Iniziativa, toggle luce `[ 🕯️ ]`, gestione compagni `[ 🐾 ]` e pulsante rapido `[ 🎒 ]` per sfilare lo zaino a terra.
  * Scheda completa divisa in tab: **Combattimento**, **Statistiche & Abilità** (con Competenza e Maestria $2\times\text{PB}$), **Armi & Attacchi**, **Inventario & Ingombro** ($\text{FOR} \times 15\text{ lbs}$), **Grimorio & Slot Incantesimo (1–9)** con dialog di **Upcasting**, **Privilegi & Diario**.
* **Famigli, Compagni Animali e Creature Evocate (5e RAW)**:
  * **Gestione a 1-Click dal HUD `[ 🐾 ]`**: Dialogo dedicato per evocare e gestire famigli, compagni ranger ed evocazioni magiche direttamente dalla Hero Summary Card.
  * **Famigli (Find Familiar & Patto della Catena)**: Catalogo forme (Gufo con Picchiata/Flyby e Scurovisione 120 ft, Pipistrello con Vista Cieca 60 ft, Gatto, Falco, Corvo, Serpente, Rospo, Ragno, Imp e Pseudodrago). Enforcing 5e RAW: i famigli standard non possono attaccare; gestione della tasca dimensionale magica (congedo/richiamo entro 30 ft), sensi condivisi entro 100 ft ed erogazione incantesimi a contatto (*Touch Spells*) con spesa automatica della Reazione del famiglio.
  * **Compagni Animali del Ranger (Beast Master / Tasha's Primal Companion)**: Statistiche con scaling automatico: CA base $+ \text{PB}$ del Ranger, PV massimi $\max(\text{PV base}, 4 \times \text{Livello Ranger})$, bonus per colpire e danni incrementati del PB.
  * **Creature Evocate**: Scheletri, Zombi, Lupi Fatati e Spiriti Fatati legati alla Concentrazione (svaniscono all'istante non appena cade la concentrazione dell'incantatore, senza generare cadaveri o bottino).
* **Gestione Zaini, Contenitori ed Ingombro Variante 5e (RAW PHB p. 143, 176, 190)**:
  * **Collocazione per Ogni Oggetto**: Assegnazione a `🎒 Zaino`, `⚔️ Equipaggiato / Addosso`, `🔮 Borsa Conservante` (capienza 500 lbs, peso interno escluso dal PG), `✨ Zaino Pratico di Heward` (capienza 120 lbs, peso proprio 5 lbs), o `🐴 Sacca da Sella / Cavalcatura`.
  * **Tattica "Sfila lo Zaino a Terra" (*Drop Backpack*)**: Azione rapida a 1-click (`[ 🎒 Sfila Zaino a Terra ]` $\leftrightarrow$ `[ 🎒 Raccogli Zaino ]`) come Interazione con Oggetto Gratuita; esclude istantaneamente il peso degli oggetti nello zaino dal carico corporeo del personaggio, annunciando l'azione in chat e ripristinando la velocità piena in combattimento.
  * **Regola Variante di Ingombro (Variant: Encumbrance)**: Riconoscimento scaglioni di peso basati su FOR ($\text{FOR} \times 5$, $\text{FOR} \times 10$, $\text{FOR} \times 15$), peso reale monete (50 monete = 1 lb) e penalità dinamiche: *Normale*, *Ingombrato* (-10 ft / -3 m vel.), *Gravemente Ingombrato* (-20 ft / -6 m vel. e Svantaggio a tiri per colpire, prove e TS FOR/DES/COS) e *Sovraccarico* (movimento 0).
* **Esportazione Scheda Personaggio (PDF Ufficiale D&D 5e e JSON Dati)**: Finestra modale per scegliere tra **PDF Ufficiale** (richiede in input il modello PDF vuoto D&D 5e e compila automaticamente la scheda a 3 pagine pronta per la stampa o la condivisione) e **JSON** (backup grezzo per import/export tra campagne).
* **Scambi Peer-to-Peer e Macro Hotbar**: Scambio sicuro di oggetti e monete con svuotamento preventivo dello slot anti-duplicazione e barra rapida a 10 slot con supporto completo a formule `/roll` e `/r`.

### 📜 Suite Operativa per il Dungeon Master
* **Calcolatore Difficoltà Incontri Live (DMG p. 82)**: Valutazione in tempo reale (**Banale**, **Facile**, **Medio**, **Difficile**, **Mortale**) con moltiplicatori XP per numero di mostri.
* **Gestore Campagne, Scene & Starter Pack**: Prepara atti, scene collegate a mappe/mostri da schierare con 1 click e configura l'equipaggiamento iniziale automatico per i nuovi PG.
* **Esportazione Registro di Sessione**: Salva l'intera cronologia della sessione (tiri, eventi di combattimento, chat, sussurri) in formato Markdown (`.md`) o HTML da `File -> Esporta Registro di Sessione`.
* **Registro Missioni Condiviso (Quest Log) & Documenti Condivisi (Handouts)**:
  * Gestione e tracciamento missioni (`Libreria ➔ Registro Missioni`) con sincronizzazione in tempo reale tra tutti i partecipanti, dettagli, assegnatore e ricompense.
  * Condivisione globale di documenti su pergamena e illustrazioni con visualizzatore pergamena dedicato su tutti i client.
* **Generatori Procedurali**: Generatore di Bottino 5e e Generatore Rapido PNG.
* **Compendio & SRD Split View e Statblock 5e Autentico**:
  * **Interfaccia Split View Master-Detail**: layout interattivo a due pannelli (`server/compendium_ui.py`) con lista filtrabile a sinistra e anteprima statblock completa a destra, accompagnata dal pulsante di azione primario contestuale (*Spawna Mostro sulla Mappa*, *Aggiungi al Grimorio*, *Equipaggia Oggetto*).
  * **Componente Statblock 5e (`components/statblock_view.py`)**: rendering Dark Fantasy ad alta fedeltà con badge per Classe Armatura, Punti Ferita e Velocità, tabella delle 6 caratteristiche con modificatori calcolati in tempo reale, tiri salvezza, abilità, sensi, lingue, Grado di Sfida (CR), tratti speciali, azioni con dadi evidenziati, reazioni e azioni leggendarie.
  * **Filtri Rapidi Multi-Criterio**: pulsanti per Grado di Sfida (Tutti, CR 0–1/2, 1–4, 5–9, 10–14, 15–19, 20+), Tipo Creatura (Tutti, Drago, Non Morto, Umanoide, Bestia, Aberrazione, Costrutto, Fata, Mostruosità, Gigante, Celestiale, Immondezzaio...), Rarità Oggetti Magici (Comune, Non Comune, Raro, Molto Raro, Leggendario) e Tipo Incantesimo.
  * **Normalizzazione CA e Velocità (Anti-Raw `[{}]`)**: conversione deterministica di armature complesse e movimenti secondari (volo, nuoto, scavo, scalata), garantendo schede mostro pulite sia per l'SRD ufficiale che per le voci estratte dai manuali PDF.
  * **Mini-Statblock nel Bestiario DM (`server/dm_bestiary_panel.py`)**: filtri rapidi per Grado di Sfida e Tipo con card di anteprima compatta nella sidebar del DM e spawning istantaneo con doppio click.
* **Manuali PDF Offline & Tavolozza Comandi (`Ctrl+K`)**: Ricerca istantanea su manuali PDF ufficiali indicizzati, regole, mostri, incantesimi e token.
* **Motore Nativo di Dadi 3D Poliedrici su Canvas**: Renderer 3D vettoriale poliedrico senza alcuna dipendenza esterna (`d4`, `d6`, `d8`, `d10`, `d12`, `d20`, `d100`) proiettato direttamente sopra la mappa tattica con shading Lambertiano, riflessi speculari metallici, ombre da contatto con il tavolo, fisica balistica con gravità e assestamento matematico (slerp su quaternioni) sulla faccia estratta. Include auree dorate per il 20 Naturale, effetti cupi vermigli per l'1 Naturale, lanci affiancati di vantaggio/svantaggio con dissolvenza del dado scartato e micro-impatti audio sintetizzati.
* **Motore di Viaggio Hex-Crawl, Accampamento & Incontri per Bioma (5e RAW)**: 8 biomi 5e (Foresta, Pianura, Palude, Montagna, Deserto, Sottosuolo, Costiero, Tundra) con CD di navigazione Sopravvivenza e caccia, andature di marcia (Lenta con Furtività e +5 PP, Normale, Veloce con -5 PP), tracciamento automatico di miglia percorse e marce forzate con TS su Costituzione. Generatore di incontri per bioma (Combattimento con schieramento mostri a 1 click sulla mappa, Sociale, Scoperte, Pericoli ambientali) e gestione accampamento a 4 turni di guardia con calcolo PP al buio, Trance elfica e simulazione imboscate notturne.
* **Calendario Fantasy, Meteo e Negozi**: Calendario interattivo, meteo dinamico sincronizzato con la VTT ed empori mercantili con compravendita di equipaggiamento.
* **Soundboard & Voice Chat UDP Integrata**: Streaming vocale a bassa latenza con controlli Mute/Deafen (`[ 🎤 ]` / `[ 🎧 ]`), gestione resiliente dei socket UDP su Windows (`SIO_UDP_CONNRESET`) prevenendo crash su disconnessioni di singoli client, e soundboard musicale sincronizzata.

### 🎲 Stili di Gestione Campagna: Controllo DM vs Automazione (RAW 5e)
Il DM può impostare in tempo reale il grado di automazione dell'applicativo da **Strumenti ➔ ⚙️ Stile Gestione Campagna (Automazioni)...** o cliccando la pillola di stato sull'header della mappa (`🎲 Tavolo`, `⚖️ Ibrido`, `⚡ Full Auto`):
* **🎲 Tavolo Tradizionale (Pen & Paper / Controllo DM RAW)**: Esperienza autentica cartacea. Nessuna modifica critica alle schede avviene a scatola chiusa: i danni e gli AoE attendono l'approvazione del DM, le porte lasciano spazio alla narrazione di serrature e trappole, il movimento non impone muri software invisibili, e la rottura di concentrazione o le morti sono arbitrate dal master senza rigidità.
* **⚖️ Ibrido Assistito (Consigliato per Sessioni Fluide)**: Il sistema gestisce matematicamente la contabilità 5e (resistenze, coperture, visibilità, condizioni, CD), ma fornisce al DM comode schede fluttuanti a 1-click (`[Pieno]`, `[Dimezza]`, `[Modifica]`, `[Annulla]`) per convalidare i danni a colpo sicuro.
* **⚡ Full Automation (Tattico Rapido / CRPG)**: Danni sottratti istantaneamente agli HP, porte aperte immediatamente su successo della CD, turni rigorosamente bloccati per chi non è attivo e prompt reazioni/TS automatici.
* **Estensione Granulare a Ogni Singola Meccanica**:
  * **⚔️ Combattimento & Danni**: Danni singoli da attacchi, Danni da magie/TS AoE, Calcolo automatico Vantaggio/Svantaggio (2d20), Prompt automatici per reazioni (AdO, Scudo, Schivata Prodigiosa), Verifica e rottura Concentrazione (TS Cos), Risoluzione 0 HP / Morte Istantanea / Ira Implacabile / Colpo Non Letale KO, Sorpresa Round 1, Combattimento Subacqueo & Soffocamento, Cavalcatura sincronizzata e **Distribuzione Automatica Punti Esperienza (XP)** a fine scontro con calcolo dai Gradi di Sfida (CR) e notifiche di avanzamento livello (PHB p. 15 / DMG p. 82).
  * **🛡️ Privilegi di Classe PHB, Sottoclassi, Talenti & Equipaggiamento Completi**: Gestione server-side per classi base, capstone e sottoclassi PHB (*Attacco Irruento*, *Percezione del Pericolo*, *Totem dell'Orso*, *Ira Persistente*, *Campione Primordiale*, *Ispirazione Bardica*, *Canto di Riposo*, *Scacciare/Distruggere Non Morti*, *Intervento Divino*, *Furia Distruttiva*, *Colpo Guidato*, *Indomito*, *Sopravvissuto*, *Manovre Maestro di Battaglia*, *Uccisore di Colossi*, *Azione Scaltra & Nascondersi*, *Mente Sfuggente*, *Ki & Anima di Diamante*, *Imposizione delle Mani*, *Aura di Coraggio/Protezione*, *Punizione Divina Migliorata*, *Egida Arcana*, *Plasmare Incantesimi*, separazione Pact Magic Warlock su Riposo Breve, *Benedizione dell'Oscuro*, *Arcanum Mistico*, *Esplosione Agonizzante/Respingente*), Talenti PHB completi (*Sentinella*, *Maestro d'Armi Astate*, *Incantatore da Guerra*, *Maestro delle Armature Pesanti*, *Robusto*, *Allerta*, *Fortunato*, *Duellante Difensivo*, *Attaccante Selvaggio*, *Adepto Elementale*, *Esperto di Balestre*, *Cecchino Magico*, *Guaritore*, *Condottiero Ispiratore*), penalità per non competenza nelle armature, Sintonia su Riposo Breve (`<= 3` o scaling Artificiere, prerequisiti di classe/allineamento, anti-duplicati), accumulo munizioni magiche, e Downtime & Stile di Vita (`server/rules/downtime.py`).
  * **🧙‍♂️ Sottoclassi, Razze, Origini TCE & Talenti (`common/subclass_and_race_rules.py` & `common/spell_effects_engine.py`)**: Gestione server completa per poteri di sottoclasse PHB/XGtE/TCE (*Berserker*, *Zelota*, *Sapienza/Valore*, *Gloom Stalker*, *Spadaccino*, *Assassino*, *Divinazione/Evocazione/Illusione/Necromanzia/Magia Bellica*, *Archfey/GOO/Hexblade*, *Mano Aperta/Ombra*, *Lampo di Genio*), Metamagia (8 opzioni) e Magia Selvaggia d100, Origini Personalizzate TCE, tratti razziali (*Tortle* CA 17, *Corporatura Possente* 2x carico, *Agilità Halfling*, *Coraggioso/Astuzia Gnomesca/Retaggio Fatato/Resistenza Magica*) e Talenti (*Osservatore* +5 PP, *Precisione Elfica* 3d20, *Frantumatore/Perforatore/Laceratore*, *Mobile*, *Duellante Difensivo*, Sinergie Strumenti XGtE).
  * **🐉 Motore Boss & Tratti Mostri MM (`server/dm_monster_engine.py`)**: Azioni di Tana a Iniziativa 20 (perdendo i pareggi e con blocco anti-ripetizione) & Effetti Regionali, blocco *Incapacitato* per Azioni Leggendarie, conferma interattiva DM per Resistenza Leggendaria (`RESOLVE_LEGENDARY_RESISTANCE_REQUEST`), Risveglio Boss Mitico (Fase 2), parser/UI Incantesimi Innati & a Slot dei Mostri, **Parser ed Esecutore Multiattacco a 1-Click**, **Tenacia dei Non Morti** (esclusi Radioso/Critici), **Risucchio di Vita** (riduzione PF Max), **Risucchio di Forza** (morte a FOR <= 0), **Ruggine/Corrosione Metallo**, **Cono Antimagia & 3 Raggi Oculari del Beholder**, **Sguardo Pietrificante** automatico a inizio turno (salvo distogliere lo sguardo), tratti Sciame (immunità condizioni e divisore danni a metà HP), Movimento Incorporeo (attraversamento muri e `1d10` Forza a fine turno), immunità Metamorfosi per Mutaforma, Trasferimento Danno, Esplosione Finale, Pietrificazione in 2 fasi, Scalare Ragno, Respirare Sott'Acqua, Tattiche di Branco, Resistenza alla Magia, Volo Radente, Carica/Balzo, Presenza Terrificante, Inghiottire/Rigurgito e Scissione Melme.
  * **📕 Regole Opzionali DMG, XGtE & TCE Selezionabili e Generatori (`server/dm_dmg_systems.py`)**: 30 opzioni attivabili singolarmente nelle **Automazioni DM** (`opt_cleaving`, `opt_massive_damage`, `opt_lingering_injuries`, `opt_madness`, `opt_rest_variant` Standard/Eroismo Epico/Realismo Crudo, `opt_dmg_maneuvers`, `opt_spell_points`, `opt_hunger_thirst_weather`, `opt_facing`, `opt_init_variant` Standard/Gruppo/Fattore Velocità, `opt_morale`, `opt_hero_points`, `opt_honor_sanity`, `opt_fear_horror`, `opt_marking`, `opt_climb_bigger`, `opt_hitting_cover`, `opt_healing_surges`, `opt_slow_natural_healing`, `opt_falling_xge_tce`, `opt_armor_sleep_xge`, `opt_legendary_res_prompt`, `opt_wild_magic_surge`, `opt_tasha_custom_origin`, `opt_mob_attacks`, `opt_scroll_mishap`, `opt_potion_miscibility`, `opt_social_loyalty`, `opt_naval_vehicles`, `opt_xgte_downtime_complications`), oltre al Tab 5 Calcolatori DMG (CR Mostri DMG p. 274, Attacchi di Folla/Mob p. 250, Miscibilità Pozioni & Incidenti Pergamene p. 140, Soglie Sociali & Lealtà 0–20, Veicoli Navali con Soglia Danno p. 119, Sopravvivenza & Pericoli Terre Selvagge), Downtime XGtE completo (Forgia/Acquisto/Vendita Magica, Arena, Servizio Religioso, Complicazioni 10%), moltiplicatori incontro per dimensione gruppo, Tabelle Tesoro C/D/E e Oggetti d'Arte CR 17+, generatori casuali Dungeon & Insediamenti (`server/dm_generators.py`), Trappole Complesse (Iniz. 20/10), Macchine d'Assedio, Oggetti Senzienti & Conflitto d'Ego, Proprietà Artefatti, Estrazione Veleni, Seguaci TCE, Fama/Devozione, Bastioni, Oggetti Maledetti, Veleni/Malattie, Oggetti/Soglia Danno e Inseguimenti (`Strumenti ➔ 📕 Strumenti Regole 5e`).
  * **🗺️ Mappa & Movimento**: Blocco rigido turni in combattimento, Blocco velocità massima e costo terreni difficili, Risoluzione porte/scasso CD, Svelamento dinamico Nebbia di Guerra (FoW).
  * **⛺ Riposo & Risorse**: Recupero automatico istantaneo risorse al riposo lungo (HP, Slot, Dadi Vita) vs convalida e verifica incontri casuali DM.

---

## 🚀 Installazione e Avvio Rapido

### 📦 Download Eseguibili Standalone (Windows & Linux)
Puoi scaricare gli archivi precompilati pronti all'uso direttamente dalla sezione [GitHub Releases](https://github.com/Gaian-pixel/DndOmniCompanion/releases):
* **Windows (64-bit)**: Scarica `DndOmniCompanion-v*-win64.zip`, estrai ovunque ed avvia `DndOmniCompanion.exe`.
* **Linux (x86_64)**: Scarica `DndOmniCompanion-v*-linux-x64.tar.gz`, estrai ovunque ed esegui `./run.sh` (oppure `./DndOmniCompanion`).

---

### 💻 Avvio dal Codice Sorgente (Python)

#### Requisiti
* **Python 3.9 o superiore** (compatibile fino a Python 3.14)
* Su Linux (Ubuntu/Debian), assicurati di avere installato Tkinter e i pacchetti audio:
  ```bash
  sudo apt-get install python3-tk libportaudio2 libsndfile1
  ```
* Installazione dipendenze Python:
  ```bash
  pip install -r requirements.txt
  ```

#### Avvio dell'Applicazione
Esegui il launcher unificato dalla cartella principale del progetto:
* **Windows**:
  ```bash
  python main.py
  ```
* **Linux**:
  ```bash
  chmod +x run_linux.sh
  ./run_linux.sh
  # oppure: python3 main.py
  ```
Dal selettore iniziale potrai scegliere:
1. **Dungeon Master**: Avvia il server TCP (`5000`) e UDP Voice (`53912`) aprendo la plancia del DM (con campagna, editor campagna o sessione rapida).
2. **Giocatore (Player)**:
   * **👤 Gestione Personaggi (Offline)**: Crea, consulta, duplica, elimina ed esporta le schede dei tuoi eroi (PDF/JSON) in piena autonomia, senza richiedere l'avvio o la connessione a un server.
   * **✨ Crea Personaggio (Guidato)**: Avvia subito il wizard guidato passo-passo stile Baldur's Gate 3 per generare un nuovo eroe di 1° livello con razze, classi, caratteristiche e statistiche calcolate.
   * **🛡️ Unisciti a Partita**: Apre la finestra modale di selezione server (con storico IP recenti e preset rapido `🖥️ Locale (127.0.0.1)`) e scelta del personaggio per connettersi direttamente alla sessione online del Dungeon Master.

---

## 🎮 Comandi Rapidi & Controlli

### Controlli Mappa & Scorciatoie da Tastiera
| Input / Strumento | Azione |
|---|---|
| **`C`** | Mostra / Nascondi la **Scheda Personaggio** (Center Overlay / Riaggancia) |
| **`Esc`** | Chiude la Scheda Personaggio o l'Overlay aperto |
| **`F11`** | Attiva / Disattiva la modalità **Schermo Intero** (Fullscreen) |
| **Click Destro / Centrale + Trascina** | Sposta l'inquadratura della mappa (Pan) |
| **Rotellina del Mouse Su / Giù** | Zoom avanti / indietro centrato sul cursore |
| **Click Sinistro su Esagono / Trascina Token** | Muove il token lungo il percorso esagonale valido |
| **Click Centrale su Esagono** (o `[ 📍 ]`) | Invia un **Ping** animato visibile a tutti |
| **Strumento `[ 📏 ]` + Trascina** | Misura distanza in esagoni, `ft`/`m` o `mi`/`km` + tempo di viaggio |
| **Strumento `[ 💥 ]` + Click** | Posiziona template Area d'Effetto (Sfera, Cono, Linea) |
| **Strumento `[ 👆 ]`** | Seleziona / Centra la visuale sul token attivo |
| **`Ctrl + K`** | Apre la **Tavolozza Comandi Rapida** (ricerca globale e tiri) |

### Comandi Chat
| Comando | Descrizione | Esempio |
|---|---|---|
| `/roll <formula>` o `/r <formula>` | Tira dadi con espressioni matematiche | `/roll 1d20+5`, `/r 8d6+3` |
| `/w <nome> <msg>` | Invia un sussurro privato a un giocatore o al DM | `/w Gildor Attento alla trappola` |
| `/whisper <nome> <msg>` | Alias per sussurro privato | `/whisper DM Controllo il baule` |
| `/sussurra <nome> <msg>` | Alias italiano per sussurro privato | `/sussurra Elidor Ti copro io` |
| `/manuale <termine>` o `/rule <termine>` | Cerca nei manuali PDF 5e indicizzati | `/manuale fireball`, `/rule stealth` |
| `/broll <formula>` o `/gmroll <formula>` | Tira dadi in modalità segreta (visibile solo al DM) | `/broll 1d20+5 furtività` |
| `/tsmorte`, `/deathsave`, `/ds` | Esegue un Tiro Salvezza contro la Morte | `/ds` |
| `/vision <nome> <raggio_hex>` | *(Solo DM)* Imposta il raggio di visione di un token | `/vision Gildor 12` |

---

## 📁 Struttura del Repository

```text
DndOmniCompanion/
├── client/                         # Client VTT Giocatore, Scheda PG e Voice Client
│   ├── client.py                   # GUI principale del Giocatore, HUD ed economia turno
│   ├── character_manager_ui.py     # Gestione autonoma dei personaggi (Offline)
│   ├── character_sheet_ui.py       # Coordinatore scheda personaggio interattiva 5e
│   ├── sheet_panels/               # Pannelli modulari dei tab della Scheda PG
│   │   ├── combat_panel.py         # Armi, Attacco Poderoso (-5/+10) & 2ª Mano TWF
│   │   ├── spells_panel.py         # Grimorio, scaling formule Upcast & Lancio Rituale
│   │   ├── inventory_panel.py      # Inventario, sintonia, cariche oggetti magici e contenitori
│   │   ├── stats_panel.py          # Caratteristiche, tiri salvezza e 18 abilità
│   │   ├── features_panel.py       # Tratti razziali, privilegi di classe e risorse speciali
│   │   └── notes_panel.py          # Diario di campagna Markdown e note personali
│   ├── character_manager.py        # Persistenza personaggi, multiclasse e logica riposi
│   ├── character_creation_wizard.py# Wizard di creazione personaggio (Livello 1)
│   ├── progression_ui.py           # Wizard di Level-Up, Multiclasse e integrazione SRD
│   ├── pdf_sheet_generator.py      # Generatore PDF ufficiale a 3 pagine
│   ├── login_ui.py                 # Finestra di selezione PG e connessione
│   ├── manuals_ui.py               # Consultazione manuali e compendio lato client
│   ├── network.py                  # Gestione socket TCP lato client
│   ├── network_handlers.py         # Mixin handler di rete, download audio e cache asset del ClientGUI
│   └── voice_client.py             # Client streaming vocale UDP
├── server/                         # Server DM, Regole 5e, Plancia DM e Voice Server
│   ├── server.py                   # Server TCP multi-client
│   ├── dm_gui.py                   # Plancia principale del Dungeon Master
│   ├── dm_campaign_session_mixin.py# Mixin campagne, salvataggio sessione, scene e approvazioni DM
│   ├── dm_automation_panel.py      # Pannello di conduzione campagna (3 stili) e Barra Decisioni DM
│   ├── dm_travel_dialog.py         # Dialogo di viaggio overland, ordine di marcia e razioni
│   ├── dm_entity_dialogs.py        # Dialoghi per taglia creature, aure magiche e attributi token
│   ├── commands.py                 # Dispatcher centrale dei pacchetti di rete
│   ├── dm_dialogs.py               # Dialoghi DM (Handout, PNG Custom, Visualizzatore Schede, Starter Kit)
│   ├── dm_generators.py            # Generatori procedurali di Bottino 5e e PNG
│   ├── campaign_editor_ui.py       # Editor di Campagne, Atti, Scene e Incontri
│   ├── encounter_builder_ui.py     # Costruttore e bilanciatore incontri
│   ├── map_editor.py               # Editor Mappe (muri, luci, trappole, portali, scala)
│   ├── map_downloader.py           # Downloader mappe predefinite
│   ├── compendium_ui.py            # Interfaccia Compendio & SRD
│   ├── voice_server.py             # Server broadcast vocale UDP
│   └── rules/                      # Motore modulare regole D&D 5e
│       ├── combat.py               # Iniziativa, attacchi, aure, reazioni, azione Preparare, copertura
│       ├── movement.py             # Movimento esagonale, FoW, trappole, teletrasporti
│       ├── character.py            # Danni, PV temp, TS morte, concentrazione, riposi
│       ├── chat.py                 # Chat, dadi, critici 1d20, sussurri, ricerca manuali
│       ├── inventory.py            # Scambi P2P, negozi, valuta, approvazione DM
│       ├── map_interaction.py      # Ping, righello, AoE, porte e interazioni mappa
│       └── audio.py                # Gestione broadcast audio e soundboard
├── common/                         # Protocolli condivisi, matematica esagonale e i18n
│   ├── game_state.py               # Modello centrale GameState e Player
│   ├── character_schema.py         # Schema personaggio, Multiclasse e tabelle Slot Incantesimo
│   ├── item_modifiers.py           # Modificatori automatici oggetti magici, cariche e ricarica DMG p. 141
│   ├── protocol.py                 # Costruttori pacchetti JSON di rete
│   ├── network_utils.py            # Framing TCP con prefisso di lunghezza
│   ├── hex_utils.py                # Geometria esagonale cubica, LoS, coni, linee, sfere
│   ├── dice.py                     # Motore di tiro dadi, Nat 20/1, Fortuna Halfling & GWF
│   ├── i18n.py                     # Traduzioni IT/EN live, unità Imperiale/Metrica e scale mappa
│   ├── encounter_calc.py           # Calcolatore difficoltà incontri DMG p. 82
│   ├── pdf_manuals_indexer.py      # Indicizzatore e motore di ricerca PDF offline
│   ├── campaign.py                 # Modello dati campagne, scene e incontri
│   ├── starter_equipment.py        # Kit equipaggiamento iniziale configurabile
│   └── theme.py                    # Palette colori Dark Fantasy e stili UI
├── components/                     # Widget grafici condivisi Tkinter/ttkbootstrap
│   ├── ui_components.py            # HexMapCanvas, HUD, Righello, ToolTip, Toast, Command Palette
│   ├── statblock_view.py           # Statblock 5e autentico per mostri, incantesimi e oggetti magici
│   ├── calendar_ui.py              # Calendario fantasy e meteo dinamico
│   ├── quest_ui.py                 # Gestione Quest Log
│   └── shop_ui.py                  # Interfaccia Negozi e Mercanti
├── docs/                           # Documentazione utente e tecnica (IT + EN)
│   ├── GUIDA_ALL_UTILIZZO.md       # Manuale completo all'utilizzo (Italiano)
│   ├── USER_GUIDE.md               # Complete User Guide (English)
│   ├── GUIDA_OPERATIVA.md          # Manuale operativo e architettura (Italiano)
│   ├── OPERATIONAL_GUIDE.md        # System & Operational Manual (English)
│   └── UX_AUDIT.md                 # Audit UX Phase 4.5 .. Phase 8, misure live multi-res Tkinter & log interventi
├── tests/                          # Suite di test automatizzati (772 test passati su 83 moduli)
│   ├── test_gameplay_integration_e2e.py # Suite E2E Phase 3..5 integrità gameplay, UX, Workflows A-D e socket TCP reali
│   ├── test_phase5b_scenarios_e2e.py # Suite E2E Phase 5B Scenari realistici di accettazione A-E (UI login/combattimento/riposi/FoW/riconnessione)
│   ├── test_phase5c_vtt_e2e.py     # Suite E2E Phase 5C prompt reazioni, TS unificati, multiattacco, segretezza e stock negozi
│   ├── test_phase6_release_readiness.py # Suite Phase 6: dry-run packaging, migrazione v0.5.0->v0.6.0, maturità 14/14 e policy Zero AI
│   ├── test_phase7_authority_secrecy_sync.py # Suite Phase 7: autorità server, segretezza non-DM, lock & UDP voice keepalive
│   ├── test_phase7_battlemap_fow_editor.py   # Suite Phase 7: Player Display, segretezza porte/luci FoW, geometria & Editor Mappe
│   ├── test_phase7_rules_concentration_saves.py # Suite Phase 7: concentrazione 5e 2014, TS, Wild Shape/Ira e TS morte
│   ├── test_phase7_combat_subclasses_monsters.py # Suite Phase 7: motore attacchi, sottoclassi/riposi e parità Multiattacco mostri
│   ├── test_phase7_ux_sync_i18n.py           # Suite Phase 7: Riposo Breve, sync scheda, guardie Spinbox Tk, palette & chiavi IT/EN
│   ├── test_phase8_canvas_hud_interactions.py # Suite Phase 8: drag/modificatori HexMapCanvas, CommandPalette, Toast/ToolTip & dadi 3D
│   ├── test_phase8_player_hud_combat_gui.py   # Suite Phase 8: ClientGUI HUD loopback, coda FIFO prompt & Save/Iniziativa
│   ├── test_phase8_sheet_shop_quest_gui.py    # Suite Phase 8: sync live CharacterSheet, Shop, Quest & Level-Up in loopback
│   ├── test_phase8_dm_studio_editor_gui.py    # Suite Phase 8: DM_GUI 720p, EncounterBuilder, reazioni hybrid & MapEditor
│   ├── test_phb_dmg_mm_complete.py # Test completi PHB/DMG/MM, talenti, tratti mostri e regole DMG opzionali
│   ├── test_raw_5e_advanced_features.py # Test Smite, Wild Shape, Fonte di Magia, Recupero Arcano, Reliable Talent, Auto XP
│   ├── simulate_4player_campaign.py# Simulazione live campagna 4 giocatori + DM (11 fasi)
│   ├── simulate_game_session.py    # Simulazione multiplayer end-to-end (53 fasi)
│   ├── test_missing_5e_features.py # Test Multiclasse, Aure, Preparare, Attacco Poderoso, Reazioni, Portento
│   ├── test_item_modifiers.py      # Test modificatori automatici oggetti magici e override CA/statistiche
│   ├── test_3d_dice.py             # Test motore dadi 3d vettoriali e overlay trasparente
│   ├── test_join_game.py           # Test dialogo unione partita, storico server e auto-connessione
│   ├── test_mono_finestra.py       # Test architettura single-window, overlay e docking
│   ├── test_authentic_5e.py        # Test regole autentiche RAW 5e
│   ├── test_ui_smoke.py            # Smoke test unittest headless & CLI per tutte le schermate grafiche
│   ├── test_e2e_gui.py             # Test GUI E2E loopback in formato unittest & standalone
│   └── ... (58+ moduli di test unitari e di integrazione)
└── main.py                         # Launcher unificato (DM Host / Player Client)
```

---

## 🧪 Test e Verifica Automatica

Tutti i **772 test automatizzati** su **83 moduli `unittest`** passano al 100% con 0 errori (`PYFLAKES_LINES=0`, `196` file `.py` compilati, `1211`/`1211` chiavi i18n simmetriche IT/EN):

```powershell
# 1. Quality Gate Unificato (py_compile, pyflakes a 0 warning, suite isolata di 772 test su 83 moduli)
python -X utf8 scripts/autonomous_dev_loop.py --verify

# 1a. Verifiche Release v0.6.0, migrazione salvataggi v0.5.0, maturità 14/14 e policy Zero AI
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phase6_release_readiness.py

# 1b. Suite E2E Phase 3..5 Integrità Gameplay, Loopback TCP Multiplayer & Workflows A-D (21 test)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_gameplay_integration_e2e.py

# 1a2. Suite E2E Phase 5B Scenari Realistici A-E e Phase 5C VTT (18 test)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phase5b_scenarios_e2e.py tests/test_phase5c_vtt_e2e.py

# 1b. Suite completa PHB/DMG/MM & XGtE/TCE e Regole Opzionali DMG Selezionabili
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phb_dmg_mm_complete.py tests/test_full_5e_phb_dmg_mm.py

# 2. Test specifico meccaniche avanzate RAW 5e (Punizione Divina, Forma Selvatica, Fonte di Magia, Recupero Arcano, Talento Affidabile, Tuttofare, Critici Brutali, Colpo Stordente, Dadi Superiorità, Scaling Trucchetti, Ricarica Mostri, Auto XP)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_raw_5e_advanced_features.py

# 2. Test specifico meccaniche avanzate RAW 5e (Multiclasse, Aura Paladino, Spiriti Guardiani, Azione Preparare, Attacco Poderoso, Reazioni, Portento, Fortunato, Cariche)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_missing_5e_features.py

# 3. Test specifico modificatori automatici oggetti magici
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_item_modifiers.py

# 4. Test specifico motore dadi 3D poliedrici
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_3d_dice.py

# 5. Test flusso unione a partita e storico IP server
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_join_game.py

# 2. Test Meccaniche Autentiche RAW 5e (Porte, Lockpicking, Room Pins, Reazioni, Shield, Evasione, Furtivo, Blind Rolls)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_authentic_5e.py

# 3. Test Architettura Mono-Finestra (In-place frames, overlay canvas, docking/detaching, hotkeys C/Esc)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_mono_finestra.py

# 4. Smoke Test completo di tutte le 19 schermate UI (Server DM e Client Player)
$env:DND_MOCK_AUDIO="1"; python tests/test_ui_smoke.py --no-screens

# 5. Simulazione End-to-End Multiplayer completa (53 fasi)
$env:DND_MOCK_AUDIO="1"; python tests/simulate_game_session.py

# 6. Test Sistema Campagne e Scene
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_campaign_system.py

# 7. Simulazione Live Campagna 4 Giocatori + DM (11 fasi: join, trappole, combattimento a turni, AdO, morte/spoglie, scambi P2P, level-up, riposo breve)
$env:DND_MOCK_AUDIO="1"; python tests/simulate_4player_campaign.py
```

---

## 📜 Licenza e Riconoscimenti

* Progettato per il regolamento **Dungeons & Dragons 5th Edition (D&D 5e)** sotto licenza Open Game License (OGL) / System Reference Document 5.1 (SRD5).
* Realizzato con [Python](https://www.python.org/), [ttkbootstrap](https://ttkbootstrap.readthedocs.io/) e [Pillow](https://python-pillow.org/).

