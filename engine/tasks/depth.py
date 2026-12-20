"""Local Depth Pro extraction and depth-conditioned generation."""

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from ..assets import path_for
from .generation import PromptCommand
from .options import check_adapters, number


def _from_map(cli, **options):
    """mflux 0.24's init_depth eagerly constructs Depth Pro even with a map."""
    import mlx.nn as nn
    from mflux.models.common.config.model_config import ModelConfig
    from mflux.models.flux.flux_initializer import FluxInitializer

    class PrecomputedDepth(cli.Flux1Depth):
        def __init__(self):
            nn.Module.__init__(self)
            FluxInitializer.init(model=self, model_config=ModelConfig.dev_depth(), **options)
            self.depth_pro = None  # DepthUtil uses the provided map directly.

    return PrecomputedDepth()


@dataclass(frozen=True)
class Depth(PromptCommand):
    task: ClassVar[str] = "depth"
    guidance: float | None = None
    overlay: str | None = None

    def validate(self, job, image_count, default_steps):
        if image_count != 1 or type(job.get("estimate")) is not bool:
            raise ValueError("Connect one depth map or one image from which to estimate depth.")
        number(job["strength"], "Control strength", 0, 2)
        if not self.overlay and job["strength"] != 1:
            raise ValueError("FLUX.1 Depth does not accept control strength. Leave it at 1.")
        return super().validate(job, image_count, default_steps)

    def assets(self, job):
        if job["estimate"]:
            yield "depth"
        if self.overlay:
            yield "krea"

    def arguments(self, job):
        args = super().arguments(job)
        if self.overlay:
            args[args.index("--base-model") + 1] = self.overlay
            args.extend(["--controlnet-path", str(path_for(job, "krea")),
                         "--controlnet-strength", str(job["strength"])])
        return [*args, "--image-path" if job["estimate"] else "--depth-image-path", job["images"][0]]

    def invoke(self, cli):
        if self.overlay:
            return cli.main()
        args = cli.build_parser().parse_args()
        if not args.depth_image_path:
            return cli.main()
        model = _from_map(
            cli, quantize=args.quantize, model_path=args.model_path, **cli.lora_init_kwargs_from_args(args)
        )
        cli.CallbackManager.register_callbacks(args=args, model=model, latent_creator=cli.FluxLatentCreator)
        result = model.generate_image(
            seed=args.seed[0], prompt=args.prompt, width=args.width, height=args.height,
            guidance=cli.ui_defaults.DEFAULT_DEPTH_GUIDANCE if args.guidance is None else args.guidance,
            scheduler=args.scheduler, num_inference_steps=args.steps, depth_image_path=args.depth_image_path,
        )
        result.save(path=args.output, export_json_metadata=False)


@dataclass(frozen=True)
class DepthMap:
    name: ClassVar[str] = "mflux-save-depth"
    task: ClassVar[str] = "depth_map"
    dynamic_lora: ClassVar[bool] = False

    @staticmethod
    def load_cli():
        from mflux.models.depth_pro.cli import save_depth

        return save_depth

    def validate(self, job, image_count, default_steps):
        check_adapters(job, False)
        if image_count != 1:
            raise ValueError("Depth Pro requires one RGB image.")
        return 1

    @staticmethod
    def assets(job):
        return ("depth",)

    def arguments(self, job):
        return [self.name, "--image-path", job["images"][0]]

    @staticmethod
    def invoke(cli):
        cli.main()
        Path("input-0_depth.png").replace("out.png")
