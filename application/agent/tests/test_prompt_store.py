import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from core.config import get_settings
from infrastructure.prompt_store import PromptStore, prompt_fetcher


def context(invocation_id: str) -> SimpleNamespace:
    return SimpleNamespace(invocation_id=invocation_id)


def test_cache_and_fallback() -> None:
    now = 0.0
    fetch = AsyncMock(side_effect=["one", "two", TimeoutError(), "", "three"])
    store = PromptStore(fetch, clock=lambda: now)

    async def run() -> None:
        nonlocal now
        assert await store(context("a")) == "one"
        now = 29
        assert await store(context("b")) == "one"
        now = 30
        # 回答の途中では版を変えない。
        assert await store(context("a")) == "one"
        assert await store(context("c")) == "two"
        now = 60
        assert await store(context("d")) == "two"
        now = 89
        assert await store(context("e")) == "two"
        assert fetch.await_count == 3
        now = 90
        assert await store(context("f")) == "two"
        now = 120
        assert await store(context("g")) == "three"

    asyncio.run(run())


def test_retries_until_first_success() -> None:
    fetch = AsyncMock(side_effect=[RuntimeError("down"), "one"])
    store = PromptStore(fetch, clock=lambda: 0.0)

    async def run() -> None:
        with pytest.raises(RuntimeError):
            await store(context("a"))
        assert await store(context("b")) == "one"

    asyncio.run(run())


def test_timeout_keeps_previous_prompt() -> None:
    now = 0.0

    async def fetch() -> str:
        if now:
            await asyncio.sleep(10)
        return "one"

    store = PromptStore(fetch, clock=lambda: now, timeout=0.01)

    async def run() -> None:
        nonlocal now
        assert await store(context("a")) == "one"
        now = 30
        assert await store(context("b")) == "one"

    asyncio.run(run())


def test_first_fetch_waits_longer() -> None:
    async def fetch() -> str:
        await asyncio.sleep(0.05)
        return "one"

    store = PromptStore(fetch, timeout=0.01, first_timeout=1)

    assert asyncio.run(store(context("a"))) == "one"


def test_concurrent_requests_fetch_once() -> None:
    async def fetch() -> str:
        await asyncio.sleep(0.01)
        return "one"

    mock = AsyncMock(side_effect=fetch)
    store = PromptStore(mock)

    async def run() -> None:
        results = await asyncio.gather(store(context("a")), store(context("b")))
        assert results == ["one", "one"]

    asyncio.run(run())
    mock.assert_awaited_once()


def test_fetch_system_instruction(monkeypatch: pytest.MonkeyPatch) -> None:
    from agentplatform import types
    from google.genai import types as genai_types

    monkeypatch.setenv("AGENT_PROMPT_ID", "456")
    monkeypatch.setenv("RUNTIME_PROJECT", "test")
    monkeypatch.setenv("RUNTIME_LOCATION", "asia-northeast1")
    get_settings.cache_clear()
    instruction = genai_types.Content(parts=[genai_types.Part(text=" 指示 ")])
    prompt = types.Prompt(prompt_data=types.PromptData(system_instruction=instruction))
    with patch("agentplatform.Client") as client:
        get = client.return_value.aio.prompts.get = AsyncMock(return_value=prompt)
        assert asyncio.run(prompt_fetcher()()) == "指示"
    client.assert_called_once_with(project="test", location="asia-northeast1")
    get.assert_awaited_once_with(prompt_id="456")
    get_settings.cache_clear()
