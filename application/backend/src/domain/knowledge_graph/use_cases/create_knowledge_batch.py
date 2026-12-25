from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import DuplicateBatchError, InvalidKnowledgeError
from domain.knowledge_graph.limits import MAX_BATCH_ITEMS
from domain.knowledge_graph.ports.knowledge_creator import KnowledgeBatchCreator
from domain.knowledge_graph.utils.new_id import new_id


@dataclass(frozen=True)
class BatchSource:
    """追加する資料。key は、同じ一括作成の中のノートから指すための目印。"""

    title: str
    kind: str
    url: str | None = None
    summary: str | None = None
    key: str | None = None


@dataclass(frozen=True)
class BatchReference:
    """登録済みの資料は source_id、同時に追加する資料は source_key で指す。"""

    source_id: str | None = None
    source_key: str | None = None
    location: str | None = None


@dataclass(frozen=True)
class BatchNote:
    """追加するノート。

    related_notes は登録済みのノートの ID、related_note_keys は同時に追加するノートの key。
    """

    title: str
    kind: str
    body: str
    key: str | None = None
    references: Sequence[BatchReference] = ()
    tags: Sequence[str] = ()
    related_notes: Sequence[str] = ()
    related_note_keys: Sequence[str] = ()


@dataclass(frozen=True)
class CreatedKnowledge:
    id: str
    title: str
    key: str | None = None


@dataclass(frozen=True)
class CreatedBatch:
    sources: tuple[CreatedKnowledge, ...]
    notes: tuple[CreatedKnowledge, ...]


class CreateKnowledgeBatch:
    def __init__(self, creator: KnowledgeBatchCreator) -> None:
        self._creator = creator

    def execute(
        self, sources: Sequence[BatchSource] = (), notes: Sequence[BatchNote] = ()
    ) -> CreatedBatch:
        """全件を検証してから、まとめて追加する。1件でも問題があれば何も追加しない。

        利用者が一度に直せるよう、見つかった問題はすべて報告する。
        入力値はエラーに含めず、位置で示す。
        """
        _check_count(len(sources) + len(notes))
        problems: list[str] = []
        source_ids = [new_id("source") for _ in sources]
        note_ids = [new_id("note") for _ in notes]
        source_keys = _index_keys("sources", [s.key for s in sources], source_ids, problems)
        note_keys = _index_keys("notes", [n.key for n in notes], note_ids, problems)

        new_sources = []
        for index, (item, id) in enumerate(zip(sources, source_ids, strict=True)):
            try:
                new_sources.append(_to_source(id, item))
            except InvalidKnowledgeError as e:
                problems.append(f"sources[{index}]: {e}")

        new_notes: list[tuple[int, Note]] = []
        for index, (item, id) in enumerate(zip(notes, note_ids, strict=True)):
            position = f"notes[{index}]"
            references = _resolve_references(position, item.references, source_keys, problems)
            related = _resolve_related(position, item, note_keys, problems)
            try:
                new_notes.append((index, _to_note(id, item, references, related)))
            except InvalidKnowledgeError as e:
                problems.append(f"{position}: {e}")

        self._check_targets(new_notes, set(source_ids), set(note_ids), problems)
        duplicates = [
            *_find_duplicates("sources", sources, self._creator.find_source_id),
            *_find_duplicates("notes", notes, self._creator.find_note_id),
        ]
        if problems:
            raise InvalidKnowledgeError("\n".join(problems + duplicates))
        if duplicates:
            raise DuplicateBatchError("\n".join(duplicates))

        self._creator.add_batch(new_sources, [note for _, note in new_notes])
        return CreatedBatch(
            sources=tuple(
                CreatedKnowledge(source.id, source.title, item.key)
                for source, item in zip(new_sources, sources, strict=True)
            ),
            notes=tuple(
                CreatedKnowledge(note.id, note.title, notes[index].key) for index, note in new_notes
            ),
        )

    def _check_targets(
        self,
        notes: Sequence[tuple[int, Note]],
        new_source_ids: set[str],
        new_note_ids: set[str],
        problems: list[str],
    ) -> None:
        """登録済みとして指定された参照先と関連先が、存在するか確認する。"""
        source_ids = {r.source_id for _, n in notes for r in n.references} - new_source_ids
        related_ids = {id for _, n in notes for id in n.related_notes} - new_note_ids
        existing_sources = new_source_ids | (
            self._creator.find_existing_source_ids(source_ids) if source_ids else set()
        )
        existing_notes = new_note_ids | (
            self._creator.find_existing_note_ids(related_ids) if related_ids else set()
        )
        for index, note in notes:
            if any(r.source_id not in existing_sources for r in note.references):
                problems.append(f"notes[{index}]: unknown source_id in references")
            if any(id not in existing_notes for id in note.related_notes):
                problems.append(f"notes[{index}]: unknown id in related_notes")


def _check_count(count: int) -> None:
    if count == 0:
        raise InvalidKnowledgeError("No sources or notes to create")
    if count > MAX_BATCH_ITEMS:
        raise InvalidKnowledgeError(f"Batch exceeds the limit of {MAX_BATCH_ITEMS} items")


def _index_keys(
    name: str, keys: Sequence[str | None], ids: Sequence[str], problems: list[str]
) -> dict[str, str]:
    """key から採番した ID を引けるようにする。"""
    indexed: dict[str, str] = {}
    for index, (key, id) in enumerate(zip(keys, ids, strict=True)):
        if key is None:
            continue
        if key in indexed:
            problems.append(f"{name}[{index}]: duplicate key")
        else:
            indexed[key] = id
    return indexed


def _resolve_references(
    position: str,
    references: Sequence[BatchReference],
    source_keys: dict[str, str],
    problems: list[str],
) -> list[tuple[str, str | None]]:
    resolved = []
    for index, reference in enumerate(references):
        where = f"{position}.references[{index}]"
        if (reference.source_id is None) == (reference.source_key is None):
            problems.append(f"{where}: specify either source_id or source_key")
        elif reference.source_id is not None:
            resolved.append((reference.source_id, reference.location))
        elif reference.source_key in source_keys:
            resolved.append((source_keys[reference.source_key], reference.location))
        else:
            problems.append(f"{where}: unknown source_key")
    return resolved


def _resolve_related(
    position: str, note: BatchNote, note_keys: dict[str, str], problems: list[str]
) -> list[str]:
    related = list(note.related_notes)
    for index, key in enumerate(note.related_note_keys):
        if key in note_keys:
            related.append(note_keys[key])
        else:
            problems.append(f"{position}.related_note_keys[{index}]: unknown key")
    return related


def _to_source(id: str, item: BatchSource) -> Source:
    return Source(
        id=id,
        title=item.title.strip(),
        kind=item.kind.strip(),
        url=(item.url or "").strip() or None,
        summary=(item.summary or "").strip() or None,
    )


def _to_note(
    id: str, item: BatchNote, references: list[tuple[str, str | None]], related: list[str]
) -> Note:
    return Note(
        id=id,
        title=item.title.strip(),
        kind=item.kind.strip(),
        body=item.body,
        references=tuple(dict.fromkeys(Reference(*r) for r in references)),
        tags=tuple(dict.fromkeys(tag.strip() for tag in item.tags)),
        related_notes=tuple(dict.fromkeys(related)),
    )


def _find_duplicates(
    name: str,
    items: Sequence[BatchSource] | Sequence[BatchNote],
    find_id: Callable[[str], str | None],
) -> list[str]:
    """ファイル内の重複と、登録済みのタイトルとの重複を返す。"""
    titles = [item.title.strip() for item in items]
    counts = Counter(titles)
    duplicates = []
    for index, title in enumerate(titles):
        if not title:
            continue
        if counts[title] > 1:
            duplicates.append(f"{name}[{index}]: Same title appears more than once")
        existing_id = find_id(title)
        if existing_id is not None:
            duplicates.append(f"{name}[{index}]: Same title already exists: {existing_id}")
    return duplicates
