"""FLUX.1 conditional checkpoints share the Dev/Schnell text encoders."""

from dataclasses import replace

from ..registry import Model
from ..tasks.control import Canny, ControlUpscale
from ..tasks.depth import Depth
from .flux import LAYOUT


def _canny():
    from mflux.models.flux.cli import flux_generate_controlnet

    return flux_generate_controlnet


def _depth():
    from mflux.models.flux.cli import flux_generate_depth

    return flux_generate_depth


def _upscale():
    from mflux.models.flux.cli import flux_upscale

    return flux_upscale


CONTROL = replace(LAYOUT, components=(*LAYOUT.components, "transformer_controlnet"))
MODELS = (
    Model("dev-depth", "FLUX.1 Depth", "^flux-?1-depth-dev$", 25,
          (Depth("mflux-generate-depth", _depth),), LAYOUT),
    Model("dev-controlnet-canny", "Dev Canny", "^flux-?1-dev-controlnet-canny$", 25,
          (Canny("mflux-generate-controlnet", _canny),), CONTROL),
    Model("schnell-controlnet-canny", "Schnell Canny", "^flux-?1-schnell-controlnet-canny$", 4,
          (Canny("mflux-generate-controlnet", _canny, allow_guidance=False),), CONTROL),
    Model("dev-controlnet-upscaler", "FLUX.1 Upscaler", "^flux-?1-dev-controlnet-upscaler$", 25,
          (ControlUpscale("mflux-upscale-controlnet", _upscale),), CONTROL),
)
