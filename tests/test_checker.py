import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from novel_chapter_checker.checker import (  # noqa: E402
    check_chapters,
    parse_chapter,
    parse_chinese_number,
)


def chapter(name: str, text: str):
    return parse_chapter(Path(name), text)


class ChineseNumberTest(unittest.TestCase):
    def test_values(self):
        self.assertEqual(parse_chinese_number("一"), 1)
        self.assertEqual(parse_chinese_number("十"), 10)
        self.assertEqual(parse_chinese_number("二十三"), 23)
        self.assertEqual(parse_chinese_number("一百二十三"), 123)
        self.assertEqual(parse_chinese_number("一千零五"), 1005)
        self.assertEqual(parse_chinese_number("一万二千"), 12000)

    def test_invalid(self):
        self.assertIsNone(parse_chinese_number("abc"))
        self.assertIsNone(parse_chinese_number(""))


class ParseChapterTest(unittest.TestCase):
    def test_title_line(self):
        parsed = chapter("x.txt", "第12章 雨夜\n正文第一段。\n\n正文第二段。")
        self.assertEqual(parsed.number, 12)
        self.assertEqual(parsed.title, "雨夜")
        self.assertNotIn("雨夜", parsed.body)

    def test_chinese_numeral_title(self):
        parsed = chapter("x.txt", "第一百二十三章 归途\n正文。")
        self.assertEqual(parsed.number, 123)

    def test_filename_fallback(self):
        parsed = chapter("第3章-出发.txt", "没有标题行的正文。")
        self.assertEqual(parsed.number, 3)
        self.assertEqual(parsed.title, "出发")

    def test_char_count_excludes_whitespace_and_title(self):
        parsed = chapter("x.txt", "第1章 开始\n你 好\n世界")
        self.assertEqual(parsed.char_count, 4)


class CheckChaptersTest(unittest.TestCase):
    def kinds(self, report):
        return {issue.kind for issue in report.issues}

    def test_clean_serial_passes(self):
        chapters = [
            chapter("1.txt", "第1章 开始\n" + "甲" * 100),
            chapter("2.txt", "第2章 继续\n" + "乙" * 100),
        ]
        report = check_chapters(chapters, min_chars=50, max_chars=200)
        self.assertTrue(report.ok)
        self.assertEqual(report.total_chars, 200)

    def test_duplicate_title_and_number(self):
        chapters = [
            chapter("1.txt", "第1章 雨夜\n" + "甲" * 50),
            chapter("2.txt", "第1章 雨夜\n" + "乙" * 50),
        ]
        kinds = self.kinds(check_chapters(chapters))
        self.assertIn("duplicate-title", kinds)
        self.assertIn("duplicate-number", kinds)

    def test_missing_number(self):
        chapters = [
            chapter("1.txt", "第1章 开始\n正文"),
            chapter("3.txt", "第3章 跳过\n正文"),
        ]
        report = check_chapters(chapters)
        self.assertIn("missing-number", self.kinds(report))
        self.assertIn("第2章", report.issues[0].message)

    def test_length_window(self):
        chapters = [chapter("1.txt", "第1章 短\n太短了")]
        kinds = self.kinds(check_chapters(chapters, min_chars=2000))
        self.assertIn("too-short", kinds)
        kinds = self.kinds(check_chapters(chapters, max_chars=2))
        self.assertIn("too-long", kinds)

    def test_banned_words(self):
        chapters = [chapter("1.txt", "第1章 开始\n这里有示例词，还有示例词。")]
        report = check_chapters(chapters, banned_words=["示例词"])
        self.assertIn("banned-word", self.kinds(report))
        self.assertIn("2 次", report.issues[0].message)

    def test_duplicate_paragraph(self):
        paragraph = "这是一个足够长的段落，用来验证重复段落检测是否能够正常工作起来。"
        chapters = [
            chapter("1.txt", f"第1章 开始\n{paragraph}"),
            chapter("2.txt", f"第2章 继续\n{paragraph}"),
        ]
        self.assertIn(
            "duplicate-paragraph", self.kinds(check_chapters(chapters))
        )

    def test_empty(self):
        report = check_chapters([])
        self.assertFalse(report.ok)
        self.assertIn("empty", self.kinds(report))


if __name__ == "__main__":
    unittest.main()
