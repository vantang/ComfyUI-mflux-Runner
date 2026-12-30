"""FLUX.1 concept attention on a generated image or a supplied source."""

from comfy_api.latest import io

from . import CATEGORY
from .execution import Fresh, as_image, execute_job, rgb, sampler_inputs


class Concept(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerConcept",
            display_name="FLUX.1 · Concept Attention",
            category=CATEGORY,
            description="Use FLUX.1 Dev, Schnell or Krea Dev. Select generate for an optional "
                        "starting image, or analyze to inspect an existing image.",
            inputs=[
                *sampler_inputs(negative=False),
                io.Combo.Input("mode", options=["generate", "analyze"], default="generate"),
                io.String.Input("concept", default=""),
                io.String.Input("layers", default="", tooltip="Comma-separated indices 0–18. Empty uses 15–18."),
                io.String.Input("timesteps", default="", tooltip="Zero-based active steps. Empty selects all."),
                io.Float.Input("image_strength", default=0.3, min=0, max=1, step=0.01,
                               tooltip="Only for generate with a starting image. Leave at least one active step."),
                io.Image.Input("image", optional=True),
            ],
            outputs=[io.Image.Output(), io.Image.Output(display_name="heatmap")],
        )

    @classmethod
    def execute(cls, pipeline, mode, image_strength, image=None, *, prompt, width, height, steps,
                seed, guidance, concept, layers, timesteps):
        task = "concept_image" if mode == "analyze" else "concept"
        inputs = [] if image is None else [rgb(image)]
        options = {"image_strength": image_strength} if task == "concept" and inputs else {}
        result, heatmap = execute_job(task, pipeline, inputs, prompt=prompt, width=width, height=height,
                                      steps=steps, seed=seed, guidance=guidance, concept=concept,
                                      layers=layers, timesteps=timesteps, **options)
        return io.NodeOutput(as_image(result), as_image(heatmap))
