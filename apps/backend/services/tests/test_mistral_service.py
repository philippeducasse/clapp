import json
from unittest.mock import MagicMock, patch

import pytest
from rest_framework.exceptions import Throttled

from services.mistral_service import MistralClient


@pytest.fixture(autouse=True)
def reset_search_agent_cache(monkeypatch):
    monkeypatch.delenv("MISTRAL_SEARCH_AGENT_ID", raising=False)
    MistralClient._search_agent_id = None
    yield
    MistralClient._search_agent_id = None


@pytest.mark.django_db
class TestMistralClientInit:
    """Tests for MistralClient initialization."""

    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_init_creates_client_with_api_key(self, mock_mistral_class):
        """Test that client is created with API key from environment."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        client = MistralClient()

        mock_mistral_class.assert_called_once_with(api_key="test_key")
        assert client.client == mock_client
        assert client.model == "mistral-small"

    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_search_agent_created_lazily_and_cached(self, mock_mistral_class):
        """Search agent is created on first use and shared across instances."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        client = MistralClient()
        mock_client.beta.agents.create.assert_not_called()

        assert client.search_agent_id == "agent123"
        assert MistralClient().search_agent_id == "agent123"

        mock_client.beta.agents.create.assert_called_once()
        call_kwargs = mock_client.beta.agents.create.call_args[1]
        assert call_kwargs["name"] == "Websearch Agent"
        assert call_kwargs["model"] == "mistral-medium-latest"

    @patch.dict(
        "os.environ",
        {
            "MISTRAL_API_KEY": "test_key",
            "MISTRAL_DEFAULT_MODEL": "mistral-small",
            "MISTRAL_SEARCH_AGENT_MODEL": "mistral-medium-3.5",
        },
    )
    @patch("services.mistral_service.Mistral")
    def test_search_agent_model_from_env(self, mock_mistral_class):
        """The search agent model can be overridden via MISTRAL_SEARCH_AGENT_MODEL."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        assert MistralClient().search_agent_id == "agent123"
        call_kwargs = mock_client.beta.agents.create.call_args[1]
        assert call_kwargs["model"] == "mistral-medium-3.5"

    @patch.dict(
        "os.environ",
        {
            "MISTRAL_API_KEY": "test_key",
            "MISTRAL_DEFAULT_MODEL": "mistral-small",
            "MISTRAL_SEARCH_AGENT_ID": "env_agent",
        },
    )
    @patch("services.mistral_service.Mistral")
    def test_search_agent_from_env(self, mock_mistral_class):
        """A configured agent id is reused instead of creating one."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client

        assert MistralClient().search_agent_id == "env_agent"
        mock_client.beta.agents.create.assert_not_called()


@pytest.mark.django_db
class TestMistralClientChat:
    """Tests for MistralClient.chat method."""

    @patch("services.mistral_service.increment_llm_call_counter")
    @patch("services.mistral_service.check_llm_rate_limit")
    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_chat_successful_response(self, mock_mistral_class, mock_rate_limit, mock_increment):
        """Test successful chat call with rate limit check."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Hello, World!"))]
        mock_client.chat.complete.return_value = mock_response

        mock_rate_limit.return_value = (True, 50)
        mock_increment.return_value = 1

        client = MistralClient()
        result = client.chat("What is AI?", "test_tenant")

        assert result == "Hello, World!"
        mock_rate_limit.assert_called_once_with("test_tenant")
        mock_increment.assert_called_once_with("test_tenant")

    @patch("services.mistral_service.check_llm_rate_limit")
    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_chat_rate_limit_exceeded(self, mock_mistral_class, mock_rate_limit):
        """Test that Throttled exception is raised when rate limit is exceeded."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        mock_rate_limit.return_value = (False, 0)

        client = MistralClient()

        with pytest.raises(Throttled):
            client.chat("What is AI?", "test_tenant")

    @patch("services.mistral_service.increment_llm_call_counter")
    @patch("services.mistral_service.check_llm_rate_limit")
    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_chat_handles_api_exception(self, mock_mistral_class, mock_rate_limit, mock_increment):
        """Test that API exceptions are caught and returned as strings."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        mock_rate_limit.return_value = (True, 50)
        mock_client.chat.complete.side_effect = Exception("API Error")

        client = MistralClient()
        result = client.chat("What is AI?", "test_tenant")

        assert "API Error" in result

    @patch("services.mistral_service.increment_llm_call_counter")
    @patch("services.mistral_service.check_llm_rate_limit")
    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_chat_sends_correct_message_format(
        self, mock_mistral_class, mock_rate_limit, mock_increment
    ):
        """Test that chat sends message in correct format."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_client.beta.agents.create.return_value = MagicMock(id="agent123")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Response"))]
        mock_client.chat.complete.return_value = mock_response

        mock_rate_limit.return_value = (True, 50)
        mock_increment.return_value = 1

        client = MistralClient()
        client.chat("Custom prompt", "test_tenant")

        mock_client.chat.complete.assert_called_once()
        call_kwargs = mock_client.chat.complete.call_args[1]
        assert call_kwargs["model"] == "mistral-small"
        assert call_kwargs["messages"][0]["role"] == "user"
        assert call_kwargs["messages"][0]["content"] == "Custom prompt"


@pytest.mark.django_db
class TestMistralClientSearch:
    """Tests for MistralClient.search method."""

    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_search_returns_conversation_response(self, mock_mistral_class):
        """Test that search method returns ConversationResponse."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_agent = MagicMock(id="agent123")
        mock_client.beta.agents.create.return_value = mock_agent

        mock_response = MagicMock()
        mock_client.beta.conversations.start.return_value = mock_response

        client = MistralClient()
        result = client.search("Search query")

        assert result == mock_response

    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_search_calls_agent_with_query(self, mock_mistral_class):
        """Test that search calls the agent with the correct query."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_agent = MagicMock(id="agent_test_123")
        mock_client.beta.agents.create.return_value = mock_agent
        mock_response = MagicMock()
        mock_client.beta.conversations.start.return_value = mock_response

        client = MistralClient()
        client.search("Find circus festivals in France")

        mock_client.beta.conversations.start.assert_called_once_with(
            agent_id="agent_test_123", inputs="Find circus festivals in France"
        )

    @patch.dict(
        "os.environ", {"MISTRAL_API_KEY": "test_key", "MISTRAL_DEFAULT_MODEL": "mistral-small"}
    )
    @patch("services.mistral_service.Mistral")
    def test_search_uses_initialized_agent(self, mock_mistral_class):
        """Test that search uses the cached search agent."""
        mock_client = MagicMock()
        mock_mistral_class.return_value = mock_client
        mock_agent = MagicMock(id="agent_xyz")
        mock_client.beta.agents.create.return_value = mock_agent
        mock_response = MagicMock()
        mock_client.beta.conversations.start.return_value = mock_response

        client = MistralClient()
        assert client.search_agent_id == "agent_xyz"

        client.search("test")
        # Verify that search uses the stored agent
        call_kwargs = mock_client.beta.conversations.start.call_args[1]
        assert call_kwargs["agent_id"] == "agent_xyz"


@pytest.mark.django_db
class TestMistralClientParse:
    """Tests for MistralClient.parse fallback on malformed structured output."""

    ENV = {
        "MISTRAL_API_KEY": "test_key",
        "MISTRAL_DEFAULT_MODEL": "ministral-14b",
        "MISTRAL_FALLBACK_MODEL": "mistral-medium-latest",
    }

    @staticmethod
    def _ok(parsed):
        return MagicMock(choices=[MagicMock(message=MagicMock(parsed=parsed))])

    @patch("services.mistral_service.increment_llm_call_counter")
    @patch("services.mistral_service.check_llm_rate_limit", return_value=(True, 10))
    @patch.dict("os.environ", ENV)
    @patch("services.mistral_service.Mistral")
    def test_parse_success_uses_default_model(self, mock_mistral_class, _rl, mock_increment):
        mock_client = mock_mistral_class.return_value
        mock_client.chat.parse.return_value = self._ok("result")

        assert MistralClient().parse("p", object, tenant_schema="t") == "result"
        mock_client.chat.parse.assert_called_once()
        assert mock_client.chat.parse.call_args[1]["model"] == "ministral-14b"
        mock_increment.assert_called_once_with("t")

    @patch("services.mistral_service.increment_llm_call_counter")
    @patch("services.mistral_service.check_llm_rate_limit", return_value=(True, 10))
    @patch.dict("os.environ", ENV)
    @patch("services.mistral_service.Mistral")
    def test_parse_falls_back_on_invalid_json(self, mock_mistral_class, _rl, mock_increment):
        mock_client = mock_mistral_class.return_value
        mock_client.chat.parse.side_effect = [
            json.JSONDecodeError("Expecting ',' delimiter", '{"a": 1\t\t\t', 7),
            self._ok("fallback result"),
        ]

        assert MistralClient().parse("p", object, tenant_schema="t") == "fallback result"
        models = [c[1]["model"] for c in mock_client.chat.parse.call_args_list]
        assert models == ["ministral-14b", "mistral-medium-latest"]
        mock_increment.assert_called_once_with("t")

    @patch("services.mistral_service.increment_llm_call_counter")
    @patch.dict("os.environ", ENV)
    @patch("services.mistral_service.Mistral")
    def test_parse_raises_when_fallback_also_fails(self, mock_mistral_class, mock_increment):
        mock_client = mock_mistral_class.return_value
        mock_client.chat.parse.side_effect = json.JSONDecodeError("bad", "{", 1)

        with pytest.raises(json.JSONDecodeError):
            MistralClient().parse("p", object)
        assert mock_client.chat.parse.call_count == 2
        mock_increment.assert_not_called()

    @patch.dict("os.environ", {**ENV, "MISTRAL_FALLBACK_MODEL": "ministral-14b"})
    @patch("services.mistral_service.Mistral")
    def test_parse_no_retry_when_fallback_equals_default(self, mock_mistral_class):
        mock_client = mock_mistral_class.return_value
        mock_client.chat.parse.side_effect = json.JSONDecodeError("bad", "{", 1)

        with pytest.raises(json.JSONDecodeError):
            MistralClient().parse("p", object)
        mock_client.chat.parse.assert_called_once()

    @patch.dict("os.environ", ENV)
    @patch("services.mistral_service.Mistral")
    def test_parse_does_not_retry_on_api_error(self, mock_mistral_class):
        mock_client = mock_mistral_class.return_value
        mock_client.chat.parse.side_effect = RuntimeError("network down")

        with pytest.raises(RuntimeError):
            MistralClient().parse("p", object)
        mock_client.chat.parse.assert_called_once()
