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
8. Canonical plant/zombie names from names_ar.json when Chinese base name is in the key (warning).
9. Number multiset parity with English source (error).
10. Opening rich-text tags (including attributes) parity with English source (warning).
11. Missing short title prefix colon compared to English source (warning).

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
GLOSSARY_PATH = LOC_AR / "glossary_ar.json"
NAMES_PATH = LOC_AR / "names_ar.json"
PROTECTED_ENUMS_PATH = LOC_EN / "Strings" / "config" / "shooting_group_names.json"

SKIP_FILES = {"glossary_ar.json", "locale.json", "shooting_group_names.json", "names_ar.json", "layout_wrap.json"}
REGEX_FILES = {"translation_regexs.json", "customlevel_regexs.json"}
ID_FIELDS = ("seedType", "theZombieType")

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
LITERAL_BACKSLASH_N = "\\n"  # a backslash followed by the letter n
TAG_OR_PLACEHOLDER_RE = re.compile(r"<[^>]+>|\{[^}]*\}|%[sdf]")
RICH_TAG_RE = re.compile(r"</?[a-zA-Z][^>\n]*>")
OPEN_TAG_RE = re.compile(r"<([a-zA-Z][^>\n]*)>")
PLACEHOLDER_RE = re.compile(r"\{[^}]*\}|\$\d+|%(?:\d+\$)?[+\-#0]*(?:\d+)?(?:\.\d+)?[sdfuxX]")
ARABIC_INDIC_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
K_NUM_RE = re.compile(r"(?<![a-zA-Z0-9.])(\d+(?:\.\d+)?)[kK]\b")
NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
TITLE_PREFIX_RE = re.compile(r"^([^:\n]{1,20}):(?![/0-9])")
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
    for raw_token in ARABIC_WORD_RE.findall(DIACRITICS_RE.sub("", text)):
        # Exempt exact machine noun "آلة" (with prefixes), which collides with normalized "إله" (اله).
        if any(raw_token.startswith(p) and raw_token[len(p):] == "آلة" for p in PREFIXES):
            continue
        token = _norm(raw_token)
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


def load_glossary_words() -> set[str]:
    if not GLOSSARY_PATH.is_file():
        return set()
    data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    words: set[str] = set()

    def _walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for v in obj:
                _walk(v)
        elif isinstance(obj, str):
            for tok in ARABIC_WORD_RE.findall(_norm(obj)):
                words.add(tok)
                for prefix in PREFIXES:
                    if tok.startswith(prefix) and len(tok) - len(prefix) >= 2:
                        words.add(tok[len(prefix):])

    _walk(data)
    return words


def phonetic_hits(text: str, loanwords: set[str], glossary_words: set[str] | None = None) -> list[str]:
    if not loanwords:
        return []
    gwords = glossary_words or set()
    hits: list[str] = []
    for token in ARABIC_WORD_RE.findall(_norm(text)):
        if token in gwords:
            continue
        for prefix in PREFIXES:
            if not token.startswith(prefix):
                continue
            stem = token[len(prefix):]
            if stem in gwords:
                break
            if stem in loanwords:
                hits.append(token)
                break
    return hits


NAME_SUFFIX_STOPWORDS = {"الفائق", "الفائقه", "الخارق", "الخارقه", "فائق", "فائقه", "خارق", "خارقه"}
NAME_WORD_PREFIXES = ("وال", "بال", "ولل", "ال", "لل", "و", "ب", "ل")


def _ar_name_tokens(text: str) -> list[str]:
    out: list[str] = []
    for word in ARABIC_WORD_RE.findall(_norm(text)):
        if word in NAME_SUFFIX_STOPWORDS:
            continue
        for prefix in NAME_WORD_PREFIXES:
            if word.startswith(prefix) and len(word) - len(prefix) >= 2:
                word = word[len(prefix):]
                break
        out.append(word)
    return out


def load_frozen_names() -> tuple[dict[str, tuple[str, list[str]]], re.Pattern[str] | None]:
    if not NAMES_PATH.is_file():
        return {}, None
    raw = json.loads(NAMES_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not raw:
        return {}, None
    names_map = {k: (v, _ar_name_tokens(v)) for k, v in raw.items() if isinstance(k, str) and isinstance(v, str) and v.strip()}
    if not names_map:
        return {}, None
    pat = re.compile("|".join(re.escape(k) for k in sorted(names_map, key=len, reverse=True)))
    return names_map, pat


def frozen_name_misses(
    key_text: str,
    ar_val: str,
    names_map: dict[str, tuple[str, list[str]]],
    names_re: re.Pattern[str] | None,
) -> list[tuple[str, str]]:
    if not names_re or not CJK_RE.search(key_text):
        return []
    found = names_re.findall(key_text)
    if not found:
        return []
    ar_toks = _ar_name_tokens(ar_val)
    misses: list[tuple[str, str]] = []
    for zh in dict.fromkeys(found):
        canon, ct = names_map[zh]
        n = len(ct)
        if not n or not any(ar_toks[i : i + n] == ct for i in range(len(ar_toks) - n + 1)):
            misses.append((zh, canon))
    return misses


def _expand_k_match(match: re.Match[str]) -> str:
    val = float(match.group(1)) * 1000
    rounded = round(val)
    if abs(val - rounded) < 1e-9:
        return str(int(rounded))
    return str(val)


def extract_nums(text: str, expand_k: bool = False) -> Counter[str]:
    cleaned = RICH_TAG_RE.sub(" ", text)
    cleaned = PLACEHOLDER_RE.sub(" ", cleaned)
    cleaned = cleaned.translate(ARABIC_INDIC_TRANS)
    if expand_k:
        cleaned = K_NUM_RE.sub(_expand_k_match, cleaned)
    return Counter(num.replace(",", "") for num in NUM_RE.findall(cleaned))


def extract_open_tags(text: str) -> Counter[str]:
    return Counter(f"<{match.group(1).strip().lower()}>" for match in OPEN_TAG_RE.finditer(text))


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
    key_text: str,
    en_val: str,
    ar_val: str,
    banned: set[str],
    phonetic: set[str],
    glossary_words: set[str],
    names_map: dict[str, tuple[str, list[str]]],
    names_re: re.Pattern[str] | None,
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

    p_hits = phonetic_hits(ar_val, phonetic, glossary_words)
    if p_hits:
        warnings.append(f"[{label}] Phonetic transliteration of ordinary English word {sorted(set(p_hits))}: {_snip(ar_val)}")

    for zh, canon in frozen_name_misses(key_text, ar_val, names_map, names_re):
        warnings.append(f"[{label}] Frozen name mismatch for {zh!r} (expected {canon!r}): {_snip(ar_val)}")

    if en_val.strip():
        en_nums = extract_nums(en_val, expand_k=False)
        ar_nums = extract_nums(ar_val, expand_k=False)
        nums_match = (en_nums == ar_nums) or (
            extract_nums(en_val, expand_k=True) == extract_nums(ar_val, expand_k=True)
        )
        if not nums_match and not is_regex_file and CJK_RE.search(key_text):
            key_nums = extract_nums(key_text, expand_k=False)
            if key_nums and ar_nums == key_nums and en_nums != key_nums:
                nums_match = True
        if not nums_match:
            errors.append(
                f"[{label}] Number mismatch: EN={dict(en_nums)} vs AR={dict(ar_nums)}: {_snip(ar_val)}"
            )

        en_tags = extract_open_tags(en_val)
        ar_tags = extract_open_tags(ar_val)
        tags_match = en_tags == ar_tags
        if not tags_match and not is_regex_file and CJK_RE.search(key_text):
            key_tags = extract_open_tags(key_text)
            if key_tags and ar_tags == key_tags and en_tags != key_tags:
                tags_match = True
        if not tags_match:
            warnings.append(f"[{label}] Opening tag mismatch: EN={dict(en_tags)} vs AR={dict(ar_tags)}")

        en_vis = PLACEHOLDER_RE.sub("", RICH_TAG_RE.sub("", en_val)).lstrip()
        ar_vis = PLACEHOLDER_RE.sub("", RICH_TAG_RE.sub("", ar_val)).lstrip()
        title_match = TITLE_PREFIX_RE.match(en_vis)
        if title_match and ":" not in ar_vis[:25] and "：" not in ar_vis[:25]:
            warnings.append(
                f"[{label}] Missing title prefix colon (EN starts with {title_match.group(1)!r}:): {_snip(ar_val)}"
            )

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
    glossary_words = load_glossary_words()
    names_map, names_re = load_frozen_names()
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
            lint_pair(
                f"{rel}#{sub_path}",
                sub_path,
                en_val,
                ar_val,
                banned,
                phonetic,
                glossary_words,
                names_map,
                names_re,
                is_regex_file,
                errors,
                warnings,
            )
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
