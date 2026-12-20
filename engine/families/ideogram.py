"""Native Ideogram presets own their complete timestep and guidance schedules."""

from dataclasses import dataclass

from ..exports import BITS, IndexedExport
from ..registry import Model
from ..tasks.generation import Generate

PRESETS = {12: "V4_TURBO_12", 20: "V4_DEFAULT_20", 48: "V4_QUALITY_48"}


def _generate():
    from mflux.models.ideogram4.cli import ideogram4_generate

    return ideogram4_generate


@dataclass(frozen=True)
class Preset(Generate):
    def validate(self, job, image_count, default_steps):
        steps = super().validate(job, image_count, default_steps)
        if steps not in PRESETS:
            raise ValueError("Ideogram 4 presets use 12, 20 or 48 steps. Use 0 for the default.")
        return steps

    def arguments(self, job):
        args = super().arguments(job)
        offset = args.index("--steps")
        args[offset:offset + 2] = ["--preset", PRESETS[job["steps"]]]
        return args


LAYOUT = IndexedExport(bits=(*BITS, 0), components=("transformer", "unconditional_transformer", "text_encoder", "vae"))
COMMAND = Preset("mflux-generate-ideogram4", _generate, allow_guidance=False, img2img=False, min_size=256)
MODELS = (Model("ideogram-4-fp8", "Ideogram 4 FP8", "^ideogram-?4-fp8$", 20, (COMMAND,), LAYOUT),)
