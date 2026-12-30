"""Public node arguments and the host-side job boundary, without a ComfyUI install."""

import importlib.util
import inspect
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from fixtures import MODEL, NIJI, model_at

ROOT = Path(__file__).resolve().parents[1]


class JobInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.root))
        self.model = model_at(self.root / "mlx")
        self.lora = self.root / "loras" / NIJI
        self.lora.parent.mkdir()
        self.lora.touch()
        self.paths = SimpleNamespace(models_dir=str(self.root), folder_names_and_paths={})

        # Only stub UI imports and the final inference call. Use the real loaders,
        # configuration, task planning and validation on a tiny export.
        io = SimpleNamespace(Custom=str, ComfyNode=object, NodeOutput=lambda x: x)
        self.enterContext(patch.dict(sys.modules, {
            "comfy_api": SimpleNamespace(), "comfy_api.latest": SimpleNamespace(io=io, ComfyExtension=object),
            "comfy": SimpleNamespace(),
            "comfy.utils": SimpleNamespace(ProgressBar=lambda _: SimpleNamespace(update_absolute=None)),
            "folder_paths": self.paths, "nodes": SimpleNamespace(before_node_execution=None),
            "torch": SimpleNamespace(), "numpy": SimpleNamespace(),
        }))
        spec = importlib.util.spec_from_file_location("_runner_job_test", ROOT / "__init__.py")
        self.package = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.package
        spec.loader.exec_module(self.package)
        self.execution = self.package.comfy_nodes.execution
        self.enterContext(patch.object(self.execution.runtime, "runtime_error", return_value=None))
        self.submitted = []
        self.enterContext(patch.object(self.execution, "run", lambda job, *_: self.submitted.append(job)))
        self.pipeline = self.package.Adapter.execute(self.package.Local.execute(MODEL), NIJI, 0.5)
        self.settings = dict(prompt="window", width=128, height=128, steps=4, seed=42)

    def edit(self, **extra):
        self.execution.execute_job("edit", self.pipeline, [Image.new("RGB", (80, 64))],
                                   **self.settings, **extra)

    def test_loader_controls_model_precision_and_adapters(self):
        self.edit(guidance=-1)
        job, = self.submitted
        self.assertEqual(job["model"], str(self.model))
        self.assertEqual(job["base_model"], "flux2-klein-4b")
        self.assertEqual(job["bits"], 8)
        self.assertEqual(job["adapters"], ((str(self.lora), 0.5),))
        self.assertEqual(job["source_size"], (80, 64))
        self.assertIsNone(job["guidance"])

    def test_job_rejects_loader_fields_internal_metadata_and_unrelated_options(self):
        for key, value in dict(model="other", base_model="flux2-klein-9b", bits=4, adapters=(),
                               roots={}, source_size=(1, 1), flags=[], controls=(), extra=None).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.edit(**{key: value})
        self.assertFalse(self.submitted)

    def test_professional_nodes_do_not_accept_undeclared_inputs(self):
        for name in ("ReferenceEdit", "Fill", "Redux", "Control", "ControlUpscale", "DepthControl",
                     "InContext", "TryOn", "Union", "Concept"):
            execute = getattr(self.package, name).execute
            for key in ("model", "base_model", "bits", "adapters", "roots", "images", "task", "unknown"):
                with self.subTest(node=name, key=key), self.assertRaises(TypeError):
                    inspect.signature(execute).bind_partial(**{key: None})

    def test_changed_model_and_adapter_paths_stop_before_submission(self):
        other = self.root / "other"
        other.mkdir()
        for path in (self.model, self.lora):
            with self.subTest(name=path.name):
                replacement = other / path.name
                path.rename(replacement)
                path.symlink_to(replacement)
                try:
                    with self.assertRaises(ValueError):
                        self.edit()
                finally:
                    path.unlink()
                    replacement.rename(path)
        self.assertFalse(self.submitted)

    def test_model_identity_must_still_match_the_loader(self):
        original = self.pipeline
        for changes in (dict(base_model="flux2-klein-9b"), dict(bits=4)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.pipeline = replace(original, **changes)
                self.edit()
        self.assertFalse(self.submitted)

    def test_unregistered_model_or_adapter_rejected_even_if_the_file_is_valid(self):
        original = self.pipeline
        other = self.root / "not registered"
        model = model_at(other)
        (other / NIJI).touch()
        for changes in (dict(model=str(model)), dict(adapters=((str(other / NIJI), 0.2),))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.pipeline = replace(original, **changes)
                self.edit()
        self.assertFalse(self.submitted)

    def test_chained_adapters_keep_order_across_registered_roots(self):
        extra = self.root / "Shared styles"
        extra.mkdir()
        second = extra / "b.safetensors"
        second.touch()
        self.paths.folder_names_and_paths["loras"] = ([str(extra)], set())
        self.pipeline = self.package.Adapter.execute(self.pipeline, second.name, -0.2)
        self.edit()
        job, = self.submitted
        self.assertEqual(job["adapters"], ((str(self.lora), 0.5), (str(second), -0.2)))
        self.paths.folder_names_and_paths.clear()
        with self.assertRaises(ValueError):
            self.edit()
        self.assertEqual(len(self.submitted), 1)
