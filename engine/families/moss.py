from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.moss_image.cli import moss_image_generate

    return moss_image_generate


GENERATE = Generate("mflux-generate-moss-image", _generate, img2img=False, guidance=3.0, negative=True)
MODELS = (
    Model("moss-image-sft", "MOSS SFT", "^moss-image-sft$", 50, (GENERATE,)),
    Model("moss-image-base", "MOSS Base", "^moss-image-base$", 50, (GENERATE,)),
)
