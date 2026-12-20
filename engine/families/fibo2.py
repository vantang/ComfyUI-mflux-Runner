"""FIBO 2 accepts plain text or inline captions, including text-rendering fields."""

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Edit, Generate


def _generate():
    from mflux.models.fibo2.cli import fibo2_generate

    return fibo2_generate


def _command(turbo):
    return Generate("mflux-generate-fibo2", _generate, guidance=1.0 if turbo else None,
                    img2img=False, negative=True, negative_above_one=True)


LAYOUT = IndexedExport(
    required_files=("processor/tokenizer.json",),
    alternatives=(("processor/processor_config.json", "processor/preprocessor_config.json"),),
)


def _edit():
    from mflux.models.fibo2.cli import fibo2_edit_generate

    return fibo2_edit_generate


def _editor(turbo):
    return Edit("mflux-generate-fibo2-edit", _edit, guidance=1.0 if turbo else None,
                negative=True, negative_above_one=True, max_images=5, mask_flag="--mask-path")


MODELS = (
    Model("fibo2", "FIBO 2", "^fibo-2-0-dev$", 50, (_command(False), _editor(False)), LAYOUT),
    Model("fibo2-edit-turbo", "FIBO 2 Edit Turbo", "^fibo-2-0-edit-turbo$", 4, (_command(True), _editor(True)), LAYOUT),
)
