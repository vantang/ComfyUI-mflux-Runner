from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Edit, Generate


def _generate():
    from mflux.models.flux3.cli import flux3_generate

    return flux3_generate


def _edit():
    from mflux.models.flux3.cli import flux3_edit_generate

    return flux3_edit_generate


def _commands(base=False):
    return (
        Generate("mflux-generate-flux3", _generate, guidance=None, allow_guidance=base, img2img=False),
        Edit("mflux-generate-flux3-edit", _edit, guidance=None, allow_guidance=base, max_images=10),
    )


LAYOUT = IndexedExport(required_files=("text_encoder/tokenizer.json",))
MODELS = (
    Model("flux3-image-klein", "FLUX 3 Klein", "^flux-?3-image-klein$", 16, _commands(), LAYOUT),
    Model("flux3-image-klein-base", "FLUX 3 Base", "^flux-?3-image-klein-base$", 50, _commands(True), LAYOUT),
)
