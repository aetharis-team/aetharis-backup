"""Tests for backend.shared.llm.client -- async LLM client wrapper."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from openai import APIConnectionError, APITimeoutError

from backend.shared.llm.client import (
    LLMClient,
    _detect_repetition,
    create_llm_client,
    extract_code_block,
    extract_json,
    extract_response_content,
)

# -- Factory -------------------------------------------------------------------


class TestCreateLLMClient:
    """Test create_llm_client factory."""

    def test_local_llm_creates_client_with_base_url(self):
        settings = MagicMock()
        settings.use_local_llm = True
        settings.llm_local_url = "http://localhost:1234/v1"
        settings.llm_local_api_key = "sk-no-key-required"
        settings.llm_local_model = "test-model"
        settings.llm_timeout = 60
        settings.openai_api_key = None

        client = create_llm_client(settings)
        assert client.is_available
        assert client._model == "test-model"

    def test_openai_creates_client_with_api_key(self):
        settings = MagicMock()
        settings.use_local_llm = False
        settings.openai_api_key = "sk-test-key"
        settings.llm_local_model = "gpt-4o"
        settings.llm_timeout = 60

        client = create_llm_client(settings)
        assert client.is_available

    def test_no_config_creates_client_with_none(self):
        settings = MagicMock()
        settings.use_local_llm = False
        settings.openai_api_key = None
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


# -- chat_completion -----------------------------------------------------------


class TestChatCompletion:
    """Test async chat completion."""

    async def test_success_returns_content(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "response text"
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result == "response text"

    async def test_no_client_returns_none(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None

    async def test_empty_choices_returns_none(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = []
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None

    async def test_no_message_returns_none(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message = None
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None

    async def test_none_content_returns_none(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = None
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None

    async def test_greedy_decoding_sets_top_p_1(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "SELECT ..."
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        await llm.chat_completion(
            [{"role": "user", "content": "test"}], temperature=0,
        )
        call_kwargs = mock_client.chat.completions.create.call_args[1]
        assert call_kwargs["top_p"] == 1.0
        assert call_kwargs["temperature"] == 0

    async def test_nonzero_temp_no_top_p(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "result"
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        await llm.chat_completion(
            [{"role": "user", "content": "test"}], temperature=0.3,
        )
        call_kwargs = mock_client.chat.completions.create.call_args[1]
        assert call_kwargs["top_p"] is None

    @patch("backend.shared.llm.client.asyncio.sleep", new_callable=AsyncMock)
    async def test_retries_on_transient_errors(self, mock_sleep):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "ok"

        # Fail twice with transient errors, succeed on third
        mock_client.chat.completions.create.side_effect = [
            APIConnectionError(request=MagicMock()),
            APITimeoutError(request=MagicMock()),
            mock_response,
        ]

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result == "ok"
        assert mock_sleep.call_count == 2

    async def test_no_retry_on_permanent_error(self):
        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("fatal")

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None
        assert mock_client.chat.completions.create.call_count == 1

    @patch("backend.shared.llm.client.asyncio.sleep", new_callable=AsyncMock)
    async def test_returns_none_after_max_retries(self, mock_sleep):
        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = APIConnectionError(
            request=MagicMock(),
        )

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])
        assert result is None
        assert mock_client.chat.completions.create.call_count == 3


# -- simple_prompt -------------------------------------------------------------


class TestSimplePrompt:
    async def test_with_system_prompt(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "response"
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.simple_prompt("hello", system_prompt="You are helpful")
        assert result == "response"

        call_args = mock_client.chat.completions.create.call_args[1]
        messages = call_args["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"

    async def test_without_system_prompt(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "response"
        mock_client.chat.completions.create.return_value = mock_response

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.simple_prompt("hello")
        assert result == "response"

        call_args = mock_client.chat.completions.create.call_args[1]
        messages = call_args["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "user"


# -- check_health --------------------------------------------------------------


class TestCheckHealth:
    async def test_healthy(self):
        mock_client = AsyncMock()
        mock_client.models.list.return_value = MagicMock(
            data=[MagicMock(id="test-model")],
        )
        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.check_health()
        assert result["connected"] is True
        assert "test-model" in result["models"]

    async def test_connection_error(self):
        mock_client = AsyncMock()
        mock_client.models.list.side_effect = Exception("Connection refused")
        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.check_health()
        assert result["connected"] is False
        assert "Connection refused" in result["error"]

    async def test_no_client(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        result = await llm.check_health()
        assert result["connected"] is False


# -- get_status ----------------------------------------------------------------


class TestGetStatus:
    def test_local_provider(self):
        llm = LLMClient(client=MagicMock(), model="local-model", timeout=60)
        llm._provider = "local"
        status = llm.get_status()
        assert status["provider"] == "local"
        assert status["model"] == "local-model"
        assert status["available"] is True

    def test_openai_provider(self):
        llm = LLMClient(client=MagicMock(), model="gpt-4o", timeout=60)
        llm._provider = "openai"
        status = llm.get_status()
        assert status["provider"] == "openai"
        assert status["available"] is True

    def test_no_provider(self):
        llm = LLMClient(client=None, model="test", timeout=60)
        status = llm.get_status()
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
            'Let me analyze this.\n\n'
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
