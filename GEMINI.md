# PvZ Fusion Arabic Lite — Unified Project Rules (`GEMINI.md`)

## 1. Execution & Zero-Waste Protocol (axxx503)
- **Single-Agent Execution**: Work directly with a single agent; do not spawn subagents unless explicitly instructed.
- **Zero-Waste Principle**: Execute concisely. Keep terminal logs short (`--quiet` or minimal summary lines), avoid dumping huge JSON files into context (use `grep` / Python slices), and never waste tokens repeating unchanged files.
  - **Zero-Waste applies to logs and unchanged files ONLY.** It never overrides Section 5: the batch being translated, the matching glossary entries, and `docs/TRANSLATION_STYLE_GUIDE_AR.md` MUST always be read in full before translating.
- **Smoke-Test First**: Never translate the full game before validating Arabic font rendering, letter joining, numbers, tags, and multi-line wrapping on an actual smoke-test Android APK build.
- **Resource Awareness (Linux)**: Respect low RAM (4 GB) and disk limits; clean up temporary files and keep builds minimal.

## 2. Architecture & Build Policy (Tproplay + Android Focus)
- **Primary Target**: Android APK (`scripts/build_android.py --locale ar`) via GitHub Actions / Linux, producing `PvZ-Fusion-Arabic-Android.apk` for Obtainium and direct installs.
- **PC Compatibility**: Keep `scripts/build_pc.py --locale ar` compatible for cloud/PC testing.
- **Two-Payload Strategy**: Only modify `data.unity3d` and `global-metadata.dat`. Keep Android manifest, DEX, native `.so` libraries, and audio untouched.
- **Logical Arabic Only in JSON**: All Arabic text stored in `localization/ar/` MUST remain natural, human-readable **logical UTF-8 Arabic** (never pre-shaped or reversed). Build-time shaping (`scripts/lib/rtl_shaping.py`) runs automatically during `build_bundle.py` and `build_metadata_translation.py`.

## 3. Translation Data & Integrity Rules (Tproplay)
- **Strict JSON-Only Translations**: Never hardcode translations or dictionaries inside Python scripts. Store all translations under `localization/ar/` (`Strings/`, `Almanac/`, `Editor/`). Python scripts act strictly as loaders, shapers, and builders.
- **Regex 1-Based Numbering**: In `translation_regexs.json` and `customlevel_regexs.json`, all capture group references MUST strictly use 1-based indexing (`{1}`, `{2}` or `$1`, `$2`). Never use `{0}` as a regex group reference.
- **Protected Internal Enums**: Never translate enum names parsed dynamically via reflection or `Enum.Parse()` — specifically entries in `localization/en/Strings/config/shooting_group_names.json`.
- **Placeholder & Tag Integrity**: Preserve 100% of TextMeshPro rich-text tags (`<color=...>`, `</color>`, `<b>`, `<size=...>`, etc.) and format placeholders (`{0}`, `{1}`, `{value}`, `%s`, `%d`) when translating from clean English (`localization/en/`) into Arabic (`localization/ar/`).
- **Mandatory QA Gate**: See Section 5, step 7.

## 4. Attribution & Licensing Guardrails
- Follow `Tproplay/Pvz-Fusion-Translation-Lite` (MIT) and `V7dt / axxx503` (non-commercial use with attribution; commercial use requires prior agreement via `https://bio.site/V7dt1` / `v7dtads@gmail.com`).
- Bundle SIL OFL 1.1 license (`localization/ar/Fonts/OFL.txt`) with any redistributed font payload.

## 5. Translation Quality Protocol (MANDATORY for every translation task)

The `arabic-game-localization` skill covers fonts, engines and packaging. It does NOT define translation quality and is NOT needed for text translation. This section is the authority for translating text.

1. **Source of truth**: translate from the English file in `localization/en/` (same relative path, same keys). The Chinese key is only for disambiguation. Never translate from Chinese alone.
2. **Read before writing** (always, in full): `docs/TRANSLATION_STYLE_GUIDE_AR.md`, plus the glossary entries relevant to the batch. Extract those with a small Python snippet that greps `localization/ar/glossary_ar.json` for the terms found in the batch; do not dump the whole glossary. The glossary wins over the style guide, and the style guide wins over your own habits.
3. **Batching**: at most 20 entries per batch, all from the same file and the same category (for example one faction of `abyss_buffs.json`). State the category in your working notes before translating.
4. **Translate meaning, not word order.** If a sentence reads like a calque of the English or Chinese, rewrite it as a native Arabic player would say it. Never leave Chinese characters in a value.
5. **JSON line breaks**: a line break inside a JSON string is written `\n` (one backslash). Writing `\\n` (two backslashes) makes the game print a literal `\n`. Copy the line-break pattern of the English value exactly.
6. **No religious wording**: no deity, creed, afterlife, devil, curse or ritual references (the banned stems are listed in `scripts/qa_config/banned_terms_ar.json`). Rewrite the meaning and context entirely (fantasy / military / scientific / humorous); never just swap the word.
7. **Self-review, then gate**: re-read your own batch against the style guide checklist, then run:
   `python3 scripts/qa_check_ar.py && python3 scripts/qa_style_ar.py --only <path-fragment-of-the-file-you-edited>`
   Fix every `ERR` and rerun until the exit code is 0. Do not report a batch as finished before that. Treat `WARN` lines as must-review (for example inconsistent category labels).
8. **Consistency**: one Arabic term per English term across all files. If a needed term is missing from the glossary, propose it in your summary instead of inventing a second variant.
9. **Length & Tag Attributes**: keep short UI labels (buttons and tabs) to at most **12 characters** (including spaces) and zombie names to at most **16 characters** so Unity buttons and nameplates do not wrap awkwardly or clip. Never change rich-text tag attributes (such as `<color=...>`, `<size=...>`) or add/remove tags compared to the source.
