"""スナップショットを gzip 圧縮した JSON Lines のファイルに保存する。

1行目はヘッダー(形式の版、件数、本体の SHA-256)、2行目以降がノードとリレーション。
"""

import gzip
import hashlib
import json
import os
import tempfile
import zlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from neo4j.time import Date, DateTime

from domain.knowledge_graph.entities.graph_snapshot import (
    GraphSnapshot,
    SnapshotNode,
    SnapshotRelationship,
)
from domain.knowledge_graph.errors import InvalidSnapshotError

_FORMAT_VERSION = 1


class FileSnapshotStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def save(self, snapshot: GraphSnapshot) -> None:
        records = [
            {
                "kind": "node",
                "key": n.key,
                "labels": list(n.labels),
                "properties": _encode_properties(n.properties),
            }
            for n in snapshot.nodes
        ] + [
            {
                "kind": "relationship",
                "start_key": r.start_key,
                "type": r.type,
                "end_key": r.end_key,
                "properties": _encode_properties(r.properties),
            }
            for r in snapshot.relationships
        ]
        body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records).encode()
        header = {
            "format_version": _FORMAT_VERSION,
            "exported_at": datetime.now(UTC).isoformat(),
            "nodes": len(snapshot.nodes),
            "relationships": len(snapshot.relationships),
            "sha256": hashlib.sha256(body).hexdigest(),
        }
        content = gzip.compress(json.dumps(header).encode() + b"\n" + body)
        # 途中で失敗しても不完全なファイルを残さない。一時ファイルは所有者だけが読める。
        fd, temporary = tempfile.mkstemp(dir=self._path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(content)
            os.replace(temporary, self._path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def load(self) -> GraphSnapshot:
        try:
            content = gzip.decompress(self._path.read_bytes())
            first_line, _, body = content.partition(b"\n")
            header = json.loads(first_line)
            if header["format_version"] != _FORMAT_VERSION:
                raise InvalidSnapshotError("Unsupported snapshot format version")
            if header["sha256"] != hashlib.sha256(body).hexdigest():
                raise InvalidSnapshotError("Snapshot checksum mismatch")
            nodes: list[SnapshotNode] = []
            relationships: list[SnapshotRelationship] = []
            # 本文中の U+2028 などで分割されないよう、改行コードだけで区切る。
            for line in body.split(b"\n")[:-1]:
                record = json.loads(line)
                kind = record.pop("kind")
                record["properties"] = {k: _decode(v) for k, v in record["properties"].items()}
                if kind == "node":
                    record["labels"] = tuple(record["labels"])
                    nodes.append(SnapshotNode(**record))
                elif kind == "relationship":
                    relationships.append(SnapshotRelationship(**record))
                else:
                    raise InvalidSnapshotError("Unknown record kind")
            if (len(nodes), len(relationships)) != (header["nodes"], header["relationships"]):
                raise InvalidSnapshotError("Snapshot record count mismatch")
        except (OSError, EOFError, zlib.error, ValueError, KeyError, TypeError) as e:
            raise InvalidSnapshotError(f"Cannot read snapshot: {type(e).__name__}") from e
        return GraphSnapshot(tuple(nodes), tuple(relationships))


def _encode_properties(properties: dict[str, Any]) -> dict[str, Any]:
    return {name: _encode(value) for name, value in properties.items()}


def _encode(value: Any) -> Any:
    """JSON にない型は種類を残す。扱えない型は黙って変換せず失敗させる。"""
    if value is None or isinstance(value, str | bool | int | float):
        return value
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if isinstance(value, DateTime):
        zone = getattr(value.tzinfo, "key", None) or getattr(value.tzinfo, "zone", None)
        # タイムゾーン名は ISO 8601 に残らないため、UTC 以外の名前付きは扱わない。
        if zone not in (None, "UTC"):
            raise InvalidSnapshotError("Named time zones are not supported")
        return {"$datetime": value.iso_format()}
    if isinstance(value, Date):
        return {"$date": value.iso_format()}
    raise InvalidSnapshotError(f"Unsupported property type: {type(value).__name__}")


def _decode(value: Any) -> Any:
    if isinstance(value, list):
        return [_decode(item) for item in value]
    if isinstance(value, dict):
        if value.keys() == {"$datetime"}:
            return DateTime.from_iso_format(value["$datetime"])
        if value.keys() == {"$date"}:
            return Date.from_iso_format(value["$date"])
        raise InvalidSnapshotError("Unknown value type in snapshot")
    return value
