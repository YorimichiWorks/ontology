class InvalidSearchError(Exception):
    """検索条件が受け付けられる範囲にない。"""


class InvalidKnowledgeError(Exception):
    """取り込むナレッジの内容に不備がある。"""


class GraphUnavailableError(Exception):
    """グラフの保存先を利用できない。"""
