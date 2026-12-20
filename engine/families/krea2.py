"""Krea 2 Turbo accepts root-level and earlier transformer/ exports."""

from ..exports import INDEX, IndexedExport
from ..registry import Model
from ..tasks.depth import Depth
from ..tasks.generation import Generate


def _transformer(folder):
    nested = folder / "transformer"
    if (folder / INDEX).is_file():
        if (nested / INDEX).is_file():
            raise ValueError("Two Krea transformer indexes. Keep one export per folder.")
        return folder
    if any(folder.glob("*.safetensors")):
        raise ValueError("Ambiguous Krea export. Keep native prequantized shards in a separate folder.")
    return nested


def _generate():
    from mflux.models.krea2.cli import krea2_generate

    return krea2_generate


def _depth():
    from mflux.models.krea2.cli import krea2_controlnet_generate

    return krea2_controlnet_generate


CONTROL = Depth("mflux-generate-krea2-controlnet", _depth, guidance=1.0, negative=True,
                overlay="krea-2-controlnet-depth")
TURBO = Model(
    key="krea-2",
    label="Krea 2 Turbo",
    pattern=r"^krea-?2(-?turbo)?$",
    steps=8,
    commands=(Generate("mflux-generate-krea2", _generate, scheduler="er_sde", negative=True), CONTROL),
    layout=IndexedExport(transformer=_transformer),
)


class Raw(Generate):
    """Raw has no upstream inference schedule. Do not inherit the distilled defaults."""

    def validate(self, job, image_count, default_steps):
        if not job["steps"] or job.get("guidance") is None:
            raise ValueError("Krea 2 Raw is experimental. Set steps and guidance in Generate · Advanced.")
        return super().validate(job, image_count, default_steps)

    @staticmethod
    def invoke(cli):
        # krea2_generate.main restricts its resolver to Turbo. Use the native
        # Krea2 Python API with the explicit Raw config, parser and callbacks.
        args = cli.build_parser().parse_args()
        if args.base_model != "krea-2-raw" or not args.model_path:
            raise ValueError("Krea 2 Raw requires an explicit local export.")
        model = cli.Krea2(
            model_config=cli.ModelConfig.krea2_raw(), model_path=args.model_path,
            quantize=args.quantize, **cli.lora_init_kwargs_from_args(args),
        )
        cli.CallbackManager.register_callbacks(args=args, model=model, latent_creator=cli.Krea2Command.latent_creator)
        image = cli.Krea2Command.generate(model, args, args.seed[0], args.prompt)
        image.save(path=args.output, export_json_metadata=False)


RAW = Model(
    "krea-2-raw", "Krea 2 Raw", "^krea-?2-raw$", None,
    (Raw("mflux-generate-krea2", _generate, guidance=None, negative=True,
         scheduler="er_sde", auto_steps=False),),
    layout=IndexedExport(transformer=_transformer),
)
MODELS = (TURBO, RAW)
