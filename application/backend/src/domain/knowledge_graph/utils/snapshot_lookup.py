"""検査ルールが共通で使う、スナップショットの引き方。"""

from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot, SnapshotNode


def nodes_with_label(snapshot: GraphSnapshot, label: str) -> list[SnapshotNode]:
    return [node for node in snapshot.nodes if label in node.labels]


def identify(node: SnapshotNode) -> str:
    """利用者が対象を指定できる値。タグは名前、それ以外は id。

    どちらもない場合は、DB 上の要素 ID を示す。
    """
    name = "name" if "Tag" in node.labels else "id"
    value = node.properties.get(name)
    if isinstance(value, str) and value.strip():
        return value
    return f"(要素ID: {node.key})"
