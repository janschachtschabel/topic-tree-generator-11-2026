"""Helm chart checks: versions in sync, lint, and the rendered manifests (Leitfaden Kap. 3 and 4)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from app.version import service_version

CHART = Path(__file__).resolve().parent.parent / "deploy" / "helm" / "topic-tree"
HELM = shutil.which("helm")
needs_helm = pytest.mark.skipif(HELM is None, reason="helm not installed")

# Every switch an environment may turn on (Leitfaden Kap. 4: all on renders Ingress, NetworkPolicy, ServiceMonitor,
# PrometheusRule). The monitoring objects need the Prometheus Operator API, which `helm template` must be told about.
ALL_ON = [
    "--api-versions",
    "monitoring.coreos.com/v1",
    "--set",
    "global.cluster.networkPolicy.enabled=true",
    "--set",
    "global.cluster.pdb.enabled=true",
    "--set",
    "global.metrics.servicemonitor.enabled=true",
    "--set",
    "global.metrics.rules.enabled=true",
    "--set",
    "autoscaling.enabled=true",
    "--set",
    "ingress.enabled=true",
    "--set",
    "ingress.hosts[0]=topic-tree.example.org",
    "--set",
    "config.existingSecret=topic-tree-secrets",
]
ALERTS = {
    "TopicTreeDown",
    "TopicTreeServerErrors",
    "TopicTreeLLMErrors",
    "TopicTreeSlowRequests",
    "TopicTreeDescribeFailures",
}


def test_chart_version_equals_app_and_service_version() -> None:
    chart = yaml.safe_load((CHART / "Chart.yaml").read_text())
    assert chart["name"] == "topic-tree"
    assert chart["version"] == chart["appVersion"] == service_version()


def test_chart_depends_on_the_common_lib() -> None:
    # Leitfaden Kap. 4: names, labels, image prefix and NetworkPolicy come from the edu-sharing Common Lib.
    deps = yaml.safe_load((CHART / "Chart.yaml").read_text())["dependencies"]
    assert deps == [
        {
            "name": "edu_sharing-community-common-lib",
            "repository": "https://artifacts.edu-sharing.com/repository/helm/",
            "version": "1.x.x",
        }
    ]
    for template in (CHART / "templates").glob("*.yaml"):
        text = template.read_text(encoding="utf-8")
        assert "topic-tree.fullname" not in text and "topic-tree.selectorLabels" not in text, template.name
    assert not (CHART / "templates" / "_helpers.tpl").exists()


def test_every_value_is_documented() -> None:
    lines = (CHART / "values.yaml").read_text().splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^[a-zA-Z]\w*:", line):
            assert any("## @param" in previous for previous in lines[max(0, i - 4) : i]), line


def test_values_follow_the_it_deployment_rules() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    g = values["global"]
    assert g["image"]["pullPolicy"] == "Always"
    assert g["cluster"]["networkPolicy"]["enabled"] is False and g["cluster"]["pdb"]["enabled"] is False
    assert g["metrics"]["rules"]["enabled"] is False and g["metrics"]["servicemonitor"]["enabled"] is False
    assert values["nameOverride"] == "topic-tree" and values["image"] == {"name": "topic-tree", "tag": ""}
    assert values["ingress"]["enabled"] is False and values["ingress"]["hosts"] == []
    assert values["networkPolicy"] == {"enabled": None, "clients": ["bildungs-api"], "extraIngress": []}
    rules = values["config"]["metrics"]["rules"]
    assert set(rules) == {"down", "serverErrors", "llmErrors", "slowRequests", "describeFailures"}
    assert all({"enabled", "for", "labels"} <= set(rule) for rule in rules.values())
    assert "httpGet" not in values["livenessProbe"] and "httpGet" not in values["readinessProbe"]
    assert values["config"]["bApiBaseUrl"] == "http://bildungs-api:8080"


def render(*args: str) -> list[dict]:
    out = subprocess.run([HELM, "template", "t", str(CHART), *args], check=True, capture_output=True, text=True)
    return [doc for doc in yaml.safe_load_all(out.stdout) if doc]


def kinds(docs: list[dict]) -> dict[str, dict]:
    return {doc["kind"]: doc for doc in docs}


@needs_helm
def test_helm_lint_strict_passes() -> None:
    for args in ([], ALL_ON[2:]):  # `helm lint` has no --api-versions
        result = subprocess.run(
            [HELM, "lint", "--strict", str(CHART), *args], check=False, capture_output=True, text=True
        )
        assert result.returncode == 0, result.stdout + result.stderr


@needs_helm
def test_default_render_needs_no_values_and_keeps_environment_parts_off() -> None:
    docs = kinds(render())
    assert set(docs) == {"ConfigMap", "Deployment", "Service"}
    pod = docs["Deployment"]["spec"]["template"]["spec"]
    assert pod["automountServiceAccountToken"] is False
    assert pod["terminationGracePeriodSeconds"] >= 290
    container = pod["containers"][0]
    assert container["image"] == f"docker.edu-sharing.com/projects/wlo/topic-tree:{service_version()}"
    assert container["imagePullPolicy"] == "Always"
    assert {p["name"]: p["containerPort"] for p in container["ports"]} == {"api": 8000, "management": 9000}
    assert container["livenessProbe"]["httpGet"] == {"path": "/health", "port": "management"}
    assert container["readinessProbe"]["httpGet"] == {"path": "/health", "port": "api"}
    sc = container["securityContext"]
    assert sc["readOnlyRootFilesystem"] is True and sc["allowPrivilegeEscalation"] is False
    assert sc["capabilities"]["drop"] == ["ALL"]
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert pod["securityContext"]["seccompProfile"]["type"] == "RuntimeDefault"
    assert {"name": "tmp", "mountPath": "/tmp"} in container["volumeMounts"]
    assert container["envFrom"] == [{"configMapRef": {"name": "topic-tree-env"}}]
    template_meta = docs["Deployment"]["spec"]["template"]["metadata"]
    assert template_meta["annotations"]["checksum/configmap-env"]
    env = docs["ConfigMap"]["data"]
    assert env["SERVICE_ID"] == "topic-tree" and env["SERVICE_MODE"] == "bapi" and env["UI_ENABLED"] == "false"
    assert (env["PUBLIC_PORT"], env["INTERNAL_PORT"]) == ("8000", "9000")
    service = docs["Service"]["spec"]
    assert service["type"] == "ClusterIP"
    assert {p["name"]: p["port"] for p in service["ports"]} == {"http-api": 8000, "http-management": 9000}


@needs_helm
def test_selectors_never_carry_the_version() -> None:
    # A version label in a selector would make every upgrade fail (selectors are immutable).
    docs = kinds(render(*ALL_ON))
    selectors = [
        docs["Deployment"]["spec"]["selector"]["matchLabels"],
        docs["Service"]["spec"]["selector"],
        docs["PodDisruptionBudget"]["spec"]["selector"]["matchLabels"],
        docs["ServiceMonitor"]["spec"]["selector"]["matchLabels"],
    ]
    for selector in selectors:
        assert selector and not {"app.kubernetes.io/version", "helm.sh/chart"} & set(selector), selector
    assert selectors[0].items() <= docs["Deployment"]["spec"]["template"]["metadata"]["labels"].items()


@needs_helm
def test_probe_overrides_reach_the_deployment() -> None:
    docs = kinds(render("--set", "readinessProbe.periodSeconds=7", "--set", "livenessProbe.failureThreshold=5"))
    container = docs["Deployment"]["spec"]["template"]["spec"]["containers"][0]
    assert container["readinessProbe"]["periodSeconds"] == 7
    assert container["livenessProbe"]["failureThreshold"] == 5


@needs_helm
def test_image_location_comes_from_global_values() -> None:
    docs = kinds(
        render(
            "--set",
            "global.image.registry=ghcr.io",
            "--set",
            "global.image.repository=janschachtschabel",
            "--set",
            "image.name=topic-tree-generator-11-2026",
            "--set",
            "image.tag=main",
        )
    )
    container = docs["Deployment"]["spec"]["template"]["spec"]["containers"][0]
    assert container["image"] == "ghcr.io/janschachtschabel/topic-tree-generator-11-2026:main"


@needs_helm
def test_optional_parts_render_when_enabled() -> None:
    docs = kinds(render(*ALL_ON))
    assert {"NetworkPolicy", "ServiceMonitor", "PrometheusRule", "HorizontalPodAutoscaler", "Ingress"} <= set(docs)
    assert "replicas" not in docs["Deployment"]["spec"]
    policy = docs["NetworkPolicy"]["spec"]
    assert policy["policyTypes"] == ["Ingress"]
    rendered = yaml.safe_dump(policy)
    assert "bildungs-api" in rendered and "cattle-monitoring-system" in rendered
    assert docs["ServiceMonitor"]["spec"]["endpoints"][0]["port"] == "http-management"
    backend = docs["Ingress"]["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]
    assert backend == {"name": "topic-tree", "port": {"number": 8000}}
    container = docs["Deployment"]["spec"]["template"]["spec"]["containers"][0]
    assert {"secretRef": {"name": "topic-tree-secrets"}} in container["envFrom"]
    rules = [r for g in docs["PrometheusRule"]["spec"]["groups"] for r in g["rules"]]
    assert {r["alert"] for r in rules} == ALERTS
    for rule in rules:
        assert 'namespace="default"' in rule["expr"] and 'service="topic-tree"' in rule["expr"], rule["alert"]
        assert rule["annotations"]["description"] and "betrieb.md#" in rule["annotations"]["runbook_url"]


@needs_helm
def test_monitoring_objects_need_the_operator_api() -> None:
    switches = ["--set", "global.metrics.servicemonitor.enabled=true", "--set", "global.metrics.rules.enabled=true"]
    assert not {"ServiceMonitor", "PrometheusRule"} & set(kinds(render(*switches)))


@needs_helm
def test_a_single_alert_can_be_switched_off() -> None:
    docs = kinds(render(*ALL_ON, "--set", "config.metrics.rules.describeFailures.enabled=false"))
    alerts = {r["alert"] for g in docs["PrometheusRule"]["spec"]["groups"] for r in g["rules"]}
    assert alerts == ALERTS - {"TopicTreeDescribeFailures"}


@needs_helm
def test_down_alert_needs_the_service_monitor() -> None:
    # Review: without a scraped target `absent(up{…})` is true forever.
    docs = kinds(render("--api-versions", "monitoring.coreos.com/v1", "--set", "global.metrics.rules.enabled=true"))
    alerts = {r["alert"] for g in docs["PrometheusRule"]["spec"]["groups"] for r in g["rules"]}
    assert alerts == ALERTS - {"TopicTreeDown"}


@needs_helm
def test_operator_labels_reach_service_monitor_and_rule() -> None:
    # Final audit: kube-prometheus-stack selects by a release label the chart could not set.
    docs = kinds(render(*ALL_ON, "--set", "config.metrics.extraLabels.release=kps"))
    assert docs["ServiceMonitor"]["metadata"]["labels"]["release"] == "kps"
    assert docs["PrometheusRule"]["metadata"]["labels"]["release"] == "kps"


def test_every_alert_has_a_runbook_section_in_both_languages() -> None:
    template = (CHART / "templates" / "prometheusrule.yaml").read_text(encoding="utf-8")
    alerts = re.findall(r"alert: (\w+)", template)
    assert set(alerts) == ALERTS
    for doc in ("de/betrieb.md", "en/operations.md"):
        text = (CHART.parent.parent.parent / "docs" / doc).read_text(encoding="utf-8")
        assert all(f"### `{a}`" in text for a in alerts), doc


def test_gitlab_ci_kubeconform_job_uses_alpine_image_with_shell() -> None:
    # GitLab Runner's Docker executor invokes `sh` inside every job image; bare kubeconform tags are `FROM scratch`.
    gitlab_ci = yaml.safe_load((CHART.parents[2] / ".gitlab-ci.yml").read_text(encoding="utf-8"))
    image = gitlab_ci["kubeconform"]["image"]
    image_name = image["name"] if isinstance(image, dict) else image
    assert image_name.startswith("ghcr.io/yannh/kubeconform:") and image_name.endswith("-alpine"), image_name


def test_large_integer_values_are_rendered_without_float_notation() -> None:
    # Audit 2026-11-26: Helm reads numbers as float64, so `| quote` turned 10485760 into "1.048576e+07",
    # which Settings cannot parse; `int64` first keeps the plain digits.
    template = (CHART / "templates" / "configmap-env.yaml").read_text(encoding="utf-8")
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))["config"]
    large = [name for name, value in values.items() if isinstance(value, int) and value >= 1_000_000]
    assert large
    for name in large:
        assert f".Values.config.{name} | int64 | quote" in template


PRESETS_DIR = "/etc/topic-tree/presets"
OWN_PRESETS = [
    "--set-json",
    'config.presets={"pflege":{"name":"Pflege","hints":{"context":"Fortbildung Pflege"},"shape":{"depth":2}}}',
]


@needs_helm
def test_without_own_presets_the_service_uses_its_bundled_ones() -> None:
    configmaps = [doc for doc in render() if doc["kind"] == "ConfigMap"]
    assert [doc["metadata"]["name"] for doc in configmaps] == ["topic-tree-env"]
    env = configmaps[0]["data"]
    assert "PRESETS_DIR" not in env
    assert env["AUTO_METADATA_DEFAULT_VOCAB"] == "oeh"


@needs_helm
def test_own_presets_become_a_mounted_configmap_the_service_can_load(tmp_path: Path) -> None:
    from app.presets import load_presets

    docs = render(*OWN_PRESETS)
    configmaps = {doc["metadata"]["name"]: doc["data"] for doc in docs if doc["kind"] == "ConfigMap"}
    assert set(configmaps["topic-tree-presets"]) == {"pflege.json"}
    for name, text in configmaps["topic-tree-presets"].items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    preset = load_presets(tmp_path)["pflege"]  # the same check the service runs at start
    assert preset.shape is not None and preset.shape.depth == 2
    assert configmaps["topic-tree-env"]["PRESETS_DIR"] == PRESETS_DIR
    deployment = kinds(docs)["Deployment"]["spec"]["template"]
    pod = deployment["spec"]
    assert {"name": "presets", "mountPath": PRESETS_DIR, "readOnly": True} in pod["containers"][0]["volumeMounts"]
    assert {"name": "presets", "configMap": {"name": "topic-tree-presets"}} in pod["volumes"]
    assert deployment["metadata"]["annotations"]["checksum/configmap-presets"]
