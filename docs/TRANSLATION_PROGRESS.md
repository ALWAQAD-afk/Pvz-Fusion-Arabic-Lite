# Translation Progress (Arabic Localization)

## Part D File Checklist (Current Priority Order)

| # | File | Entries | Status | Progress | Last Commit | Open Questions |
|---|---|---|---|---|---|---|
| - | `Strings/android/android_modifier_titles.json` | 16 (in `translations`) | Done | 16/16 (0 ERR, 0 WARN) | `e3a26f8` | - |
| - | `Strings/android/android_metadata_strings.json` | 542 | Done (Part C updated) | 542/542 (0 ERR, 0 WARN; 1 protected enum `护盾保护` untouched) | `2cabf38` | - |
| - | `Strings/modes/abyss_buffs.json` | 132 | Done (Part C updated) | 132/132 (0 ERR, 0 WARN) | `2cabf38` | - |
| - | `Strings/modes/parallel_universe_monos.json` | 93 | Done (Part C updated) | 93/93 (0 ERR, 2 substring WARN) | `2cabf38` | `豌豆大嘴花`, `土豆大嘴花` substring WARN (`大嘴花`) |
| - | `Strings/modes/odyssey_evolution.json` | 1289 | Done (Part C updated) | 1289/1289 (0 ERR, 0 WARN) | `2cabf38` | - |
| - | `Strings/modes/travel_buffs.json` | 1002 | Done (Part C updated) | 1002/1002 (0 ERR, 0 WARN) | `2cabf38` | - |
| 1 | `Strings/core/translation_strings.json` | 9589 (16 protected enums) | **P1 Done** (P2/P3 paused per D1 rule) | P1 974/974 (180 synced + 794 unique: Ascension 77/77, Modifier 243/243, Fusion 89/89, Evolution 59/59, Upgrade/Enhance 215/215, Subspecies/Synergy 21/21, EN-keyword 90/90; 0 ERR, 0 non-name WARN). Tier counts: P1=974, P2=1688 (+3112 short), P3=3799 (`P1+P2=2662 > 2500`) | `808a9e5` -> P1 complete | Stopped after P1 per D1 rule (`P1+P2 > 2500`) for user confirmation before P2/P3. 89 verified `frozen_name_misses` WARNs in P1 where `localization/en/` + `glossary_ar.json` diverge from literal ZH base names in `names_ar.json` or omit ZH recipe plants |
| 2 | `Strings/core/translation_regexs.json` | 820 | Pending | 0/820 (Part C C1e/C1f applied) | `fff3e53` (Part C) | - |
| 3 | `Strings/modes/tips_fs.json` | 246 | Pending | 0/246 | - | - |
| 3b | `Strings/modes/tips_iz.json` | 118 | Pending | 0/118 | - | - |
| 4 | `Almanac/ZombieStringsTranslate.json` | 243 zombies (729 fields) | **DEFERRED** | Targeted Part C C1e/C1f applied only | `fff3e53` (Part C) | Do not start full translation until user confirms |
| 5 | `Almanac/LawnStringsTranslate.json` | 762 plants (3045 fields) | **DEFERRED** | Targeted Part C C1e/C1f applied only | `fff3e53` (Part C) | Do not start full translation until user confirms |

### Part C Summary Commits
- `da32422`: Added C3 checks (number parity ERR, opening tags+attributes WARN, title-prefix colon WARN) + raw `آلة` exemption in `scripts/qa_style_ar.py`, C1a tag-balance fix in `scripts/qa_check_ar.py`, updated `GEMINI.md`, `TRANSLATION_STYLE_GUIDE_AR.md`, and `glossary_ar.json`.
- `2cabf38`: Applied C1a–f, C2, C3 numbers, and legacy `travel_buffs`/`parallel_universe_monos` fixes across completed files.
- `fff3e53`: Applied C2 label/title/banner shortenings and C1e/C1f unifications across `translation_strings.json`, `translation_regexs.json`, `in_level_overrides.json`, and targeted C1e/C1f fixes in `Almanac/`.

### Part D Checkpoints (`translation_strings.json` P1)
- `f14dce9`: P1 checkpoint 317/974 (180 synced + 137 unique: Ascension 77/77, Modifier 60/243) and Part D progress order update.
- `32f463b`: P1 checkpoint 589/974 (Modifier 243/243, Fusion 89/89).
- `808a9e5`: P1 checkpoint 884/974 (Evolution 59/59, Upgrade/Enhance 215/215, Subspecies/Synergy 21/21).
- Current commit: P1 complete 974/974 (EN-keyword 90/90; 0 ERR, 0 non-name WARN; paused before P2/P3 awaiting user confirmation per D1 rule).

---

## Polysemous Banned Terms (Documented Only — Still Kept in `scripts/qa_config/banned_terms_ar.json`)

The following stems in `scripts/qa_config/banned_terms_ar.json` also have common non-religious Arabic meanings or normalization collisions (kept in the list; review context manually when flagged):

- **`بركة` (`بركه`)**: also means "pond / pool" (`بِركة`), relevant in Pool levels.
- **`إله` (`اله`)**: collides after `_norm` (`آ→ا`, `ة→ه`) with `آلة` ("machine"). Exact raw `PREFIX + آلة` tokens are now exempted in `scripts/qa_style_ar.py` (`banned_hits`), keeping `"آلة الحرب"` intact in `travel_buffs.json`.
- **`آخرة` (`اخره`)**: collides after `_norm` with `آخره` ("its end", e.g., `إلى آخره`).
- **`جنة` (`جنه`)**: also means "garden / orchard" (`جَنّة`) and "shield / protection" (`جُنّة`).
- **`خلاص`**: also means "done / finish / release / discharge" in everyday Arabic.
- **`خالد` / `خالدة`**: also common secular words ("enduring / timeless / classic").
- **`مبارك`**: also everyday congratulatory ("congratulations").
- **`نذر`**: unvocalized form overlaps with `نُذُر` ("warnings / omens").

*(Note: `"طقس"` was removed from `banned_terms_ar.json` because it means "weather", while `"طقوس"` was kept.)*

---

## New Names Added to `localization/ar/names_ar.json`

- Initialized with 141 canonical entries frozen from `odyssey_evolution.json` (with `غاتلينغ` unified to `رشاش`/`الرشاش` and `海妖菇` unified to `فطر السيرين`).
- New names added during Part B will be listed below.
  - `"毁灭魅惑菇": "فطر الشؤم"` (Curse-shroom, disambiguates from `魅惑菇` = `فطر السحر`)
  - `"阳光小喷菇": "فطر النفث الشمسي"` (for SP Evolution `究极阳光小喷菇`)
  - `"毁灭菇射手": "رشاش فطر الدمار"` (for SP Evolution `究极毁灭菇射手`)

---

## Legacy Glossary Cleanup Completed

All 9 legacy banned-word entries previously flagged in `glossary_ar.json` have been cleaned up in commit `59213ad` (`0` remaining banned-word entries in `glossary_ar.json`):
- `plants`: `Curse-shroom`, `Infernal Squashwood`, `Infernal Sparkwood`, `Twin Inferno-nut`, `SP Twin Inferno-nut`, `Infernowood`
- `zombies`: `Undying Wraith`, `Immortal Wraith`, `Devil-in-the-Box`

## New or Updated Glossary Terms

- `Curse-shroom`: `فطر اللعنة` -> `فطر الشؤم`
- `Infernal Squashwood`: `شعلة القرع الجحيمية` -> `شعلة القرع اللاهبة`
- `Infernal Sparkwood`: `خشب الشرر الجحيمي` -> `خشب الشرر اللاهب`
- `Twin Inferno-nut`: `توأم جوزة الجحيم` -> `توأم الجوزة اللاهبة`
- `SP Twin Inferno-nut`: `توأم جوزة الجحيم SP` -> `توأم الجوزة اللاهبة SP`
- `Infernowood`: `شعلة الجحيم` -> `الشعلة اللاهبة`
- `Undying Wraith` / `Immortal Wraith`: `الشبح الخالد` -> `الشبح الصامد`
- `Immortal Wraith`: `الشبح الخالد` -> `الشبح الصامد`
- `Devil-in-the-Box`: `شيطان الصندوق` -> `مشاكس الصندوق`
- `Odyssey` (`究极` category): `الرحلة` -> `الأوديسي` (`Travel` = `الرحلة`)
- `Leader` / `Mini-boss`: `قائد` (`Mini-bosses` = `القادة`, vs `Boss` = `الزعيم`)
