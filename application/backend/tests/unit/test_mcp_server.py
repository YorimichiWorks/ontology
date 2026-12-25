import asyncio
from dataclasses import fields
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from fastmcp import Client

from core.container import Container
from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.note import NoteUpdate, Reference
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.entities.tag_count import TagCount
from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSearchError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from presentation.mcp import server as mcp_server
from presentation.mcp.server import create_mcp_server


def _container(**use_cases: MagicMock) -> Container:
    names = (
        "search_related_nodes",
        "create_source",
        "create_note",
        "update_note",
        "update_source",
        "delete_note",
        "delete_source",
        "delete_tag",
        "list_tags",
        "list_notes",
        "list_sources",
        "get_note",
        "get_source",
    )
    return Container(**{name: use_cases.get(name, MagicMock()) for name in names})


def _call(
    use_case: MagicMock,
    arguments: dict,
    tool: str = "search_graph",
    name: str = "search_related_nodes",
):
    server = create_mcp_server(_container(**{name: use_case}))

    async def call():
        async with Client(server) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_lists_tool_descriptions_from_yaml():
    server = create_mcp_server(_container())
    path = Path(mcp_server.__file__).with_name("tool_descriptions.yaml")
    descriptions = yaml.safe_load(path.read_text(encoding="utf-8"))

    async def list_tools():
        async with Client(server) as client:
            return await client.list_tools()

    tools = asyncio.run(list_tools())

    assert {tool.name: tool.description for tool in tools} == descriptions
    assert all(tool.description and tool.description.strip() for tool in tools)


def test_marks_only_reading_tools_as_read_only():
    server = create_mcp_server(_container())

    tools = asyncio.run(server.list_tools())

    hints = {tool.name: tool.annotations.read_only_hint for tool in tools}
    assert hints == {
        "search_graph": True,
        "list_tags": True,
        "list_notes": True,
        "list_sources": True,
        "add_source": False,
        "add_note": False,
        "update_note": False,
        "update_source": False,
        "delete_note": False,
        "delete_source": False,
        "delete_tag": False,
    }


def test_converts_subgraph_to_response():
    use_case = MagicMock()
    use_case.execute.return_value = Subgraph(
        start_keys=("1",),
        nodes=(Node(key="1", labels=("Tag",), properties={"name": "睡眠"}),),
        relationships=(),
        truncated=False,
    )

    result = _call(use_case, {"name": "睡眠"})

    use_case.execute.assert_called_once_with("睡眠")
    assert result.structured_content == {
        "start_node_ids": ["1"],
        "nodes": [{"id": "1", "labels": ["Tag"], "properties": {"name": "睡眠"}}],
        "relationships": [],
        "truncated": False,
    }


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (InvalidSearchError("name must not be blank"), "name must not be blank"),
        (GraphUnavailableError("secret detail"), "接続できません"),
    ],
)
def test_converts_errors_to_tool_errors(error, message):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    result = _call(use_case, {"name": "x"})

    assert result.is_error
    assert message in result.content[0].text
    assert "secret detail" not in result.content[0].text


def test_passes_source_input_to_use_case():
    use_case = MagicMock()
    use_case.execute.return_value = "source-1"

    result = _call(
        use_case,
        {"title": "本", "kind": "本"},
        tool="add_source",
        name="create_source",
    )

    use_case.execute.assert_called_once_with("本", "本", None, None)
    assert result.structured_content == {"id": "source-1"}


def test_converts_note_input_for_use_case():
    use_case = MagicMock()
    use_case.execute.return_value = "note-1"

    result = _call(
        use_case,
        {
            "title": "題",
            "kind": "主張",
            "body": "本文",
            "references": [{"source_id": "book-001", "location": "第1章"}],
            "tags": ["睡眠"],
        },
        tool="add_note",
        name="create_note",
    )

    use_case.execute.assert_called_once_with(
        "題",
        "主張",
        "本文",
        references=[Reference("book-001", "第1章")],
        tags=["睡眠"],
        related_notes=[],
    )
    assert result.structured_content == {"id": "note-1"}


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (InvalidKnowledgeError("Unknown source: x"), "Unknown source: x"),
        (DuplicateKnowledgeError("note-001"), "既存の ID: note-001"),
        (GraphUnavailableError("secret detail"), "接続できません"),
    ],
)
def test_converts_creation_errors_to_tool_errors(error, message):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    result = _call(
        use_case,
        {"title": "題", "kind": "主張", "body": "本文"},
        tool="add_note",
        name="create_note",
    )

    assert result.is_error
    assert message in result.content[0].text
    assert "secret detail" not in result.content[0].text


@pytest.mark.parametrize(
    ("tool", "name", "arguments"),
    [
        ("search_graph", "search_related_nodes", {"name": "a" * 201}),
        (
            "add_source",
            "create_source",
            {"title": "t", "kind": "k", "summary": "a" * 1_001},
        ),
        (
            "add_note",
            "create_note",
            {"title": "t", "kind": "k", "body": "b", "tags": ["a"] * 21},
        ),
        (
            "add_note",
            "create_note",
            {"title": "t", "kind": "k", "body": "b", "references": [{"source_id": "a" * 101}]},
        ),
    ],
)
def test_rejects_oversized_arguments_before_use_case(tool, name, arguments):
    use_case = MagicMock()

    result = _call(use_case, arguments, tool=tool, name=name)

    assert result.is_error
    use_case.execute.assert_not_called()


def test_hides_details_of_unexpected_errors():
    use_case = MagicMock()
    use_case.execute.side_effect = RuntimeError("secret detail")

    result = _call(use_case, {"name": "睡眠"})

    assert result.is_error
    assert "secret detail" not in result.content[0].text


@pytest.mark.parametrize(
    ("tool", "arguments", "expected_call", "status"),
    [
        ("update_source", {"url": ""}, ("target", None, None, "", None), "updated"),
        (
            "update_source",
            {"summary": "概要"},
            ("target", None, None, None, "概要"),
            "updated",
        ),
        ("delete_note", {}, ("target",), "deleted"),
        ("delete_source", {}, ("target", False), "deleted"),
        ("delete_source", {"force": True}, ("target", True), "deleted"),
    ],
)
def test_edit_tools_return_result(tool, arguments, expected_call, status):
    use_case = MagicMock()

    result = _call(use_case, {"id": "target", **arguments}, tool, tool)

    use_case.execute.assert_called_once_with(*expected_call)
    assert not result.is_error
    assert result.structured_content == {"id": "target", "status": status}


@pytest.mark.parametrize(
    ("arguments", "expected_call"),
    [
        ({"name": " 睡眠 "}, (" 睡眠 ", False)),
        ({"name": "睡眠", "force": True}, ("睡眠", True)),
    ],
)
def test_delete_tag_returns_result(arguments, expected_call):
    use_case = MagicMock()

    result = _call(use_case, arguments, "delete_tag", "delete_tag")

    use_case.execute.assert_called_once_with(*expected_call)
    assert result.structured_content == {"name": "睡眠", "status": "deleted"}


@pytest.mark.parametrize(
    "error",
    [
        KnowledgeNotFoundError("Tag が見つかりません"),
        TagReferencedError("force=true を指定してください"),
    ],
)
def test_delete_tag_returns_domain_errors(error):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    result = _call(use_case, {"name": "睡眠"}, "delete_tag", "delete_tag")

    assert result.is_error
    assert str(error) in result.content[0].text


def test_update_note_passes_optional_links():
    use_case = MagicMock()

    result = _call(
        use_case,
        {
            "id": "target",
            "references": [{"source_id": "source-1", "location": "第1章"}],
            "tags": [],
            "related_notes": ["note-2"],
        },
        "update_note",
        "update_note",
    )

    assert not result.is_error
    use_case.execute.assert_called_once_with(
        "target",
        NoteUpdate(references=[Reference("source-1", "第1章")], tags=[], related_notes=["note-2"]),
    )


def test_update_note_passes_every_field():
    use_case = MagicMock()

    result = _call(
        use_case,
        {
            "id": "target",
            **{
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
        },
        "update_note",
        "update_note",
    )

    assert not result.is_error
    update = use_case.execute.call_args.args[1]
    # NoteUpdate に項目を足して、変換を書き忘れると失敗する。
    assert [f.name for f in fields(update) if getattr(update, f.name) is None] == []


def test_update_note_passes_link_diff():
    use_case = MagicMock()

    result = _call(
        use_case,
        {
            "id": "target",
            "add_references": [{"source_id": "source-1", "location": "第1章"}],
            "remove_references": ["source-2"],
            "add_tags": ["睡眠"],
            "remove_tags": ["旧"],
            "add_related_notes": ["note-2"],
            "remove_related_notes": ["note-3"],
        },
        "update_note",
        "update_note",
    )

    assert not result.is_error
    use_case.execute.assert_called_once_with(
        "target",
        NoteUpdate(
            add_references=[Reference("source-1", "第1章")],
            remove_references=["source-2"],
            add_tags=["睡眠"],
            remove_tags=["旧"],
            add_related_notes=["note-2"],
            remove_related_notes=["note-3"],
        ),
    )


def test_update_note_rejects_too_many_added_tags():
    use_case = MagicMock()

    result = _call(
        use_case,
        {"id": "target", "add_tags": [str(i) for i in range(21)]},
        "update_note",
        "update_note",
    )

    assert result.is_error
    use_case.execute.assert_not_called()


def test_update_note_leaves_omitted_links_unchanged():
    use_case = MagicMock()

    _call(use_case, {"id": "target", "title": "新しい名前"}, "update_note", "update_note")

    use_case.execute.assert_called_once_with(
        "target",
        NoteUpdate(title="新しい名前"),
    )


@pytest.mark.parametrize(
    ("tool", "error"),
    [
        ("update_note", KnowledgeNotFoundError("Note が見つかりません")),
        ("delete_source", SourceReferencedError("force=true を指定してください")),
    ],
)
def test_edit_tools_return_domain_errors(tool, error):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    result = _call(use_case, {"id": "target"}, tool, tool)

    assert result.is_error
    assert str(error) in result.content[0].text


@pytest.mark.parametrize(
    ("tool", "arguments", "expected_call"),
    [
        ("list_notes", {}, (None, None, 20, 0)),
        (
            "list_notes",
            {"tag": "睡眠", "kind": "主張", "limit": 100, "offset": 5},
            ("睡眠", "主張", 100, 5),
        ),
        ("list_sources", {}, (None, 20, 0)),
        ("list_sources", {"kind": "本", "limit": 1, "offset": 2}, ("本", 1, 2)),
    ],
)
def test_list_tools_pass_arguments_and_convert_result(tool, arguments, expected_call):
    use_case = MagicMock()
    use_case.execute.return_value = [KnowledgeSummary("id-1", "題", "本", None)]

    result = _call(use_case, arguments, tool, tool)

    use_case.execute.assert_called_once_with(*expected_call)
    key = tool.removeprefix("list_")
    assert result.structured_content == {
        key: [{"id": "id-1", "title": "題", "kind": "本", "updated_at": None}]
    }


def test_list_tags_converts_result():
    use_case = MagicMock()
    use_case.execute.return_value = [TagCount("睡眠", 2)]

    result = _call(use_case, {}, "list_tags", "list_tags")

    assert result.structured_content == {"tags": [{"name": "睡眠", "note_count": 2}]}


@pytest.mark.parametrize("tool", ["list_notes", "list_sources"])
@pytest.mark.parametrize("arguments", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_list_tools_reject_out_of_range_page(tool, arguments):
    use_case = MagicMock()

    result = _call(use_case, arguments, tool, tool)

    assert result.is_error
    use_case.execute.assert_not_called()


@pytest.mark.parametrize("tool", ["list_tags", "list_notes", "list_sources"])
def test_list_tools_hide_connection_details(tool):
    use_case = MagicMock()
    use_case.execute.side_effect = GraphUnavailableError("secret detail")

    result = _call(use_case, {}, tool, tool)

    assert result.is_error
    assert "接続できません" in result.content[0].text
    assert "secret detail" not in result.content[0].text


@pytest.mark.parametrize(
    "error",
    [
        InvalidSearchError("blank"),
        InvalidKnowledgeError("blank"),
        KnowledgeNotFoundError("ない"),
        SourceReferencedError("参照中"),
        TagReferencedError("使用中"),
    ],
)
def test_returns_every_knowledge_error_message(error):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    result = _call(use_case, {"id": "target"}, "update_note", "update_note")

    assert result.is_error
    assert str(error) in result.content[0].text
