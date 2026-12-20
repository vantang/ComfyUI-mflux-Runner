"""Prompt-based generation and ordered reference editing. No native imports."""

from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType
from typing import ClassVar

from .options import adapter_args, check_adapters, check_seed, model_args, number


@dataclass(frozen=True)
class PromptCommand:
    name: str
    load_cli: Callable[[], ModuleType]
    guidance: float | None = 1.0
    scheduler: str | None = None
    dynamic_lora: bool = True
    size_multiple: int = 16
    min_size: int = 64
    min_steps: int = 1
    # None for guidance means "let the CLI choose". Some models ignore the knob entirely.
    allow_guidance: bool = True
    fixed_guidance: bool = False
    negative: bool = False
    negative_above_one: bool = False
    fixed_steps: int | None = None
    auto_steps: bool = True
    allow_blank: bool = False

    def validate(self, job, image_count, default_steps):
        if not self.allow_blank and not job["prompt"].strip():
            raise ValueError("Enter a non-empty prompt.")
        if job["prompt"] == "-":
            raise ValueError("Standard input is unavailable. Enter the prompt directly.")
        for dim in ("width", "height"):
            value = number(job[dim], dim.title(), self.min_size, 2048, integer=True)
            if value % self.size_multiple:
                raise ValueError(f"Width and height must be multiples of {self.size_multiple}.")
        steps = number(job["steps"], "Steps", 0 if self.auto_steps else 1, 150, integer=True)
        if self.fixed_steps and steps not in (0, self.fixed_steps):
            raise ValueError(f"This preset runs at exactly {self.fixed_steps} steps. Choose 0 for auto.")
        check_seed(job)
        check_adapters(job, self.dynamic_lora)
        guidance = job.get("guidance")
        if guidance is not None:
            if not self.allow_guidance or (self.fixed_guidance and guidance != self.guidance):
                raise ValueError("This task uses fixed guidance. Choose automatic guidance.")
            number(guidance, "Guidance", 0, 100)
        if job.get("negative_prompt"):
            if not self.negative:
                raise ValueError("This task has no negative prompt. Clear the negative prompt.")
            effective = self.guidance if guidance is None else guidance
            if self.negative_above_one and effective is not None and effective <= 1:
                raise ValueError("Negative prompts require guidance above 1.")
            if effective == 1:
                raise ValueError("Negative prompts require guidance other than 1.")
        resolved = steps or self.fixed_steps or default_steps
        return number(resolved, "Steps", self.min_steps, 150, integer=True)

    def arguments(self, job):
        args = model_args(self.name, job)
        if job["prompt"] or not self.allow_blank:
            args.append("--prompt=" + job["prompt"])
        if job.get("negative_prompt"):
            args.append("--negative-prompt=" + job["negative_prompt"])
        guidance = self.guidance if job.get("guidance") is None else job["guidance"]
        if self.allow_guidance and guidance is not None:
            args.extend(["--guidance", str(guidance)])
        if self.scheduler is not None:
            args.extend(["--scheduler", self.scheduler])
        for key in ("width", "height", "steps", "seed"):
            if key == "steps" and self.fixed_steps:
                continue
            args.extend(["--" + key, str(job[key])])
        return [*args, *adapter_args(job)]


@dataclass(frozen=True)
class Generate(PromptCommand):
    task: ClassVar[str] = "generate"
    img2img: bool = True

    def validate(self, job, image_count, default_steps):
        if image_count and not self.img2img:
            raise ValueError("This model accepts only a prompt.")
        if image_count > 1:
            raise ValueError("A second reference requires Edit.")
        if image_count and "image_strength" not in job:
            raise ValueError("Image strength is required with a source image.")
        number(job.get("image_strength", 0), "Image strength", 0, 1)
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        args = super().arguments(job)
        if job["images"]:
            args.extend(["--image", job["images"][0], str(job["image_strength"])])
        return args


@dataclass(frozen=True)
class Edit(PromptCommand):
    task: ClassVar[str] = "edit"
    max_images: int = 2
    mask_flag: str | None = None
    mask_single: bool = True
    denoise: bool = False
    auto_mask: bool = False
    rgba: ClassVar[bool] = False
    reference_budget: ClassVar[bool] = False

    def validate(self, job, image_count, default_steps):
        if job.get("has_alpha") and not self.rgba:
            raise ValueError("RGBA references require Qwen 2.1 Edit. Use RGB for this task.")
        if job.get("reference_resolution") and not self.reference_budget:
            raise ValueError("Leave reference resolution at 0 except for Qwen 2.1 Edit.")
        mask = job.get("has_mask", False)
        if type(mask) is not bool or (mask and not self.mask_flag):
            raise ValueError("This edit does not accept a mask.")
        count = image_count - int(mask)
        if not 1 <= count <= self.max_images:
            raise ValueError(
                f"Edit requires a source image and at most {self.max_images} images in total."
            )
        if mask and self.mask_single and count != 1:
            raise ValueError("This mask requires exactly one source image.")
        if job.get("auto_mask"):
            if not self.auto_mask or mask or not job["auto_mask"].strip():
                raise ValueError("Use automatic masking only on Qwen 2.1, without an explicit mask.")
        strength = number(job.get("denoise", 1), "Denoise", 0, 1)
        if not strength or (not self.denoise and strength != 1):
            raise ValueError("Denoise must be positive. Leave it at 1 except for Kontext or Qwen 2.1.")
        return super().validate(job, image_count, default_steps)

    def image_args(self, job, refs):
        return ["--image-paths", *refs]

    def arguments(self, job):
        paths = job["images"]
        masked = job.get("has_mask")
        refs = paths[:-1] if masked else paths
        args = [*super().arguments(job), *self.image_args(job, refs)]
        if masked:
            args.extend([self.mask_flag, paths[-1]])
        return args
