"""Tests for backend.shared.llm.client -- async LM Studio client wrapper."""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from lmstudio import LMStudioClientError, LMStudioTimeoutError

from backend.shared.llm.client import (
    LMS_RECONNECT_COOLDOWN,
    LLMClient,
    _connect_lms,
    create_llm_client,
    extract_code_block,
    extract_json,
    extract_response_content,
    get_lms_client,
    get_on_client_lost,
)

pytestmark = pytest.mark.unit


# -- Helpers -------------------------------------------------------------------


def _make_app_state(
    *,
    lms_client=None,
    use_local_llm: bool = True,
    llm_local_url: str = "localhost:1234",
    last_attempt: float = 0.0,
) -> MagicMock:
    """Crée un mock d'app state avec les attributs de reconnexion."""
    settings = MagicMock()
    settings.use_local_llm = use_local_llm
    settings.llm_local_url = llm_local_url

    state = MagicMock()
    state.lms_client = lms_client
    state._lms_settings = settings
    state._lms_reconnect_lock = asyncio.Lock()
    state._lms_last_reconnect_attempt = last_attempt

    request = MagicMock()
    request.app.state = state
    return request


# -- Dependency ----------------------------------------------------------------


class TestGetLmsClient:
    """Test get_lms_client FastAPI dependency (async avec reconnexion lazy)."""

    async def test_returns_client_from_app_state(self):
        """Fast path : retourne directement le client existant."""
        mock_client = MagicMock()
        request = _make_app_state(lms_client=mock_client)
        result = await get_lms_client(request)
        assert result is mock_client

    async def test_returns_none_when_no_state(self):
        """Pas de settings -> pas de reconnexion."""
        request = MagicMock(spec=["app"])
        request.app = MagicMock(spec=["state"])
        request.app.state = MagicMock(spec=[])
        result = await get_lms_client(request)
        assert result is None

    async def test_returns_none_when_llm_disabled(self):
        """use_local_llm=False -> pas de reconnexion."""
        request = _make_app_state(use_local_llm=False)
        result = await get_lms_client(request)
        assert result is None

    @patch("backend.shared.llm.client._connect_lms")
    async def test_reconnects_when_client_none(self, mock_connect):
        """Client None + cooldown écoulé -> tentative de reconnexion."""
        new_client = MagicMock()
        mock_connect.return_value = new_client

        request = _make_app_state(lms_client=None, last_attempt=0.0)
        result = await get_lms_client(request)

        assert result is new_client
        assert request.app.state.lms_client is new_client
        mock_connect.assert_awaited_once_with("localhost:1234")

    @patch("backend.shared.llm.client._connect_lms")
    async def test_cooldown_prevents_reconnection(self, mock_connect):
        """Cooldown non écoulé -> pas de tentative."""
        request = _make_app_state(
            lms_client=None,
            last_attempt=time.monotonic(),  # vient juste de tenter
        )
        result = await get_lms_client(request)

        assert result is None
        mock_connect.assert_not_awaited()

    @patch("backend.shared.llm.client._connect_lms")
    async def test_reconnect_after_cooldown_expired(self, mock_connect):
        """Cooldown expiré -> reconnexion tentée."""
        new_client = MagicMock()
        mock_connect.return_value = new_client

        request = _make_app_state(
            lms_client=None,
            last_attempt=time.monotonic() - LMS_RECONNECT_COOLDOWN - 1,
        )
        result = await get_lms_client(request)

        assert result is new_client
        mock_connect.assert_awaited_once()

    @patch("backend.shared.llm.client._connect_lms")
    async def test_reconnect_failure_returns_none(self, mock_connect):
        """Reconnexion échouée -> retourne None, met à jour le timestamp."""
        mock_connect.return_value = None

        request = _make_app_state(lms_client=None, last_attempt=0.0)
        result = await get_lms_client(request)

        assert result is None
        assert request.app.state.lms_client is None
        # Le timestamp a été mis à jour
        assert request.app.state._lms_last_reconnect_attempt > 0

    @patch("backend.shared.llm.client._connect_lms")
    async def test_double_checked_locking(self, mock_connect):
        """Deux tasks concurrentes : seule la première tente la reconnexion.

        Le pré-lock cooldown check peut bloquer la deuxième tâche si le
        timestamp est mis à jour avant qu'elle n'y arrive. Le vrai invariant :
        _connect_lms n'est appelé qu'une seule fois.
        """
        new_client = MagicMock()

        async def slow_connect(api_host):
            await asyncio.sleep(0.05)
            return new_client

        mock_connect.side_effect = slow_connect

        request = _make_app_state(lms_client=None, last_attempt=0.0)

        results = await asyncio.gather(
            get_lms_client(request),
            get_lms_client(request),
        )

        # _connect_lms ne doit avoir été appelé qu'une seule fois
        assert mock_connect.await_count == 1
        # Au moins un des résultats doit être le nouveau client
        assert new_client in results
        # Le client est bien assigné dans app.state
        assert request.app.state.lms_client is new_client

    async def test_no_lock_returns_none(self):
        """Pas de lock initialisé -> pas de reconnexion."""
        request = _make_app_state(lms_client=None, last_attempt=0.0)
        request.app.state._lms_reconnect_lock = None
        result = await get_lms_client(request)
        assert result is None


# -- _connect_lms --------------------------------------------------------------


class TestConnectLms:
    """Test de la fonction de connexion réutilisable."""

    @patch("backend.shared.llm.client.lms.AsyncClient")
    async def test_success(self, mock_cls):
        """Connexion réussie retourne le client."""
        mock_instance = AsyncMock()
        mock_cls.return_value = mock_instance

        result = await _connect_lms("localhost:1234")

        assert result is mock_instance
        mock_cls.assert_called_once_with(api_host="localhost:1234")
        mock_instance.__aenter__.assert_awaited_once()

    @patch("backend.shared.llm.client.lms.AsyncClient")
    async def test_connection_error_returns_none(self, mock_cls):
        """ConnectionError -> retourne None."""
        mock_instance = AsyncMock()
        mock_instance.__aenter__.side_effect = ConnectionError("refused")
        mock_cls.return_value = mock_instance

        result = await _connect_lms("localhost:1234")
        assert result is None

    @patch("backend.shared.llm.client.lms.AsyncClient")
    async def test_os_error_returns_none(self, mock_cls):
        """OSError -> retourne None."""
        mock_instance = AsyncMock()
        mock_instance.__aenter__.side_effect = OSError("no route")
        mock_cls.return_value = mock_instance

        result = await _connect_lms("localhost:1234")
        assert result is None

    @patch("backend.shared.llm.client.lms.AsyncClient")
    async def test_unexpected_error_returns_none(self, mock_cls):
        """Erreur inattendue -> retourne None."""
        mock_instance = AsyncMock()
        mock_instance.__aenter__.side_effect = RuntimeError("unexpected")
        mock_cls.return_value = mock_instance

        result = await _connect_lms("localhost:1234")
        assert result is None


# -- get_on_client_lost --------------------------------------------------------


class TestGetOnClientLost:
    """Test de la dependency d'invalidation."""

    def test_callback_sets_client_to_none(self):
        """Le callback met lms_client à None."""
        request = MagicMock()
        request.app.state.lms_client = MagicMock()

        callback = get_on_client_lost(request)
        callback()

        assert request.app.state.lms_client is None


# -- Factory -------------------------------------------------------------------


class TestCreateLLMClient:
    """Test create_llm_client factory."""

    def test_local_llm_without_client_is_unavailable(self):
        settings = MagicMock()
        settings.use_local_llm = True
        settings.llm_local_url = "ws://localhost:1234"
        settings.llm_local_model = "test-model"
        settings.llm_timeout = 60

        client = create_llm_client(settings)
        assert not client.is_available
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


# -- invalidation (on_client_lost) ---------------------------------------------


class TestClientInvalidation:
    """Test de l'invalidation du client quand LM Studio tombe."""

    @patch("backend.shared.llm.client.asyncio.sleep", new_callable=AsyncMock)
    async def test_invalidate_after_max_retries_transient(self, mock_sleep):
        """Après 3 échecs transients, _invalidate_client est appelé."""
        on_lost = MagicMock()
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = LMStudioClientError("connection refused")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60, on_client_lost=on_lost)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result is None
        on_lost.assert_called_once()

    async def test_invalidate_on_connection_error(self):
        """ConnectionError -> invalidation immédiate (pas de retry)."""
        on_lost = MagicMock()
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = ConnectionError("LM Studio down")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60, on_client_lost=on_lost)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result is None
        on_lost.assert_called_once()
        # ConnectionError -> pas de retry, un seul appel
        assert mock_model.respond.call_count == 1

    async def test_invalidate_on_os_error(self):
        """OSError -> invalidation immédiate."""
        on_lost = MagicMock()
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = OSError("network unreachable")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60, on_client_lost=on_lost)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result is None
        on_lost.assert_called_once()

    async def test_no_invalidation_on_success(self):
        """Succès -> on_client_lost n'est PAS appelé."""
        on_lost = MagicMock()
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_result = MagicMock()
        mock_result.content = "ok"
        mock_model.respond.return_value = mock_result
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60, on_client_lost=on_lost)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result == "ok"
        on_lost.assert_not_called()

    async def test_no_invalidation_on_timeout(self):
        """TimeoutError -> pas d'invalidation (c'est un problème d'inférence, pas de connexion)."""
        on_lost = MagicMock()
        mock_client = AsyncMock()
        mock_model = AsyncMock()

        async def slow(*a, **kw):
            await asyncio.sleep(999)

        mock_model.respond.side_effect = slow
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=1, on_client_lost=on_lost)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result is None
        on_lost.assert_not_called()

    async def test_no_callback_no_crash(self):
        """on_client_lost=None -> pas de crash lors de l'invalidation."""
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = ConnectionError("down")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result is None  # Pas de crash

    @patch("backend.shared.llm.client.asyncio.sleep", new_callable=AsyncMock)
    async def test_invalidation_after_transient_then_connection_loss(self, mock_sleep):
        """Transient puis ConnectionError -> invalidation sur la ConnectionError."""
        on_lost = MagicMock()
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = [
            LMStudioClientError("transient"),
            ConnectionError("LM Studio crashed"),
        ]
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60, on_client_lost=on_lost)
        result = await llm.chat_completion([{"role": "user", "content": "test"}])

        assert result is None
        on_lost.assert_called_once()

    async def test_aclose_called_on_invalidation(self):
        """_invalidate_client tente de fermer le client en best-effort."""
        mock_client = AsyncMock()
        mock_model = AsyncMock()
        mock_model.respond.side_effect = ConnectionError("down")
        mock_client.llm.model.return_value = mock_model

        llm = LLMClient(client=mock_client, model="test", timeout=60)
        await llm.chat_completion([{"role": "user", "content": "test"}])

        mock_client.aclose.assert_awaited_once()


# -- Reconnexion end-to-end (factory + dependency) -----------------------------


class TestReconnectionEndToEnd:
    """Tests d'intégration : scénarios complets boot raté / déconnexion."""

    @patch("backend.shared.llm.client._connect_lms")
    async def test_boot_failed_then_reconnect_on_request(self, mock_connect):
        """Scénario : LM Studio down au boot, up à la première requête."""
        new_client = MagicMock()
        mock_connect.return_value = new_client

        request = _make_app_state(lms_client=None, last_attempt=0.0)

        # Première requête déclenche la reconnexion
        client = await get_lms_client(request)
        assert client is new_client
        assert request.app.state.lms_client is new_client

    @patch("backend.shared.llm.client._connect_lms")
    async def test_disconnection_then_reconnect(self, mock_connect):
        """Scénario : connexion OK, puis déconnexion, puis reconnexion."""
        original_client = MagicMock()
        new_client = MagicMock()
        mock_connect.return_value = new_client

        request = _make_app_state(lms_client=original_client)

        # Phase 1 : client disponible
        client = await get_lms_client(request)
        assert client is original_client
        mock_connect.assert_not_awaited()

        # Phase 2 : simule la déconnexion (on_client_lost appelé)
        invalidator = get_on_client_lost(request)
        invalidator()
        assert request.app.state.lms_client is None

        # Phase 3 : reconnexion au prochain appel
        client = await get_lms_client(request)
        assert client is new_client
        mock_connect.assert_awaited_once()

    @patch("backend.shared.llm.client._connect_lms")
    async def test_still_down_respects_cooldown(self, mock_connect):
        """Scénario : LM Studio reste down, cooldown respecté."""
        mock_connect.return_value = None

        request = _make_app_state(lms_client=None, last_attempt=0.0)

        # Première tentative : échoue
        result1 = await get_lms_client(request)
        assert result1 is None
        assert mock_connect.await_count == 1

        # Deuxième tentative immédiate : cooldown bloque
        result2 = await get_lms_client(request)
        assert result2 is None
        assert mock_connect.await_count == 1  # Pas de nouvel appel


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
