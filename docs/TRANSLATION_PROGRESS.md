# Translation Progress (Arabic Localization)

## Part B File Checklist

| # | File | Entries | Status | Progress | Last Commit | Open Questions |
|---|---|---|---|---|---|---|
| 1 | `Strings/android/android_modifier_titles.json` | 16 (in `translations`) | Done | 16/16 (0 ERR, 0 WARN) | `e3a26f8` | - |
| 2 | `Strings/android/android_metadata_strings.json` | 542 | Done | 542/542 (0 ERR, 0 WARN; 1 protected enum `护盾保护` untouched) | `0707b4a` | - |
| 3 | `Strings/core/translation_strings.json` | 9589 | Next (Resume here) | 0/9589 (16 protected enums; baseline 153 ERR, 759 WARN) | - | Resume from index 0 in batches of <=20 |
| 4 | `Strings/core/translation_regexs.json` | 820 | Pending | 0/820 | - | - |
| 5 | `Almanac/LawnStringsTranslate.json` | 762 plants (3045 fields) | Pending | 0/762 | - | - |
| 6 | `Almanac/ZombieStringsTranslate.json` | 243 zombies (729 fields) | Pending | 0/243 | - | - |
| 7 | `Strings/modes/tips_fs.json` | 246 | Pending | 0/246 | - | - |
| 8 | `Strings/modes/tips_iz.json` | 118 | Pending | 0/118 | - | - |

---

## Polysemous Banned Terms (Documented Only — Still Kept in `scripts/qa_config/banned_terms_ar.json`)

The following stems in `scripts/qa_config/banned_terms_ar.json` also have common non-religious Arabic meanings or normalization collisions (kept in the list; review context manually when flagged):

- **`بركة` (`بركه`)**: also means "pond / pool" (`بِركة`), relevant in Pool levels.
- **`إله` (`اله`)**: collides after `_norm` (`آ→ا`, `ة→ه`) with `آلة` ("machine", e.g., `آلة الحرب` in `travel_buffs.json`).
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
- `Devil-in-the-Box`: `شيطان الصندوق` -> `مشاكس الصندوق`
