from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.boogu.cli import boogu_image_generate

    return boogu_image_generate


LAYOUT = IndexedExport(components=("vae", "transformer", "mllm"), required_files=("mllm/tokenizer.json",))
TURBO = Generate("mflux-generate-boogu", _generate, allow_guidance=False, img2img=False, dynamic_lora=False)
MODELS = (Model("boogu-image-turbo", "Boogu Turbo", "^boogu-image-(0-1-)?turbo$", 4, (TURBO,), LAYOUT),)
