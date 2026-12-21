"""api-staging runs on one instance while the OCR preview lives in process memory
(specs/system/architecture.md "Environments", staging row · specs/features/check/
storage-image-store.md §2.5 item 1 · AC-15). Named after the system spec and section, as root
CLAUDE.md asks for infrastructure tests with no requirement ID (self-review #198).

Temporary for the demo of Friday 11 Dec: the follow-up keeps the preview in the database, and
then this test changes with the spec. Both deploy paths must agree (infra/README.md).
"""

import re

import yaml

from app.settings import _REPO_ROOT

CLOUDBUILD = _REPO_ROOT / "infra" / "cloudbuild.yaml"
DEPLOY_SCRIPT = _REPO_ROOT / "infra" / "deploy-staging.ps1"


def _cloudbuild_values() -> list[str]:
    steps = yaml.safe_load(CLOUDBUILD.read_text(encoding="utf-8"))["steps"]
    args = [str(a) for step in steps for a in step.get("args", [])]
    return [a.split("=", 1)[1] for a in args if a.startswith("--max-instances=")]


def _script_values() -> list[str]:
    text = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    return re.findall(r"--max-instances[= ]\"?(\d+)", text)


def test_architecture_environments_staging_cloud_build_deploys_one_instance() -> None:
    assert _cloudbuild_values() == ["1"]


def test_architecture_environments_staging_manual_script_deploys_one_instance() -> None:
    assert _script_values() == ["1"]
