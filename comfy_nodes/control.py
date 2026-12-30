"""Guided generation with a single control, a depth map or an inpainting pair."""

from comfy_api.latest import io

from . import CATEGORY, Pipeline
from .execution import Fresh, as_image, execute_job, mask_image, rgb, sampler_inputs, with_mask


def strength_input():
    return io.Float.Input("strength", default=1, min=0, max=2, step=0.01)


class Control(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerControl",
            display_name="ControlNet · Canny / Qwen",
            category=CATEGORY,
            description="FLUX.1 Canny uses one RGB source. Qwen 2.1 Union accepts a control hint, "
                        "a source plus a white-to-edit mask, or both. Use strength 1 without a hint.",
            inputs=[
                *sampler_inputs(),
                strength_input(),
                io.Image.Input("control_image", optional=True),
                io.Image.Input("source", optional=True),
                io.Mask.Input("mask", optional=True),
            ],
            outputs=[io.Image.Output(), io.Mask.Output()],
        )

    @classmethod
    def execute(cls, pipeline, control_image=None, source=None, mask=None, *,
                prompt, width, height, steps, seed, guidance, negative_prompt, strength):
        if (source is None) != (mask is None):
            raise ValueError("Connect both source and mask for Qwen 2.1 inpainting.")
        images = [rgb(control_image)] if control_image is not None else []
        if source is not None:
            image = rgb(source)
            images.extend((image, mask_image(mask, image.size)))
        result = execute_job("control", pipeline, images, prompt=prompt, width=width, height=height,
                             steps=steps, seed=seed, guidance=guidance, negative_prompt=negative_prompt,
                             strength=strength, has_control=control_image is not None, has_source=source is not None)
        return with_mask(result)


class ControlUpscale(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerControlUpscale",
            display_name="FLUX.1 · Control Upscale",
            category=CATEGORY,
            description="Set the target width and height and use a local Dev ControlNet Upscaler export.",
            inputs=[*sampler_inputs(negative=False), io.Image.Input("image"), strength_input()],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, image, *, prompt, width, height, steps, seed, guidance, strength):
        result = execute_job("control_upscale", pipeline, [rgb(image)], prompt=prompt, width=width,
                             height=height, steps=steps, seed=seed, guidance=guidance, strength=strength)
        return io.NodeOutput(as_image(result))


class DepthControl(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerDepthControl",
            display_name="Depth Control · FLUX.1 / Krea 2",
            category=CATEGORY,
            description="Use a ready depth map (near is white) or estimate one with local Depth Pro. "
                        "Krea 2 requires a separate local ControlNet. Leave strength at 1 for FLUX.1.",
            inputs=[
                *sampler_inputs(),
                io.Image.Input("image"),
                io.Combo.Input("mode", options=["depth map", "source image"], default="depth map"),
                strength_input(),
            ],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, image, mode, *, prompt, width, height, steps, seed, guidance,
                negative_prompt, strength):
        result = execute_job("depth", pipeline, [rgb(image)], prompt=prompt, width=width, height=height,
                             steps=steps, seed=seed, guidance=guidance, negative_prompt=negative_prompt,
                             strength=strength, estimate=mode == "source image")
        return io.NodeOutput(as_image(result))


class DepthPro(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerDepthPro",
            display_name="Depth Pro · Depth Map",
            description="Select depth-pro in Local Model. Returns a depth visualization for depth control.",
            category=CATEGORY,
            inputs=[Pipeline.Input("pipeline"), io.Image.Input("image")],
            outputs=[io.Image.Output(display_name="depth_map")],
        )

    @classmethod
    def execute(cls, pipeline, image):
        return io.NodeOutput(as_image(execute_job("depth_map", pipeline, [rgb(image)])))
