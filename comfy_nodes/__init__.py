"""ComfyUI sockets carry immutable local configuration, never models."""

from dataclasses import dataclass

from comfy_api.latest import io

# The socket ID is embedded in v0.1.0 graphs. Actual precision comes from the export.
Pipeline = io.Custom("MFLUX_RUNNER_Q8")
CATEGORY = "mflux Runner"


@dataclass(frozen=True)
class Config:
    model: str
    base_model: str
    bits: int
    adapters: tuple[tuple[str, float], ...] = ()
