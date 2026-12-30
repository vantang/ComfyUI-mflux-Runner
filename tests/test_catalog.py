import json
import tempfile
import unittest
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import runtime
from engine import catalog
from engine.exports import INDEX
from fixtures import MODEL, NIJI, model_at


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        ctx = patch.object(Path, "home", return_value=self.home)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.active = self.home / "ComfyUI/models"
        self.legacy = self.home / "ComfyUI-Shared/models"
        self.registered = self.home / "User Models"
        self.paths = SimpleNamespace(
            folder_names_and_paths={"mlx": ([str(self.registered)], set())},
            models_dir=str(self.active),
        )

    def test_first_registered_root_wins(self):
        self.assertEqual(catalog.choices(self.paths, "mlx"), {})
        for directory in (self.legacy / "mlx", self.active / "mlx", self.registered):
            model = model_at(directory)
            self.assertEqual(catalog.select(self.paths, "mlx", MODEL), str(model))
        self.assertEqual(list(catalog.choices(self.paths, "mlx")), [MODEL])

    def test_invalid_and_unsupported_models(self):
        model_at(self.registered, "Klein-4B-Q4", bits=4)
        model_at(self.registered, "Klein-14B-Q8")
        model_at(self.registered, "Klein-4B-Base-Q8")
        model_at(self.registered, "Klein-4B-mflux-q8")
        index = self.registered / "Klein-4B-mflux-q8/transformer" / INDEX
        for malformed in ("{", "[]", '{"metadata":"8"}'):
            index.write_text(malformed)
            self.assertEqual(catalog.choices(self.paths, "mlx"), {})
        model_at(self.registered, bits="8")
        self.assertEqual(list(catalog.choices(self.paths, "mlx")), [MODEL])

    def test_incomplete_export(self):
        model = model_at(self.registered)
        for item in ("tokenizer/tokenizer.json", "text_encoder/weights.safetensors",
                     "vae/weights.safetensors", "transformer/weights.safetensors"):
            (model / item).unlink()
            with self.assertRaisesRegex(ValueError, item):
                catalog.select(self.paths, "mlx", MODEL)
            (model / item).touch()
        index = model / "transformer" / INDEX
        for invalid in ({}, {"k": 123}, {"k": "../other.safetensors"}, {"k": "/bad.safetensors"}):
            index.write_text(json.dumps({"metadata": {"quantization_level": 8}, "weight_map": invalid}))
            with self.assertRaises(ValueError):
                catalog.select(self.paths, "mlx", MODEL)

    def test_nested_loras_and_untrusted_keys(self):
        lora = self.active / "loras" / "style (v1)" / NIJI
        lora.parent.mkdir(parents=True)
        lora.touch()
        lora.with_suffix(".pt").touch()
        key = "style (v1)/" + NIJI
        self.assertEqual(catalog.choices(self.paths, "loras"), {key: str(lora)})
        for invalid in ("", None, [], "../" + key, str(lora), "--lora", "https://example.invalid"):
            with self.assertRaises(ValueError) as caught:
                catalog.select(self.paths, "loras", invalid)
            self.assertNotIn(str(self.home), str(caught.exception))
        lora.unlink()
        with self.assertRaisesRegex(ValueError, "No LoRA"):
            catalog.select(self.paths, "loras", key)


class Readiness(unittest.TestCase):
    def test_runtime_versions(self):
        with patch.object(runtime.sys, "platform", "darwin"), patch.object(
            runtime.platform, "machine", return_value="arm64"
        ), patch.object(runtime.metadata, "version") as version, patch.object(
            runtime.metadata, "requires", return_value=["torch>=2.13,<3", "transformers>=5.5,<6"]
        ):
            version.side_effect = PackageNotFoundError("mflux")
            self.assertIn("Missing mflux", runtime.runtime_error())
            version.side_effect = ["0.24.0", "0.31.0"]
            self.assertIn("Incompatible mlx", runtime.runtime_error())
            version.side_effect = ["0.24.0", "0.32.5", "2.12.0"]
            self.assertIn("mflux requires torch", runtime.runtime_error())
            version.side_effect = ["0.24.0", "0.32.5", "2.13.0", "5.24.1"]
            self.assertIsNone(runtime.runtime_error())

    def test_non_native_python(self):
        for platform, arch in (("darwin", "x86_64"), ("linux", "arm64"), ("win32", "arm64")):
            with self.subTest(platform=platform, arch=arch), patch.object(
                runtime.sys, "platform", platform
            ), patch.object(runtime.platform, "machine", return_value=arch), patch.object(
                runtime.metadata, "version"
            ) as version:
                self.assertIn("Apple Silicon", runtime.runtime_error())
                version.assert_not_called()
