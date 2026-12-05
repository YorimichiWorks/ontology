class InvalidSearchError(Exception):
    """検索条件が受け付けられる範囲にない。"""


class InvalidKnowledgeError(Exception):
    """取り込むナレッジの内容に不備がある。"""


class DuplicateKnowledgeError(Exception):
    """同じ種類で同じタイトルのナレッジがすでにある。"""

    def __init__(self, existing_id: str) -> None:
        super().__init__(f"Same title already exists: {existing_id}")
        self.existing_id = existing_id


class GraphUnavailableError(Exception):
    """グラフの保存先を利用できない。"""


class KnowledgeNotFoundError(Exception):
    """指定された ID のノートまたは資料が存在しない。"""


class SourceReferencedError(Exception):
    """ノートから参照されている資料は通常の削除ができない。"""


class EmbeddingUnavailableError(Exception):
    """検索に必要な埋め込みを取得できない。"""


class InvalidSnapshotError(Exception):
    """スナップショットが壊れているか、扱えない内容を含む。"""


class GraphNotEmptyError(Exception):
    """復元先にデータがあり、置き換えが指定されていない。"""
