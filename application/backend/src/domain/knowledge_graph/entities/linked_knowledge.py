from dataclasses import dataclass


@dataclass(frozen=True)
class LinkedKnowledge:
    """詳細から辿れる、関連ノートや参照元ノートへのリンク。"""

    id: str
    title: str
