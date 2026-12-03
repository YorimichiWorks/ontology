from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import InvalidKnowledgeError


class YamlKnowledgeLoader:
    """`sources/` と `notes/` の YAML を1ファイル1件として読み込む。"""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def load(self) -> tuple[list[Source], list[Note]]:
        return (
            self._load_all("sources", _to_source),
            self._load_all("notes", _to_note),
        )

    def _load_all[T](self, name: str, convert: Callable[[dict[str, Any]], T]) -> list[T]:
        directory = self._directory / name
        if not directory.is_dir():
            raise InvalidKnowledgeError(f"Directory not found: {directory}")

        items = []
        for path in sorted(directory.glob("*.yaml")):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    raise InvalidKnowledgeError("content must be a mapping")
                items.append(convert(data))
            except KeyError as e:
                raise InvalidKnowledgeError(f"{path}: missing field {e}") from e
            except (yaml.YAMLError, InvalidKnowledgeError) as e:
                raise InvalidKnowledgeError(f"{path}: {e}") from e
        return items


def _text(value: Any) -> str:
    if not isinstance(value, str):
        raise InvalidKnowledgeError(f"expected text: {value!r}")
    return value


def _optional_text(value: Any) -> str | None:
    return None if value is None else _text(value)


def _list(value: Any) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise InvalidKnowledgeError(f"expected a list: {value!r}")
    return value


def _to_source(data: dict[str, Any]) -> Source:
    return Source(
        id=_text(data["id"]),
        title=_text(data["title"]),
        kind=_text(data["kind"]),
        body=_text(data["body"]),
        url=_optional_text(data.get("url")),
        summary=_optional_text(data.get("summary")),
    )


def _to_reference(data: Any) -> Reference:
    if not isinstance(data, dict):
        raise InvalidKnowledgeError(f"reference must be a mapping: {data!r}")
    return Reference(
        source_id=_text(data["source_id"]),
        location=_optional_text(data.get("location")),
    )


def _to_note(data: dict[str, Any]) -> Note:
    return Note(
        id=_text(data["id"]),
        title=_text(data["title"]),
        kind=_text(data["kind"]),
        body=_text(data["body"]),
        references=tuple(_to_reference(item) for item in _list(data.get("references"))),
        tags=tuple(_text(item) for item in _list(data.get("tags"))),
        related_notes=tuple(_text(item) for item in _list(data.get("related_notes"))),
    )
