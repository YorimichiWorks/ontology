"""グラフ全体を受け取り、指摘の一覧を返す検査ルール。"""

import re
import unicodedata
from collections.abc import Hashable, Iterable

from domain.knowledge_graph.entities.finding import Finding, Severity
from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot, SnapshotNode


def find_duplicate_titles(snapshot: GraphSnapshot) -> list[Finding]:
    """同じ種類(資料またはノート)で、タイトルが同じもの。"""
    findings = []
    for label in ("Source", "Note"):
        groups = _group(
            (str(node.properties.get("name", "")).strip(), _identify(node))
            for node in _nodes(snapshot, label)
        )
        findings += [
            Finding(
                "duplicate-title",
                "warning",
                tuple(sorted(ids)),
                f"{label} のタイトルが重複: {title}",
            )
            for title, ids in sorted(groups.items())
            if title and len(ids) > 1
        ]
    return findings


def find_unused_tags(snapshot: GraphSnapshot) -> list[Finding]:
    used = {r.end_key for r in snapshot.relationships if r.type == "TAGGED"}
    names = sorted(_identify(n) for n in _nodes(snapshot, "Tag") if n.key not in used)
    return [Finding("unused-tag", "warning", (name,), "使われていないタグ") for name in names]


def find_tag_variants(snapshot: GraphSnapshot) -> list[Finding]:
    """全角と半角、大文字と小文字、空白、_ と - の違いしかないタグ。"""
    groups = _group(
        (_normalize_tag(_identify(node)), _identify(node)) for node in _nodes(snapshot, "Tag")
    )
    return [
        Finding("tag-variant", "warning", tuple(sorted(names)), "表記ゆれの可能性があるタグ")
        for _, names in sorted(groups.items())
        if len(names) > 1
    ]


def find_notes_without_reference(snapshot: GraphSnapshot) -> list[Finding]:
    referencing = {r.start_key for r in snapshot.relationships if r.type == "REFERENCES"}
    return _report_each(
        (n for n in _nodes(snapshot, "Note") if n.key not in referencing),
        "note-without-reference",
        "info",
        "参照元がないノート",
    )


def find_isolated_notes(snapshot: GraphSnapshot) -> list[Finding]:
    """タグがなく、ほかのノートとも関連していないノート。"""
    linked = set()
    for r in snapshot.relationships:
        if r.type == "TAGGED":
            linked.add(r.start_key)
        elif r.type == "RELATED_TO":
            linked.update((r.start_key, r.end_key))
    return _report_each(
        (n for n in _nodes(snapshot, "Note") if n.key not in linked),
        "isolated-note",
        "warning",
        "タグも関連ノートもないノート",
    )


def find_sources_without_summary(snapshot: GraphSnapshot) -> list[Finding]:
    return _report_each(
        (
            n
            for n in _nodes(snapshot, "Source")
            if not str(n.properties.get("summary") or "").strip()
        ),
        "source-without-summary",
        "info",
        "概要(summary)がない資料",
    )


INSPECTION_RULES = (
    find_duplicate_titles,
    find_unused_tags,
    find_tag_variants,
    find_isolated_notes,
    find_notes_without_reference,
    find_sources_without_summary,
)


def _nodes(snapshot: GraphSnapshot, label: str) -> list[SnapshotNode]:
    return [node for node in snapshot.nodes if label in node.labels]


def _identify(node: SnapshotNode) -> str:
    """利用者が対象を指定できる値。タグは名前、それ以外は id。"""
    name = "name" if "Tag" in node.labels else "id"
    return str(node.properties.get(name, f"({name} なし)"))


def _normalize_tag(name: str) -> str:
    normalized = unicodedata.normalize("NFKC", name).casefold()
    # 記号だけのタグが、すべて同じ空文字列にならないようにする。
    return re.sub(r"[\s_-]+", "", normalized) or normalized


def _group(pairs: Iterable[tuple[Hashable, str]]) -> dict[Hashable, list[str]]:
    groups: dict[Hashable, list[str]] = {}
    for key, value in pairs:
        groups.setdefault(key, []).append(value)
    return groups


def _report_each(
    nodes: Iterable[SnapshotNode], rule: str, severity: Severity, message: str
) -> list[Finding]:
    return [Finding(rule, severity, (id,), message) for id in sorted(map(_identify, nodes))]
