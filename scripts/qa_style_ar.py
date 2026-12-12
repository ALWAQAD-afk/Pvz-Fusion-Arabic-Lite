#!/usr/bin/env python3
r"""Translation-quality lint for localization/ar/ (runs alongside qa_check_ar.py).

Catches the mistakes LLM translators repeat:
1. Chinese characters left inside Arabic values.
2. A literal backslash + n (JSON text `\\n`) instead of a real line break (JSON text `\n`).
3. Banned (religion / curse / afterlife) stems, matched per word with Arabic prefixes handled.
4. Line-break count different from the English source (warning).
5. Value identical to the English source (warning: probably untranslated).
6. Same <color=#...> category label written two different ways inside one file (warning).
7. Phonetic transliterations of ordinary English words (warning).

Usage:
    python3 scripts/qa_style_ar.py                      # whole localization/ar/
    python3 scripts/qa_style_ar.py --only abyss_buffs   # only paths containing this text
    python3 scripts/qa_style_ar.py --strict             # warnings also fail the run
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator

REPO_ROOT = Path(__file__).resolve().parent.parent
LOC_AR = REPO_ROOT / "localization" / "ar"
LOC_EN = REPO_ROOT / "localization" / "en"
BANNED_PATH = Path(__file__).resolve().parent / "qa_config" / "banned_terms_ar.json"
PHONETIC_PATH = Path(__file__).resolve().parent / "qa_config" / "phonetic_loanwords_ar.json"
PROTECTED_ENUMS_PATH = LOC_EN / "Strings" / "config" / "shooting_group_names.json"

SKIP_FILES = {"glossary_ar.json", "locale.json", "shooting_group_names.json"}
REGEX_FILES = {"translation_regexs.json", "customlevel_regexs.json"}
ID_FIELDS = ("seedType", "theZombieType")

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
LITERAL_BACKSLASH_N = "\\n"  # a backslash followed by the letter n
TAG_OR_PLACEHOLDER_RE = re.compile(r"<[^>]+>|\{[^}]*\}|%[sdf]")
LABEL_RE = re.compile(r"^<color=(#[0-9a-fA-F]{3,8})>([^<:]+):</color>")
ARABIC_WORD_RE = re.compile(r"[\u0621-\u064A]+")
DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
PREFIXES = ("", "و", "ف", "ب", "ل", "ك", "ال", "وال", "فال", "بال", "كال", "لل", "ولل", "فلل")
SUFFIXES = ("", "ا", "ان", "ين", "ون", "ات")


def _norm(text: str) -> str:
    text = DIACRITICS_RE.sub("", text)
    for src in "أإآٱ":
        text = text.replace(src, "ا")
    return text.replace("ى", "ي").replace("ة", "ه")


def load_banned() -> set[str]:
    if not BANNED_PATH.is_file():
        print(f"ERR: {BANNED_PATH} not found.", file=sys.stderr)
        sys.exit(1)
    data = json.loads(BANNED_PATH.read_text(encoding="utf-8"))
    return {_norm(t) for t in data if isinstance(t, str) and t.strip()}


def banned_hits(text: str, banned: set[str]) -> list[str]:
    hits: list[str] = []
    for token in ARABIC_WORD_RE.findall(_norm(text)):
        for prefix in PREFIXES:
            if not token.startswith(prefix):
                continue
            stem = token[len(prefix):]
            if stem in banned:
                hits.append(token)
                break
            matched_suffix = False
            for suffix in SUFFIXES[1:]:
                if stem.endswith(suffix) and len(stem) - len(suffix) >= 3 and stem[:-len(suffix)] in banned:
                    hits.append(token)
                    matched_suffix = True
                    break
            if matched_suffix:
                break
    return hits


def load_phonetic_loanwords() -> set[str]:
    if not PHONETIC_PATH.is_file():
        return set()
    data = json.loads(PHONETIC_PATH.read_text(encoding="utf-8"))
    return {_norm(t) for t in data if isinstance(t, str) and t.strip()}


def phonetic_hits(text: str, loanwords: set[str]) -> list[str]:
    if not loanwords:
        return []
    hits: list[str] = []
    for token in ARABIC_WORD_RE.findall(_norm(text)):
        for prefix in PREFIXES:
            if token.startswith(prefix) and token[len(prefix):] in loanwords:
                hits.append(token)
                break
    return hits


def _snip(text: str, limit: int = 70) -> str:
    return repr(text if len(text) <= limit else text[: limit - 3] + "...")


def load_protected_enums() -> set[str]:
    if not PROTECTED_ENUMS_PATH.is_file():
        return set()
    data = json.loads(PROTECTED_ENUMS_PATH.read_text(encoding="utf-8"))
    return {t for t in data if isinstance(t, str)}


def iter_pairs(
    ar: Any,
    en: Any,
    path: str = "",
    protected_keys: set[str] | None = None,
) -> Iterator[tuple[str, str, str]]:
    """Yield (path, english_value, arabic_value) for every string leaf in the Arabic data."""
    if isinstance(ar, dict):
        for key, value in ar.items():
            if key in ("source", "titles") or (protected_keys and key in protected_keys):
                continue
            en_child = en.get(key) if isinstance(en, dict) else None
            yield from iter_pairs(value, en_child, f"{path}.{key}" if path else str(key), protected_keys)
    elif isinstance(ar, list):
        en_by_id: dict[tuple[str, Any], Any] = {}
        if isinstance(en, list):
            for item in en:
                if isinstance(item, dict):
                    for field in ID_FIELDS:
                        if field in item:
                            en_by_id[(field, item[field])] = item
        for idx, value in enumerate(ar):
            en_child = None
            if isinstance(value, dict):
                for field in ID_FIELDS:
                    if field in value and (field, value[field]) in en_by_id:
                        en_child = en_by_id[(field, value[field])]
            if en_child is None and isinstance(en, list) and idx < len(en):
                en_child = en[idx]
            yield from iter_pairs(value, en_child, f"{path}[{idx}]", protected_keys)
    elif isinstance(ar, str):
        yield path, (en if isinstance(en, str) else ""), ar


def lint_pair(
    label: str,
    en_val: str,
    ar_val: str,
    banned: set[str],
    phonetic: set[str],
    is_regex_file: bool,
    errors: list[str],
    warnings: list[str],
) -> None:
    if not ar_val.strip():
        return

    if CJK_RE.search(ar_val):
        errors.append(f"[{label}] Chinese characters left in Arabic value: {_snip(ar_val)}")

    if not is_regex_file:
        if LITERAL_BACKSLASH_N in ar_val and LITERAL_BACKSLASH_N not in en_val:
            errors.append(
                f"[{label}] Literal backslash-n found (JSON text has two backslashes). "
                f"Use a single-backslash line break like the English source: {_snip(ar_val)}"
            )
        if en_val and en_val.count("\n") != ar_val.count("\n"):
            warnings.append(
                f"[{label}] Line-break count differs: EN={en_val.count(chr(10))} vs AR={ar_val.count(chr(10))}"
            )

    hits = banned_hits(ar_val, banned)
    if hits:
        errors.append(f"[{label}] Banned religion/curse/afterlife wording {sorted(set(hits))}: {_snip(ar_val)}")

    p_hits = phonetic_hits(ar_val, phonetic)
    if p_hits:
        warnings.append(f"[{label}] Phonetic transliteration of ordinary English word {sorted(set(p_hits))}: {_snip(ar_val)}")

    if en_val and ar_val.strip() == en_val.strip():
        visible = TAG_OR_PLACEHOLDER_RE.sub("", en_val)
        if len(re.findall(r"[A-Za-z]{3,}", visible)) >= 2:
            warnings.append(f"[{label}] Identical to English source (untranslated?): {_snip(ar_val)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Translation-quality lint for localization/ar/")
    parser.add_argument("--only", action="append", default=[], help="only check files whose path contains this text")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--max-lines", type=int, default=40, help="max problem lines to print per severity")
    args = parser.parse_args()

    if not LOC_AR.is_dir():
        print(f"ERROR: {LOC_AR} does not exist.", file=sys.stderr)
        return 1

    banned = load_banned()
    phonetic = load_phonetic_loanwords()
    protected_keys = load_protected_enums()
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0

    for ar_path in sorted(LOC_AR.rglob("*.json")):
        if ar_path.name in SKIP_FILES:
            continue
        rel = ar_path.relative_to(LOC_AR).as_posix()
        if args.only and not any(fragment in rel for fragment in args.only):
            continue

        try:
            ar_data = json.loads(ar_path.read_text(encoding="utf-8"))
        except Exception as exc:  # qa_check_ar.py reports JSON syntax errors in detail
            warnings.append(f"[{rel}] Could not parse JSON: {exc}")
            continue

        en_path = LOC_EN / rel
        en_data: Any = None
        if en_path.is_file():
            try:
                en_data = json.loads(en_path.read_text(encoding="utf-8"))
            except Exception:
                en_data = None

        is_regex_file = ar_path.name in REGEX_FILES
        labels: dict[str, Counter] = defaultdict(Counter)

        for sub_path, en_val, ar_val in iter_pairs(ar_data, en_data, protected_keys=protected_keys):
            checked += 1
            lint_pair(f"{rel}#{sub_path}", en_val, ar_val, banned, phonetic, is_regex_file, errors, warnings)
            match = LABEL_RE.match(ar_val)
            if match:
                labels[match.group(1).lower()][match.group(2).strip()] += 1

        for color, counter in labels.items():
            if len(counter) > 1:
                variants = ", ".join(f"{name} x{count}" for name, count in counter.most_common())
                warnings.append(f"[{rel}] Category label for color {color} is inconsistent: {variants}")

    print(
        f"Style QA: {checked} string(s) checked, {len(errors)} error(s), {len(warnings)} warning(s)"
    )
    for warning in warnings[: args.max_lines]:
        print(f"  WARN: {warning}")
    for error in errors[: args.max_lines]:
        print(f"  ERR:  {error}", file=sys.stderr)

    failed = bool(errors) or (args.strict and bool(warnings))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
