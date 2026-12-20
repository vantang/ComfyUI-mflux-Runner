"""ComfyUI data conversion, preflight and execution shared by task nodes."""

import nodes
import numpy as np
import torch
from comfy.utils import ProgressBar
from comfy_api.latest import io
from PIL import Image

from .. import runtime
from ..engine import REGISTRY
from ..runner import run
from . import Config, Pipeline


class Fresh:
    """Do not reuse outputs if the files behind a catalog key have changed."""

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")


def sampler_inputs(*, advanced=True, steps=None, negative=True):
    items = [
        Pipeline.Input("pipeline"),
        io.String.Input("prompt", multiline=True, default=""),
        *[io.Int.Input(k, default=1024, min=64, max=2048, step=16) for k in ("width", "height")],
        steps or io.Int.Input("steps", default=0, min=0, max=150, tooltip="0 selects the native default."),
        seed_input(),
    ]
    if advanced:
        items.extend([
            io.Float.Input("guidance", default=-1.0, min=-1.0, max=100.0, step=0.1,
                           tooltip="-1 uses the model default. Leave it there for fixed schedules."),
        ])
    if advanced and negative:
        items.append(
            io.String.Input("negative_prompt", default="", multiline=True,
                            tooltip="Leave empty unless the selected model supports a negative prompt.")
        )
    return items


def seed_input():
    return io.Int.Input("seed", default=20261217, min=0, max=2**32 - 1)


def _pixels(tensor):
    values = tensor.detach().to(dtype=torch.float32, device="cpu").numpy()
    if not np.isfinite(values).all():
        raise ValueError("Image and mask inputs must contain finite pixels.")
    return (values.clip(0, 1) * 255).round().astype(np.uint8)


def rgb(tensor, *, allow_alpha=False):
    channels = (3, 4) if allow_alpha else (3,)
    if tensor.ndim != 4 or tensor.shape[0] != 1 or tensor.shape[-1] not in channels:
        raise ValueError("Use one RGB or RGBA image per input" if allow_alpha else "Use one RGB image per input")
    return Image.fromarray(_pixels(tensor[0]))


def mask_image(tensor, size):
    if tensor.ndim == 3 and tensor.shape[0] == 1:
        tensor = tensor[0]
    if tensor.ndim != 2 or tuple(reversed(tensor.shape)) != size:
        raise ValueError("Use one mask matching the source width and height.")
    return Image.fromarray(_pixels(tensor))


def as_image(image):
    return torch.from_numpy(np.array(image.convert("RGB"), dtype=np.float32) / 255).unsqueeze(0)


def with_mask(image):
    # ComfyUI uses 1 for transparent pixels and 0 for opaque pixels.
    rgba = image.convert("RGBA")
    alpha = np.array(rgba.getchannel("A"), dtype=np.float32) / 255
    return io.NodeOutput(as_image(rgba), torch.from_numpy(1 - alpha).unsqueeze(0))


def execute_job(task, pipeline, images, **options):
    if error := runtime.runtime_error():
        raise RuntimeError(error)
    if not isinstance(pipeline, Config):
        raise ValueError("Connect a Runner local model.")
    if options.get("guidance") == -1:
        options["guidance"] = None
    if images:
        options["source_size"] = images[0].size
    job = dict(vars(pipeline), task=task, **options)
    command, job["steps"] = REGISTRY.plan(job, len(images))
    REGISTRY.check_files(job, command)
    bar = ProgressBar(job["steps"] + 2)
    return run(job, nodes.before_node_execution, bar.update_absolute, images)
