"""Layout-aware RTL line-wrapping configuration and build-time report helpers.

Loads ``localization/<locale>/layout_wrap.json`` (when present) and resolves
``wrap_width`` per scope, pattern, or exact key override before calling
``shape_rtl_for_unity``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .rtl_shaping import RTL_CHAR_RE, shape_rtl_for_unity

_TAG_RE = re.compile(r"<[^>]+>")


def _visible_text(text: str) -> str:
    return _TAG_RE.sub("", text).strip()


def _logical_line_count(text: str) -> int:
    if not text:
        return 0
    if "\\n" in text and "\n" not in text:
        return text.count("\\n") + 1
    return text.count("\n") + 1


@dataclass(frozen=True)
class WrapRecord:
    scope: str
    key: str
    wrap_width: int
    lines: int


class LayoutWrapConfig:
    """Resolve ``wrap_width`` from ``layout_wrap.json`` and record wrapped strings."""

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
        self.records: list[WrapRecord] = []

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
        has_nl = "\n" in text or "\\n" in text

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

    def shape(self, text: str, scope: str, key: str = "") -> str:
        """Resolve ``wrap_width``, shape RTL text, and record if wrapping occurred."""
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
                    lines=after_lines,
                )
            )
        return shaped

    def write_report(self, report_path: Path, *, append_existing: bool = False) -> int:
        """Write ``tmp/layout_report.txt`` sorted by line count descending, highlighting >4 lines."""
        merged: dict[tuple[str, str, int], int] = {}
        if append_existing and report_path.is_file():
            for line in report_path.read_text(encoding="utf-8").splitlines():
                if not line or line.startswith("#") or line.startswith("="):
                    continue
                parts = line.split("\t")
                if len(parts) >= 5 and parts[0] in ("", "[>4]"):
                    try:
                        merged[(parts[1], parts[2], int(parts[3]))] = int(parts[4])
                    except ValueError:
                        continue
        for rec in self.records:
            clean_key = rec.key.replace("\r", "").replace("\n", "\\n").replace("\t", " ")
            k = (rec.scope, clean_key, rec.wrap_width)
            merged[k] = max(merged.get(k, 0), rec.lines)

        sorted_items = sorted(
            merged.items(),
            key=lambda item: (-item[1], item[0][0], item[0][1]),
        )
        over_four = [item for item in sorted_items if item[1] > 4]

        report_path.parent.mkdir(parents=True, exist_ok=True)
        out_lines = [
            f"# Layout Wrap Report — total wrapped: {len(sorted_items)}, over 4 lines: {len(over_four)}",
            "# flag\tscope\tkey\twrap_width\tlines",
        ]
        if over_four:
            out_lines.append("# === HIGHLIGHTED (>4 lines) ===")
            for (scope, key, width), lines in over_four:
                out_lines.append(f"[>4]\t{scope}\t{key}\t{width}\t{lines}")
            out_lines.append("# === ALL OTHER WRAPPED STRINGS (<=4 lines) ===")
        for (scope, key, width), lines in sorted_items:
            if lines <= 4:
                out_lines.append(f"\t{scope}\t{key}\t{width}\t{lines}")

        report_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        return len(sorted_items)
