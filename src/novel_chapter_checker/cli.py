"""Command-line entry point for novel-chapter-checker."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checker import check_chapters, collect_chapters, load_banned_words


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="novel-chapter-checker",
        description="检查中文网文章节：重名、缺章、字数、重复段落、屏蔽词。",
    )
    parser.add_argument("path", type=Path, help="章节文件或存放 .txt 章节的目录")
    parser.add_argument(
        "--min-chars", type=int, default=0, help="每章正文字数下限（0 = 不检查）"
    )
    parser.add_argument(
        "--max-chars", type=int, default=0, help="每章正文字数上限（0 = 不检查）"
    )
    parser.add_argument(
        "--banned-words",
        type=Path,
        default=None,
        help="屏蔽词表文件，一行一个词，# 开头为注释",
    )
    parser.add_argument(
        "--duplicate-paragraph-min",
        type=int,
        default=30,
        help="重复段落检测的最小段落长度（0 = 关闭，默认 30）",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="只检查目录第一层，不递归子目录",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出报告")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.path.exists():
        print(f"路径不存在：{args.path}", file=sys.stderr)
        return 2
    banned_words = (
        load_banned_words(args.banned_words) if args.banned_words else None
    )
    chapters = collect_chapters(args.path, recursive=not args.no_recursive)
    report = check_chapters(
        chapters,
        min_chars=args.min_chars,
        max_chars=args.max_chars,
        banned_words=banned_words,
        duplicate_paragraph_min=args.duplicate_paragraph_min,
    )
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(report.render_text())
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
