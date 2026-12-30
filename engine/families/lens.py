"""Lens Turbo is a native BF16 DiT with an offline GPT-OSS encoder and Klein VAE."""

import re
from dataclasses import dataclass
from pathlib import Path

from ..exports import read_index
from ..paths import checked
from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.lens.cli import lens_generate

    return lens_generate


@dataclass(frozen=True)
class LensExport:
    bits: tuple[int, ...] = (0,)  # Native files, omit --quantize.
    required_files: tuple[str, ...] = (
        "diffusion_models/lens_turbo_bf16.safetensors", "encoder/config.json", "encoder/tokenizer.json",
    )

    def precision(self, folder, manifest):
        if manifest.get("quantize") is not None or re.search(r"(?:^|[-_])q\d+\b", folder.name, re.I):
            raise ValueError("Use native Lens Turbo BF16 with its own GPT-OSS encoder.")
        checked(folder.parent, folder / self.required_files[0])
        return 0

    def validate(self, folder, bits):
        for name in self.required_files:
            if not (folder / name).is_file():
                raise ValueError(f"Incomplete Lens bundle. Missing {name}.")
        for subdir, pattern in (("encoder", "model*.safetensors"), ("vae", "*.safetensors")):
            directory = folder / subdir
            if not any(p.is_file() for p in directory.glob(pattern)):
                raise ValueError(f"Missing Lens weights under {subdir}.")
            for index in directory.glob("*.safetensors.index.json"):
                weights = read_index(folder, index).get("weight_map")
                if not isinstance(weights, dict) or not weights or any(
                    not isinstance(k, str) or Path(k).name != k or not k.endswith(".safetensors")
                    or "\x00" in k or "\\" in k or not (directory / k).is_file() for k in weights.values()
                ):
                    raise ValueError(f"Incomplete Lens shards under {subdir}.")

    @staticmethod
    def prepare(folder, root):
        # mflux PathResolution checks local directories before the Hub. Only create
        # fixed aliases in the job directory. Never write to either shared cache.
        for name, target in (("mlx-community/gpt-oss-20b-MXFP4-Q8", folder / "encoder"),
                             ("black-forest-labs/FLUX.2-klein-4B", folder)):
            alias = root / name
            alias.parent.mkdir(exist_ok=True)
            alias.symlink_to(target, target_is_directory=True)


COMMAND = Generate("mflux-generate-lens", _generate, allow_guidance=False, img2img=False, dynamic_lora=False)
MODELS = (Model("lens-turbo", "Lens Turbo", "^lens(-turbo)?$", 4, (COMMAND,), LensExport()),)
