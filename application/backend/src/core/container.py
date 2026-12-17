from dataclasses import dataclass
from pathlib import Path

from neo4j import Driver, GraphDatabase
from neo4j.exceptions import DriverError

from core.config import Settings
from domain.knowledge_graph.use_cases.create_note import CreateNote
from domain.knowledge_graph.use_cases.create_source import CreateSource
from domain.knowledge_graph.use_cases.delete_note import DeleteNote
from domain.knowledge_graph.use_cases.delete_source import DeleteSource
from domain.knowledge_graph.use_cases.delete_tag import DeleteTag
from domain.knowledge_graph.use_cases.export_graph import ExportGraph
from domain.knowledge_graph.use_cases.get_note import GetNote
from domain.knowledge_graph.use_cases.get_source import GetSource
from domain.knowledge_graph.use_cases.import_knowledge import ImportKnowledge
from domain.knowledge_graph.use_cases.inspect_graph import InspectGraph
from domain.knowledge_graph.use_cases.list_notes import ListNotes
from domain.knowledge_graph.use_cases.list_sources import ListSources
from domain.knowledge_graph.use_cases.list_tags import ListTags
from domain.knowledge_graph.use_cases.restore_graph import RestoreGraph
from domain.knowledge_graph.use_cases.search_related_nodes import SearchRelatedNodes
from domain.knowledge_graph.use_cases.update_note import UpdateNote
from domain.knowledge_graph.use_cases.update_source import UpdateSource
from domain.line_bot.use_cases.reply_to_mention import ReplyToMention
from domain.transcription.use_cases.format_transcript import FormatTranscript
from domain.transcription.use_cases.transcribe_image import TranscribeImage
from infrastructure.bm25_node_search import Bm25NodeSearch
from infrastructure.document_ai_recognizer import DocumentAiRecognizer
from infrastructure.file_snapshot_store import FileSnapshotStore
from infrastructure.gcs_recognition_archive import GcsRecognitionArchive
from infrastructure.gcs_transcript_archive import GcsTranscriptArchive
from infrastructure.line_message_replier import LineMessageReplier
from infrastructure.neo4j_store.neo4j_detail_repository import Neo4jDetailRepository
from infrastructure.neo4j_store.neo4j_edit_repository import Neo4jEditRepository
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor
from infrastructure.neo4j_store.neo4j_import_repository import Neo4jImportRepository
from infrastructure.neo4j_store.neo4j_list_repository import Neo4jListRepository
from infrastructure.neo4j_store.neo4j_search_repository import Neo4jSearchRepository
from infrastructure.neo4j_store.neo4j_snapshot_repository import Neo4jSnapshotRepository
from infrastructure.node_knowledge_finder import NodeKnowledgeFinder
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
    delete_tag: DeleteTag
    list_tags: ListTags
    list_notes: ListNotes
    list_sources: ListSources
    get_note: GetNote
    get_source: GetSource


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
    executor = Neo4jExecutor(build_neo4j_driver(settings), settings.neo4j_database)
    search = Neo4jSearchRepository(executor)
    editor = Neo4jEditRepository(executor)
    lister = Neo4jListRepository(executor)
    reader = Neo4jDetailRepository(executor)
    return Container(
        search_related_nodes=SearchRelatedNodes(
            search, Bm25NodeSearch(search), settings.graph_search_hops
        ),
        create_source=CreateSource(editor),
        create_note=CreateNote(editor),
        update_note=UpdateNote(editor),
        update_source=UpdateSource(editor),
        delete_note=DeleteNote(editor),
        delete_source=DeleteSource(editor),
        delete_tag=DeleteTag(editor),
        list_tags=ListTags(lister),
        list_notes=ListNotes(lister),
        list_sources=ListSources(lister),
        get_note=GetNote(reader),
        get_source=GetSource(reader),
    )


def build_transcribe_image(settings: Settings) -> TranscribeImage:
    required = {
        "DOCUMENT_AI_PROJECT_ID": settings.document_ai_project_id,
        "DOCUMENT_AI_PROCESSOR_ID": settings.document_ai_processor_id,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise ValueError(f"Missing Document AI settings: {', '.join(missing)}")
    archive = None
    if settings.document_ai_archive_bucket:
        archive = GcsRecognitionArchive(
            settings.document_ai_project_id, settings.document_ai_archive_bucket
        )
    return TranscribeImage(
        DocumentAiRecognizer(
            project_id=settings.document_ai_project_id,
            location=settings.document_ai_location,
            processor_id=settings.document_ai_processor_id,
            timeout_seconds=settings.document_ai_timeout_seconds,
            max_concurrency=settings.document_ai_max_concurrency,
        ),
        archive,
    )


def build_reply_to_mention(settings: Settings) -> ReplyToMention | None:
    """LINE の設定がなければ None を返す。片方だけ欠けている場合は起動しない。"""
    required = {
        "LINE_CHANNEL_SECRET": settings.line_channel_secret,
        "LINE_CHANNEL_ACCESS_TOKEN": settings.line_channel_access_token,
    }
    missing = [name for name, value in required.items() if not value]
    if len(missing) == len(required):
        return None
    if missing:
        raise ValueError(f"Missing LINE settings: {', '.join(missing)}")
    search = Neo4jSearchRepository(
        Neo4jExecutor(build_neo4j_driver(settings), settings.neo4j_database)
    )
    return ReplyToMention(
        LineMessageReplier(settings.line_channel_access_token.get_secret_value()),
        NodeKnowledgeFinder(Bm25NodeSearch(search)),
    )


def build_format_transcript(settings: Settings) -> FormatTranscript:
    archive = None
    if settings.document_ai_archive_bucket:
        archive = GcsTranscriptArchive(
            settings.document_ai_project_id, settings.document_ai_archive_bucket
        )
    return FormatTranscript(archive)


def build_import_knowledge(driver: Driver, settings: Settings, directory: Path) -> ImportKnowledge:
    return ImportKnowledge(
        loader=YamlKnowledgeLoader(directory),
        writer=Neo4jImportRepository(Neo4jExecutor(driver, settings.neo4j_database)),
    )


def build_export_graph(driver: Driver, settings: Settings, path: Path) -> ExportGraph:
    return ExportGraph(
        reader=Neo4jSnapshotRepository(Neo4jExecutor(driver, settings.neo4j_database)),
        store=FileSnapshotStore(path),
    )


def build_inspect_graph(driver: Driver, settings: Settings) -> InspectGraph:
    repository = Neo4jSnapshotRepository(Neo4jExecutor(driver, settings.neo4j_database))
    return InspectGraph(repository, repository)


def build_restore_graph(driver: Driver, settings: Settings, path: Path) -> RestoreGraph:
    return RestoreGraph(
        store=FileSnapshotStore(path),
        restorer=Neo4jSnapshotRepository(Neo4jExecutor(driver, settings.neo4j_database)),
    )
