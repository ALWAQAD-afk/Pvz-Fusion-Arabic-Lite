"""Layout-aware RTL line-wrapping, alignment decision, and build-time report helpers.

Loads ``localization/<locale>/layout_wrap.json`` (when present), resolves
``wrap_width`` and alignment policy per scope, pattern, or exact key override,
and writes ``tmp/layout_report.txt``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .rtl_shaping import RTL_CHAR_RE, align_right_rtl, shape_rtl_for_unity

_TAG_RE = re.compile(r"<[^>]+>")
_CENTER_ALIGN_TAG_RE = re.compile(r"<align=center>", re.IGNORECASE)
_ANY_ALIGN_TAG_RE = re.compile(r"<align=", re.IGNORECASE)
_VALID_ALIGN_POLICIES = frozenset({"auto", "right", "center", "untouched"})


def _visible_text(text: str) -> str:
    return _TAG_RE.sub("", text).strip()


def _logical_line_count(text: str) -> int:
    if not text:
        return 0
    if "\\n" in text and "\n" not in text:
        return text.count("\\n") + 1
    return text.count("\n") + 1


def _is_multiline(text: str) -> bool:
    return "\n" in text or "\\n" in text


@dataclass(frozen=True)
class WrapRecord:
    scope: str
    key: str
    wrap_width: int
    before_lines: int
    after_lines: int

    @property
    def added_lines(self) -> int:
        return max(0, self.after_lines - self.before_lines)


class LayoutWrapConfig:
    """Resolve ``wrap_width`` & alignment from ``layout_wrap.json`` and record stats."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data if isinstance(data, dict) else {}
        self.default: int | None = self._parse_width(raw.get("default"))
        self.scopes: dict[str, int | None] = {
            str(k): self._parse_width(v)
            for k, v in (raw.get("scopes") or {}).items()
            if isinstance(k, str)
        }
        self.overrides: dict[str, int | None] = {
            str(k): self._parse_width(v)
            for k, v in (raw.get("overrides") or {}).items()
            if isinstance(k, str)
        }
        self.patterns: list[dict[str, Any]] = []
        for rule in raw.get("patterns") or []:
            if not isinstance(rule, dict):
                continue
            compiled: dict[str, Any] = {
                "scopes": set(rule["scopes"]) if isinstance(rule.get("scopes"), list) else None,
                "scope": rule.get("scope") if isinstance(rule.get("scope"), str) else None,
                "key_regex": re.compile(rule["key_regex"]) if isinstance(rule.get("key_regex"), str) else None,
                "text_regex": re.compile(rule["text_regex"]) if isinstance(rule.get("text_regex"), str) else None,
                "min_len": rule.get("min_len") if isinstance(rule.get("min_len"), int) else None,
                "max_len": rule.get("max_len") if isinstance(rule.get("max_len"), int) else None,
                "require_space": bool(rule.get("require_space", False)),
                "single_line_only": bool(rule.get("single_line_only", False)),
                "wrap_width": self._parse_width(rule.get("wrap_width")),
            }
            self.patterns.append(compiled)

        align_raw = raw.get("align") if isinstance(raw.get("align"), dict) else {}
        default_align = str(align_raw.get("default", "auto")).lower()
        self.align_default: str = default_align if default_align in _VALID_ALIGN_POLICIES else "auto"
        self.align_scopes: dict[str, str] = {
            str(k): str(v).lower()
            for k, v in (align_raw.get("scopes") or {}).items()
            if isinstance(k, str) and str(v).lower() in _VALID_ALIGN_POLICIES
        }
        self.align_overrides: dict[str, str] = {
            str(k): str(v).lower()
            for k, v in (align_raw.get("overrides") or {}).items()
            if isinstance(k, str) and str(v).lower() in _VALID_ALIGN_POLICIES
        }

        self.records: list[WrapRecord] = []
        self.align_counts: dict[str, int] = {"right": 0, "center": 0, "untouched": 0}
        self.align_examples: dict[str, list[tuple[str, str, str]]] = {
            "right": [],
            "center": [],
            "untouched": [],
        }

    @staticmethod
    def _parse_width(value: Any) -> int | None:
        if value is None or value is False:
            return None
        if isinstance(value, int):
            return value if value > 0 else None
        return None

    @classmethod
    def from_file(cls, path: Path | None) -> "LayoutWrapConfig":
        if path is None or not path.is_file():
            return cls({})
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return cls(data)

    @classmethod
    def for_data_dir(cls, data_dir: Path | None) -> "LayoutWrapConfig":
        """Locate ``layout_wrap.json`` in *data_dir* or its parent locale folder."""
        if data_dir is None:
            return cls({})
        candidates = [
            data_dir / "layout_wrap.json",
            data_dir.parent / "layout_wrap.json",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return cls.from_file(candidate)
        return cls({})

    def resolve(self, scope: str, key: str = "", text: str = "") -> int | None:
        """Resolve ``wrap_width`` with priority: overrides > patterns > scopes > default."""
        scoped_key = f"{scope}::{key}" if key else ""
        if scoped_key and scoped_key in self.overrides:
            return self.overrides[scoped_key]
        if key and key in self.overrides:
            return self.overrides[key]

        vis = _visible_text(text) if text else ""
        vis_len = len(vis)
        has_nl = _is_multiline(text)

        for rule in self.patterns:
            if rule["scope"] is not None and rule["scope"] != scope:
                continue
            if rule["scopes"] is not None and scope not in rule["scopes"]:
                continue
            if rule["key_regex"] is not None and not rule["key_regex"].search(key):
                continue
            if rule["text_regex"] is not None and not rule["text_regex"].search(vis):
                continue
            if rule["single_line_only"] and has_nl:
                continue
            if rule["require_space"] and " " not in vis:
                continue
            if rule["min_len"] is not None and vis_len < rule["min_len"]:
                continue
            if rule["max_len"] is not None and vis_len > rule["max_len"]:
                continue
            return rule["wrap_width"]

        if scope in self.scopes:
            return self.scopes[scope]
        return self.default

    def resolve_align_policy(self, scope: str, key: str = "") -> str:
        """Resolve alignment policy: overrides > scopes > default."""
        scoped_key = f"{scope}::{key}" if key else ""
        if scoped_key and scoped_key in self.align_overrides:
            return self.align_overrides[scoped_key]
        if key and key in self.align_overrides:
            return self.align_overrides[key]
        if scope in self.align_scopes:
            return self.align_scopes[scope]
        return self.align_default

    def record_alignment(self, decision: str, scope: str, key: str = "", text: str = "") -> None:
        bucket = decision if decision in self.align_counts else "untouched"
        self.align_counts[bucket] += 1
        if len(self.align_examples[bucket]) < 10:
            clean_key = (key or "").replace("\r", "").replace("\n", "\\n").replace("\t", " ")[:60]
            preview = _visible_text(text).replace("\r", "").replace("\n", "\\n").replace("\t", " ")[:60]
            self.align_examples[bucket].append((scope, clean_key, preview))

    def apply_alignment(
        self,
        text: str,
        scope: str,
        key: str = "",
        *,
        component_align: str | None = None,
        allow_rich_tag: bool = True,
    ) -> tuple[str, str]:
        """Decide and apply RTL alignment for *text*, returning ``(result_text, decision)``.

        *component_align*, when known from a Unity TMP MonoBehaviour, is one of
        ``"left"``, ``"justified"``, ``"center"``, ``"right"``, or ``"other"``.
        """
        if not text or not RTL_CHAR_RE.search(text):
            return text, "untouched"

        policy = self.resolve_align_policy(scope, key)
        if policy == "untouched":
            self.record_alignment("untouched", scope, key, text)
            return text, "untouched"
        if policy == "center":
            self.record_alignment("center", scope, key, text)
            return text, "center"

        # Known component alignment (TMP MonoBehaviour read from data.unity3d)
        if component_align is not None:
            if component_align == "center":
                self.record_alignment("center", scope, key, text)
                return text, "center"
            if component_align == "right":
                self.record_alignment("untouched", scope, key, text)
                return text, "untouched"
            if component_align in ("left", "justified"):
                result = align_right_rtl(text) if allow_rich_tag else text
                self.record_alignment("right", scope, key, text)
                return result, "right"
            self.record_alignment("untouched", scope, key, text)
            return text, "untouched"

        # Unknown component (metadata, TextAssets, composed strings)
        if not allow_rich_tag:
            self.record_alignment("untouched", scope, key, text)
            return text, "untouched"

        if policy == "right":
            if _CENTER_ALIGN_TAG_RE.search(text) and not _is_multiline(text):
                self.record_alignment("center", scope, key, text)
                return text, "center"
            result = align_right_rtl(text)
            decision = "right" if result != text or "<align=right>" in result.lower() else "untouched"
            self.record_alignment(decision, scope, key, text)
            return result, decision

        # policy == "auto" for unknown component:
        # Right-align multiline text only (when it doesn't already carry an explicit <align=>
        # or when </align> reverts to default left). Leave single-line titles/buttons untouched.
        if _is_multiline(text):
            if not _ANY_ALIGN_TAG_RE.search(text) or "</align>" in text.lower():
                result = align_right_rtl(text)
                self.record_alignment("right", scope, key, text)
                return result, "right"
            if _CENTER_ALIGN_TAG_RE.search(text):
                self.record_alignment("center", scope, key, text)
                return text, "center"
            self.record_alignment("untouched", scope, key, text)
            return text, "untouched"

        if _CENTER_ALIGN_TAG_RE.search(text):
            self.record_alignment("center", scope, key, text)
            return text, "center"
        self.record_alignment("untouched", scope, key, text)
        return text, "untouched"

    def shape(self, text: str, scope: str, key: str = "") -> str:
        """Resolve ``wrap_width``, shape RTL text, and record if wrapping added lines."""
        if not text or not RTL_CHAR_RE.search(text):
            return text
        wrap_width = self.resolve(scope=scope, key=key, text=text)
        before_lines = _logical_line_count(text)
        shaped = shape_rtl_for_unity(text, wrap_width=wrap_width)
        after_lines = _logical_line_count(shaped)
        if wrap_width is not None and after_lines > before_lines:
            self.records.append(
                WrapRecord(
                    scope=scope,
                    key=key or _visible_text(text)[:40],
                    wrap_width=wrap_width,
                    before_lines=before_lines,
                    after_lines=after_lines,
                )
            )
        return shaped

    def write_report(self, report_path: Path, *, append_existing: bool = False) -> int:
        """Write ``tmp/layout_report.txt`` sorted by ``added_lines`` descending, plus alignment summary."""
        merged: dict[tuple[str, str, int], tuple[int, int]] = {}
        align_counts = dict(self.align_counts)
        align_examples: dict[str, list[tuple[str, str, str]]] = {
            k: list(v) for k, v in self.align_examples.items()
        }

        if append_existing and report_path.is_file():
            section = "wrap"
            current_bucket: str | None = None
            for line in report_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("# === ALIGNMENT SUMMARY ==="):
                    section = "align"
                    continue
                if section == "align":
                    if line.startswith("# align_count\t"):
                        parts = line.split("\t")
                        if len(parts) >= 3 and parts[1] in align_counts:
                            try:
                                align_counts[parts[1]] += int(parts[2])
                            except ValueError:
                                pass
                    elif line.startswith("# examples: "):
                        current_bucket = line.split(": ", 1)[1].strip()
                    elif current_bucket in align_examples and line and not line.startswith("#"):
                        parts = line.split("\t")
                        if len(parts) >= 3 and len(align_examples[current_bucket]) < 10:
                            align_examples[current_bucket].append((parts[0], parts[1], parts[2]))
                    continue
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 6 and parts[0] in ("", "[>4]"):
                    try:
                        scope, key, width, total_lines, added = (
                            parts[1],
                            parts[2],
                            int(parts[3]),
                            int(parts[4]),
                            int(parts[5]),
                        )
                        merged[(scope, key, width)] = (total_lines, added)
                    except ValueError:
                        continue

        for rec in self.records:
            clean_key = rec.key.replace("\r", "").replace("\n", "\\n").replace("\t", " ")
            k = (rec.scope, clean_key, rec.wrap_width)
            prev = merged.get(k)
            if prev is None or rec.added_lines > prev[1]:
                merged[k] = (rec.after_lines, rec.added_lines)

        sorted_items = sorted(
            merged.items(),
            key=lambda item: (-item[1][1], -item[1][0], item[0][0], item[0][1]),
        )
        over_four = [item for item in sorted_items if item[1][1] > 4]

        report_path.parent.mkdir(parents=True, exist_ok=True)
        out_lines = [
            f"# Layout Wrap Report — total wrapped: {len(sorted_items)}, added_lines > 4: {len(over_four)}",
            "# flag\tscope\tkey\twrap_width\tlines\tadded_lines",
        ]
        if over_four:
            out_lines.append("# === HIGHLIGHTED (added_lines > 4) ===")
            for (scope, key, width), (total_lines, added) in over_four:
                out_lines.append(f"[>4]\t{scope}\t{key}\t{width}\t{total_lines}\t{added}")
            out_lines.append("# === ALL OTHER WRAPPED STRINGS (added_lines <= 4) ===")
        for (scope, key, width), (total_lines, added) in sorted_items:
            if added <= 4:
                out_lines.append(f"\t{scope}\t{key}\t{width}\t{total_lines}\t{added}")

        out_lines.append("")
        out_lines.append("# === ALIGNMENT SUMMARY ===")
        for bucket in ("right", "center", "untouched"):
            out_lines.append(f"# align_count\t{bucket}\t{align_counts[bucket]}")
        for bucket in ("right", "center", "untouched"):
            out_lines.append(f"# examples: {bucket}")
            for scope, key, preview in align_examples[bucket][:10]:
                out_lines.append(f"{scope}\t{key}\t{preview}")

        report_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        return len(sorted_items)
