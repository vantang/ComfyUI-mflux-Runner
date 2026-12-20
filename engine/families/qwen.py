from ..registry import Model
from ..tasks.generation import Edit, Generate


def _generate():
    from mflux.models.qwen.cli import qwen_image_generate

    return qwen_image_generate


GENERATE = Generate("mflux-generate-qwen", _generate, guidance=None, negative=True)


def _edit():
    from mflux.models.qwen.cli import qwen_image_edit_generate

    return qwen_image_edit_generate


EDIT = Edit("mflux-generate-qwen-edit", _edit, guidance=None, negative=True, max_images=10)
MODELS = (
    Model("qwen-image", "Qwen Image 2512", "^qwen-image(-2512)?$", 20, (GENERATE,)),
    Model("qwen-image-edit", "Qwen Edit 2509", "^qwen-image-edit(-2509)?$", 20, (EDIT,)),
    Model("qwen-image-edit-2511", "Qwen Edit 2511", "^qwen-image-edit-2511$", 20, (EDIT,)),
)
