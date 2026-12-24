from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from domain.knowledge_graph.entities.note import Reference


class RequestInvalid(Exception):
    """リクエストの形式が正しくない。メッセージは利用者に見せてよい。"""


class _Body(BaseModel):
    # 想定外の項目や型の暗黙の変換を許さず、利用者の入力ミスを早く知らせる。
    model_config = ConfigDict(extra="forbid", strict=True)


class ReferenceBody(_Body):
    source_id: str
    location: str | None = None


class NotePatch(_Body):
    """省略または null の項目は変更しない。

    リレーションは、一覧を指定した種類は置き換え、add_* と remove_* は差分として適用する。
    """

    title: str | None = None
    kind: str | None = None
    body: str | None = None
    references: list[ReferenceBody] | None = None
    tags: list[str] | None = None
    related_notes: list[str] | None = None
    add_references: list[ReferenceBody] | None = None
    remove_references: list[str] | None = None
    add_tags: list[str] | None = None
    remove_tags: list[str] | None = None
    add_related_notes: list[str] | None = None
    remove_related_notes: list[str] | None = None

    def reference_values(self) -> list[Reference] | None:
        if self.references is None:
            return None
        return [Reference(item.source_id, item.location) for item in self.references]

    def add_reference_values(self) -> list[Reference]:
        return [Reference(item.source_id, item.location) for item in self.add_references or []]

    def diff_values(self, name: str) -> list[str]:
        """差分項目 (remove_* と add_tags など) の null を空リストにそろえる。"""
        return getattr(self, name) or []


class SourcePatch(_Body):
    """省略または null の項目は変更しない。url と summary は空文字列で削除する。"""

    title: str | None = None
    kind: str | None = None
    url: str | None = None
    summary: str | None = None


def parse_body[T: BaseModel](model: type[T], data: Any) -> T:
    try:
        return model.model_validate(data)
    except ValidationError as e:
        # 入力値には機密が含まれ得るため、項目名と理由の種類だけを伝える。
        fields = ", ".join(
            sorted({".".join(str(p) for p in err["loc"]) or "body" for err in e.errors()})
        )
        raise RequestInvalid(f"リクエストの内容が正しくありません: {fields}") from None
