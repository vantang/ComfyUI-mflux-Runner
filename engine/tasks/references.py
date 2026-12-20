"""Reference conditioning and composition. Paths always come from the private job."""

from dataclasses import dataclass
from typing import ClassVar

from .generation import Edit, PromptCommand
from .options import number


@dataclass(frozen=True)
class Kontext(Edit):
    max_images: int = 1
    denoise: bool = True
    guidance: float | None = None

    def image_args(self, job, refs):
        # Config.init_time_step interprets image_strength as the fraction to skip.
        return ["--image", refs[0], str(1.0 - job.get("denoise", 1.0))]

    @staticmethod
    def invoke(cli):
        # 0.24 parses --image strength but omits it from its call to generate_image.
        args = cli.build_parser().parse_args()
        model = cli.Flux1Kontext(
            quantize=args.quantize, model_path=args.model_path, **cli.lora_init_kwargs_from_args(args)
        )
        cli.CallbackManager.register_callbacks(args=args, model=model, latent_creator=cli.FluxLatentCreator)
        result = model.generate_image(
            seed=args.seed[0], prompt=args.prompt, num_inference_steps=args.steps,
            width=args.width, height=args.height, scheduler=args.scheduler,
            guidance=cli.ui_defaults.GUIDANCE_SCALE_KONTEXT if args.guidance is None else args.guidance,
            image_path=args.image_path, image_strength=args.image_strength,
        )
        result.save(path=args.output, export_json_metadata=False)


@dataclass(frozen=True)
class Redux(PromptCommand):
    task: ClassVar[str] = "redux"
    guidance: float | None = None

    def validate(self, job, image_count, default_steps):
        if not 1 <= image_count <= 10 or len(job["strengths"]) != image_count:
            raise ValueError("Redux takes 1–10 images, each with a strength.")
        for strength in job["strengths"]:
            number(strength, "Redux strength", 0, 1)
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        return [*super().arguments(job), "--redux-image-paths", *job["images"],
                "--redux-image-strengths", *map(str, job["strengths"])]


@dataclass(frozen=True)
class InContext(PromptCommand):
    task: ClassVar[str] = "context"
    guidance: float | None = None
    edit: bool = False

    def validate(self, job, image_count, default_steps):
        if image_count != 1 or not job["adapters"]:
            raise ValueError("Connect one reference and a local In-Context or IC-Edit LoRA.")
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        args = super().arguments(job)
        if self.edit:
            flag = args.index("--prompt=" + job["prompt"])
            args[flag] = "--instruction=" + job["prompt"]
        return [*args, "--reference-image", job["images"][0], "--save-full-image"]

    def invoke(self, cli):
        # Both upstream CLI wrappers omit bake_lora. IC-Edit also prepends a Hub
        # adapter. Use the same APIs with only explicitly selected local adapters.
        args = cli.build_parser().parse_args()
        model_type = cli.Flux1InContextFill if self.edit else cli.Flux1InContextDev
        config = cli.ModelConfig.dev_fill() if self.edit else cli.ModelConfig.dev()
        model = model_type(
            model_config=config, model_path=args.model_path, quantize=args.quantize,
            lora_paths=args.lora_paths, lora_scales=args.lora_scales, bake_lora=False,
        )
        cli.CallbackManager.register_callbacks(args=args, model=model, latent_creator=cli.FluxLatentCreator)
        if self.edit:
            inputs = dict(left_image_path=args.reference_image, right_image_path=None)
            prompt = cli.FluxInContextFillUtil.get_effective_ic_edit_prompt(args)
            guidance = cli.ui_defaults.DEFAULT_DEV_FILL_GUIDANCE
        else:
            inputs = dict(image_path=args.image_path)
            prompt = args.prompt
            guidance = cli.ui_defaults.GUIDANCE_SCALE
        result = model.generate_image(
            seed=args.seed[0], prompt=prompt, width=args.width, height=args.height,
            num_inference_steps=args.steps, scheduler=args.scheduler, **inputs,
            guidance=guidance if args.guidance is None else args.guidance,
        )
        result.get_right_half().save(path="out.png", export_json_metadata=False)
        result.save(path="out_full.png", export_json_metadata=False)


@dataclass(frozen=True)
class TryOn(PromptCommand):
    task: ClassVar[str] = "try_on"
    guidance: float | None = None
    allow_blank: bool = True

    def validate(self, job, image_count, default_steps):
        if image_count != 3:
            raise ValueError("CatVTON requires a person, matching mask and garment.")
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        person, mask, garment = job["images"]
        return [
            *super().arguments(job), "--person-image", person, "--person-mask", mask,
            "--garment-image", garment, "--save-full-image",
        ]
