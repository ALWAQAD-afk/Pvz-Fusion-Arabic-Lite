"""Binary MonoBehaviour text splicing and pure Almanac patching helpers."""

from __future__ import annotations

import re
import struct
from typing import Any

from .common import NORMALIZE_PERCENT_SIZE_RE, clean_size_tags, normalize_almanac_text
from .layout_wrap import LayoutWrapConfig
from .rtl_shaping import align_right_rtl

TEXT_OFFSET = 88
UI_TEXT_OFFSET = 144
INPUT_FIELD_MARKER = struct.pack("<I", 0x3F40C0C1)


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
    wrap_cfg: LayoutWrapConfig | None = None,
) -> str:
    """Apply platform-specific TMP/UI size-tag formatting and RTL shaping rules."""
    cfg = wrap_cfg if wrap_cfg is not None else LayoutWrapConfig()
    if "Credits" in text and "蓝飘飘fly" in text:
        clean_val = clean_size_tags(text)
        formatted = f"<size=80%>{clean_val}</size>" if platform == "pc" else f"<size=16>{clean_val}</size>"
        return cfg.shape(formatted, scope="ui_text:credits", key=key)
    if is_ui_text:
        return cfg.shape(clean_size_tags(text, keep_percent=False), scope="ui_text:unity_ui", key=key)
    if platform == "pc":
        shaped = cfg.shape(clean_size_tags(text, keep_percent=True), scope="ui_text:tmp", key=key)
    else:
        shaped = cfg.shape(NORMALIZE_PERCENT_SIZE_RE.sub(r"<size=\1>", text), scope="ui_text:tmp", key=key)
    vis_len = len(re.sub(r"<[^>]+>", "", text).strip())
    if (
        "\n" in shaped
        or "\\n" in shaped
        or vis_len > 30
        or re.search(r"<align=(?:left|justified|flush)>", shaped, re.IGNORECASE)
    ):
        shaped = align_right_rtl(shaped)
    return shaped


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
            shaped = cfg.shape(
                val,
                scope=f"{resolved_asset}:{field_name}",
                key=f"{item_id}.{field_name}",
            )
            if field_name in ("introduce", "info", "cost"):
                shaped = align_right_rtl(shaped)
            item[field_name] = shaped
            fields_updated += 1
            entry_touched = True

        if entry_touched:
            entries_updated += 1

    return entries_updated, fields_updated, stale_fields
