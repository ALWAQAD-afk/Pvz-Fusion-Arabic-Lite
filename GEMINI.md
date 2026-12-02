# PvZ Fusion Arabic Lite — Unified Project Rules (`GEMINI.md`)

## 1. Execution & Zero-Waste Protocol (axxx503)
- **Single-Agent Execution**: Work directly with a single agent; do not spawn subagents unless explicitly instructed.
- **Zero-Waste Principle**: Execute silently and concisely. Keep terminal logs short (`--quiet` or minimal summary lines), avoid reading/dumping huge JSON files into context (use `grep` / Python slices), and never waste tokens repeating unchanged files.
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
- **Placeholder & Tag Integrity**: Preserve 100% of TextMeshPro rich-text tags (`<color=...>`, `</color>`, `<b>`, `<size=...>`, etc.) and format placeholders (`{0}`, `{1}`, `%s`, `%d`) when translating from clean English (`localization/en/`) into Arabic (`localization/ar/`).
- **Mandatory QA Gate**: Always run `python3 scripts/qa_check_ar.py` after every translation batch and before building.

## 4. Attribution & Licensing Guardrails
- Follow `Tproplay/Pvz-Fusion-Translation-Lite` (MIT) and `V7dt / axxx503` (non-commercial use with attribution; commercial use requires prior agreement via `https://bio.site/V7dt1` / `v7dtads@gmail.com`).
- Bundle SIL OFL 1.1 license (`localization/ar/Fonts/OFL.txt`) with any redistributed font payload.
