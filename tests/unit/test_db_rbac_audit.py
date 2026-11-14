"""Unit and Integration Tests for Database Models, RBAC Security, and Audit Hash Chain (Phase 2 Part 1).

Tests:
1. ORM Incident and Findings CRUD & Relationships.
2. Action Parameters Canonical Hash stability and collision resistance.
3. JWT Token Creation, Expiration, and Role Decoding.
4. RBAC Authorization Rejections (401 unauthenticated, 403 forbidden roles, 200 authorized).
5. Audit Hash Chain Sequential Append and Integrity Verification.
6. Audit Hash Chain Tamper Detection (Payload Tampering).
7. Audit Hash Chain Deletion Detection (Record Removal).
8. Audit Anchor Checkpoint File Export.
"""

import json
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.security import (
    AuthenticatedUser,
    UserRole,
    create_access_token,
    decode_access_token,
)
from backend.app.db.base import Base
from backend.app.db.models.action import ActionModel
from backend.app.db.models.approval import ApprovalModel
from backend.app.db.models.audit import AuditRecordModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.memory_sync import MemorySyncModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.services.audit.hash_chain import (
    GENESIS_PREV_HASH,
    AuditHashChainService,
)


@pytest.fixture
async def async_engine():
    """Create an isolated, in-memory SQLite engine for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    await init_db(engine)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(async_engine):
    """Provide an AsyncSession bound to the in-memory SQLite engine."""
    session_maker = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_maker() as session:
        yield session


@pytest.mark.asyncio
async def test_orm_incident_and_findings_crud(db_session: AsyncSession):
    """1. Verify ORM CRUD and relational persistence across Incident, Report, and Finding models."""
    incident = IncidentModel(
        id="INC-2026-0042",
        source="ALERT",
        title="Elevated HTTP 503 error rates on checkout service",
        description="Checkout API pod memory saturation and upstream connection timeouts.",
        cloud_provider="aws",
        service="checkout-api",
        environment="production",
        categories=["DATABASE", "NETWORK"],
        severity="SEV2",
        state="INVESTIGATING",
        knowledge_class="UNKNOWN",
        symptoms=["HTTP 503", "db_connection_pool_exhausted"],
        root_cause_status="SUSPECTED",
        root_cause_summary="Postgres pool saturation",
        verification_status="NOT_RUN",
    )
    db_session.add(incident)
    await db_session.flush()

    report = AgentReportModel(
        id="REP-2026-0042-A03",
        incident_id=incident.id,
        agent_id="A03",
        status="COMPLETE",
        hypotheses=[{"statement": "Pool exhausted by slow query", "confidence": 0.85}],
        could_not_verify=[],
        memory_candidates=[],
    )
    db_session.add(report)
    await db_session.flush()

    finding = FindingModel(
        id="FND-0193",
        incident_id=incident.id,
        agent_id="A03",
        kind="CONFIRMED_FACT",
        statement="Postgres connections at 100/100 since 14:02 UTC",
        evidence=[{"tool_call_id": "TC-881", "excerpt": "max_connections reached"}],
        confidence=0.95,
        time_range={"from": "2026-11-14T14:02:00Z", "to": None},
    )
    db_session.add(finding)
    await db_session.commit()

    # Query back and verify
    stmt = select(IncidentModel).where(IncidentModel.id == "INC-2026-0042")
    res = await db_session.execute(stmt)
    saved_incident = res.scalar_one()

    assert saved_incident.id == "INC-2026-0042"
    assert saved_incident.cloud_provider == "aws"
    assert saved_incident.service == "checkout-api"
    assert "DATABASE" in saved_incident.categories
    assert "HTTP 503" in saved_incident.symptoms

    # Verify associated findings
    fnd_res = await db_session.execute(select(FindingModel).where(FindingModel.id == "FND-0193"))
    saved_finding = fnd_res.scalar_one()
    assert saved_finding.agent_id == "A03"
    assert saved_finding.confidence == 0.95
    assert saved_finding.evidence[0]["tool_call_id"] == "TC-881"


def test_action_parameters_canonical_hash():
    """2. Verify Action parameter hashing is strictly canonical, whitespace-free, and collision-resistant."""
    dict_a = {
        "replicas": 3,
        "service": "checkout-api",
        "dry_run": False,
        "labels": {"app": "checkout", "env": "prod"},
    }
    # Identical dictionary with shuffled key order
    dict_b = {
        "labels": {"env": "prod", "app": "checkout"},
        "dry_run": False,
        "replicas": 3,
        "service": "checkout-api",
    }

    hash_a = compute_canonical_parameters_hash(dict_a)
    hash_b = compute_canonical_parameters_hash(dict_b)

    assert hash_a == hash_b
    assert hash_a.startswith("sha256:")
    assert len(hash_a) == 71  # "sha256:" (7) + 64 hex chars

    # Changing a single parameter must change the hash
    dict_modified = dict(dict_a)
    dict_modified["replicas"] = 4
    hash_modified = compute_canonical_parameters_hash(dict_modified)
    assert hash_modified != hash_a


def test_jwt_creation_and_role_decoding():
    """3. Verify JWT creation, claim decoding, expiration rejection, and tamper detection."""
    token = create_access_token(username="alice_eng", role=UserRole.ENGINEER, expires_minutes=30)
    user = decode_access_token(token)

    assert isinstance(user, AuthenticatedUser)
    assert user.username == "alice_eng"
    assert user.role == UserRole.ENGINEER

    # Test expired token
    expired_token = create_access_token(
        username="bob_sec", role=UserRole.SECURITY_APPROVER, expires_minutes=-10
    )
    with pytest.raises(Exception) as exc_info:
        decode_access_token(expired_token)
    assert "expired" in str(exc_info.value.detail).lower()

    # Test tampered token (modifying middle payload string)
    parts = token.split(".")
    tampered_token = f"{parts[0]}.eyJyYW5kb20iOiAidGFtcGVyZWQifQ.{parts[2]}"
    with pytest.raises(Exception) as exc_info:
        decode_access_token(tampered_token)
    assert "invalid" in str(exc_info.value.detail).lower()


@pytest.mark.asyncio
async def test_rbac_rejects_unauthorized_and_forbidden_roles(db_session: AsyncSession):
    """4. Verify RBAC dependency enforcement: 401 unauthenticated, 403 forbidden roles, 200 authorized."""
    # Override database dependency for the test
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    # Append one record so audit table is not empty
    await AuditHashChainService.append_record(
        session=db_session,
        actor="system",
        event_type="SYSTEM_BOOTSTRAP",
        payload={"status": "ready"},
    )
    await db_session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Unauthenticated -> 401
        res_no_auth = await client.get("/api/v1/audit")
        assert res_no_auth.status_code == 401

        # 2. Viewer role -> 403 Forbidden
        viewer_token = create_access_token(username="charlie_viewer", role=UserRole.VIEWER)
        res_viewer = await client.get(
            "/api/v1/audit",
            headers={"Authorization": f"Bearer {viewer_token}"},
        )
        assert res_viewer.status_code == 403

        # 3. Engineer role -> 403 Forbidden (Audit is reserved for Security Approver & Admin)
        eng_token = create_access_token(username="dave_engineer", role=UserRole.ENGINEER)
        res_eng = await client.get(
            "/api/v1/audit",
            headers={"Authorization": f"Bearer {eng_token}"},
        )
        assert res_eng.status_code == 403

        # 4. Security Approver role -> 200 OK
        sec_token = create_access_token(username="sarah_sec", role=UserRole.SECURITY_APPROVER)
        res_sec = await client.get(
            "/api/v1/audit",
            headers={"Authorization": f"Bearer {sec_token}"},
        )
        assert res_sec.status_code == 200
        records = res_sec.json()
        assert len(records) >= 1
        assert records[0]["event_type"] == "SYSTEM_BOOTSTRAP"

        # 5. Admin role -> 200 OK
        admin_token = create_access_token(username="adam_admin", role=UserRole.ADMIN)
        res_admin = await client.get(
            "/api/v1/audit/verify",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert res_admin.status_code == 200
        verify_data = res_admin.json()
        assert verify_data["valid"] is True

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_audit_hash_chain_append_and_verify_valid(db_session: AsyncSession):
    """5. Verify 5 sequential audit records append cleanly with correct prev_hash linkage and valid verification."""
    records = []
    events = [
        ("user:alice", "INCIDENT_REPORTED", {"title": "Slow checkout"}),
        ("agent:A01", "TRIAGE_COMPLETED", {"severity": "SEV2"}),
        ("agent:A03", "FINDING_RECORDED", {"finding_id": "FND-001"}),
        ("supervisor", "ACTION_APPROVED", {"action_id": "ACT-001"}),
        ("system", "RECOVERY_VERIFIED", {"status": "PASSED"}),
    ]

    for actor, event_type, payload in events:
        rec = await AuditHashChainService.append_record(
            session=db_session,
            actor=actor,
            event_type=event_type,
            payload=payload,
            incident_id="INC-2026-0042",
        )
        records.append(rec)

    await db_session.commit()

    # Check genesis prev_hash
    assert records[0].prev_hash == GENESIS_PREV_HASH
    assert records[0].seq == 1

    # Check linkage
    for i in range(1, len(records)):
        assert records[i].prev_hash == records[i - 1].hash
        assert records[i].seq == i + 1

    # Verify overall chain integrity
    result = await AuditHashChainService.verify_chain_integrity(db_session)
    assert result.valid is True
    assert result.total_records == 5
    assert result.broken_at_seq is None
    assert result.error_reason is None


@pytest.mark.asyncio
async def test_audit_hash_chain_detects_payload_tampering(db_session: AsyncSession):
    """6. Verify that tampering with an audit record payload or actor breaks chain verification."""
    # Append 3 records
    for i in range(1, 4):
        await AuditHashChainService.append_record(
            session=db_session,
            actor=f"agent:A0{i}",
            event_type=f"EVENT_{i}",
            payload={"step": i, "details": "legitimate"},
            incident_id="INC-2026-0042",
        )
    await db_session.commit()

    # Tamper with record 2 payload directly in DB
    tamper_stmt = (
        update(AuditRecordModel)
        .where(AuditRecordModel.seq == 2)
        .values(payload={"step": 2, "details": "MALICIOUS_ALTERATION"})
    )
    await db_session.execute(tamper_stmt)
    await db_session.commit()

    # Verification must fail at sequence 2
    verification = await AuditHashChainService.verify_chain_integrity(db_session)
    assert verification.valid is False
    assert verification.broken_at_seq == 2
    assert "tampered" in verification.error_reason.lower()


@pytest.mark.asyncio
async def test_audit_hash_chain_detects_record_deletion(db_session: AsyncSession):
    """7. Verify that deleting an audit record breaks sequence continuity and linkage."""
    # Append 4 records
    for i in range(1, 5):
        await AuditHashChainService.append_record(
            session=db_session,
            actor=f"user:operator_{i}",
            event_type=f"STEP_{i}",
            payload={"order": i},
        )
    await db_session.commit()

    # Delete record with seq=2
    delete_stmt = delete(AuditRecordModel).where(AuditRecordModel.seq == 2)
    await db_session.execute(delete_stmt)
    await db_session.commit()

    # Verification must detect broken sequence / linkage
    verification = await AuditHashChainService.verify_chain_integrity(db_session)
    assert verification.valid is False
    # Next record after deletion is seq 3, where sequence gap or hash mismatch is flagged
    assert verification.broken_at_seq == 3
    assert ("discontinuity" in verification.error_reason.lower() or "mismatch" in verification.error_reason.lower())


@pytest.mark.asyncio
async def test_audit_anchor_checkpoint_export(db_session: AsyncSession, tmp_path: Path):
    """8. Verify anchor checkpoint generation and JSON file export."""
    for i in range(1, 4):
        await AuditHashChainService.append_record(
            session=db_session,
            actor="system",
            event_type=f"EVENT_{i}",
            payload={"checkpoint_num": i},
        )
    await db_session.commit()

    checkpoint_file = tmp_path / "audit_anchor.json"
    checkpoint = await AuditHashChainService.export_anchor_checkpoint(
        session=db_session,
        anchor_file_path=str(checkpoint_file),
    )

    assert checkpoint.seq == 3
    assert checkpoint.total_records == 3
    assert len(checkpoint.hash) == 64

    # Verify file was written and matches checkpoint data
    assert checkpoint_file.exists()
    content = json.loads(checkpoint_file.read_text(encoding="utf-8"))
    assert content["seq"] == 3
    assert content["total_records"] == 3
    assert content["hash"] == checkpoint.hash
