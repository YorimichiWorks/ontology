import pytest

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.transcript import Transcript
from domain.transcription.errors import InvalidPage, TooManyPages
from domain.transcription.limits import MAX_PAGES
from domain.transcription.use_cases.format_transcript import format_transcript


def test_page_text_keeps_text_of_successful_page():
    page = PageText("本文")

    assert (page.text, page.failed) == ("本文", False)


def test_failed_page_may_be_empty():
    assert PageText("", failed=True).failed


def test_failed_page_with_text_is_rejected():
    with pytest.raises(InvalidPage):
        PageText("本文", failed=True)


def test_transcript_has_text_and_one_based_failed_pages():
    pages = [PageText("一枚目です。"), PageText("", failed=True), PageText("三枚目です。")]

    transcript = Transcript.from_pages(pages)

    assert transcript.failed_pages == (2,)
    assert transcript.text == "一枚目です。\n\n[p.2 認識失敗]\n\n三枚目です。"


def test_transcript_accepts_max_pages_and_rejects_more():
    Transcript.from_pages([PageText("")] * MAX_PAGES)
    with pytest.raises(TooManyPages):
        Transcript.from_pages([PageText("")] * (MAX_PAGES + 1))


def test_format_transcript_of_no_pages_is_empty():
    transcript = format_transcript([])

    assert (transcript.text, transcript.sections, transcript.failed_pages) == ("", (), ())
