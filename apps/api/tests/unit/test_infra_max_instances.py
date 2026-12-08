"""api-staging runs on one instance while the OCR preview lives in process memory
(specs/features/check/storage-image-store.md §2.5 item 1 · AC-15).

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


def test_storage_image_store_s2_5_cloud_build_deploys_one_instance() -> None:
    assert _cloudbuild_values() == ["1"]


def test_storage_image_store_s2_5_the_manual_script_deploys_one_instance() -> None:
    assert _script_values() == ["1"]
