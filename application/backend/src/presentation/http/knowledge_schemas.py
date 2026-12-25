from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError


class RequestInvalid(Exception):
    """リクエストの形式が正しくない。メッセージは利用者に見せてよい。"""


class _Body(BaseModel):
    # 想定外の項目や型の暗黙の変換を許さず、利用者の入力ミスを早く知らせる。
    model_config = ConfigDict(extra="forbid", strict=True)


class ReferenceBody(_Body):
    source_id: str
    location: str | None = None


class NoteCreate(_Body):
    title: str
    kind: str
    body: str
    references: list[ReferenceBody] | None = None
    tags: list[str] | None = None
    related_notes: list[str] | None = None


class SourceCreate(_Body):
    title: str
    kind: str
    url: str | None = None
    summary: str | None = None


class BatchReferenceBody(_Body):
    source_id: str | None = None
    source_key: str | None = None
    location: str | None = None


class BatchSourceBody(SourceCreate):
    key: str | None = None


class BatchNoteBody(_Body):
    key: str | None = None
    title: str
    kind: str
    body: str
    references: list[BatchReferenceBody] | None = None
    tags: list[str] | None = None
    related_notes: list[str] | None = None
    related_note_keys: list[str] | None = None


class BatchCreate(_Body):
    sources: list[BatchSourceBody] | None = None
    notes: list[BatchNoteBody] | None = None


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
