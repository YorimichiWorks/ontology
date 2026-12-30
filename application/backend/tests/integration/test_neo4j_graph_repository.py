"""空の Neo4j に対して実行する。NEO4J_TEST_URI が未設定ならスキップする。"""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from neo4j import GraphDatabase
from neo4j.time import DateTime

from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot, SnapshotNode
from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.note import Note, NoteLinkChanges, NoteUpdate, Reference
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.entities.tag_count import TagCount
from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    GraphNotEmptyError,
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSnapshotError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from domain.knowledge_graph.use_cases.create_knowledge_batch import (
    BatchNote,
    BatchReference,
    BatchSource,
    CreateKnowledgeBatch,
)
from domain.knowledge_graph.use_cases.create_note import CreateNote
from domain.knowledge_graph.use_cases.create_source import CreateSource
from domain.knowledge_graph.use_cases.delete_note import DeleteNote
from domain.knowledge_graph.use_cases.delete_source import DeleteSource
from domain.knowledge_graph.use_cases.delete_tag import DeleteTag
from domain.knowledge_graph.use_cases.export_graph import ExportGraph
from domain.knowledge_graph.use_cases.import_knowledge import ImportKnowledge
from domain.knowledge_graph.use_cases.inspect_graph import InspectGraph
from domain.knowledge_graph.use_cases.restore_graph import RestoreGraph
from domain.knowledge_graph.use_cases.search_related_nodes import SearchRelatedNodes
from domain.knowledge_graph.use_cases.update_note import UpdateNote
from domain.knowledge_graph.use_cases.update_source import UpdateSource
from infrastructure.file_snapshot_store import FileSnapshotStore
from infrastructure.neo4j_node_search import Neo4jNodeSearch
from infrastructure.neo4j_store.neo4j_detail_repository import Neo4jDetailRepository
from infrastructure.neo4j_store.neo4j_edit_repository import Neo4jEditRepository
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor
from infrastructure.neo4j_store.neo4j_import_repository import Neo4jImportRepository
from infrastructure.neo4j_store.neo4j_list_repository import Neo4jListRepository
from infrastructure.neo4j_store.neo4j_search_repository import Neo4jSearchRepository
from infrastructure.neo4j_store.neo4j_snapshot_repository import Neo4jSnapshotRepository


class _SampleLoader:
    """投入するテストデータを返す。"""

    def load(self) -> tuple[list[Source], list[Note]]:
        source = Source(id="book-1", title="習慣の本", kind="本", summary="習慣の概要")
        notes = [
            Note(
                id="note-1",
                title="勉強は朝食の直後に始める",
                kind="自分の考え",
                body="朝食を食べたら参考書を開く。",
                references=(Reference("book-1", "第1章・12ページ"),),
                tags=("習慣", "学習"),
            ),
            Note(
                id="note-2",
                title="小さく始めて続ける",
                kind="主張",
                body="始める量を小さくする。",
                tags=("習慣",),
                related_notes=("note-1",),
            ),
            Note(id="note-3", title="散歩する", kind="要約", body="短く歩く。", tags=("運動",)),
            Note(id="note-4", title="画面を控える", kind="要約", body="寝る前は見ない。"),
        ]
        return [source], notes


@pytest.fixture
def driver():
    uri = os.getenv("NEO4J_TEST_URI")
    if uri is None:
        pytest.skip("NEO4J_TEST_URI is not set")
    auth = ("neo4j", os.environ["NEO4J_TEST_PASSWORD"])
    with GraphDatabase.driver(uri, auth=auth) as driver:
        # 最後に全件削除するため、データがある接続先では実行しない。
        count = driver.execute_query("MATCH (n) RETURN count(n) AS c").records[0]["c"]
        if count:
            pytest.fail("NEO4J_TEST_URI must point to an empty database")
        yield driver
        driver.execute_query("MATCH (n) DETACH DELETE n")


def _all_nodes(driver) -> list[Node]:
    records = driver.execute_query(
        "MATCH (n) RETURN elementId(n) AS key, labels(n) AS labels, properties(n) AS properties"
    ).records
    return [
        Node(r["key"], tuple(r["labels"]), _timestamps_as_text(r["properties"])) for r in records
    ]


def _timestamps_as_text(properties):
    return {
        name: value.iso_format() if isinstance(value, DateTime) else value
        for name, value in properties.items()
    }


def _counts(driver) -> tuple[int, int]:
    query = """
    CALL { MATCH (n) RETURN count(n) AS nodes }
    CALL { MATCH ()-[r]->() RETURN count(r) AS relationships }
    RETURN nodes, relationships
    """
    record = driver.execute_query(query).records[0]
    return record["nodes"], record["relationships"]


def test_import_and_search(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    search = Neo4jSearchRepository(executor)
    importer_repository = Neo4jImportRepository(executor)
    importer = ImportKnowledge(_SampleLoader(), importer_repository)

    importer.execute()
    first = _counts(driver)
    importer.execute()

    assert _counts(driver) == first
    result = SearchRelatedNodes(search, Neo4jNodeSearch(search)).execute("朝食")
    names = {node.properties["name"] for node in result.nodes}
    assert names == {
        "勉強は朝食の直後に始める",
        "習慣の本",
        "習慣",
        "学習",
        "小さく始めて続ける",
    }
    locations = [r.properties.get("location") for r in result.relationships]
    assert "第1章・12ページ" in locations
    assert all("body" not in n.properties for n in result.nodes if "Source" in n.labels)


def test_search_ignores_case(driver):
    driver.execute_query("CREATE (:Tag {name: 'Python'})")

    nodes = Neo4jNodeSearch(Neo4jSearchRepository(Neo4jExecutor(driver, "neo4j"))).search(
        "pyTH", 10
    )

    assert [node.properties["name"] for node in nodes] == ["Python"]


def test_searches_summary_and_note_body(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    CreateSource(editor).execute("資料A", "本", summary="概要の納豆")
    CreateNote(editor).execute("ノートB", "主張", "本文の豆腐")
    search = Neo4jNodeSearch(Neo4jSearchRepository(executor))

    def names(keyword):
        return [node.properties["name"] for node in search.search(keyword, 10)]

    assert names("納豆") == ["資料A"]
    assert names("豆腐") == ["ノートB"]


def test_searches_by_exact_id(driver):
    driver.execute_query(
        "CREATE (:Note {id: 'note-abc', name: 'ノートA'}), "
        "(:Source {id: 'book-abc', name: '資料B'}), "
        "(:Note {id: 'note-xyz', name: 'note のメモ'})"
    )

    assert _search_names(driver, "note-abc") == ["ノートA"]
    assert _search_names(driver, "book-abc") == ["資料B"]
    assert "ノートA" not in _search_names(driver, "note-ab")


def _search_names(driver, keyword: str, limit: int = 20) -> list[str]:
    search = Neo4jNodeSearch(Neo4jSearchRepository(Neo4jExecutor(driver, "neo4j")))
    return [node.properties["name"] for node in search.search(keyword, limit)]


def test_ranks_japanese_names_and_respects_limit(driver):
    driver.execute_query(
        "UNWIND ['朝', '朝食の記録', '朝食', '読書'] AS name CREATE (:Tag {name: name})"
    )

    assert _search_names(driver, "朝食", 1) == ["朝食"]
    assert _search_names(driver, "玄米") == []
    assert _search_names(driver, "朝") == ["朝", "朝食", "朝食の記録"]


def test_name_match_ranks_before_body_match(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    CreateNote(editor).execute("読書", "主張", "朝食の後に読む。朝食は大事。")
    CreateNote(editor).execute("朝食", "主張", "-")
    CreateNote(editor).execute("運動", "主張", "夜に走る")

    assert _search_names(driver, "朝食") == ["朝食", "読書"]


def test_does_not_search_legacy_source_body(driver):
    driver.execute_query("CREATE (:Source {name: '資料', body: '納豆', summary: '概要'})")

    assert _search_names(driver, "納豆") == []
    assert _search_names(driver, "概要") == ["資料"]


@pytest.mark.parametrize("name", ["Straße", "ﬁle", "Cafe\u0301", "ｶﾞｲﾄﾞ"])
def test_finds_a_registered_name_by_itself(driver, name):
    driver.execute_query("CREATE (:Tag {name: $name})", name=name)

    assert _search_names(driver, name) == [name]


def test_symbol_only_query_and_lucene_syntax_are_safe(driver):
    driver.execute_query("CREATE (:Tag {name: 'Python'}), (:Tag {name: 'C++'})")

    assert _search_names(driver, "!?") == []
    assert _search_names(driver, 'Python AND (a:b) "x" ~*?\\') == ["Python"]
    assert _search_names(driver, "c++") == ["C++"]


def test_search_on_empty_graph_prepares_indexes(driver):
    assert _search_names(driver, "朝食") == []


def test_create_source_and_note(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    source_id = CreateSource(editor).execute("追加した本", "本")
    create_note = CreateNote(editor)
    first_id = create_note.execute("追加した一つ目", "主張", "本文", tags=["追加タグ"])
    create_note.execute(
        "追加した二つ目",
        "主張",
        "本文",
        references=[Reference(source_id, "第1章")],
        tags=["追加タグ"],
        related_notes=[first_id],
    )

    # 資料1、ノート2、タグ1。TAGGED 2、REFERENCES 1、RELATED_TO 1。
    assert _counts(driver) == (4, 4)
    with pytest.raises(DuplicateKnowledgeError):
        create_note.execute("追加した一つ目", "主張", "本文")
    with pytest.raises(DuplicateKnowledgeError):
        CreateSource(editor).execute("追加した本", "本")
    assert _counts(driver) == (4, 4)


def test_edit_knowledge_preserves_neighbors(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    create_source = CreateSource(editor)
    source_id = create_source.execute("資料", "本", "https://example.org", "旧概要")
    unreferenced_id = create_source.execute("未参照の資料", "本")
    create_note = CreateNote(editor)
    related_id = create_note.execute("関連ノート", "主張", "関連する本文")
    note_id = create_note.execute(
        "ノート",
        "主張",
        "本文",
        references=[Reference(source_id, "第1章")],
        tags=["タグ"],
        related_notes=[related_id],
    )
    update_note = UpdateNote(editor)
    update_source = UpdateSource(editor)
    delete_note = DeleteNote(editor)
    delete_source = DeleteSource(editor)

    result = update_note.execute(note_id, NoteUpdate(title="更新後のノート"))
    updated = update_source.execute(source_id, None, None, "", "新概要")
    reader = Neo4jDetailRepository(executor)
    assert result == reader.get_note(note_id)
    assert updated == reader.get_source(source_id)
    assert updated.url is None and updated.summary == "新概要"
    assert updated.referenced_by[0].title == result.title == "更新後のノート"
    nodes = _all_nodes(driver)
    by_id = {node.properties.get("id"): dict(node.properties) for node in nodes}
    note, source = by_id[note_id], by_id[source_id]
    for properties in (note, source):
        assert properties.pop("created_at") < properties.pop("updated_at")
    assert note == {
        "id": note_id,
        "name": "更新後のノート",
        "kind": "主張",
        "body": "本文",
    }
    assert source == {
        "id": source_id,
        "name": "資料",
        "kind": "本",
        "summary": "新概要",
    }
    assert _counts(driver) == (5, 3)

    with pytest.raises(SourceReferencedError, match="force=true"):
        delete_source.execute(source_id)
    assert _counts(driver) == (5, 3)

    delete_source.execute(unreferenced_id)
    delete_source.execute(source_id, force=True)
    assert _counts(driver) == (3, 2)
    delete_note.execute(note_id)
    assert _counts(driver) == (2, 0)

    with pytest.raises(KnowledgeNotFoundError):
        update_note.execute(note_id, NoteUpdate())
    with pytest.raises(KnowledgeNotFoundError):
        update_source.execute(source_id, None, None, None)
    with pytest.raises(KnowledgeNotFoundError):
        delete_note.execute(note_id)
    with pytest.raises(KnowledgeNotFoundError):
        delete_source.execute(source_id, force=True)


def test_delete_tag(driver):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    create_note = CreateNote(editor)
    note_id = create_note.execute("ノート", "主張", "本文", tags=["使用中", "未使用"])
    UpdateNote(editor).execute(note_id, NoteUpdate(tags=["使用中"]))
    delete_tag = DeleteTag(editor)

    delete_tag.execute("未使用")
    assert _counts(driver) == (2, 1)

    with pytest.raises(TagReferencedError, match="force=true"):
        delete_tag.execute("使用中")
    assert _counts(driver) == (2, 1)

    delete_tag.execute("使用中", force=True)
    assert _counts(driver) == (1, 0)

    with pytest.raises(KnowledgeNotFoundError):
        delete_tag.execute("使用中", force=True)


@pytest.mark.parametrize("missing", ["source", "related_note"])
def test_add_note_rolls_back_when_target_disappears(driver, missing):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    source_id = CreateSource(editor).execute("本", "book", None, "要約")
    related_id = CreateNote(editor).execute("関連", "主張", "本文")
    # 事前確認後に対象の一部が消えた状態で、保存処理を直接呼ぶ。
    note = Note(
        id="note-new",
        title="新規",
        kind="主張",
        body="本文",
        references=(
            Reference(source_id, "第1章"),
            Reference("missing" if missing == "source" else source_id, "第2章"),
        ),
        tags=("新規タグ",),
        related_notes=(related_id, "missing") if missing == "related_note" else (related_id,),
    )

    with pytest.raises(KnowledgeNotFoundError):
        editor.add_note(note)

    assert editor.find_note_id(note.title) is None
    assert _counts(driver) == (2, 0)


def test_create_batch_links_new_knowledge(driver):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))

    created = CreateKnowledgeBatch(editor).execute(
        [BatchSource("本", "book", key="s")],
        [
            BatchNote(
                "一つ目",
                "主張",
                "本文",
                key="a",
                references=[BatchReference(source_key="s", location="第1章")],
                tags=["睡眠"],
                related_note_keys=["b"],
            ),
            BatchNote("二つ目", "主張", "本文", key="b", related_note_keys=["a"]),
        ],
    )

    first_id, second_id = (note.id for note in created.notes)
    assert _counts(driver) == (4, 4)
    assert editor.find_source_id("本") == created.sources[0].id
    assert editor.find_existing_note_ids([first_id, second_id]) == {first_id, second_id}


def test_add_batch_rolls_back_when_target_disappears(driver):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    source = Source(id="source-new", title="本", kind="book")
    note = Note(
        id="note-new",
        title="新規",
        kind="主張",
        body="本文",
        references=(Reference("missing"),),
        tags=("新規タグ",),
    )

    with pytest.raises(KnowledgeNotFoundError):
        editor.add_batch([source], [note])

    assert _counts(driver) == (0, 0)


def test_update_note_replaces_only_specified_links(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    create_source = CreateSource(editor)
    first_id = create_source.execute("資料1", "本")
    second_id = create_source.execute("資料2", "本")
    create_note = CreateNote(editor)
    related_id = create_note.execute("関連", "主張", "本文")
    note_id = create_note.execute(
        "対象",
        "主張",
        "本文",
        references=[Reference(first_id)],
        tags=["旧タグ"],
        related_notes=[related_id],
    )

    result = UpdateNote(editor).execute(
        note_id, NoteUpdate(references=[Reference(second_id, "第2章")], tags=["新タグ"])
    )

    assert result.tags == ("新タグ",)
    assert result.references[0].source_id == second_id
    assert result.related_notes[0].id == related_id
    assert result == Neo4jDetailRepository(executor).get_note(note_id)
    records, _, _ = driver.execute_query(
        "MATCH (n:Note {id: $id})-[r]->(m) "
        "RETURN type(r) AS type, coalesce(m.id, m.name) AS target ORDER BY type, target",
        id=note_id,
    )
    assert [(r["type"], r["target"]) for r in records] == [
        ("REFERENCES", second_id),
        ("RELATED_TO", related_id),
        ("TAGGED", "新タグ"),
    ]
    with pytest.raises(KnowledgeNotFoundError):
        UpdateNote(editor).execute("note-missing", NoteUpdate(tags=["x"]))


def _links(driver, note_id):
    records, _, _ = driver.execute_query(
        "MATCH (n:Note {id: $id})-[r]->(m) "
        "RETURN type(r) AS type, coalesce(m.id, m.name) AS target, r.location AS location "
        "ORDER BY type, target, location",
        id=note_id,
    )
    return [(r["type"], r["target"], r["location"]) for r in records]


def test_update_note_applies_link_diff(driver):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    create_source = CreateSource(editor)
    first_id = create_source.execute("資料1", "本")
    second_id = create_source.execute("資料2", "本")
    create_note = CreateNote(editor)
    keep_id = create_note.execute("残す関連", "主張", "本文")
    drop_id = create_note.execute("外す関連", "主張", "本文")
    note_id = create_note.execute(
        "対象",
        "主張",
        "本文",
        references=[
            Reference(first_id, "第1章"),
            Reference(first_id, "第2章"),
            Reference(second_id),
        ],
        tags=["残す", "外す"],
        related_notes=[keep_id, drop_id],
    )
    update = UpdateNote(editor)

    result = update.execute(
        note_id,
        NoteUpdate(
            add_references=[Reference(first_id, "第1章"), Reference(first_id, "第3章")],
            remove_references=[second_id],
            add_tags=["残す", "新"],
            remove_tags=["外す", "付いていない"],
            add_related_notes=[keep_id],
            remove_related_notes=[drop_id, "note-unknown"],
        ),
    )
    assert result.tags == ("新", "残す")
    assert [item.id for item in result.related_notes] == [keep_id]
    assert {ref.location for ref in result.references} == {"第1章", "第2章", "第3章"}
    update.execute(note_id, NoteUpdate(add_references=[Reference(first_id, "第1章")]))

    assert _links(driver, note_id) == [
        ("REFERENCES", first_id, "第1章"),
        ("REFERENCES", first_id, "第2章"),
        ("REFERENCES", first_id, "第3章"),
        ("RELATED_TO", keep_id, None),
        ("TAGGED", "新", None),
        ("TAGGED", "残す", None),
    ]

    update.execute(note_id, NoteUpdate(remove_references=[first_id]))

    assert [link for link in _links(driver, note_id) if link[0] == "REFERENCES"] == []


def test_update_note_diff_rolls_back_when_limit_is_exceeded(driver):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    note_id = CreateNote(editor).execute("対象", "主張", "本文", tags=[f"t{i}" for i in range(20)])
    before = _links(driver, note_id)

    with pytest.raises(InvalidKnowledgeError, match="limit of 20"):
        UpdateNote(editor).execute(
            note_id, NoteUpdate(title="変更", remove_tags=["t0"], add_tags=["a", "b"])
        )

    assert _links(driver, note_id) == before
    assert _all_nodes_named(driver, "変更") == 0


def test_update_note_diff_rolls_back_when_target_is_missing(driver):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    note_id = CreateNote(editor).execute("対象", "主張", "本文", tags=["残す"])
    # ユースケースの事前確認をすり抜けて、保存時に参照先がなくなった場合を再現する。
    links = NoteLinkChanges(remove_tags=("残す",), add_related_notes=("note-gone",))

    with pytest.raises(KnowledgeNotFoundError):
        editor.update_note(note_id, {}, links, lambda _: None)

    assert _links(driver, note_id) == [("TAGGED", "残す", None)]


def _all_nodes_named(driver, name) -> int:
    return driver.execute_query("MATCH (n {name: $name}) RETURN count(n) AS c", name=name).records[
        0
    ]["c"]


def test_node_timestamps(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)

    def properties(label):
        nodes = _all_nodes(driver)
        return next(node.properties for node in nodes if label in node.labels)

    note_id = CreateNote(editor).execute("ノート", "主張", "本文", tags=["タグ"])
    created = properties("Note")
    assert created["created_at"] == created["updated_at"]
    assert properties("Tag")["created_at"] == properties("Tag")["updated_at"]

    UpdateNote(editor).execute(note_id, NoteUpdate(tags=["タグ"]))
    updated = properties("Note")
    assert updated["created_at"] == created["created_at"]
    assert updated["updated_at"] > created["updated_at"]


def test_import_preserves_created_at(driver):
    importer = ImportKnowledge(
        _SampleLoader(), Neo4jImportRepository(Neo4jExecutor(driver, "neo4j"))
    )
    query = (
        "MATCH (n) RETURN coalesce(n.id, n.name) AS id, "
        "n.created_at AS created_at, n.updated_at AS updated_at"
    )

    def timestamps():
        records = driver.execute_query(query).records
        return {r["id"]: (r["created_at"], r["updated_at"]) for r in records}

    importer.execute()
    first = timestamps()
    importer.execute()
    second = timestamps()

    for id, (created_at, updated_at) in first.items():
        assert created_at is not None and updated_at is not None
        assert second[id][0] == created_at


def _content(snapshot):
    """復元で変わるキーを、ノードの内容に置き換えて比較できる形にする。"""
    nodes = {n.key: repr((n.labels, sorted(n.properties.items()))) for n in snapshot.nodes}
    relationships = sorted(
        repr((nodes[r.start_key], r.type, nodes[r.end_key], sorted(r.properties.items())))
        for r in snapshot.relationships
    )
    return sorted(nodes.values()), relationships


def test_export_and_restore(driver, tmp_path):
    executor = Neo4jExecutor(driver, "neo4j")
    snapshots = Neo4jSnapshotRepository(executor)
    importer_repository = Neo4jImportRepository(executor)
    ImportKnowledge(_SampleLoader(), importer_repository).execute()
    original = snapshots.read_snapshot()
    store = FileSnapshotStore(tmp_path / "graph.jsonl.gz")
    ExportGraph(snapshots, store).execute()
    restore = RestoreGraph(store, snapshots)

    with pytest.raises(GraphNotEmptyError):
        restore.execute()
    restore.execute(replace=True)
    assert _content(snapshots.read_snapshot()) == _content(original)

    driver.execute_query("MATCH (n) DETACH DELETE n")
    restore.execute()
    assert _content(snapshots.read_snapshot()) == _content(original)


def test_inspection_of_imported_data_has_no_structural_errors(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    snapshots = Neo4jSnapshotRepository(executor)
    ImportKnowledge(_SampleLoader(), Neo4jImportRepository(executor)).execute()

    report = InspectGraph(snapshots, snapshots).execute()

    assert snapshots.read_unique_constraints() >= {
        ("Source", "id"),
        ("Note", "id"),
        ("Tag", "name"),
    }
    assert [f for f in report.findings if f.severity == "error"] == []
    assert not [f for f in report.findings if f.rule == "missing-timestamp"]


def test_inspection_reads_names_that_cannot_be_restored(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    snapshots = Neo4jSnapshotRepository(executor)
    driver.execute_query("CREATE (:`My Label` {name: 'x'})")

    with pytest.raises(InvalidSnapshotError):
        snapshots.read_snapshot()
    report = InspectGraph(snapshots, snapshots).execute()

    assert "unexpected-label" in {f.rule for f in report.findings}


def test_failed_restore_keeps_existing_data(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    snapshots = Neo4jSnapshotRepository(executor)
    driver.execute_query("CREATE (:Tag {name: '残る'})")
    duplicated = GraphSnapshot(
        (SnapshotNode("a", ("Tag",), {"name": "x"}), SnapshotNode("b", ("Tag",), {"name": "x"})),
        (),
    )

    with pytest.raises(GraphUnavailableError):
        snapshots.restore_snapshot(duplicated, replace=True)

    assert [n.properties["name"] for n in snapshots.read_snapshot().nodes] == ["残る"]


def test_list_tags_and_knowledge(driver):
    driver.execute_query(
        """
        CREATE (old:Note {id: 'n-old', name: '古い', kind: '主張', body: '本文',
                          updated_at: datetime('2026-01-01T00:00:00Z')}),
               (new:Note {id: 'n-new', name: '新しい', kind: '考え', body: '本文',
                          updated_at: datetime('2026-02-01T00:00:00Z')}),
               (:Note {id: 'n-none', name: '日時なし', kind: '主張', body: '本文'}),
               (:Source {id: 's-1', name: '資料', kind: '本', body: '原文',
                         updated_at: datetime('2026-01-01T00:00:00Z')}),
               (both:Tag {name: '両方'}), (one:Tag {name: '片方'}), (:Tag {name: '未使用'}),
               (old)-[:TAGGED]->(both), (new)-[:TAGGED]->(both), (old)-[:TAGGED]->(one)
        """
    )
    executor = Neo4jExecutor(driver, "neo4j")
    lister = Neo4jListRepository(executor)

    def ids(items):
        return [item.id for item in items]

    assert lister.list_tags() == [
        TagCount("両方", 2),
        TagCount("片方", 1),
        TagCount("未使用", 0),
    ]
    assert ids(lister.list_notes(None, None, 20, 0)) == ["n-new", "n-old", "n-none"]
    assert ids(lister.list_notes(None, None, 1, 1)) == ["n-old"]
    assert ids(lister.list_notes("両方", None, 20, 0)) == ["n-new", "n-old"]
    assert ids(lister.list_notes("両方", "主張", 20, 0)) == ["n-old"]
    assert lister.list_notes("ない", None, 20, 0) == []
    assert lister.list_sources("本", 20, 0) == [
        KnowledgeSummary("s-1", "資料", "本", "2026-01-01T00:00:00.000000000+00:00")
    ]
    assert lister.list_sources("Web記事", 20, 0) == []


def test_get_note_and_source_with_links(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    source_id = CreateSource(editor).execute("本", "book", None, "要約")
    other_id = CreateNote(editor).execute("関連", "主張", "関連の本文")
    note_id = CreateNote(editor).execute(
        "ノート",
        "主張",
        "本文",
        references=[Reference(source_id, "第1章")],
        tags=["睡眠"],
        related_notes=[other_id],
    )
    reader = Neo4jDetailRepository(executor)

    note = reader.get_note(note_id)
    source = reader.get_source(source_id)

    assert note is not None
    assert (note.title, note.body, note.tags) == ("ノート", "本文", ("睡眠",))
    assert [(r.source_id, r.title, r.location) for r in note.references] == [
        (source_id, "本", "第1章")
    ]
    assert [n.id for n in note.related_notes] == [other_id]
    assert note.updated_at is not None
    assert source is not None
    assert [n.id for n in source.referenced_by] == [note_id]
    # 関連ノートは、向きのとおり出る側にだけ表示する。
    other = reader.get_note(other_id)
    assert other is not None
    assert other.related_notes == ()
    assert reader.get_note("none") is None
    assert reader.get_source("none") is None


@pytest.mark.parametrize("kind", ["note", "source"])
def test_detail_failure_rolls_back_update(driver, monkeypatch, kind):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    reader = Neo4jDetailRepository(executor)
    note = CreateNote(editor).execute("題", "本", "本文", tags=["旧"])
    source = CreateSource(editor).execute("資料", "本")
    before = (reader.get_note(note), reader.get_source(source))

    def fail(record):
        assert record["title"] == "新"
        raise RuntimeError("detail failed")

    monkeypatch.setattr(f"infrastructure.neo4j_store.neo4j_edit_repository.{kind}_detail", fail)
    with pytest.raises(RuntimeError, match="detail failed"):
        if kind == "note":
            UpdateNote(editor).execute(note, NoteUpdate(title="新", tags=["新"]))
        else:
            UpdateSource(editor).execute(source, title="新")
    assert (reader.get_note(note), reader.get_source(source)) == before


@pytest.mark.parametrize("kind", ["note", "source"])
def test_concurrent_edits_return_own_details(driver, kind):
    editor = Neo4jEditRepository(Neo4jExecutor(driver, "neo4j"))
    note = CreateNote(editor).execute("題", "本", "本文")
    source = CreateSource(editor).execute("資料", "本")
    ready = Barrier(4)

    def edit(value):
        ready.wait(timeout=10)
        if kind == "note":
            detail = UpdateNote(editor).execute(note, NoteUpdate(body=value, tags=[value]))
            assert detail.tags == (value,)
            return detail.body
        return UpdateSource(editor).execute(source, summary=value).summary

    values = ["a", "b", "c", "d"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(edit, values)) == values


def test_duplicate_rename_rolls_back(driver):
    executor = Neo4jExecutor(driver, "neo4j")
    editor = Neo4jEditRepository(executor)
    reader = Neo4jDetailRepository(executor)
    note = CreateNote(editor).execute("題", "本", "本文")
    source = CreateSource(editor).execute("資料", "本")
    CreateNote(editor).execute("既存", "本", "本文")
    CreateSource(editor).execute("既存", "本")
    with pytest.raises(DuplicateKnowledgeError):
        UpdateNote(editor).execute(note, NoteUpdate(title=" 既存 "))
    with pytest.raises(DuplicateKnowledgeError):
        UpdateSource(editor).execute(source, title="既存")
    assert reader.get_note(note).title == "題"
    assert reader.get_source(source).title == "資料"
