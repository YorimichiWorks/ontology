from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True)
class Finding:
    """グラフの検査で見つかった指摘1件。"""

    rule: str
    severity: Severity
    targets: tuple[str, ...]  # 資料とノートは id、タグは名前
    message: str
