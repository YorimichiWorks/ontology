import pytest

from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import DuplicateKnowledgeError, InvalidKnowledgeError
from domain.knowledge_graph.use_cases.create_note import CreateNote
from domain.knowledge_graph.use_cases.create_source import CreateSource


class InMemoryKnowledgeCreator:
    def __init__(self) -> None:
        self.sources: list[Source] = []
        self.notes: list[Note] = []

    def find_source_id(self, title):
        return next((s.id for s in self.sources if s.title == title), None)

    def find_note_id(self, title):
        return next((n.id for n in self.notes if n.title == title), None)

    def find_existing_source_ids(self, ids):
        return {s.id for s in self.sources if s.id in ids}

    def find_existing_note_ids(self, ids):
        return {n.id for n in self.notes if n.id in ids}

    def add_source(self, source):
        self.sources.append(source)

    def add_note(self, note):
        self.notes.append(note)


def test_creates_source_with_generated_id():
    creator = InMemoryKnowledgeCreator()

    source_id = CreateSource(creator).execute(" 本の題 ", "本", url=" ")

    assert source_id.startswith("source-")
    assert creator.sources == [Source(source_id, "本の題", "本", url=None)]


@pytest.mark.parametrize(("summary", "expected"), [(" 概要 ", "概要"), (" ", None)])
def test_creates_source_with_summary(summary, expected):
    creator = InMemoryKnowledgeCreator()

    CreateSource(creator).execute("本の題", "本", summary=summary)

    assert creator.sources[0].summary == expected


def test_creates_note_linked_to_existing_nodes():
    creator = InMemoryKnowledgeCreator()
    source_id = CreateSource(creator).execute("本の題", "本")
    create_note = CreateNote(creator)
    first_id = create_note.execute("一つ目", "主張", "本文")
    reference = Reference(source_id, "第1章")

    note_id = create_note.execute(
        "二つ目",
        "主張",
        "本文",
        references=[reference, reference],
        tags=["睡眠", " 睡眠 "],
        related_notes=[first_id],
    )

    assert note_id.startswith("note-")
    assert creator.notes[-1] == Note(
        note_id, "二つ目", "主張", "本文", (reference,), ("睡眠",), (first_id,)
    )


def test_rejects_duplicate_source_title():
    creator = InMemoryKnowledgeCreator()
    use_case = CreateSource(creator)
    source_id = use_case.execute("本の題", "本")

    with pytest.raises(DuplicateKnowledgeError) as error:
        use_case.execute(" 本の題 ", "本")

    assert error.value.existing_id == source_id
    assert len(creator.sources) == 1


def test_rejects_duplicate_note_title():
    creator = InMemoryKnowledgeCreator()
    use_case = CreateNote(creator)
    note_id = use_case.execute("題", "主張", "本文")

    with pytest.raises(DuplicateKnowledgeError) as error:
        use_case.execute("題", "主張", "別の本文")

    assert error.value.existing_id == note_id
    assert len(creator.notes) == 1


@pytest.mark.parametrize(
    "links",
    [
        {"references": [Reference("missing")]},
        {"related_notes": ["missing"]},
        {"tags": [" "]},
    ],
)
def test_rejects_note_with_invalid_links(links):
    creator = InMemoryKnowledgeCreator()

    with pytest.raises(InvalidKnowledgeError):
        CreateNote(creator).execute("題", "主張", "本文", **links)

    assert creator.notes == []


@pytest.mark.parametrize("blank", ["title", "kind"])
def test_rejects_blank_source_field(blank):
    creator = InMemoryKnowledgeCreator()
    fields = {"title": "題", "kind": "種類", blank: " "}

    with pytest.raises(InvalidKnowledgeError):
        CreateSource(creator).execute(**fields)

    assert creator.sources == []


@pytest.mark.parametrize("blank", ["title", "kind", "body"])
def test_rejects_blank_note_field(blank):
    creator = InMemoryKnowledgeCreator()
    fields = {"title": "題", "kind": "種類", "body": "本文", blank: " "}

    with pytest.raises(InvalidKnowledgeError):
        CreateNote(creator).execute(**fields)

    assert creator.notes == []
