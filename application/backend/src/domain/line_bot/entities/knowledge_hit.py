from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeHit:
    """検索で見つかったナレッジ1件。"""

    kind: str
    title: str
    excerpt: str = ""
