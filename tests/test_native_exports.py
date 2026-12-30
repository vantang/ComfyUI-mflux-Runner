"""Exercise mflux's own save layout and shard reader with scalar markers only."""

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cases import export_at, sample_job

from engine import REGISTRY, catalog


@unittest.skipUnless(importlib.util.find_spec("mflux"), "Native save definitions require mflux")
class NativeExports(unittest.TestCase):
    def test_lens_resolves_both_companions_locally_and_cleans_aliases(self):
        from mflux.models.common.resolution.path_resolution import PathResolution
        from mflux.models.lens.variants.txt2img.lens_image import DEFAULT_ENCODER_REPO, VAE_REPO

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            model = REGISTRY.model("lens-turbo")
            bundle = export_at(root, model)
            data = sample_job(bundle, model, "generate")
            with tempfile.TemporaryDirectory(dir=root) as work, contextlib.chdir(work), \
                    patch("mflux.models.common.resolution.path_resolution.snapshot_download",
                          side_effect=AssertionError("unexpected Hub fallback")):
                REGISTRY.prepare_worker(data, Path(work))
                self.assertEqual(PathResolution.resolve(DEFAULT_ENCODER_REPO).resolve(), bundle / "encoder")
                self.assertEqual(PathResolution.resolve(VAE_REPO).resolve(), bundle)
            self.assertFalse(Path(work).exists())
            self.assertEqual(catalog.validate_model(bundle, "models"), ("lens-turbo", 0))

    @staticmethod
    def read_components(key, definition, path):
        from mflux.models.common.config.model_config import ModelConfig
        from mflux.models.common.weights.loading.weight_loader import WeightLoader
        from mflux.models.flux.flux_initializer import FluxInitializer

        # Redux has a combined *save* definition, but its two parts are
        # resolved separately at load time. ControlNet does the same.
        if key == "dev-redux":
            yield FluxInitializer._load_weights(str(path))
            yield FluxInitializer._load_redux_weights(str(path))
        elif key in ("dev-controlnet-canny", "schnell-controlnet-canny", "dev-controlnet-upscaler"):
            yield FluxInitializer._load_weights(str(path))
            _, control = FluxInitializer._load_controlnet_weights(ModelConfig.from_name(key), str(path))
            yield control
        else:
            yield WeightLoader.load(definition, model_path=str(path))

    def test_native_round_trip_by_component(self):
        import mlx.core as mx
        from mflux.models.common.checking.model_checker import ModelChecker
        from mflux.models.common.cli.save import MODEL_CLASSES, UNSUPPORTED_MODELS
        from mflux.models.common.weights.loading.weight_definition import ComponentDefinition
        from mflux.models.common.weights.loading.weight_loader import WeightLoader
        from mflux.models.common.weights.saving.model_saver import ModelSaver
        from mflux.models.common.weights.saving.saved_model_info import SaveTarget
        from mflux.models.qwen21.weights.qwen_image21_weight_definition import QwenImage21WeightDefinition

        self.assertEqual(set(UNSUPPORTED_MODELS), {"lens-turbo", "krea-2-controlnet-depth"})
        self.assertEqual(set(MODEL_CLASSES), {m.key for m in REGISTRY.models} - {"lens-turbo", "depth-pro"})

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            root = Path(tmp).resolve()
            for key in MODEL_CLASSES:
                model = REGISTRY.model(key)
                # The 2.1 edit export contains all the generation and vision components.
                definition = (QwenImage21WeightDefinition if key in ("qwen-image-2.1", "qwen-image-2.1-turbo")
                              else ModelChecker._definition_for(key))
                with self.subTest(key=key):
                    dirs = ComponentDefinition.save_subdirs(definition.get_components())
                    components = set(model.layout.components)
                    if key.startswith("krea-2"):
                        components.remove("transformer")
                        components.add("")
                    self.assertEqual(set(dirs.values()), components)
                    tokenizers = {t.hf_subdir for t in definition.get_tokenizers()}
                    required = (*model.layout.required_files, *(a[0] for a in model.layout.alternatives))
                    self.assertTrue(tokenizers <= {Path(f).parent.as_posix() for f in required})
                    for bits in ((4, 0) if 0 in model.layout.bits else (4,)):
                        name = SaveTarget._registry_name(key)
                        label = SaveTarget.precision_label(key, bits or None)
                        path = root / f"{name}-mflux-{label}"
                        for f in (*required, *(f for cmd in model.commands for f in getattr(cmd, "required_files", ()))):
                            (path / f).parent.mkdir(parents=True, exist_ok=True)
                            (path / f).write_text("{}")
                        markers = {directory: i for i, directory in enumerate(sorted(components), start=1)}
                        for directory, marker in markers.items():
                            values = {"sentinel": mx.array([marker])}
                            if key.startswith("seedvr2") and directory == "transformer":
                                values["blocks"] = [{"marker": mx.array([0])} for _ in range(model.layout.blocks)]
                            component = SimpleNamespace(parameters=values.copy)
                            ModelSaver._save_weights(str(path), bits or None, component, directory)
                            read, stored, version = WeightLoader._try_load_mflux_format(path / directory)
                            self.assertEqual(read["sentinel"].item(), marker)
                            self.assertEqual(stored, bits or None)
                            self.assertTrue(version.startswith("0.24."))
                        self.assertEqual(catalog.validate_model(path, "models"), (key, bits))
                        # Exercise the native resolver as well. A shard that loads in
                        # isolation may not be the one selected by the whole export.
                        with patch("mflux.models.common.resolution.path_resolution.snapshot_download",
                                   side_effect=AssertionError("unexpected Hub fallback")), \
                                patch.object(WeightLoader, "_download_from_url",
                                             side_effect=AssertionError("unexpected URL fallback")):
                            found = {}
                            for loaded in self.read_components(key, definition, path):
                                self.assertEqual(loaded.meta_data.quantization_level, bits or None)
                                found.update({name: values["sentinel"].item()
                                              for name, values in loaded.components.items()})
                        self.assertEqual(found, {name: markers[directory] for name, directory in dirs.items()})
