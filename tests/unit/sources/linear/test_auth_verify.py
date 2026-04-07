"""
Auth verification test for the Linear connector.

Loads credentials from dev_config.json and makes a minimal GraphQL call
(the `viewer` query, which returns the authenticated user's id/name/email)
to confirm the API key is valid and the Linear GraphQL endpoint is reachable.

Supports both authentication methods defined in connector_spec.yaml:
  - api_key  — Personal API Key (preferred)
  - oauth    — OAuth 2.0 refresh-token flow

Run with:
    .venv/bin/python -m pytest tests/unit/sources/linear/test_auth_verify.py -v
"""

from __future__ import annotations

import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

import pytest

# Ensure the project root is importable when run from any working directory.
_ROOT = pathlib.Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tests.unit.sources.test_utils import load_config

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CONFIG_PATH = pathlib.Path(__file__).parent / "configs" / "dev_config.json"

LINEAR_GRAPHQL_URL = "https://api.linear.app/graphql"
LINEAR_TOKEN_URL = "https://api.linear.app/oauth/token"

# Minimal GraphQL query — returns id/name/email of the authenticated principal.
VIEWER_QUERY = '{ "query": "{ viewer { id name email } }" }'

# Known placeholder fragments — config values containing any of these strings
# are treated as unconfigured and will cause the test to be skipped.
_PLACEHOLDER_FRAGMENTS = ["YOUR_", "REPLACE_", "dummy", "xxx", "***", "<"]

# ---------------------------------------------------------------------------
# Skip guard — skip the whole module when config is absent
# ---------------------------------------------------------------------------

pytestmark = pytest.mark.skipif(
    not CONFIG_PATH.exists(),
    reason="dev_config.json not found — skipping live Linear auth tests",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_placeholder(value: str) -> bool:
    """Return True when *value* looks like an unfilled template placeholder."""
    if not value or not isinstance(value, str):
        return True
    return any(fragment in value for fragment in _PLACEHOLDER_FRAGMENTS)


def _load_config() -> dict:
    """Load and return the parsed dev_config.json."""
    return load_config(CONFIG_PATH)


def _detect_auth_method(config: dict) -> str:
    """
    Determine which auth method is configured.

    Returns "api_key" when an ``api_key`` key is present and non-placeholder.
    Returns "oauth" when ``client_id``, ``client_secret``, and ``refresh_token``
    are all present and non-placeholder.
    Raises ``pytest.skip`` when neither method is fully populated.
    """
    api_key = config.get("api_key", "")
    if api_key and not _is_placeholder(str(api_key)):
        return "api_key"

    oauth_fields = ["client_id", "client_secret", "refresh_token"]
    if all(
        config.get(f) and not _is_placeholder(str(config.get(f, "")))
        for f in oauth_fields
    ):
        return "oauth"

    pytest.skip(
        "dev_config.json does not contain valid credentials for either auth method. "
        "Populate 'api_key' (preferred) or 'client_id'/'client_secret'/'refresh_token' "
        "with real values to run the auth verification test."
    )


def _exchange_refresh_token(client_id: str, client_secret: str, refresh_token: str) -> str:
    """
    Exchange an OAuth 2.0 refresh token for a short-lived access token.

    Returns the access token string.
    Raises ``AssertionError`` when the response does not contain ``access_token``.
    """
    body = urllib.parse.urlencode(
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            "client_secret": client_secret,
        }
    ).encode()

    req = urllib.request.Request(LINEAR_TOKEN_URL, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")

    with urllib.request.urlopen(req, timeout=30) as resp:
        token_data = json.loads(resp.read().decode())

    assert "access_token" in token_data, (
        f"OAuth token exchange failed — response did not include access_token: "
        f"{token_data.get('error', token_data)}"
    )
    return token_data["access_token"]


def _call_viewer(authorization_header_value: str) -> dict:
    """
    POST the ``viewer`` GraphQL query to the Linear API.

    ``authorization_header_value`` is the raw value for the ``Authorization``
    header (no prefix for API keys; ``Bearer <token>`` for OAuth access tokens).

    Returns the parsed JSON response body.
    Raises ``urllib.error.HTTPError`` on non-2xx responses.
    """
    req = urllib.request.Request(
        LINEAR_GRAPHQL_URL,
        data=VIEWER_QUERY.encode(),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", authorization_header_value)

    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestLinearAuthVerification:
    """
    Verifies that the credentials in dev_config.json successfully authenticate
    against the Linear GraphQL API.

    The test is parameterised by auth method: whichever method is populated in
    dev_config.json is exercised.  When both methods are populated, both are
    tested.  When neither is populated the test is skipped.
    """

    @pytest.fixture(autouse=True)
    def _load_and_detect(self):
        """Load config once per test instance and stash auth method."""
        self._config = _load_config()
        self._auth_method = _detect_auth_method(self._config)

    # ------------------------------------------------------------------
    # API-key path
    # ------------------------------------------------------------------

    def test_api_key_viewer_query(self):
        """API key: viewer query returns a non-empty user id."""
        if self._auth_method != "api_key":
            pytest.skip("dev_config.json is configured for OAuth, not api_key.")

        api_key = self._config["api_key"]
        # Linear expects the raw key in Authorization with no 'Bearer' prefix.
        response = _call_viewer(api_key)

        assert "errors" not in response, (
            f"Linear API returned GraphQL errors: {response['errors']}"
        )
        assert "data" in response, f"Response missing 'data' key: {response}"

        viewer = response["data"].get("viewer")
        assert viewer is not None, "viewer field is null — API key may be invalid or revoked."
        assert viewer.get("id"), f"viewer.id is empty: {viewer}"

        # Report who authenticated for easy human confirmation in test output.
        print(
            f"\nAuthenticated as: {viewer.get('name', '(no name)')} "
            f"<{viewer.get('email', '(no email)')}> (id={viewer['id']})"
        )

    # ------------------------------------------------------------------
    # OAuth path
    # ------------------------------------------------------------------

    def test_oauth_token_exchange(self):
        """OAuth: refresh_token can be exchanged for an access_token."""
        if self._auth_method != "oauth":
            pytest.skip("dev_config.json is configured for api_key, not oauth.")

        client_id = self._config["client_id"]
        client_secret = self._config["client_secret"]
        refresh_token = self._config["refresh_token"]

        access_token = _exchange_refresh_token(client_id, client_secret, refresh_token)
        assert access_token, "Received an empty access_token from token endpoint."

    def test_oauth_viewer_query(self):
        """OAuth: exchanged access_token successfully calls the viewer query."""
        if self._auth_method != "oauth":
            pytest.skip("dev_config.json is configured for api_key, not oauth.")

        client_id = self._config["client_id"]
        client_secret = self._config["client_secret"]
        refresh_token = self._config["refresh_token"]

        access_token = _exchange_refresh_token(client_id, client_secret, refresh_token)
        # OAuth tokens use the standard 'Bearer' prefix.
        response = _call_viewer(f"Bearer {access_token}")

        assert "errors" not in response, (
            f"Linear API returned GraphQL errors: {response['errors']}"
        )
        assert "data" in response, f"Response missing 'data' key: {response}"

        viewer = response["data"].get("viewer")
        assert viewer is not None, "viewer field is null — access token may be invalid."
        assert viewer.get("id"), f"viewer.id is empty: {viewer}"

        print(
            f"\nAuthenticated as: {viewer.get('name', '(no name)')} "
            f"<{viewer.get('email', '(no email)')}> (id={viewer['id']})"
        )
