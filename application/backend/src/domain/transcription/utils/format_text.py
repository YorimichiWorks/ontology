"""文字起こしした本文の整形ルール。入出力を持たない関数だけを置く。

ルールは、normalize_text、strip_page_numbers、remove_repeated_lines、
split_paragraphs、build_paragraphs(ページの連結と失敗ページ)の順に適用する。
できた段落の一覧を、render_text、render_markdown、split_sections で出力にする。
"""

import re
import statistics
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.section import Section

# 文末の記号。段落の区切りと、ページをまたぐ段落の判定に使う。
SENTENCE_END = "。！？」』）.!?"
# 見出しではない行の末尾。文が途中で終わっている行を見出しと見なさない。
_NOT_HEADING_END = SENTENCE_END + "、，,：:；;…"

_PAGE_NUMBER = re.compile(
    r"^\s*(?:[-‐‑–—―−－]\s*)?(?:\d+|[〇一二三四五六七八九十百千]+)(?:\s*[-‐‑–—―−－])?\s*$"
)
# 改行以外の制御文字と、幅のない書式文字(ゼロ幅スペース、BOM など)
_CONTROL_CHARS = re.compile(
    "[\x00-\x09\x0b-\x1f\x7f-\x9f\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]"
)
_DIGITS = re.compile(r"\d+")
_HALFWIDTH_KANA = re.compile("[｡-ﾟ]+")
_FULLWIDTH_ALNUM = {
    code: code - 0xFEE0
    for start, end in ((0xFF10, 0xFF1A), (0xFF21, 0xFF3B), (0xFF41, 0xFF5B))
    for code in range(start, end)
}

_HEADER_EDGE_LINES = 2
_HEADER_MIN_PAGES = 3
_HEADER_MIN_PERCENT = 30
_SHORT_LINE_RATIO = 0.8
_HEADING_LINE_RATIO = 0.5

FAILED_PAGE_MARK = "[p.{number} 認識失敗]"

# Markdown の記法と解釈される記号。文中のどこにあってもエスケープする。
# 正規表現の置換は、記号の多い本文でメモリを大量に使うため、str.translate で置き換える。
_MARKDOWN_INLINE_ESCAPES = str.maketrans({char: "\\" + char for char in "\\`*_[]<>&~"})
# 行頭でだけ記法になる記号(見出し、箇条書き、区切り線)
_MARKDOWN_LINE_START = re.compile(r"^([#+\-])")
# 行頭の番号つきリスト(「1.」「1)」)
_MARKDOWN_ORDERED_ITEM = re.compile(r"^(\d{1,9})([.)])(?=\s|$)")
# 見出しの末尾の「 ##」と「#」だけの見出しは、記法として消えてしまう。
_MARKDOWN_CLOSING_HASHES = re.compile(r"(?<!\S)(#+)$")


@dataclass(frozen=True)
class Paragraph:
    text: str
    heading: bool = False
    failed: bool = False  # 認識に失敗したページの印


def normalize_text(text: str) -> str:
    """改行をそろえ、制御文字と行末の空白を除き、全角英数字と半角カナを変換する。

    句読点や記号は変えない。
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u2028", "\n").replace("\u2029", "\n")
    text = _CONTROL_CHARS.sub("", text)
    text = text.translate(_FULLWIDTH_ALNUM)
    # 濁点と半濁点は、直前の文字と合わせて 1 文字にする。
    text = _HALFWIDTH_KANA.sub(lambda m: unicodedata.normalize("NFKC", m.group()), text)
    return "\n".join(line.rstrip() for line in text.split("\n"))


def to_lines(text: str) -> list[str]:
    """空行を除いた行のリストにする。"""
    return [line for line in text.split("\n") if line.strip()]


def strip_page_numbers(lines: list[str]) -> list[str]:
    """先頭と末尾の行が、ページ番号だけの行なら除く。"""
    if lines and _PAGE_NUMBER.match(lines[0]):
        lines = lines[1:]
    if lines and _PAGE_NUMBER.match(lines[-1]):
        lines = lines[:-1]
    return lines


def _edge_indexes(count: int) -> set[int]:
    return set(range(min(_HEADER_EDGE_LINES, count))) | set(
        range(max(count - _HEADER_EDGE_LINES, 0), count)
    )


def _mask_digits(line: str) -> str:
    return _DIGITS.sub("#", line.strip())


def remove_repeated_lines(pages: list[list[str]]) -> list[list[str]]:
    """多くのページの先頭・末尾に現れる行(ヘッダー、フッター)を除く。

    各ページの先頭 2 行と末尾 2 行を、数字を伏せ字にして比べる。同じ文字列が
    3 ページ以上かつ全ページの 30% 以上に現れる場合に、すべて除く。
    """
    counts: Counter[str] = Counter()
    for lines in pages:
        counts.update({_mask_digits(lines[i]) for i in _edge_indexes(len(lines))})

    total = sum(1 for lines in pages if lines)
    repeated = {
        key
        for key, count in counts.items()
        if count >= _HEADER_MIN_PAGES and count * 100 >= total * _HEADER_MIN_PERCENT
    }
    if not repeated:
        return pages

    result = []
    for lines in pages:
        edges = _edge_indexes(len(lines))
        result.append(
            [
                line
                for index, line in enumerate(lines)
                if not (index in edges and _mask_digits(line) in repeated)
            ]
        )
    return result


def join_lines(previous: str, following: str) -> str:
    """折り返された 2 つの行をつなぐ。

    日本語は空白なし、英数字どうしは空白 1 つ。英単語のハイフンで終わる場合は
    ハイフンを除く。
    """
    drop_hyphen, separator = _connection(previous[-2:], following)
    if drop_hyphen:
        previous = previous[:-1]
    return previous + separator + following


def _connection(previous_tail: str, following: str) -> tuple[bool, str]:
    """行のつなぎ方を返す。(末尾のハイフンを除くか, 間に挟む文字列)

    判定に使うのは前の行の末尾 2 文字だけなので、長い段落全体を渡す必要はない。
    """
    if (
        previous_tail.endswith("-")
        and len(previous_tail) >= 2
        and _is_ascii_letter(previous_tail[-2])
        and _is_ascii_letter(following[0])
    ):
        return True, ""
    if _is_ascii_text(previous_tail[-1]) and _is_ascii_text(following[0]):
        return False, " "
    return False, ""


def _is_ascii_letter(char: str) -> bool:
    return char.isascii() and char.isalpha()


def _is_ascii_text(char: str) -> bool:
    return char.isascii() and not char.isspace()


def _is_heading(text: str, median_length: float) -> bool:
    """文が終わっておらず、行の長さが短い行を見出しと見なす。"""
    return text[-1] not in _NOT_HEADING_END and len(text) < median_length * _HEADING_LINE_RATIO


def split_paragraphs(lines: list[str]) -> list[Paragraph]:
    """1 ページの行を、段落にまとめる。

    前の行が文末の記号で終わり、かつ次のいずれかなら段落を分ける。
    前の行が行の長さの中央値の 80% 未満、会話文の切れ目(「」)、次の行が全角空白で始まる。
    見出しと見なした行は、前後と分けて 1 つの段落にする。
    """
    if not lines:
        return []
    median_length = statistics.median(len(line.strip()) for line in lines)

    paragraphs: list[Paragraph] = []
    # 段落は行の断片で蓄積し、確定したときに 1 回だけ結合する。
    parts: list[str] = []
    tail = ""  # 蓄積した段落の末尾 2 文字
    previous = ""
    for line in lines:
        text = line.strip()
        if _is_heading(text, median_length):
            if parts:
                paragraphs.append(Paragraph("".join(parts)))
                parts = []
            paragraphs.append(Paragraph(text, heading=True))
            continue

        if not parts:
            parts = [text]
            tail = text[-2:]
        elif _starts_new_paragraph(previous, text, line, median_length):
            paragraphs.append(Paragraph("".join(parts)))
            parts = [text]
            tail = text[-2:]
        else:
            drop_hyphen, separator = _connection(tail, text)
            if drop_hyphen:
                parts[-1] = parts[-1][:-1]
                if not parts[-1]:
                    parts.pop()
            if separator:
                parts.append(separator)
            parts.append(text)
            tail = ((tail[:-1] if drop_hyphen else tail) + separator + text)[-2:]
        previous = text

    if parts:
        paragraphs.append(Paragraph("".join(parts)))
    return paragraphs


def _starts_new_paragraph(previous: str, text: str, raw: str, median_length: float) -> bool:
    if previous[-1] not in SENTENCE_END:
        return False
    return (
        len(previous) < median_length * _SHORT_LINE_RATIO
        or (text.startswith("「") and previous.endswith("」"))
        or raw.startswith("　")
    )


def build_paragraphs(pages: Sequence[PageText]) -> list[Paragraph]:
    """ページ順の本文を連結し、整形した段落の一覧にする。

    前のページの最後の段落が文末で終わっておらず、見出しでもない場合は、
    次のページの最初の段落とつなぐ。失敗したページは、独立した段落の印にする。
    """
    prepared = [
        [] if page.failed else strip_page_numbers(to_lines(normalize_text(page.text)))
        for page in pages
    ]
    prepared = remove_repeated_lines(prepared)

    paragraphs: list[Paragraph] = []
    continues = False  # 直前のページの最後の段落が、次のページに続くか
    for number, (page, lines) in enumerate(zip(pages, prepared, strict=True), start=1):
        if page.failed:
            paragraphs.append(Paragraph(FAILED_PAGE_MARK.format(number=number), failed=True))
            continues = False
            continue

        page_paragraphs = split_paragraphs(lines)
        if not page_paragraphs:
            continue
        if continues and not page_paragraphs[0].heading:
            paragraphs[-1] = Paragraph(join_lines(paragraphs[-1].text, page_paragraphs[0].text))
            page_paragraphs = page_paragraphs[1:]
        paragraphs.extend(page_paragraphs)
        last = paragraphs[-1]
        continues = not last.heading and last.text[-1] not in SENTENCE_END

    return paragraphs


def render_text(paragraphs: Sequence[Paragraph]) -> str:
    """段落を空行で区切ったプレーンテキストにする。"""
    return "\n\n".join(paragraph.text for paragraph in paragraphs)


def render_markdown(paragraphs: Sequence[Paragraph]) -> str:
    """見出しに「## 」を付けた Markdown にする。本文の記号はエスケープする。"""
    return "\n\n".join(_to_markdown(paragraph) for paragraph in paragraphs)


def _to_markdown(paragraph: Paragraph) -> str:
    if paragraph.failed:
        return paragraph.text
    text = paragraph.text.translate(_MARKDOWN_INLINE_ESCAPES)
    if paragraph.heading:
        return "## " + _MARKDOWN_CLOSING_HASHES.sub(r"\\\1", text)
    text = _MARKDOWN_LINE_START.sub(r"\\\1", text)
    return _MARKDOWN_ORDERED_ITEM.sub(r"\1\\\2", text)


def split_sections(paragraphs: Sequence[Paragraph]) -> tuple[Section, ...]:
    """段落の一覧を、見出しごとに分ける。失敗ページの印は本文に含める。"""
    groups: list[tuple[str | None, list[str]]] = []
    for paragraph in paragraphs:
        if paragraph.heading:
            groups.append((paragraph.text, []))
            continue
        if not groups:
            groups.append((None, []))
        groups[-1][1].append(paragraph.text)
    return tuple(Section(heading, "\n\n".join(body)) for heading, body in groups)
