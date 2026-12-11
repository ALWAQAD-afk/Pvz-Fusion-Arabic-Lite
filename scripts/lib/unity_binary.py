"""Binary MonoBehaviour text splicing and pure Almanac patching helpers."""

from __future__ import annotations

import re
import struct
from typing import Any

from .common import NORMALIZE_PERCENT_SIZE_RE, clean_size_tags, normalize_almanac_text
from .layout_wrap import LayoutWrapConfig

TEXT_OFFSET = 88
UI_TEXT_OFFSET = 144
INPUT_FIELD_MARKER = struct.pack("<I", 0x3F40C0C1)

_TMP_H_ALIGN_NAMES: dict[int, str] = {
    1: "left",
    2: "center",
    4: "right",
    8: "justified",
    16: "flush",
    32: "geometry",
}
_TMP_V_ALIGN_VALUES = frozenset({256, 512, 1024, 2048, 4096, 8192})


def serialized_string(value: str) -> bytes:
    """Encode a Unity 4-byte-aligned length-prefixed UTF-8 string."""
    encoded = value.encode("utf-8")
    field = struct.pack("<i", len(encoded)) + encoded
    return field + b"\0" * ((-len(field)) & 3)


def _read_length_prefixed_utf8(raw: bytes, offset: int) -> tuple[str, int] | None:
    if len(raw) < offset + 4:
        return None
    length = struct.unpack_from("<i", raw, offset)[0]
    if length < 0:
        return None
    start = offset + 4
    end = start + length
    if end > len(raw):
        return None
    padded_end = end + ((-length) & 3)
    if padded_end > len(raw):
        return None
    try:
        value = raw[start:end].decode("utf-8")
    except UnicodeDecodeError:
        return None
    return value, padded_end


def read_tmp_text(raw: bytes) -> tuple[str, int] | None:
    """Read m_text from a serialized TextMeshPro / TextMeshProUGUI MonoBehaviour."""
    return _read_length_prefixed_utf8(raw, TEXT_OFFSET)


def replace_tmp_text(raw: bytes, value: str) -> bytes:
    """Replace m_text inside a serialized TextMeshPro MonoBehaviour."""
    parsed = read_tmp_text(raw)
    if parsed is None:
        raise ValueError("object does not contain a supported TMP text field")
    _old, old_end = parsed
    return raw[:TEXT_OFFSET] + serialized_string(value) + raw[old_end:]


def read_tmp_alignment(raw: bytes) -> tuple[int, str, int, int] | None:
    """Locate and read TMP (m_HorizontalAlignment, m_VerticalAlignment, m_textAlignment).

    Returns ``(offset, h_align_name, v_align, text_align)`` when the exact TMP
    bitmask invariant ``text_align == (h_align | v_align)`` matches, else ``None``.
    """
    parsed = read_tmp_text(raw)
    if parsed is None:
        return None
    _text, text_end = parsed
    # Standard TMP 3.x offset is text_end + 220 (after m_fontSize at +192);
    # scan a narrow 4-byte-aligned window as fallback across minor TMP revisions.
    candidates = [text_end + 220] + [
        off for off in range(text_end + 200, text_end + 264, 4) if off != text_end + 220
    ]
    n = len(raw)
    for off in candidates:
        if off < text_end or off + 12 > n:
            continue
        h_align, v_align, text_align = struct.unpack_from("<3i", raw, off)
        h_name = _TMP_H_ALIGN_NAMES.get(h_align)
        if h_name is not None and v_align in _TMP_V_ALIGN_VALUES and text_align == (h_align | v_align):
            return off, h_name, v_align, text_align
    return None


def patch_tmp_alignment_to_right(raw: bytes) -> tuple[bytes, str | None]:
    """Patch TMP component horizontal alignment from Left/Justified to Right in-place.

    Returns ``(updated_raw, component_align_before)`` where ``component_align_before``
    is ``"left"`` / ``"justified"`` / ``"center"`` / ``"right"`` / ``None`` (unknown).
    """
    info = read_tmp_alignment(raw)
    if info is None:
        return raw, None
    off, h_name, v_align, _text_align = info
    if h_name in ("left", "justified"):
        buf = bytearray(raw)
        new_h = 4  # HorizontalAlignmentOptions.Right
        struct.pack_into("<3i", buf, off, new_h, v_align, new_h | v_align)
        return bytes(buf), h_name
    return raw, h_name


def read_ui_text(raw: bytes, valid_ids: set[int] | None = None) -> tuple[str, int] | None:
    """Read m_Text from a serialized UnityEngine.UI.Text MonoBehaviour."""
    if len(raw) < UI_TEXT_OFFSET + 4:
        return None
    try:
        _file_id, script_path_id = struct.unpack_from("<iq", raw, 16)
    except struct.error:
        return None
    if valid_ids is not None:
        if script_path_id not in valid_ids:
            return None
    elif script_path_id not in (1568, 1574):
        return None
    return _read_length_prefixed_utf8(raw, UI_TEXT_OFFSET)


def replace_ui_text(raw: bytes, value: str, valid_ids: set[int] | None = None) -> bytes:
    """Replace m_Text inside a serialized UnityEngine.UI.Text MonoBehaviour."""
    parsed = read_ui_text(raw, valid_ids)
    if parsed is None:
        raise ValueError("object does not contain a supported UI.Text field")
    _old, old_end = parsed
    return raw[:UI_TEXT_OFFSET] + serialized_string(value) + raw[old_end:]


def read_input_field_text(raw: bytes) -> tuple[int, str, int] | None:
    """Locate and read the placeholder/default text field in an InputField MonoBehaviour."""
    idx = raw.find(INPUT_FIELD_MARKER)
    if idx == -1:
        return None
    pos = idx + 4
    if pos + 4 > len(raw):
        return None
    length = struct.unpack_from("<I", raw, pos)[0]
    if length > 500:
        return None
    start = pos + 4
    end = start + length
    padded_end = end + ((-length) & 3)
    if padded_end > len(raw):
        return None
    try:
        val = raw[start:end].decode("utf-8")
        return pos, val, padded_end
    except UnicodeDecodeError:
        return None


def replace_input_field_text(raw: bytes, value: str) -> bytes:
    """Replace the text field inside a serialized InputField MonoBehaviour."""
    parsed = read_input_field_text(raw)
    if parsed is None:
        return raw
    pos, _old, padded_end = parsed
    enc = value.encode("utf-8")
    field = struct.pack("<I", len(enc)) + enc
    field += b"\0" * ((-len(enc)) & 3)
    return raw[:pos] + field + raw[padded_end:]


def replace_runtime_backing_text(
    raw: bytes,
    backing_map: dict[str, str],
    *,
    wrap_cfg: LayoutWrapConfig | None = None,
) -> tuple[bytes, str, str] | None:
    """Replace a trailing serialized navigation backing string if present."""
    cfg = wrap_cfg if wrap_cfg is not None else LayoutWrapConfig()
    for source, target in backing_map.items():
        source_field = serialized_string(source)
        if raw.endswith(source_field):
            shaped = cfg.shape(target, scope="ui_text:runtime_backing", key=source)
            return raw[: -len(source_field)] + serialized_string(shaped), source, target
    return None


def format_ui_text_for_platform(
    text: str,
    *,
    platform: str,
    is_ui_text: bool,
    key: str = "",
    scope: str | None = None,
    component_align: str | None = None,
    wrap_cfg: LayoutWrapConfig | None = None,
) -> str:
    """Apply platform-specific TMP/UI size-tag formatting, RTL shaping, and alignment rules."""
    cfg = wrap_cfg if wrap_cfg is not None else LayoutWrapConfig()
    if "Credits" in text and "蓝飘飘fly" in text:
        clean_val = clean_size_tags(text)
        formatted = f"<size=80%>{clean_val}</size>" if platform == "pc" else f"<size=16>{clean_val}</size>"
        resolved_scope = scope or "ui_text:credits"
        shaped = cfg.shape(formatted, scope=resolved_scope, key=key)
        aligned, _ = cfg.apply_alignment(
            shaped, resolved_scope, key=key, component_align=component_align, allow_rich_tag=False
        )
        return aligned
    if is_ui_text:
        resolved_scope = scope or "ui_text:unity_ui"
        shaped = cfg.shape(clean_size_tags(text, keep_percent=False), scope=resolved_scope, key=key)
        aligned, _ = cfg.apply_alignment(
            shaped, resolved_scope, key=key, component_align=component_align, allow_rich_tag=False
        )
        return aligned
    resolved_scope = scope or "ui_text:tmp"
    if platform == "pc":
        shaped = cfg.shape(clean_size_tags(text, keep_percent=True), scope=resolved_scope, key=key)
    else:
        shaped = cfg.shape(NORMALIZE_PERCENT_SIZE_RE.sub(r"<size=\1>", text), scope=resolved_scope, key=key)
    aligned, _ = cfg.apply_alignment(
        shaped, resolved_scope, key=key, component_align=component_align, allow_rich_tag=True
    )
    return aligned


def patch_almanac_text_asset(
    tree: dict[str, Any],
    list_key: str,
    id_key: str,
    fields: tuple[str, ...],
    trans_by_id: dict[Any, dict[str, Any]],
    *,
    asset_name: str | None = None,
    wrap_cfg: LayoutWrapConfig | None = None,
) -> tuple[int, int, list[dict[str, Any]]]:
    """Patch almanac entries per field only when the game's Chinese text matches `source`."""
    entries_updated = 0
    fields_updated = 0
    stale_fields: list[dict[str, Any]] = []
    resolved_asset = asset_name or ("LawnStrings" if list_key == "plants" else "ZombieStrings")
    cfg = wrap_cfg if wrap_cfg is not None else LayoutWrapConfig()

    for item in tree.get(list_key, []):
        item_id = item.get(id_key)
        trans_entry = trans_by_id.get(item_id)
        if not trans_entry:
            continue

        source = trans_entry.get("source")
        entry_touched = False

        for field_name in fields:
            trans_val = trans_entry.get(field_name)
            if not isinstance(trans_val, str):
                continue

            game_val = item.get(field_name, "")
            expected_cn = source.get(field_name) if isinstance(source, dict) else None

            if (
                not isinstance(expected_cn, str)
                or normalize_almanac_text(game_val) != normalize_almanac_text(expected_cn)
            ):
                stale_fields.append(
                    {
                        "id": item_id,
                        "name": trans_entry.get("name") or item.get("name", ""),
                        "field": field_name,
                        "old_cn": expected_cn,
                        "new_cn": game_val,
                    }
                )
                continue

            val = clean_size_tags(trans_val)
            if field_name == "cost" and val:
                val = val.lstrip("\r\n")
                if not val.endswith("\n"):
                    val = val + "\n"
            field_scope = f"{resolved_asset}:{field_name}"
            field_key = f"{item_id}.{field_name}"
            shaped = cfg.shape(val, scope=field_scope, key=field_key)
            shaped, _ = cfg.apply_alignment(shaped, field_scope, key=field_key)
            item[field_name] = shaped
            fields_updated += 1
            entry_touched = True

        if entry_touched:
            entries_updated += 1

    return entries_updated, fields_updated, stale_fields
