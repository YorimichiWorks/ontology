from dataclasses import dataclass
from pathlib import Path

from neo4j import Driver, GraphDatabase
from neo4j.exceptions import DriverError

from core.config import Settings
from domain.knowledge_graph.ports.start_node_search import StartNodeSearch
from domain.knowledge_graph.use_cases.create_note import CreateNote
from domain.knowledge_graph.use_cases.create_source import CreateSource
from domain.knowledge_graph.use_cases.delete_note import DeleteNote
from domain.knowledge_graph.use_cases.delete_source import DeleteSource
from domain.knowledge_graph.use_cases.export_graph import ExportGraph
from domain.knowledge_graph.use_cases.import_knowledge import ImportKnowledge
from domain.knowledge_graph.use_cases.restore_graph import RestoreGraph
from domain.knowledge_graph.use_cases.search_related_nodes import SearchRelatedNodes
from domain.knowledge_graph.use_cases.update_note import UpdateNote
from domain.knowledge_graph.use_cases.update_source import UpdateSource
from infrastructure.bm25_node_search import Bm25NodeSearch
from infrastructure.file_snapshot_store import FileSnapshotStore
from infrastructure.gemini_node_search import GeminiNodeSearch
from infrastructure.neo4j_graph_repository import Neo4jGraphRepository
from infrastructure.vertex_ai_embedding import VertexAiEmbedding
from infrastructure.yaml_knowledge_loader import YamlKnowledgeLoader


@dataclass(frozen=True)
class Container:
    search_related_nodes: SearchRelatedNodes
    create_source: CreateSource
    create_note: CreateNote
    update_note: UpdateNote
    update_source: UpdateSource
    delete_note: DeleteNote
    delete_source: DeleteSource


def build_neo4j_driver(settings: Settings) -> Driver:
    """Neo4j のドライバを作る。接続は最初の問い合わせまで行わない。"""
    if not settings.neo4j_uri or not settings.neo4j_password:
        raise ValueError("NEO4J_URI and NEO4J_PASSWORD must be set")
    try:
        return GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_username, settings.neo4j_password.get_secret_value()),
            # 待機中に切れた接続を再利用しないよう、使う前に確認する。
            liveness_check_timeout=30,
            connection_timeout=15,
            max_transaction_retry_time=15,
        )
    except (DriverError, ValueError) as e:
        # 元の例外の文面には接続先が含まれ得るため、型名だけを残す。
        raise ValueError(f"Invalid Neo4j configuration ({type(e).__name__})") from None


def build_container(settings: Settings) -> Container:
    repository = Neo4jGraphRepository(build_neo4j_driver(settings), settings.neo4j_database)
    search: StartNodeSearch
    if settings.graph_search_backend == "gemini":
        project = settings.vertex_ai_project
        if project is None:
            raise ValueError("VERTEX_AI_PROJECT must be set for Gemini graph search")
        embedding = VertexAiEmbedding(
            project, settings.vertex_ai_location, settings.gemini_embedding_model
        )
        search = GeminiNodeSearch(repository, embedding)
    else:
        search = Bm25NodeSearch(repository)
    return Container(
        search_related_nodes=SearchRelatedNodes(repository, search),
        create_source=CreateSource(repository),
        create_note=CreateNote(repository),
        update_note=UpdateNote(repository),
        update_source=UpdateSource(repository),
        delete_note=DeleteNote(repository),
        delete_source=DeleteSource(repository),
    )


def build_import_knowledge(driver: Driver, settings: Settings, directory: Path) -> ImportKnowledge:
    return ImportKnowledge(
        loader=YamlKnowledgeLoader(directory),
        writer=Neo4jGraphRepository(driver, settings.neo4j_database),
    )


def build_export_graph(driver: Driver, settings: Settings, path: Path) -> ExportGraph:
    return ExportGraph(
        reader=Neo4jGraphRepository(driver, settings.neo4j_database),
        store=FileSnapshotStore(path),
    )


def build_restore_graph(driver: Driver, settings: Settings, path: Path) -> RestoreGraph:
    return RestoreGraph(
        store=FileSnapshotStore(path),
        restorer=Neo4jGraphRepository(driver, settings.neo4j_database),
    )
