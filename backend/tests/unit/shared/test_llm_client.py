"""Tests for backend.shared.llm.client -- async LM Studio client wrapper."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from lmstudio import LMStudioClientError, LMStudioTimeoutError

from backend.shared.llm.client import (
    LLMClient,
    _detect_repetition,
    create_llm_client,
    extract_code_block,
    extract_json,
    extract_response_content,
    get_lms_client,
)

pytestmark = pytest.mark.unit

# -- Dependency ----------------------------------------------------------------


class TestGetLmsClient:
    """Test get_lms_client FastAPI dependency."""

    def test_returns_client_from_app_state(self):
        mock_client = MagicMock()
        request = MagicMock()
        request.app.state.lms_client = mock_client
        assert get_lms_client(request) is mock_client

    def test_returns_none_when_no_state(self):
        request = MagicMock(spec=["app"])
        request.app = MagicMock(spec=["state"])
        request.app.state = MagicMock(spec=[])
        assert get_lms_client(request) is None


# -- Factory -------------------------------------------------------------------


class TestCreateLLMClient:
    """Test create_llm_client factory."""

    def test_local_llm_creates_client(self):
        settings = MagicMock()
        settings.use_local_llm = True
        settings.llm_local_url = "ws://localhost:1234"
        settings.llm_local_model = "test-model"
        settings.llm_timeout = 60

        client = create_llm_client(settings)
        assert client.is_available
        assert client._model == "test-model"
        assert client._provider == "lmstudio"

    def test_local_llm_with_provided_client(self):
        settings = MagicMock()
        settings.use_local_llm = True
        settings.llm_local_model = "test-model"
        settings.llm_timeout = 60

        mock_lms_client = MagicMock()
        client = create_llm_client(settings, lms_client=mock_lms_client)
        assert client.is_available
        assert client._client is mock_lms_client

    def test_no_local_llm_creates_unavailable(self):
        settings = MagicMock()
        settings.use_local_llm = False
        settings.llm_local_model = "test"
        settings.llm_timeout = 60

        client = create_llm_client(settings)
        assert not client.is_available


# -- is_available --------------------------------------------------------------


class TestLLMClientIsAvailable:
    def test_available_when_client_set(self):
        client = LLMClient(client=MagicMock(), model="test", timeout=60)
        assert client.is_available is True

    def test_unavailable_when_client_none(self):
        client = LLMClient(client=None, model="test", timeout=60)
        assert client.is_available is False


# -- _get_model ----------------------------------------------------------------


class TestGetModel:
    async def test_lazy_init_model_handle(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test-model", timeout=60)
        result = await llm._get_model()
        assert result is mock_model
        mock_client.llm.model.assert_called_once_with("test-model")

    async def test_caches_model_handle(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test-model", timeout=60)
        await llm._get_model()
        await llm._get_model()
        mock_client.llm.model.assert_called_once()

    async def test_no_client_returns_none(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        result = await llm._get_model()
        assert result is None


# -- chat_completion -----------------------------------------------------------


class TestChatCompletion:
    """Test async chat completion."""

    async def test_success_returns_content(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "response text"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result == "response text"

    async def test_no_client_returns_none(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None

    async def test_builds_chat_with_system_prompt(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "response"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        await llm.chat_completion(
            [
                {"role": "system", "content": "You are helpful"},
                {"role": "user", "content": "hello"},
            ]
        )
        # Verify respond was called with a Chat object and config
        mock_model.respond.assert_called_once()
        args = mock_model.respond.call_args
        chat_arg = args[0][0]
        assert hasattr(chat_arg, "add_user_message")  # It's a lms.Chat

    async def test_builds_chat_without_system_prompt(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "response"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        await llm.chat_completion([{"role": "user", "content": "hello"}])
        mock_model.respond.assert_called_once()

    async def test_passes_temperature_and_max_tokens(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "response"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        await llm.chat_completion(
            [{"role": "user", "content": "test"}],
            temperature=0.7,
            max_tokens=2000,
        )
        config_arg = mock_model.respond.call_args[1]["config"]
        assert config_arg.temperature == 0.7
        assert config_arg.max_tokens == 2000

    @patch("backend.shared.llm.client.asyncio.sleep", new_callable=AsyncMock)
    async def test_retries_on_transient_errors(self, mock_sleep):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "ok"
        mock_client.llm.model.return_value = mock_model

        # Fail twice with transient errors, succeed on third
        mock_model.respond.side_effect = [
            LMStudioClientError("connection refused"),
            LMStudioTimeoutError("timed out"),
            mock_result,
        ]

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result == "ok"
        assert mock_sleep.call_count == 2

    async def test_no_retry_on_permanent_error(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = RuntimeError("fatal")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None
        assert mock_model.respond.call_count == 1

    @patch("backend.shared.llm.client.asyncio.sleep", new_callable=AsyncMock)
    async def test_returns_none_after_max_retries(self, mock_sleep):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = LMStudioClientError("connection refused")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None
        assert mock_model.respond.call_count == 3

    async def test_regression_F260_timeout_enforced(self):
        """F-260: _timeout must be applied to model.respond() via asyncio.wait_for."""
        import asyncio

        mock_client = AsyncMock()
        mock_model = AsyncMock()

        async def slow_respond(*args, **kwargs):
            await asyncio.sleep(999)

        mock_model.respond.side_effect = slow_respond
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=1)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None


# -- simple_prompt -------------------------------------------------------------


class TestSimplePrompt:
    async def test_with_system_prompt(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "response"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.simple_prompt("hello", system_prompt="You are helpful")
        assert result == "response"

    async def test_without_system_prompt(self):
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "response"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.simple_prompt("hello")
        assert result == "response"


# -- check_health --------------------------------------------------------------


class TestCheckHealth:
    async def test_healthy(self):
        mock_client = AsyncMock()
        mock_handle = AsyncMock()
        mock_info = MagicMock()
        mock_info.identifier = "test-model"
        mock_handle.get_info.return_value = mock_info
        mock_client.list_loaded_models.return_value = [mock_handle]

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.check_health()
        assert result["connected"] is True
        assert "test-model" in result["models"]

    async def test_connection_error(self):
        mock_client = AsyncMock()
        mock_client.list_loaded_models.side_effect = Exception("Connection refused")
        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.check_health()
        assert result["connected"] is False
        assert result["error"] == "LLM service unavailable"

    async def test_no_client(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        result = await llm.check_health()
        assert result["connected"] is False

    async def test_regression_443_silent_swallow_logs_warning(self, caplog):
        """check_health must log warning on failure, not swallow silently."""
        import logging

        mock_client = AsyncMock()
        mock_client.list_loaded_models.side_effect = Exception("Connection refused")
        llm = LLMClient(client=mock_client, model="test", timeout=60)

        with caplog.at_level(logging.WARNING):
            result = await llm.check_health()

        assert result["connected"] is False
        assert any("LLM health check failed" in r.message for r in caplog.records)


# -- get_status ----------------------------------------------------------------


class TestGetStatus:
    async def test_lmstudio_provider_reachable(self):
        mock_client = AsyncMock()
        mock_handle = AsyncMock()
        mock_info = MagicMock()
        mock_info.identifier = "local-model"
        mock_handle.get_info.return_value = mock_info
        mock_client.list_loaded_models.return_value = [mock_handle]

        llm = LLMClient(client=mock_client, model="local-model", timeout=60)
        llm._provider = "lmstudio"
        status = await llm.get_status()
        assert status["provider"] == "lmstudio"
        assert status["model"] == "local-model"
        assert status["available"] is True

    async def test_lmstudio_provider_unreachable(self):
        mock_client = AsyncMock()
        mock_client.list_loaded_models.side_effect = Exception("Connection refused")

        llm = LLMClient(client=mock_client, model="local-model", timeout=60)
        llm._provider = "lmstudio"
        status = await llm.get_status()
        assert status["available"] is False
        assert status["provider"] == "lmstudio"
        assert "error" in status

    async def test_no_provider(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        status = await llm.get_status()
        assert status["available"] is False


# -- extract_response_content --------------------------------------------------


class TestExtractResponseContent:
    def test_strips_think_tags(self):
        content = "thinking...</think>actual response"
        assert extract_response_content(content) == "actual response"

    def test_strips_reasoning_blocks_before_sections(self):
        content = (
            "1. **Analyze the Request:**\n"
            "* Role: Astrophysicist\n\n"
            "Hypothese principale : L'ecart de 4.36 mag suggere une variabilite."
        )
        result = extract_response_content(content)
        assert result.startswith("Hypothese principale")
        assert "Analyze the Request" not in result

    def test_preserves_structured_content(self):
        content = "Hypothese principale : Variabilite.\n\nContexte scientifique : ..."
        assert extract_response_content(content) == content

    def test_none_returns_empty(self):
        assert extract_response_content(None) == ""

    def test_empty_returns_empty(self):
        assert extract_response_content("") == ""

    def test_multiple_think_blocks(self):
        content = "<think>first</think><think>second</think>final answer"
        assert extract_response_content(content) == "final answer"


# -- extract_code_block --------------------------------------------------------


class TestExtractCodeBlock:
    def test_markdown_code_block(self):
        content = "```sql\nSELECT * FROM gaia\n```"
        assert extract_code_block(content) == "SELECT * FROM gaia"

    def test_fallback_select_statement(self):
        content = "Here is the query:\nSELECT TOP 100 source_id FROM gaiadr3.gaia_source"
        result = extract_code_block(content)
        assert result.startswith("SELECT TOP 100")

    def test_no_code_returns_original(self):
        content = "no code here"
        assert extract_code_block(content) == content


# -- extract_json --------------------------------------------------------------


class TestExtractJson:
    def test_valid_json(self):
        content = '{"intent": "search", "ra": 180}'
        result = extract_json(content)
        assert result is not None
        assert result["intent"] == "search"

    def test_json_in_markdown_block(self):
        content = '```json\n{"intent": "search_region", "ra": 180}\n```'
        result = extract_json(content)
        assert result is not None
        assert result["intent"] == "search_region"

    def test_json_in_mixed_content_fallback(self):
        content = (
            "Let me analyze this.\n\n"
            '{"intent": "search_object", "object_name": "M31", "catalogs": ["gaia"]}'
        )
        result = extract_json(content)
        assert result is not None
        assert result["intent"] == "search_object"

    def test_invalid_returns_none(self):
        assert extract_json("not json at all") is None

    def test_strips_think_before_parse(self):
        content = '<think>reasoning</think>{"intent": "search"}'
        result = extract_json(content)
        assert result is not None
        assert result["intent"] == "search"


# -- _detect_repetition --------------------------------------------------------


class TestDetectRepetition:
    def test_truncates_repeated_content(self):
        block = "The satellite data shows nominal values for all parameters. "
        content = block * 5
        result = _detect_repetition(content)
        assert result == block
        assert len(result) < len(content)

    def test_preserves_normal_content(self):
        content = "This is a normal response about stars and galaxies." * 2
        result = _detect_repetition(content)
        assert result == content

    def test_short_content_unchanged(self):
        assert _detect_repetition("short") == "short"
