"""A new family must use the same discovery, task and worker path as built-ins."""

import json
import tempfile
import unittest
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import model_at

from engine import REGISTRY, catalog
from engine.exports import IndexedExport
from engine.registry import Model, Registry
from engine.tasks.generation import Generate
from scripts.model_matrix import NODES, OUT, measured_routes, render


@dataclass(frozen=True)
class Resize:
    """A fixture for a future task with no prompt, guidance, or text inputs."""

    load_cli: Mock
    task = "resize"

    def validate(self, job, image_count, default_steps):
        if image_count != 1 or job["factor"] not in (2, 3):
            raise ValueError("Expected one image and a scale factor.")
        return 1

    def arguments(self, job):
        return ["example-resize", "--source", job["images"][0], "--factor", str(job["factor"])]


class ExtensionContract(unittest.TestCase):
    def setUp(self):
        self.load = Mock()
        self.text = Generate(
            "mflux-generate-example",
            self.load,
            guidance=None,
            img2img=False,
            dynamic_lora=False,
            size_multiple=32,
        )
        self.example = Model(
            key="example-small",
            label="Example",
            pattern=r"\bexample-small\b",
            steps=6,
            commands=(self.text,),
            layout=IndexedExport(bits=(4,), components=("transformer", "text_encoder")),
        )
        self.registry = Registry((*REGISTRY.models, self.example))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        ctx = patch.object(Path, "home", return_value=root)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.paths = SimpleNamespace(models_dir=str(root), folder_names_and_paths={})
        self.folder = model_at(root / "mlx", "Example-Small-Q4", bits=4)
        for path in (self.folder / "vae").iterdir():
            path.unlink()
        (self.folder / "vae").rmdir()
        self.job = dict(
            base_model=self.example.key,
            bits=4,
            task="generate",
            model=str(self.folder),
            prompt="--output=ignored.png",
            seed=11,
            width=512,
            height=512,
            images=[],
            adapters=[],
            steps=0,
        )

    def test_one_family_extends_both_catalog_and_dispatch(self):
        # No change to the application registry, ComfyUI, or the worker is needed.
        self.assertFalse(catalog.choices(self.paths, "models"))
        with patch.object(catalog, "REGISTRY", self.registry):
            self.assertEqual(catalog.choices(self.paths, "models"), {self.folder.name: str(self.folder)})
            self.assertFalse(catalog.choices(self.paths, "mlx"))
            self.assertEqual(catalog.validate_model(self.folder, "models"), ("example-small", 4))
            self.assertEqual(catalog.select(self.paths, "models", self.folder.name), str(self.folder))
        command, steps = self.registry.plan(self.job, image_count=0)
        self.assertEqual(steps, 6)
        self.assertIs(command, self.text)
        load, args = self.registry.invocation(self.job)
        self.load.assert_not_called()
        self.assertIs(load, self.load)
        self.assertEqual(args[0], "mflux-generate-example")
        self.assertEqual(args[args.index("--steps") + 1], "6")
        self.assertIn("--prompt=--output=ignored.png", args)
        self.assertNotIn("--guidance", args)
        self.assertNotIn("--image", args)
        self.assertEqual(self.job["steps"], 0)

    def test_reject_unsupported_inputs_before_import(self):
        for changes in (
            dict(task="edit"),
            dict(task="foreign.module"),
            dict(bits=8),
            dict(adapters=[("/example.safetensors", 1)]),
            dict(images=["/image.png"]),
            dict(base_model="foreign.module"),
            dict(task=None),
            dict(width=528),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.registry.invocation(dict(self.job, **changes))
        self.load.assert_not_called()

    def test_reject_duplicate_models_and_tasks(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            Registry((self.example, self.example))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            Registry((replace(self.example, commands=(self.text, self.text)),))

    def test_builtin_keys_resolve_from_explicit_manifests(self):
        for model in REGISTRY.models:
            with self.subTest(model=model.key):
                self.assertIs(REGISTRY.identify("renamed", {"base_model": model.key}), model)

    def test_model_tables_include_every_task_and_match_the_current_registry(self):
        tasks = {cmd.task for model in REGISTRY.models for cmd in model.commands}
        self.assertEqual(set(NODES), tasks)
        self.assertEqual(OUT.read_text(), render(), "Regenerate with python -B -m scripts.model_matrix")

    def test_m5_evidence_is_scoped_to_model_task_and_precision(self):
        routes = measured_routes((model, cmd) for model in REGISTRY.models for cmd in model.commands)
        self.assertEqual(routes[("flux2-klein-4b", "edit")], "Q8")
        self.assertEqual(routes[("z-image-turbo-controlnet-union-2.1", "union")], "Q4")
        self.assertEqual(routes[("schnell", "concept_image")], "Q4")
        self.assertNotIn(("z-image-turbo", "generate"), routes)
        self.assertNotIn(("schnell", "control"), routes)
        self.assertNotIn(("seedvr2-7b", "upscale"), routes)

    def test_new_task_owns_its_arguments(self):
        resize = Resize(Mock())
        custom = replace(self.example, commands=(self.text, resize))
        registry = Registry((custom,))
        job = dict(base_model=custom.key, task="resize", bits=4, images=["/one.png"], factor=2)
        load, args = registry.invocation(job)
        self.assertIs(load, resize.load_cli)
        self.assertEqual(args, ["example-resize", "--source", "/one.png", "--factor", "2"])
        with self.assertRaisesRegex(ValueError, "one image"):
            registry.invocation(dict(job, images=[]))
        resize.load_cli.assert_not_called()

    def test_variant_needs_an_explicit_definition(self):
        name = "Example-Small-Base-Q4"
        with self.assertRaisesRegex(ValueError, "variant"):
            self.registry.identify(name, {"base_model": "example-small"})
        base = replace(self.example, key="example-small-base", pattern=r"\bexample-small-base\b")
        extended = Registry((*self.registry.models, base))
        self.assertIs(extended.identify(name, None), base)
        self.assertIs(extended.identify("example-small-Q4", None), self.example)

    def test_alias_collision_does_not_pick_first(self):
        other = replace(self.example, key="other-small")
        with patch.object(catalog, "REGISTRY", Registry((self.example, other))):
            self.assertFalse(catalog.choices(self.paths, "models"))
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                catalog.validate_model(self.folder, "models")

    def test_manifest_cannot_hide_mismatched_export(self):
        (self.folder / "mflux_model.json").write_text(json.dumps({"base_model": "krea-2"}))
        with patch.object(catalog, "REGISTRY", self.registry):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                catalog.validate_model(self.folder, "models")
