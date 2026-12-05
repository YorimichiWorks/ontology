from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.limits import DEFAULT_LIST_LIMIT, MAX_KIND_LENGTH, MAX_TAG_LENGTH
from domain.knowledge_graph.ports.knowledge_lister import KnowledgeLister
from domain.knowledge_graph.utils.check_list_arguments import check_page, normalize_filter


class ListNotes:
    def __init__(self, lister: KnowledgeLister) -> None:
        self._lister = lister

    def execute(
        self,
        tag: str | None = None,
        kind: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        offset: int = 0,
    ) -> list[KnowledgeSummary]:
        check_page(limit, offset)
        return self._lister.list_notes(
            normalize_filter("tag", tag, MAX_TAG_LENGTH),
            normalize_filter("kind", kind, MAX_KIND_LENGTH),
            limit,
            offset,
        )
