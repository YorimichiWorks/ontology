"""Run from src with the locked requirements exported into that directory."""

import os
from pathlib import Path

import agentplatform

NAME = "ontology-knowledge"


def runtime_config() -> dict:
    env = os.environ
    return {
        "display_name": NAME,
        "source_packages": [
            "requirements.txt",
            "runtime.py",
            "agents/knowledge/__init__.py",
            "agents/knowledge/agent.py",
            "core/config.py",
            "infrastructure/adk_assistant.py",
            "infrastructure/id_token_provider.py",
            "infrastructure/prompt_store.py",
        ],
        "entrypoint_module": "runtime",
        "entrypoint_object": "app",
        "requirements_file": "requirements.txt",
        "python_version": "3.12",
        "agent_framework": "google-adk",
        "service_account": env["RUNTIME_SA"],
        "env_vars": {
            "RUNTIME_PROJECT": env["PROJECT_ID"],
            "RUNTIME_LOCATION": env["REGION"],
            "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
            "GEMINI_CONFIG": {"secret": "agent-gemini-config", "version": "latest"},
            "MCP_URL": {"secret": "agent-mcp-url", "version": "latest"},
            "AGENT_PROMPT_ID": {"secret": "agent-prompt-id", "version": "latest"},
        },
        "class_methods": [
            {
                "name": "async_query",
                "api_mode": "async",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                        "text": {"type": "string"},
                    },
                    "required": ["user_id", "text"],
                },
            }
        ],
    }


def main() -> None:
    config = runtime_config()
    engines = agentplatform.Client(
        project=os.environ["PROJECT_ID"], location=os.environ["REGION"]
    ).agent_engines
    matches = [
        engine.api_resource.name
        for engine in engines.list()
        if engine.api_resource.display_name == NAME
    ]
    if len(matches) > 1:
        raise RuntimeError(f"Multiple runtimes named {NAME}")
    if matches:
        engine = engines.update(name=matches[0], config=config)
    else:
        engine = engines.create(config=config)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        print(f"name={engine.api_resource.name}", file=output)


if __name__ == "__main__":
    main()
