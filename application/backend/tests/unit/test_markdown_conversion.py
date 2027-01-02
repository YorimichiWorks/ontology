import asyncio
from contextlib import nullcontext
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from domain.markdown_conversion.entities.classification_result import (
    ClassificationResult,
    Selection,
)
from domain.markdown_conversion.use_cases.convert_book_to_markdown import ConvertBookToMarkdown
from domain.markdown_conversion.utils.candidates import extract
from domain.markdown_conversion.utils.markdown import (
    ChapterHeading,
    ContentChanged,
    render,
    validate,
    verify,
)
from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import ArchiveFailed
from infrastructure.vertex_chapter_classifier import VertexChapterClassifier
from presentation.http.markdown_conversion import register_markdown_route
from presentation.http.paths import MARKDOWN_CONVERSIONS_PATH

BOOK = "書籍\r\n第\r\n\r\n１\r\n章\r\n考える・\r\n力\r\n本文。\r\n　原文  \r\n末尾"
MARKDOWN = "書籍\r\n\r\n## 第１章 考える・力\r\n\r\n本文。\r\n　原文  \r\n末尾"


def converter():
    classifier = AsyncMock()
    classifier.classify.return_value = ClassificationResult([Selection(1, 2, 7)], [], [], [])
    return ConvertBookToMarkdown(classifier, AsyncMock()), classifier


def test_preserves_body_and_saves_verified_markdown():
    convert, classifier = converter()
    result = asyncio.run(convert.execute(BOOK))
    assert result.markdown == MARKDOWN
    assert not result.warnings
    convert._archive.save.assert_awaited_once_with(MARKDOWN, TranscriptFormat.MARKDOWN)
    classifier.classify.assert_awaited_once()
    assert "末尾" not in str(classifier.classify.call_args)


@pytest.mark.parametrize("text", ["目次\n本文", "第1章\n本文", "第1章では説明\n第２章のまとめ"])
def test_no_upload_when_no_candidate_or_full_text(text):
    convert, classifier = converter()
    result = asyncio.run(convert.execute(text))
    assert result.markdown is None and result.warnings
    classifier.classify.assert_not_called()
    convert._archive.save.assert_not_called()


@pytest.mark.parametrize(
    "label", ["序章", "最終章", "終章", "第一章", "1章", "第 ２ 章", "Chapter 1 Thinking"]
)
def test_candidates(label):
    candidates, error = extract([label, "← Kindle", "23/239ページ 11%", "a", "b", "c", "d"])
    assert not error
    assert [x.line for x in candidates[0].following] == [4, 5, 6]


@pytest.mark.parametrize(
    "selection",
    [
        Selection(2, 2, 7),
        Selection(1, 1, 7),
        Selection(1, 2, 4),
        Selection(1, 2, 8),
        Selection(1, 2, 99),
    ],
)
def test_invalid_ranges(selection):
    convert, classifier = converter()
    classifier.classify.return_value = ClassificationResult([selection], [], [], [])
    result = asyncio.run(convert.execute(BOOK))
    assert result.markdown is None and result.warnings
    convert._archive.save.assert_not_called()


def test_truncated_and_duplicate_candidates():
    lines = ["第1章" + "a" * 101, "第2章", "本文", "a", "b", "c", "d"]
    candidates, _ = extract(lines)
    decision = ClassificationResult([Selection(1, 1, 1), Selection(2, 2, 2)], [], [2], [])
    headings, warnings = validate(lines, candidates, decision)
    assert not headings
    assert [message[:3] for message in warnings[:2]] == ["1行目", "2行目"]
    assert "確定できた章" in warnings[-1]


def test_reject_changed_content():
    with pytest.raises(ContentChanged):
        verify(["序章", "a"], [ChapterHeading(1, 1, 1, "序章")], ["## 序章", "b"])


def test_retry_schema_error(monkeypatch):
    client = VertexChapterClassifier("project", "model")
    session = Mock()
    session.post.return_value.status_code = 200

    def answer(text):
        return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]}

    session.post.return_value.json.side_effect = [
        answer("{}"),
        answer('{"chapters":[],"excluded":[1],"uncertain":[],"missing_chapters":[]}'),
    ]
    monkeypatch.setattr("google.auth.default", lambda **kwargs: (None, None))

    monkeypatch.setattr(
        "infrastructure.vertex_chapter_classifier.AuthorizedSession", lambda _: nullcontext(session)
    )
    monkeypatch.setattr("asyncio.sleep", AsyncMock())
    result = asyncio.run(client.classify(extract(BOOK.splitlines())[0]))
    assert result.calls == 2 and result.excluded == [1]
    assert "末尾" not in str(session.post.call_args)


def test_http():
    convert, _ = converter()
    convert._archive.save.side_effect = ArchiveFailed()
    app = FastAPI()
    auth = AsyncMock()
    register_markdown_route(app, auth, convert)
    with TestClient(app) as client:

        def upload(name, data):
            return client.post(MARKDOWN_CONVERSIONS_PATH, files={"file": (name, data)})

        assert upload("x.pdf", b"abc").status_code == 400
        assert upload("x.txt", b"\xff").status_code == 400
        assert upload("x.txt", b"").status_code == 422
        assert upload("x.txt", b"x" * (5 * 1024 * 1024 + 1)).status_code == 413
        response = upload("本.txt", BOOK.encode())
        assert response.status_code == 200
        data = response.json()
        assert data["file_name"] == "本.md" and data["markdown"] == MARKDOWN
        assert not data["archived"] and data["status"] == "review_required"
        auth.authenticate.assert_awaited()


def test_partial_conversion_keeps_uncertain_lines():
    text = "序章\n\nはじめ。\n1\n2\n3\n4\n5\n第1章内容\n本文。\n終章"
    convert, classifier = converter()
    classifier.classify.return_value = ClassificationResult(
        [Selection(2, 9, 9), Selection(1, 1, 1)], [], [3], []
    )
    result = asyncio.run(convert.execute(text))
    assert result.markdown == "## 序章\n\nはじめ。\n1\n2\n3\n4\n5\n\n## 第1章 内容\n\n本文。\n終章"
    assert result.archived and result.warnings


def test_failed_verification_never_saves(monkeypatch):
    convert, _ = converter()
    monkeypatch.setattr(
        "domain.markdown_conversion.utils.markdown.verify", Mock(side_effect=ContentChanged)
    )
    with pytest.raises(ContentChanged):
        asyncio.run(convert.execute(BOOK))
    convert._archive.save.assert_not_called()


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Chapter 1\nThinking\nFast and Slow", "Chapter 1 Thinking Fast and Slow"),
        ("Chapter\n1 Thinking  \n\n  Fast\nand Slow", "Chapter 1 Thinking Fast and Slow"),
        ("第\n１\n章\n考え\nる力", "第１章 考える力"),
        ("第1章 AI\nToolsの\n使い方", "第1章 AI Toolsの使い方"),
    ],
)
def test_multiline_title_word_boundaries(source, expected):
    body = "本文。\n続き。\nその次。\n末尾。"
    lines = (source + "\n" + body).splitlines(keepends=True)
    candidates, error = extract(lines)
    assert not error
    decision = ClassificationResult([Selection(1, 1, len(source.splitlines()))], [], [], [])
    headings, warnings = validate(lines, candidates, decision)
    assert not warnings
    assert render(lines, headings) == f"## {expected}\n\n{body}"


@pytest.mark.parametrize(
    ("labels", "warning_lines"),
    [
        (["第三章"], [1]),
        (["第3章"], [1]),
        (["序章", "第一章", "第２章", "三章", "Chapter 4", "最終章"], []),
        (["第一章", "第三章", "第4章", "終章"], [2]),
        (["第一章", "第一章", "第二章", "一章"], [2, 4]),
        (["第9章", "第十章", "第十一章", "第12章"], [1]),
        (["第十九章", "第二十章", "第21章"], [1]),
        (["第九十九章", "第百章", "第百一章", "第一〇二章", "第一零三章"], [1]),
        (["第一章", "第十十章", "第二章"], [2]),
    ],
)
def test_chapter_sequence_across_number_formats(labels, warning_lines):
    lines = labels + ["本文。"] * 4
    candidates, error = extract(lines)
    assert not error
    selections = [Selection(i, i, i) for i in range(1, len(labels) + 1)]
    headings, warnings = validate(lines, candidates, ClassificationResult(selections, [], [], []))
    assert [h.title for h in headings] == labels
    assert warnings == [f"{i}行目の章番号の順序・欠落を確認してください。" for i in warning_lines]


@pytest.mark.parametrize("first_end", [2, 3, 4])
def test_reject_range_overlapping_split_chapter(first_end):
    body = "本文。\n続き。\nその次。\n末尾。"
    lines = ("第1章\n第\n2\n章\n" + body).splitlines(keepends=True)
    candidates, error = extract(lines)
    assert not error
    selections = [Selection(1, 1, first_end), Selection(2, 2, 4)]
    headings, warnings = validate(lines, candidates, ClassificationResult(selections, [], [], []))
    assert "1行目の見出し範囲を確認してください。" in warnings
    assert render(lines, headings) == f"第1章\n\n## 第2章\n\n{body}"


@pytest.mark.parametrize(
    ("prefix", "title"),
    [
        ("前文。ページ8/224.3%", "第1章 話す技術"),
        ("書名 【リフロー型】: ", "第１章 :"),
        ("10/500ページ ●2%", "第2部 構成"),
        ("", "2年目 「実践」"),
        ("", "PART 2 方法"),
    ],
)
def test_ocr_heading_preserves_prefix(prefix, title):
    lines = ["冒頭\n", prefix + title + "\n", *["本文\n"] * 7]
    candidates, reason = extract(lines)
    assert reason is None
    assert candidates[0].candidate[0].text == title
    result = ClassificationResult([Selection(1, 2, 2)], [], [], [])
    headings, _ = validate(lines, candidates, result)
    expected = prefix + "\n\n" if prefix else "\n"
    assert render(lines, headings) == "冒頭\n" + expected + "## " + title + "\n\n" + "本文\n" * 7
