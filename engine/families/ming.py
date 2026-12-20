"""Ming saves a global quantization level and recovers mixed layers from their shapes."""

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.generation import Generate


def _generate():
    from mflux.models.ming_image.cli import ming_image_generate

    return ming_image_generate


LAYOUT = IndexedExport(
    components=("mllm", "connector", "mlp", "transformer", "vae"),
    required_files=("mllm/tokenizer.json",),
)
COMMAND = Generate("mflux-generate-ming", _generate, guidance=None, img2img=False, dynamic_lora=False)
MODELS = (
    Model("ming-image-design", "Ming Design", "^ming-image-(0-1-)?design$", 12, (COMMAND,), LAYOUT),
)
