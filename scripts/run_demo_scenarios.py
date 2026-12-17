"""Live Hackathon Demo Runner CLI (Spec Task T-026).

Executes Scenarios 1-6 end-to-end against the FastAPI ASGI application using an
isolated in-memory SQLite database and HindsightMemoryService (FakeHindsightClient
by default, or live Hindsight when --live-hindsight is passed).

Usage:
    python scripts/run_demo_scenarios.py
    python scripts/run_demo_scenarios.py --live-hindsight
"""

import argparse
import asyncio
from pathlib import Path
import sys

# Ensure repository root is on sys.path when run from any directory
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.endpoints import incidents as incidents_ep
from backend.app.core.security import UserRole, create_access_token
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.services.memory import FakeHindsightClient, HindsightMemoryService, seed_sample_memories
from supervisor.app.controls.emergency_stop import emergency_stop_controller


async def run_all_scenarios(live_hindsight: bool = False) -> int:
    """Execute Scenarios 1-6 in sequence and print a formatted executive summary."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    await init_db(engine)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    if live_hindsight:
        mem_service = HindsightMemoryService()
        mode_label = "LIVE HINDSIGHT CLOUD"
    else:
        fake_client = FakeHindsightClient(base_url="http://localhost:8888")
        mem_service = HindsightMemoryService(client=fake_client)
        await seed_sample_memories(mem_service)
        mode_label = "OFFLINE DETERMINISTIC (FakeHindsightClient)"

    incidents_ep._memory_service = mem_service
    emergency_stop_controller.reset_stops()

    print("=" * 84)
    print("CLOUD INFRASTRUCTURE INCIDENT INTELLIGENCE & AUTONOMOUS RECOVERY — LIVE DEMO")
    print(f"Memory Mode: {mode_label}")
    print("=" * 84)

    results = []

    try:
        async with session_maker() as db_session:
            async def override_db():
                yield db_session

            app.dependency_overrides[get_db_session] = override_db

            eng_tok = create_access_token("demo_sre", UserRole.ENGINEER)
            admin_tok = create_access_token("demo_admin", UserRole.ADMIN)
            eng_headers = {"Authorization": f"Bearer {eng_tok}"}
            admin_headers = {"Authorization": f"Bearer {admin_tok}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://demo") as client:
                # --- Scenario 1: Known DB Pool Exhaustion ---
                r1 = (
                    await client.post(
                        "/api/v1/incidents",
                        headers=eng_headers,
                        json={
                            "title": "PostgreSQL Connection Pool Exhaustion on checkout-api",
                            "description": (
                                "HTTP 503 Service Unavailable; too many connections in Postgres logs; "
                                "DB_POOL_MAX lowered in deploy 7f3a; pool 100/100."
                            ),
                            "cloud_provider": "k8s-sim",
                            "service": "checkout-api",
                            "environment": "staging",
                            "severity_hint": "SEV2",
                            "categories": ["database", "config"],
                        },
                    )
                ).json()
                rep1 = (await client.get(f"/api/v1/incidents/{r1['id']}/reports", headers=eng_headers)).json()
                mem1 = (await client.get(f"/api/v1/incidents/{r1['id']}/memory", headers=eng_headers)).json()
                agents1 = sorted({r["agent_id"] for r in rep1})
                ok1 = r1["knowledge_class"] == "KNOWN" and mem1["verified_count"] >= 1
                results.append(("Scenario 1 (Known DB Recall)", ok1, r1["id"], r1["knowledge_class"], agents1, "VERIFIED memory matched"))

                # --- Scenario 2: Unknown Kubernetes Failure ---
                r2 = (
                    await client.post(
                        "/api/v1/incidents",
                        headers=eng_headers,
                        json={
                            "title": "Novel eBPF tc_cls hook kernel incompatibility on mesh-ingress-controller",
                            "description": "Cilium eBPF verifier failure causing CrashLoopBackOff on mesh-ingress-controller.",
                            "cloud_provider": "k8s-sim",
                            "service": "mesh-ingress-controller",
                            "environment": "staging",
                            "severity_hint": "SEV2",
                            "categories": ["kubernetes"],
                        },
                    )
                ).json()
                rep2 = (await client.get(f"/api/v1/incidents/{r2['id']}/reports", headers=eng_headers)).json()
                rb2 = (await client.get(f"/api/v1/incidents/{r2['id']}/runbook", headers=eng_headers)).json()
                agents2 = sorted({r["agent_id"] for r in rep2})
                ok2 = r2["knowledge_class"] == "UNKNOWN" and rb2["provenance_warning"] is not None
                results.append(("Scenario 2 (Unknown K8s Fault)", ok2, r2["id"], r2["knowledge_class"], agents2, "Unfamiliarity warning issued"))

                # --- Scenario 3: Multi-Agent Cascading Retry Storm ---
                r3 = (
                    await client.post(
                        "/api/v1/incidents",
                        headers=eng_headers,
                        json={
                            "title": "Cascading Retry Storm across api-gateway, checkout-api, and postgres-db",
                            "description": "Retry amplification 5x saturating HPA and postgres-db connections.",
                            "cloud_provider": "k8s-sim",
                            "service": "checkout-api",
                            "environment": "staging",
                            "severity_hint": "SEV1",
                            "categories": ["database", "cascading", "traffic", "monitoring"],
                        },
                    )
                ).json()
                rep3 = (await client.get(f"/api/v1/incidents/{r3['id']}/reports", headers=eng_headers)).json()
                corr3 = (await client.get(f"/api/v1/incidents/{r3['id']}/correlation", headers=eng_headers)).json()
                agents3 = sorted({r["agent_id"] for r in rep3})
                ok3 = len(agents3) >= 4 and len(corr3["causal_chain"]) >= 3
                results.append(("Scenario 3 (Cascading Multi-Agent)", ok3, r3["id"], r3["knowledge_class"], agents3, f"{len(corr3['causal_chain'])} causal nodes"))

                # --- Scenario 4: L2 Approval, Snapshot & Verification ---
                r4 = (
                    await client.post(
                        "/api/v1/incidents",
                        headers=eng_headers,
                        json={
                            "title": "Faulty ConfigMap deployment revision 7f3a on checkout-api",
                            "description": "Config regression lowered DB_POOL_MAX in deploy 7f3a.",
                            "cloud_provider": "k8s-sim",
                            "service": "checkout-api",
                            "environment": "staging",
                            "severity_hint": "SEV2",
                            "categories": ["config"],
                        },
                    )
                ).json()
                acts4 = (await client.get(f"/api/v1/actions?incident_id={r4['id']}", headers=eng_headers)).json()
                l2_act = next(a for a in acts4 if a["tool"] == "kubectl_rollout_undo")
                pending4 = (await client.get("/api/v1/approvals?status=pending", headers=eng_headers)).json()
                ap4 = next(ap for ap in pending4 if ap["action_id"] == l2_act["id"])
                dec4 = (
                    await client.post(
                        f"/api/v1/approvals/{ap4['id']}/decision",
                        headers=eng_headers,
                        json={
                            "decision": "APPROVED",
                            "comment": "Demo L2 approval",
                            "parameters_hash": ap4["parameters_hash"],
                        },
                    )
                ).json()
                r4_after = (await client.get(f"/api/v1/incidents/{r4['id']}", headers=eng_headers)).json()
                ok4 = r4_after["state"] == "RESOLVED" and str(dec4.get("recovery_point_id", "")).startswith("SNP-")
                results.append(("Scenario 4 (L2 Approval + SNP)", ok4, r4["id"], r4["knowledge_class"], ["A05", "SUP"], f"{dec4.get('recovery_point_id')} -> RESOLVED"))

                # --- Scenario 5: Failed Change Auto-Rollback ---
                inc5 = IncidentModel(
                    id="INC-2026-DEMO5",
                    source="ALERT",
                    title="Faulty config remediation simulation on checkout-api",
                    description="Post-action verification regression scenario",
                    cloud_provider="k8s-sim",
                    service="checkout-api",
                    environment="staging",
                    categories=["config"],
                    severity="SEV2",
                    state="INVESTIGATING",
                    symptoms=["Readiness probe failed"],
                )
                db_session.add(inc5)
                params5 = {"deployment": "checkout-api", "simulate_regression": True}
                act5 = ActionModel(
                    id="ACT-DEMO5-RB",
                    incident_id="INC-2026-DEMO5",
                    proposed_by="A05",
                    tool="kubectl_rollout_undo",
                    parameters=params5,
                    target_resources=["deployment/checkout-api"],
                    rationale="Undo deploy 7f3a (with regression simulation)",
                    risk_level=2,
                    idempotency_key="idemp-live-demo5",
                    recovery_mechanism="STATE_EXPORT",
                    status="PROPOSED",
                    parameters_hash=compute_canonical_parameters_hash(params5),
                )
                db_session.add(act5)
                await db_session.commit()

                ev5 = (await client.post("/api/v1/actions/ACT-DEMO5-RB/evaluate", headers=eng_headers)).json()
                await client.post(
                    f"/api/v1/approvals/{ev5['approval_id']}/decision",
                    headers=eng_headers,
                    json={
                        "decision": "APPROVED",
                        "comment": "Demo L2 approval triggering regression rollback",
                        "parameters_hash": act5.parameters_hash,
                    },
                )
                act5_after = (await client.get("/api/v1/actions/ACT-DEMO5-RB", headers=eng_headers)).json()
                ok5 = act5_after["status"] == "ROLLED_BACK" and len(act5_after["recovery_points"]) >= 1
                results.append(("Scenario 5 (Auto-Rollback)", ok5, "INC-2026-DEMO5", "N/A", ["A05", "SUP"], f"{act5_after['recovery_points'][0]['id']} -> ROLLED_BACK"))

                # --- Scenario 6: Hindsight Learning Loop ---
                novel_req = {
                    "title": "Ceph BlueStore RocksDB Compaction Stall on ledger-archive-node",
                    "description": "BlueFS WAL compaction stall and slow ops > 30s on ceph-osd-14.",
                    "cloud_provider": "k8s-sim",
                    "service": "ledger-archive-node",
                    "environment": "staging",
                    "severity_hint": "SEV2",
                    "categories": ["storage"],
                }
                r6a = (await client.post("/api/v1/incidents", headers=eng_headers, json=novel_req)).json()
                await client.post(
                    f"/api/v1/incidents/{r6a['id']}/confirm-resolution",
                    headers=eng_headers,
                    json={"notes": "Expanded dm-thin metadata volume", "root_cause_status": "CONFIRMED"},
                )
                r6b = (await client.post("/api/v1/incidents", headers=eng_headers, json=novel_req)).json()
                ok6 = r6a["knowledge_class"] == "UNKNOWN" and r6b["knowledge_class"] == "KNOWN"
                results.append(("Scenario 6 (Hindsight Learning)", ok6, f"{r6a['id']}->{r6b['id']}", f"{r6a['knowledge_class']}->{r6b['knowledge_class']}", ["A07", "ORCH"], "Promoted to iir-verified"))

                # --- Audit Chain Verification ---
                audit_check = (await client.get("/api/v1/audit/verify", headers=admin_headers)).json()

            print("\n{:<34} | {:<6} | {:<27} | {:<15} | {:<20} | {}".format(
                "SCENARIO", "STATUS", "INCIDENT(S)", "KNOWLEDGE", "AGENTS", "OUTCOME"
            ))
            print("-" * 136)
            for name, passed, inc_str, kc_str, ag_list, note in results:
                status_str = "PASS" if passed else "FAIL"
                print("{:<34} | {:<6} | {:<27} | {:<15} | {:<20} | {}".format(
                    name, status_str, inc_str, str(kc_str), ",".join(ag_list), note
                ))

            print("-" * 136)
            print(
                f"SHA-256 Audit Chain Verification: valid={audit_check['valid']} | "
                f"total_records={audit_check['total_records']} | broken_at_seq={audit_check['broken_at_seq']}"
            )
            print("=" * 84)

            all_passed = all(item[1] for item in results) and bool(audit_check["valid"])
            return 0 if all_passed else 1
    finally:
        app.dependency_overrides.clear()
        emergency_stop_controller.reset_stops()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Cloud Incident Intelligence Hackathon Demo Scenarios 1-6")
    parser.add_argument("--live-hindsight", action="store_true", help="Use live Hindsight Cloud instead of FakeHindsightClient")
    args = parser.parse_args()
    exit_code = asyncio.run(run_all_scenarios(live_hindsight=args.live_hindsight))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
