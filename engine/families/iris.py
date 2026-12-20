"""Iris generates in pixel space. Only the base checkpoint supports CFG."""

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.iris.cli import iris_generate

    return iris_generate


LAYOUT = IndexedExport(components=("transformer", "text_encoder"))
TURBO = Generate("mflux-generate-iris", _generate, img2img=False, dynamic_lora=False,
                 allow_guidance=False, fixed_steps=4)
BASE = Generate("mflux-generate-iris", _generate, img2img=False, dynamic_lora=False,
                guidance=None, negative=True)
MODELS = (
    Model("iris-3b", "Iris 3B", "^iris-3b(-turbo)?$", 4, (TURBO,), LAYOUT),
    Model("iris-3b-base", "Iris 3B Base", "^iris-3b-base$", 100, (BASE,), LAYOUT),
)
