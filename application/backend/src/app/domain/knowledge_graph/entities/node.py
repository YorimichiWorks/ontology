from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True)
class Node:
    key: str
    labels: tuple[str, ...]
    properties: Mapping[str, Any]

    def without_property(self, name: str) -> "Node":
        properties = {key: value for key, value in self.properties.items() if key != name}
        return replace(self, properties=properties)
