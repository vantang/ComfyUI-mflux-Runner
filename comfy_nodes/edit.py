"""Ordered reference stacks, multi-image edits and explicit white-to-edit masks."""

from dataclasses import dataclass

from comfy_api.latest import io

from . import CATEGORY
from .execution import Fresh, as_image, execute_job, mask_image, rgb, sampler_inputs, with_mask

References = io.Custom("MFLUX_RUNNER_REFERENCES")


@dataclass(frozen=True)
class ReferenceStack:
    images: tuple = ()
    strengths: tuple[float, ...] = ()


class Reference(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerReference",
            display_name="Reference · Append",
            description="Append one image. Connect previous stacks in order. Images may have different sizes.",
            category=CATEGORY,
            inputs=[
                io.Image.Input("image"),
                io.Float.Input("redux_strength", default=1.0, min=0.0, max=1.0, step=0.01,
                               tooltip="Used by Redux. Keep at 1 for editing."),
                References.Input("previous", optional=True),
            ],
            outputs=[References.Output()],
        )

    @classmethod
    def execute(cls, image, redux_strength, previous=None):
        stack = previous if previous is not None else ReferenceStack()
        if not isinstance(stack, ReferenceStack) or len(stack.images) >= 10:
            raise ValueError("Use up to 10 linked Runner reference images.")
        return io.NodeOutput(ReferenceStack((*stack.images, image), (*stack.strengths, redux_strength)))


class ReferenceEdit(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerEditAdvanced",
            display_name="Edit · References & Mask",
            description="Edit the first image. Append ordered references for supported models. White selects edits.",
            category=CATEGORY,
            inputs=[
                *sampler_inputs(),
                io.Image.Input("image"),
                io.Float.Input("denoise", default=1, min=0.01, max=1, step=0.01,
                               tooltip="Qwen 2.1 and Kontext only. 1 uses the full schedule."),
                io.String.Input("auto_mask", default="", tooltip="Qwen 2.1 only. Name an object to mask."),
                References.Input("references", optional=True),
                io.Mask.Input("mask", optional=True),
                io.Int.Input("reference_resolution", optional=True, default=0, min=0, max=2048, step=32,
                             tooltip="Qwen 2.1 only. Square root of the pixel budget per reference. "
                                     "0 keeps the native 1024 default. Output dimensions are independent."),
            ],
            outputs=[io.Image.Output(), io.Mask.Output()],
        )

    @classmethod
    def execute(cls, pipeline, image, denoise, auto_mask, references=None, mask=None, *,
                prompt, width, height, steps, seed, guidance, negative_prompt, reference_resolution=0):
        images = [rgb(image, allow_alpha=True)]
        if references is not None:
            if not isinstance(references, ReferenceStack) or any(s != 1 for s in references.strengths):
                raise ValueError("Use a Runner reference stack with all Redux strengths set to 1.")
            images.extend(rgb(tensor, allow_alpha=True) for tensor in references.images)
        has_alpha = any(image.mode == "RGBA" for image in images)
        if mask is not None:
            images.append(mask_image(mask, images[0].size))
        return with_mask(execute_job(
            "edit", pipeline, images, prompt=prompt, width=width, height=height, steps=steps, seed=seed,
            guidance=guidance, negative_prompt=negative_prompt, reference_resolution=reference_resolution,
            has_mask=mask is not None, has_alpha=has_alpha, denoise=denoise, auto_mask=auto_mask,
        ))


class Fill(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerFill",
            display_name="FLUX.1 · Fill",
            description="Use a local Fill checkpoint. White selects the area to repaint.",
            category=CATEGORY,
            inputs=[*sampler_inputs(negative=False), io.Image.Input("image"), io.Mask.Input("mask")],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, image, mask, *, prompt, width, height, steps, seed, guidance):
        source = rgb(image)
        result = execute_job("fill", pipeline, [source, mask_image(mask, source.size)],
                             prompt=prompt, width=width, height=height, steps=steps, seed=seed, guidance=guidance)
        return io.NodeOutput(as_image(result))


class Redux(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerRedux",
            display_name="FLUX.1 · Redux",
            description="Connect a reference stack with individual strengths and a local Redux export.",
            category=CATEGORY,
            inputs=[*sampler_inputs(negative=False), References.Input("references")],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, references, *, prompt, width, height, steps, seed, guidance):
        if not isinstance(references, ReferenceStack):
            raise ValueError("Connect Runner Reference · Append.")
        result = execute_job("redux", pipeline, list(map(rgb, references.images)),
                             prompt=prompt, width=width, height=height, steps=steps, seed=seed,
                             guidance=guidance, strengths=references.strengths)
        return io.NodeOutput(as_image(result))
