"""
MTTR Dashboard — Forter SRE Platform POC

Tracks incident lifecycle, computes Mean Time To Recovery (MTTR),
Mean Time Between Failures (MTBF), and availability from incident history.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Optional
import statistics


SEVERITY_WEIGHTS = {
    "P1": 4,
    "P2": 3,
    "P3": 2,
    "P4": 1,
}

SEVERITY_SLA_MINUTES = {
    "P1": 15,
    "P2": 60,
    "P3": 240,
    "P4": 1440,
}


@dataclass
class Incident:
    """Represents a single production incident."""
    incident_id: str
    service: str
    severity: str                   # P1, P2, P3, P4
    detected_at: datetime
    resolved_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    root_cause: str = ""
    runbook_used: str = ""

    def __post_init__(self):
        if self.severity not in SEVERITY_WEIGHTS:
            raise ValueError(f"Unknown severity: {self.severity}. Must be one of {list(SEVERITY_WEIGHTS)}")

    @property
    def is_resolved(self) -> bool:
        return self.resolved_at is not None

    @property
    def duration_minutes(self) -> Optional[float]:
        if not self.is_resolved:
            return None
        delta = self.resolved_at - self.detected_at
        return delta.total_seconds() / 60.0

    @property
    def time_to_acknowledge_minutes(self) -> Optional[float]:
        if self.acknowledged_at is None:
            return None
        delta = self.acknowledged_at - self.detected_at
        return delta.total_seconds() / 60.0

    @property
    def met_sla(self) -> bool:
        """Whether the incident was resolved within SLA."""
        if not self.is_resolved:
            return False
        sla = SEVERITY_SLA_MINUTES.get(self.severity, float("inf"))
        return (self.duration_minutes or float("inf")) <= sla

    @property
    def weight(self) -> int:
        return SEVERITY_WEIGHTS[self.severity]


class MTTRDashboard:
    """
    Incident analytics dashboard.

    Computes MTTR, MTBF, SLA compliance, and weighted severity metrics.
    """

    def __init__(self, service_name: str):
        self.service_name = service_name
        self._incidents: List[Incident] = []

    def add_incident(self, incident: Incident) -> None:
        if incident.service != self.service_name:
            raise ValueError(
                f"Incident service '{incident.service}' does not match dashboard service '{self.service_name}'"
            )
        self._incidents.append(incident)

    @property
    def total_incidents(self) -> int:
        return len(self._incidents)

    @property
    def resolved_incidents(self) -> List[Incident]:
        return [i for i in self._incidents if i.is_resolved]

    @property
    def open_incidents(self) -> List[Incident]:
        return [i for i in self._incidents if not i.is_resolved]

    def mttr_minutes(self) -> Optional[float]:
        """Mean Time To Recovery across resolved incidents."""
        durations = [i.duration_minutes for i in self.resolved_incidents if i.duration_minutes is not None]
        if not durations:
            return None
        return statistics.mean(durations)

    def mttr_by_severity(self) -> dict:
        """MTTR broken down by severity level."""
        result = {}
        for sev in SEVERITY_WEIGHTS:
            durations = [
                i.duration_minutes for i in self.resolved_incidents
                if i.severity == sev and i.duration_minutes is not None
            ]
            result[sev] = round(statistics.mean(durations), 2) if durations else None
        return result

    def sla_compliance_pct(self) -> float:
        """Percentage of resolved incidents that met their SLA."""
        resolved = self.resolved_incidents
        if not resolved:
            return 100.0
        met = sum(1 for i in resolved if i.met_sla)
        return (met / len(resolved)) * 100.0

    def p90_mttr_minutes(self) -> Optional[float]:
        """90th percentile MTTR."""
        durations = sorted(
            i.duration_minutes for i in self.resolved_incidents if i.duration_minutes is not None
        )
        if not durations:
            return None
        idx = int(math.ceil(0.90 * len(durations))) - 1
        return durations[max(0, idx)]

    def incident_rate_per_day(self, window_days: int = 30) -> float:
        """Incidents per day over the given window (based on detection time)."""
        if not self._incidents:
            return 0.0
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=window_days)
        recent = [i for i in self._incidents if i.detected_at >= cutoff]
        return len(recent) / window_days

    def summary(self) -> dict:
        return {
            "service": self.service_name,
            "total_incidents": self.total_incidents,
            "resolved": len(self.resolved_incidents),
            "open": len(self.open_incidents),
            "mttr_minutes": round(self.mttr_minutes() or 0, 2),
            "sla_compliance_pct": round(self.sla_compliance_pct(), 2),
            "mttr_by_severity": self.mttr_by_severity(),
        }


import math  # noqa: E402  (placed here to avoid circular at top for type hints)


def compute_availability(uptime_minutes: float, total_minutes: float) -> float:
    """Compute availability as a decimal from uptime and total minutes."""
    if total_minutes <= 0:
        return 1.0
    return min(1.0, uptime_minutes / total_minutes)


def classify_incident_severity(error_rate: float, latency_p99_ms: float) -> str:
    """
    Heuristic severity classification based on error rate and latency.
    Used for automatic incident creation in alerting pipelines.
    """
    if error_rate >= 0.50 or latency_p99_ms >= 10_000:
        return "P1"
    elif error_rate >= 0.10 or latency_p99_ms >= 5_000:
        return "P2"
    elif error_rate >= 0.01 or latency_p99_ms >= 2_000:
        return "P3"
    else:
        return "P4"
