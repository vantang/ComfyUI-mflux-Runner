"""Check the saved transformer geometry used by mflux to select 3B versus 7B."""

from dataclasses import dataclass

from ..exports import INDEX, IndexedExport, read_index
from ..registry import Model
from ..tasks.upscale import Upscale


@dataclass(frozen=True)
class SeedExport(IndexedExport):
    components: tuple[str, ...] = ("transformer", "vae")
    required_files: tuple[str, ...] = ()
    blocks: int = 32

    def validate(self, folder, bits):
        super().validate(folder, bits)
        names = read_index(folder, self.transformer(folder) / INDEX).get("weight_map")
        if not isinstance(names, dict):
            raise ValueError("Invalid SeedVR2 transformer index.")
        blocks = {k.split(".")[1] for k in names if k.startswith("blocks.")}
        if blocks != {str(i) for i in range(self.blocks)} or any(folder.glob("seedvr2_ema*.safetensors")):
            raise ValueError(f"Expected a separate SeedVR2 export with {self.blocks} transformer blocks.")


MODELS = (
    Model("seedvr2-3b", "SeedVR2 3B", "^seedvr2-(comfyui-)?3b$", 1, (Upscale(),), SeedExport()),
    Model("seedvr2-7b", "SeedVR2 7B", "^seedvr2-(comfyui-)?7b$", 1, (Upscale(),), SeedExport(blocks=36)),
)
