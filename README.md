# D&D OmniCompanion 🐉🎲

> 🌐 **Language / Lingua**: 🇬🇧 **[English (README.md)](README.md)** | 🇮🇹 **[Italiano (README_IT.md)](README_IT.md)**

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Ruleset: D&D 5e](https://img.shields.io/badge/ruleset-D%26D%205e-red.svg)](https://dnd.wizards.com/)
[![UI: ttkbootstrap](https://img.shields.io/badge/ui-ttkbootstrap-orange.svg)](https://ttkbootstrap.readthedocs.io/)
[![Multiplayer: TCP/UDP](https://img.shields.io/badge/networking-TCP%20%2B%20UDP-green.svg)]()
[![Tests: Passing](https://img.shields.io/badge/tests-772%2F772%20passing-brightgreen.svg)]()
[![Localization: EN / IT](https://img.shields.io/badge/i18n-English%20%7C%20Italiano-blueviolet.svg)]()
[![Units: Imperial / Metric](https://img.shields.io/badge/units-ft%2Fmi%20%7C%20m%2Fkm-informational.svg)]()
[![Version](https://img.shields.io/badge/release-v0.6.0--alpha-gold.svg)](https://github.com/Gaian-pixel/DndOmniCompanion/releases)

**D&D OmniCompanion** is an all-in-one Client-Server Virtual Tabletop (VTT) and Campaign Management Engine for **Dungeons & Dragons 5th Edition**, developed in Python. Designed for both in-person table sessions and remote online play, it combines automated D&D 5e rules mechanics, a high-performance multi-scale hex map canvas, real-time UDP voice streaming, and a comprehensive Dungeon Master suite.

---

## 📚 Documentation & Guides

| Document | 🇬🇧 English Version | 🇮🇹 Versione Italiana |
|---|---|---|
| **Main README** | [README.md](README.md) | [README_IT.md](README_IT.md) |
| **User Guide (How-To Manual)** | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | [docs/GUIDA_ALL_UTILIZZO.md](docs/GUIDA_ALL_UTILIZZO.md) |
| **Operational Guide & System Architecture** | [docs/OPERATIONAL_GUIDE.md](docs/OPERATIONAL_GUIDE.md) | [docs/GUIDA_OPERATIVA.md](docs/GUIDA_OPERATIVA.md) |
| **Custom Campaign / Homebrew Rules** | [manuals/Custom_Campaign_Rules.md](manuals/Custom_Campaign_Rules.md) | [manuals/Regole_Personalizzate_Campagna.md](manuals/Regole_Personalizzate_Campagna.md) |

---

## 🌟 Key Highlights

### 🎲 Native 3D Polyhedral Dice Engine (Zero External Dependencies)
* **Authentic 5e Polyhedral Geometry**: Complete 3D vector models for **d4**, **d6**, **d8**, **d10**, **d12**, **d20**, and authentic spherical **Zocchihedron d100** (92 vertices, 100 planar facets numbered 1–100 with opposite pairs summing to 101).
* **Tabletop Perspective Camera**: Real-time perspective depth convergence with 3D viewpoint and quaternion slerp rotations matching the physical roll angle.
* **Non-Obscuring Battlemap Overlay**: Renders directly on top of the live tactical map canvas via tag-based rendering (`tags="dice_3d"`). Grid lines, tokens, walls, and fog of war remain 100% visible beneath rolling dice!
* **Soft Translucent Shadow & Shading**: Contact ground shadow with `stipple="gray50"` transparency, directional Lambertian shading with metallic specular highlights and Dark Fantasy golden beveled borders.
* **Floating HUD Result Card**: Compact bottom-aligned card displaying roll breakdown, modifiers, Advantage/Disadvantage discarded dice, and a quick-close `[ ✕ ]` button (or auto-closes after 4.5s).
* **Zero External Dependencies**: Built entirely with Python's standard libraries (`math`, `random`, `wave`, `struct`, `tkinter`). No OpenGL, Pygame, or external graphics drivers required.

### 🚀 Streamlined "Join Game" Flow & Server History
* **Instant Server Selection**: Clicking `[ ⚔️ Unisciti a Partita / Join Game ]` in the launcher immediately opens the server connection dialog without having to hunt through menus.
* **Recent Server History & Local Preset**: Remembers recent server IPs in `client_data/settings.json`, with a quick `[ 🖥️ Locale (127.0.0.1) ]` preset and support for custom ports (`host:port`).
* **Hero Selection & Auto-Connect**: Pick your character and click Connect; the client launches already connected and immediately registers the hero in the game session.
* **Quick Reconnect Button**: A prominent `[ 🔗 Connetti ]` button appears right in the player controls tab if disconnected.

### 🖥️ Single-Window Architecture (Mono-Finestra & Center Overlay)
* **Unified In-Place Launcher**: All secondary launcher tools (*Character Manager*, *Creation Wizard*, and *Campaign Editor*) render seamlessly in-place within the primary window, equipped with an intuitive `[ ← Torna al Menu Principale / Back to Main Menu ]` top banner, eliminating floating window clutter.
* **Character Sheet as Center Overlay in VTT**: Within the game client, the Character Sheet opens directly as a sleek floating overlay in the middle of the battlemap canvas (`Center Overlay`), toggled via `📋 Character Sheet` or the **`C`** hotkey.
* **Instant Dismissal via `Esc`**: The overlay closes instantly upon pressing **`Esc`** or clicking the top-right `✖`, returning immediate full focus to map navigation.
* **Flexible Docking & Detaching**:
  * Button **`[ ◱ Stacca Finestra / Detach Window ]`**: Immediately converts the overlay into an independent floating Tkinter window, ideal for dual-monitor battlestations or side-by-side management.
  * Button **`[ ◰ Riaggancia alla Mappa / Dock to Map ]`**: Re-embeds the detached window right back into the main VTT as a central canvas overlay with zero state loss.

### 🗺️ Multi-Grid & Multi-Scale Virtual Tabletop (VTT)
* **Multi-Grid Geometries (Hexagonal, Square, Gridless)**:
  * **Hex Grid (`hex`)**: Classic tactical hex grid for wilderness and dungeons.
  * **Square Grid (`square`)**: Standard 5e dungeon battlemap grid using official **Chebyshev distance** (diagonal steps count as 5 ft / 1 cell).
  * **Gridless Mode (`none` / `gridless`)**: Freeform placement on illustrative battlemaps with exact Euclidean pixel distance.
  * **Live Grid Switcher (`📐 Grid: ...`)**: DM can switch grid geometry on the fly with 1 click.
* **Smooth Navigation & Modern HUDs**: Infinite canvas with cursor-centered mouse-wheel zoom, right/middle-click panning, a bottom-left **Glassmorphism HUD** for quick zoom/recentering, and a top-center **Initiative Ribbon HUD** during combat.
* **Multi-Scale Map System (DMG p. 14) & Scale-Aware Ruler (`[ 📏 ]`)**:
  * Supports 4 map scales switchable in real time by the DM (`📏 Scale`): **Combat** ($5\text{ ft} / 1.5\text{ m}$), **Exploration** ($1\text{ mi} / 1.5\text{ km}$, $\sim 20\text{ min/hex}$), **World** ($6\text{ mi} / 9\text{ km}$, $2\text{ h/hex}$), and **Custom Scale**.
  * The **Ruler (`[ 📏 ]`)** computes distances according to active scale, grid type, and measurement units with overland travel time estimations.
* **Dual Distance Unit System (`📏 Distance Units`)**: Instant runtime switching between **Imperial (`ft / mi`)** and **Metric (`m / km`)**, automatically converting character speed badges, movement bars, ruler readouts, and ranges.
* **Creature Token Sizes (Tiny to Gargantuan)**: Native visual radius scaling for the 6 official 5e size categories ($0.5\times$ to $3.5\times$) with quick right-click sizing.
* **DM Hidden Layer (GM Layer)**: Place ambushing monsters or secret tokens visible only to the DM (semi-transparent with dashed purple ring and `[GM]` badge). Filtered at the network protocol level (`GAME_STATE`, `PLAYER_JOINED`, `PLAYER_MOVE`) to guarantee zero client-side data leaks.
* **Dynamic Fog of War (FoW) & Manual Brush**: Automated token Line of Sight (LoS) exploration, shared party vision, customizable darkvision (`/vision`), and a **Manual FoW Brush** (radius 0–3) to reveal or shroud rooms in seconds.
* **Difficult Terrain & Hazardous Surfaces (D&D 5e)**: Full support for 5 terrain types (Mud, Ice, Briars, Rubble, Swamp) with step-by-step movement cost doubling along the path (`hex_linedraw`), prone movement penalty (+1), hazard checks on entry (DC 10 Dex save on Ice or fall Prone, 1d4 piercing damage on Briars), DM live brush tool (`[ 🪨 ]`), right-click menu, and Map Editor JSON serialization.
* **Atmospheric Weather Filters & Dynamic Darkness**:
  * 6 animated environmental filters: **Clear**, **Rain**, **Storm** (lightning bolts & rain), **Snow** (frost & snowflakes), **Fog** (volumetric mist banks), and **Darkness** (pitch black & vignette).
  * 24-hour day/night cycle (Day, Sunrise, Sunset, Night) with responsive HUD pill badge.
  * Live dynamic torchlight and lantern glow (`light_radius > 0`) that cuts through the darkness with a warm golden radius.
  * 1-click DM Darkness toggle `[ 🌑 ]` and chat shortcuts (`/darkness`, `/weather Darkness`).
* **Shared Tactical Whiteboard (`[ ✏️ ]` / `[ 🧹 ]`)**: Freehand sketching on the live map canvas broadcast to all players in real time with instant clearing.
* **Dynamic Light Sources & Portable Illumination (PHB p. 183)**:
  * **Quick HUD Toggle `[ 🕯️ ]`**: Located in the Hero Summary Card to toggle light sources on/off with 1 click.
  * **Official D&D 5e Presets**: Right-click context menu with **Torch** ($20\text{ ft}$ bright / $20\text{ ft}$ dim, 8-hex radius, warm amber glow), **Hooded Lantern** ($30\text{ ft} / 30\text{ ft}$, 12-hex radius), **Hooded Lantern (Dim)** (narrow 5 ft beam, 1-hex radius), and **Light Spell** ($20\text{ ft} / 20\text{ ft}$, 8-hex radius with cyan aura).
  * **Dynamic FoW Sync**: Turning lights on instantly unveils Fog of War based on $\max(\text{vision\_radius}, \text{light\_radius})$.
* **AoE Spells & Templates (`[ 💥 ]`)**: Spheres, Cones ($60^\circ / 90^\circ$), Lines, and Magical Darkness Spheres with geometric grid previews and 1-click casting.
* **Animated Map Ping**: Middle-click (or `[ 📍 ]` tool) to drop an animated broadcast marker for all connected players.
* **Token Condition Badges**: High-contrast visual status badges rendered directly on map tokens covering all 5e conditions (`💀` Dead, `💤` Unconscious, `🧎` Prone, `🧠` Concentrating, `🛡️` Dodge, `🤝` Help, `🟢` Poisoned, `🙈` Blinded, `⚡` Paralyzed, `🕸️` Restrained, `⛓️` Grappled, `👻` Invisible, `😱` Frightened, `💫` Stunned, `🩹` Stabilized, `🔇` Deafened, `💖` Charmed, `🗿` Petrified, `🔥` Rage).

### ⚔️ D&D 5e Combat Engine & Context-Aware Turn Economy
* **Context-Aware Turn Economy (Exploration vs. Combat)**:
  * **Out of Combat (`🧭 Exploration Mode - Free Movement`)**: Players move, attack, and cast spells freely without consuming or locking turn badges; the movement bar displays per-move speed.
  * **In Combat (`Turn Economy`)**: Strict server-synchronized tracking of **⚡ Action**, **✨ Bonus Action**, **🛡️ Reaction**, and **👟 Movement**, resetting automatically at the start of the combatant's turn and when combat starts or ends.
* **Critical Successes (`🌟 Natural 20`) & Critical Failures (`💀 Natural 1`)**:
  * **Attack Rolls**: `Natural 20` is an automatic hit that automatically doubles all damage dice; `Natural 1` is an automatic miss.
  * **Saving Throws, Ability/Skill Checks & `1d20` Rolls**: Gold/crimson chat banners and broadcast Toast notifications (`CRITICAL_ROLL_BROADCAST`) across all connected clients.
* **Tactical 5e RAW Cover System (PHB p. 196)**:
  * **Quick Selector in Attack & Save Dialogs**: Choose explicit cover for targeted entities:
    * `Automatic Cover`: Geometric LoS raycasting (`hex_linedraw`) detecting intervening walls, closed or locked doors (`get_effective_map_walls`), half cover obstacles, and living creatures (excluding corpses and GM-layer tokens).
    * `No Cover`: Standard AC.
    * `Half Cover`: $+2$ to target AC and $+2$ to Dexterity saving throws.
    * `Three-Quarters Cover`: $+5$ to target AC and $+5$ to Dexterity saving throws.
    * `Total Cover`: Target cannot be targeted directly; attacks are completely blocked.
* **Environmental Combat Modifiers (Weather & Difficult Terrain)**:
  * **Weather (DMG p. 109-110)**: Violent storms and dense fog impose Disadvantage on ranged attacks (> 1 hex); torrential rain and blizzards impose Disadvantage on long-range attacks.
  * **Difficult Terrain**: Attacking from unstable footing (Ice, Rubble, Swamp, Mud) imposes Disadvantage; striking targets entangled in Briars or trapped in Mud grants **Advantage**.
  * **Darkness & Darkvision Rules (PHB p. 194-195)**: Attacking from darkness with Darkvision (or attacking a torch-bearing enemy) grants **Advantage** (*Unseen Attacker*); attacking an unseen target imposes **Disadvantage**; mutual darkness cancels out both to a normal roll. Note: Dragonborn do not possess innate darkvision per 5e RAW.
* **Automated Opportunity Attacks & Out-of-Turn Reactions**: Detects when a combatant leaves hostile melee reach without having taken the *Disengage* action, bypassing strict turn locks with `is_reaction=True` to seamlessly resolve out-of-turn reactions.
* **Auto-Critical Hits on Incapacitated / Paralyzed Targets (PHB p. 291-292)**: Any attack roll that hits a creature with the *Unconscious* or *Paralyzed* condition within 5 feet (1 cell) automatically scores a Critical Hit with doubled damage dice.
* **Timed Effects Tracker & Save-Ends Auto-Resolution (5e RAW)**:
  * **Presets & Custom Effects**: Full library of 5e presets (*Bless*, *Bane*, *Rage*, *Shield*, *Haste*, *Hold Person*, *Blindness*, *Tasha's Laughter*, *Slow*, *Fear*, *Poisoned*, *Invisibility*...) or customized effects with dedicated durations and saving throw DCs.
  * **Automatic End-of-Turn Save-Ends Resolution**: Prompts connected players interactively with their character's effective saving throw bonus or auto-rolls for monsters/NPCs. Passing the save immediately cleanses the effect and linked condition.
  * **Round & Turn Expiration**: Automatically decrements durations and broadcasts expirations on turn or round advance.
  * **Global Concentration Break Link**: If a caster drops concentration, all linked active effects across the battlemap (*Bless*, *Hold Person*, *Haste*...) dissolve immediately.
  * **Visual Badges**: Initiative Ribbon HUD cards and canvas tokens display compact pill badges with remaining rounds or save DCs (`✨8r`, `🧊CD14`, `🛡️1r`).
* **Bilingual Damage Resistances & Vulnerabilities**: Automated two-way mapping between English and Italian damage types (`fire` $\leftrightarrow$ `fuoco`, `radiant` $\leftrightarrow$ `radioso`, `slashing` $\leftrightarrow$ `tagliente`, etc.) applying exact halving or doubling of damage.
* **Strict Concentration & Upcasting (PHB p. 201-204)**:
  * Casting a new concentration spell from the Spellbook automatically drops and broadcasts the termination of any existing concentration.
  * Taking damage while concentrating automatically triggers a Constitution saving throw ($\text{DC} = \max(10, \lfloor\text{Damage}/2\rfloor)$); failure breaks concentration and cleans up linked persistent AoE zones.
  * **Upcasting**: Select higher-level spell slots to empower spells according to 5e scaling rules.
* **Persistent Death Saves, 0 HP Damage & Instant Death (PHB p. 197)**:
  * Complete 0 HP handling: taking damage at 0 HP adds 1 death save failure (or 2 failures on a critical hit).
  * Accumulating 3 failures marks the character with permanent *Dead* (`💀`) status and spawns an interactive lootable corpse on the map canvas.
  * Receiving healing at 0 HP restores health, completely resets death save successes/failures to 0, and automatically clears the *Unconscious* and *Stabilized* conditions.
  * Instant Death triggers if excess damage equals or exceeds maximum HP.
* **Boss Mechanics RAW (MM p. 11)**:
  * **Legendary Actions**: Up to 3 actions per round spendable at the end of another creature's turn, automatic DM reminders, and full pool reset at the start of the boss's turn.
  * **Lair Actions (Initiative 20)**: Automatic round notification and DM prompt at Initiative count 20 for bosses with an active lair.
  * **Legendary Resistances**: Up to 3/day to turn a failed save into a success.
* **Dynamic Tactical Auras (Paladin *Aura of Protection* & *Spirit Guardians*)**:
  * **Paladin Aura of Protection (PHB p. 85)**: Conscious Paladins of level 6+ automatically grant $+\text{CHA mod}$ ($\ge +1$) to all saving throws for themselves and friendly allies within 10 ft / 2 hexes (expanding to 30 ft / 6 hexes at level 18).
  * **Spirit Guardians (PHB p. 278)**: Hostile creatures starting their turn within 15 ft (3 hexes) of the concentrating caster automatically trigger a Wisdom saving throw for `3d8` radiant damage (half on a success).
* **Ready Action (*Azione Preparare* - PHB p. 193)**:
  * Dedicated **`[ ⏱️ Ready ]`** / **`[ ⚡ Trigger ]`** button in the VTT Turn Economy bar to declare a trigger and readied response (Attack, Movement, or Spell).
  * Readying a spell automatically engages **Concentration**; triggering the readied action out-of-turn consumes the character's **`🛡️ Reaction`**.
* **Advanced Defensive Reactions (*Shield*, *Absorb Elements*, *Counterspell*, *Deflect Missiles*)**:
  * Interactive reaction prompts for **Shield** (`+5 AC` retroactive hit-to-miss recalculation), **Absorb Elements** (halves incoming elemental damage and grants `+1d6` elemental damage on the next melee attack), **Counterspell** (interrupts enemy spellcasting within 60 ft), and Monk **Deflect Missiles** (reduces ranged weapon damage by `1d10 + DEX mod + Monk Level`).
* **Martial Power Attack (`-5/+10`) & Off-Hand Two-Weapon Fighting (PHB p. 195)**:
  * **Power Attack Toggle (`[ ⚡ Power Attack -5/+10 ]`)**: Applies `-5` to attack rolls and `+10` to damage rolls for *Great Weapon Master* and *Sharpshooter*.
  * **Off-Hand Bonus Attack (`[ 🗡️ Off-Hand ]`)**: Dedicated Two-Weapon Fighting button that omits positive ability modifiers from damage unless the character possesses the *Two-Weapon Fighting* style.
* **Zero-HP Survival & Dice Manipulation Traits (RAW 5e)**:
  * **Relentless Endurance (Half-Orc) & Death Ward**: Automatically prevents dropping to `0 HP` (leaving the target at `1 HP` instead) when not killed outright, consuming the trait/ward.
  * **Halfling Luck (*Fortunato*)**: Automatically rerolls natural `1`s on `d20` attack rolls, ability checks, and saving throws (`reroll_ones_d20=True`).
  * **Great Weapon Fighting (*Combattere con Armi Possenti*)**: Automatically rerolls `1`s and `2`s on damage dice for two-handed/versatile melee weapons (`gwf_reroll=True`).
  * **Divination Wizard Portent (*Portento*) & Lucky Feat (*Fortunato*)**: Automatic Long Rest roll of `2d20` (`3d20` at level 14) Portent dice and `3` Luck Points, spendable with 1 click from the Character Sheet header.
* **Paladin Divine Smite (*Punizione Divina* - PHB p. 85)**:
  * Dedicated spell slot level selector dropdown (1st–5th level) in the weapon combat interface before rolling an attack.
  * On a melee hit, consumes the chosen slot to deal `+2d8` radiant damage for a 1st-level slot plus `+1d8` per level above 1st (max `5d8`).
  * Additional `+1d8` radiant damage against **Undead** and **Fiends** (max `6d8`).
  * Automatically doubles all Divine Smite dice on a Critical Hit (`4d8`–`12d8`).
* **Monk Stunning Strike (PHB p. 79) & Battle Master Superiority Dice (PHB p. 73)**:
  * **Stunning Strike**: Quick checkbox in the weapon toolbar to spend 1 Ki point on a melee weapon hit, forcing the target to succeed on a Constitution saving throw vs Ki DC ($8 + \text{PB} + \text{WIS mod}$) or become *Stunned* until the end of the monk's next turn.
  * **Superiority Dice & Maneuvers**: Dedicated pool tracking (`d8`, `d10`, `d12`), 1-click expenditure button with chat broadcasting, and automatic restoration on both Short and Long Rests.
* **Improved Critical (Champion 19-20 / 18-20) & Brutal Critical / Savage Attacks (PHB p. 49, 72, 73)**:
  * **Champion Fighter Improved Critical**: Automatic critical hit detection on 19–20 at level 3 and 18–20 at level 15.
  * **Barbarian Brutal Critical & Half-Orc Savage Attacks**: Automatically appends 1, 2, or 3 extra weapon damage dice on melee critical hits.
* **Turn Economy Extra Attack Tracking (PHB p. 72, 79, 85, 91)**:
  * Automatically recognizes extra attacks per Action by class and level (up to 4 attacks for 20th-level Fighters).
  * Scales remaining attack counters during the active turn before consuming the full turn Action.
* **Monster Recharge Abilities (MM p. 11), Ongoing Damage & Regeneration**:
  * **Automatic Turn-Start Recharge Rolls**: Rolls `1d6` at the start of a monster's turn for threshold-based powers (e.g., Dragon Breath *Recharge 5-6* or *Recharge 6*) with public chat announcements.
  * **Ongoing Damage & Regeneration**: Automatic start-of-turn persistent damage ticks and monster regeneration (e.g., Troll 10 HP, Vampire 20 HP) with intelligent fire/acid damage suppression.

### 🧙‍♂️ Character Creation, Sheet & Progression
* **Baldur's Gate Styled Wizard with Master-Detail Compendiums**:
  * **Master-Detail Races Compendium (9 Core 5e Races)**: Accessible via the `[ 📊 Tabella Comparativa ]` button in Step 1 of the Creation Wizard:
    * **Live Search & Quick Filter Pills**: Real-time search across any trait, stat, or class plus filter buttons (`[Tutte (9)]`, `[🛡️ Resistenze]`, `[👁️ Scurovisione]`, `[🏃 Taglia Piccola]`, `[⚔️ Mischia / Forza]`, `[✨ Magiche / Carisma]`).
    * **Master-Detail Split-View Layout**: Left comparative table (6 columns: Race with icon, Stat Bonuses, Key Traits, Damage Resistances & Defenses, Size/Speed, Recommended Classes) with bidirectional scrolling, and right reactive preview card.
    * **Authentic 5e Rules & Lore**: Comprehensive defensive traits (Hellish Fire Resistance, Dwarven Resilience vs Poison, Fey Ancestry with Sleep Immunity, Gnome Cunning vs Mental Magic, Relentless Endurance at 1 HP, Lucky), Class Synergies, Lifespan, full mechanical trait descriptions, and subraces with double-click selection.
  * **Classes Comparison Compendium (12 Core 5e Classes)**: Accessible in Step 2 with category filters (`[All]`, `[Martial]`, `[Spellcaster]`, `[Hybrid]`, `[Expert]`), Hit Dice (d6–d12), Primary Abilities, Saving Throws, Party Role, Quick Build recommendations, starting equipment preview, and subclasses.
  * **Assisted Level-Up & Multiclassing (PHB Ch. 6)**: Automatic retrieval of class features, hit dice, and spell slot progressions from the 5e SRD compendium, including Artificer (slots from 1st level) and 3rd-Casters (Eldritch Knight / Arcane Trickster starting at 3rd level). Full **Multiclassing** support with class selector on Level-Up, ability score prerequisite validation (minimum 13 in primary stats of current and target classes), and automatic **Multiclass Spellcaster Slot Table** calculation alongside Warlock *Pact Magic*. Enforces strict ASI ability score capping at 20, duplicate ability prevention, and automatic class feature synchronization into `features_list`.
* **Automatic Magic Item Modifiers & Charges (`common/item_modifiers.py` & DMG p. 141)**:
  * **Real-Time Equipment & Attunement Calculation**: Automatically computes and applies bonuses from equipped and attuned magic items to AC (magic armor/shields `+1/+2/+3`, *Bracers of Defense*, *Cloak/Ring of Protection*, *Robe of the Archmagi*, *Staff of Power*), ability score overrides (*Amulet of Health* CON 19, *Headband of Intellect* INT 19, *Gauntlets of Ogre Power* STR 19, *Belt of Giant Strength* STR 21–29), spell save DC and spell attack rolls (*Rod of the Pact Keeper*, *Wand of the War Mage*), saving throws, and movement speed (*Boots of Speed*, *Boots of Striding and Springing*).
  * **Magic Item Charges & Dawn Recharge**: Tracks item charges (`charges_current` / `charges_max`) directly in the inventory with 1-click expenditure (`⚡ Use 1 Charge`), automatic **DMG p. 141 `1d20` check** when spending the last charge, and automatic dawn recharge dice (e.g., `1d6+4`) on a Long Rest.
* **Automatic Upcast Formula Scaling & Ritual Casting (PHB p. 201-202)**:
  * **Upcast Dice Scaling**: Casting a spell using a higher-level slot automatically scales its damage/healing dice formula (`+1dX` per slot level above base).
  * **Ritual Casting (`🕯️ Cast as Ritual`)**: Spells with the Ritual tag can be cast by adding `+10 minutes` to casting time **without expending any spell slot**.
* **Character Avatar & Automatic Tactical Map Token**:
  * Players (and DMs for NPCs and monsters) can upload a portrait for their character.
  * The uploaded portrait automatically becomes the **tactical circular token on the map canvas** with high-definition antialiased rendering, faction/class color ring, and dynamic scale based on Creature Size (Tiny to Gargantuan).
* **Anti-Cheat DM Approval Rules & Sheet Integrity (Online & Offline)**:
  * **Restricted Self-Addition/Removal from SRD**: Players cannot arbitrarily add or remove items or spells from their inventory or spellbook via the SRD browser without DM authorization.
  * This rule strictly applies **both during live multiplayer sessions and offline during character management**, safeguarding sheet integrity.
  * **Markdown Journal & Notes with DM Validation**: Native visual rendering for Markdown-formatted text (`**bold**`, `*italics*`, bullet lists, headers) and DM approval requirement for saving campaign chronicle notes.
  * **Organized Traits & Features View**: Clean separation between innate biological racial traits, active class features, and spendable resources.
* **Inventory, Currencies, Containers & Spendable Consumables**:
  * **Currency Sync & Correct Weight**: Dynamic, true-to-life inventory weight calculation including RAW coin weight ($50\text{ coins} = 1\text{ lb}$) with bidirectional synchronization between item lists and the top currency table (`CP`, `SP`, `EP`, `GP`, `PP`).
  * **Convenient Container Management**: Fast assignment to `🎒 Backpack`, `⚔️ Equipped`, `🔮 Bag of Holding`, `✨ Handy Haversack`, or `🐴 Mount`, with tare vs contents weight tracking.
  * **Spendable Consumables**: Quick `[-1]` / `[+1]` buttons directly on the inventory row for ammunition (arrows, bolts), rations, torches, and potions to spend resources on the fly, with instant HP and server synchronization on healing potion consumption.
* **Short Rest Hit Dice Spending (RAW PHB p. 186)**:
  * Interactive modal `ShortRestDialog` featuring current/max HP, progress health bar, and remaining Hit Dice count.
  * Single-click button to **spend 1 Hit Die at a time** ($1\text{dY} + \text{CON Mod}$, min 1 healed), instantly updating sheet and chat log.
  * "Spend All" button to spend all available dice or finish rest.
  * Long Rest automatically restores full HP and regains half of the character's total Hit Dice ($\max(1, \lfloor\text{Total}/2\rfloor)$).
* **Special Class Resources System (RAW 5e)**:
  * Dynamic tracking and Short/Long Rest replenishment of Ki Points, Rage charges, Bardic Inspiration, Wild Shape uses, Channel Divinity, Action Surge, and Second Wind.
  * **Druid Wild Shape (*Forma Selvatica* - PHB p. 66)**: Dedicated transformation modal with beast presets (Wolf, Brown Bear, Boar, Hawk, or custom beasts). Grants a separate temporary beast HP pool (`beast_hp`), AC, speed, and beast physical stats. Incoming damage is absorbed first by the beast form; reaching 0 beast HP reverts the shape and carries any excess damage over to the Druid's normal HP, avoiding unconsciousness unless the carryover damage drops the Druid's true HP to 0.
  * **Sorcerer Flexible Casting & Metamagic (PHB p. 101)**: Interactive `✨ Font of Magic` dialog for bidirectional conversion between spell slots and Sorcery Points (SP) using official RAW costs (1st=2, 2nd=3, 3rd=5, 4th=6, 5th=7 SP), alongside Metamagic feature costs and Long Rest replenishment.
  * **Arcane Recovery (*Recupero Arcano* - PHB p. 115)**: Integrated Short Rest button for Wizards and Circle of the Land Druids allowing recovery of expended spell slots with combined level up to $\lceil \text{Level}/2 \rceil$ (max 5th-level slot) once per day, resetting on a Long Rest.
  * **Bard Jack of All Trades (*Tuttofare* - PHB p. 54)**: Automatically adds half Proficiency Bonus rounded down ($+\lfloor\text{PB}/2\rfloor$) to all non-proficient ability checks and Initiative rolls for Bards of 2nd level or higher.
  * **Rogue Reliable Talent (*Talento Affidabile* - PHB p. 96)**: For Rogues of 11th level or higher, any d20 roll of 9 or lower on proficient skill checks is automatically treated as a 10 before applying modifiers.
  * **Cantrip Damage Scaling (PHB p. 201)**: Automatic multiplier scaling for damaging cantrips based on total character level (1 die at levels 1–4, 2 dice at levels 5–10, 3 dice at levels 11–16, 4 dice at levels 17+).
  * **Prepared Spells Count Validation (PHB p. 201)**: Calculates and displays the maximum prepared spells limit ($\text{Level} + \text{Spellcasting Mod}$) for Cleric, Druid, Wizard, Paladin, and Artificer, while keeping Spells Known classes distinct.
* **Hero Summary Card & Interactive Character Sheet**:
  * Always-visible sidebar summary card with responsive HP bar, AC, effective Speed (`ft` or `m`), Initiative, light toggle `[ 🕯️ ]`, companion manager `[ 🐾 ]`, and quick `[ 🎒 ]` button to drop backpack.
  * Full tabbed sheet: **Combat**, **Stats & Skills** (with Proficiency & Expertise $2\times\text{PB}$), **Weapons & Attacks**, **Inventory & Encumbrance** ($\text{STR} \times 15\text{ lbs}$), **Spellbook & Spell Slots (1–9)** with **Spell Upcasting** modal, **Features & Journal**.
* **Familiars, Beast Companions & Summoned Creatures (5e RAW)**:
  * **1-Click HUD Companion Manager `[ 🐾 ]`**: Dedicated modal dialog on the Hero Summary Card to summon and manage familiars, ranger beast companions, and conjured summons.
  * **Familiars (Find Familiar & Pact of the Chain)**: 10 official forms (Owl with Flyby and 120 ft Darkvision, Bat with 60 ft Blindsight, Cat, Hawk, Raven, Snake, Toad, Spider, Imp, Pseudodragon). Strict 5e RAW validation: standard familiars cannot make attacks directly; dismiss/recall to a pocket dimension within 30 ft, shared senses up to 100 ft, and Touch Spell delivery using the familiar's Reaction.
  * **Ranger Beast Companions (Beast Master / Tasha's Primal Companion)**: Automated 5e stat scaling: base AC $+ \text{PB}$, Max HP $\max(\text{Base HP}, 4 \times \text{Ranger Level})$, attack hit bonus and damage increased by Ranger's PB.
  * **Summoned Creatures**: Skeletons, Zombies, Conjured Wolves, and Fey Spirits linked to caster concentration (dissolving immediately when concentration breaks, leaving behind no corpses or loot chests).
* **5e Backpacks, Containers & Variant Encumbrance (RAW PHB p. 143, 176, 190)**:
  * **Per-Item Location / Compartment**: Assign items to `🎒 Backpack`, `⚔️ Equipped / On Person`, `🔮 Bag of Holding` (500 lbs capacity, internal weight does not burden character), `✨ Heward's Handy Haversack` (120 lbs capacity, 5 lbs bag weight), or `🐴 Saddlebag / Mount`.
  * **Tactical "Drop Backpack" Action**: 1-click quick toggle (`[ 🎒 Drop Backpack ]` $\leftrightarrow$ `[ 🎒 Pick Up Backpack ]`) as a free Object Interaction; instantly excludes backpack gear weight from carried load, announcing the action to table chat and restoring full combat speed.
  * **5e Variant: Encumbrance Rule**: Full Strength-based thresholds ($\text{STR} \times 5$, $\text{STR} \times 10$, $\text{STR} \times 15$), RAW coin weight (50 coins = 1 lb), and dynamic penalties: *Normal*, *Encumbered* (-10 ft / -3 m speed), *Heavily Encumbered* (-20 ft / -6 m speed, Disadvantage on STR/DEX/CON attack rolls, checks, and saves), and *Overloaded* (speed drops to 0).
* **Character Sheet Export (Official D&D 5e PDF & JSON Data)**: Dedicated modal dialog to choose between **Official PDF** (prompts for the blank 3-page D&D 5e PDF template in input, generating a fully filled sheet ready for print or sharing) and **JSON** (full raw backup for campaign import/export).
* **Peer-to-Peer Trading & Macro Hotbar**: Secure direct item/gold transfers between allies with atomic slot clearing preventing item duplication, and a 10-slot customizable quick macro bar supporting `/roll` and `/r` dice formulas.

### 📜 Dungeon Master Operations Suite
* **Live DMG p. 82 Encounter Balancer**: Real-time evaluation of encounter difficulty (**Trivial**, **Easy**, **Medium**, **Hard**, **Deadly**) with monster count XP multipliers.
* **Campaigns, Scenes & Starter Pack Manager**: Prepare acts, scenes linked to maps/monsters for 1-click deployment, and configure starting equipment automatically granted to new PCs.
* **Session Log / Chronicle Export**: Export complete session logs (rolls, tactical actions, chat, whispers) to Markdown (`.md`) or HTML from `File -> Export Session Log`.
* **Shared Quest Log & Document Handouts**:
  * Quest tracking (`Library ➔ Quest Log`) synchronized across all players with objective descriptions, quest givers, rewards, and completion status.
  * Parchment handouts and illustrations broadcast directly to all connected players with a parchment viewer dialog.
* **Procedural Generators**: 5e Loot Generator and Quick NPC Generator.
* **Compendium & SRD Split View and Authentic 5e Statblock**:
  * **Master-Detail Split View Interface**: Interactive two-pane layout (`server/compendium_ui.py`) with a searchable/filterable list on the left and full 5e statblock preview on the right, equipped with contextual primary action buttons (*Spawn Monster on Map*, *Add to Spellbook*, *Equip Item*).
  * **5e Statblock Component (`components/statblock_view.py`)**: High-fidelity Dark Fantasy rendering complete with badges for Armor Class, Hit Points, and Speed, 6 ability score table with real-time calculated modifiers, saving throws, skills, senses, languages, Challenge Rating (CR), traits, highlighted action dice expressions, reactions, and legendary actions.
  * **Multi-Criteria Fast Filters**: Toggle buttons for Challenge Rating tiers (All, CR 0–1/2, 1–4, 5–9, 10–14, 15–19, 20+), Creature Type (All, Dragon, Undead, Humanoid, Beast, Aberration, Construct, Fey, Monstrosity, Giant, Celestial, Fiend...), Magic Item Rarity (Common, Uncommon, Rare, Very Rare, Legendary), and Spell Schools.
  * **Deterministic AC & Speed Normalization (No raw `[{}]`)**: Robust normalization parsing complex armors (e.g., natural armor, shield) and secondary movement speeds (fly, swim, burrow, climb), guaranteeing clean statblocks across both official SRD and PDF-extracted entries.
  * **Mini-Statblock in DM Bestiary Panel (`server/dm_bestiary_panel.py`)**: CR and creature type fast filters with a compact visual statblock card in the DM sidebar and 2-click instant spawning.
* **Offline PDF Rulebooks & Command Palette (`Ctrl+K`)**: Instant search across indexed official 5e PDF rulebooks, rules, monsters, spells, and map tokens.
* **Native 3D Polyhedral Dice Engine on Canvas**: Zero-dependency vector 3D polyhedral dice renderer (`d4`, `d6`, `d8`, `d10`, `d12`, `d20`, `d100`) directly on the tactical map canvas with Lambertian directional shading, dynamic specular gleams, contact table shadows, kinematic ballistic physics, and smooth quaternion slerp alignment on the rolled face. Features glorious golden celebratory auras for Natural 20s, crimson abyss effects for Natural 1s, side-by-side advantage/disadvantage rolls with automatic dimming of discarded dice, and synthesized micro-impact clack audio effects.
* **Hex-Crawl Travel Engine, Campsite & Biome Encounters (5e RAW)**: 8 official 5e biomes (Forest, Plains, Swamp, Mountain, Desert, Underdark, Coast, Tundra) with Survival navigation DCs and foraging, travel paces (Slow with Stealth and +5 PP, Normal, Fast with -5 PP), automated tracking of miles traveled and forced march Constitution saves. Biome encounter generator (Combat with 1-click monster deployment on tactical map, Social, Discoveries, Environmental hazards) and 4-shift night camp management with darkness PP checks, Elf Trance support, and night ambush simulation.
* **Fantasy Calendar, Weather & Merchant Shops**: Interactive fantasy calendar, dynamic weather synchronized with map VTT canvas, and merchant shop emporiums.
* **Soundboard & Integrated UDP Voice Chat**: Low-latency voice streaming with Mute/Deafen controls (`[ 🎤 ]` / `[ 🎧 ]`), resilient Windows UDP socket handling (`SIO_UDP_CONNRESET`) preventing ICMP crashes on client disconnects, and synchronized audio soundboard.

### 🎲 Campaign Management Styles: DM Agency vs Automation (5e RAW)
The DM can adjust the automation level in real time from **Tools ➔ ⚙️ Campaign Management Style (Automations)...** or by clicking the status pill on the map header (`🎲 Table`, `⚖️ Hybrid`, `⚡ Full Auto`):
* **🎲 Traditional Tabletop (Pen & Paper / RAW DM Control)**: Authentic tabletop pen-and-paper experience. Critical sheet alterations never occur without DM oversight: direct and AoE damage require DM validation, door lockpicking leaves room for narrative consequences, movement does not enforce artificial walls, and concentration breakage or death/KO are adjudicated by the DM.
* **⚖️ Assisted Hybrid (Recommended for Fluid Sessions)**: The digital assistant handles complex 5e bookkeeping (resistances, covers, visibility, conditions, DCs), while providing the DM with 1-click floating action cards (`[Full]`, `[Half]`, `[Custom]`, `[Cancel]`) to effortlessly confirm or modulate damage.
* **⚡ Full Automation (Fast Tactical / CRPG Style)**: Direct instant HP deductions, doors unlock immediately upon passing DC, strict combat turn locking, and instantaneous reaction/save prompts.
* **Granular Coverage Across All Mechanics**:
  * **⚔️ Combat & Damage**: Direct attack damage, AoE spell/save damage, 2d20 advantage/disadvantage auto-calculation, reaction prompts (Opportunity Attacks, Shield, Uncanny Dodge), concentration constitution saves, 0 HP / massive instant death / Relentless Rage & Non-Lethal KO handling, Surprise Round 1 blocking, Underwater combat & suffocation, Mounted sync, and **Selectable Automatic Experience Point (XP) Distribution** at combat end with CR calculation and level-up notifications (PHB p. 15 / DMG p. 82).
  * **🛡️ Complete PHB Class Capstones, Subclasses, Feats & Equipment**: Full server-side enforcement for PHB base classes & subclasses (*Reckless Attack*, *Danger Sense*, *Bear Totem Spirit*, *Persistent Rage*, *Primal Champion*, *Bardic Inspiration*, *Song of Rest*, *Turn/Destroy Undead*, *Divine Intervention*, *Destructive Wrath*, *Guided Strike*, *Indomitable*, *Survivor*, *Battle Master Maneuvers*, *Colossus Slayer*, *Cunning Action & Hide*, *Slippery Mind*, *Ki & Diamond Soul*, *Lay on Hands*, *Aura of Courage/Warding*, *Improved Divine Smite*, *Arcane Ward*, *Sculpt Spells*, Warlock Short-Rest Pact Magic separation, *Dark One's Blessing*, *Mystic Arcanum*, *Agonizing/Repelling Blast*), full PHB Feats (*Sentinel*, *Polearm Master*, *War Caster*, *Heavy Armor Master*, *Tough*, *Alert*, *Lucky*, *Defensive Duelist*, *Savage Attacker*, *Elemental Adept*, *Crossbow Expert*, *Spell Sniper*, *Healer*, *Inspiring Leader*), Armor Non-Proficiency penalties, Short Rest Attunement (`<= 3` / Artificer scaling, prerequisites, anti-duplicate), magic ammo stacking, and Downtime & Lifestyle expenses (`server/rules/downtime.py`).
  * **🧙‍♂️ Subclasses, Races, TCE Custom Origin & Feats (`common/subclass_and_race_rules.py` & `common/spell_effects_engine.py`)**: Full server runtime for all PHB/XGtE/TCE subclass powers (*Berserker*, *Zealot*, *Lore/Valor*, *Gloom Stalker*, *Swashbuckler*, *Assassin*, *Divination/Evocation/Illusion/Necromancy/War Magic*, *Archfey/GOO/Hexblade*, *Open Hand/Shadow*, *Flash of Genius*), Metamagic (8 options) & d100 Wild Magic Surge, TCE Customizing Your Origin, Racial Traits (*Tortle* AC 17, *Powerful Build* 2x carry, *Halfling Nimbleness*, *Brave/Gnome Cunning/Fey Ancestry/Magic Resistance*), and Feats (*Observant* +5 PP, *Elven Accuracy* 3d20, *Crusher/Piercer/Slasher*, *Mobile*, *Defensive Duelist*, XGtE Tool-Skill Synergies).
  * **🐉 Monster Manual Boss & Trait Engine (`server/dm_monster_engine.py`)**: Lair Actions at Initiative count 20 (losing ties, anti-repeat tracking) & Regional Effects, Incapacitated guard for Legendary Actions, interactive DM Legendary Resistance confirmation prompt (`RESOLVE_LEGENDARY_RESISTANCE_REQUEST`), Mythic Boss Phase 2 Awakening, Innate & Slot Monster Spellcasting parser/UI, **Multiattack Parser & 1-Click Executor**, **Undead Fortitude** (except Radiant/Crit), **Life Drain** (Max HP reduction), **Strength Drain** (kills at STR <= 0), **Rust/Corrode Metal**, **Beholder Antimagic Cone & 3 Random Eye Rays**, **Petrifying Gaze** turn-start saves (unless averting eyes), Swarm traits, Incorporeal Movement, Shapechanger Polymorph immunity, Damage Transfer, Death Burst, 2-stage Petrification, Spider Climb, Water Breathing, Pack Tactics, Magic Resistance, Flyby, Charge/Pounce, Frightful Presence, Swallow/Regurgitation, and Ooze Split.
  * **📕 Selectable DMG, XGtE & TCE Optional Rules & Generators (`server/dm_dmg_systems.py`)**: 30 independently toggleable options in **DM Automation Settings** (`opt_cleaving`, `opt_massive_damage`, `opt_lingering_injuries`, `opt_madness`, `opt_rest_variant` Standard/Epic Heroism/Gritty Realism, `opt_dmg_maneuvers`, `opt_spell_points`, `opt_hunger_thirst_weather`, `opt_facing`, `opt_init_variant` Standard/Side/Speed Factor, `opt_morale`, `opt_hero_points`, `opt_honor_sanity`, `opt_fear_horror`, `opt_marking`, `opt_climb_bigger`, `opt_hitting_cover`, `opt_healing_surges`, `opt_slow_natural_healing`, `opt_falling_xge_tce`, `opt_armor_sleep_xge`, `opt_legendary_res_prompt`, `opt_wild_magic_surge`, `opt_tasha_custom_origin`, `opt_mob_attacks`, `opt_scroll_mishap`, `opt_potion_miscibility`, `opt_social_loyalty`, `opt_naval_vehicles`, `opt_xgte_downtime_complications`), plus Tab 5 DMG Calculators (Monster CR DMG p. 274, Mob Attacks p. 250, Potion Miscibility & Spell Scroll Mishaps p. 140, Social Attitudes & Loyalty 0–20, Naval Vehicles Hull/Sails/Helm & Damage Threshold p. 119, Wilderness Navigation/Foraging/Hazards), complete XGtE Downtime activities (Magic Item Crafting/Buying/Selling, Pit Fighting, Religious Service, 10% Complications), party-size encounter multipliers, Treasure Tables C/D/E & CR 17+ Art Objects, Random Dungeon & Settlement generators (`server/dm_generators.py`), Complex Traps (Init 20/10), Siege Equipment, Sentient Items & Ego Conflict, Artifact Properties, Poison Harvesting, TCE Sidekicks, Renown/Piety, Bastions, Cursed Items, Poisons/Diseases, Objects/Damage Threshold, and Chases (`Tools ➔ 📕 5e Rules Tools`).
  * **🗺️ Map & Movement**: Strict combat turn enforcement, speed limit & difficult terrain blocking, automatic door DC resolution, and dynamic Fog of War auto-exploration.
  * **⛺ Rest & Resources**: Instant rest recovery (HP, Hit Dice, Spell Slots) vs DM approval with random encounter checks.

---

## 🚀 Getting Started

### 📦 Download Pre-Built Executables (Windows & Linux)
You can download ready-to-run standalone packages directly from the [GitHub Releases](https://github.com/Gaian-pixel/DndOmniCompanion/releases) section:
* **Windows (64-bit)**: Download `DndOmniCompanion-v*-win64.zip`, extract anywhere and launch `DndOmniCompanion.exe`.
* **Linux (x86_64)**: Download `DndOmniCompanion-v*-linux-x64.tar.gz`, extract anywhere and run `./run.sh` (or `./DndOmniCompanion`).

---

### 💻 Running from Source

#### Prerequisites
* **Python 3.9 or higher** (compatible up to Python 3.14)
* On Linux, ensure Tkinter and audio development libraries are installed:
  ```bash
  sudo apt-get install python3-tk libportaudio2 libsndfile1
  ```
* Install Python dependencies:
  ```bash
  pip install -r requirements.txt
  ```

#### Launching the Application
Run the unified launcher from the project root:
* **Windows**:
  ```bash
  python main.py
  ```
* **Linux**:
  ```bash
  chmod +x run_linux.sh
  ./run_linux.sh
  # or: python3 main.py
  ```
From the startup launcher choose:
1. **Dungeon Master**: Starts the TCP server (`5000`) and UDP Voice server (`53912`) and opens the DM Dashboard (with campaign, campaign editor, or quick session).
2. **Player**:
   * **👤 Character Manager (Offline)**: Create, view, duplicate, delete and export character sheets (Official PDF / JSON backup) completely offline without needing a server connection.
   * **✨ Create Character (Wizard)**: Launch the Baldur's Gate 3 inspired step-by-step Level 1 character creation wizard directly.
   * **🛡️ Join Game**: Opens the server selection modal (with recent IP history and quick local preset `🖥️ Local (127.0.0.1)`) and character selection to connect directly to the session.

---

## 🎮 Quick Controls & Shortcuts

### Map Canvas Controls & Keyboard Shortcuts
| Input / Tool | Action |
|---|---|
| **`C`** | Toggle **Character Sheet** (Center Overlay / Re-dock) |
| **`Esc`** | Close Character Sheet or active Overlay |
| **`F11`** | Toggle **Fullscreen** mode |
| **Right-Click / Middle-Click + Drag** | Pan the map viewport |
| **Mouse Wheel Up / Down** | Zoom in / out centered on cursor |
| **Left-Click on Hex / Drag Token** | Move active token along valid hex paths |
| **Middle-Click on Hex** (or `[ 📍 ]`) | Send animated **Ping** visible to all players |
| **`[ 📏 ]` Tool + Drag** | Measure distance in hexes, `ft`/`m` or `mi`/`km` + travel time |
| **`[ 💥 ]` Tool + Click** | Place Area of Effect template (Sphere, Cone, Line) |
| **`[ 👆 ]` Tool** | Select / Center camera on active token |
| **`Ctrl + K`** | Open **Quick Command Palette** (universal search & dice roller) |

### Chat Commands
| Command | Description | Example |
|---|---|---|
| `/roll <formula>` or `/r <formula>` | Roll dice with mathematical expressions | `/roll 1d20+5`, `/r 8d6+3` |
| `/w <name> <msg>` | Send private whisper to a player or DM | `/w Gildor Watch out for the trap` |
| `/whisper <name> <msg>` | Alias for private whisper | `/whisper DM I check the chest` |
| `/sussurra <name> <msg>` | Italian alias for private whisper | `/sussurra Elidor I've got you covered` |
| `/manuale <term>` or `/rule <term>` | Search indexed 5e PDF rulebooks | `/manuale fireball`, `/rule stealth` |
| `/broll <formula>` or `/gmroll <formula>` | Secret roll visible only to the Dungeon Master | `/broll 1d20+5 stealth` |
| `/tsmorte`, `/deathsave`, `/ds` | Roll a 5e Death Saving Throw | `/ds` |
| `/vision <name> <radius_hex>` | *(DM only)* Set token vision radius | `/vision Gildor 12` |

---

## 📁 Repository Structure

```text
DndOmniCompanion/
├── client/                         # Player VTT Client, Character Sheet UI & Voice Client
│   ├── client.py                   # Main Player GUI, HUDs, and Turn Economy
│   ├── character_manager_ui.py     # Standalone Offline Character Manager
│   ├── character_sheet_ui.py       # Interactive 5e Character Sheet coordinator
│   ├── sheet_panels/               # Modular Character Sheet tab panels
│   │   ├── combat_panel.py         # Weapons, Power Attack (-5/+10) & Off-Hand TWF
│   │   ├── spells_panel.py         # Spellbook, Upcast formula scaling & Ritual casting
│   │   ├── inventory_panel.py      # Inventory, attunement, magic item charges & containers
│   │   ├── stats_panel.py          # Ability scores, saving throws & 18 skills
│   │   ├── features_panel.py       # Racial traits, class features & special resources
│   │   └── notes_panel.py          # Markdown campaign journal & personal notes
│   ├── character_manager.py        # Character persistence, multiclassing & rest logic
│   ├── character_creation_wizard.py# Level 1 Character Creation Wizard
│   ├── progression_ui.py           # Level-Up Wizard, Multiclassing & SRD integration
│   ├── pdf_sheet_generator.py      # Official 3-page 5e PDF character sheet generator
│   ├── login_ui.py                 # Character selection & server connection dialog
│   ├── manuals_ui.py               # Client-side rulebook & compendium browser
│   ├── network.py                  # Client TCP socket networking
│   ├── network_handlers.py         # ClientGUI network handler, audio cache & asset cache mixin
│   └── voice_client.py             # UDP real-time voice streamer
├── server/                         # DM Server, 5e Rules Engine, DM GUI & Voice Host
│   ├── server.py                   # Multi-client TCP game server
│   ├── dm_gui.py                   # Main Dungeon Master dashboard
│   ├── dm_campaign_session_mixin.py# DM campaign lifecycle, session save/load & approval mixin
│   ├── dm_automation_panel.py      # Campaign Conduction Panel (3 styles) & DM Pending Actions Dock
│   ├── dm_travel_dialog.py         # Overland Travel, Marching Order & Rations Dialog
│   ├── dm_entity_dialogs.py        # Token Sizing, Magical Auras & Entity Config Dialogs
│   ├── commands.py                 # Central network packet dispatcher
│   ├── dm_dialogs.py               # DM dialogs (Handouts, Custom NPC, Sheet Viewer, Starter Kit)
│   ├── dm_generators.py            # Procedural 5e Loot & NPC generators
│   ├── campaign_editor_ui.py       # Campaign, Act, Scene & Encounter editor
│   ├── encounter_builder_ui.py     # Encounter builder & balancer UI
│   ├── map_editor.py               # Map Editor (walls, lights, traps, portals, scale)
│   ├── map_downloader.py           # Preset map downloader
│   ├── compendium_ui.py            # Compendium & SRD interface
│   ├── voice_server.py             # UDP voice broadcast server
│   └── rules/                      # Modular D&D 5e rules engine
│       ├── combat.py               # Initiative, attacks, auras, reactions, Ready action, cover
│       ├── movement.py             # Hex movement, FoW, traps, teleports
│       ├── character.py            # Damage, temp HP, death saves, concentration, rests
│       ├── chat.py                 # Chat routing, dice rolls, 1d20 criticals, whispers, manual lookup
│       ├── inventory.py            # P2P trading, shops, currency, DM approval
│       ├── map_interaction.py      # Pings, ruler, AoE, doors, map interactions
│       └── audio.py                # Audio broadcast & soundboard management
├── common/                         # Shared protocols, hex math & i18n
│   ├── game_state.py               # Central GameState and Player models
│   ├── character_schema.py         # Character schema, Multiclassing & Spell Slot tables
│   ├── item_modifiers.py           # Automatic magic item modifiers, charges & DMG p. 141 recharge
│   ├── protocol.py                 # Network JSON packet builders
│   ├── network_utils.py            # Length-prefixed TCP socket framing
│   ├── hex_utils.py                # Cubic hex geometry, LoS, cones, lines, spheres
│   ├── dice.py                     # Dice roller, Nat 20/1, Halfling Luck & GWF rerolls
│   ├── i18n.py                     # Live IT/EN translations, Imperial/Metric units & map scales
│   ├── encounter_calc.py           # DMG p. 82 encounter difficulty calculator
│   ├── pdf_manuals_indexer.py      # Offline PDF rulebook indexer & search engine
│   ├── campaign.py                 # Campaign, scene & encounter data models
│   ├── starter_equipment.py        # Configurable campaign starter kit
│   └── theme.py                    # Dark Fantasy color palette and UI styles
├── components/                     # Shared Tkinter/ttkbootstrap custom widgets
│   ├── ui_components.py            # HexMapCanvas, HUDs, Ruler, ToolTip, Toast, Command Palette
│   ├── statblock_view.py           # Authentic 5e Statblock card for monsters, spells, and magic items
│   ├── calendar_ui.py              # Fantasy calendar and dynamic weather
│   ├── quest_ui.py                 # Quest Log interface
│   └── shop_ui.py                  # Merchant & Shop interface
├── docs/                           # User and technical documentation (EN + IT)
│   ├── USER_GUIDE.md               # Complete User Guide (English)
│   ├── GUIDA_ALL_UTILIZZO.md       # Manuale completo all'utilizzo (Italiano)
│   ├── OPERATIONAL_GUIDE.md        # System & Operational Manual (English)
│   ├── GUIDA_OPERATIVA.md          # Manuale operativo e architettura (Italiano)
│   └── UX_AUDIT.md                 # Phase 4.5 .. Phase 8 UX audit, live multi-res Tkinter measurements & remediation log
├── tests/                          # Automated testing suite (772 passing tests across 83 modules)
│   ├── test_gameplay_integration_e2e.py # Phase 3..5 gameplay integration, UX, Workflows A-D & real loopback TCP E2E suite
│   ├── test_phase5b_scenarios_e2e.py # Phase 5B realistic E2E acceptance Scenarios A-E (UI login/combat/rest/FoW/reconnect)
│   ├── test_phase5c_vtt_e2e.py     # Phase 5C reaction prompts, unified saves, multiattack parity, secrecy & shop stock E2E suite
│   ├── test_phase6_release_readiness.py # Phase 6 build --dry-run, v0.5.0->v0.6.0 migration, 14/14 maturity & Zero-AI checks
│   ├── test_phase7_authority_secrecy_sync.py # Phase 7 server authority, secrecy, locks & UDP keepalive tests
│   ├── test_phase7_battlemap_fow_editor.py   # Phase 7 Player Display, door/light FoW secrecy, geometry & Map Editor tests
│   ├── test_phase7_rules_concentration_saves.py # Phase 7 5e 2014 concentration, saves, Wild Shape/Rage & death saves tests
│   ├── test_phase7_combat_subclasses_monsters.py # Phase 7 combat attacks, subclasses/rests & monster Multiattack parity tests
│   ├── test_phase7_ux_sync_i18n.py           # Phase 7 Short Rest, sheet sync, Tk Spinbox guards, palette & IT/EN i18n tests
│   ├── test_phase8_canvas_hud_interactions.py # Phase 8 HexMapCanvas drag/modifiers, CommandPalette, Toast/ToolTip & 3D dice GUI tests
│   ├── test_phase8_player_hud_combat_gui.py   # Phase 8 real loopback ClientGUI HUD, FIFO combat prompts & Save/Init tests
│   ├── test_phase8_sheet_shop_quest_gui.py    # Phase 8 CharacterSheet, Shop, Quest & Level-Up loopback sync GUI tests
│   ├── test_phase8_dm_studio_editor_gui.py    # Phase 8 DM_GUI 720p layout, EncounterBuilder, hybrid reactions & MapEditor tests
│   ├── test_phb_dmg_mm_complete.py # Complete PHB/DMG/MM class powers, feats, monster traits & selectable DMG rules
│   ├── test_raw_5e_advanced_features.py # Smite, Wild Shape, Font of Magic, Arcane Recovery, Reliable Talent, Auto XP
│   ├── simulate_4player_campaign.py# Live 4-player + DM campaign simulation (11 phases)
│   ├── simulate_game_session.py    # End-to-end multiplayer simulation (53 phases)
│   ├── test_missing_5e_features.py # Multiclassing, Auras, Ready, Power Attack, Reactions, Portent
│   ├── test_item_modifiers.py      # Automatic magic item modifiers & AC/stat overrides tests
│   ├── test_3d_dice.py             # 3D polyhedral dice vector engine & non-obscuring overlay tests
│   ├── test_join_game.py           # Join game dialog, server history & auto-connect tests
│   ├── test_mono_finestra.py       # Single-window, overlay, and docking architecture tests
│   ├── test_authentic_5e.py        # Authentic 5e RAW rules test suite
│   ├── test_ui_smoke.py            # Headless unittest & CLI smoke tests across graphical windows
│   ├── test_e2e_gui.py             # Headless unittest & standalone loopback GUI E2E test
│   └── ... (58+ modular unit and integration test suites)
└── main.py                         # Unified launcher (DM Host / Player Client)
```

---

## 🧪 Automated Testing & Verification

All **772 automated tests** across **83 `unittest` modules** pass with 100% success and 0 failures (`PYFLAKES_LINES=0`, `196` `.py` files compiled cleanly, `1211`/`1211` symmetric IT/EN i18n keys):

```powershell
# 1. Unified Quality Gate (py_compile, 0-warning pyflakes, isolated 83-module 772-test suite)
python -X utf8 scripts/autonomous_dev_loop.py --verify

# 1a. Run Phase 6 release-readiness, v0.5.0 migration, maturity & Zero-AI checks
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phase6_release_readiness.py

# 1b. Run Phase 3..5 Gameplay Integrity, Loopback TCP Multiplayer & UX/Workflows A-D E2E Suite (21 tests)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_gameplay_integration_e2e.py

# 1a2. Run Phase 5B Realistic Acceptance Scenarios A-E & Phase 5C VTT E2E Suites (18 tests)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phase5b_scenarios_e2e.py tests/test_phase5c_vtt_e2e.py

# 1b. Run Complete PHB/DMG/MM & XGtE/TCE Selectable Rules test suites
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_phb_dmg_mm_complete.py tests/test_full_5e_phb_dmg_mm.py

# 2. Run Advanced 5e RAW Mechanics test suite (Divine Smite, Wild Shape, Font of Magic, Arcane Recovery, Reliable Talent, Jack of All Trades, Brutal Critical, Stunning Strike, Superiority Dice, Cantrip Scaling, Monster Recharge, Auto XP)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_raw_5e_advanced_features.py

# 2. Run Advanced 5e RAW Mechanics test suite (Multiclassing, Paladin Aura, Spirit Guardians, Ready Action, Power Attack, Reactions, Portent, Lucky, Charges)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_missing_5e_features.py

# 3. Run Automatic Magic Item Modifiers test suite
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_item_modifiers.py

# 4. Run specific 3D polyhedral dice test suite
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_3d_dice.py

# 5. Run join game flow and server history tests
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_join_game.py

# 2. Authentic 5e RAW Rules Test Suite (Doors, Lockpicking, Room Pins, Reactions, Shield, Evasion, Sneak Attack, Blind Rolls)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_authentic_5e.py

# 3. Single-Window Architecture Tests (In-place frames, canvas overlay, docking/detaching, hotkeys C/Esc)
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_mono_finestra.py

# 4. Full UI Smoke Tests across all 19 DM Server & Player Client screens
$env:DND_MOCK_AUDIO="1"; python tests/test_ui_smoke.py --no-screens

# 5. Full 53-Phase End-to-End Multiplayer Simulation
$env:DND_MOCK_AUDIO="1"; python tests/simulate_game_session.py

# 6. Campaign & Scene System Tests
$env:DND_MOCK_AUDIO="1"; python -m unittest tests/test_campaign_system.py

# 7. Live 4-Player + DM Campaign Simulation (11 tactical phases: join, traps, turn combat, opportunity attacks, death saves/loot, P2P trading, level-up, short rest)
$env:DND_MOCK_AUDIO="1"; python tests/simulate_4player_campaign.py
```

---

## 📜 License & Acknowledgments

* Designed for the **Dungeons & Dragons 5th Edition (D&D 5e)** ruleset under the Open Game License (OGL) / System Reference Document 5.1 (SRD5).
* Built with [Python](https://www.python.org/), [ttkbootstrap](https://ttkbootstrap.readthedocs.io/), and [Pillow](https://python-pillow.org/).