import pytest

from domain.knowledge_graph.entities.note import Note, NoteLinkChanges, Reference
from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.use_cases.update_note import UpdateNote


class InMemoryNoteEditor:
    def __init__(self) -> None:
        self.source_ids = {"source-1", "source-2"}
        self.note_ids = {"note-1", "note-2"}
        self.calls: list[tuple] = []

    def find_existing_source_ids(self, ids):
        return self.source_ids & set(ids)

    def find_existing_note_ids(self, ids):
        return self.note_ids & set(ids)

    def update_note(self, id, changes, links):
        self.calls.append((id, changes, links))


def test_replaces_only_specified_links():
    editor = InMemoryNoteEditor()

    UpdateNote(editor).execute(
        "note-1",
        references=[Reference("source-1", "第1章"), Reference("source-1", "第1章")],
        tags=["睡眠", " 睡眠 "],
        related_notes=[],
    )

    assert editor.calls == [
        (
            "note-1",
            {},
            NoteLinkChanges(
                references=(Reference("source-1", "第1章"),),
                tags=("睡眠",),
                related_notes=(),
            ),
        )
    ]


def test_omitted_links_are_not_passed():
    editor = InMemoryNoteEditor()

    UpdateNote(editor).execute("note-1", title=" 新題 ")

    assert editor.calls == [("note-1", {"title": "新題"}, NoteLinkChanges())]


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"references": [Reference("source-9")]}, "Unknown source: source-9"),
        ({"related_notes": ["note-2", "note-9"]}, "Unknown note: note-9"),
        ({"related_notes": ["note-1"]}, "cannot relate to itself"),
        ({"tags": ["  "]}, "tag must not be blank"),
        ({"tags": [str(i) for i in range(21)]}, "limit of 20"),
    ],
)
def test_rejects_invalid_links_without_updating(arguments, message):
    editor = InMemoryNoteEditor()

    with pytest.raises(InvalidKnowledgeError, match=message):
        UpdateNote(editor).execute("note-1", title="新題", **arguments)

    assert editor.calls == []


def test_build_link_changes_defaults_to_no_changes():
    assert Note.build_link_changes("note-1") == NoteLinkChanges()


def test_build_link_changes_distinguishes_empty_from_omitted():
    assert Note.build_link_changes("note-1", references=[], tags=[]) == NoteLinkChanges(
        references=(), tags=(), related_notes=None
    )
