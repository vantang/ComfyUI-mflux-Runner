"""Keep FIBO prompts local. The plain-text CLI fallback would load a separate VLM."""

import json
from dataclasses import dataclass

from ..registry import Model
from ..tasks.edit import FiboEdit
from ..tasks.generation import Generate


def _generate():
    from mflux.models.fibo.cli import fibo_generate

    return fibo_generate


def caption(prompt):
    if prompt.lstrip().startswith(("{", "[")):
        try:
            obj = json.loads(prompt)
        except (ValueError, RecursionError) as exc:
            raise ValueError("Invalid FIBO JSON caption.") from exc
        if not isinstance(obj, dict) or not obj:
            raise ValueError("Use a nonempty FIBO caption object.")
        return prompt
    return json.dumps({"short_description": prompt}, ensure_ascii=False)


@dataclass(frozen=True)
class FiboGenerate(Generate):
    def validate(self, job, image_count, default_steps):
        caption(job["prompt"])
        return super().validate(job, image_count, default_steps)

    def arguments(self, job):
        return super().arguments(dict(job, prompt=caption(job["prompt"])))


def _command(guidance):
    return FiboGenerate("mflux-generate-fibo", _generate, guidance=guidance, negative=True,
                        dynamic_lora=False)


def _edit():
    from mflux.models.fibo.cli import fibo_edit

    return fibo_edit


MODELS = (
    Model("fibo", "FIBO", "^fibo$", 50, (_command(5.0),)),
    Model("fibo-edit", "FIBO Edit", "^fibo-edit$", 50,
          (FiboEdit("mflux-generate-fibo-edit", _edit),)),
    Model("fibo-edit-rmbg", "FIBO Remove Background", "^fibo-edit-rmbg$", 10,
          (FiboEdit("mflux-generate-fibo-edit", _edit, guidance=1.0, allow_blank=True),)),
    Model("fibo-lite", "FIBO Lite", "^fibo-lite$", 8, (_command(1.0),)),
)
