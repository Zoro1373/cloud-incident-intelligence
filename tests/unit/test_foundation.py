"""Phase 0 Foundation Unit Tests.

Verifies:
1. Health liveness endpoint and X-Request-ID propagation.
2. Dependencies readiness endpoint and absence of leaked credentials.
3. SecretStr credential masking behavior.
4. Secret redaction filter in structured logging.
5. Independent Supervisor microservice health and process isolation.
"""

import logging
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.logging import SecretRedactionFilter
from supervisor.app.main import supervisor_app


def test_health_endpoint():
    """Verify GET /api/v1/health returns HTTP 200, X-Request-ID, and healthy status."""
    client = TestClient(app)
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert len(response.headers["X-Request-ID"]) > 0

    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "cloud-incident-intelligence-api"
    assert data["version"] == "0.1.0"
    assert data["environment"] == settings.ENVIRONMENT


def test_dependencies_health_endpoint():
    """Verify GET /api/v1/health/dependencies returns component statuses without secret leakage."""
    client = TestClient(app)
    response = client.get("/api/v1/health/dependencies")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "database" in data
    assert "hindsight_configured" in data
    assert "llm_configured" in data
    assert "supervisor_configured" in data

    # Verify no secret values leak into the response body
    raw_response = response.text
    assert settings.HINDSIGHT_API_KEY.get_secret_value() not in raw_response
    assert settings.LLM_API_KEY.get_secret_value() not in raw_response
    assert settings.SUPERVISOR_SIGNING_KEY.get_secret_value() not in raw_response
    assert settings.JWT_SECRET.get_secret_value() not in raw_response


def test_secret_str_masking():
    """Verify that sensitive config keys mask their values when converted to str or repr."""
    # Check Hindsight API Key
    raw_hindsight = settings.HINDSIGHT_API_KEY.get_secret_value()
    assert raw_hindsight not in str(settings.HINDSIGHT_API_KEY)
    assert raw_hindsight not in repr(settings.HINDSIGHT_API_KEY)
    assert "**********" in str(settings.HINDSIGHT_API_KEY)

    # Check LLM API Key
    raw_llm = settings.LLM_API_KEY.get_secret_value()
    assert raw_llm not in str(settings.LLM_API_KEY)
    assert raw_llm not in repr(settings.LLM_API_KEY)
    assert "**********" in str(settings.LLM_API_KEY)

    # Check Supervisor Signing Key
    raw_supervisor = settings.SUPERVISOR_SIGNING_KEY.get_secret_value()
    assert raw_supervisor not in str(settings.SUPERVISOR_SIGNING_KEY)
    assert raw_supervisor not in repr(settings.SUPERVISOR_SIGNING_KEY)

    # Check JWT Secret
    raw_jwt = settings.JWT_SECRET.get_secret_value()
    assert raw_jwt not in str(settings.JWT_SECRET)
    assert raw_jwt not in repr(settings.JWT_SECRET)


def test_log_secret_redaction():
    """Verify that SecretRedactionFilter masks Bearer tokens and API keys with [REDACTED]."""
    redaction_filter = SecretRedactionFilter()

    # Test Hindsight live key pattern
    msg_with_hindsight = "Connecting to Hindsight Cloud using key hs_live_1234567890abcdef on bank"
    redacted_hindsight = redaction_filter.redact_text(msg_with_hindsight)
    assert "hs_live_1234567890abcdef" not in redacted_hindsight
    assert "[REDACTED]" in redacted_hindsight

    # Test Bearer token pattern
    msg_with_bearer = "Outgoing request with Authorization: Bearer secret_jwt_token_123 to upstream"
    redacted_bearer = redaction_filter.redact_text(msg_with_bearer)
    assert "secret_jwt_token_123" not in redacted_bearer
    assert "[REDACTED]" in redacted_bearer

    # Test Gemini AIza key pattern
    msg_with_gemini = "Calling Gemini API with key AIzaSyD3x4mpleK3yF0rT3st1ng0nly35chars!"
    redacted_gemini = redaction_filter.redact_text(msg_with_gemini)
    assert "AIzaSyD3x4mpleK3yF0rT3st1ng0nly35chars" not in redacted_gemini
    assert "[REDACTED]" in redacted_gemini

    # Test through standard LogRecord object
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Authenticated user with Bearer secret_jwt_token_123 and hs_live_1234567890abcdef",
        args=(),
        exc_info=None,
    )
    redaction_filter.filter(record)
    assert "secret_jwt_token_123" not in record.msg
    assert "hs_live_1234567890abcdef" not in record.msg
    assert "[REDACTED]" in record.msg


def test_supervisor_health_endpoint():
    """Verify the independent Supervisor application's /health endpoint returns isolated=True."""
    supervisor_client = TestClient(supervisor_app)
    response = supervisor_client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "security-recovery-supervisor"
    assert data["version"] == "0.1.0"
    assert data["isolated"] is True

