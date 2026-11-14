"""Action Proposal Validator.

Validates structural integrity, parameter safety, wildcard absence,
and injection resistance for all proposed remediation actions.
"""

import re
from typing import Any, Dict, List


class ProposalValidationError(ValueError):
    """Raised when an action proposal fails safety or schema validation."""
    pass


SHELL_INJECTION_PATTERN = re.compile(r"(;|&&|\||`|\$\(|\n\s*\w+)")
FORBIDDEN_WILDCARDS = {"*", "all", "all-namespaces", "--all-namespaces", "/*", ".*"}


def _check_parameters_for_injection_and_wildcards(params: Any) -> None:
    """Recursively inspect parameters for shell injection or dangerous wildcards."""
    if isinstance(params, str):
        if SHELL_INJECTION_PATTERN.search(params):
            raise ProposalValidationError(
                f"Dangerous shell metacharacters detected in parameter: '{params}'"
            )
        if params.strip() in FORBIDDEN_WILDCARDS:
            raise ProposalValidationError(
                f"Dangerous wildcard parameter rejected for blast-radius safety: '{params}'"
            )
    elif isinstance(params, dict):
        for k, v in params.items():
            _check_parameters_for_injection_and_wildcards(k)
            _check_parameters_for_injection_and_wildcards(v)
    elif isinstance(params, list):
        for item in params:
            _check_parameters_for_injection_and_wildcards(item)


class ProposalValidator:
    """Validates action proposals before risk evaluation and approval registration."""

    @staticmethod
    def validate_proposal(
        tool: str,
        parameters: Dict[str, Any],
        target_resources: List[str],
        idempotency_key: str,
    ) -> None:
        """Validate required fields, blast radius constraints, and parameter safety."""
        if not tool or not tool.strip():
            raise ProposalValidationError("Action proposal missing required 'tool' field")

        if not target_resources or len(target_resources) == 0:
            raise ProposalValidationError(
                "Action proposal must specify at least one explicit target resource in 'target_resources'"
            )

        for resource in target_resources:
            if not isinstance(resource, str) or not resource.strip():
                raise ProposalValidationError(f"Invalid target resource entry: '{resource}'")
            if resource.strip() in FORBIDDEN_WILDCARDS:
                raise ProposalValidationError(
                    f"Wildcard target resource '{resource}' rejected: blast radius must be bounded"
                )

        if not idempotency_key or not idempotency_key.strip():
            raise ProposalValidationError(
                "Action proposal must provide a deterministic 'idempotency_key'"
            )

        # Inspect parameters recursively
        _check_parameters_for_injection_and_wildcards(parameters)

