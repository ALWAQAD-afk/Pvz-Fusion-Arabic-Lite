"""Unit tests for scripts/lib/layout_wrap.py and localization/ar/layout_wrap.json."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from lib.layout_wrap import LayoutWrapConfig  # noqa: E402
from lib.rtl_shaping import shape_rtl_for_unity  # noqa: E402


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

    def test_pattern_matching_short_button_and_dialog(self) -> None:
        # Short UI button (<15 chars with space) -> 9
        self.assertEqual(
            self.cfg.resolve("ui_text:tmp", key="测试按钮", text="بدء اللعب"),
            9,
        )
        # Single-word short UI button (no space) -> None (not matched by short-button rule)
        self.assertIsNone(
            self.cfg.resolve("ui_text:tmp", key="开始", text="ابدأ"),
        )
        # Long UI dialog (>=15 chars) -> 19
        self.assertEqual(
            self.cfg.resolve("ui_text:tmp", key="任意对话", text="هل تريد حقًا الخروج من هذه المرحلة؟"),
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

    def test_report_generation_sorting_and_highlight(self) -> None:
        cfg = LayoutWrapConfig({"scopes": {"test": 10}})
        cfg.shape("كلمة أولى كلمة ثانية كلمة ثالثة كلمة رابعة كلمة خامسة كلمة سادسة", scope="test", key="long_key")
        cfg.shape("القائمة الرئيسية", scope="test", key="short_key")

        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "layout_report.txt"
            count = cfg.write_report(report_path)
            self.assertEqual(count, 2)
            content = report_path.read_text(encoding="utf-8")
            self.assertIn("HIGHLIGHTED (>4 lines)", content)
            self.assertIn("[>4]\ttest\tlong_key\t10\t", content)
            self.assertIn("\ttest\tshort_key\t10\t2", content)
            self.assertLess(content.index("long_key"), content.index("short_key"))


if __name__ == "__main__":
    unittest.main()
