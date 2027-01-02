import re
from collections import Counter
from dataclasses import dataclass

from domain.markdown_conversion.entities.chapter_candidate import ChapterCandidate
from domain.markdown_conversion.entities.classification_result import (
    ClassificationResult,
    Selection,
)
from domain.markdown_conversion.utils.candidates import CHAPTER, normalize
from domain.markdown_conversion.utils.preprocess import heading_offset


class ContentChanged(Exception):
    pass


@dataclass(frozen=True)
class ChapterHeading(Selection):
    title: str


def _title(raw: list[str], number: str) -> str | None:
    joined = "\n".join(s.strip() for s in raw if s.strip())
    # 正規化で文字数が変わる可能性があるので、原文上の境界を探す。
    for i in range(1, min(len(joined), 100) + 1):
        if normalize(joined[:i]) == number:
            label = "".join(joined[:i].split())
            label = re.sub(r"^(chapter|part)(?=[0-9０-９])", r"\1 ", label, flags=re.I)
            # 章番号を除いた後、英数字の間の改行だけを単語の区切りにする。
            title = re.sub(r"(?<=[A-Za-z0-9])\n(?=[A-Za-z0-9])", " ", joined[i:].lstrip())
            return (label + " " + title.replace("\n", "")).rstrip()
    return None


def _validate(
    lines: list[str], c: ChapterCandidate, s: Selection, candidate_starts: set[int]
) -> str | None:
    if s.start_line != c.line_number or not c.end_line <= s.end_line <= len(lines):
        return None
    visible = {x.line for x in c.candidate + c.following if not x.truncated}
    if s.end_line not in visible or c.end_line not in visible:
        return None
    raw = lines[s.start_line - 1 : s.end_line]
    raw[0] = raw[0][heading_offset(raw[0]) :]
    for n, line in enumerate(raw, s.start_line):
        if line.strip() and n not in visible:
            return None
        if n > c.end_line and (n in candidate_starts or CHAPTER.match(normalize(line))):
            return None
        if "。" in line or re.search(r"[！？!?].", line.strip()):
            return None
    return _title(raw, c.chapter_number)


_DIGITS = str.maketrans("〇零一二三四五六七八九", "00123456789")


def _chapter_number(label: str) -> int | None:
    """抽出済みの章番号を比較用の整数にする。原文の表記は変えない。"""
    value = label.lower().removeprefix("chapter").removeprefix("第").removesuffix("章")
    value = value.translate(_DIGITS)
    if value.isdecimal():
        return int(value)

    # 十・百の前の一は省略できる（十二、百三、百十など）。
    match = re.fullmatch(r"(?:([1-9]?)百)?(?:([1-9]?)十)?([0-9]?)", value)
    if not match or not value:
        return None
    hundreds, tens, ones = match.groups()
    total = int(ones or 0)
    if hundreds is not None:
        total += int(hundreds or 1) * 100
    if tens is not None:
        total += int(tens or 1) * 10
    return total


def validate(
    lines: list[str], candidates: list[ChapterCandidate], result: ClassificationResult
) -> tuple[list[ChapterHeading], list[str]]:
    warnings = []
    counts = Counter([s.id for s in result.chapters] + result.excluded + result.uncertain)
    chosen = {s.id: s for s in result.chapters}
    if set(counts) - {c.id for c in candidates}:
        warnings.append("判定に未知の候補IDが含まれています。")
    candidate_starts = {c.line_number for c in candidates}
    headings = []
    last_number = 0
    for c in candidates:
        at = f"{c.line_number}行目"
        if counts[c.id] != 1 or c.id in result.uncertain:
            warnings.append(f"{at}の判定が不確かです。")
            continue
        if c.id in result.excluded:
            continue
        s = chosen[c.id]
        title = _validate(lines, c, s, candidate_starts)
        if not title or (headings and headings[-1].end_line >= s.start_line):
            warnings.append(f"{at}の見出し範囲を確認してください。")
            continue
        headings.append(ChapterHeading(c.id, s.start_line, s.end_line, title))
        if len(title) > 100:
            warnings.append(f"{at}の見出しが100文字を超えています。")
        if not re.fullmatch(
            r"(?:第?.+章|chapter[0-9]+)", c.chapter_number, re.I
        ) or c.chapter_number in {"序章", "終章", "最終章"}:
            continue
        number = _chapter_number(c.chapter_number)
        if number != last_number + 1:
            warnings.append(f"{at}の章番号の順序・欠落を確認してください。")
        if number is not None:
            last_number = number
    warnings.extend(f"第{n}章が見つかりません。" for n in result.missing_chapters)
    if not headings:
        warnings.append("確定できた章見出しがありません。")
    return headings, warnings


def render(lines: list[str], headings: list[ChapterHeading]) -> str:
    # 原文を逆順に置換。連続する見出しには空行を1つだけ追加する。
    output = lines.copy()
    newline = next((m.group() for s in lines if (m := re.search(r"\r\n|\r|\n", s))), "\n")
    for h in reversed(headings):
        start, end = h.start_line - 1, h.end_line
        prefix = newline if start and lines[start - 1].strip() else ""
        offset = heading_offset(lines[start])
        if offset:
            prefix = lines[start][:offset] + newline * 2
        suffix = newline if lines[end - 1].endswith(("\r", "\n")) else ""
        if end < len(lines) and output[end].strip() and not output[end].startswith(newline):
            suffix += newline
        # インデックスを変えず、見出しの残りの行を空にする。
        output[start] = prefix + "## " + h.title + suffix
        for n in range(start + 1, end):
            output[n] = ""
    verify(lines, headings, output)
    return "".join(output)


def verify(lines: list[str], headings: list[ChapterHeading], output: list[str]) -> None:
    cursor = 0
    for h in headings:
        start, end = h.start_line - 1, h.end_line
        if start < cursor or lines[cursor:start] != output[cursor:start]:
            raise ContentChanged
        prefix = lines[start][: heading_offset(lines[start])]
        original = "".join(lines[start:end])[len(prefix) :]
        replacement = "".join(output[start:end]).strip("\r\n")
        if prefix:
            if not replacement.startswith(prefix):
                raise ContentChanged
            replacement = replacement[len(prefix) :].lstrip("\r\n")
        if replacement != "## " + h.title or "\n" in h.title or "\r" in h.title:
            raise ContentChanged
        if "".join(original.split()) != "".join(h.title.split()):
            raise ContentChanged
        cursor = end
    if lines[cursor:] != output[cursor:]:
        raise ContentChanged
