import random

import pytest

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.section import Section
from domain.transcription.utils.format_text import (
    Paragraph,
    build_paragraphs,
    join_lines,
    normalize_text,
    remove_repeated_lines,
    render_markdown,
    render_text,
    split_paragraphs,
    split_sections,
    strip_page_numbers,
    to_lines,
)

# 1 行 20 文字前後の本文を作る(縦書きは 1 列を 1 行として扱う)
LINE_A = "吾輩は猫である名前はまだ無い。どこで生れたかとんと見当がつかぬ"
LINE_B = "何でも薄暗いじめじめした所でニャーニャー泣いていた事だけは記憶している"
LINE_C = "吾輩はここで始めて人間というものを見た。"
FULL = "あ" * 30  # 文末の記号がない、折り返された行
FULL_END = "い" * 30 + "。"


# --- 正規化 ---------------------------------------------------------------


def test_normalize_unifies_newlines():
    assert normalize_text("a\r\nb\rc d") == "a\nb\nc\nd"


def test_normalize_removes_control_chars_and_trailing_spaces():
    assert normalize_text("本\x00文​  \n次の行　\n") == "本文\n次の行\n"


def test_normalize_converts_fullwidth_alnum_to_halfwidth():
    assert normalize_text("ＡＢＣ　ａｂｃ１２３") == "ABC　abc123"


def test_normalize_converts_halfwidth_kana_with_voiced_marks():
    assert normalize_text("ｶﾞｷﾞﾊﾟｱ") == "ガギパア"


def test_normalize_keeps_punctuation_and_symbols():
    text = "「ほんとう？」！…（注）、。・ー"

    assert normalize_text(text) == text


def test_normalize_keeps_leading_ideographic_space():
    assert normalize_text("　字下げ") == "　字下げ"


# --- ページ番号 -----------------------------------------------------------


@pytest.mark.parametrize("number", ["12", "- 12 -", "－ 12 －", "十二", "一二三", " 7 "])
def test_strips_page_number_at_top_and_bottom(number):
    top = [number, "本文の行です。"]
    bottom = ["本文の行です。", number]

    assert strip_page_numbers(top) == ["本文の行です。"]
    assert strip_page_numbers(bottom) == ["本文の行です。"]


def test_keeps_number_inside_page_and_lines_with_other_text():
    lines = ["本文の行です。", "12", "第12章 はじまり", "2020年の話。"]

    assert strip_page_numbers(lines) == lines


def test_strip_page_number_handles_empty_page():
    assert strip_page_numbers([]) == []
    assert strip_page_numbers(["12"]) == []


# --- ヘッダー・フッター ---------------------------------------------------


def _page(header: str, body: str) -> list[str]:
    return [header, body]


def _body(n: int) -> str:
    """数字を伏せ字にしても、ページごとに異なる本文。"""
    return chr(0x3042 + n) * 5 + "。"


def test_removes_header_repeated_with_different_numbers():
    pages = [_page(f"吾輩は猫である {n}", _body(n)) for n in range(1, 6)]

    result = remove_repeated_lines(pages)

    assert result == [[_body(n)] for n in range(1, 6)]


def test_keeps_line_repeated_on_fewer_than_three_pages():
    pages = [_page("章題", _body(1)), _page("章題", _body(2)), _page("別", _body(3))]

    assert remove_repeated_lines(pages) == pages


def test_keeps_line_repeated_on_less_than_30_percent_of_pages():
    # 3 / 11 = 27%
    pages = [_page("章題", _body(n)) for n in range(3)]
    pages += [_page(f"別{chr(0x3042 + n)}", _body(n + 3)) for n in range(8)]

    assert remove_repeated_lines(pages) == pages


def test_removes_repeated_line_at_exactly_30_percent_of_pages():
    # 3 / 10 = 30%
    pages = [_page("章題", _body(n)) for n in range(3)]
    pages += [_page(f"別{chr(0x3042 + n)}", _body(n + 3)) for n in range(7)]

    result = remove_repeated_lines(pages)

    assert all("章題" not in lines for lines in result)
    assert all(lines[0].startswith("別") for lines in result[3:])


def test_does_not_remove_repeated_text_from_the_middle_of_page():
    pages = [
        [f"{n}行目。" for n in "ABCD"] + ["共通の行"] + [f"{n}行目。" for n in "EFGH"]
        for _ in range(3)
    ]

    result = remove_repeated_lines(pages)

    assert all("共通の行" in lines for lines in result)


def test_remove_repeated_lines_ignores_empty_pages_in_ratio():
    pages = [_page("章題", _body(n)) for n in range(3)] + [[]] * 5

    result = remove_repeated_lines(pages)

    assert all("章題" not in lines for lines in result)


# --- 行の連結 ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("previous", "following", "expected"),
    [
        ("吾輩は猫", "である。", "吾輩は猫である。"),
        ("hello", "world", "hello world"),
        ("end.", "Next", "end. Next"),
        ("con-", "tinue", "continue"),
        ("version 3", "は新しい", "version 3は新しい"),
        ("これは", "Python です", "これはPython です"),
        ("A-", "1", "A- 1"),
    ],
)
def test_join_lines(previous, following, expected):
    assert join_lines(previous, following) == expected


def test_split_paragraphs_matches_repeated_join_lines():
    rng = random.Random(0)
    pieces = ["a", "b-", "-", "x", "あ", "い", "9", "-c", "Zed-", "ん"]
    for _ in range(300):
        # 同じ長さの行にして、見出しと段落分割を起こさない
        lines = [rng.choice(pieces) * 3 for _ in range(8)]
        expected = lines[0]
        for line in lines[1:]:
            expected = join_lines(expected, line)

        assert _texts(split_paragraphs(lines)) == [expected]


def test_split_paragraphs_joins_hyphenated_word_across_lines():
    lines = ["a" * 30 + "inter-", "b" * 30 + "na-", "c" * 30 + "tional"]

    assert _texts(split_paragraphs(lines)) == [
        "a" * 30 + "inter" + "b" * 30 + "na" + "c" * 30 + "tional"
    ]


# --- 段落 -----------------------------------------------------------------


def _texts(paragraphs):
    return [p.text for p in paragraphs]


def test_joins_wrapped_lines_without_spaces():
    paragraphs = split_paragraphs([LINE_A, LINE_B, LINE_C])

    assert _texts(paragraphs) == [LINE_A + LINE_B + LINE_C]


def test_splits_after_short_line_ending_with_sentence_end():
    lines = [LINE_A, LINE_B, "なんとも不思議な心地であった。", LINE_A, LINE_B]

    paragraphs = split_paragraphs(lines)

    assert _texts(paragraphs) == [
        LINE_A + LINE_B + "なんとも不思議な心地であった。",
        LINE_A + LINE_B,
    ]


def test_does_not_split_after_full_length_line_ending_with_period():
    lines = [LINE_A, LINE_B + "。", LINE_A]

    assert len(split_paragraphs(lines)) == 1


def test_does_not_split_after_line_without_sentence_end():
    paragraphs = split_paragraphs([FULL, "い" * 20, FULL])

    assert _texts(paragraphs) == [FULL + "い" * 20 + FULL]


def test_splits_dialogue_lines_even_when_previous_line_is_full_length():
    quote_a = "「" + "あ" * 30 + "」"
    quote_b = "「" + "い" * 30 + "」"

    paragraphs = split_paragraphs([quote_a, quote_b])

    assert _texts(paragraphs) == [quote_a, quote_b]


def test_does_not_split_before_opening_quote_when_previous_does_not_close_quote():
    full = "あ" * 30 + "。"
    paragraphs = split_paragraphs([full, "「" + "い" * 30 + "」"])

    assert len(paragraphs) == 1


def test_splits_before_ideographic_space_indent_after_sentence_end():
    full = "あ" * 30 + "。"
    paragraphs = split_paragraphs([full, "　" + "い" * 30 + "。"])

    assert _texts(paragraphs) == [full, "い" * 30 + "。"]


def test_ignores_indent_when_previous_line_has_no_sentence_end():
    full = "あ" * 30
    paragraphs = split_paragraphs([full, "　" + "い" * 30 + "。"])

    assert len(paragraphs) == 1


def test_short_line_without_sentence_end_is_a_heading():
    body = "あ" * 30 + "。"

    paragraphs = split_paragraphs(["第一章 出会い", body, body])

    assert paragraphs[0] == Paragraph("第一章 出会い", heading=True)
    assert paragraphs[1].text == body + body
    assert not paragraphs[1].heading


def test_heading_in_the_middle_separates_paragraphs():
    body = "あ" * 30 + "。"

    paragraphs = split_paragraphs([body, body, "二", body, body])

    assert [p.heading for p in paragraphs] == [False, True, False]


def test_split_paragraphs_of_empty_page():
    assert split_paragraphs([]) == []


def test_english_lines_are_joined_with_spaces_and_split_at_period():
    lines = [
        "The quick brown fox jumps over the lazy",
        "dog and keeps running through the fie-",
        "ld until the sun goes down.",
        "A new paragraph begins here and it goes",
    ]

    paragraphs = split_paragraphs(lines)

    assert _texts(paragraphs) == [
        "The quick brown fox jumps over the lazy dog and keeps running through the "
        "field until the sun goes down.",
        "A new paragraph begins here and it goes",
    ]


# --- ページの連結 -------------------------------------------------------------


def _format(*pages) -> str:
    return render_text(_build(*pages))


def _build(*pages) -> list[Paragraph]:
    return build_paragraphs([p if isinstance(p, PageText) else PageText(p) for p in pages])


def test_joins_paragraph_across_pages_when_not_finished():
    assert _format(f"{FULL}\n{FULL}", FULL_END) == FULL + FULL + FULL_END


def test_does_not_join_across_pages_after_sentence_end():
    assert _format(f"{FULL}\n{FULL_END}", FULL_END) == f"{FULL}{FULL_END}\n\n{FULL_END}"


def test_does_not_join_heading_at_end_of_page_with_next_page():
    body = "あ" * 30 + "。"
    page1 = "\n".join([body, body, "第二章"])
    page2 = "\n".join([body, body])

    assert _format(page1, page2) == f"{body}{body}\n\n第二章\n\n{body}{body}"


def test_does_not_join_unfinished_page_with_heading_at_start_of_next_page():
    body = "あ" * 30
    page1 = body
    page2 = "\n".join(["第二章", body + "。", body + "。"])

    assert _format(page1, page2) == f"{body}\n\n第二章\n\n{body}。{body}。"


def test_failed_page_becomes_standalone_paragraph_and_breaks_joining():
    result = _format(f"{FULL}\n{FULL}", PageText("", failed=True), FULL_END)

    assert result == f"{FULL}{FULL}\n\n[p.2 認識失敗]\n\n{FULL_END}"


def test_consecutive_failed_pages_and_failed_first_page():
    result = _format(PageText("", failed=True), PageText("", failed=True), "本文です。")

    assert result == "[p.1 認識失敗]\n\n[p.2 認識失敗]\n\n本文です。"


def test_blank_page_is_skipped_without_breaking_joining():
    assert _format(f"{FULL}\n{FULL}", "  \n\n", FULL_END) == FULL + FULL + FULL_END


def test_empty_input_gives_empty_text():
    assert _format() == ""
    assert _format("", "\n\n") == ""


def test_output_has_single_blank_lines_and_no_edge_blank_lines():
    result = _format("\n\n" + LINE_C + "\n\n\n" + "　" + LINE_C + "\n\n")

    assert result == f"{LINE_C}\n\n{LINE_C}"
    assert not result.startswith("\n") and not result.endswith("\n")


def test_page_numbers_and_headers_are_removed_when_formatting():
    bodies = [FULL_END.replace("い", chr(0x3042 + n * 2)) for n in range(4)]
    pages = [f"吾輩は猫である {n}\n{body}\n- {n} -" for n, body in enumerate(bodies, start=1)]

    assert _format(*pages) == "\n\n".join(bodies)


def test_indent_is_removed_and_short_last_line_ends_paragraph():
    page = "\n".join(["\u3000" + "あ" * 30 + "。", "い" * 20 + "。", "\u3000" + "う" * 30 + "。"])

    assert _format(page) == f"{'あ' * 30}。{'い' * 20}。\n\n{'う' * 30}。"


def test_to_lines_drops_blank_lines():
    assert to_lines("a\n\n  \nb") == ["a", "b"]


# --- Markdown と見出し分割 ---------------------------------------------------


def test_markdown_marks_headings_but_not_failed_page():
    paragraphs = [
        Paragraph("第一章", heading=True),
        Paragraph("本文です。"),
        Paragraph("[p.2 認識失敗]", failed=True),
    ]

    assert render_markdown(paragraphs) == "## 第一章\n\n本文です。\n\n[p.2 認識失敗]"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("# 番号記号", r"\# 番号記号"),
        ("- 項目", r"\- 項目"),
        ("+ 項目", r"\+ 項目"),
        ("---", r"\---"),
        ("> 引用", r"\> 引用"),
        ("1. 項目", r"1\. 項目"),
        ("2) 項目", r"2\) 項目"),
        ("3.14 は円周率", "3.14 は円周率"),
        ("a*b_c`d~e", r"a\*b\_c\`d\~e"),
        ("[注](x) <b> &amp;", r"\[注\](x) \<b\> \&amp;"),
        ("C:\\dir", r"C:\\dir"),
        ("本文の # と - はそのまま。", "本文の # と - はそのまま。"),
    ],
)
def test_markdown_escapes_symbols_in_body(text, expected):
    assert render_markdown([Paragraph(text)]) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("言語 #", r"## 言語 \#"),
        ("#", r"## \#"),
        ("##", r"## \##"),
        ("C#", "## C#"),
    ],
)
def test_markdown_keeps_trailing_hashes_of_heading(text, expected):
    assert render_markdown([Paragraph(text, heading=True)]) == expected


def test_splits_sections_by_heading():
    paragraphs = [
        Paragraph("前書き。"),
        Paragraph("第一章", heading=True),
        Paragraph("第一節", heading=True),
        Paragraph("# 本文。"),
        Paragraph("[p.2 認識失敗]", failed=True),
    ]

    assert split_sections(paragraphs) == (
        Section(None, "前書き。"),
        Section("第一章", ""),
        Section("第一節", "# 本文。\n\n[p.2 認識失敗]"),
    )


def test_splits_no_paragraphs_into_no_sections():
    assert split_sections([]) == ()
