"""One explicit set of trusted model definitions for the host and the worker."""

import re
from dataclasses import dataclass
from pathlib import Path

from .adapters import check_dynamic_lora
from .assets import mount_assets, required_assets
from .exports import IndexedExport, Layout
from .tasks import Command

# A folder marked as a special variant must only match a definition for that variant.
VARIANTS = frozenset({"base", "kv", "raw", "controlnet", "bf16", "fp16", "fp8", "gguf"})


@dataclass(frozen=True)
class Model:
    key: str
    label: str
    pattern: str
    steps: int | None
    commands: tuple[Command, ...]
    layout: Layout = IndexedExport()


class Registry:
    def __init__(self, models):
        self.models = tuple(models)
        self._by_key = {}
        for model in self.models:
            if model.key in self._by_key:
                raise ValueError(f"Duplicate model {model.key}")
            tasks = [command.task for command in model.commands]
            if len(tasks) != len(set(tasks)):
                raise ValueError(f"Duplicate task for {model.key}")
            if not tasks or not model.layout.bits or (model.steps is not None and model.steps < 1):
                raise ValueError(f"Incomplete model {model.key}")
            re.compile(model.pattern)
            self._by_key[model.key] = model

    def model(self, key):
        if not isinstance(key, str) or key not in self._by_key:
            raise ValueError("Unsupported model family.")
        return self._by_key[key]

    def _matches(self, value):
        name = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
        # mflux-save uses <canonical>-mflux-qN[-loraNN]. Match the whole identity,
        # not a partial name that could resolve to another checkpoint in the family.
        name = re.sub(r"-(?:mflux-)?q[0-9]+(?:-lora[0-9]+)?$", "", name)
        name = re.sub(r"-mflux-fp8(?:-lora[0-9]+)?$", "", name)
        variants = VARIANTS.intersection(name.split("-"))
        keys = {
            m.key
            for m in self.models
            if variants.issubset(m.key.split("-"))
            and (m.key.replace(".", "-") == name or re.fullmatch(m.pattern, name))
        }
        if variants and not keys:
            raise ValueError("Unsupported model variant. Check the export and its model name.")
        return keys

    def identify(self, folder_name, manifest):
        matches = self._matches(folder_name)
        if manifest is not None:
            declared = manifest.get("base_model") or manifest.get("model_name")
            if not isinstance(declared, str) or not (keys := self._matches(declared)):
                raise ValueError(
                    "Unknown mflux export. Check base_model and model_name in mflux_model.json."
                )
            matches.update(keys)
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous model identity. Check the model folder and manifest.")
        return self.model(matches.pop())

    def plan(self, job, image_count):
        """Check the same constraints before launching a child and before importing mflux."""
        model = self.model(job["base_model"])
        if type(job["bits"]) is not int or job["bits"] not in model.layout.bits:
            raise ValueError("Unsupported quantization.")
        for command in model.commands:
            if command.task == job["task"]:
                return command, command.validate(job, image_count, model.steps)
        choices = ", ".join(command.task.title() for command in model.commands)
        raise ValueError(f"Unsupported task for {model.label}. Available tasks include {choices}.")

    def check_files(self, job, command):
        for name in getattr(command, "required_files", ()):
            if not (Path(job["model"]) / name).is_file():
                raise ValueError(f"Missing {name}. Use a complete local export for {command.task}.")

        return tuple(required_assets(job, command))

    def prepare_worker(self, job, root):
        """Install only model-defined local aliases, inside the disposable job directory."""
        model = self.model(job["base_model"])
        command, _ = self.plan(job, len(job["images"]))
        mount_assets(self.check_files(job, command), root)
        for path, _ in job.get("adapters", ()):
            check_dynamic_lora(model.key, path)
        prepare = getattr(model.layout, "prepare", None)
        if prepare is not None:
            prepare(Path(job["model"]), root)

    def invoke(self, job, cli):
        command, _ = self.plan(job, len(job["images"]))
        if hasattr(command, "invoke"):
            command.invoke(cli)
        else:
            cli.main()

    def invocation(self, job):
        command, steps = self.plan(job, len(job["images"]))
        return command.load_cli, command.arguments(dict(job, steps=steps))
