"""Z-Image Turbo Union controls. Each source keeps its own type and strength."""

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import ClassVar

from .generation import PromptCommand
from .options import number


class _PreparedMap(StrEnum):
    DEPTH = "depth_map"
    POSE = "pose_map"


TYPES = ("canny", "mlsd", "depth", "hed", "pose", *(kind.value for kind in _PreparedMap))


def _control_specs(command, args):
    """Validate paths and strengths with the native parser, then mark supplied maps."""
    specs = []
    normalized = []
    for value in args.control:
        kind, sep, rest = value.partition(":")
        prepared = kind in (_PreparedMap.DEPTH, _PreparedMap.POSE)
        native = kind.removesuffix("_map") + sep + rest if prepared else value
        spec = command.parse_control_spec(native)
        # mflux 0.24 dispatches its estimators on ControlType and passes other
        # hints through to the same scaler and VAE. Only our two explicit map
        # types use that path. No changes to the global mflux preprocessors.
        specs.append(replace(spec, type=_PreparedMap(kind)) if prepared else spec)
        normalized.append(native)
    args.control = normalized  # command.load validates the native spellings again.
    return specs


@dataclass(frozen=True)
class Union(PromptCommand):
    task: ClassVar[str] = "union"
    allow_guidance: bool = False

    def validate(self, job, image_count, default_steps):
        if not 1 <= image_count <= 10 or len(job["controls"]) != image_count:
            raise ValueError("Connect 1–10 ordered control images.")
        for kind, value in job["controls"]:
            if kind not in TYPES:
                raise ValueError("Choose a supported Z-Image control type.")
            number(value, "Control weight", 0, 2)
        number(job["strength"], "Control strength", 0, 2)
        return super().validate(job, image_count, default_steps)

    @staticmethod
    def assets(job):
        return (kind for kind, _ in job["controls"] if kind in ("depth", "hed", "pose"))

    def arguments(self, job):
        args = super().arguments(job)
        for (kind, weight), path in zip(job["controls"], job["images"], strict=True):
            args.extend(["--control", f"{kind}:{path}:{weight}"])
        return [*args, "--controlnet-strength", str(job["strength"])]

    @staticmethod
    def invoke(cli):
        # This CLI's constructor accepts LoRAs but doesn't pass bake_lora. Load
        # the unmodified checkpoint first, then attach through mflux's own API.
        from argparse import Namespace

        from mflux.models.common.lora.mapping.lora_loader import LoRALoader
        from mflux.models.z_image.weights.z_image_lora_mapping import ZImageLoRAMapping

        args = cli.build_parser().parse_args()
        command = cli.ZImageTurboControlnetCommand
        plain = Namespace(**vars(args))
        plain.lora_paths = plain.lora_scales = None
        controls = _control_specs(command, plain)
        model = command.load(plain)
        if args.lora_paths:
            model.lora_paths, model.lora_scales = LoRALoader.load_and_apply_lora(
                lora_mapping=ZImageLoRAMapping.get_mapping(), transformer=model.transformer,
                lora_paths=args.lora_paths, lora_scales=args.lora_scales, bake_lora=False,
            )
        cli.CallbackManager.register_callbacks(args=args, model=model, latent_creator=command.latent_creator)
        result = model.generate_image(
            seed=args.seed[0], prompt=args.prompt, width=args.width, height=args.height,
            scheduler=args.scheduler, num_inference_steps=args.steps,
            controlnet_strength=args.controlnet_strength, controls=controls,
        )
        result.save(path=args.output, export_json_metadata=False)
