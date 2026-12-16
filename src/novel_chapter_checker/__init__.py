"""novel-chapter-checker: pre-publish checks for Chinese web-novel chapters."""

from .checker import (
    Chapter,
    Issue,
    Report,
    check_chapters,
    collect_chapters,
    load_banned_words,
    parse_chapter,
    parse_chinese_number,
)

__version__ = "0.1.0"

__all__ = [
    "Chapter",
    "Issue",
    "Report",
    "__version__",
    "check_chapters",
    "collect_chapters",
    "load_banned_words",
    "parse_chapter",
    "parse_chinese_number",
]
