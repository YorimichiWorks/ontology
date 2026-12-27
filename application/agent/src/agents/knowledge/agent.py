from functools import cached_property

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.planners import BuiltInPlanner
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.genai import Client, types

from core.config import get_settings, mcp_connection
from infrastructure.prompt_store import PromptStore, prompt_fetcher


class LocatedGemini(Gemini):
    """実行環境と異なるロケーションの Vertex AI を呼ぶ Gemini。"""

    location: str

    @cached_property
    def api_client(self) -> Client:
        return Client(
            vertexai=True,
            location=self.location,
            http_options=types.HttpOptions(headers=self._tracking_headers()),
        )


def create_agent() -> Agent:
    gemini = get_settings().gemini_config
    url, header_provider = mcp_connection()
    planner = None
    if gemini.thinking_level:
        thinking = types.ThinkingConfig(thinking_level=gemini.thinking_level)
        planner = BuiltInPlanner(thinking_config=thinking)
    return Agent(
        name="knowledge",
        model=(
            LocatedGemini(model=gemini.model, location=gemini.location)
            if gemini.location
            else gemini.model
        ),
        instruction=PromptStore(prompt_fetcher()),
        generate_content_config=types.GenerateContentConfig(
            temperature=gemini.temperature
        ),
        planner=planner,
        tools=[
            McpToolset(
                connection_params=StreamableHTTPConnectionParams(url=url),
                header_provider=header_provider,
                tool_filter=["search_graph", "list_tags", "list_notes", "list_sources"],
            )
        ],
    )


root_agent = create_agent()
