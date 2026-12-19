"""Fail closed on an unapproved tag, project version, repository or checkout."""

import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(env, head, project):
    expected = {
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REPOSITORY": "vantang/ComfyUI-mflux-Runner",
        "CONFIRMATION": f"publish-{project['name']}",
        "GITHUB_REF": f"refs/tags/v{project['version']}",
        "GITHUB_SHA": head,
        "APPROVED_SHA": head,
    }
    if not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("Invalid checkout SHA")
    for key, value in expected.items():
        if env.get(key) != value:
            raise ValueError(f"Release guard failed for {key}")


if __name__ == "__main__":
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    verify(os.environ, commit, metadata["project"])
    print("Manual request, version, tag, repository and approved commit agree.")
