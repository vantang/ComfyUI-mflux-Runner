"""Single-image upscaling without text generation parameters."""

from comfy_api.latest import io

from . import CATEGORY, Pipeline
from .execution import Fresh, as_image, execute_job, rgb, seed_input


class Upscale(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerSeedVR2",
            display_name="SeedVR2 · Upscale",
            category=CATEGORY,
            description="Use a local SeedVR2 3B or 7B export. Limited to 4096 per side and 8 Mi pixels.",
            inputs=[
                Pipeline.Input("pipeline"), io.Image.Input("image"),
                io.Combo.Input("mode", options=["2x", "3x", "short edge"], default="2x",
                               tooltip="Scaled short edges round down to a multiple of 16 pixels."),
                io.Int.Input("short_edge", default=1024, min=64, max=4096, step=16,
                             tooltip="Used only in short edge mode."),
                io.Float.Input("softness", default=0, min=0, max=1, step=0.01),
                seed_input(),
            ],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, image, mode, short_edge, softness, seed):
        resolution = short_edge if mode == "short edge" else mode
        result = execute_job("upscale", pipeline, [rgb(image)], seed=seed, resolution=resolution,
                             softness=softness)
        return io.NodeOutput(as_image(result))
