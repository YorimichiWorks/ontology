class KnowledgeError(Exception):
    """利用者にメッセージを伝えてよい業務上の失敗。"""


class InvalidInputError(KnowledgeError):
    """指定された内容が受け付けられない。"""


class ConflictError(KnowledgeError):
    """登録されているナレッジの状態と両立しない。"""


class InvalidSearchError(InvalidInputError):
    """検索条件が受け付けられる範囲にない。"""


class InvalidKnowledgeError(InvalidInputError):
    """取り込むナレッジの内容に不備がある。"""


class DuplicateKnowledgeError(ConflictError):
    """同じ種類で同じタイトルのナレッジがすでにある。"""

    def __init__(self, existing_id: str) -> None:
        super().__init__(f"Same title already exists: {existing_id}")
        self.existing_id = existing_id


class DuplicateBatchError(ConflictError):
    """一括作成で、タイトルの重複がある。メッセージは1行に1件を示す。"""


class GraphUnavailableError(Exception):
    """グラフの保存先を利用できない。"""


class KnowledgeNotFoundError(KnowledgeError):
    """指定されたノート、資料、タグが存在しない。"""


class SourceReferencedError(ConflictError):
    """ノートから参照されている資料は通常の削除ができない。"""


class TagReferencedError(ConflictError):
    """ノートに付いているタグは通常の削除ができない。"""


class InvalidSnapshotError(Exception):
    """スナップショットが壊れているか、扱えない内容を含む。"""


class GraphNotEmptyError(Exception):
    """復元先にデータがあり、置き換えが指定されていない。"""
