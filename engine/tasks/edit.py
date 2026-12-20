"""Model-specific edit semantics layered on top of the reference contract."""

import json
from dataclasses import dataclass
from typing import ClassVar

from .generation import Edit, PromptCommand
from .options import number


@dataclass(frozen=True)
class FiboEdit(Edit):
    max_images: int = 1
    dynamic_lora: bool = False
    mask_flag: str = "--mask-path"
    guidance: float | None = None
    negative: bool = True

    def image_args(self, job, refs):
        return ["--image-path", refs[0]]

    def instruction(self, text):
        # The native fallback for non-JSON input would instantiate FIBO-vlm.
        if not text.strip() and self.allow_blank:
            return ""  # FIBO Edit RMBG supplies its own JSON default.
        if text.lstrip().startswith(("{", "[")):
            try:
                obj = json.loads(text)
            except (ValueError, RecursionError) as exc:
                raise ValueError("Invalid FIBO JSON edit instruction.") from exc
            if not isinstance(obj, dict) or not obj.get("edit_instruction"):
                raise ValueError("FIBO Edit JSON needs edit_instruction.")
            return text
        return json.dumps({"edit_instruction": text}, ensure_ascii=False)

    def validate(self, job, image_count, default_steps):
        self.instruction(job["prompt"])
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        return super().arguments(dict(job, prompt=self.instruction(job["prompt"])))


@dataclass(frozen=True)
class QwenEdit(Edit):
    size_multiple: int = 32
    min_steps: int = 2
    max_images: int = 10
    mask_flag: str = "--mask-image"
    mask_single: bool = False
    denoise: bool = True
    auto_mask: bool = True
    negative: bool = True
    negative_above_one: bool = True
    rgba: ClassVar[bool] = True
    reference_budget: ClassVar[bool] = True
    required_files: ClassVar = ("vae/config.json", "transformer/config.json", "text_encoder/config.json")

    def validate(self, job, image_count, default_steps):
        steps = super().validate(job, image_count, default_steps)
        if job.get("guidance") is not None and job["guidance"] < 1:
            raise ValueError("Qwen 2.1 Edit requires guidance of at least 1.")
        budget = number(job.get("reference_resolution", 0), "Reference resolution", 0, 2048, integer=True)
        if budget % 32:
            raise ValueError("Qwen 2.1 reference resolution must be a multiple of 32.")
        return steps

    def image_args(self, job, refs):
        args = super().image_args(job, refs)
        if job.get("auto_mask"):
            args.append("--auto-mask=" + job["auto_mask"])
        if job.get("reference_resolution"):
            args.extend(["--output-resolution", str(job["reference_resolution"])])
        return [*args, "--strength", str(job.get("denoise", 1))]


@dataclass(frozen=True)
class Fill(PromptCommand):
    task: ClassVar[str] = "fill"
    guidance: float | None = None

    def validate(self, job, image_count, default_steps):
        if image_count != 2:
            raise ValueError("Fill requires a source image and a mask.")
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        source, mask = job["images"]
        return [*super().arguments(job), "--image-path", source, "--masked-image-path", mask]
