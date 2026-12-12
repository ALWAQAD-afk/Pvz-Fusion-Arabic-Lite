#!/usr/bin/env python3
"""Automated QA validator for Arabic localization files under localization/ar/.

Checks:
1. Valid UTF-8 and JSON syntax for all files under localization/ar/.
2. Logical Arabic invariant: no pre-shaped Presentation Forms (U+FB50..U+FEFF) in JSON.
3. Placeholder & rich-text tag parity between localization/en/ and localization/ar/.
4. Regex rules use 1-based group numbering ({1}, $1) and never {0}; all patterns compile.
5. Protected Enum.Parse() names (shooting_group_names.json) are never translated/modified.
6. locale.json and custom Arabic TTF font exist.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
LOC_AR = REPO_ROOT / "localization" / "ar"
LOC_EN = REPO_ROOT / "localization" / "en"

PRES_FORM_RE = re.compile(r"[\uFB50-\uFDFF\uFE70-\uFEFF]")
PLACEHOLDER_RE = re.compile(
    r"(\{\d+(?:,[^}:]+)?(?::[^}]+)?\}|(?<![\d.])%(?:\d+\$)?[+\-#0]*(?:\d+)?(?:\.\d+)?[sdfuxX])"
)
COLOR_TAG_RE = re.compile(r"</?color(?:=[^>]*)?>", re.IGNORECASE)
TAG_OPEN_RE = re.compile(r"<([a-z][a-z0-9-]*)(?:=[^>]*)?>", re.IGNORECASE)
TAG_CLOSE_RE = re.compile(r"</([a-z][a-z0-9-]*)>", re.IGNORECASE)
REGEX_ZERO_GROUP_RE = re.compile(r"(?<!\{)\{0\}|\$0\b")


def _load_json(path: Path, errors: list[str]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"Invalid JSON in {path.relative_to(REPO_ROOT)}: {exc}")
        return None


def _check_string_pair(
    en_val: str,
    ar_val: str,
    label: str,
    errors: list[str],
    warnings: list[str],
) -> None:
    if not ar_val.strip():
        return

    if PRES_FORM_RE.search(ar_val):
        errors.append(f"[{label}] Contains pre-shaped Arabic Presentation Forms; keep logical Arabic only.")

    en_ph = Counter(PLACEHOLDER_RE.findall(en_val))
    ar_ph = Counter(PLACEHOLDER_RE.findall(ar_val))
    if en_ph != ar_ph:
        errors.append(f"[{label}] Placeholder mismatch: EN={dict(en_ph)} vs AR={dict(ar_ph)}")

    # Check balanced <color> / </color> and <b> / </b> tags inside Arabic text
    en_colors = len(COLOR_TAG_RE.findall(en_val))
    ar_colors = len(COLOR_TAG_RE.findall(ar_val))
    if en_colors != ar_colors:
        warnings.append(f"[{label}] <color> tag count differs: EN={en_colors} vs AR={ar_colors}")

    # Verify <color>, <b>, <i>, <u> tag balance: balanced AR tags (opens == closes) are always valid in TMP;
    # otherwise allow matching the English open-close delta or the Chinese key's delta (e.g. when EN mistakenly added </color>).
    key_text = label.split("#", 1)[1] if "#" in label else ""
    for tag in ("color", "b", "i", "u"):
        en_opens = len(re.findall(rf"<{tag}(?:=[^>]*)?>", en_val, re.IGNORECASE)) if en_val else 0
        en_closes = len(re.findall(rf"</{tag}>", en_val, re.IGNORECASE)) if en_val else 0
        opens = len(re.findall(rf"<{tag}(?:=[^>]*)?>", ar_val, re.IGNORECASE))
        closes = len(re.findall(rf"</{tag}>", ar_val, re.IGNORECASE))
        key_opens = len(re.findall(rf"<{tag}(?:=[^>]*)?>", key_text, re.IGNORECASE)) if key_text else 0
        key_closes = len(re.findall(rf"</{tag}>", key_text, re.IGNORECASE)) if key_text else 0
        expected_diff = (en_opens - en_closes) if en_val else 0
        matches_key = key_opens > 0 and (opens - closes) == (key_opens - key_closes)
        if (opens - closes) != expected_diff and opens != closes and not matches_key:
            errors.append(f"[{label}] Unbalanced <{tag}> tags in AR ({opens} open vs {closes} close)")

    # Warn if a short single-line UI/button string significantly exceeds English length
    is_ui_file = label.startswith(("Strings/core/", "Strings/android/", "Strings/config/"))
    if is_ui_file and en_val and "\n" not in en_val and "\n" not in ar_val:
        en_vis = re.sub(r"<[^>]+>", "", en_val).strip()
        ar_vis = re.sub(r"<[^>]+>", "", ar_val).strip()
        if 2 <= len(en_vis) <= 20 and len(ar_vis) > max(len(en_vis) + 4, int(len(en_vis) * 1.35)):
            warnings.append(
                f"[{label}] Narrow button/label length warning: EN({len(en_vis)})={en_vis!r} vs AR({len(ar_vis)})={ar_vis!r}"
            )


def _walk_nested_strings(ar_obj: Any, en_obj: Any, prefix: str, out: list[tuple[str, str, str]]) -> None:
    if isinstance(ar_obj, dict):
        for k, v in ar_obj.items():
            if k in ("source", "titles"):
                continue
            ev = en_obj.get(k, "") if isinstance(en_obj, dict) else ""
            _walk_nested_strings(v, ev, f"{prefix}.{k}" if prefix else str(k), out)
    elif isinstance(ar_obj, list):
        for idx, v in enumerate(ar_obj):
            ev = en_obj[idx] if isinstance(en_obj, list) and idx < len(en_obj) else ""
            _walk_nested_strings(v, ev, f"{prefix}[{idx}]", out)
    elif isinstance(ar_obj, str) and ar_obj.strip():
        out.append((prefix, str(en_obj) if isinstance(en_obj, str) else "", ar_obj))


def _has_visible_text(val: Any) -> bool:
    return isinstance(val, str) and bool(re.sub(r"<[^>]+>", "", val).strip())


def _count_translatable_en(en_obj: Any, name: str, protected: set[str]) -> int:
    if name in ("translation_regexs.json", "customlevel_regexs.json") and isinstance(en_obj, dict):
        return len(en_obj)
    if isinstance(en_obj, dict):
        if "plants" in en_obj and isinstance(en_obj["plants"], list):
            return sum(
                1
                for item in en_obj["plants"]
                if isinstance(item, dict)
                for f in ("name", "introduce", "info", "cost")
                if _has_visible_text(item.get(f))
            )
        if "zombies" in en_obj and isinstance(en_obj["zombies"], list):
            return sum(
                1
                for item in en_obj["zombies"]
                if isinstance(item, dict)
                for f in ("name", "introduce", "info")
                if _has_visible_text(item.get(f))
            )
        if name == "LevelCreatorHelpTranslate.json" or any(isinstance(v, (dict, list)) for v in en_obj.values()):
            pairs: list[tuple[str, str, str]] = []
            _walk_nested_strings(en_obj, en_obj, "", pairs)
            return len(pairs)
        return sum(1 for k, v in en_obj.items() if k not in protected and isinstance(v, str) and v.strip())
    return 0


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not LOC_AR.is_dir():
        print(f"ERROR: {LOC_AR} does not exist.", file=sys.stderr)
        return 1

    # 1. Check locale.json & font
    locale_file = LOC_AR / "locale.json"
    if not locale_file.is_file():
        errors.append("Missing localization/ar/locale.json")
    else:
        loc_meta = _load_json(locale_file, errors)
        if isinstance(loc_meta, dict):
            font_rel = loc_meta.get("font", "")
            if not font_rel or not (LOC_AR / font_rel).is_file():
                errors.append(f"Missing Arabic font referenced by locale.json: {font_rel!r}")

    # 2. Load protected enum names
    protected_path = LOC_EN / "Strings" / "config" / "shooting_group_names.json"
    protected_names: set[str] = set()
    if protected_path.is_file():
        data = _load_json(protected_path, errors)
        if isinstance(data, list):
            protected_names = {str(x) for x in data}

    ar_protected = LOC_AR / "Strings" / "config" / "shooting_group_names.json"
    if ar_protected.is_file():
        ar_p_data = _load_json(ar_protected, errors)
        if ar_p_data != _load_json(protected_path, errors):
            errors.append("shooting_group_names.json was modified! It must remain untouched.")

    # 3. Validate all JSON files under localization/ar/
    translated_count = 0
    json_files = sorted(LOC_AR.rglob("*.json"))
    for ar_path in json_files:
        rel = ar_path.relative_to(LOC_AR)
        ar_data = _load_json(ar_path, errors)
        if ar_data is None:
            continue

        en_path = LOC_EN / rel
        en_data = _load_json(en_path, errors) if en_path.is_file() else None

        # Regex file checks
        if ar_path.name in ("translation_regexs.json", "customlevel_regexs.json") and isinstance(ar_data, dict):
            for pat, repl in ar_data.items():
                if not isinstance(pat, str) or not isinstance(repl, str):
                    errors.append(f"[{rel}] Non-string regex entry: {pat!r}")
                    continue
                try:
                    re.compile(pat)
                except re.error as exc:
                    errors.append(f"[{rel}] Invalid regex {pat!r}: {exc}")
                if REGEX_ZERO_GROUP_RE.search(repl):
                    errors.append(f"[{rel}] Regex replacement uses forbidden {{0}}/$0: {repl!r}")
                if PRES_FORM_RE.search(repl):
                    errors.append(f"[{rel}] Regex replacement contains Presentation Forms: {repl!r}")
                translated_count += 1
            continue

        # Key-value dict files (Strings/*.json, DetailStringsTranslate.json, etc.)
        if isinstance(ar_data, dict):
            if "plants" in ar_data and isinstance(ar_data["plants"], list):
                en_by_id = (
                    {p["seedType"]: p for p in en_data.get("plants", []) if isinstance(p, dict) and "seedType" in p}
                    if isinstance(en_data, dict)
                    else {}
                )
                for item in ar_data["plants"]:
                    if not isinstance(item, dict):
                        continue
                    sid = item.get("seedType")
                    en_item = en_by_id.get(sid, {})
                    for field in ("name", "introduce", "info", "cost"):
                        val = item.get(field)
                        if isinstance(val, str) and val.strip():
                            _check_string_pair(
                                str(en_item.get(field, "")),
                                val,
                                f"{rel}#seedType={sid}.{field}",
                                errors,
                                warnings,
                            )
                            translated_count += 1
            elif "zombies" in ar_data and isinstance(ar_data["zombies"], list):
                en_by_id = (
                    {z["theZombieType"]: z for z in en_data.get("zombies", []) if isinstance(z, dict) and "theZombieType" in z}
                    if isinstance(en_data, dict)
                    else {}
                )
                for item in ar_data["zombies"]:
                    if not isinstance(item, dict):
                        continue
                    zid = item.get("theZombieType")
                    en_item = en_by_id.get(zid, {})
                    for field in ("name", "introduce", "info"):
                        val = item.get(field)
                        if isinstance(val, str) and val.strip():
                            _check_string_pair(
                                str(en_item.get(field, "")),
                                val,
                                f"{rel}#zombie={zid}.{field}",
                                errors,
                                warnings,
                            )
                            translated_count += 1
            elif ar_path.name in ("glossary_ar.json", "locale.json", "names_ar.json"):
                continue
            elif any(isinstance(v, (dict, list)) for v in ar_data.values()):
                pairs: list[tuple[str, str, str]] = []
                _walk_nested_strings(ar_data, en_data if isinstance(en_data, dict) else {}, "", pairs)
                for sub_key, en_v, ar_v in pairs:
                    if sub_key in protected_names and ar_v != sub_key:
                        errors.append(f"[{rel}] Protected Enum name {sub_key!r} was translated to {ar_v!r}")
                    _check_string_pair(en_v, ar_v, f"{rel}#{sub_key}", errors, warnings)
                    translated_count += 1
            else:
                for k, v in ar_data.items():
                    if k in protected_names and v != k:
                        errors.append(f"[{rel}] Protected Enum name {k!r} was translated to {v!r}")
                    if isinstance(v, str) and v.strip():
                        en_v = en_data.get(k, "") if isinstance(en_data, dict) else ""
                        if isinstance(en_v, str):
                            _check_string_pair(en_v, v, f"{rel}#{k}", errors, warnings)
                        translated_count += 1

    # 4. Verify Android required overrides coverage
    req_path = LOC_EN / "Strings" / "android" / "android_required_overrides.json"
    if req_path.is_file():
        req_keys = _load_json(req_path, errors)
        ar_ts_path = LOC_AR / "Strings" / "core" / "translation_strings.json"
        ar_meta_path = LOC_AR / "Strings" / "android" / "android_metadata_strings.json"
        ar_ts = _load_json(ar_ts_path, errors) if ar_ts_path.is_file() else {}
        ar_meta = _load_json(ar_meta_path, errors) if ar_meta_path.is_file() else {}
        if isinstance(req_keys, list) and isinstance(ar_ts, dict) and isinstance(ar_meta, dict):
            missing_req = [k for k in req_keys if k not in ar_ts and k not in ar_meta]
            if missing_req:
                errors.append(f"Missing android_required_overrides keys: {missing_req[:10]}")

    # 5. Calculate coverage vs translatable EN entries (excluding non-translatable fallbacks)
    non_translatable = {
        "locale.json",
        "Strings/config/shooting_group_names.json",
        "Strings/config/custom_iz_level_map.json",
        "Strings/android/android_required_overrides.json",
        "Textures/Texture_TOC.json",
        "Editor/eventnode_port_map.json",
    }
    en_total = 0
    for en_path in sorted(LOC_EN.rglob("*.json")):
        rel_str = str(en_path.relative_to(LOC_EN)).replace("\\", "/")
        if rel_str in non_translatable:
            continue
        en_obj = _load_json(en_path, errors)
        if en_obj is not None:
            en_total += _count_translatable_en(en_obj, en_path.name, protected_names)
    cov_pct = (translated_count / en_total * 100.0) if en_total else 0.0

    print(
        f"QA Summary: {len(json_files)} JSON file(s), {translated_count}/{en_total} translated field(s) "
        f"({cov_pct:.2f}%), {len(warnings)} warning(s), {len(errors)} error(s)"
    )
    for w in warnings[:20]:
        print(f"  WARN: {w}")
    for e in errors[:30]:
        print(f"  ERR:  {e}", file=sys.stderr)

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
