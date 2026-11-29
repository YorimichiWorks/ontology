"""空の Neo4j に対して実行する。NEO4J_TEST_URI が未設定ならスキップする。"""

import os
from pathlib import Path

import pytest
from neo4j import GraphDatabase

from domain.knowledge_graph.entities.note import Reference
from domain.knowledge_graph.errors import DuplicateKnowledgeError
from domain.knowledge_graph.use_cases.create_note import CreateNote
from domain.knowledge_graph.use_cases.create_source import CreateSource
from domain.knowledge_graph.use_cases.import_knowledge import ImportKnowledge
from domain.knowledge_graph.use_cases.search_related_nodes import SearchRelatedNodes
from infrastructure.neo4j_graph_repository import Neo4jGraphRepository
from infrastructure.yaml_knowledge_loader import YamlKnowledgeLoader

SAMPLE_DIR = Path(__file__).parents[2] / "data" / "sample"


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


def _counts(driver) -> tuple[int, int]:
    query = """
    CALL { MATCH (n) RETURN count(n) AS nodes }
    CALL { MATCH ()-[r]->() RETURN count(r) AS relationships }
    RETURN nodes, relationships
    """
    record = driver.execute_query(query).records[0]
    return record["nodes"], record["relationships"]


def test_import_and_search(driver):
    repository = Neo4jGraphRepository(driver, "neo4j")
    importer = ImportKnowledge(YamlKnowledgeLoader(SAMPLE_DIR), repository)

    importer.execute()
    first = _counts(driver)
    importer.execute()

    assert _counts(driver) == first
    result = SearchRelatedNodes(repository).execute("朝食", 1)
    names = {node.properties["name"] for node in result.nodes}
    assert names == {
        "勉強は朝食の直後に始める",
        "続ける習慣のつくり方(架空の本)",
        "習慣",
        "学習",
        "小さく始めて続ける",
    }
    locations = [r.properties.get("location") for r in result.relationships]
    assert "第1章・12ページ" in locations
    assert all("body" not in n.properties for n in result.nodes if "Source" in n.labels)


def test_search_ignores_case(driver):
    driver.execute_query("CREATE (:Tag {name: 'Python'})")

    nodes = Neo4jGraphRepository(driver, "neo4j").find_by_name("pyTH", 10)

    assert [node.properties["name"] for node in nodes] == ["Python"]


def test_create_source_and_note(driver):
    repository = Neo4jGraphRepository(driver, "neo4j")
    source_id = CreateSource(repository).execute("追加した本", "本", "原文")
    create_note = CreateNote(repository)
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
        CreateSource(repository).execute("追加した本", "本", "原文")
    assert _counts(driver) == (4, 4)
