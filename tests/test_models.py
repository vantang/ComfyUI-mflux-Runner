"""Exercise actual mflux CLI validation with mocked model constructors. No model weights."""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from engine import REGISTRY, catalog
from engine.exports import BITS, INDEX, MANIFEST
from engine.tasks.generation import Edit, Generate
from fixtures import MODEL, krea_at, model_at


def job(folder, base, bits, images=(), edit=False):
    return dict(model=str(folder), base_model=base, bits=bits, adapters=[],
                steps=REGISTRY.model(base).steps, seed=42, width=768, height=1024,
                prompt="--output=foreign.png\nscene", images=list(images),
                image_strength=0.35, task="edit" if edit else "generate")


class Exports(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        home = Path(directory.name).resolve()
        ctx = patch.object(Path, "home", return_value=home)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.paths = SimpleNamespace(models_dir=str(home), folder_names_and_paths={})
        self.root = home / "mlx"

    def test_native_and_early_layouts(self):
        folders = [model_at(self.root), krea_at(self.root),
                   model_at(self.root, "krea-2-turbo-mflux-q8"),
                   model_at(self.root, "Z-Image-Turbo-Q5", 5),
                   model_at(self.root, "flux2-klein-9b-mflux-q4", 4),
                   model_at(self.root, "Klein-4B-Q3", 3)]
        self.assertEqual(list(catalog.choices(self.paths, "mlx")), [MODEL])
        self.assertEqual(set(catalog.choices(self.paths, "models")), {f.name for f in folders})
        expected = [("flux2-klein-4b", 8), ("krea-2", 6), ("krea-2", 8),
                    ("z-image-turbo", 5), ("flux2-klein-9b", 4), ("flux2-klein-4b", 3)]
        for f, info in zip(folders, expected):
            self.assertEqual(catalog.validate_model(f, "models"), info)
            self.assertEqual(catalog.select(self.paths, "models", f.name), str(f))
        (folders[1] / "weights.safetensors").unlink()
        with self.assertRaisesRegex(ValueError, "Missing weights"):
            catalog.select(self.paths, "models", folders[1].name)

    def test_manifest_renamed_folder_and_wrong_variant(self):
        model = model_at(self.root, "my-export", 4)
        meta = model / MANIFEST
        meta.write_text(json.dumps(dict(model_name="my-export", base_model="flux2-klein-9b", quantize=4)))
        self.assertEqual(catalog.validate_model(model, "models"), ("flux2-klein-9b", 4))
        meta.write_text(json.dumps(dict(model_name="my-export", base_model="flux2-klein-9b", quantize=6)))
        for name in ("krea-2-raw-kv-q8", "unrelated", "Z-Image-Unknown-Q8", "Z-Image-Turbo-Controlnet-Q8",
                     "FLUX.2-klein-base-3B-Q8", "flux2-klein-8b-kv-q8", "Klein-4B-Q4",
                     "Klein-4B-Klein-9B-Q8", "krea-2-turbo-q8-bf16", "Z-Image-Turbo-Union-Q8",
                     "Klein-4B-mystery-Q8", "FLUX.3-klein-4B-Q8"):
            model_at(self.root, name)
        foreign = model_at(self.root, "Klein-9B-Q8")
        (foreign / MANIFEST).write_text(json.dumps(dict(model_name="flux2-klein-4b")))
        self.assertFalse(catalog.choices(self.paths, "models"))
        for key in ("../my-export", str(model), "/tmp", "krea/Krea-2-Turbo", None):
            with self.assertRaises(ValueError):
                catalog.select(self.paths, "models", key)

    def test_mixed_weights_and_ambiguous_layout(self):
        model = krea_at(self.root)
        second = model / "transformer"
        second.mkdir()
        (second / INDEX).write_bytes((model / INDEX).read_bytes())
        with self.assertRaisesRegex(ValueError, "Two Krea"):
            catalog.validate_model(model, "models")
        (second / INDEX).unlink()
        index = model / "vae" / INDEX
        data = json.loads(index.read_text())
        data["metadata"]["quantization_level"] = "4"
        index.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            catalog.validate_model(model, "models")

    def test_worker_does_not_select_arbitrary_entry_points(self):
        args = job(self.root, "krea-2", 6)
        for changes in (dict(task="edit"), dict(base_model="evil.module"), dict(bits=2)):
            with self.assertRaises(ValueError):
                REGISTRY.invocation(dict(args, **changes))
        with self.assertRaises(ValueError):
            REGISTRY.model("evil.module")


@unittest.skipUnless(importlib.util.find_spec("mflux"), "Native CLI tests require mflux")
class NativeCommands(unittest.TestCase):
    def test_registered_generation_options_match_installed_mflux(self):
        """Check new families too, even before native constructor fixtures exist."""
        from mflux.cli.capabilities import describe_command, discover_commands

        installed = dict(discover_commands())
        for model in REGISTRY.models:
            for command in model.commands:
                if not isinstance(command, (Generate, Edit)):
                    continue
                with self.subTest(model=model.key, task=command.task):
                    module = installed[command.name]
                    self.assertEqual(command.load_cli().__name__, module)
                    info = describe_command(command.name, module)
                    self.assertEqual(info["coverage"], "full")
                    accepted = {
                        flag for option in info["options"]
                        if option["status"] in ("honored", "conditional")
                        for flag in (option["flag"], *option.get("aliases", ()))
                    }
                    edit = isinstance(command, Edit)
                    images = ["one.png"] if edit or command.img2img else []
                    data = job("local", model.key, model.layout.bits[0], images, edit)
                    if not model.steps:
                        data.update(steps=30, guidance=3.5)
                    if command.dynamic_lora:
                        data["adapters"] = [("style.safetensors", 0.4)]
                    _, args = REGISTRY.invocation(data)
                    flags = {arg.partition("=")[0] for arg in args if arg.startswith("--")}
                    self.assertEqual(flags - accepted, set())

    def test_mflux_recognizes_both_index_layouts_without_model_weights(self):
        import mlx.core as mx
        from mflux.models.common.weights.loading.weight_loader import WeightLoader
        from mflux.models.krea2.weights.krea2_weight_definition import Krea2WeightDefinition

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for model in (krea_at(root), model_at(root, "Krea-2-Turbo-Q8"),
                          model_at(root, "Klein-9B-Q4", 4), model_at(root, "Z-Image-Turbo-Q5", 5)):
                base, bits = catalog.validate_model(model, "models")
                folder = REGISTRY.model(base).layout.transformer(model)
                if base == "krea-2":
                    component = Krea2WeightDefinition._select_transformer_variant(model)
                    self.assertEqual(model / component.hf_subdir, folder)
                # One scalar per component exercises the installed shard reader. No network or model.
                for directory in (folder, model / "text_encoder", model / "vae"):
                    mx.save_safetensors(str(directory / "weights.safetensors"), {"dummy": mx.array([1])},
                                        metadata={"mflux_version": "0.24.0", "quantization_level": str(bits)})
                    result, quantize, version = WeightLoader._try_load_mflux_format(directory)
                    self.assertEqual((result["dummy"].item(), quantize, version), (1, bits, "0.24.0"))

    def test_real_cli_and_callback_contract(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"
        }):
            root = Path(tmp).resolve()
            refs = [str(root / f"image {i}.png") for i in (1, 2)]
            for ref in refs:
                Image.new("RGB", (64, 64)).save(ref)
            loras = [(str(root / "first adapter.safetensors"), 0.6), (str(root / "二.safetensors"), -0.25)]
            for p, _ in loras:
                Path(p).touch()
            for base, factory, name, scheduler in (
                ("flux2-klein-4b", "Flux2Klein", "FLUX.2-klein-4B", "flow_match_euler_discrete"),
                ("flux2-klein-9b", "Flux2Klein", "FLUX.2-klein-9B", "flow_match_euler_discrete"),
                ("krea-2", "Krea2", "Krea-2-Turbo", "er_sde"),
                ("z-image-turbo", "ZImage", "Z-Image-Turbo", "linear"),
            ):
                for bits in BITS:
                    folder = (krea_at(root, bits) if base == "krea-2"
                              else model_at(root, f"{name}-Q{bits}", bits))
                    modes = [(False, 0), (False, 1)]
                    if base in ("flux2-klein-4b", "flux2-klein-9b"):
                        modes += [(True, 1), (True, 2)]
                    for edit, count in modes:
                        with self.subTest(base=base, bits=bits, edit=edit, images=count):
                            data = job(folder, base, bits, refs[:count], edit)
                            data["adapters"] = loras if count else []
                            load_cli, arguments = REGISTRY.invocation(data)
                            cli = load_cli()
                            with patch.object(sys, "argv", arguments), patch.object(
                                cli, factory + ("Edit" if edit else "")
                            ) as constructor, contextlib.redirect_stdout(io.StringIO()):
                                opts = cli.build_parser().parse_args()
                                self.assertFalse(opts.low_ram)
                                self.assertEqual(opts.mlx_cache_limit_gb, 2.5)
                                self.assertFalse(opts.metadata)
                                cli.main()
                            constructor.assert_called_once()
                            loaded = constructor.call_args.kwargs
                            self.assertEqual(str(loaded["model_path"]), str(folder))
                            self.assertEqual(loaded["quantize"], bits)
                            self.assertEqual(loaded["model_config"].model_name.split("/")[-1], name)
                            if count:
                                self.assertFalse(loaded["bake_lora"])
                                self.assertEqual(list(map(str, loaded["lora_paths"])), [x[0] for x in loras])
                                self.assertEqual(loaded["lora_scales"], [x[1] for x in loras])
                            else:
                                self.assertFalse(loaded["lora_paths"])
                            model = constructor.return_value
                            registered = [type(c.args[0]).__name__ for c in model.callbacks.register.call_args_list]
                            self.assertIn("MemorySaver", registered)
                            self.assertNotIn("StepwiseHandler", registered)
                            model.generate_image.assert_called_once()
                            call = model.generate_image.call_args.kwargs
                            self.assertEqual(call["prompt"], data["prompt"])
                            self.assertEqual(call["scheduler"], scheduler)
                            self.assertEqual(call["num_inference_steps"], data["steps"])
                            if base != "z-image-turbo":
                                self.assertEqual(call["guidance"], 1.0)
                            else:
                                self.assertNotIn("--guidance", arguments)
                            if edit:
                                self.assertEqual(list(map(str, call["image_paths"])), refs[:count])
                            elif count:
                                self.assertEqual(str(call["image_path"]), refs[0])
                                self.assertEqual(call["image_strength"], 0.35)
                            model.generate_image.return_value.save.assert_called_once_with(
                                path="out.png", export_json_metadata=False
                            )
