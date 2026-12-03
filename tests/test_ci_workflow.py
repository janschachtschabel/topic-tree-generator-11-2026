"""Release guarantees of the GitHub Actions workflow."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"


def _workflow() -> dict:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    data["on"] = data.pop(True, data.get("on"))  # YAML 1.1 reads the key `on` as True
    return data


def test_a_release_tag_can_be_published_by_hand() -> None:
    # Regression: the v2.0.0 tag never triggered a push run, and nothing could publish it afterwards.
    data = _workflow()
    assert "workflow_dispatch" in data["on"]
    assert "workflow_dispatch" in data["jobs"]["publish"]["if"]


def test_release_tags_never_move_latest_and_never_overwrite_a_version() -> None:
    steps = _workflow()["jobs"]["publish"]["steps"]
    meta = next(s for s in steps if s.get("id") == "meta")
    assert "latest=false" in meta["with"]["flavor"]
    names = [s.get("name", "") for s in steps]
    assert names.index("Publish each release version only once") < names.index(
        "Package and push Helm chart to GHCR OCI on release tags"
    )


def test_the_lock_file_is_checked_against_pyproject() -> None:
    runs = [s.get("run", "") for s in _workflow()["jobs"]["test"]["steps"]]
    assert "uv lock --check" in runs


def test_a_partial_publish_can_be_completed_and_the_audit_only_reports() -> None:
    # Review: the image check stopped every re-run after a failed chart push; the chart check ran logged out.
    data = _workflow()
    steps = {s.get("name") or s.get("uses"): s for s in data["jobs"]["publish"]["steps"]}
    once = steps["Publish each release version only once"]
    assert "helm registry login" in once["run"].split("helm show chart")[0]
    assert "steps.once.outputs.image" in steps["docker/build-push-action@v7"]["if"]
    assert "steps.once.outputs.chart" in steps["Package and push Helm chart to GHCR OCI on release tags"]["if"]
    assert data["jobs"]["audit"]["continue-on-error"] is True


def test_alert_rules_are_unit_tested_with_promtool() -> None:
    # Open Soll from the audits: CI only ran `promtool check rules`.
    steps = _workflow()["jobs"]["test"]["steps"]
    script = next(s["run"] for s in steps if "promtool" in s.get("run", ""))
    assert "test rules topic-tree.test.yml" in script
    assert (WORKFLOW.parents[2] / "tests" / "alerts" / "topic-tree.test.yml").exists()


GITLAB_CI = WORKFLOW.parents[2] / ".gitlab-ci.yml"


def _gitlab() -> dict:
    return yaml.safe_load(GITLAB_CI.read_text(encoding="utf-8"))


def test_images_carry_branch_slug_or_semver_but_never_latest() -> None:
    # Leitfaden Kap. 4 (IT-Vorgaben 02.12.2026): branch tag $CI_COMMIT_REF_SLUG, release X.Y.Z, no latest, no SHA.
    meta = next(s for s in _workflow()["jobs"]["publish"]["steps"] if s.get("id") == "meta")
    assert "type=ref,event=branch" in meta["with"]["tags"]
    assert "latest" not in meta["with"]["tags"]
    gitlab = _gitlab()
    branch = gitlab["image branch"]
    assert '"$IMAGE:$CI_COMMIT_REF_SLUG"' in " ".join(branch["script"])
    assert branch["rules"] == [{"if": "$CI_COMMIT_BRANCH"}]
    assert ":latest" not in GITLAB_CI.read_text(encoding="utf-8")
    chart_branch = " ".join(gitlab["chart branch"]["before_script"])
    assert 'CHART_VERSION="0.0.0-$CI_COMMIT_REF_SLUG"' in chart_branch


def test_gitlab_pipeline_includes_nothing_the_project_cannot_read() -> None:
    # Regression: pipeline #204396 on v2 was "yaml invalid" because the delete-pod component is not readable
    # for this project. It stays prepared as a comment until T6 grants access and names agent and namespace.
    gitlab = _gitlab()
    assert "include" not in gitlab and "deploy-k8s-staging" not in gitlab
    text = GITLAB_CI.read_text(encoding="utf-8")
    assert "#   - component: ${CI_SERVER_FQDN}/edu-sharing/ci-cd-components/kubernetes/delete-pod@main" in text
    assert '#       pod-name: "^topic-tree-[0-9a-f]+-[0-9a-z]+$"' in text
    assert gitlab["workflow"]["auto_cancel"]["on_new_commit"] == "interruptible"


def test_ci_fetches_the_common_lib_before_using_the_chart() -> None:
    runs = [s.get("run", "") for s in _workflow()["jobs"]["test"]["steps"]]
    assert runs.index("helm dependency update deploy/helm/topic-tree") < runs.index("uv run pytest -q")
    publish = next(
        s["run"] for s in _workflow()["jobs"]["publish"]["steps"] if s.get("name", "").startswith("Package and push")
    )
    assert publish.index("helm dependency update") < publish.index("helm package")
    assert 'helm dependency update "$CHART"' in _gitlab()[".helm"]["before_script"]


def test_gitlab_releases_take_their_version_from_the_tag() -> None:
    # GitLab numbers its releases on its own (e.g. v0.5.0 built from GitHub 3.0.0): image and chart take the
    # version from the tag, not from pyproject.toml.
    gitlab = _gitlab()
    image = " ".join(gitlab["image release"]["script"])
    chart = " ".join(gitlab["chart release"]["before_script"])
    for script in (image, chart):
        assert 'VERSION="${CI_COMMIT_TAG#v}"' in script
        assert "pyproject.toml" not in script
    assert '"$IMAGE:$VERSION"' in image
    assert 'CHART_VERSION="$VERSION" APP_VERSION="$VERSION"' in chart
    # GitLab's own tags have no "v" (0.3.0, 0.4.0); both spellings start a release.
    for job in ("image release", "chart release"):
        assert gitlab[job]["rules"] == [{"if": r"$CI_COMMIT_TAG =~ /^v?\d+\.\d+\.\d+$/"}]
