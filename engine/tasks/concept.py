"""FLUX.1 concept attention. The output contract includes the native heatmap."""

from dataclasses import dataclass
from typing import ClassVar

from .generation import PromptCommand
from .options import number


def indices(text, end, label):
    if not text.strip():
        return []
    parts = [part.strip() for part in text.split(",")]
    if any(not s.isascii() or not s.isdigit() or len(s) > 3 for s in parts):
        raise ValueError(f"Use comma-separated nonnegative integers for {label}.")
    result = list(map(int, parts))
    if len(set(result)) != len(result) or max(result) >= end:
        raise ValueError(f"Use unique {label} from 0 through {end - 1}.")
    return result


@dataclass(frozen=True)
class Concept(PromptCommand):
    task: ClassVar[str] = "concept"
    guidance: float | None = None

    def validate(self, job, image_count, default_steps):
        steps = super().validate(job, image_count, default_steps)
        if not job["concept"].strip():
            raise ValueError("Enter a concept to visualize.")
        if self.task == "concept_image":
            if image_count != 1:
                raise ValueError("Analyzing an existing image requires one source.")
        elif image_count > 1:
            raise ValueError("Supply at most one starting image.")
        indices(job["layers"], 19, "layer indices")
        indices(job["timesteps"], self.active_steps(job, steps, image_count), "timestep indices")
        return steps

    def active_steps(self, job, steps, image_count):
        if image_count and self.task == "concept":
            value = number(job["image_strength"], "Image strength", 0, 1)
            if value:
                remaining = steps - max(1, int(steps * value))
                if remaining < 1:
                    raise ValueError("Leave at least one active step for a heatmap.")
                return remaining
        return steps

    def arguments(self, job):
        args = [*super().arguments(job), "--concept=" + job["concept"]]
        active = self.active_steps(job, job["steps"], len(job["images"]))
        for key, limit, flag in (
            ("layers", 19, "--heatmap-layer-indices"),
            ("timesteps", active, "--heatmap-timesteps"),
        ):
            values = indices(job[key], limit, key)
            # Native defaults select the entire schedule. An img2img start
            # records attention for only the denoising steps that ran.
            if key == "timesteps" and not values and active < job["steps"]:
                values = list(range(active))
            if values:
                args.extend([flag, *map(str, values)])
        if self.task == "concept_image":
            args.extend(["--input-image-path", job["images"][0]])
        elif job["images"]:
            args.extend(["--image", job["images"][0], str(job["image_strength"])])
        return args


@dataclass(frozen=True)
class Analyze(Concept):
    task: ClassVar[str] = "concept_image"
