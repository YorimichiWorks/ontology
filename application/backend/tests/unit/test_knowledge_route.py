from dataclasses import fields, replace
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import APIRouter
from pydantic import ValidationError
from starlette.testclient import TestClient

from core.config import Settings
from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.linked_knowledge import LinkedKnowledge
from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.note import NoteUpdate, Reference
from domain.knowledge_graph.entities.note_detail import NoteDetail, ReferenceDetail
from domain.knowledge_graph.entities.source_detail import SourceDetail
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.entities.tag_count import TagCount
from domain.knowledge_graph.errors import (
    DuplicateBatchError,
    DuplicateKnowledgeError,
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSearchError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from domain.knowledge_graph.use_cases.create_knowledge_batch import (
    BatchNote,
    BatchReference,
    BatchSource,
    CreatedBatch,
    CreatedKnowledge,
)
from main import build_http_app
from presentation.http.auth import (
    IdTokenAuthenticator,
    IdTokenUnavailable,
    InvalidIdToken,
)
from presentation.http.knowledge import register_knowledge_routes

_ORIGIN = "https://app.example.com"
_NOTE = NoteDetail(
    id="note-1",
    title="睡眠",
    kind="主張",
    body="本文",
    updated_at="2026-01-01T00:00:00+00:00",
    references=(ReferenceDetail("source-1", "本", "第1章"),),
    tags=("睡眠",),
    related_notes=(LinkedKnowledge("note-2", "運動"),),
)
_SOURCE = SourceDetail(
    id="source-1",
    title="本",
    kind="book",
    url=None,
    summary="要約",
    updated_at=None,
    referenced_by=(LinkedKnowledge("note-1", "睡眠"),),
)


class _FakeVerifier:
    def verify(self, token: str) -> dict:
        if token == "invalid":
            raise InvalidIdToken("invalid")
        if token == "unavailable":
            raise IdTokenUnavailable("certs")
        return {"email": f"{token}@example.com", "email_verified": True}


def _container() -> SimpleNamespace:
    return SimpleNamespace(
        list_notes=MagicMock(return_value=[KnowledgeSummary("note-1", "睡眠", "主張", None)]),
        list_sources=MagicMock(return_value=[KnowledgeSummary("source-1", "本", "book", None)]),
        list_tags=MagicMock(return_value=[TagCount("睡眠", 2)]),
        get_note=MagicMock(execute=MagicMock(return_value=_NOTE)),
        get_source=MagicMock(execute=MagicMock(return_value=_SOURCE)),
        create_note=MagicMock(),
        create_source=MagicMock(),
        create_knowledge_batch=MagicMock(),
        update_note=MagicMock(execute=MagicMock(return_value=_NOTE)),
        update_source=MagicMock(execute=MagicMock(return_value=_SOURCE)),
        delete_note=MagicMock(),
        delete_source=MagicMock(),
        delete_tag=MagicMock(),
        search_related_nodes=MagicMock(),
    )


def _call(container, method, path, token="alice", **kwargs):
    router = APIRouter()
    authenticator = IdTokenAuthenticator(_FakeVerifier(), ["alice@example.com"])
    register_knowledge_routes(router, authenticator, container)
    settings = Settings(_env_file=None, frontend_origin=_ORIGIN)
    app = build_http_app(settings, False)
    app.include_router(router)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    headers.update(kwargs.pop("headers", {}))
    with TestClient(app, base_url="http://localhost:8000") as client:
        return client.request(method, path, headers=headers, **kwargs)


def test_lists_notes_with_filters():
    container = _container()
    container.list_notes = SimpleNamespace(
        execute=MagicMock(return_value=[KnowledgeSummary("note-1", "睡眠", "主張", None)])
    )

    response = _call(container, "GET", "/api/v1/notes?tag=睡眠&kind=主張&limit=5&offset=10")

    assert response.status_code == 200
    assert response.json() == {
        "notes": [{"id": "note-1", "title": "睡眠", "kind": "主張", "updated_at": None}]
    }
    container.list_notes.execute.assert_called_once_with("睡眠", "主張", 5, 10)


def test_lists_sources_and_tags():
    container = _container()
    container.list_sources = SimpleNamespace(
        execute=MagicMock(return_value=[KnowledgeSummary("source-1", "本", "book", None)])
    )
    container.list_tags = SimpleNamespace(execute=MagicMock(return_value=[TagCount("睡眠", 2)]))

    assert _call(container, "GET", "/api/v1/sources").json()["sources"][0]["id"] == "source-1"
    assert _call(container, "GET", "/api/v1/tags").json() == {
        "tags": [{"name": "睡眠", "note_count": 2}]
    }


def test_rejects_non_integer_limit():
    response = _call(_container(), "GET", "/api/v1/notes?limit=abc")

    assert response.status_code == 422


def test_returns_note_detail():
    response = _call(_container(), "GET", "/api/v1/notes/note-1")

    assert response.status_code == 200
    body = response.json()
    assert body["body"] == "本文"
    assert body["references"] == [{"source_id": "source-1", "title": "本", "location": "第1章"}]
    assert body["related_notes"] == [{"id": "note-2", "title": "運動"}]


def test_returns_source_detail():
    response = _call(_container(), "GET", "/api/v1/sources/source-1")

    assert response.json()["referenced_by"] == [{"id": "note-1", "title": "睡眠"}]


def test_missing_note_is_404():
    container = _container()
    container.get_note.execute.side_effect = KnowledgeNotFoundError("Note が見つかりません")

    response = _call(container, "GET", "/api/v1/notes/none")

    assert response.status_code == 404
    assert response.json() == {"message": "Note が見つかりません"}


_DIFF_FIELDS = (
    "add_references",
    "remove_references",
    "add_tags",
    "remove_tags",
    "add_related_notes",
    "remove_related_notes",
)


def test_updates_note_and_returns_latest():
    container = _container()
    container.update_note.execute.return_value = replace(_NOTE, title="新", related_notes=())

    response = _call(
        container,
        "PATCH",
        "/api/v1/notes/note-1",
        json={
            "title": "新",
            "references": [{"source_id": "source-1", "location": "p.1"}],
            "tags": ["睡眠"],
            "related_notes": [],
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == "note-1"
    assert response.json()["title"] == "新"
    assert response.json()["related_notes"] == []
    container.get_note.execute.assert_not_called()
    container.update_note.execute.assert_called_once_with(
        "note-1",
        NoteUpdate(
            title="新", references=[Reference("source-1", "p.1")], tags=["睡眠"], related_notes=[]
        ),
    )


def test_note_update_passes_every_field():
    container = _container()

    response = _call(
        container,
        "PATCH",
        "/api/v1/notes/note-1",
        json={
            "title": "新",
            "kind": "主張",
            "body": "本文",
            "references": [{"source_id": "source-1"}],
            "tags": ["a"],
            "related_notes": ["note-2"],
            "add_references": [{"source_id": "source-2"}],
            "remove_references": ["source-3"],
            "add_tags": ["b"],
            "remove_tags": ["c"],
            "add_related_notes": ["note-3"],
            "remove_related_notes": ["note-4"],
        },
    )

    assert response.status_code == 200
    update = container.update_note.execute.call_args.args[1]
    # NoteUpdate に項目を足して、変換を書き忘れると失敗する。
    assert [f.name for f in fields(update) if getattr(update, f.name) is None] == []


def test_note_update_leaves_unspecified_links_untouched():
    container = _container()

    _call(container, "PATCH", "/api/v1/notes/note-1", json={"body": "本文"})

    container.get_note.execute.assert_not_called()
    container.update_note.execute.assert_called_once_with(
        "note-1",
        NoteUpdate(body="本文"),
    )


def test_note_update_passes_link_diff():
    container = _container()

    response = _call(
        container,
        "PATCH",
        "/api/v1/notes/note-1",
        json={
            "add_references": [{"source_id": "source-2", "location": "p.2"}],
            "remove_references": ["source-1"],
            "add_tags": ["睡眠"],
            "remove_tags": ["旧"],
            "add_related_notes": ["note-2"],
            "remove_related_notes": ["note-3"],
        },
    )

    assert response.status_code == 200
    container.get_note.execute.assert_not_called()
    container.update_note.execute.assert_called_once_with(
        "note-1",
        NoteUpdate(
            add_references=[Reference("source-2", "p.2")],
            remove_references=["source-1"],
            add_tags=["睡眠"],
            remove_tags=["旧"],
            add_related_notes=["note-2"],
            remove_related_notes=["note-3"],
        ),
    )


@pytest.mark.parametrize("name", _DIFF_FIELDS)
def test_note_update_treats_null_link_diff_as_unchanged(name):
    container = _container()

    response = _call(container, "PATCH", "/api/v1/notes/note-1", json={"title": "新", name: None})

    assert response.status_code == 200
    container.get_note.execute.assert_not_called()
    container.update_note.execute.assert_called_once_with(
        "note-1",
        NoteUpdate(title="新"),
    )


def test_note_update_rejects_malformed_link_diff():
    response = _call(_container(), "PATCH", "/api/v1/notes/note-1", json={"add_tags": "睡眠"})

    assert response.status_code == 422
    assert "add_tags" in response.json()["message"]


def test_updates_source():
    container = _container()
    container.update_source.execute.return_value = replace(_SOURCE, summary="新")

    response = _call(
        container, "PATCH", "/api/v1/sources/source-1", json={"url": "", "summary": "新"}
    )

    assert response.status_code == 200
    assert response.json()["summary"] == "新"
    assert response.json()["url"] is None
    container.get_source.execute.assert_not_called()
    container.update_source.execute.assert_called_once_with("source-1", None, None, "", "新")


def test_note_and_source_ids_may_contain_slash():
    container = _container()

    assert _call(container, "GET", "/api/v1/notes/a%2Fb").status_code == 200
    container.get_note.execute.assert_called_with("a/b")
    assert _call(container, "GET", "/api/v1/sources/a%2Fb").status_code == 200
    container.get_source.execute.assert_called_with("a/b")

    _call(container, "PATCH", "/api/v1/notes/a%2Fb", json={"body": "本文"})
    assert container.update_note.execute.call_args.args[0] == "a/b"
    _call(container, "PATCH", "/api/v1/sources/a%2Fb", json={"summary": "新"})
    assert container.update_source.execute.call_args.args[0] == "a/b"


@pytest.mark.parametrize(
    "payload",
    [{"unknown": "x"}, {"title": 1}, {"tags": "a"}, {"references": [{"location": "x"}]}, []],
)
def test_rejects_malformed_update(payload):
    container = _container()

    response = _call(container, "PATCH", "/api/v1/notes/note-1", json=payload)

    assert response.status_code == 422
    assert not container.update_note.execute.called


def test_rejects_non_json_update():
    response = _call(_container(), "PATCH", "/api/v1/notes/note-1", content=b"x")

    assert response.status_code == 422


def test_rejected_value_is_not_echoed():
    response = _call(_container(), "PATCH", "/api/v1/notes/note-1", json={"title": 12345})

    assert "12345" not in response.json()["message"]


def test_domain_validation_error_is_422():
    container = _container()
    container.update_note.execute.side_effect = InvalidKnowledgeError("title must not be blank")

    response = _call(container, "PATCH", "/api/v1/notes/note-1", json={"title": " "})

    assert response.status_code == 422
    assert response.json() == {"message": "title must not be blank"}


def test_accepts_note_body_over_default_limit():
    container = _container()
    body = "あ" * 20_000

    response = _call(container, "PATCH", "/api/v1/notes/note-1", json={"body": body})

    assert response.status_code == 200


def test_rejects_oversized_update():
    response = _call(
        _container(), "PATCH", "/api/v1/notes/note-1", json={"body": "a" * (300 * 1024)}
    )

    assert response.status_code == 413


def test_deletes_tag_with_force_and_slash_in_name():
    container = _container()

    response = _call(container, "DELETE", "/api/v1/tags/a%2Fb?force=true")

    assert response.status_code == 200
    assert response.json() == {"name": "a/b", "status": "deleted"}
    container.delete_tag.execute.assert_called_once_with("a/b", True)


def test_delete_tag_defaults_to_not_forced():
    container = _container()

    _call(container, "DELETE", "/api/v1/tags/睡眠")

    container.delete_tag.execute.assert_called_once_with("睡眠", False)


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (TagReferencedError("force が必要"), 409),
        (SourceReferencedError("force が必要"), 409),
        (KnowledgeNotFoundError("ない"), 404),
    ],
)
def test_delete_tag_failures(error, status):
    container = _container()
    container.delete_tag.execute.side_effect = error

    response = _call(container, "DELETE", "/api/v1/tags/睡眠")

    assert response.status_code == status
    assert response.json() == {"message": str(error)}


def test_search_returns_ranked_start_nodes_only():
    container = _container()
    nodes = (
        Node("1", ("Source",), {"id": "source-1", "name": "本", "kind": "book"}),
        Node("2", ("Note",), {"id": "note-1", "name": "睡眠", "kind": "主張", "body": "x"}),
        Node("3", ("Tag",), {"name": "睡眠"}),
        Node("4", ("Note",), {"id": "note-9", "name": "周辺", "kind": "主張"}),
    )
    container.search_related_nodes.execute.return_value = Subgraph(
        start_keys=("2", "3", "1"), nodes=nodes, relationships=(), truncated=True
    )

    response = _call(container, "GET", "/api/v1/search?q=睡眠")

    assert response.json() == {
        "results": [
            {"type": "note", "id": "note-1", "title": "睡眠", "kind": "主張"},
            {"type": "tag", "id": "睡眠", "title": "睡眠", "kind": None},
            {"type": "source", "id": "source-1", "title": "本", "kind": "book"},
        ],
        "truncated": True,
    }
    container.search_related_nodes.execute.assert_called_once_with("睡眠")


def test_blank_search_is_422():
    container = _container()
    container.search_related_nodes.execute.side_effect = InvalidSearchError("blank")

    assert _call(container, "GET", "/api/v1/search").status_code == 422


def test_graph_unavailable_is_503_without_detail():
    container = _container()
    error = GraphUnavailableError("bolt://secret-host")
    error.__cause__ = RuntimeError()
    container.get_note.execute.side_effect = error

    response = _call(container, "GET", "/api/v1/notes/note-1")

    assert response.status_code == 503
    assert "secret-host" not in response.text


@pytest.mark.parametrize(("token", "status"), [(None, 401), ("invalid", 401), ("bob", 403)])
def test_requires_allowed_user(token, status):
    container = _container()

    response = _call(container, "GET", "/api/v1/notes", token=token)

    assert response.status_code == status
    assert not container.list_notes.execute.called


def test_cors_allows_patch_and_delete():
    for method in ("PATCH", "DELETE"):
        response = _call(
            _container(),
            "OPTIONS",
            "/api/v1/notes/note-1",
            token=None,
            headers={"Origin": _ORIGIN, "Access-Control-Request-Method": method},
        )
        assert response.status_code == 200


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (InvalidSearchError("blank"), 422),
        (InvalidKnowledgeError("blank"), 422),
        (KnowledgeNotFoundError("ない"), 404),
        (SourceReferencedError("参照中"), 409),
        (TagReferencedError("使用中"), 409),
        (DuplicateKnowledgeError("note-1"), 409),
    ],
)
def test_maps_every_knowledge_error_to_status(error, status):
    container = _container()
    container.update_note.execute.side_effect = error

    response = _call(container, "PATCH", "/api/v1/notes/note-1", json={"title": "新"})

    assert response.status_code == status
    assert response.json() == {"message": str(error)}


def test_returns_503_when_token_cannot_be_verified():
    response = _call(_container(), "GET", "/api/v1/notes", token="unavailable")

    assert response.status_code == 503


def test_creates_note():
    container = _container()
    container.create_note.execute.return_value = "note-new"

    response = _call(
        container,
        "POST",
        "/api/v1/notes",
        json={
            "title": "題",
            "kind": "主張",
            "body": "本文",
            "references": [{"source_id": "source-1", "location": "第1章"}],
            "tags": ["睡眠"],
            "related_notes": ["note-2"],
        },
    )

    assert response.status_code == 201
    assert response.json() == {"id": "note-new"}
    container.create_note.execute.assert_called_once_with(
        "題",
        "主張",
        "本文",
        references=[Reference("source-1", "第1章")],
        tags=["睡眠"],
        related_notes=["note-2"],
    )


def test_creates_note_without_links():
    container = _container()
    container.create_note.execute.return_value = "note-new"

    _call(container, "POST", "/api/v1/notes", json={"title": "題", "kind": "k", "body": "b"})

    container.create_note.execute.assert_called_once_with(
        "題", "k", "b", references=[], tags=[], related_notes=[]
    )


def test_creates_source():
    container = _container()
    container.create_source.execute.return_value = "source-new"

    response = _call(container, "POST", "/api/v1/sources", json={"title": "本", "kind": "book"})

    assert response.status_code == 201
    assert response.json() == {"id": "source-new"}
    container.create_source.execute.assert_called_once_with("本", "book", None, None)


@pytest.mark.parametrize("path", ["/api/v1/notes", "/api/v1/sources"])
@pytest.mark.parametrize("payload", [{"title": "t"}, {"title": "t", "kind": "k", "x": 1}, []])
def test_rejects_malformed_creation(path, payload):
    container = _container()

    response = _call(container, "POST", path, json=payload)

    assert response.status_code == 422
    assert not container.create_note.execute.called
    assert not container.create_source.execute.called


@pytest.mark.parametrize(
    ("error", "status"),
    [(DuplicateKnowledgeError("note-1"), 409), (InvalidKnowledgeError("blank"), 422)],
)
def test_creation_failures(error, status):
    container = _container()
    container.create_note.execute.side_effect = error

    response = _call(
        container, "POST", "/api/v1/notes", json={"title": "t", "kind": "k", "body": "b"}
    )

    assert response.status_code == status
    assert response.json() == {"message": str(error)}


@pytest.mark.parametrize(("size", "status"), [(100 * 1024, 201), (300 * 1024, 413)])
def test_creation_body_limit(size, status):
    container = _container()
    container.create_note.execute.return_value = "note-new"

    response = _call(
        container, "POST", "/api/v1/notes", json={"title": "t", "kind": "k", "body": "a" * size}
    )

    assert response.status_code == status


@pytest.mark.parametrize("path", ["/api/v1/notes", "/api/v1/sources"])
def test_creation_requires_authentication(path):
    container = _container()

    response = _call(container, "POST", path, token=None, json={"title": "t", "kind": "k"})

    assert response.status_code == 401
    assert not container.create_note.execute.called
    assert not container.create_source.execute.called


def test_deletes_note_with_slash_in_id():
    container = _container()

    response = _call(container, "DELETE", "/api/v1/notes/a%2Fb")

    assert response.status_code == 200
    assert response.json() == {"id": "a/b", "status": "deleted"}
    container.delete_note.execute.assert_called_once_with("a/b")


@pytest.mark.parametrize(
    ("query", "force"),
    [
        ("", False),
        ("?force=true", True),
        ("?force=1", False),
        ("?force=True", False),
        ("?force=yes", False),
    ],
)
def test_deletes_source(query, force):
    container = _container()

    response = _call(container, "DELETE", f"/api/v1/sources/a%2Fb{query}")

    assert response.status_code == 200
    assert response.json() == {"id": "a/b", "status": "deleted"}
    container.delete_source.execute.assert_called_once_with("a/b", force)


@pytest.mark.parametrize(
    ("path", "name", "error", "status"),
    [
        ("/api/v1/notes/x", "delete_note", KnowledgeNotFoundError("ない"), 404),
        ("/api/v1/sources/x", "delete_source", KnowledgeNotFoundError("ない"), 404),
        ("/api/v1/sources/x", "delete_source", SourceReferencedError("参照中"), 409),
    ],
)
def test_deletion_failures(path, name, error, status):
    container = _container()
    getattr(container, name).execute.side_effect = error

    response = _call(container, "DELETE", path)

    assert response.status_code == status
    assert response.json() == {"message": str(error)}


@pytest.mark.parametrize("path", ["/api/v1/notes/x", "/api/v1/sources/x"])
def test_deletion_requires_authentication(path):
    container = _container()

    response = _call(container, "DELETE", path, token=None)

    assert response.status_code == 401
    assert not container.delete_note.execute.called
    assert not container.delete_source.execute.called


def test_imports_sources_and_notes():
    container = _container()
    container.create_knowledge_batch.execute.return_value = CreatedBatch(
        sources=(CreatedKnowledge("source-1", "本", "s1"),), notes=()
    )
    body = {
        "sources": [{"key": "s1", "title": "本", "kind": "book"}],
        "notes": [
            {
                "title": "題",
                "kind": "主張",
                "body": "本文",
                "references": [{"source_key": "s1"}],
                "related_note_keys": ["n2"],
            }
        ],
    }

    response = _call(container, "POST", "/api/v1/imports", json=body)

    assert response.status_code == 201
    assert response.json() == {
        "sources": [{"id": "source-1", "title": "本", "key": "s1"}],
        "notes": [],
    }
    container.create_knowledge_batch.execute.assert_called_once_with(
        [BatchSource("本", "book", key="s1")],
        [
            BatchNote(
                "題",
                "主張",
                "本文",
                references=[BatchReference(source_key="s1")],
                tags=[],
                related_notes=[],
                related_note_keys=["n2"],
            )
        ],
    )


def test_import_rejects_unknown_field():
    container = _container()

    response = _call(
        container,
        "POST",
        "/api/v1/imports",
        json={"sources": [{"title": "本", "kind": "book", "id": "source-1"}]},
    )

    assert response.status_code == 422
    assert "sources.0.id" in response.json()["message"]
    container.create_knowledge_batch.execute.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status"),
    [(DuplicateBatchError("dup"), 409), (InvalidKnowledgeError("bad"), 422)],
)
def test_import_maps_errors(error, status):
    container = _container()
    container.create_knowledge_batch.execute.side_effect = error

    response = _call(container, "POST", "/api/v1/imports", json={})

    assert response.status_code == status
    assert response.json() == {"message": str(error)}


def test_import_requires_authentication():
    response = _call(_container(), "POST", "/api/v1/imports", token=None, json={})

    assert response.status_code == 401


@pytest.mark.parametrize(("size", "status"), [(900_000, 201), (1_100_000, 413)])
def test_import_body_limit(size, status):
    container = _container()
    container.create_knowledge_batch.execute.return_value = CreatedBatch((), ())
    body = {"notes": [{"title": "題", "kind": "主張", "body": "a" * size}]}

    response = _call(container, "POST", "/api/v1/imports", json=body)

    assert response.status_code == status


def test_whitelists_detail_and_nested_fields():
    container = _container()
    detail = {f.name: getattr(_NOTE, f.name) for f in fields(_NOTE)}
    detail["related_notes"] = (SimpleNamespace(id="note-2", title="運動", secret="private"),)
    container.get_note.execute.return_value = SimpleNamespace(**detail, secret="private")
    response = _call(container, "GET", "/api/v1/notes/note-1")
    assert response.json()["related_notes"] == [{"id": "note-2", "title": "運動"}]
    assert "private" not in response.text
    container.get_note.execute.return_value.title = 123
    with pytest.raises(ValidationError):
        _call(container, "GET", "/api/v1/notes/note-1")


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=101", "limit=1.0", "offset=-1", "offset=1000001"]
)
def test_page_constraints(query):
    container = _container()
    response = _call(container, "GET", f"/api/v1/notes?{query}")
    assert response.status_code == 422
    container.list_notes.execute.assert_not_called()


def test_default_page():
    container = _container()
    container.list_notes.execute.return_value = []
    assert _call(container, "GET", "/api/v1/notes").status_code == 200
    container.list_notes.execute.assert_called_once_with(None, None, 20, 0)


@pytest.mark.parametrize(
    "token,status", [(None, 401), ("bob", 403), ("unavailable", 503), ("alice", 422)]
)
def test_auth_precedes_json(token, status):
    response = _call(
        _container(),
        "POST",
        "/api/v1/notes",
        token=token,
        content=b"{",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == status


def test_validation_hides_unknown_keys_and_values(caplog):
    response = _call(
        _container(),
        "POST",
        "/api/v1/imports",
        json={"sources": [{"private-key": "private-value", "title": ["private-input"]}]},
    )
    assert response.status_code == 422
    assert "private-" not in response.text + caplog.text
    assert "Bearer alice" not in response.text + caplog.text


def test_invalid_target_id_is_not_echoed():
    container = _container()
    container.update_note.execute.side_effect = InvalidKnowledgeError("Unknown source: private-id")
    response = _call(
        container, "PATCH", "/api/v1/notes/n", json={"references": [{"source_id": "private-id"}]}
    )
    assert response.status_code == 422
    assert "private-id" not in response.text
