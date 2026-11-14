"""Intelligent Runbook Generator with Anti-Pattern Warnings and 5-Phase Workflows.

Generates structured, executable, and Markdown runbooks across:
1. PRE_FLIGHT -> 2. DIAGNOSIS -> 3. REMEDIATION -> 4. VERIFICATION -> 5. ROLLBACK
integrating verified historical solutions and explicit "DO NOT" warnings from Hindsight.
"""

import logging
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.schemas.intelligence import GeneratedRunbookResponse, RunbookStepSchema
from backend.app.services.intelligence.correlation import correlator
from backend.app.services.memory.client import HindsightMemoryService

logger = logging.getLogger("cloud_incident_intelligence.intelligence.runbook_generator")


class IntelligentRunbookGenerator:
    """Generates structured 5-phase incident remediation runbooks with anti-pattern guards."""

    async def generate_runbook(
        self,
        session: AsyncSession,
        incident_id: str,
        memory_service: HindsightMemoryService,
    ) -> GeneratedRunbookResponse:
        """Construct intelligent runbook with anti-pattern warnings and 5-phase workflow."""
        # 1. Fetch IncidentModel
        inc_stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        inc_res = await session.execute(inc_stmt)
        incident = inc_res.scalar_one_or_none()
        if not incident:
            raise ValueError(f"Incident '{incident_id}' not found")

        # 2. Fetch Proposed Actions
        act_stmt = select(ActionModel).where(ActionModel.incident_id == incident_id)
        act_res = await session.execute(act_stmt)
        actions = list(act_res.scalars().all())

        # 3. Correlate Incident & Extract Anti-Patterns from Hindsight
        correlation = await correlator.correlate_incident(session, incident_id, memory_service)

        # 4. Formulate Anti-Pattern Warnings ("DO NOT" guards)
        do_not_execute_warnings: List[str] = []
        for pat in correlation.known_anti_patterns:
            pat_clean = pat.strip()
            if not pat_clean.lower().startswith("do not"):
                warning_text = f"DO NOT: {pat_clean}"
            else:
                warning_text = pat_clean
            if warning_text not in do_not_execute_warnings:
                do_not_execute_warnings.append(warning_text)

        # Default fallback anti-pattern if none recalled
        if not do_not_execute_warnings:
            if "database" in incident.categories or "connection" in incident.title.lower():
                do_not_execute_warnings.append(
                    f"DO NOT restart {incident.service} pods blindly: connection pool will re-saturate within 45 seconds without configuration fix."
                )
            else:
                do_not_execute_warnings.append(
                    f"DO NOT execute unverified in-place container patches on {incident.service}: use state-backed declarative rollouts."
                )

        # 5. Formulate Provenance Warning
        provenance_warning: Optional[str] = None
        if correlation.knowledge_class == "UNKNOWN":
            provenance_warning = (
                "CAUTION: This incident is classified as UNKNOWN. Remediation steps are derived from "
                "first-principles diagnostics without verified historical precedent; human engineer authorization is mandatory."
            )
        elif correlation.knowledge_class == "RELATED":
            provenance_warning = (
                "ADVISORY: This incident is classified as RELATED. Historical precedents share similar symptoms "
                "but service contexts differ; review proposed parameters before execution."
            )

        # 6. Build 5-Phase Runbook Steps
        steps: List[RunbookStepSchema] = []
        step_idx = 1

        # Phase 1: PRE_FLIGHT
        steps.append(
            RunbookStepSchema(
                step_number=step_idx,
                phase="PRE_FLIGHT",
                title=f"Capture Pre-Action State Snapshot for {incident.service}",
                command_or_tool="capture_pre_action_recovery_point",
                risk_level=0,
                requires_approval=False,
                expected_outcome="Recovery point SNP-... successfully captured and verified restorable.",
            )
        )
        step_idx += 1

        steps.append(
            RunbookStepSchema(
                step_number=step_idx,
                phase="PRE_FLIGHT",
                title="Baseline Health Telemetry and Error Rates",
                command_or_tool="inspect_prometheus_metrics",
                risk_level=0,
                requires_approval=False,
                expected_outcome="Telemetry baseline established: current HTTP 5xx rate and latency recorded.",
            )
        )
        step_idx += 1

        # Phase 2: DIAGNOSIS
        steps.append(
            RunbookStepSchema(
                step_number=step_idx,
                phase="DIAGNOSIS",
                title=f"Confirm Root Cause Hypothesis ({correlation.root_cause_agent})",
                command_or_tool="check_db_connections" if "database" in incident.categories else "inspect_recent_deployments",
                risk_level=0,
                requires_approval=False,
                expected_outcome=f"Diagnostic telemetry corroborates: {correlation.primary_root_cause[:80]}",
            )
        )
        step_idx += 1

        # Phase 3: REMEDIATION
        if actions:
            for act in actions:
                steps.append(
                    RunbookStepSchema(
                        step_number=step_idx,
                        phase="REMEDIATION",
                        title=f"Execute {act.tool} on {', '.join(act.target_resources) or incident.service}",
                        command_or_tool=act.tool,
                        risk_level=act.risk_level,
                        requires_approval=(act.risk_level >= 2),
                        expected_outcome=f"Remediation step {act.id} executes under signed single-use action ticket.",
                    )
                )
                step_idx += 1
        else:
            # Fallback remediation based on category
            tool_name = "kubectl_rollout_undo" if "config" in incident.categories else "scale_deployment_replicas"
            steps.append(
                RunbookStepSchema(
                    step_number=step_idx,
                    phase="REMEDIATION",
                    title=f"Execute Recommended Remediation: {tool_name}",
                    command_or_tool=tool_name,
                    risk_level=2,
                    requires_approval=True,
                    expected_outcome=f"Deployment revision restored and target configuration re-applied to {incident.service}.",
                )
            )
            step_idx += 1

        # Phase 4: VERIFICATION
        steps.append(
            RunbookStepSchema(
                step_number=step_idx,
                phase="VERIFICATION",
                title=f"Execute Post-Action Health and Latency SLO Verification",
                command_or_tool="verify_service_slo_and_health",
                risk_level=0,
                requires_approval=False,
                expected_outcome="Error rate < 0.5% and p99 latency within SLO (< 500ms) for stability window.",
            )
        )
        step_idx += 1

        # Phase 5: ROLLBACK
        steps.append(
            RunbookStepSchema(
                step_number=step_idx,
                phase="ROLLBACK",
                title=f"Emergency Rollback to Pre-Action Snapshot on Telemetry Regression",
                command_or_tool="restore_recovery_point_snapshot",
                risk_level=2,
                requires_approval=True,
                expected_outcome="Infrastructure restored to captured pre-action state; rollback audited in SHA-256 chain.",
            )
        )

        # 7. Render Markdown Content
        md_lines = [
            f"# Intelligent Incident Runbook: {incident.title}",
            "",
            f"**Incident ID:** `{incident.id}` | **Service:** `{incident.service}` | **Severity:** `{incident.severity}` | **Knowledge Class:** `{correlation.knowledge_class}`",
            f"**Primary Root Cause:** {correlation.primary_root_cause}",
            "",
        ]

        if provenance_warning:
            md_lines.extend([
                "> [!WARNING]",
                f"> **Knowledge Provenance Warning:** {provenance_warning}",
                "",
            ])

        if do_not_execute_warnings:
            md_lines.extend([
                "> [!CAUTION]",
                "> **DO NOT EXECUTE (Known Anti-Patterns from Persistent Memory):**",
            ])
            for warn in do_not_execute_warnings:
                md_lines.append(f"> - {warn}")
            md_lines.append("")

        md_lines.extend([
            "## 5-Phase Execution Plan",
            "",
            "| Step | Phase | Title | Tool / Command | Risk | Approval | Expected Outcome |",
            "| :--- | :--- | :--- | :--- | :---: | :---: | :--- |",
        ])

        for st in steps:
            appr_badge = "**YES**" if st.requires_approval else "Auto"
            md_lines.append(
                f"| {st.step_number} | `{st.phase}` | {st.title} | `{st.command_or_tool}` | L{st.risk_level} | {appr_badge} | {st.expected_outcome} |"
            )

        md_lines.extend([
            "",
            "## Detailed Step Instructions",
            "",
        ])

        for st in steps:
            md_lines.extend([
                f"### Phase {st.phase}: Step {st.step_number} — {st.title}",
                f"- **Tool / Command:** `{st.command_or_tool}`",
                f"- **Risk Level:** Level {st.risk_level} ({'Requires Human Gating' if st.requires_approval else 'Autonomous / Diagnostic'})",
                f"- **Expected Outcome:** {st.expected_outcome}",
                "",
            ])

        markdown_content = "\n".join(md_lines)

        return GeneratedRunbookResponse(
            incident_id=incident.id,
            title=f"Intelligent Runbook for {incident.title}",
            service=incident.service,
            knowledge_class=correlation.knowledge_class,
            provenance_warning=provenance_warning,
            do_not_execute_warnings=do_not_execute_warnings,
            steps=steps,
            markdown_content=markdown_content,
        )


runbook_generator = IntelligentRunbookGenerator()

