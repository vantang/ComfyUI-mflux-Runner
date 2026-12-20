"""Model discovery and dynamic adapter chaining for ComfyUI."""

import math
from dataclasses import replace
from pathlib import Path

import folder_paths
from comfy_api.latest import io

from .. import runtime
from ..engine import catalog
from ..engine.adapters import check_dynamic_lora
from . import CATEGORY, Config, Pipeline

NO_LORA = "[none]"


def choices(kind):
    return catalog.choices(folder_paths, kind)


def model_input(kind, tooltip):
    # The canvas picks the first option implicitly. Manager needs it declared.
    options = list(choices(kind)) or [catalog.MISSING[kind]]
    return io.Combo.Input("model", options=options, default=options[0], tooltip=tooltip)


def validate_choice(kind, key):
    if error := runtime.runtime_error():
        return error
    try:
        catalog.select(folder_paths, kind, key)
    except ValueError as exc:
        return str(exc)
    return True


class _ModelSource:
    @classmethod
    def validate_inputs(cls, model):
        return validate_choice(cls.kind, model)

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")

    @classmethod
    def execute(cls, model):
        path = catalog.lookup(folder_paths, cls.kind, model)
        base, bits = catalog.validate_model(Path(path), cls.kind)
        return io.NodeOutput(Config(path, base, bits))


class Local(_ModelSource, io.ComfyNode):
    kind = "mlx"

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerKleinQ8",
            display_name="Klein 4B · Local Q8",
            category=CATEGORY,
            description="Select a local mflux FLUX.2 Klein 4B Q8 export. No model downloads.",
            inputs=[model_input(cls.kind, "Place the full Q8 folder in models/mlx.")],
            outputs=[Pipeline.Output()],
        )


class LocalModel(_ModelSource, io.ComfyNode):
    kind = "models"

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerLocalModel",
            display_name="Local Model · mflux",
            category=CATEGORY,
            description="Local mflux exports or a native Lens bundle. Keep the stored precision. No downloads.",
            inputs=[model_input(cls.kind, "Local folder in models/mlx.")],
            outputs=[Pipeline.Output()],
        )


class Adapter(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerDynamicLoRA",
            display_name="Dynamic LoRA",
            description="Select a compatible local LoRA or [none]. Chain nodes to apply multiple LoRAs in order.",
            category=CATEGORY,
            inputs=[
                Pipeline.Input("pipeline"),
                io.Combo.Input("lora", options=[NO_LORA, *choices("loras")], default=NO_LORA),
                io.Float.Input("scale", default=0.4, min=-2, max=2, step=0.01),
            ],
            outputs=[Pipeline.Output()],
        )

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")

    @classmethod
    def validate_inputs(cls, lora):
        if lora == NO_LORA:
            return True
        return validate_choice("loras", lora)

    @classmethod
    def execute(cls, pipeline, lora, scale):
        if not isinstance(pipeline, Config):
            raise ValueError("Connect a Runner model.")
        if lora == NO_LORA:
            return io.NodeOutput(pipeline)
        if not math.isfinite(scale) or not -2 <= scale <= 2:
            raise ValueError("LoRA strength must be finite and between -2 and 2")
        path = catalog.select(folder_paths, "loras", lora)
        check_dynamic_lora(pipeline.base_model, path)
        return io.NodeOutput(replace(pipeline, adapters=(*pipeline.adapters, (path, scale))))
