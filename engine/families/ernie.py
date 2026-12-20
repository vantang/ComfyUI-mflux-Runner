from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.ernie_image.cli import ernie_image_generate

    return ernie_image_generate


def _turbo():
    from mflux.models.ernie_image.cli import ernie_image_turbo_generate

    return ernie_image_turbo_generate


BASE = Generate("mflux-generate-ernie-image", _generate, guidance=4.0, negative=True, negative_above_one=True)
TURBO = Generate("mflux-generate-ernie-image-turbo", _turbo, allow_guidance=False)
MODELS = (
    Model("ernie-image", "ERNIE Image", "^ernie-image$", 50, (BASE,)),
    Model("ernie-image-turbo", "ERNIE Image Turbo", "^ernie-image-turbo$", 8, (TURBO,)),
)
