"""ComfyUI schemas and RGB conversion for prompt-based tasks."""

from comfy_api.latest import io

from . import CATEGORY
from .execution import Fresh, as_image, execute_job, rgb, sampler_inputs, with_mask


def _render(task, pipeline, prompt, width, height, steps, seed, images, **options):
    result = execute_job(task, pipeline, [rgb(t) for t in images], prompt=prompt, width=width,
                         height=height, steps=steps, seed=seed, **options)
    return io.NodeOutput(as_image(result))


class Generate(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        steps = io.Int.Input(
            "steps", default=0, min=0, max=50, tooltip="0 selects the native default, including Iris Base at 100."
        )
        return io.Schema(
            node_id="RunnerGenerate",
            display_name="Generate · Text or Image",
            description="Generate from text or one RGB image. Use dimensions divisible by 16.",
            category=CATEGORY,
            inputs=[
                *sampler_inputs(advanced=False, steps=steps),
                io.Float.Input("image_strength", default=0.3, min=0, max=1, step=0.01),
                io.Image.Input("image", optional=True),
            ],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, prompt, width, height, steps, seed, image=None, image_strength=0.3):
        images = () if image is None else (image,)
        return _render(
            "generate",
            pipeline,
            prompt,
            width,
            height,
            steps,
            seed,
            images,
            image_strength=image_strength,
        )


class Edit(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        steps = io.Int.Input(
            "steps", default=4, min=1, max=50, tooltip="Klein Edit uses 4 steps by default."
        )
        return io.Schema(
            node_id="RunnerEdit",
            display_name="Klein · Edit",
            description="RGB editing with four-step Klein defaults. For native model defaults and alpha, "
                        "use Edit · References & Mask.",
            category=CATEGORY,
            inputs=[
                *sampler_inputs(advanced=False, steps=steps),
                io.Image.Input("image"),
                io.Image.Input("reference", optional=True),
            ],
            outputs=[io.Image.Output()],
        )

    @classmethod
    def execute(cls, pipeline, prompt, width, height, steps, seed, image=None, reference=None):
        if image is None and reference is not None:
            raise ValueError("Edit requires a source image.")
        images = tuple(t for t in (image, reference) if t is not None)
        return _render("edit", pipeline, prompt, width, height, steps, seed, images)


class Advanced(Fresh, io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="RunnerGenerateAdvanced",
            display_name="Generate · Advanced",
            description="Model-aware defaults, optional CFG and negative prompt. MASK preserves transparency.",
            category=CATEGORY,
            inputs=[
                *sampler_inputs(),
                io.Float.Input("image_strength", default=0.3, min=0, max=1, step=0.01),
                io.Image.Input("image", optional=True),
            ],
            outputs=[io.Image.Output(), io.Mask.Output()],
        )

    @classmethod
    def execute(cls, pipeline, prompt, width, height, steps, seed, guidance, negative_prompt,
                image_strength=0.3, image=None):
        refs = [] if image is None else [rgb(image)]
        result = execute_job("generate", pipeline, refs, prompt=prompt, width=width, height=height,
                             steps=steps, seed=seed, guidance=guidance, negative_prompt=negative_prompt,
                             image_strength=image_strength)
        return with_mask(result)
