"""Two-panel output nodes. Width and height describe a single panel."""

from comfy_api.latest import io

from . import CATEGORY
from .execution import Fresh, as_image, execute_job, mask_image, rgb, sampler_inputs


def _outputs():
    return [io.Image.Output(display_name="result"), io.Image.Output(display_name="full_canvas")]


def _compose(task, pipeline, images, prompt, width, height, steps, seed, guidance):
    result, full = execute_job(task, pipeline, images, prompt=prompt, width=width, height=height,
                               steps=steps, seed=seed, guidance=guidance)
    return io.NodeOutput(as_image(result), as_image(full))


class InContext(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerInContext",
            display_name="FLUX.1 · In-Context",
            description="Dev with a local style LoRA, or Fill with a local IC-Edit LoRA and instruction. "
                        "Width and height are per panel.",
            category=CATEGORY,
            inputs=[*sampler_inputs(negative=False), io.Image.Input("reference")],
            outputs=_outputs(),
        )

    @classmethod
    def execute(cls, pipeline, reference, *, prompt, width, height, steps, seed, guidance):
        return _compose("context", pipeline, [rgb(reference)], prompt, width, height, steps, seed, guidance)


class TryOn(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerTryOn",
            display_name="FLUX.1 · CatVTON",
            description="Requires a local CatVTON transformer. White on the person mask selects clothing. "
                        "Leave the prompt blank for the native instruction. Width and height are per panel.",
            category=CATEGORY,
            inputs=[
                *sampler_inputs(negative=False),
                io.Image.Input("person"), io.Mask.Input("person_mask"), io.Image.Input("garment"),
            ],
            outputs=_outputs(),
        )

    @classmethod
    def execute(cls, pipeline, person, person_mask, garment, *, prompt, width, height, steps, seed, guidance):
        source = rgb(person)
        images = [source, mask_image(person_mask, source.size), rgb(garment)]
        return _compose("try_on", pipeline, images, prompt, width, height, steps, seed, guidance)
