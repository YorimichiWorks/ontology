"""グラフの構造と、データモデルの制約を検査するルール。

ここで見つかる指摘の多くは、書き込みの検査を通らない経路
(直接の Cypher、古い版のデータなど)で入ったデータの不備である。
"""

from collections import Counter, defaultdict
from collections.abc import Callable

from domain.knowledge_graph import limits
from domain.knowledge_graph.entities.finding import Finding
from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot
from domain.knowledge_graph.utils.snapshot_lookup import identify, nodes_with_label

KNOWN_LABELS = ("Source", "Note", "Tag")

# リレーションの型ごとの、(始点のラベル, 終点のラベル)
RELATIONSHIP_SHAPES = {
    "REFERENCES": ("Note", "Source"),
    "TAGGED": ("Note", "Tag"),
    "RELATED_TO": ("Note", "Note"),
}

# 一意制約を持つべき (ラベル, プロパティ)
REQUIRED_UNIQUE_CONSTRAINTS = (("Source", "id"), ("Note", "id"), ("Tag", "name"))

_REQUIRED_PROPERTIES = {
    "Source": ("id", "name", "kind"),
    "Note": ("id", "name", "kind", "body"),
    "Tag": ("name",),
}

# 文字数の上限を持つ項目: ラベル -> ((プロパティ, 上限), ...)
_LENGTH_LIMITS = {
    "Source": (
        ("id", limits.MAX_ID_LENGTH),
        ("name", limits.MAX_TITLE_LENGTH),
        ("kind", limits.MAX_KIND_LENGTH),
        ("summary", limits.MAX_SUMMARY_LENGTH),
        ("url", limits.MAX_URL_LENGTH),
    ),
    "Note": (
        ("id", limits.MAX_ID_LENGTH),
        ("name", limits.MAX_TITLE_LENGTH),
        ("kind", limits.MAX_KIND_LENGTH),
        ("body", limits.MAX_NOTE_BODY_LENGTH),
    ),
    "Tag": (("name", limits.MAX_TAG_LENGTH),),
}

# ノートから出るリレーションの本数の上限
_COUNT_LIMITS = (
    ("REFERENCES", "参照元", limits.MAX_REFERENCES),
    ("RELATED_TO", "関連ノート", limits.MAX_RELATED_NOTES),
    ("TAGGED", "タグ", limits.MAX_TAGS),
)


def find_unexpected_labels(snapshot: GraphSnapshot) -> list[Finding]:
    """ラベルが Source、Note、Tag のどれか1つだけでないノード。"""
    return [
        Finding(
            "unexpected-label",
            "warning",
            (identify(node),),
            f"想定外のラベル: {', '.join(node.labels) or '(なし)'}",
        )
        for node in snapshot.nodes
        if len(node.labels) != 1 or node.labels[0] not in KNOWN_LABELS
    ]


def find_missing_properties(snapshot: GraphSnapshot) -> list[Finding]:
    """必須の項目がない、文字列でない、空白だけのもの。"""
    findings = []
    for label, required in _REQUIRED_PROPERTIES.items():
        for node in nodes_with_label(snapshot, label):
            invalid = [name for name in required if not _is_filled(node.properties.get(name))]
            if invalid:
                findings.append(
                    Finding(
                        "missing-property",
                        "error",
                        (identify(node),),
                        f"{label} の必須項目が未設定: {', '.join(invalid)}",
                    )
                )
    return findings


def find_missing_timestamps(snapshot: GraphSnapshot) -> list[Finding]:
    findings = []
    for label in KNOWN_LABELS:
        for node in nodes_with_label(snapshot, label):
            missing = [
                name for name in ("created_at", "updated_at") if node.properties.get(name) is None
            ]
            if missing:
                findings.append(
                    Finding(
                        "missing-timestamp",
                        "warning",
                        (identify(node),),
                        f"{label} の日時がない: {', '.join(missing)}",
                    )
                )
    return findings


def find_duplicate_ids(snapshot: GraphSnapshot) -> list[Finding]:
    """同じ id の資料やノート、同じ名前のタグ。一意制約がないと起こる。"""
    findings = []
    for label in KNOWN_LABELS:
        key = "name" if label == "Tag" else "id"
        counts = Counter(
            value
            for node in nodes_with_label(snapshot, label)
            if _is_filled(value := node.properties.get(key))
        )
        findings += [
            Finding(
                "duplicate-id",
                "error",
                (value,),
                f"{label} の {key} が {count} 件のノードで重複",
            )
            for value, count in sorted(counts.items())
            if count > 1
        ]
    return findings


def find_self_loops(snapshot: GraphSnapshot) -> list[Finding]:
    nodes = {node.key: node for node in snapshot.nodes}
    return [
        Finding(
            "self-loop",
            "error",
            (identify(nodes[r.start_key]),),
            f"{r.type} が自分自身を指している",
        )
        for r in snapshot.relationships
        if r.start_key == r.end_key
    ]


def find_invalid_relationships(snapshot: GraphSnapshot) -> list[Finding]:
    """スキーマにない型のリレーション、または両端のラベルが違うもの。"""
    nodes = {node.key: node for node in snapshot.nodes}
    findings = []
    for r in snapshot.relationships:
        shape = RELATIONSHIP_SHAPES.get(r.type)
        start, end = nodes[r.start_key], nodes[r.end_key]
        if shape is None:
            reason = f"想定外のリレーション型: {r.type}"
        elif shape[0] not in start.labels or shape[1] not in end.labels:
            reason = f"{r.type} の両端のラベルが {shape[0]}→{shape[1]} ではない"
        else:
            continue
        findings.append(
            Finding("invalid-relationship", "error", (identify(start), identify(end)), reason)
        )
    return findings


def find_limit_exceeded(snapshot: GraphSnapshot) -> list[Finding]:
    """入力の上限を超えている項目と、リレーションの本数。"""
    problems: dict[str, list[str]] = defaultdict(list)
    nodes = {node.key: node for node in snapshot.nodes}

    for label, field_limits in _LENGTH_LIMITS.items():
        for node in nodes_with_label(snapshot, label):
            for name, limit in field_limits:
                value = node.properties.get(name)
                if isinstance(value, str) and len(value) > limit:
                    problems[node.key].append(f"{name} が {len(value)} 文字(上限 {limit})")

    outgoing = Counter((r.start_key, r.type) for r in snapshot.relationships)
    for (key, type_), count in sorted(outgoing.items()):
        for expected_type, name, limit in _COUNT_LIMITS:
            if type_ == expected_type and "Note" in nodes[key].labels and count > limit:
                problems[key].append(f"{name}が {count} 件(上限 {limit})")

    for r in snapshot.relationships:
        location = r.properties.get("location")
        if (
            r.type == "REFERENCES"
            and isinstance(location, str)
            and len(location) > limits.MAX_LOCATION_LENGTH
        ):
            problems[r.start_key].append(
                f"参照箇所(location)が {len(location)} 文字(上限 {limits.MAX_LOCATION_LENGTH})"
            )

    return [
        Finding(
            "limit-exceeded", "warning", (identify(nodes[key]),), "上限を超過: " + "、".join(items)
        )
        for key, items in sorted(problems.items(), key=lambda p: identify(nodes[p[0]]))
    ]


def find_unreferenced_sources(snapshot: GraphSnapshot) -> list[Finding]:
    referenced = {r.end_key for r in snapshot.relationships if r.type == "REFERENCES"}
    ids = sorted(
        identify(node)
        for node in nodes_with_label(snapshot, "Source")
        if node.key not in referenced
    )
    return [
        Finding("unreferenced-source", "info", (id,), "どのノートからも参照されていない資料")
        for id in ids
    ]


def find_missing_constraints(
    snapshot: GraphSnapshot, existing: frozenset[tuple[str, str]]
) -> list[Finding]:
    """一意制約がない場合。制約は書き込み時に作るため、空のグラフでは検査しない。"""
    if not snapshot.nodes:
        return []
    return [
        Finding("missing-constraint", "error", (f"{label}.{name}",), "一意制約がない")
        for label, name in REQUIRED_UNIQUE_CONSTRAINTS
        if (label, name) not in existing
    ]


def _is_filled(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


# 先頭ほど、ほかの指摘の原因になりやすい。
STRUCTURE_RULES: tuple[Callable[[GraphSnapshot], list[Finding]], ...] = (
    find_unexpected_labels,
    find_invalid_relationships,
    find_self_loops,
    find_duplicate_ids,
    find_missing_properties,
    find_missing_timestamps,
    find_limit_exceeded,
    find_unreferenced_sources,
)
