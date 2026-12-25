import pytest

from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import DuplicateBatchError, InvalidKnowledgeError
from domain.knowledge_graph.use_cases.create_knowledge_batch import (
    BatchNote,
    BatchReference,
    BatchSource,
    CreateKnowledgeBatch,
)


class InMemoryBatchCreator:
    def __init__(self, sources=(), notes=()) -> None:
        self.sources: list[Source] = list(sources)
        self.notes: list[Note] = list(notes)

    def find_source_id(self, title):
        return next((s.id for s in self.sources if s.title == title), None)

    def find_note_id(self, title):
        return next((n.id for n in self.notes if n.title == title), None)

    def find_existing_source_ids(self, ids):
        return {s.id for s in self.sources if s.id in ids}

    def find_existing_note_ids(self, ids):
        return {n.id for n in self.notes if n.id in ids}

    def add_batch(self, sources, notes):
        self.sources.extend(sources)
        self.notes.extend(notes)


def _note(title="題", **fields):
    return BatchNote(title=title, kind="主張", body="本文", **fields)


def test_resolves_keys_and_existing_ids():
    creator = InMemoryBatchCreator(
        [Source("source-old", "既存の本", "book")], [Note("note-old", "既存", "主張", "本文")]
    )

    created = CreateKnowledgeBatch(creator).execute(
        [BatchSource(" 本 ", "book", key="s1")],
        [
            _note(
                "一つ目",
                key="n1",
                references=[
                    BatchReference(source_key="s1", location="第1章"),
                    BatchReference(source_id="source-old"),
                ],
                tags=["睡眠", " 睡眠 "],
                related_notes=["note-old"],
                related_note_keys=["n2"],
            ),
            _note("二つ目", key="n2", related_note_keys=["n1"]),
        ],
    )

    source_id = created.sources[0].id
    first_id, second_id = (n.id for n in created.notes)
    assert (created.sources[0].key, created.sources[0].title) == ("s1", "本")
    first, second = creator.notes[1:]
    assert first.references == (Reference(source_id, "第1章"), Reference("source-old"))
    assert first.tags == ("睡眠",)
    assert first.related_notes == ("note-old", second_id)
    assert second.related_notes == (first_id,)


@pytest.mark.parametrize(
    ("note", "message"),
    [
        (_note(references=[BatchReference(source_key="x")]), "unknown source_key"),
        (_note(references=[BatchReference(source_id="x")]), "unknown source_id"),
        (_note(references=[BatchReference()]), "either source_id or source_key"),
        (_note(related_note_keys=["x"]), "unknown key"),
        (_note(related_notes=["x"]), "unknown id in related_notes"),
        (_note(key="n", related_note_keys=["n"]), "cannot relate to itself"),
        (_note(" "), "title must not be blank"),
    ],
)
def test_adds_nothing_when_a_note_is_invalid(note, message):
    creator = InMemoryBatchCreator()

    with pytest.raises(InvalidKnowledgeError, match=message):
        CreateKnowledgeBatch(creator).execute([BatchSource("本", "book")], [note])

    assert creator.sources == []
    assert creator.notes == []


def test_reports_every_problem_at_once():
    with pytest.raises(InvalidKnowledgeError) as error:
        CreateKnowledgeBatch(InMemoryBatchCreator()).execute(
            [BatchSource(" ", "book", key="s"), BatchSource("本", " ", key="s")]
        )

    assert str(error.value).splitlines() == [
        "sources[1]: duplicate key",
        "sources[0]: Source title must not be blank",
        "sources[1]: Source kind must not be blank",
    ]


def test_rejects_duplicate_titles_in_batch_and_storage():
    creator = InMemoryBatchCreator([Source("source-old", "既存の本", "book")])

    with pytest.raises(DuplicateBatchError) as error:
        CreateKnowledgeBatch(creator).execute(
            [BatchSource("既存の本", "book")], [_note("同じ"), _note(" 同じ ")]
        )

    assert str(error.value).splitlines() == [
        "sources[0]: Same title already exists: source-old",
        "notes[0]: Same title appears more than once",
        "notes[1]: Same title appears more than once",
    ]
    assert len(creator.sources) == 1
    assert creator.notes == []


@pytest.mark.parametrize("count", [0, 101])
def test_rejects_empty_or_oversized_batch(count):
    creator = InMemoryBatchCreator()

    with pytest.raises(InvalidKnowledgeError):
        CreateKnowledgeBatch(creator).execute([BatchSource(f"本{i}", "book") for i in range(count)])

    assert creator.sources == []


def test_accepts_the_maximum_batch():
    creator = InMemoryBatchCreator()

    CreateKnowledgeBatch(creator).execute([BatchSource(f"本{i}", "book") for i in range(100)])

    assert len(creator.sources) == 100
