"""ControlNet commands with one control image, or a source/mask pair on Qwen 2.1."""

from dataclasses import dataclass
from typing import ClassVar

from .generation import PromptCommand
from .options import number


@dataclass(frozen=True)
class Control(PromptCommand):
    task: ClassVar[str] = "control"
    guidance: float | None = None
    inpaint: bool = False

    def validate(self, job, image_count, default_steps):
        use_control = job.get("has_control", True)
        use_source = job.get("has_source", False)
        if type(use_control) is not bool or type(use_source) is not bool:
            raise ValueError("Invalid control image options.")
        if use_source and not self.inpaint:
            raise ValueError("Only Qwen 2.1 Union takes an inpaint pair in this node.")
        if image_count != int(use_control) + 2 * int(use_source) or image_count == 0:
            raise ValueError("Connect a control image or a supported image/mask pair.")
        number(job["strength"], "Control strength", 0, 2)
        if not use_control and job["strength"] != 1:
            raise ValueError("Leave control strength at 1 without a control image.")
        if self.inpaint and job.get("guidance") is not None and job["guidance"] < 1:
            raise ValueError("Qwen 2.1 Union requires guidance of at least 1.")
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        args = super().arguments(job)
        if job.get("has_control", True):
            args.extend(["--controlnet-image-path", job["images"][0],
                         "--controlnet-strength", str(job["strength"])])
        if job.get("has_source", False):
            args.extend(["--image-path", job["images"][-2], "--mask-image", job["images"][-1]])
        return args


@dataclass(frozen=True)
class Canny(Control):
    @staticmethod
    def invoke(cli):
        # The CLI picks Schnell only for the string "schnell", which loses the
        # selected local path. Keep that path and select the exact config here.
        args = cli.build_parser().parse_args()
        if args.base_model == "schnell-controlnet-canny":
            config = cli.ModelConfig.schnell_controlnet_canny()
        else:
            config = cli.ModelConfig.dev_controlnet_canny()
        model = cli.Flux1Controlnet(
            model_config=config, quantize=args.quantize, model_path=args.model_path,
            **cli.lora_init_kwargs_from_args(args),
        )
        cli.CallbackManager.register_callbacks(args=args, model=model, latent_creator=cli.FluxLatentCreator)
        result = model.generate_image(
            prompt=args.prompt, seed=args.seed[0], width=args.width, height=args.height,
            guidance=cli.ui_defaults.GUIDANCE_SCALE if args.guidance is None else args.guidance,
            scheduler=args.scheduler, num_inference_steps=args.steps,
            controlnet_strength=args.controlnet_strength, controlnet_image_path=args.controlnet_image_path,
        )
        result.save(path=args.output, export_json_metadata=False)


@dataclass(frozen=True)
class ControlUpscale(Control):
    task: ClassVar[str] = "control_upscale"

    def arguments(self, job):
        args = super().arguments(job)
        start = args.index("--base-model")
        del args[start:start + 2]  # The native upscaler fixes the config itself.
        return args
