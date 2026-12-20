"""Only explicitly bundled families can supply CLI entry points."""

from . import (
    anima, boogu, depth_pro, ernie, fibo, fibo2, flux, flux_control, flux3, ideogram, iris, klein,
    krea2, lens, ming, moss, qwen, qwen21, seedvr2, z_image,
)

FAMILIES = (
    klein, krea2, z_image, anima, boogu, depth_pro, ernie, fibo, fibo2, flux, flux_control, flux3, ideogram, iris,
    lens, ming, moss, qwen, qwen21, seedvr2,
)
MODELS = tuple(model for family in FAMILIES for model in family.MODELS)
