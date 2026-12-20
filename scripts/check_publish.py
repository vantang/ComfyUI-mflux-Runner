"""Fail closed on an unapproved tag, project version, repository or checkout."""

import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "vantang/ComfyUI-mflux-Runner"
RELEASE = "release-mflux-runner"
MAIN = "refs/heads/main"


def verify(env, head, project, *, github=False):
    if project["name"] != "mflux-runner" or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", project["version"]):
        raise ValueError("Expected a stable Runner release")
    allowed = {"preview", RELEASE} if github else {"publish-mflux-runner"}
    if env.get("CONFIRMATION") not in allowed:
        raise ValueError("Release guard failed for CONFIRMATION")
    main_preview = github and env.get("CONFIRMATION") == "preview" and env.get("GITHUB_REF") == MAIN
    expected = {
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REF": MAIN if main_preview else f"refs/tags/v{project['version']}",
        "GITHUB_SHA": head,
        "APPROVED_SHA": head,
    }
    if not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("Invalid checkout SHA")
    for key, value in expected.items():
        if env.get(key) != value:
            raise ValueError(f"Release guard failed for {key}")


def verify_checkout(*, github=False):
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    verify(os.environ, commit, metadata["project"], github=github)
    print("Manual request, version, ref, repository and approved commit agree.")
    return "v" + metadata["project"]["version"], commit


if __name__ == "__main__":
    verify_checkout()
