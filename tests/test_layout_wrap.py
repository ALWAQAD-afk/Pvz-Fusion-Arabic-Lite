"""Unit tests for scripts/lib/layout_wrap.py, TMP alignment patching, and localization/ar/layout_wrap.json."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from lib.layout_wrap import LayoutWrapConfig  # noqa: E402
from lib.rtl_shaping import align_right_rtl, shape_rtl_for_unity  # noqa: E402
from lib.unity_binary import (  # noqa: E402
    TEXT_OFFSET,
    patch_tmp_alignment_to_right,
    read_tmp_alignment,
    serialized_string,
)


def _make_tmp_raw(text: str, h_align: int, v_align: int = 512) -> bytes:
    """Build a minimal synthetic TMP MonoBehaviour binary with m_text and alignment fields."""
    prefix = b"\x00" * TEXT_OFFSET + serialized_string(text)
    padding = b"\x00" * 220
    align_bytes = struct.pack("<3i", h_align, v_align, h_align | v_align)
    return prefix + padding + align_bytes + b"\x00" * 16


class TestLayoutWrap(unittest.TestCase):
    def setUp(self) -> None:
        self.ar_dir = ROOT / "localization" / "ar"
        self.cfg = LayoutWrapConfig.for_data_dir(self.ar_dir)

    def test_loads_ar_layout_wrap_json_and_scopes(self) -> None:
        self.assertIsNone(self.cfg.default)
        self.assertEqual(self.cfg.resolve("DetailStrings:text"), 34)
        self.assertEqual(self.cfg.resolve("LawnStrings:info"), 32)
        self.assertEqual(self.cfg.resolve("LawnStrings:introduce"), 32)
        self.assertEqual(self.cfg.resolve("ZombieStrings:info"), 32)
        self.assertEqual(self.cfg.resolve("ZombieStrings:introduce"), 32)
        self.assertEqual(self.cfg.resolve("changelog:text"), 42)
        self.assertEqual(self.cfg.resolve("parallel_universe_monos"), 32)
        self.assertEqual(self.cfg.resolve("level_tips:tips"), 19)
        self.assertEqual(self.cfg.resolve("metadata:modifier"), 25)
        self.assertIsNone(self.cfg.resolve("LawnStrings:name"))
        self.assertIsNone(self.cfg.resolve("unknown_scope"))

    def test_screenshot_overrides_preserve_visual_line_order(self) -> None:
        # «القائمة الرئيسية» -> line 1 = القائمة, line 2 = الرئيسية
        main_menu = self.cfg.shape("القائمة الرئيسية", scope="ui_text:tmp", key="主菜单")
        lines = main_menu.split("\n")
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], shape_rtl_for_unity("القائمة"))
        self.assertEqual(lines[1], shape_rtl_for_unity("الرئيسية"))

        # «الوضع البطيء» with <size=80%> tag -> line 1 = الوضع, line 2 = البطيء
        slow_mode = self.cfg.shape("<size=80%>الوضع البطيء</size>", scope="ui_text:tmp", key="时停")
        slow_lines = slow_mode.split("\n")
        self.assertEqual(len(slow_lines), 2)
        self.assertIn(shape_rtl_for_unity("الوضع"), slow_lines[0])
        self.assertIn(shape_rtl_for_unity("البطيء"), slow_lines[1])

        # Toast Fish artist banner -> wrapped at 22
        toast = self.cfg.shape(
            "اضغط لمتابعة الرسام: Fish Toast",
            scope="ui_text:tmp",
            key="点击这里关注画师机鱼吐司",
        )
        toast_lines = toast.split("\n")
        self.assertEqual(len(toast_lines), 2)
        self.assertIn(shape_rtl_for_unity("اضغط"), toast_lines[0])

        # Pause dialog -> wrapped at 19, first line starts with الخروج
        pause_msg = self.cfg.shape(
            "الخروج أثناء المستوى لن يحفظ التقدم.",
            scope="ui_text:tmp",
            key="中途退出不会保存关卡进度",
        )
        pause_lines = pause_msg.split("\n")
        self.assertGreaterEqual(len(pause_lines), 2)
        self.assertIn(shape_rtl_for_unity("الخروج"), pause_lines[0])

        # Screen Door Zombie -> wrapped at 32, first sentence on line 1
        door_desc = self.cfg.shape(
            "يمتصّ بابه الشبكي ضررًا كبيرًا، لكنه ضعيف أمام هجمات التناثر والاختراق.",
            scope="parallel_universe_monos",
            key="铁门可以承受大量伤害，但害怕溅射、穿透等伤害。",
        )
        door_lines = door_desc.split("\n")
        self.assertGreaterEqual(len(door_lines), 2)
        self.assertIn(shape_rtl_for_unity("يمتصّ"), door_lines[0])
        self.assertIn(shape_rtl_for_unity("والاختراق"), door_lines[-1])

    def test_almanac_buttons_not_wrapped_and_min_len_24(self) -> None:
        # «عرض النباتات» and «عرض الزومبي» fit on one line -> must NOT be wrapped
        self.assertIsNone(self.cfg.resolve("ui_text:tmp", key="查看植物", text="عرض النباتات"))
        self.assertIsNone(self.cfg.resolve("ui_text:tmp", key="查看僵尸", text="عرض الزومبي"))
        # 23-char UI text -> still not wrapped
        self.assertIsNone(self.cfg.resolve("ui_text:tmp", key="短句", text="هذا نص طوله ثلاث وعشرون"))
        # >=24-char UI dialog -> wrapped at 19
        self.assertEqual(
            self.cfg.resolve("ui_text:tmp", key="任意对话", text="هل تريد حقًا الخروج من هذه المرحلة الآن؟"),
            19,
        )

    def test_override_priority_and_disable_with_null(self) -> None:
        custom = LayoutWrapConfig(
            {
                "default": 20,
                "scopes": {"s1": 30},
                "overrides": {"s1::k_off": None, "k_custom": 12},
            }
        )
        self.assertIsNone(custom.resolve("s1", key="k_off", text="نص طويل جدًا جدًا"))
        self.assertEqual(custom.resolve("s1", key="k_custom", text="نص"), 12)
        self.assertEqual(custom.resolve("s1", key="other", text="نص"), 30)
        self.assertEqual(custom.resolve("s2", key="other", text="نص"), 20)

    def test_report_added_lines_sorting_and_highlight(self) -> None:
        cfg = LayoutWrapConfig({"scopes": {"test": 10}})
        # Already has 5 lines, wrapping adds only 1 line -> added_lines=1 (NOT >4!)
        cfg.shape("سطر\nسطر\nسطر\nسطر\nالقائمة الرئيسية", scope="test", key="pre_multiline")
        # Single line wrapped into 6 lines -> added_lines=5 (>4, MUST be highlighted!)
        cfg.shape(
            "كلمة أولى كلمة ثانية كلمة ثالثة كلمة رابعة كلمة خامسة كلمة سادسة",
            scope="test",
            key="heavy_wrap",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "layout_report.txt"
            count = cfg.write_report(report_path)
            self.assertEqual(count, 2)
            content = report_path.read_text(encoding="utf-8")
            self.assertIn("HIGHLIGHTED (added_lines > 4)", content)
            self.assertIn("[>4]\ttest\theavy_wrap\t10\t", content)
            self.assertIn("\ttest\tpre_multiline\t10\t6\t1", content)
            self.assertNotIn("[>4]\ttest\tpre_multiline", content)
            self.assertLess(content.index("heavy_wrap"), content.index("pre_multiline"))

    def test_alignment_decisions_right_center_untouched(self) -> None:
        # 1. Known TMP component alignment: Left -> right, Justified -> right, Center -> center, Right -> untouched
        txt_left, dec_left = self.cfg.apply_alignment(
            "نص عربي طويل", "ui_text:tmp", key="k1", component_align="left"
        )
        self.assertEqual(dec_left, "right")
        self.assertTrue(txt_left.startswith("<align=right>"))

        txt_just, dec_just = self.cfg.apply_alignment(
            "نص عربي مبرر", "ui_text:tmp", key="k2", component_align="justified"
        )
        self.assertEqual(dec_just, "right")
        self.assertTrue(txt_just.startswith("<align=right>"))

        txt_center, dec_center = self.cfg.apply_alignment(
            "عنوان متمركز", "ui_text:tmp", key="k3", component_align="center"
        )
        self.assertEqual(dec_center, "center")
        self.assertEqual(txt_center, "عنوان متمركز")

        txt_right, dec_right = self.cfg.apply_alignment(
            "نص يميني أصلاً", "ui_text:tmp", key="k4", component_align="right"
        )
        self.assertEqual(dec_right, "untouched")
        self.assertEqual(txt_right, "نص يميني أصلاً")

        # 2. Unknown component (metadata): multiline -> right, single-line -> untouched
        meta_multi, dec_mm = self.cfg.apply_alignment("السطر الأول\nالسطر الثاني", "metadata:modifier", key="m1")
        self.assertEqual(dec_mm, "right")
        self.assertTrue(meta_multi.startswith("<align=right>"))

        meta_single, dec_ms = self.cfg.apply_alignment("قوة النار", "metadata:short_text", key="m2")
        self.assertEqual(dec_ms, "untouched")
        self.assertEqual(meta_single, "قوة النار")

        # 3. Changelog with <align=center>...</align> followed by RTL body -> keeps center, adds <align=right> after </align>
        changelog_sample = "<align=center>إخلاء مسؤولية</align>\nالمصدر الرسمي للعبة"
        aligned_cl = align_right_rtl(changelog_sample)
        self.assertTrue(aligned_cl.startswith("<align=center>"))
        self.assertIn("</align><align=right>", aligned_cl)

    def test_tmp_binary_alignment_read_and_patch(self) -> None:
        raw_left = _make_tmp_raw("开始", h_align=1, v_align=256)
        self.assertEqual(read_tmp_alignment(raw_left)[1], "left")
        patched_left, before_left = patch_tmp_alignment_to_right(raw_left)
        self.assertEqual(before_left, "left")
        self.assertEqual(read_tmp_alignment(patched_left)[1], "right")
        self.assertEqual(read_tmp_alignment(patched_left)[3], 4 | 256)

        raw_center = _make_tmp_raw("开始", h_align=2, v_align=512)
        patched_center, before_center = patch_tmp_alignment_to_right(raw_center)
        self.assertEqual(before_center, "center")
        self.assertEqual(patched_center, raw_center)

        raw_just = _make_tmp_raw("开始", h_align=8, v_align=512)
        patched_just, before_just = patch_tmp_alignment_to_right(raw_just)
        self.assertEqual(before_just, "justified")
        self.assertEqual(read_tmp_alignment(patched_just)[1], "right")


if __name__ == "__main__":
    unittest.main()
