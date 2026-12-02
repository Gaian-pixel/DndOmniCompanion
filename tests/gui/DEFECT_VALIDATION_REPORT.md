# Defect Validation & Visual Regression Baseline Report (TASK-039)

> Independent audit, deterministic GUI reproduction, root-cause classification, and suggested fixes for visual/UI issues surfaced by `--ai-explore` (`ai_explore_20261202_003823.md`). **Zero production files modified; no fixes implemented in this baseline.**

---

## 1. Evidence Audit Context

- **Source Artifacts Audited:**
  - `tests/gui/reports/results/ai_explore_latest.md` & `ai_explore_latest.json` (`steps=5`, `defects=4`, `2026-12-02T00:38:23`)
  - Raw & grid observations: `tests/gui/reports/bridge/live_ai_explore/step_000_obs_grid.png` .. `step_004_obs_grid.png`, `step_001_after_raw.png`, `step_002_obs_raw.png`
  - Defect-annotated captures: `DEF-001_step_001.png` .. `DEF-004_step_003.png`
  - Production UI & localization sources inspected (read-only): `main.py`, `client/character_manager_ui.py`, `client/character_creation_wizard.py`, `common/i18n.py`
- **Desktop Environment:** Windows `1920x1080`, `96 DPI` (`100%` display scaling), isolated temporary `IsolatedGuiEnvironment` (`DND_MOCK_AUDIO=1`), tested in both **Italian (`it`)** and **English (`en`)**.

---

## 2. Defect Classification Matrix

| Defect ID | Status | Severity | Reproducibility | Affected Component | Regression Scenario |
|---|---|---|---|---|---|
| **DEF-001** | **CONFIRMED** | Minor (Cosmetic) | 100% Deterministic (IT & EN) | `main.py:130`, `common/i18n.py:422,1696` | `reg_def001_hub_title` |
| **DEF-002** | **CONFIRMED (Root Cause Refined)** | Medium (UX Flicker / Churn) | 100% Reproducible during rapid typing; self-settles at `+700ms` | `client/character_manager_ui.py:75,258-295,296-308,335` | `reg_def002_hub_preview` |
| **DEF-003** | **CONFIRMED** | Major (Default Window Clipping) | 100% Deterministic at `820x760` & `1024x768` (IT & EN) | `client/character_creation_wizard.py:108-125`, `main.py:151` | `reg_def003_wizard_stepper` |
| **DEF-004** | **CONFIRMED** | Minor/Medium (Formatting + Clipping) | 100% Deterministic in Step 1 (IT & EN); **Step 4 clean** | `client/character_creation_wizard.py:936,957,1030`, `common/i18n.py:1002,2276` | `reg_def004_wizard_traits` |

### Explicit Classification: Confirmed vs. Refined vs. Secondary Observations vs. Clean Areas

1. **Confirmed Defects:**
   - **DEF-001:** Hub window titlebar renders `"D&D OmniCompanion • D&D OmniCompanion • Gestione Personaggi"` (IT) and `"D&D OmniCompanion • D&D OmniCompanion • Character Manager"` (EN) on open, reopen after returning to Launcher, and live IT↔EN toggle.
   - **DEF-002 (Refined from initial AI report):**
     - **Original AI Claim:** Character Hub preview name header and `ATTRIBUTI` grid become/remain empty after filtering search (`step_002_obs_raw.png`).
     - **Verified Reality (What Is Confirmed vs. Rejected):**
       - **Confirmed genuine defect:** Typing an 8–15 character search query triggers an **un-debounced Tkinter widget destruction/recreation storm**. `search_var.trace_add("write", lambda *_: self.apply_filter())` (`client/character_manager_ui.py:75`) fires synchronously on every keystroke (`tree.delete`, `tree.selection_set`, `render_character_details`), destroying and recreating `scroll_canvas` and ~35 nested labels **26–47 times per query** (`!canvas32`..`!canvas47`). During live typing (`@200ms`), `scroll_canvas` cannot finish idle layout/paint before the next keystroke destroys it again (or before depth-3 `name_box` and `ATTRIBUTI` child `cell` frames flush, leaving flat background `pixel_std = 3.86` / `0.0`).
       - **Rejected/Disproven part of initial hypothesis:** Neither data binding nor `self.selected_character` state is broken or dropped. Without clicking any row, waiting `~700–850ms` after typing completes allows the final `scroll_canvas` to paint cleanly (`name_std = 58.99`, `attr_std = 28.93`), and clicking filtered rows, clearing search via `"✖"`, and switching to another hero (`Aldric Vanguard` -> `Lyra Starweaver` -> `Bram Ironshield`) all update badges, attributes, and counters properly once idle settles.
   - **DEF-003:** At default Wizard size `820x760` and `1024x768`, unwrapped `pack(side=tk.LEFT, fill=tk.X, expand=True)` pill labels overflow horizontally:
     - `IT 820x760`: Pill 4 (`154px < 253px` req) clipped; Pill 5 (`mapped=False, 1x1 < 240x29` req) pushed off-screen.
     - `EN 820x760`: Pill 4 (`187px < 195px` req) clipped; Pill 5 (`4px < 214px` req, unmapped) pushed off-screen.
     - `IT 1024x768`: Pill 5 (`101px < 240px` req) clipped.
     - `EN 1024x768`: Pill 5 (`192px < 214px` req) clipped.
     - `1366x768` and `1920x1080` (both IT & EN): **0 clipped pills** (all 5 mapped cleanly, active step highlighted in gold `#d4af37`/`ACCENT_GOLD`, navigation buttons visible).
   - **DEF-004:**
     - **(4a) Double colon (`"::"`):** All 9 races in Step 1 render `"Razza:: Umano"`..`"Razza:: Tiefling"` (IT) and `"Race:: Human"`..`"Race:: Tiefling"` (EN). Cause: `common/i18n.py:1002,2276` already includes `:` (`"lbl_race": "Razza:"` / `"Race:"`), while `client/character_creation_wizard.py:1030` concatenates `f"{_t('lbl_race', default='Razza')}: {translate_race(r)}"`. *(Comparison dialog `_add_spec` uses `f"{label}:"` with `wizard_stat_bonus` which omits trailing `:`, so it has no `::`.)*
     - **(4b) Horizontal label clipping at `820x760`:** `stats_frame` (`client/character_creation_wizard.py:927-959`) packs `bon_val_lbl` with **no `wraplength`** and `lang_val_lbl` with fixed `wraplength=300` inside a ~240px column, clipping:
       - `IT Umano`: `Bonus Caratteristiche` (`299 < 336`), `Linguaggi` (`201 < 238`)
       - `IT Mezzelfo`: `Bonus Caratteristiche` (`261 < 276`), `Linguaggi` (`239 < 254`)
       - `EN Human`: `Ability Score Bonuses` (`257 < 307`), `Languages` (`238 < 288`)
       - `EN Half-Elf`: `Ability Score Bonuses` (`260 < 323`), `Languages` (`235 < 299`)
     - **Verified Clean (No False Positives):** Step 1 shorter races (`Elfo`/`Elf`, `Nano`/`Dwarf`, `Halfling`, `Draconide`/`Dragonborn`, `Gnomo`/`Gnome`, `Mezzorco`/`Half-Orc`, `Tiefling`) and **Step 4 Backgrounds** (`Accolito`/`Acolyte`, `Eroe Popolare`/`Folk Hero`, etc.) exhibit **0 double colons** and **0 horizontal clips**.

2. **Secondary Pre-Existing Cosmetic/i18n Observations (Audited Alongside Primary Defects):**
   - Character Hub Treeview `"campaign"` column (`width=90`) slightly clips `"Bastione di Ferro"` -> `"Bastione di Ferr"`, `"Accademia Arcana"` -> `"Accademia Arca"`, `"Nessuna Campagna"` -> `"Nessuna Campa"`.
   - Several Character Hub preview strings (`"Nome"`, `"Razza"`, `"Campagna"`, `"Livello"`, `"Iniz"`, `"Armi"`, `"Incantesimi"`, `"Oggetti"`) and Wizard `EN` race size/background names (`"Media"`, `"Criminale / Spia"`, `"Saggio"`) are partially untranslated when running in English mode.

---

## 3. Suggested Production Fixes (For Future Implementation Task — NOT Applied Here)

1. **`DEF-001` (`main.py:130` & `common/i18n.py`):**
   - Normalize `"char_manager_title"` to `"Gestione Personaggi"` / `"Character Manager"` (matching `wizard_window_title`), and have `CharacterManagerDialog` (`client/character_manager_ui.py:669`) use `f"{_t('app_title')} • {_t('char_manager_title')}"` consistently with `main.py:130` (or check `startswith(_t('app_title'))`).
2. **`DEF-002` (`client/character_manager_ui.py:75,258-308,335`):**
   - Debounce `search_var` trace callbacks with `self.after_cancel(...)` + `self.after(120, self.apply_filter)` instead of synchronous per-keystroke rebuilds.
   - Track `_rendered_char_id` in `render_character_details` so `apply_filter()` + async `<<TreeviewSelect>>` do not tear down and recreate `scroll_canvas` redundantly when the selected character ID has not changed.
   - Update in-place StringVars/Labels or call `scroll_frame.update_idletasks()` once after building details so depth-3 widgets (`name_box`, `ATTRIBUTI` cells) flush in the same paint pass.
3. **`DEF-003` (`client/character_creation_wizard.py:98-126` & `main.py:151`):**
   - Use compact pill titles in the stepper (`"① Razza"`, `"② Classe"`, `"③ Caratteristiche"`, `"④ Background"`, `"⑤ Narrativa"` / `"① Race"`, `"② Class"`, `"③ Abilities"`, `"④ Background"`, `"⑤ Story"`) with dynamic `wraplength` or grid layout, and raise default Wizard geometry width slightly (e.g., `920x780`, keeping `minsize` compatible with `1024x768` and `820x760`).
4. **`DEF-004` (`client/character_creation_wizard.py:927-959,1030`):**
   - Strip any trailing `:` via `.rstrip(":")` before formatting `f"{_t('lbl_race', default='Razza').rstrip(':')}: {translate_race(r)}"` so IT and EN never emit `"::"`.
   - Bind responsive `wraplength` on `bon_val_lbl`, `lang_val_lbl`, `speed_val_lbl`, and `res_val_lbl` in `stats_frame` (e.g., dynamically adjusted from `stats_frame` `<Configure>` width `max(160, col_w - label_w)`), matching grid column weights cleanly.

---

## 4. Test Execution Summary

| Command | Scope | Result | Timing / Counts | Key Artifact |
|---|---|---|---|---|
| `python -X utf8 -m tests.gui.runner --regressions` | `reg_def001..004` | Exit `1` (`0/4` passed — expected: all 4 defects reproduced) | `40.155s` (`4.28s`, `5.83s`, `12.17s`, `17.54s`) | [regressions_latest.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/gui/reports/results/regressions_latest.md) |
| `python -X utf8 -m tests.gui.runner --all` | `startup_nav`, `characters`, `campaigns`, `vtt_map`, `combat`, `multiplayer_edge` | **PASSED (`6/6`)** | `115.745s`, `0` Tk errors | [gui_suite_20261202_010118.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/gui/reports/results/gui_suite_20261202_010118.md) |
| `python -X utf8 -m tests.gui.runner --explore --steps 6` | Deterministic explorer | **PASSED (`1/1`)** | `10.407s`, `4` unique states | [explore_20261202_010136.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/gui/reports/results/explore_20261202_010136.md) |
| `python -X utf8 -m unittest tests.test_gui_automation_framework tests.test_gui_ai_exploration tests.test_gui_visual_regressions tests.test_phase6_release_readiness -v` | Framework + AI + Regression helpers + Zero-AI Readiness | **PASSED (`20/20`)** | `7.586s` (`OK`) | [test_gui_visual_regressions.py](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/test_gui_visual_regressions.py) |
| `python -X utf8 -m pyflakes tests/gui tests/test_gui_*.py` | Static lint check | **PASSED (`0` issues)** | `PYFLAKES_LINES=0` | — |
| `python -X utf8 scripts/autonomous_dev_loop.py --verify --fast` | Full fast verification gate | **PASSED (`VERIFY_STATUS=PASS`)** | `236 py_compile OK; 51 tests across 5 modules OK in 19.01s` | — |

### Preserved Screenshot Evidence (`tests/gui/reports/screenshots/`)
- **DEF-001:** `001_005833_reg_def001_01_hub_it_open.png`, `002_005834_reg_def001_02_hub_it_reopen.png`, `003_005836_reg_def001_03_hub_en_open.png`, `004_FAIL_reg_def001_failure.png`
- **DEF-002:** `001_005838_reg_def002_01_aldric_selected.png`, `002_005839_reg_def002_02_search_200ms.png`, `003_005840_reg_def002_03_search_settled_850ms.png`, `004_005840_reg_def002_04_lyra_clicked.png`, `005_005842_reg_def002_05_bram_reselected.png`, `006_FAIL_reg_def002_failure.png`
- **DEF-003:** `001_005844_reg_def003_it_820x760.png`, `002_005845_reg_def003_it_1024x768.png`, `003_005846_reg_def003_it_1366x768.png`, `004_005846_reg_def003_it_1920x1080.png`, `005_005850_reg_def003_en_820x760.png`, `006_005851_reg_def003_en_1024x768.png`, `007_005852_reg_def003_en_1366x768.png`, `008_005852_reg_def003_en_1920x1080.png`
- **DEF-004:** `001_005856_reg_def004_it_step1_race_0.png`, `002_005857_reg_def004_it_step1_race_1.png`, `003_005900_reg_def004_it_step1_race_6.png`, `004_005902_reg_def004_it_step4_bg0.png`, `005_005903_reg_def004_it_step4_bg2.png`, `006_005905_reg_def004_en_step1_race_0.png`, `008_005909_reg_def004_en_step1_race_6.png`, `009_005910_reg_def004_en_step4_bg0.png`, `010_005911_reg_def004_en_step4_bg2.png`

---

## 5. TASK-040 Production Fixes & Regression Closure

> Production UX defects (`DEF-001` through `DEF-004`) resolved surgically across `common/i18n.py`, `client/character_manager_ui.py`, and `client/character_creation_wizard.py`, with full regression, end-to-end GUI, exploration, unit, static analysis, and fast verification gates passing `100%`.

### 5.1 Summary of Applied Production & Test Fixes

| Defect / Area | Modified Files | Root Cause & Surgical Resolution |
|---|---|---|
| **DEF-001** (Duplicated Hub Window Title) | `common/i18n.py`, `client/character_manager_ui.py` | Removed the duplicate `"D&D OmniCompanion • "` prefix from `"char_manager_title"` (`"Gestione Personaggi"` / `"Character Manager"`), so `main.py` emits a single prefix (`D&D OmniCompanion • Gestione Personaggi` / `D&D OmniCompanion • Character Manager`), and updated `CharacterManagerDialog.__init__` to format `f"{_t('app_title')} • {_t('char_manager_title')}"` so standalone dialogs preserve the identical title format. |
| **DEF-002** (Search Rebuild Storm & Preview Flicker) | `client/character_manager_ui.py` | Replaced synchronous per-keystroke rebuilds in `CharacterManagerFrame` with a 130 ms `after()` debounce (`_on_search_var_changed`, `_run_debounced_filter`, `_cancel_search_debounce`, `clear_search`, `<Return>` instant trigger), added `_suppress_tree_select` around programmatic Treeview selection, and refactored `render_character_details` / `render_empty_details` to reuse the existing `scroll_canvas` (`canvas_seq=1`) and update labels/cards in place with a single `update_idletasks()` flush. |
| **DEF-003** (Wizard Stepper Pill Clipping) | `client/character_creation_wizard.py` | Converted `step_pills_frame` to a 5-column uniform `grid` (`uniform="wizard_step_pill"`, `sticky="nsew"`) preserving exact IT/EN pill wording, and added `_sync_stepper_pills_layout` bound to `<Configure>` and language switches to adapt pill `wraplength` and font size (`("Segoe UI", 8, "bold")` on compact widths) across `820x760`, `1024x768`, `1366x768`, and `1920x1080`. |
| **DEF-004** (Step 1 `::` Double Colon & Trait Clipping) | `client/character_creation_wizard.py` | Normalized localized labels ending in `:` via `.rstrip(':')` (`lbl_race`, `wizard_stat_bonus`, `lbl_class`, `sheet_char_name`, `sheet_char_campaign`, `sheet_header_alignment`) while keeping `common/i18n.py` `"lbl_race"` intact for DM dialogs; updated Step 1 (`build_step_race`) & Step 2 (`build_step_class`) `stats_frame` to a 2-column uniform grid with `_sync_two_col_stats_wraplengths` dynamic wrapping on `<Configure>` and `update_desc`. |
| **Regression Unit Coverage & GUI Runner Hardening** | `tests/test_gui_visual_regressions.py`, `tests/gui/framework/desktop_driver.py`, `tests/gui/framework/helpers.py`, `tests/gui/scenarios/scenario_b_characters.py`, `tests/gui/scenarios/scenario_d_vtt_map.py`, `tests/gui/scenarios/scenario_e_combat_mechanics.py`, `tests/gui/scenarios/scenario_f_multiplayer_edge.py` | Added headless unit regressions for `DEF-001`–`DEF-004`; hardened Win32 `PostMessageW` hover re-assertion, child `Toplevel` `SetFocus`, `resize_main_window` mainloop sync, and `click_notebook_tab` rect-settling; replaced ambiguous Wizard header substring checks (`Classe`/`Caratteristiche`/`Background`) with explicit `"Passo 2/3/4 di 5"` assertions and added `wait_until` checks for Hub search `TEntry` mapping and `LoginDialog` `TCombobox` entry. |

### 5.2 Visual Before / After Evidence Comparison

- **Baseline Before Captures (Preserved):** `tests/gui/reports/screenshots/before_task040/` (`28` PNG files from baseline TASK-039 run).
- **Post-Fix After Captures:** `tests/gui/reports/screenshots/after_task040/` (`26` PNG files from passing Gate A run `regressions_20261202_143449.md`):
  - **DEF-001:** `001_005833_reg_def001_01_hub_it_open.png` (before: `D&D OmniCompanion • D&D OmniCompanion • Gestione Personaggi`) vs `after_task040/001_143407_reg_def001_01_hub_it_open.png` (after: `D&D OmniCompanion • Gestione Personaggi`; EN: `003_143409_reg_def001_03_hub_en_open.png` -> `D&D OmniCompanion • Character Manager`).
  - **DEF-002:** `002_005839_reg_def002_02_search_200ms.png` (before: transient blank header/`ATTRIBUTI` churn across repeated `scroll_canvas` recreations) vs `after_task040/002_143413_reg_def002_02_search_200ms.png` (after: `Lyra Starweaver` header, badges, and all 6 `ATTRIBUTI` cells painted at `+200ms`, `name_std=58.99`, `attr_std=28.93`, `canvas_seq=1`).
  - **DEF-003:** `001_005844_reg_def003_it_820x760.png` (before: Pill 4 clipped, Pill 5 off-screen) vs `after_task040/001_143419_reg_def003_it_820x760.png` (after: all 5 pills cleanly mapped and wrapped in 5 uniform grid columns across `820x760`–`1920x1080` in IT & EN).
  - **DEF-004:** `001_005856_reg_def004_it_step1_race_0.png` (before: `Razza:: Umano`, clipped `Bonus Caratteristiche` and `Linguaggi`) vs `after_task040/001_143433_reg_def004_it_step1_race_0.png` (after: `Razza: Umano`, full multi-line wrapped trait values with zero double colons or overflow in IT & EN).

### 5.3 Final Verification Gates (Executed After Final Code Edits)

| Gate | Command | Result | Timing / Details | Report / Evidence |
|---|---|---|---|---|
| **Gate A** | `python -X utf8 -m tests.gui.runner --regressions` | **PASSED (`4/4`)** | `43.897s` (`reg_def001` `4.26s`, `reg_def002` `6.30s`, `reg_def003` `14.26s`, `reg_def004` `18.79s`) | [regressions_20261202_143449.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/gui/reports/results/regressions_20261202_143449.md) |
| **Gate B** | `python -X utf8 -m tests.gui.runner --all` | **PASSED (`6/6`)** | `127.923s` (`startup_nav` `6.30s`, `characters` `13.46s`, `campaigns` `8.89s`, `vtt_map` `15.49s`, `combat` `13.33s`, `multiplayer_edge` `57.78s`; `0` Tk errors) | [gui_suite_20261202_143710.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/gui/reports/results/gui_suite_20261202_143710.md) |
| **Gate C** | `python -X utf8 -m tests.gui.runner --explore --steps 12` | **PASSED (`1/1`)** | `15.064s` (`10.97s` scenario runtime, 12 steps across 10 unique states, 0 Tk errors) | [explore_20261202_143735.md](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/gui/reports/results/explore_20261202_143735.md) |
| **Gate D** | `python -X utf8 -m unittest tests.test_gui_automation_framework tests.test_gui_ai_exploration tests.test_gui_visual_regressions tests.test_phase6_release_readiness -v` | **PASSED (`23/23`)** | `10.753s` (`OK`) | [test_gui_visual_regressions.py](file:///c:/Users/gaian/Desktop/Projects/DndOmniCompanion/tests/test_gui_visual_regressions.py) |
| **Gate E1** | `python -X utf8 -m pyflakes common/i18n.py client/character_manager_ui.py client/character_creation_wizard.py tests/gui tests/test_gui_automation_framework.py tests/test_gui_ai_exploration.py tests/test_gui_visual_regressions.py` | **PASSED (`0` issues)** | Exit `0` (`0` output lines) | — |
| **Gate E2** | `python -X utf8 scripts/autonomous_dev_loop.py --verify --fast` | **PASSED (`VERIFY_STATUS=PASS`)** | `236` files compiled, `PYFLAKES_LINES=0`, `51` tests across `5` modules `OK`, protected data dirs `CLEAN` | — |
