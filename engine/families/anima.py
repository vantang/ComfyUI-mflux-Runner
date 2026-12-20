"""Anima has two tokenizers. CFG defaults depend on the variant."""

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.anima.cli import anima_generate

    return anima_generate


def _variant(key, guidance, steps):
    command = Generate(
        "mflux-generate-anima", _generate, guidance=guidance, img2img=False,
        negative=True,
    )
    layout = IndexedExport(alternatives=(("tokenizer_2/spiece.model", "tokenizer_2/tokenizer.json"),))
    return Model(key, key.title(), f"^{key}$", steps, (command,), layout)


MODELS = (
    _variant("anima-turbo", 1.0, 10),
    _variant("anima-aesthetic", 4.0, 30),
    _variant("anima-base", 4.0, 30),
)
