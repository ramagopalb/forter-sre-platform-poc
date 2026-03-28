"""
Test suite — SRE Tools: SLO Calculator, MTTR Dashboard, Runbook Automation

Validates:
- SLO compliance calculations and error budget math
- MTTR computation from incident history
- Runbook YAML structure and completeness
"""
import pytest
import yaml
import os
import sys
import math

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRE_TOOLS = os.path.join(PROJECT_ROOT, "sre-tools")
sys.path.insert(0, os.path.join(SRE_TOOLS, "slo-calculator"))
sys.path.insert(0, os.path.join(SRE_TOOLS, "mttr-dashboard"))


# ---------------------------------------------------------------------------
# SLO CALCULATOR TESTS
# ---------------------------------------------------------------------------

class TestSLOConfig:
    """Unit tests for SLOConfig dataclass."""

    def test_slo_config_valid_target(self):
        from slo_calculator import SLOConfig
        cfg = SLOConfig("payment-api", 0.999)
        assert cfg.target == 0.999

    def test_slo_config_target_pct(self):
        from slo_calculator import SLOConfig
        cfg = SLOConfig("payment-api", 0.999)
        assert abs(cfg.target_pct - 99.9) < 0.001

    def test_slo_config_invalid_target_zero(self):
        from slo_calculator import SLOConfig
        with pytest.raises(ValueError):
            SLOConfig("bad-svc", 0.0)

    def test_slo_config_invalid_target_over_one(self):
        from slo_calculator import SLOConfig
        with pytest.raises(ValueError):
            SLOConfig("bad-svc", 1.1)

    def test_error_budget_seconds_30d(self):
        from slo_calculator import SLOConfig
        # 99.9% over 30d → ~2592 seconds error budget
        cfg = SLOConfig("payment-api", 0.999)
        expected = 30 * 24 * 3600 * 0.001
        assert abs(cfg.error_budget_seconds - expected) < 1.0

    def test_five_nines_error_budget_is_small(self):
        from slo_calculator import SLOConfig, STANDARD_WINDOWS
        cfg = SLOConfig("critical-svc", 0.99999, STANDARD_WINDOWS[4])
        # 5 nines → ~25.9s/month
        assert cfg.error_budget_seconds < 30


class TestSLOStatus:
    """Unit tests for SLO compliance calculations."""

    def _make_calc(self, target=0.999):
        from slo_calculator import SLOCalculator, SLOConfig
        calc = SLOCalculator()
        calc.register(SLOConfig("payment-api", target))
        return calc

    def test_compliant_when_above_target(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 0.9995)
        assert status.is_compliant is True

    def test_not_compliant_when_below_target(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 0.998)
        assert status.is_compliant is False

    def test_100pct_availability_is_compliant(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 1.0)
        assert status.is_compliant is True

    def test_error_budget_remaining_100pct_when_perfect(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 1.0)
        assert abs(status.error_budget_remaining_pct - 100.0) < 0.1

    def test_error_budget_remaining_0pct_when_at_target(self):
        calc = self._make_calc(0.999)
        # Exactly at 99.9% means budget is depleted to 0 remaining
        status = calc.evaluate_from_availability("payment-api", 0.999)
        # All budget consumed but exactly at target — 0% remaining
        assert status.error_budget_remaining_pct <= 1.0  # near 0

    def test_burn_rate_1_when_at_exact_error_rate(self):
        calc = self._make_calc(0.999)
        # error rate == 0.001 → burn rate should be 1.0
        status = calc.evaluate_from_availability("payment-api", 0.999)
        assert abs(status.burn_rate - 1.0) < 0.01

    def test_burn_rate_high_when_major_outage(self):
        calc = self._make_calc(0.999)
        # 50% availability → enormous burn rate
        status = calc.evaluate_from_availability("payment-api", 0.5)
        assert status.burn_rate > 100

    def test_status_label_healthy(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 1.0)
        assert status.status_label == "HEALTHY"

    def test_status_label_breach(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 0.990)
        assert status.status_label == "BREACH"

    def test_summary_contains_required_keys(self):
        calc = self._make_calc(0.999)
        status = calc.evaluate_from_availability("payment-api", 0.9995)
        summary = status.summary()
        for key in ("service", "target_pct", "availability_pct", "compliant", "error_budget_remaining_pct", "burn_rate", "status"):
            assert key in summary


class TestSLOCalculatorEngine:
    """Integration tests for the SLOCalculator engine."""

    def test_unregistered_service_raises_keyerror(self):
        from slo_calculator import SLOCalculator
        calc = SLOCalculator()
        with pytest.raises(KeyError):
            calc.evaluate("unknown-svc", 1000, 1000)

    def test_multi_service_registration(self):
        from slo_calculator import SLOCalculator, SLOConfig
        calc = SLOCalculator()
        calc.register(SLOConfig("svc-a", 0.99))
        calc.register(SLOConfig("svc-b", 0.999))
        s_a = calc.evaluate_from_availability("svc-a", 0.995)
        s_b = calc.evaluate_from_availability("svc-b", 0.9995)
        assert s_a.is_compliant
        assert s_b.is_compliant

    def test_calculate_error_budget_minutes_utility(self):
        from slo_calculator import calculate_error_budget_minutes
        # 99.9% over 30d → 43.2 minutes
        result = calculate_error_budget_minutes(0.999, 30)
        assert abs(result - 43.2) < 0.1

    def test_nines_to_target_three_nines(self):
        from slo_calculator import nines_to_target
        target = nines_to_target(3.0)
        assert abs(target - 0.999) < 0.001

    def test_target_to_nines_round_trip(self):
        from slo_calculator import nines_to_target, target_to_nines
        for n in [2.0, 3.0, 4.0, 5.0]:
            assert abs(target_to_nines(nines_to_target(n)) - n) < 0.001


# ---------------------------------------------------------------------------
# MTTR DASHBOARD TESTS
# ---------------------------------------------------------------------------

class TestIncidentModel:
    """Unit tests for the Incident dataclass."""

    def _make_incident(self, severity="P2", resolved=True, minutes=30.0):
        from mttr_dashboard import Incident
        from datetime import datetime, timedelta, timezone
        detected = datetime(2026, 3, 1, 10, 0, 0, tzinfo=timezone.utc)
        resolved_at = detected + timedelta(minutes=minutes) if resolved else None
        return Incident(
            incident_id="INC-001",
            service="payment-api",
            severity=severity,
            detected_at=detected,
            resolved_at=resolved_at,
        )

    def test_incident_is_resolved(self):
        inc = self._make_incident(resolved=True)
        assert inc.is_resolved is True

    def test_incident_not_resolved(self):
        inc = self._make_incident(resolved=False)
        assert inc.is_resolved is False

    def test_duration_minutes_correct(self):
        inc = self._make_incident(minutes=45.0)
        assert abs(inc.duration_minutes - 45.0) < 0.01

    def test_duration_none_for_open_incident(self):
        inc = self._make_incident(resolved=False)
        assert inc.duration_minutes is None

    def test_invalid_severity_raises(self):
        from mttr_dashboard import Incident
        from datetime import datetime, timezone
        with pytest.raises(ValueError):
            Incident("INC-X", "svc", "P0", datetime.now(timezone.utc))

    def test_p1_met_sla_when_resolved_quickly(self):
        inc = self._make_incident(severity="P1", minutes=10.0)
        assert inc.met_sla is True

    def test_p1_breach_sla_when_slow(self):
        inc = self._make_incident(severity="P1", minutes=60.0)
        assert inc.met_sla is False


class TestMTTRDashboard:
    """Integration tests for the MTTR Dashboard analytics."""

    def _build_dashboard(self):
        from mttr_dashboard import MTTRDashboard, Incident
        from datetime import datetime, timedelta, timezone
        dash = MTTRDashboard("payment-api")
        base = datetime(2026, 3, 1, tzinfo=timezone.utc)
        severities = ["P1", "P2", "P2", "P3", "P3"]
        durations  = [10,   25,   35,   120,  90]
        for i, (sev, dur) in enumerate(zip(severities, durations)):
            inc = Incident(
                incident_id=f"INC-{i+1:03d}",
                service="payment-api",
                severity=sev,
                detected_at=base + timedelta(hours=i * 48),
                resolved_at=base + timedelta(hours=i * 48, minutes=dur),
            )
            dash.add_incident(inc)
        return dash

    def test_total_incidents_count(self):
        dash = self._build_dashboard()
        assert dash.total_incidents == 5

    def test_all_resolved(self):
        dash = self._build_dashboard()
        assert len(dash.resolved_incidents) == 5

    def test_no_open_incidents(self):
        dash = self._build_dashboard()
        assert len(dash.open_incidents) == 0

    def test_mttr_is_average(self):
        dash = self._build_dashboard()
        expected_avg = (10 + 25 + 35 + 120 + 90) / 5
        assert abs(dash.mttr_minutes() - expected_avg) < 0.01

    def test_sla_compliance_p1_met(self):
        # P1 SLA is 15 min, incident took 10 → should be compliant
        from mttr_dashboard import MTTRDashboard, Incident
        from datetime import datetime, timedelta, timezone
        dash = MTTRDashboard("svc-a")
        base = datetime(2026, 3, 1, tzinfo=timezone.utc)
        dash.add_incident(Incident("I1", "svc-a", "P1", base, base + timedelta(minutes=10)))
        assert dash.sla_compliance_pct() == 100.0

    def test_summary_has_required_fields(self):
        dash = self._build_dashboard()
        s = dash.summary()
        for key in ("service", "total_incidents", "resolved", "open", "mttr_minutes", "sla_compliance_pct"):
            assert key in s

    def test_wrong_service_raises(self):
        from mttr_dashboard import MTTRDashboard, Incident
        from datetime import datetime, timezone
        dash = MTTRDashboard("svc-a")
        with pytest.raises(ValueError):
            dash.add_incident(Incident("I1", "svc-b", "P2", datetime.now(timezone.utc)))

    def test_classify_severity_p1_high_error_rate(self):
        from mttr_dashboard import classify_incident_severity
        assert classify_incident_severity(0.60, 100) == "P1"

    def test_classify_severity_p3_low_error_rate(self):
        from mttr_dashboard import classify_incident_severity
        assert classify_incident_severity(0.02, 500) == "P3"

    def test_compute_availability(self):
        from mttr_dashboard import compute_availability
        avail = compute_availability(uptime_minutes=43200, total_minutes=43200)
        assert avail == 1.0

    def test_compute_availability_partial(self):
        from mttr_dashboard import compute_availability
        avail = compute_availability(uptime_minutes=43157, total_minutes=43200)
        assert abs(avail - (43157 / 43200)) < 0.0001


# ---------------------------------------------------------------------------
# RUNBOOK YAML TESTS
# ---------------------------------------------------------------------------

class TestRunbookAutomation:
    """Validate runbook YAML structure and completeness."""

    @pytest.fixture
    def runbooks_data(self):
        path = os.path.join(SRE_TOOLS, "runbook-automation", "runbooks.yaml")
        assert os.path.exists(path), "runbooks.yaml must exist"
        with open(path) as f:
            return yaml.safe_load(f)

    def test_runbooks_yaml_parseable(self, runbooks_data):
        assert runbooks_data is not None

    def test_runbooks_key_present(self, runbooks_data):
        assert "runbooks" in runbooks_data

    def test_at_least_three_runbooks(self, runbooks_data):
        assert len(runbooks_data["runbooks"]) >= 3

    def test_each_runbook_has_id(self, runbooks_data):
        for rb in runbooks_data["runbooks"]:
            assert "id" in rb, f"Runbook missing 'id': {rb}"

    def test_each_runbook_has_name(self, runbooks_data):
        for rb in runbooks_data["runbooks"]:
            assert "name" in rb, f"Runbook missing 'name': {rb}"

    def test_each_runbook_has_trigger(self, runbooks_data):
        for rb in runbooks_data["runbooks"]:
            assert "trigger" in rb, f"Runbook missing 'trigger': {rb}"

    def test_each_runbook_has_steps(self, runbooks_data):
        for rb in runbooks_data["runbooks"]:
            assert "steps" in rb and len(rb["steps"]) > 0

    def test_p1_runbook_present(self, runbooks_data):
        severities = [rb["trigger"].get("severity") for rb in runbooks_data["runbooks"]]
        assert "P1" in severities, "At least one P1 runbook required"

    def test_runbooks_version_field(self, runbooks_data):
        assert "version" in runbooks_data

    def test_metadata_present(self, runbooks_data):
        assert "metadata" in runbooks_data
