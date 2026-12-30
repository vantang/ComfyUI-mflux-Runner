"""Shared by ComfyUI and the isolated worker. No inference imports at startup."""

import json
from pathlib import Path

from .families import MODELS
from .paths import checked, open_regular
from .registry import Registry
from .tasks import CACHE_BYTES

__all__ = ("CACHE_BYTES", "REGISTRY", "read_job")
REGISTRY = Registry(MODELS)


def read_job(directory):
    """Read only the host's private request and its numbered inputs."""
    from .catalog import verify_selection  # Uses the initialized REGISTRY above.

    with open_regular(directory / "job.json") as stream:
        job = json.load(stream)
    verify_selection(job)
    for index, value in enumerate(job["images"]):
        path = directory / f"input-{index}.png"
        if path != Path(value) or checked(directory, path) != path:
            raise ValueError("Invalid private Runner input.")
    return job
