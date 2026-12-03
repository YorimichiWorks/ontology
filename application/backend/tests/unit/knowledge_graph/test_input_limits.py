import pytest

from domain.knowledge_graph import limits
from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import InvalidKnowledgeError


def _source(**values) -> Source:
    return Source(**{"id": "s", "title": "t", "kind": "k", "body": "b"} | values)


def _note(**values) -> Note:
    return Note(**{"id": "n", "title": "t", "kind": "k", "body": "b"} | values)


def _text(length: int) -> str:
    return "あ" * length


def _ids(count: int) -> tuple[str, ...]:
    return tuple(str(i) for i in range(count))


_CASES = [
    (lambda n: _source(id=_text(n)), limits.MAX_ID_LENGTH),
    (lambda n: _source(title=_text(n)), limits.MAX_TITLE_LENGTH),
    (lambda n: _source(kind=_text(n)), limits.MAX_KIND_LENGTH),
    (lambda n: _source(body=_text(n)), limits.MAX_SOURCE_BODY_LENGTH),
    (lambda n: _source(url=_text(n)), limits.MAX_URL_LENGTH),
    (lambda n: _source(summary=_text(n)), limits.MAX_SUMMARY_LENGTH),
    (lambda n: _note(id=_text(n)), limits.MAX_ID_LENGTH),
    (lambda n: _note(title=_text(n)), limits.MAX_TITLE_LENGTH),
    (lambda n: _note(kind=_text(n)), limits.MAX_KIND_LENGTH),
    (lambda n: _note(body=_text(n)), limits.MAX_NOTE_BODY_LENGTH),
    (lambda n: _note(references=(Reference("s"),) * n), limits.MAX_REFERENCES),
    (lambda n: _note(tags=_ids(n)), limits.MAX_TAGS),
    (lambda n: _note(tags=(_text(n),)), limits.MAX_TAG_LENGTH),
    (lambda n: _note(related_notes=_ids(n)), limits.MAX_RELATED_NOTES),
    (lambda n: _note(related_notes=(_text(n),)), limits.MAX_ID_LENGTH),
    (lambda n: Reference(_text(n)), limits.MAX_ID_LENGTH),
    (lambda n: Reference("s", _text(n)), limits.MAX_LOCATION_LENGTH),
]


@pytest.mark.parametrize(("build", "limit"), _CASES)
def test_accepts_value_at_limit_and_rejects_over_limit(build, limit):
    build(limit)

    with pytest.raises(InvalidKnowledgeError, match=f"limit of {limit}"):
        build(limit + 1)


@pytest.mark.parametrize(
    ("entity", "build", "body_limit"),
    [(Note, _note, limits.MAX_NOTE_BODY_LENGTH), (Source, _source, limits.MAX_SOURCE_BODY_LENGTH)],
)
def test_partial_update_uses_entity_text_constraints(entity, build, body_limit):
    for field, limit in (
        ("title", limits.MAX_TITLE_LENGTH),
        ("kind", limits.MAX_KIND_LENGTH),
        ("body", body_limit),
    ):
        value = _text(limit)
        assert entity.build_update_changes(**{field: value}) == {field: value}
        for validate in (build, entity.build_update_changes):
            with pytest.raises(InvalidKnowledgeError, match="must not be blank"):
                validate(**{field: "  "})
            with pytest.raises(InvalidKnowledgeError, match=f"limit of {limit}"):
                validate(**{field: value + "あ"})


def test_update_changes_preserve_body_and_distinguish_omitted_url_from_clear():
    assert Note.build_update_changes(title=" 新しい名前 ", body=" 本文\n") == {
        "title": "新しい名前",
        "body": " 本文\n",
    }
    assert Source.build_update_changes() == {}
    assert Source.build_update_changes(url="") == {"url": None}
    assert Source.build_update_changes(summary="") == {"summary": None}
    assert Source.build_update_changes(summary=" 概要 ") == {"summary": "概要"}
    with pytest.raises(InvalidKnowledgeError, match=f"limit of {limits.MAX_SUMMARY_LENGTH}"):
        Source.build_update_changes(summary=_text(limits.MAX_SUMMARY_LENGTH + 1))
    assert Source.build_update_changes(url=" https://example.org ") == {
        "url": "https://example.org"
    }
    with pytest.raises(InvalidKnowledgeError, match=f"limit of {limits.MAX_URL_LENGTH}"):
        Source.build_update_changes(url=_text(limits.MAX_URL_LENGTH + 1))
