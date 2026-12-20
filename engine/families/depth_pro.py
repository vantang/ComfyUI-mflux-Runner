"""Non-generative, optional companion checkpoint for depth estimation."""

from dataclasses import dataclass

from ..registry import Model
from ..tasks.depth import DepthMap


@dataclass(frozen=True)
class DepthExport:
    bits: tuple[int, ...] = (0,)

    def precision(self, folder, manifest):
        if manifest.get("quantize") is not None:
            raise ValueError("Use the original local Depth Pro checkpoint.")
        self.validate(folder, 0)
        return 0

    def validate(self, folder, bits):
        if not (folder / "depth_pro.pt").is_file():
            raise ValueError("Missing local depth_pro.pt.")


MODELS = (Model("depth-pro", "Depth Pro", "^depth-pro$", 1, (DepthMap(),), DepthExport()),)
