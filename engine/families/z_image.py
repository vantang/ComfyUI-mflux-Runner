"""Z-Image Turbo uses the model's own guidance setting."""

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Generate
from ..tasks.union import Union


def _base():
    from mflux.models.z_image.cli import z_image_generate

    return z_image_generate


def _generate():
    from mflux.models.z_image.cli import z_image_turbo_generate

    return z_image_turbo_generate


TURBO = Model(
    key="z-image-turbo",
    label="Z-Image Turbo",
    pattern=r"z-?image-?turbo",
    steps=9,
    commands=(Generate("mflux-generate-z-image-turbo", _generate, guidance=None, allow_guidance=False),),
)
BASE = Model(
    "z-image", "Z-Image", "^z-?image$", 50,
    (Generate("mflux-generate-z-image", _base, guidance=0.0, negative=True, negative_above_one=True),),
)


def _control():
    from mflux.models.z_image.cli import z_image_turbo_generate_controlnet

    return z_image_turbo_generate_controlnet


CONTROL = Model(
    "z-image-turbo-controlnet-union-2.1", "Z-Image Turbo Union", "^z-image-controlnet-union-2-1$", 8,
    (Union("mflux-generate-z-image-controlnet", _control),),
    IndexedExport(components=("transformer", "text_encoder", "vae", "controlnet")),
)
MODELS = (TURBO, BASE, CONTROL)
