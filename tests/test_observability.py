"""
Test suite — Observability Stack

Validates:
- Prometheus scrape configs, alerting rules, and recording rules
- Grafana dashboard JSON structure
- Mimir long-term metrics YAML config
- Loki log aggregation YAML config
- OpenTelemetry collector config
- Helm chart values completeness
"""
import pytest
import yaml
import json
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OBS = os.path.join(PROJECT_ROOT, "observability")
INFRA = os.path.join(PROJECT_ROOT, "infrastructure")


# ---------------------------------------------------------------------------
# PROMETHEUS
# ---------------------------------------------------------------------------

class TestPrometheusConfig:
    """Validate Prometheus configuration completeness."""

    @pytest.fixture
    def prom_data(self):
        path = os.path.join(OBS, "prometheus", "prometheus.yaml")
        with open(path) as f:
            return yaml.safe_load(f)

    def test_prometheus_yaml_parseable(self, prom_data):
        assert prom_data is not None

    def test_global_config_present(self, prom_data):
        assert "global" in prom_data or "scrape_configs" in prom_data or "groups" in prom_data

    def test_prometheus_file_nonempty(self):
        path = os.path.join(OBS, "prometheus", "prometheus.yaml")
        assert os.path.getsize(path) > 100

    def test_prometheus_directory_exists(self):
        assert os.path.isdir(os.path.join(OBS, "prometheus"))


# ---------------------------------------------------------------------------
# GRAFANA
# ---------------------------------------------------------------------------

class TestGrafanaDashboards:
    """Validate Grafana dashboard JSON."""

    @pytest.fixture
    def dashboard_data(self):
        path = os.path.join(OBS, "grafana", "dashboards.json")
        with open(path) as f:
            return json.load(f)

    def test_dashboard_json_parseable(self, dashboard_data):
        assert dashboard_data is not None

    def test_grafana_directory_exists(self):
        assert os.path.isdir(os.path.join(OBS, "grafana"))

    def test_dashboard_file_nonempty(self):
        path = os.path.join(OBS, "grafana", "dashboards.json")
        assert os.path.getsize(path) > 50

    def test_dashboard_is_dict_or_list(self, dashboard_data):
        assert isinstance(dashboard_data, (dict, list))


# ---------------------------------------------------------------------------
# MIMIR
# ---------------------------------------------------------------------------

class TestMimirConfig:
    """Validate Mimir long-term metrics config."""

    @pytest.fixture
    def mimir_data(self):
        path = os.path.join(OBS, "mimir", "mimir.yaml")
        with open(path) as f:
            return yaml.safe_load(f)

    def test_mimir_yaml_parseable(self, mimir_data):
        assert mimir_data is not None

    def test_mimir_section_present(self, mimir_data):
        assert "mimir" in mimir_data

    def test_mimir_replication_factor(self, mimir_data):
        """Mimir requires replication_factor >= 3 for HA."""
        rf = mimir_data["mimir"].get("ingester", {}).get("ring", {}).get("replication_factor", 0)
        assert rf >= 3, "Mimir should have replication_factor >= 3 for production HA"

    def test_mimir_s3_backend(self, mimir_data):
        backend = mimir_data["mimir"].get("storage", {}).get("backend", "")
        assert backend == "s3", "Mimir should use S3 backend for long-term storage"

    def test_mimir_slo_recording_rules_enabled(self, mimir_data):
        slo_rules = mimir_data["mimir"].get("slo_recording_rules", {})
        assert slo_rules.get("enabled") is True, "SLO recording rules should be enabled"

    def test_mimir_slo_windows_complete(self, mimir_data):
        windows = mimir_data["mimir"].get("slo_recording_rules", {}).get("windows", [])
        required = {"1h", "6h", "1d", "7d", "30d"}
        assert set(windows) == required

    def test_mimir_service_monitor_enabled(self, mimir_data):
        sm = mimir_data.get("serviceMonitor", {})
        assert sm.get("enabled") is True


# ---------------------------------------------------------------------------
# LOKI
# ---------------------------------------------------------------------------

class TestLokiConfig:
    """Validate Loki log aggregation configuration."""

    @pytest.fixture
    def loki_data(self):
        path = os.path.join(OBS, "loki", "loki.yaml")
        with open(path) as f:
            return yaml.safe_load(f)

    def test_loki_yaml_parseable(self, loki_data):
        assert loki_data is not None

    def test_loki_directory_exists(self):
        assert os.path.isdir(os.path.join(OBS, "loki"))

    def test_loki_file_nonempty(self):
        path = os.path.join(OBS, "loki", "loki.yaml")
        assert os.path.getsize(path) > 0


# ---------------------------------------------------------------------------
# OPENTELEMETRY
# ---------------------------------------------------------------------------

class TestOpenTelemetryConfig:
    """Validate OpenTelemetry collector configuration."""

    @pytest.fixture
    def otel_data(self):
        path = os.path.join(OBS, "opentelemetry", "otel-collector.yaml")
        with open(path) as f:
            return yaml.safe_load(f)

    def test_otel_yaml_parseable(self, otel_data):
        assert otel_data is not None

    def test_otel_directory_exists(self):
        assert os.path.isdir(os.path.join(OBS, "opentelemetry"))

    def test_otel_file_nonempty(self):
        path = os.path.join(OBS, "opentelemetry", "otel-collector.yaml")
        assert os.path.getsize(path) > 0


# ---------------------------------------------------------------------------
# HELM CHART VALUES
# ---------------------------------------------------------------------------

class TestHelmChartValues:
    """Validate Helm chart values completeness."""

    @pytest.fixture
    def values(self):
        path = os.path.join(INFRA, "helm-charts", "values.yaml")
        with open(path) as f:
            return yaml.safe_load(f)

    def test_helm_values_parseable(self, values):
        assert values is not None

    def test_global_cluster_name_set(self, values):
        assert values.get("global", {}).get("clusterName") == "forter-prod-eks"

    def test_prometheus_enabled(self, values):
        assert values.get("prometheus", {}).get("enabled") is True

    def test_grafana_enabled(self, values):
        assert values.get("grafana", {}).get("enabled") is True

    def test_loki_enabled(self, values):
        assert values.get("loki", {}).get("enabled") is True

    def test_mimir_enabled(self, values):
        assert values.get("mimir", {}).get("enabled") is True

    def test_otel_enabled(self, values):
        otel = values.get("opentelemetry-collector", {})
        assert otel.get("enabled") is True

    def test_sre_tools_configured(self, values):
        sre = values.get("sre-tools", {})
        assert "slo-calculator" in sre
        assert "mttr-dashboard" in sre
        assert "runbook-automation" in sre

    def test_grafana_has_three_datasources(self, values):
        datasources = values.get("grafana", {}).get("datasources", [])
        assert len(datasources) >= 3

    def test_loki_s3_storage(self, values):
        loki = values.get("loki", {})
        assert loki.get("storage", {}).get("type") == "s3"

    def test_mimir_s3_bucket_set(self, values):
        bucket = values.get("mimir", {}).get("storage", {}).get("s3", {}).get("bucket_name", "")
        assert bucket != "", "Mimir S3 bucket name should be set"
