from domain.knowledge_graph.entities.tag_count import TagCount
from domain.knowledge_graph.ports.knowledge_lister import KnowledgeLister


class ListTags:
    def __init__(self, lister: KnowledgeLister) -> None:
        self._lister = lister

    def execute(self) -> list[TagCount]:
        return self._lister.list_tags()
