import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import yaml
from fastapi import FastAPI
from fastmcp import Client

from core.container import Container
from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import (
    GraphUnavailableError,
    InvalidSearchError,
    KnowledgeNotFoundError,
)
from presentation.mcp import server as mcp_server
from presentation.mcp.server import create_mcp_server


def _container(**use_cases: MagicMock) -> Container:
    names = (
        "search_related_nodes",
        "create_source",
        "create_note",
        "create_knowledge_batch",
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
    server = create_mcp_server(FastAPI(), _container(**{name: use_case}))

    async def call():
        async with Client(server) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_lists_tool_descriptions_from_yaml():
    server = create_mcp_server(FastAPI(), _container())
    path = Path(mcp_server.__file__).with_name("tool_descriptions.yaml")
    descriptions = yaml.safe_load(path.read_text(encoding="utf-8"))

    async def list_tools():
        async with Client(server) as client:
            return await client.list_tools()

    tools = asyncio.run(list_tools())

    assert {tool.name: tool.description for tool in tools} == descriptions
    assert all(tool.description and tool.description.strip() for tool in tools)


def test_exposes_only_read_only_tools():
    server = create_mcp_server(FastAPI(), _container())

    tools = asyncio.run(server.list_tools())

    hints = {tool.name: tool.annotations.read_only_hint for tool in tools}
    assert hints == {
        "search_graph": True,
        "list_tags": True,
        "list_notes": True,
        "list_sources": True,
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


def test_rejects_oversized_arguments_before_use_case():
    use_case = MagicMock()

    result = _call(use_case, {"name": "a" * 201})

    assert result.is_error
    use_case.execute.assert_not_called()


def test_hides_details_of_unexpected_errors():
    use_case = MagicMock()
    use_case.execute.side_effect = RuntimeError("secret detail")

    result = _call(use_case, {"name": "睡眠"})

    assert result.is_error
    assert "secret detail" not in result.content[0].text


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
    use_case.execute.return_value = [SimpleNamespace(name="睡眠", note_count=2, secret="private")]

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
    [InvalidSearchError("blank"), KnowledgeNotFoundError("ない")],
)
def test_returns_knowledge_error_message(error):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    result = _call(use_case, {"name": "x"})

    assert result.is_error
    assert str(error) in result.content[0].text
