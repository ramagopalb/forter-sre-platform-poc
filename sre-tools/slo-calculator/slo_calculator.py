"""
SLO Calculator — Forter SRE Platform POC

Computes SLO compliance, error budget remaining, and burn rate
for services running on the Kubernetes observability platform.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional
import math


@dataclass
class SLOWindow:
    """Rolling window configuration for SLO evaluation."""
    name: str          # e.g. "30d", "7d", "1h"
    seconds: int       # window length in seconds


STANDARD_WINDOWS = [
    SLOWindow("1h",  3_600),
    SLOWindow("6h",  21_600),
    SLOWindow("1d",  86_400),
    SLOWindow("7d",  604_800),
    SLOWindow("30d", 2_592_000),
]


@dataclass
class SLOConfig:
    """Service-level objective definition."""
    service_name: str
    target: float          # 0.0 – 1.0, e.g. 0.999 for 99.9%
    window: SLOWindow = field(default_factory=lambda: STANDARD_WINDOWS[4])  # 30d

    def __post_init__(self):
        if not 0.0 < self.target <= 1.0:
            raise ValueError(f"SLO target must be between 0 and 1, got {self.target}")

    @property
    def error_budget_seconds(self) -> float:
        """Total error budget in seconds for the window."""
        return self.window.seconds * (1.0 - self.target)

    @property
    def target_pct(self) -> float:
        return self.target * 100.0


@dataclass
class SLOStatus:
    """Current SLO status snapshot."""
    config: SLOConfig
    good_seconds: float
    total_seconds: float

    @property
    def availability(self) -> float:
        if self.total_seconds == 0:
            return 1.0
        return self.good_seconds / self.total_seconds

    @property
    def is_compliant(self) -> bool:
        return self.availability >= self.config.target

    @property
    def error_seconds_consumed(self) -> float:
        return max(0.0, self.total_seconds - self.good_seconds)

    @property
    def error_budget_remaining_pct(self) -> float:
        budget = self.config.error_budget_seconds
        if budget <= 0:
            return 0.0
        consumed = self.error_seconds_consumed
        remaining = budget - consumed
        return max(0.0, (remaining / budget) * 100.0)

    @property
    def burn_rate(self) -> float:
        """
        Burn rate = actual error rate / allowed error rate.
        Burn rate > 1 means budget is being consumed faster than allowed.
        """
        allowed_error_rate = 1.0 - self.config.target
        if allowed_error_rate == 0:
            return float("inf") if self.availability < 1.0 else 0.0
        actual_error_rate = 1.0 - self.availability
        return actual_error_rate / allowed_error_rate

    @property
    def status_label(self) -> str:
        if self.is_compliant:
            if self.error_budget_remaining_pct > 50:
                return "HEALTHY"
            elif self.error_budget_remaining_pct > 10:
                return "WARNING"
            else:
                return "CRITICAL"
        return "BREACH"

    def summary(self) -> dict:
        return {
            "service": self.config.service_name,
            "target_pct": round(self.config.target_pct, 4),
            "availability_pct": round(self.availability * 100, 4),
            "compliant": self.is_compliant,
            "error_budget_remaining_pct": round(self.error_budget_remaining_pct, 2),
            "burn_rate": round(self.burn_rate, 4),
            "status": self.status_label,
        }


class SLOCalculator:
    """
    Main SLO calculation engine.

    Supports multi-service tracking with configurable windows.
    """

    def __init__(self):
        self._configs: dict[str, SLOConfig] = {}

    def register(self, config: SLOConfig) -> None:
        self._configs[config.service_name] = config

    def evaluate(self, service_name: str, good_seconds: float, total_seconds: float) -> SLOStatus:
        if service_name not in self._configs:
            raise KeyError(f"No SLO configured for service: {service_name}")
        cfg = self._configs[service_name]
        return SLOStatus(config=cfg, good_seconds=good_seconds, total_seconds=total_seconds)

    def evaluate_from_availability(self, service_name: str, availability: float) -> SLOStatus:
        """Convenience: evaluate given an availability ratio directly."""
        if not 0.0 <= availability <= 1.0:
            raise ValueError("Availability must be between 0 and 1")
        cfg = self._configs[service_name]
        total = cfg.window.seconds
        good = total * availability
        return self.evaluate(service_name, good, total)

    def multi_window_report(self, service_name: str, availabilities: dict) -> List[dict]:
        """
        availabilities: {window_name: availability_float}
        Returns a list of status summaries per window.
        """
        results = []
        for win_name, avail in availabilities.items():
            window = next((w for w in STANDARD_WINDOWS if w.name == win_name), None)
            if window is None:
                continue
            cfg = SLOConfig(service_name=service_name, target=self._configs[service_name].target, window=window)
            total = window.seconds
            good = total * avail
            status = SLOStatus(config=cfg, good_seconds=good, total_seconds=total)
            results.append(status.summary())
        return results


def calculate_error_budget_minutes(target: float, window_days: int = 30) -> float:
    """
    Utility: return error budget in minutes for a given target and window.
    e.g. 99.9% over 30 days → 43.2 minutes
    """
    window_seconds = window_days * 24 * 3600
    return window_seconds * (1.0 - target) / 60.0


def nines_to_target(nines: float) -> float:
    """Convert '3.5 nines' notation to a decimal target (e.g., 3.5 → 0.9996838...)."""
    return 1.0 - 10 ** (-nines)


def target_to_nines(target: float) -> float:
    """Convert decimal target to nines notation."""
    if target >= 1.0:
        return float("inf")
    return -math.log10(1.0 - target)
