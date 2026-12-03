from dataclasses import dataclass

from domain.knowledge_graph.entities.knowledge_properties import (
    TITLE_AND_KIND_LIMITS,
    build_text_changes,
    check_required_text,
    check_text_properties,
)
from domain.knowledge_graph.limits import (
    MAX_ID_LENGTH,
    MAX_SOURCE_BODY_LENGTH,
    MAX_SUMMARY_LENGTH,
    MAX_URL_LENGTH,
)
from domain.knowledge_graph.utils.check_limit import check_limit

_TEXT_LIMITS = {**TITLE_AND_KIND_LIMITS, "body": MAX_SOURCE_BODY_LENGTH}


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    kind: str
    body: str
    url: str | None = None
    summary: str | None = None

    def __post_init__(self) -> None:
        check_required_text("Source id", self.id, MAX_ID_LENGTH)
        check_text_properties(
            "Source", {"title": self.title, "kind": self.kind, "body": self.body}, _TEXT_LIMITS
        )
        _check_url(self.url)
        _check_summary(self.summary)

    @staticmethod
    def build_update_changes(
        title: str | None = None,
        kind: str | None = None,
        body: str | None = None,
        url: str | None = None,
        summary: str | None = None,
    ) -> dict[str, str | None]:
        """指定された更新項目を検証し、保存する値を返す。"""
        changes = build_text_changes("Source", _TEXT_LIMITS, title, kind, body)
        if url is not None:
            _check_url(url)
            changes["url"] = url.strip() or None
        if summary is not None:
            _check_summary(summary)
            changes["summary"] = summary.strip() or None
        return changes


def _check_url(url: str | None) -> None:
    check_limit("Source url", url or "", MAX_URL_LENGTH)


def _check_summary(summary: str | None) -> None:
    check_limit("Source summary", summary or "", MAX_SUMMARY_LENGTH)
