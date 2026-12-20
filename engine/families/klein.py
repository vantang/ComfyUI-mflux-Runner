"""FLUX.2 Klein. Keep the v0.1.0 4B settings, including explicit guidance=1."""

from ..registry import Model
from ..tasks.generation import Edit, Generate


def _generate():
    from mflux.models.flux2.cli import flux2_generate

    return flux2_generate


def _edit():
    from mflux.models.flux2.cli import flux2_edit_generate

    return flux2_edit_generate


def _commands(base=False):
    return (
        Generate("mflux-generate-flux2", _generate, fixed_guidance=not base),
        Edit("mflux-generate-flux2-edit", _edit, fixed_guidance=not base),
    )


COMMANDS = _commands()
BASE = _commands(base=True)
KLEIN_4B = Model("flux2-klein-4b", "Klein 4B", r"(?:flux-?2-)?klein-?4b", 4, COMMANDS)
KLEIN_9B = Model("flux2-klein-9b", "Klein 9B", r"(?:flux-?2-)?klein-?9b", 4, COMMANDS)
MODELS = (
    KLEIN_4B, KLEIN_9B,
    Model("flux2-klein-base-4b", "Klein Base 4B", r"(?:flux-?2-)?klein-base-4b", 50, BASE),
    Model("flux2-klein-base-9b", "Klein Base 9B", r"(?:flux-?2-)?klein-base-9b", 50, BASE),
    Model("flux2-klein-9b-kv", "Klein 9B KV", r"(?:flux-?2-)?klein-9b-kv", 4, COMMANDS),
)
