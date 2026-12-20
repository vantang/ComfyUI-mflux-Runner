"""Control validation and companion lookup. No network, weights or inference."""

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cases import export_at, sample_job
from engine import REGISTRY
from engine.assets import ANNOTATORS, FILES
from engine.tasks.depth import _from_map

UNION = "z-image-turbo-controlnet-union-2.1"
QWEN = "qwen-image-2.1-controlnet-union"


class Controls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.work = self.root / "job"
        self.work.mkdir()

    def job(self, key, task, count, **options):
        model = REGISTRY.model(key)
        return sample_job(export_at(self.root, model), model, task, count, **options)

    def test_control_options(self):
        for key, task, count, fields in (
            ("dev-controlnet-canny", "control", 3, dict(has_source=True)),
            ("dev-controlnet-upscaler", "control_upscale", 0, {}),
            (QWEN, "control", 1, dict(has_source=True)),
            (QWEN, "control", 1, dict(guidance=0.5)),
            (QWEN, "control", 2, dict(has_control=False, has_source=True, strength=0.5)),
            ("dev-depth", "depth", 1, dict(estimate=False, strength=0.3)),
            ("krea-2", "depth", 1, dict(estimate=1)),
            ("depth-pro", "depth_map", 2, {}),
            ("depth-pro", "depth_map", 1, dict(adapters=[("style", 0.1)])),
            (UNION, "union", 1, dict(controls=[])),
            (UNION, "union", 11, dict(controls=[("pose", 1)] * 11)),
            (UNION, "union", 1, dict(controls=[("file", 1)])),
            (UNION, "union", 1, dict(controls=[("pose", float("nan"))])),
        ):
            with self.subTest(model=key, fields=fields), self.assertRaises(ValueError):
                REGISTRY.invocation(self.job(key, task, count, **dict({"strength": 1}, **fields)))

    def test_heatmap_bounds(self):
        options = dict(steps=4, concept="window", layers="1, 10,18", timesteps="")
        for changes in (
            dict(concept=" "), dict(layers="-1"), dict(layers="4,4"),
            dict(layers="19"), dict(layers="1,"), dict(timesteps="2.5"),
            dict(timesteps="4"), dict(timesteps="3"), dict(image_strength=1),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                REGISTRY.invocation(self.job("dev", "concept", 1, **dict(options, **changes)))
        with self.assertRaisesRegex(ValueError, "one source"):
            REGISTRY.invocation(self.job("dev", "concept_image", 0, **options))

    def test_missing_weights_early_and_only_if_used(self):
        for model, estimate, required in (
            ("krea-2", True, "depth-pro"),
            ("krea-2", False, "krea-2-depth"),
            ("dev-depth", True, "depth-pro"),
            ("dev-depth", False, None),
        ):
            job = self.job(model, "depth", 1, estimate=estimate, strength=1)
            guard = self.assertRaisesRegex(ValueError, required) if required else contextlib.nullcontext()
            with self.subTest(model=model, estimate=estimate), guard:
                REGISTRY.prepare_worker(job, self.work)
        for kind in ("hed", "depth", "pose", "mlsd", "canny", "depth_map", "pose_map"):
            job = self.job(UNION, "union", 1, controls=[(kind, 0.3)], strength=1)
            guard = self.assertRaisesRegex(ValueError, FILES[kind]) if kind in FILES else contextlib.nullcontext()
            with self.subTest(kind=kind), guard:
                REGISTRY.prepare_worker(job, self.work)
        self.assertFalse(list(self.work.iterdir()))

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native Union encoding requires mflux")
    def test_prepared_maps_reach_union_vae_without_estimators(self):
        import mlx.core as mx
        from mflux.models.z_image.variants.controlnet import controlnet_util as util
        from PIL import Image

        controls = [("pose_map", 0.9), ("canny", 0.4), ("depth_map", 0.65)]
        data = self.job(UNION, "union", len(controls), controls=controls, strength=1, width=64, height=80)
        REGISTRY.prepare_worker(data, self.work)
        loader, argv = REGISTRY.invocation(data)
        cli = loader()
        with contextlib.chdir(self.work), patch.object(sys, "argv", argv), \
                patch.object(cli, "ZImageTurboControlnet") as factory, contextlib.redirect_stdout(io.StringIO()):
            REGISTRY.invoke(data, cli)
        specs = factory.return_value.generate_image.call_args.kwargs["controls"]
        self.assertEqual([(s.type.value, s.strength) for s in specs], controls)
        self.assertEqual([str(s.image_path) for s in specs], data["images"])

        class Encoder:
            @staticmethod
            def encode(_image):
                return mx.zeros((1, 16, 1, 10, 8))

        with patch.object(util, "_get_openpose", side_effect=AssertionError("unexpected pose detector")), \
                patch.object(util, "_get_depth_pro", side_effect=AssertionError("unexpected depth estimator")):
            result = util.ZImageControlnetUtil.encode_controls(vae=Encoder(), width=64, height=80, controls=specs)
        for i in (0, 2):
            with Image.open(data["images"][i]) as source:
                self.assertEqual(result.images[i].tobytes(), source.tobytes())
        self.assertIsNone(result.images[1].getbbox())  # Canny on a solid source still runs.
        self.assertEqual(result.strengths, [0.9, 0.4, 0.65])

    def companion_job(self):
        controls = [("pose", 0.25), ("hed", 1.0), ("depth", 0.75), ("hed", 0.25)]
        data = self.job(UNION, "union", len(controls), strength=0.7, controls=controls)
        for relative in FILES.values():
            path = self.root / relative
            path.parent.mkdir(exist_ok=True)
            path.touch()
        return data

    def test_local_cache_is_per_job_and_deduplicated(self):
        data = self.companion_job()
        for directory in (self.work, self.root / "other"):
            REGISTRY.prepare_worker(data, directory)
            aliases = {p.resolve() for p in directory.rglob("*") if p.is_symlink()}
            self.assertEqual(aliases, {self.root / FILES[key] for key in ("hed", "pose", "depth")})

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native cache readers require mflux")
    def test_native_cache_lookups(self):
        from huggingface_hub import try_to_load_from_cache
        from mflux.models.common.resolution.model_revisions import ModelRevisions
        from mflux.models.common.weights.loading import weight_loader
        from mflux.models.depth_pro.weights.depth_pro_weight_definition import DepthProWeightDefinition

        REGISTRY.prepare_worker(self.companion_job(), self.work)
        repo = "lllyasviel/Annotators"
        self.assertEqual(ModelRevisions.get(repo), ANNOTATORS)
        for key in ("hed", "pose"):
            path = self.root / FILES[key]
            cached = try_to_load_from_cache(repo, path.name, cache_dir=self.work / "hub", revision=ANNOTATORS)
            self.assertEqual(Path(cached).resolve(), path)
        depth = DepthProWeightDefinition.get_components()[0]
        with patch.object(weight_loader, "MFLUX_CACHE_DIR", self.work / "mflux-cache"), \
                patch("urllib.request.urlretrieve") as fetch:
            cached = weight_loader.WeightLoader._download_from_url(depth.download_url, depth.name)
            fetch.assert_not_called()
            self.assertEqual(cached.resolve(), self.root / FILES["depth"])

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native depth adapter requires mflux")
    def test_precomputed_map_does_not_construct_depth_pro(self):
        from mflux.models.flux import flux_initializer
        from mflux.models.flux.cli import flux_generate_depth
        from mflux.models.flux.variants.depth.depth_util import DepthUtil

        with patch.object(flux_initializer.FluxInitializer, "init", autospec=True) as init, \
                patch.object(flux_initializer, "DepthPro") as estimator:
            model = _from_map(flux_generate_depth, quantize=4, model_path="local", bake_lora=False)
            init.assert_called_once()
            self.assertIs(init.call_args.kwargs["model"], model)
            self.assertIn("dev-depth", init.call_args.kwargs["model_config"].aliases)
            self.assertFalse(init.call_args.kwargs["bake_lora"])
            ready = self.work / "ready.png"
            ready.touch()
            result = DepthUtil.get_or_create_depth_map(model.depth_pro, depth_map_path=ready)
            self.assertEqual(result, (ready, None))
            estimator.assert_not_called()

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native depth CLI requires mflux")
    def test_auxiliary_depth_cli(self):
        data = self.job("depth-pro", "depth_map", 1)
        source = self.work / "input-0.png"
        Path(data["images"][0]).rename(source)
        data["images"] = [str(source)]
        REGISTRY.prepare_worker(data, self.work)
        loader, argv = REGISTRY.invocation(data)
        cli = loader()
        with contextlib.chdir(self.work), patch.object(sys, "argv", argv), \
                patch.object(cli, "DepthPro", autospec=True) as factory, contextlib.redirect_stdout(io.StringIO()):
            create = factory.return_value.create_depth_map
            create.return_value.depth_image.save.side_effect = lambda path: path.touch()
            REGISTRY.invoke(data, cli)
            factory.assert_called_once_with(quantize=None)
            self.assertEqual(Path(create.call_args.kwargs["image_path"]), source)
            self.assertTrue(Path("out.png").is_file())
            self.assertFalse(Path("input-0_depth.png").exists())
