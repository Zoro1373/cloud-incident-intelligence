"""Emergency Stop Controls & Killswitches.

Provides global and per-incident emergency killswitches that instantly
halt in-flight execution, revoke ticket validity, and block remediation.
"""

from typing import Optional, Set


class EmergencyStopActiveError(Exception):
    """Raised when execution is attempted while an emergency stop is active."""
    pass


class EmergencyStopController:
    """Singleton controller managing global and per-incident emergency halts."""

    def __init__(self) -> None:
        self.global_killswitch_active: bool = False
        self.halted_incidents: Set[str] = set()

    def trigger_incident_stop(self, incident_id: str, actor: str, reason: str) -> None:
        """Halt all execution for a specific incident."""
        self.halted_incidents.add(incident_id)

    def trigger_global_stop(self, actor: str, reason: str) -> None:
        """Activate the global killswitch, halting all execution system-wide."""
        self.global_killswitch_active = True

    def reset_stops(self) -> None:
        """Reset all active killswitches (for tests or administrative recovery)."""
        self.global_killswitch_active = False
        self.halted_incidents.clear()

    def assert_execution_permitted(self, incident_id: str) -> None:
        """Assert that neither a global nor per-incident emergency stop is active.

        Raises:
            EmergencyStopActiveError: If execution is halted.
        """
        if self.global_killswitch_active:
            raise EmergencyStopActiveError(
                "GLOBAL_KILLSWITCH_ACTIVE: All infrastructure remediation has been halted by administrative emergency stop"
            )

        if incident_id in self.halted_incidents:
            raise EmergencyStopActiveError(
                f"INCIDENT_EMERGENCY_STOP_ACTIVE: Execution for incident '{incident_id}' has been halted"
            )


# Process-wide emergency stop controller instance
emergency_stop_controller = EmergencyStopController()

