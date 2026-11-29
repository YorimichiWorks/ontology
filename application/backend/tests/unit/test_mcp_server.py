import asyncio
from unittest.mock import MagicMock

import pytest
from fastmcp import Client

from app.core.container import Container
from app.domain.knowledge_graph.entities.node import Node
from app.domain.knowledge_graph.entities.subgraph import Subgraph
from app.domain.knowledge_graph.errors import GraphUnavailableError, InvalidSearchError
from app.presentation.mcp.server import create_mcp_server


def _call(use_case: MagicMock, arguments: dict):
    server = create_mcp_server(Container(search_related_nodes=use_case))

    async def call():
        async with Client(server) as client:
            return await client.call_tool("search_graph", arguments, raise_on_error=False)

    return asyncio.run(call())


def test_exposes_only_read_only_search_tool():
    server = create_mcp_server(Container(search_related_nodes=MagicMock()))

    tools = asyncio.run(server.list_tools())

    hints = {tool.name: tool.annotations.read_only_hint for tool in tools}
    assert hints == {"search_graph": True}


def test_converts_subgraph_to_response():
    use_case = MagicMock()
    use_case.execute.return_value = Subgraph(
        start_keys=("1",),
        nodes=(Node(key="1", labels=("Tag",), properties={"name": "睡眠"}),),
        relationships=(),
        truncated=False,
    )

    result = _call(use_case, {"name": "睡眠", "hops": 2})

    use_case.execute.assert_called_once_with("睡眠", 2)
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
