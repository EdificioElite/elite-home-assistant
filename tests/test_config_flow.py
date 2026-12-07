"""Tests for Edificio Elite config flow."""

from unittest.mock import MagicMock, patch

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD


class MockResponse:
    def __init__(self, status, json_data=None):
        self.status = status
        self._json_data = json_data

    async def json(self):
        return self._json_data

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass


async def test_config_flow_success(mock_hass: MagicMock) -> None:
    """Test config flow with valid credentials."""
    from custom_components.edificio_elite.config_flow import EliteClimateConfigFlow

    mock_resp = MockResponse(200)
    mock_session = MagicMock()
    mock_session.post.return_value = mock_resp

    mock_hass.config_entries.async_entry_for_domain_unique_id.return_value = None

    with patch(
        "custom_components.edificio_elite.config_flow.async_get_clientsession",
        return_value=mock_session,
    ):
        flow = EliteClimateConfigFlow()
        flow.hass = mock_hass
        flow.context = {}

        result = await flow.async_step_user(
            {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "secret"}
        )

    assert result["type"] == "create_entry"
    assert result["title"] == "test@example.com"
    assert result["data"][CONF_EMAIL] == "test@example.com"
    assert result["data"][CONF_PASSWORD] == "secret"

    mock_session.post.assert_called_once()
    _, kwargs = mock_session.post.call_args
    assert kwargs["json"]["source"] == "home-assistant"


async def test_config_flow_invalid_auth(mock_hass: MagicMock) -> None:
    """Test config flow with invalid credentials."""
    from custom_components.edificio_elite.config_flow import EliteClimateConfigFlow

    mock_resp = MockResponse(401)
    mock_session = MagicMock()
    mock_session.post.return_value = mock_resp

    with patch(
        "custom_components.edificio_elite.config_flow.async_get_clientsession",
        return_value=mock_session,
    ):
        flow = EliteClimateConfigFlow()
        flow.hass = mock_hass

        result = await flow.async_step_user(
            {CONF_EMAIL: "bad@example.com", CONF_PASSWORD: "wrong"}
        )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_auth"}


def make_flow(mock_hass, entry):
    """Create a flow wired for a reauth test."""
    from custom_components.edificio_elite.config_flow import EliteClimateConfigFlow

    flow = EliteClimateConfigFlow()
    flow.hass = mock_hass
    flow.context = {"source": "reauth", "entry_id": entry.entry_id}
    mock_hass.config_entries.async_get_known_entry.return_value = entry
    return flow


async def test_reauth_success_updates_password_and_reloads(mock_hass):
    """A valid password replaces the stored one and reloads the entry."""
    entry = MagicMock()
    entry.entry_id = "entry-1"
    entry.data = {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "old"}

    mock_resp = MockResponse(200, {"token": "jwt"})
    mock_session = MagicMock()
    mock_session.post.return_value = mock_resp

    with patch(
        "custom_components.edificio_elite.config_flow.async_get_clientsession",
        return_value=mock_session,
    ):
        flow = make_flow(mock_hass, entry)
        result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "new"})

    assert result["type"] == "abort"
    assert result["reason"] == "reauth_successful"
    kwargs = mock_hass.config_entries.async_update_entry.call_args.kwargs
    assert kwargs["entry"] is entry
    assert kwargs["data"] == {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "new"}
    mock_hass.config_entries.async_schedule_reload.assert_called_once_with("entry-1")
    _, post_kwargs = mock_session.post.call_args
    assert post_kwargs["json"]["email"] == "test@example.com"
    assert post_kwargs["json"]["password"] == "new"


async def test_reauth_invalid_auth_shows_error(mock_hass):
    """A rejected password keeps the form open with invalid_auth."""
    entry = MagicMock()
    entry.entry_id = "entry-1"
    entry.data = {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "old"}

    mock_session = MagicMock()
    mock_session.post.return_value = MockResponse(401)

    with patch(
        "custom_components.edificio_elite.config_flow.async_get_clientsession",
        return_value=mock_session,
    ):
        flow = make_flow(mock_hass, entry)
        result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "wrong"})

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_auth"}
    mock_hass.config_entries.async_update_entry.assert_not_called()


async def test_reauth_network_error_shows_cannot_connect(mock_hass):
    """A transport error keeps the form open with cannot_connect."""
    from aiohttp import ClientError

    entry = MagicMock()
    entry.entry_id = "entry-1"
    entry.data = {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "old"}

    mock_session = MagicMock()
    mock_session.post.side_effect = ClientError("boom")

    with patch(
        "custom_components.edificio_elite.config_flow.async_get_clientsession",
        return_value=mock_session,
    ):
        flow = make_flow(mock_hass, entry)
        result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "new"})

    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_reauth_without_entry_aborts(mock_hass):
    """A deleted entry cannot be reauthenticated."""
    from homeassistant.config_entries import UnknownEntry

    flow = make_flow(mock_hass, MagicMock())
    mock_hass.config_entries.async_get_known_entry.side_effect = UnknownEntry("gone")

    result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "new"})

    assert result["type"] == "abort"
    assert result["reason"] == "reauth_entry_not_found"


async def test_reauth_step_shows_form_first(mock_hass):
    """Starting the reauth flow shows the password form before validating."""
    entry = MagicMock()
    entry.entry_id = "entry-1"
    entry.data = {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "old"}

    flow = make_flow(mock_hass, entry)
    result = await flow.async_step_reauth(entry.data)

    assert result["type"] == "form"
    assert result["step_id"] == "reauth_confirm"
