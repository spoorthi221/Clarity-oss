"""
Pytest fixtures. Uses a minimal app that only includes auth routes.
Keep routes.chat, routes.community, and services.moderation mocked for the entire
test session so that patch("routes.auth.otp_service") does not trigger loading the agent.
"""
import sys
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Session-scoped: mock these before any test runs so later patch("routes.auth.xxx") doesn't re-import and load agent
_mock_chat = MagicMock()
_mock_chat.router = MagicMock()
_mock_community = MagicMock()
_mock_community.router = MagicMock()
_mock_moderation = MagicMock()
_session_modules = {
    "routes.chat": _mock_chat,
    "routes.community": _mock_community,
    "services.moderation": _mock_moderation,
}


@pytest.fixture(scope="session")
def mock_firebase():
    mock_db = MagicMock()
    with patch("firebase_admin_setup.initialize_firebase", return_value=mock_db), patch(
        "firebase_admin_setup.get_firestore_db", return_value=mock_db
    ):
        yield mock_db


@pytest.fixture(scope="session")
def app(mock_firebase):
    """Minimal FastAPI app with only auth router. Session-scoped so routes stay loaded with mocks."""
    with patch.dict(sys.modules, _session_modules):
        with patch("firebase_admin_setup.initialize_firebase", return_value=mock_firebase), patch(
            "firebase_admin_setup.get_firestore_db", return_value=mock_firebase
        ):
            from routes.auth import router as auth_router
            _app = FastAPI()
            _app.include_router(auth_router)
            return _app


@pytest.fixture
def client(app):
    """TestClient for the app."""
    return TestClient(app)


def pytest_configure(config):
    """Install module mocks before any test so imports of routes.auth don't load chat/agent."""
    for name, mod in _session_modules.items():
        if name not in sys.modules:
            sys.modules[name] = mod
