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
    r"(\{\d+(?:,[^}:]+)?(?::[^}]+)?\}|%(?:\d+\$)?[+\-#0 ]*(?:\d+)?(?:\.\d+)?[sdfuxX])"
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

    # Verify any opened <color> or <b> has matching close in AR if EN had balanced tags
    for tag in ("color", "b", "i", "u"):
        opens = len(re.findall(rf"<{tag}(?:=[^>]*)?>", ar_val, re.IGNORECASE))
        closes = len(re.findall(rf"</{tag}>", ar_val, re.IGNORECASE))
        if opens != closes:
            errors.append(f"[{label}] Unbalanced <{tag}> tags in AR ({opens} open vs {closes} close)")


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
            else:
                for k, v in ar_data.items():
                    if k in protected_names and v != k:
                        errors.append(f"[{rel}] Protected Enum name {k!r} was translated to {v!r}")
                    if isinstance(v, str) and v.strip():
                        en_v = en_data.get(k, "") if isinstance(en_data, dict) else ""
                        if isinstance(en_v, str):
                            _check_string_pair(en_v, v, f"{rel}#{k}", errors, warnings)
                        translated_count += 1

    print(
        f"QA Summary: {len(json_files)} JSON file(s), {translated_count} translated field(s), "
        f"{len(warnings)} warning(s), {len(errors)} error(s)"
    )
    for w in warnings[:20]:
        print(f"  WARN: {w}")
    for e in errors[:30]:
        print(f"  ERR:  {e}", file=sys.stderr)

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
