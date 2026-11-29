from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Relationship:
    start_key: str
    type: str
    end_key: str
    properties: Mapping[str, Any]
