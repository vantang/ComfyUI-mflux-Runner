"""Qwen-Image 2.1 can use one complete edit export for both generation and editing."""

from dataclasses import replace

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.control import Control
from ..tasks.edit import QwenEdit
from ..tasks.generation import Generate


def _generate():
    from mflux.models.qwen21.cli import qwen21_generate

    return qwen21_generate


def _edit():
    from mflux.models.qwen21.cli import qwen21_edit_generate

    return qwen21_edit_generate


def _control():
    from mflux.models.qwen21.cli import qwen21_controlnet_generate

    return qwen21_controlnet_generate


class QwenGenerate(Generate):
    def validate(self, job, image_count, default_steps):
        steps = super().validate(job, image_count, default_steps)
        guidance = job.get("guidance")
        if guidance is not None and guidance != 1 and (guidance < 1 or not job.get("negative_prompt")):
            raise ValueError("Qwen 2.1 generation uses guidance 1 or guidance above 1 with a negative prompt.")
        return steps


LAYOUT = IndexedExport(required_files=("processor/tokenizer.json",))
UNION = replace(LAYOUT, components=(*LAYOUT.components, "controlnet"),
                required_files=(*LAYOUT.required_files, *QwenEdit.required_files))


def _pair(turbo):
    suffix = "-turbo" if turbo else ""
    key = f"qwen-image-2.1{suffix}"
    label = "Qwen Image 2.1" + (" Turbo" if turbo else "")
    steps = 8 if turbo else 40
    options = dict(size_multiple=32, min_steps=2, fixed_guidance=turbo,
                   guidance=1.0, negative=not turbo, negative_above_one=True)
    commands = (
        QwenGenerate("mflux-generate-qwen-2.1", _generate, **options),
        QwenEdit("mflux-generate-qwen-2.1-edit", _edit, **options),
    )
    control = Control("mflux-generate-qwen-2.1-controlnet", _control, inpaint=True, **options)
    return (
        Model(key, label, f"^qwen-image-2-1{suffix}$", steps, commands, LAYOUT),
        Model(key + "-controlnet-union", label + " Union", f"^qwen-2-1{suffix}-controlnet$",
              steps, (control,), UNION),
    )


MODELS = (*_pair(False), *_pair(True))
