"""
Test suite — Migration Workflows & Infrastructure

Validates:
- EC2-to-EKS migration documentation and structure
- ELK-to-Observability migration scripts
- Terraform IaC completeness
- Kubernetes manifests
- Infrastructure directory structure for Forter alignment
"""
import pytest
import os
import re

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIGRATION = os.path.join(PROJECT_ROOT, "migration")
INFRA = os.path.join(PROJECT_ROOT, "infrastructure")


# ---------------------------------------------------------------------------
# EC2-TO-EKS MIGRATION
# ---------------------------------------------------------------------------

class TestEC2ToEKSMigration:
    """Validate EC2-to-EKS migration documentation."""

    @pytest.fixture
    def playbook_path(self):
        return os.path.join(MIGRATION, "ec2-to-eks", "migration-playbook.md")

    def test_migration_directory_exists(self):
        assert os.path.isdir(os.path.join(MIGRATION, "ec2-to-eks"))

    def test_migration_playbook_exists(self, playbook_path):
        assert os.path.exists(playbook_path)

    def test_playbook_nonempty(self, playbook_path):
        assert os.path.getsize(playbook_path) > 100

    def test_playbook_mentions_kubernetes(self, playbook_path):
        with open(playbook_path, encoding="utf-8") as f:
            content = f.read().lower()
        assert "kubernetes" in content or "eks" in content or "k8s" in content

    def test_playbook_mentions_migration(self, playbook_path):
        with open(playbook_path, encoding="utf-8") as f:
            content = f.read().lower()
        assert "migration" in content or "migrate" in content

    def test_ec2_to_eks_dir_has_files(self):
        path = os.path.join(MIGRATION, "ec2-to-eks")
        files = os.listdir(path)
        assert len(files) > 0, "EC2-to-EKS migration directory should have files"


# ---------------------------------------------------------------------------
# ELK-TO-OBSERVABILITY MIGRATION
# ---------------------------------------------------------------------------

class TestELKToObservabilityMigration:
    """Validate ELK-to-Observability stack migration scripts."""

    @pytest.fixture
    def guide_path(self):
        return os.path.join(MIGRATION, "elk-to-observability", "migration-guide.md")

    def test_elk_migration_directory_exists(self):
        assert os.path.isdir(os.path.join(MIGRATION, "elk-to-observability"))

    def test_migration_guide_exists(self, guide_path):
        assert os.path.exists(guide_path)

    def test_guide_nonempty(self, guide_path):
        assert os.path.getsize(guide_path) > 50

    def test_guide_references_observability(self, guide_path):
        with open(guide_path, encoding="utf-8") as f:
            content = f.read().lower()
        has_obs = any(kw in content for kw in ["loki", "grafana", "mimir", "observability", "prometheus"])
        assert has_obs, "Migration guide should reference new observability stack"

    def test_elk_migration_dir_has_files(self):
        path = os.path.join(MIGRATION, "elk-to-observability")
        files = os.listdir(path)
        assert len(files) > 0


# ---------------------------------------------------------------------------
# TERRAFORM IaC
# ---------------------------------------------------------------------------

class TestTerraformInfrastructure:
    """Validate Terraform IaC configuration for EKS."""

    @pytest.fixture
    def terraform_dir(self):
        return os.path.join(INFRA, "terraform")

    def test_terraform_directory_exists(self, terraform_dir):
        assert os.path.isdir(terraform_dir)

    def test_main_tf_exists(self, terraform_dir):
        assert os.path.exists(os.path.join(terraform_dir, "main.tf"))

    def test_variables_tf_exists(self, terraform_dir):
        assert os.path.exists(os.path.join(terraform_dir, "variables.tf"))

    def test_outputs_tf_exists(self, terraform_dir):
        assert os.path.exists(os.path.join(terraform_dir, "outputs.tf"))

    def test_main_tf_nonempty(self, terraform_dir):
        path = os.path.join(terraform_dir, "main.tf")
        assert os.path.getsize(path) > 100

    def test_main_tf_mentions_eks_or_aws(self, terraform_dir):
        path = os.path.join(terraform_dir, "main.tf")
        with open(path, encoding="utf-8") as f:
            content = f.read().lower()
        has_aws = any(kw in content for kw in ["aws", "eks", "kubernetes", "terraform"])
        assert has_aws, "main.tf should reference AWS/EKS/Terraform resources"

    def test_terraform_uses_variables(self, terraform_dir):
        path = os.path.join(terraform_dir, "variables.tf")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "variable" in content, "variables.tf should define Terraform variables"


# ---------------------------------------------------------------------------
# KUBERNETES MANIFESTS
# ---------------------------------------------------------------------------

class TestKubernetesManifests:
    """Validate Kubernetes manifest files."""

    @pytest.fixture
    def k8s_dir(self):
        return os.path.join(INFRA, "k8s-manifests")

    def test_k8s_manifests_directory_exists(self, k8s_dir):
        assert os.path.isdir(k8s_dir)

    def test_k8s_manifests_nonempty(self, k8s_dir):
        files = os.listdir(k8s_dir)
        assert len(files) > 0, "k8s-manifests directory should contain manifest files"

    def test_sample_app_yaml_exists(self, k8s_dir):
        assert os.path.exists(os.path.join(k8s_dir, "sample-app.yaml"))

    def test_sample_app_yaml_nonempty(self, k8s_dir):
        path = os.path.join(k8s_dir, "sample-app.yaml")
        assert os.path.getsize(path) > 0


# ---------------------------------------------------------------------------
# INFRASTRUCTURE DIRECTORY STRUCTURE (Forter alignment)
# ---------------------------------------------------------------------------

class TestInfrastructureStructure:
    """Validate overall infrastructure directory aligns with Forter SRE requirements."""

    def test_infrastructure_root_exists(self):
        assert os.path.isdir(INFRA)

    def test_helm_charts_directory_exists(self):
        assert os.path.isdir(os.path.join(INFRA, "helm-charts"))

    def test_migration_root_exists(self):
        assert os.path.isdir(MIGRATION)

    def test_project_has_readme(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "README.md"))

    def test_project_has_requirements_txt(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "requirements.txt"))

    def test_all_observability_components_present(self):
        """Forter needs Prometheus, Grafana, Mimir, Loki, OpenTelemetry"""
        obs_dir = os.path.join(PROJECT_ROOT, "observability")
        required = ["prometheus", "grafana", "mimir", "loki", "opentelemetry"]
        for component in required:
            assert os.path.isdir(os.path.join(obs_dir, component)), \
                f"Missing observability component: {component}"

    def test_sre_tools_all_present(self):
        """Forter needs SLO tracking, MTTR reduction, runbook automation"""
        sre_dir = os.path.join(PROJECT_ROOT, "sre-tools")
        required = ["slo-calculator", "mttr-dashboard", "runbook-automation"]
        for tool in required:
            assert os.path.isdir(os.path.join(sre_dir, tool)), \
                f"Missing SRE tool: {tool}"

    def test_migration_both_paths_present(self):
        """Forter requires EC2→K8s and ELK→modern stack migration docs"""
        assert os.path.isdir(os.path.join(MIGRATION, "ec2-to-eks"))
        assert os.path.isdir(os.path.join(MIGRATION, "elk-to-observability"))

    def test_no_init_py_in_tests(self):
        """pytest discovery works without __init__.py in tests/"""
        tests_dir = os.path.join(PROJECT_ROOT, "tests")
        assert not os.path.exists(os.path.join(tests_dir, "__init__.py")), \
            "tests/ must NOT have __init__.py for pytest discovery"

    def test_helm_values_yaml_nonempty(self):
        path = os.path.join(INFRA, "helm-charts", "values.yaml")
        assert os.path.getsize(path) > 100
