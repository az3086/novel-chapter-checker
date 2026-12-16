"""Core checks for Chinese web-novel chapter files.

The checker is deliberately dependency-free so authors can run it on any
machine with Python 3.10+ before uploading chapters to a publishing
platform. It catches the mechanical mistakes that are easy to miss in a
long serial: duplicate titles, duplicate or missing chapter numbers,
chapters outside a target length, repeated paragraphs copied between
chapters, and words from a user-supplied block list.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_WHITESPACE = re.compile(r"\s+")
_TITLE_RE = re.compile(
    r"^\s*第\s*([0-9]+|[零一二三四五六七八九十百千万两]+)\s*章[\s:：、.-]*(.*?)\s*$"
)

_CN_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000, "万": 10000}


def parse_chinese_number(text: str) -> int | None:
    """Parse a Chinese numeral such as ``一百二十三`` into an int.

    Returns ``None`` when the text is not a recognisable numeral.
    Supports values up to the ten-thousands, which covers chapter
    numbers in even the longest serials.
    """
    if not text or any(ch not in _CN_DIGITS and ch not in _CN_UNITS for ch in text):
        return None
    total = 0
    section = 0
    pending: int | None = None
    for ch in text:
        if ch in _CN_DIGITS:
            pending = _CN_DIGITS[ch]
        else:
            unit = _CN_UNITS[ch]
            if unit == 10000:
                section = (section + (pending or 0)) * unit
                total += section
                section = 0
            else:
                section += (pending if pending is not None else 1) * unit
            pending = None
    return total + section + (pending or 0)


def _parse_number(text: str) -> int | None:
    if text.isdigit():
        return int(text)
    return parse_chinese_number(text)


def read_text(path: Path) -> str:
    """Read a chapter file, tolerating UTF-8 and GB18030 encodings."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


@dataclass
class Chapter:
    path: Path
    number: int | None
    title: str
    body: str

    @property
    def char_count(self) -> int:
        """Body length with all whitespace removed (title excluded)."""
        return len(_WHITESPACE.sub("", self.body))

    @property
    def label(self) -> str:
        if self.number is not None:
            return f"第{self.number}章 {self.title}".strip()
        return self.title or self.path.name


def parse_chapter(path: Path, text: str | None = None) -> Chapter:
    """Extract chapter number, title and body from one chapter file.

    The title is taken from the first non-empty line when it looks like
    ``第X章 标题``; otherwise the file name is tried, and finally the
    file name itself becomes the title.
    """
    if text is None:
        text = read_text(path)
    lines = text.splitlines()
    number: int | None = None
    title = ""
    body_lines = lines
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        match = _TITLE_RE.match(line)
        if match:
            number = _parse_number(match.group(1))
            title = match.group(2).strip()
            body_lines = lines[index + 1 :]
        break
    if number is None:
        match = _TITLE_RE.match(path.stem)
        if match:
            number = _parse_number(match.group(1))
            title = title or match.group(2).strip()
    if not title:
        title = path.stem
    return Chapter(
        path=path, number=number, title=title, body="\n".join(body_lines).strip()
    )


def collect_chapters(target: Path, recursive: bool = True) -> list[Chapter]:
    """Load every ``.txt`` chapter under *target* (or a single file)."""
    if target.is_file():
        files = [target]
    elif recursive:
        files = sorted(target.rglob("*.txt"))
    else:
        files = sorted(target.glob("*.txt"))
    chapters = [parse_chapter(path) for path in files]
    chapters.sort(key=lambda c: (c.number is None, c.number or 0, str(c.path)))
    return chapters


@dataclass
class Issue:
    kind: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "message": self.message}


@dataclass
class Report:
    chapters: list[Chapter]
    issues: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues

    @property
    def total_chars(self) -> int:
        return sum(chapter.char_count for chapter in self.chapters)

    def to_dict(self) -> dict:
        return {
            "chapter_count": len(self.chapters),
            "total_chars": self.total_chars,
            "ok": self.ok,
            "chapters": [
                {
                    "path": str(chapter.path),
                    "number": chapter.number,
                    "title": chapter.title,
                    "char_count": chapter.char_count,
                }
                for chapter in self.chapters
            ],
            "issues": [issue.to_dict() for issue in self.issues],
        }

    def render_text(self) -> str:
        lines = [
            f"章节数：{len(self.chapters)}  正文总字数（去空白）：{self.total_chars}",
        ]
        for chapter in self.chapters:
            lines.append(f"  {chapter.label}  {chapter.char_count} 字  ({chapter.path})")
        if self.ok:
            lines.append("检查通过：没有发现问题。")
        else:
            lines.append(f"发现 {len(self.issues)} 个问题：")
            for issue in self.issues:
                lines.append(f"  [{issue.kind}] {issue.message}")
        return "\n".join(lines)


def _normalise(text: str) -> str:
    return _WHITESPACE.sub("", text).strip("，。！？、；：「」『』《》〈〉“”‘’·…—-")


def check_chapters(
    chapters: list[Chapter],
    *,
    min_chars: int = 0,
    max_chars: int = 0,
    banned_words: list[str] | None = None,
    duplicate_paragraph_min: int = 30,
) -> Report:
    """Run all checks over *chapters* and return a :class:`Report`."""
    report = Report(chapters=chapters)
    issues = report.issues

    if not chapters:
        issues.append(Issue("empty", "没有找到任何 .txt 章节文件"))
        return report

    # Duplicate titles and chapter numbers.
    seen_titles: dict[str, Chapter] = {}
    seen_numbers: dict[int, Chapter] = {}
    for chapter in chapters:
        key = _normalise(chapter.title)
        if key and key in seen_titles:
            issues.append(
                Issue(
                    "duplicate-title",
                    f"标题重复：「{chapter.title}」同时出现在 "
                    f"{seen_titles[key].path} 和 {chapter.path}",
                )
            )
        elif key:
            seen_titles[key] = chapter
        if chapter.number is not None:
            if chapter.number in seen_numbers:
                issues.append(
                    Issue(
                        "duplicate-number",
                        f"章节号重复：第{chapter.number}章同时出现在 "
                        f"{seen_numbers[chapter.number].path} 和 {chapter.path}",
                    )
                )
            else:
                seen_numbers[chapter.number] = chapter

    # Missing chapter numbers inside the covered range.
    if seen_numbers:
        numbers = sorted(seen_numbers)
        missing = [n for n in range(numbers[0], numbers[-1] + 1) if n not in seen_numbers]
        if missing:
            shown = "、".join(f"第{n}章" for n in missing[:20])
            suffix = f" 等共 {len(missing)} 章" if len(missing) > 20 else ""
            issues.append(Issue("missing-number", f"缺失章节：{shown}{suffix}"))

    # Length window.
    for chapter in chapters:
        count = chapter.char_count
        if min_chars and count < min_chars:
            issues.append(
                Issue(
                    "too-short",
                    f"{chapter.label} 只有 {count} 字，低于下限 {min_chars} 字",
                )
            )
        if max_chars and count > max_chars:
            issues.append(
                Issue(
                    "too-long",
                    f"{chapter.label} 有 {count} 字，高于上限 {max_chars} 字",
                )
            )

    # User-supplied block list.
    for word in banned_words or []:
        word = word.strip()
        if not word:
            continue
        for chapter in chapters:
            hits = chapter.body.count(word) + chapter.title.count(word)
            if hits:
                issues.append(
                    Issue(
                        "banned-word",
                        f"{chapter.label} 出现 {hits} 次屏蔽词「{word}」",
                    )
                )

    # Paragraphs repeated across (or within) chapters.
    if duplicate_paragraph_min > 0:
        seen_paragraphs: dict[str, Chapter] = {}
        reported: set[str] = set()
        for chapter in chapters:
            for paragraph in re.split(r"\n\s*\n", chapter.body):
                key = _normalise(paragraph)
                if len(key) < duplicate_paragraph_min:
                    continue
                first = seen_paragraphs.get(key)
                if first is None:
                    seen_paragraphs[key] = chapter
                elif key not in reported:
                    reported.add(key)
                    issues.append(
                        Issue(
                            "duplicate-paragraph",
                            f"段落重复：「{key[:30]}…」同时出现在 "
                            f"{first.label} 和 {chapter.label}",
                        )
                    )

    return report


def load_banned_words(path: Path) -> list[str]:
    """Load a block list: one word per line, ``#`` starts a comment."""
    words = []
    for line in read_text(path).splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line)
    return words
