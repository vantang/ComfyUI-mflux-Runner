import math
from dataclasses import dataclass, replace

import folder_paths
import nodes
import numpy as np
import torch
from comfy.utils import ProgressBar
from comfy_api.latest import ComfyExtension, io
from PIL import Image

from . import catalog
from .runner import run
from .runtime import runtime_error

Pipeline = io.Custom("MFLUX_RUNNER_Q8")
CATEGORY = "mflux Runner"


@dataclass(frozen=True)
class Config:
    model: str
    lora: str = ""
    scale: float = 0.4


def choices(kind):
    return catalog.choices(folder_paths, kind)


def menu(kind):
    return list(choices(kind)) or [catalog.MISSING[kind]]


def validate_choice(kind, key):
    if error := runtime_error():
        return error
    try:
        catalog.select(folder_paths, kind, key)
    except ValueError as exc:
        return str(exc)
    return True


class Local(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerKleinQ8",
            display_name="Klein 4B · Local Q8",
            category=CATEGORY,
            description="Select a local mflux FLUX.2 Klein 4B Q8 export. No model downloads.",
            inputs=[io.Combo.Input("model", options=menu("mlx"), tooltip="Place the full Q8 folder in models/mlx.")],
            outputs=[Pipeline.Output()],
        )

    @classmethod
    def validate_inputs(cls, model):
        return validate_choice("mlx", model)

    @classmethod
    def execute(cls, model):
        return io.NodeOutput(Config(catalog.select(folder_paths, "mlx", model)))


class Adapter(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerDynamicLoRA",
            display_name="Klein · Dynamic LoRA",
            description="Apply one compatible local LoRA dynamically. Connect Local Q8 directly to skip it.",
            category=CATEGORY,
            inputs=[
                Pipeline.Input("pipeline"),
                io.Combo.Input("lora", options=menu("loras")),
                io.Float.Input("scale", default=0.4, min=-2, max=2, step=0.01),
            ],
            outputs=[Pipeline.Output()],
        )

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")

    @classmethod
    def validate_inputs(cls, lora):
        return validate_choice("loras", lora)

    @classmethod
    def execute(cls, pipeline, lora, scale):
        if not math.isfinite(scale) or not -2 <= scale <= 2:
            raise ValueError("LoRA strength must be finite and between -2 and 2")
        if pipeline.lora:
            raise ValueError("Only one LoRA is supported")
        return io.NodeOutput(
            replace(pipeline, lora=catalog.select(folder_paths, "loras", lora), scale=scale)
        )


class Generate(io.ComfyNode):
    edit = False

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerEdit" if cls.edit else "RunnerGenerate",
            display_name="Klein · Edit" if cls.edit else "Klein · Generate",
            description=(
                "Edit one RGB image with an optional second reference."
                if cls.edit else "Generate from text or one RGB image. Use dimensions divisible by 16."
            ),
            category=CATEGORY,
            inputs=[
                Pipeline.Input("pipeline"),
                io.String.Input("prompt", multiline=True),
                *[
                    io.Int.Input(k, default=1024, min=64, max=2048, step=16)
                    for k in ("width", "height")
                ],
                io.Int.Input("steps", default=4, min=1, max=50),
                io.Int.Input("seed", default=20261217, min=0, max=2**32 - 1),
                *(
                    [
                        io.Image.Input("image"),
                        io.Image.Input("reference", optional=True),
                    ]
                    if cls.edit
                    else [
                        io.Float.Input(
                            "image_strength", default=0.3, min=0, max=1, step=0.01
                        ),
                        io.Image.Input("image", optional=True),
                    ]
                ),
            ],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")

    @classmethod
    def execute(
        cls,
        pipeline,
        prompt,
        width,
        height,
        steps,
        seed,
        image=None,
        image_strength=0.3,
        reference=None,
    ):
        if error := runtime_error():
            raise RuntimeError(error)
        if not isinstance(pipeline, Config):
            raise ValueError("Connect a Runner Local Q8 pipeline.")
        if not prompt.strip():
            raise ValueError("Enter a non-empty prompt.")
        if any(n % 16 or not 64 <= n <= 2048 for n in (width, height)):
            raise ValueError("Width and height must be multiples of 16 between 64 and 2048.")
        if not 1 <= steps <= 50 or not 0 <= seed < 2**32:
            raise ValueError("Steps or seed outside the supported range.")
        if not 0 <= image_strength <= 1:
            raise ValueError("Image strength must be between 0 and 1.")
        if cls.edit and image is None:
            raise ValueError("Edit requires a source image.")
        if not cls.edit and reference is not None:
            raise ValueError("A second reference requires Edit.")
        bar = ProgressBar(steps + 2)
        refs = []
        for tensor in (image, reference):
            if tensor is None:
                continue
            if tensor.ndim != 4 or tensor.shape[0] != 1 or tensor.shape[-1] != 3:
                raise ValueError("Use one RGB image per input")
            refs.append(
                Image.fromarray(
                    (tensor[0].detach().cpu().numpy() * 255)
                    .round()
                    .clip(0, 255)
                    .astype(np.uint8)
                )
            )
        image = run(
            dict(
                vars(pipeline),
                edit=cls.edit,
                image_strength=image_strength,
                prompt=prompt,
                width=width,
                height=height,
                steps=steps,
                seed=seed,
            ),
            nodes.before_node_execution,
            bar.update_absolute,
            refs,
        )
        return io.NodeOutput(
            torch.from_numpy(np.array(image, dtype=np.float32) / 255).unsqueeze(0)
        )


class Edit(Generate):
    edit = True


class Extension(ComfyExtension):
    async def get_node_list(self):
        return [Local, Adapter, Generate, Edit]


async def comfy_entrypoint():
    return Extension()
