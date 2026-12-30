import pytest

from domain.knowledge_graph.entities.note import Note, NoteLinkChanges, NoteUpdate, Reference
from domain.knowledge_graph.entities.note_detail import NoteDetail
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

    def update_note(self, id, changes, links, validate):
        validate(self)
        self.calls.append((id, changes, links))
        return NoteDetail(id, changes.get("title", "題"), "本", "本文", None, (), (), ())


def test_replaces_only_specified_links():
    editor = InMemoryNoteEditor()

    UpdateNote(editor).execute(
        "note-1",
        NoteUpdate(
            references=[Reference("source-1", "第1章"), Reference("source-1", "第1章")],
            tags=["睡眠", " 睡眠 "],
            related_notes=[],
        ),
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

    UpdateNote(editor).execute("note-1", NoteUpdate(title=" 新題 "))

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
        UpdateNote(editor).execute("note-1", NoteUpdate(title="新題", **arguments))

    assert editor.calls == []


def test_build_link_changes_defaults_to_no_changes():
    assert Note.build_link_changes("note-1", NoteUpdate()) == NoteLinkChanges()


def test_build_link_changes_distinguishes_empty_from_omitted():
    assert Note.build_link_changes("note-1", NoteUpdate(references=[], tags=[])) == NoteLinkChanges(
        references=(), tags=(), related_notes=None
    )


def test_applies_link_diff_without_replacing():
    editor = InMemoryNoteEditor()

    UpdateNote(editor).execute(
        "note-1",
        NoteUpdate(
            add_references=[Reference("source-1", "第1章"), Reference("source-1", "第1章")],
            remove_references=["source-2", "source-2"],
            add_tags=[" 睡眠 ", "睡眠"],
            remove_tags=[" 旧 "],
            add_related_notes=["note-2"],
            remove_related_notes=["note-9"],
        ),
    )

    assert editor.calls == [
        (
            "note-1",
            {},
            NoteLinkChanges(
                add_references=(Reference("source-1", "第1章"),),
                remove_reference_source_ids=("source-2",),
                add_tags=("睡眠",),
                remove_tags=("旧",),
                add_related_notes=("note-2",),
                remove_related_notes=("note-9",),
            ),
        )
    ]
    # 差分指定では、置換の指定(全件削除を含む)になっていない。
    assert editor.calls[0][2].references is None
    assert editor.calls[0][2].tags is None
    assert editor.calls[0][2].related_notes is None


def test_remove_does_not_require_registered_targets():
    editor = InMemoryNoteEditor()

    UpdateNote(editor).execute(
        "note-1", NoteUpdate(remove_references=["source-9"], remove_related_notes=["note-9"])
    )

    assert len(editor.calls) == 1


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"add_references": [Reference("source-9")]}, "Unknown source: source-9"),
        ({"add_related_notes": ["note-9"]}, "Unknown note: note-9"),
        ({"add_related_notes": ["note-1"]}, "cannot relate to itself"),
        ({"add_tags": ["  "]}, "tag must not be blank"),
        ({"remove_tags": ["  "]}, "tag must not be blank"),
        ({"add_tags": [str(i) for i in range(21)]}, "limit of 20"),
        ({"tags": ["a"], "add_tags": ["b"]}, "cannot be combined"),
        ({"references": [], "remove_references": ["source-1"]}, "cannot be combined"),
        ({"related_notes": ["note-2"], "remove_related_notes": ["note-2"]}, "cannot be combined"),
        ({"add_tags": ["a"], "remove_tags": [" a "]}, "both added and removed"),
        (
            {"add_references": [Reference("source-1")], "remove_references": ["source-1"]},
            "both added and removed",
        ),
        ({"add_related_notes": ["note-2"], "remove_related_notes": ["note-2"]}, "both added"),
    ],
)
def test_rejects_invalid_link_diff_without_updating(arguments, message):
    editor = InMemoryNoteEditor()

    with pytest.raises(InvalidKnowledgeError, match=message):
        UpdateNote(editor).execute("note-1", NoteUpdate(title="新題", **arguments))

    assert editor.calls == []


def test_treats_none_link_diff_as_unchanged():
    editor = InMemoryNoteEditor()

    UpdateNote(editor).execute("note-1", NoteUpdate(title="新題"))

    assert editor.calls == [("note-1", {"title": "新題"}, NoteLinkChanges())]


def test_returns_updated_note():
    editor = InMemoryNoteEditor()
    result = UpdateNote(editor).execute("note-1", NoteUpdate(title=" 新題 "))
    assert result.title == "新題"
    assert result.id == "note-1"
