"""Ordered Z-Image controls keep the kind and weight next to their source image."""

from dataclasses import dataclass

from comfy_api.latest import io

from ..engine.tasks.union import TYPES
from . import CATEGORY
from .control import strength_input
from .execution import Fresh, as_image, execute_job, rgb, sampler_inputs

Controls = io.Custom("MFLUX_RUNNER_CONTROLS")


@dataclass(frozen=True)
class Stack:
    images: tuple = ()
    controls: tuple[tuple[str, float], ...] = ()


class ControlImage(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerControlImage",
            display_name="Control Image · Append",
            category=CATEGORY,
            description="Choose depth_map for a near-white depth map or pose_map for an RGB skeleton on black. "
                        "These bypass detection. Use depth, hed or pose with a photo and local detector weights.",
            inputs=[
                io.Image.Input("image"),
                io.Combo.Input("kind", options=list(TYPES), default=TYPES[0]),
                io.Float.Input("weight", default=1, min=0, max=2, step=0.01),
                Controls.Input("previous", optional=True),
            ],
            outputs=[Controls.Output()],
        )

    @classmethod
    def execute(cls, image, kind, weight, previous=None):
        stack = previous if previous is not None else Stack()
        if not isinstance(stack, Stack) or len(stack.images) >= 10:
            raise ValueError("Use up to 10 linked Runner control images.")
        return io.NodeOutput(Stack((*stack.images, image), (*stack.controls, (kind, weight))))


class Union(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerUnion",
            display_name="Z-Image Turbo · Union",
            category=CATEGORY,
            description="Connect one or more Control Image nodes. Strength scales the combined controls.",
            inputs=[*sampler_inputs(advanced=False), Controls.Input("controls"), strength_input()],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, controls, *, prompt, width, height, steps, seed, strength):
        if not isinstance(controls, Stack):
            raise ValueError("Connect Runner Control Image · Append.")
        result = execute_job("union", pipeline, list(map(rgb, controls.images)),
                             prompt=prompt, width=width, height=height, steps=steps, seed=seed,
                             strength=strength, controls=controls.controls)
        return io.NodeOutput(as_image(result))
