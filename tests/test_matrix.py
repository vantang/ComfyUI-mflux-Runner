"""Validation and native CLI integration. Replace the model before its constructor runs."""

import contextlib
import importlib.util
import inspect
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from cases import export_at, sample_job
from engine import REGISTRY, catalog
from engine.adapters import check_dynamic_lora
from engine.tasks.generation import Generate

FACTORIES = {
    "mflux-generate-controlnet": "Flux1Controlnet",
    "mflux-upscale-controlnet": "Flux1Controlnet",
    "mflux-generate-depth": "Flux1Depth",
    "mflux-generate-krea2-controlnet": "Krea2Controlnet",
    "mflux-generate-qwen-2.1-controlnet": "QwenImage21Controlnet",
    "mflux-generate-z-image-controlnet": "ZImageTurboControlnet",
    "mflux-concept": "Flux1Concept",
    "mflux-concept-from-image": "Flux1ConceptFromImage",
    "mflux-generate-fibo-edit": "FIBOEdit",
    "mflux-generate-fibo2-edit": "Fibo2Edit",
    "mflux-generate-qwen-edit": "QwenImageEdit",
    "mflux-generate-qwen-2.1-edit": "QwenImage21Edit",
    "mflux-generate-fill": "Flux1Fill",
    "mflux-generate-kontext": "Flux1Kontext",
    "mflux-generate-redux": "Flux1Redux",
    "mflux-generate-in-context": "Flux1InContextDev",
    "mflux-generate-in-context-edit": "Flux1InContextFill",
    "mflux-generate-in-context-catvton": "Flux1InContextFill",
    "mflux-generate": "Flux1",
    "mflux-generate-lens": "LensImage",
    "mflux-generate-boogu": "BooguImage",
    "mflux-generate-ernie-image": "ErnieImage",
    "mflux-generate-ernie-image-turbo": "ErnieImage",
    "mflux-generate-fibo": "FIBO",
    "mflux-generate-fibo2": "Fibo2",
    "mflux-generate-flux2": "Flux2Klein",
    "mflux-generate-flux2-edit": "Flux2KleinEdit",
    "mflux-generate-flux3": "Flux3Klein",
    "mflux-generate-flux3-edit": "Flux3KleinEdit",
    "mflux-generate-ideogram4": "Ideogram4",
    "mflux-generate-krea2": "Krea2",
    "mflux-generate-moss-image": "MOSSImage",
    "mflux-generate-qwen": "QwenImage",
    "mflux-generate-qwen-2.1": "QwenImage21",
    "mflux-generate-z-image": "ZImage",
    "mflux-generate-z-image-turbo": "ZImage",
    "mflux-generate-anima": "Anima",
    "mflux-generate-iris": "Iris",
    "mflux-generate-ming": "MingImage",
    "mflux-upscale-seedvr2": "SeedVR2",
}


class Matrix(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_builtin_exports(self):
        for model in REGISTRY.models:
            with self.subTest(model=model.key):
                folder = export_at(self.root, model)
                self.assertEqual(catalog.validate_model(folder, "models"), (model.key, 4 if 4 in model.layout.bits else 0))
                self.assertIs(REGISTRY.identify(folder.name, None), model)
                self.assertIs(REGISTRY.identify("renamed", {"model_name": model.key}), model)

    def test_generators_reject_unused_inputs(self):
        for key, options in (
            ("iris-3b", dict(steps=12)),
            ("iris-3b", dict(guidance=3)),
            ("iris-3b", dict(negative_prompt="fog")),
            ("anima-turbo", dict(negative_prompt="fog")),
            ("qwen-image-2.1", dict(guidance=4.5)),
            ("qwen-image-2.1", dict(guidance=0.5)),
            ("ming-image-design", dict(adapters=[("lora", 1)])),
            ("ming-image-design", dict(guidance=float("nan"))),
            ("ming-image-design", dict(steps=True)),
        ):
            model = REGISTRY.model(key)
            with self.subTest(key=key, options=options), self.assertRaises(ValueError):
                REGISTRY.invocation(sample_job(self.root, model, "generate", **options))

    def test_ideogram_native_and_schedules(self):
        model = REGISTRY.model("ideogram-4-fp8")
        folder = export_at(self.root, model, 0)
        self.assertEqual(catalog.validate_model(folder, "models"), (model.key, 0))
        self.assertIs(REGISTRY.identify("ideogram-4-fp8-mflux-fp8-lora01", None), model)
        for steps, preset in ((0, "V4_DEFAULT_20"), (12, "V4_TURBO_12"), (48, "V4_QUALITY_48")):
            data = sample_job(folder, model, "generate", bits=0, steps=steps)
            _, args = REGISTRY.invocation(data)
            self.assertEqual(args[args.index("--preset") + 1], preset)
            self.assertFalse({"--steps", "--guidance", "--quantize"} & set(args))
        for options in (dict(width=128), dict(steps=8), dict(guidance=2.0)):
            with self.assertRaises(ValueError):
                REGISTRY.invocation(dict(data, **options))

    def test_no_negative_prompt_can_be_silently_disabled_by_guidance(self):
        for model in REGISTRY.models:
            for cmd in model.commands:
                if not getattr(cmd, "negative", False):
                    continue
                data = sample_job(self.root, model, cmd.task, int(cmd.task != "generate"),
                                  steps=8, guidance=1, negative_prompt="fog", strength=1, estimate=False)
                with self.subTest(model=model.key, task=cmd.task):
                    with self.assertRaisesRegex(ValueError, "Negative prompts"):
                        REGISTRY.invocation(data)
                    _, args = REGISTRY.invocation(dict(data, guidance=3.5))
                    self.assertIn("--negative-prompt=fog", args)
        for model, task, guidance in (("ernie-image", "generate", 0.5), ("fibo-edit-rmbg", "edit", None)):
            with self.subTest(model=model), self.assertRaisesRegex(ValueError, "Negative prompts"):
                REGISTRY.invocation(sample_job(self.root, REGISTRY.model(model), task, int(task == "edit"),
                                                guidance=guidance, negative_prompt="fog"))

    def test_dynamic_delta_header_and_same_name_replacement(self):
        path = self.root / "same.safetensors"
        for field in ("lora_up.weight", "diff", "diff_b"):
            header = ('{"layer.' + field + '": {}}').encode()
            path.write_bytes(len(header).to_bytes(8, "little") + header)
            if field == "lora_up.weight":
                check_dynamic_lora("z-image-turbo", path)
            else:
                with self.assertRaisesRegex(ValueError, "diff"):
                    check_dynamic_lora("z-image", path)
        path.write_bytes(b"short")
        with self.assertRaisesRegex(ValueError, "header"):
            check_dynamic_lora("z-image", path)

    def test_lens_and_raw_require_explicit_local_assets(self):
        lens = REGISTRY.model("lens-turbo")
        folder = export_at(self.root, lens)
        job = sample_job(folder, lens, "generate")
        work = self.root / "job"
        work.mkdir()
        REGISTRY.prepare_worker(job, work)
        self.assertEqual((work / "black-forest-labs/FLUX.2-klein-4B").resolve(), folder.resolve())
        self.assertEqual((work / "mlx-community/gpt-oss-20b-MXFP4-Q8").resolve(), (folder / "encoder").resolve())
        (folder / "encoder/model.safetensors").unlink()
        with self.assertRaisesRegex(ValueError, "encoder"):
            catalog.validate_model(folder, "models")
        raw = REGISTRY.model("krea-2-raw")
        for options in (dict(steps=0), dict(steps=25)):
            with self.assertRaisesRegex(ValueError, "guidance"):
                REGISTRY.invocation(sample_job(folder, raw, "generate", **options))

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native layouts require mflux")
    def test_upstream_save_names_and_steps(self):
        from mflux.cli.defaults.defaults import MODEL_INFERENCE_STEPS
        from mflux.models.common.weights.saving.saved_model_info import SaveTarget

        for model in REGISTRY.models:
            with self.subTest(model=model.key):
                if model.key in ("depth-pro", "lens-turbo"):
                    continue
                self.assertEqual(model.steps, MODEL_INFERENCE_STEPS.get(model.key, 1 if model.key.startswith("seedvr") else None))
                name = SaveTarget._registry_name(model.key) + "-mflux-q4-lora01"
                self.assertIs(REGISTRY.identify(name, None), model)

    def test_upscale_limits_and_geometry(self):
        model = REGISTRY.model("seedvr2-7b")
        folder = export_at(self.root, model)
        data = sample_job(folder, model, "upscale", 1, softness=0.5, resolution="2x")
        for options in (
            dict(images=[]), dict(softness=1.01), dict(resolution="4x"),
            dict(resolution=1024, source_size=[100, 3000]),
            dict(source_size=[2048, 2048]), dict(adapters=[("style", 0.5)]),
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                REGISTRY.invocation(dict(data, **options))
        index = folder / "transformer/model.safetensors.index.json"
        index.write_text(index.read_text().replace("blocks.35.", "blocks.34."))
        with self.assertRaisesRegex(ValueError, "36 transformer blocks"):
            catalog.validate_model(folder, "models")

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native CLI tests require mflux")
    def test_full_inventory(self):
        from mflux.cli.capabilities import discover_commands
        from mflux.models.common.config.model_config import AVAILABLE_MODELS

        installed = dict(discover_commands())
        commands = {cmd.name: cmd for m in REGISTRY.models for cmd in m.commands}
        configs = {getattr(cmd, "overlay", None) or m.key for m in REGISTRY.models for cmd in m.commands}
        self.assertEqual(configs - {"depth-pro"}, set(AVAILABLE_MODELS))
        self.assertEqual(set(FACTORIES), set(installed))
        self.assertEqual(set(commands), set(installed) | {"mflux-save-depth"})
        for name, module in installed.items():
            self.assertEqual(commands[name].load_cli().__name__, module)

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native CLI tests require mflux")
    def test_native_entrypoints(self):
        with patch.dict(os.environ, {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                                     "HF_HUB_DISABLE_TELEMETRY": "1"}):
            for model in REGISTRY.models:
                for command in model.commands:
                    if command.task == "depth_map":  # No diffusion model. See test_controls.
                        continue
                    with self.subTest(model=model.key, task=command.task):
                        folder = export_at(self.root, model)
                        if command.task not in ("generate", "upscale"):
                            jobs = list(self.special_jobs(folder, model, command))
                            self.assertTrue(jobs, command.name)
                            for data in jobs:
                                if command.dynamic_lora:
                                    lora = self.root / "edit me.safetensors"
                                    lora.touch()
                                    data["adapters"] = [(str(lora), 0.32)]
                                self.run_native(command, data)
                        elif command.task == "upscale":
                            for mode in (1024, "2x", "3x"):
                                data = sample_job(folder, model, "upscale", 1, softness=0.5, resolution=mode)
                                self.run_native(command, data)
                        else:
                            data = sample_job(folder, model, command.task)
                            if not model.steps:
                                data.update(steps=33, guidance=3.0)
                            self.run_native(command, data)
                            if isinstance(command, Generate) and (command.dynamic_lora or command.img2img):
                                inputs = sample_job(folder, model, command.task, int(command.img2img))
                                extra = dict(data, images=inputs["images"])
                                if command.dynamic_lora:
                                    lora = self.root / "adapt me.safetensors"
                                    lora.touch()
                                    extra["adapters"] = [(str(lora), 0.47)]
                                self.run_native(command, extra)
                            if command.negative:
                                self.run_native(command, dict(data, guidance=4.5, negative_prompt="--bad"))

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native file contracts require mflux")
    def test_native_output_files_and_pixels(self):
        """Use the real CLI savers on two-pixel fixtures. Never construct a model."""
        import mlx.core as mx
        from mflux.models.common.config import ModelConfig
        from mflux.models.flux.variants.concept_attention.attention_data import ConceptHeatmap
        from mflux.utils.generated_image import GeneratedImage

        pair = Image.new("RGB", (2, 1), (0, 0, 0))
        pair.putpixel((1, 0), (255, 255, 255))
        heat = Image.new("RGB", (2, 1), (37, 80, 165))
        heatmap = ConceptHeatmap("lamp", heat, [1], [0], 1, 2)
        lora = self.root / "local.safetensors"
        lora.touch()
        for key, task, count in (
            ("dev", "context", 1), ("dev-fill", "context", 1),
            ("dev-fill-catvton", "try_on", 3), ("dev", "concept", 0),
            ("dev", "concept_image", 1), ("fibo-edit-rmbg", "edit", 1),
        ):
            with self.subTest(key=key, task=task), tempfile.TemporaryDirectory(dir=self.root) as work:
                model = REGISTRY.model(key)
                data = sample_job(export_at(self.root, model), model, task, count,
                                  concept="lamp", layers="1", timesteps="0")
                if task == "context":
                    data["adapters"] = [(str(lora), 0.4)]
                if task == "edit":
                    data["prompt"] = ""
                    Image.new("RGB", pair.size, (5, 6, 7)).save(data["images"][0])
                load, argv = REGISTRY.invocation(data)
                cli = load()
                output = GeneratedImage(
                    pair, ModelConfig.fibo_edit_rmbg() if task == "edit" else ModelConfig.dev(),
                    seed=42, prompt="lamp", steps=1, guidance=1, precision=mx.bfloat16,
                    quantization=4, generation_time=0, concept_heatmap=heatmap,
                )
                with contextlib.chdir(work), patch.object(sys, "argv", argv), \
                        patch.object(cli, FACTORIES[argv[0]]) as factory, contextlib.redirect_stdout(io.StringIO()):
                    factory.return_value.generate_image.return_value = output
                    REGISTRY.invoke(data, cli)
                    factory.return_value.generate_image.assert_called_once()
                folder = Path(work)
                if task == "edit":
                    expected = {"out.png": Image.new("RGBA", pair.size, (5, 6, 7, 0))}
                    expected["out.png"].putpixel((1, 0), (5, 6, 7, 255))
                elif task.startswith("concept"):
                    expected = {"out.png": pair, "out_heatmap.png": heat}
                else:
                    expected = {"out.png": pair.crop((1, 0, 2, 1)), "out_full.png": pair}
                self.assertEqual({p.name for p in folder.iterdir()}, set(expected))
                for name, pixels in expected.items():
                    with Image.open(folder / name) as result:
                        self.assertEqual(result.mode, pixels.mode)
                        self.assertEqual(result.size, pixels.size)
                        self.assertEqual(result.tobytes(), pixels.tobytes())

    def special_jobs(self, folder, model, command):
        if command.task == "edit":
            count = command.max_images
            yield sample_job(folder, model, "edit", count)
            if command.mask_flag:
                yield sample_job(folder, model, "edit", 2, has_mask=True)
            if command.auto_mask:
                yield sample_job(folder, model, "edit", 2, auto_mask="the window", denoise=0.4,
                                 reference_resolution=768)
            if command.denoise:
                yield sample_job(folder, model, "edit", 1, denoise=0.75)
            if command.allow_blank:
                yield sample_job(folder, model, "edit", 1, prompt="")
        elif command.task == "fill":
            yield sample_job(folder, model, "fill", 2)
        elif command.task == "redux":
            yield sample_job(folder, model, "redux", 3, strengths=[0.2, 0.9, 0.7])
        elif command.task == "try_on":
            yield sample_job(folder, model, "try_on", 3)
            yield sample_job(folder, model, "try_on", 3, prompt="")
        elif command.task == "context":
            yield sample_job(folder, model, "context", 1)
        elif command.task in ("control", "control_upscale"):
            yield sample_job(folder, model, command.task, 1, strength=0.7)
            if command.inpaint:
                yield sample_job(folder, model, command.task, 2, has_control=False, has_source=True, strength=1)
                cfg = dict(guidance=2.5, negative_prompt="blur") if command.negative else {}
                yield sample_job(folder, model, command.task, 3, has_source=True, strength=0.4, **cfg)
        elif command.task == "depth":
            for estimate in (False, True):
                yield sample_job(folder, model, "depth", 1, estimate=estimate,
                                 strength=0.6 if command.overlay else 1)
        elif command.task == "union":
            controls = [("pose", 0.3), ("mlsd", 0.7), ("canny", 0.2), ("depth", 1.5), ("hed", 0.8),
                        ("depth_map", 1.0), ("pose_map", 0.6)]
            yield sample_job(folder, model, "union", len(controls), controls=controls, strength=0.75)
        elif command.task in ("concept", "concept_image"):
            options = dict(concept="--output=abc", layers="15,18", timesteps="0,2")
            yield sample_job(folder, model, command.task, int(command.task == "concept_image"), **options)
            if command.task == "concept":
                yield sample_job(folder, model, command.task, 1, **dict(options, timesteps=""))

    def run_native(self, command, data):
        load_cli, args = REGISTRY.invocation(data)
        cli = load_cli()
        native = getattr(cli, FACTORIES[command.name])
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(sys, "argv", args))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            err = stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            factory = stack.enter_context(patch.object(cli, FACTORIES[command.name]))
            if data["base_model"] == "fibo-edit-rmbg":
                stack.enter_context(patch.object(cli.FiboEditUtil, "build_rgba_composite_image"))
            if data["base_model"] == "dev-depth" and not data["estimate"]:
                stack.enter_context(patch("engine.tasks.depth._from_map", factory))
            if command.task == "union":
                from mflux.models.common.lora.mapping.lora_loader import LoRALoader

                apply = stack.enter_context(patch.object(LoRALoader, "load_and_apply_lora", autospec=True))
                apply.return_value = ([], [])
            try:
                opts = cli.build_parser().parse_args()
                self.assertEqual(opts.mlx_cache_limit_gb, 2.5)
                self.assertFalse(opts.metadata)
                self.assertFalse(opts.low_ram)
                REGISTRY.invoke(data, cli)
            except SystemExit as exc:
                self.fail(f"{command.name}: exit {exc.code} {err.getvalue()[-500:]}")
        factory.assert_called_once()
        loaded = factory.call_args.kwargs
        inspect.signature(native).bind(**loaded)
        self.assertEqual(str(loaded["model_path"]), data["model"])
        self.assertEqual(loaded["quantize"], data["bits"] or None)
        if data["base_model"] not in ("dev-kontext", "dev-fill", "dev-depth") or command.task == "context":
            config = getattr(command, "overlay", None) or data["base_model"]
            self.assertIn(config, loaded["model_config"].aliases)
        if command.task == "union":
            self.assertIsNone(loaded["lora_paths"])
            apply.assert_called_once()
            loaded = apply.call_args.kwargs
            self.assertIs(loaded["transformer"], factory.return_value.transformer)
        if data["adapters"]:
            self.assertFalse(loaded["bake_lora"])
            self.assertEqual(list(map(str, loaded["lora_paths"])), [v[0] for v in data["adapters"]])
            self.assertEqual(loaded["lora_scales"], [v[1] for v in data["adapters"]])
        model = factory.return_value
        model.generate_image.assert_called_once()
        call = model.generate_image.call_args.kwargs
        inspect.signature(native.generate_image).bind(None, **call)
        self.assertEqual(call["seed"], data["seed"])
        if data["task"] == "upscale":
            self.assertEqual(str(call["image_path"]), data["images"][0])
            self.assertEqual(call["softness"], data["softness"])
            res = call["resolution"]
            if isinstance(res, int):
                self.assertEqual(res, data["resolution"])
            else:
                self.assertEqual(res.get_scaled_value(100), {"2x": 192, "3x": 288}[data["resolution"]])
        else:
            if command.name == "mflux-generate-fibo-edit":
                import json
                obj = json.loads(call["prompt"])
                self.assertTrue(obj["edit_instruction"])
                if data["prompt"]:
                    self.assertEqual(obj["edit_instruction"], data["prompt"])
            elif command.name == "mflux-generate-in-context-edit":
                self.assertIn(data["prompt"], call["prompt"])
            elif command.task == "try_on" and not data["prompt"]:
                self.assertIn("[IMAGE1]", call["prompt"])
                self.assertIn("[IMAGE2]", call["prompt"])
            elif command.name == "mflux-generate-fibo":
                import json
                self.assertEqual(json.loads(call["prompt"]), {"short_description": data["prompt"]})
            else:
                self.assertEqual(call["prompt"], data["prompt"])
            if data.get("negative_prompt"):
                self.assertEqual(call["negative_prompt"], data["negative_prompt"])
        if isinstance(command, Generate) and data["images"]:
            self.assertEqual(str(call["image_path"]), data["images"][0])
            self.assertEqual(call["image_strength"], data["image_strength"])
        if data["base_model"] == "ming-image-design":
            model.release_text_encoder.assert_called_once()
        registered = [type(c.args[0]).__name__ for c in model.callbacks.register.call_args_list]
        self.assertIn("MemorySaver", registered)
        self.assertNotIn("StepwiseHandler", registered)
        if data["base_model"] == "fibo-edit-rmbg":
            model.generate_image.return_value.save_with_image.assert_called_once()
        elif command.task in ("concept", "concept_image"):
            model.generate_image.return_value.save_with_heatmap.assert_called_once()
        else:
            model.generate_image.return_value.save.assert_called_once()
        if data["task"] in ("context", "try_on"):
            model.generate_image.return_value.get_right_half.return_value.save.assert_called_once()
        if data["task"] == "try_on":
            self.assertEqual([str(call[k]) for k in ("right_image_path", "masked_image_path", "left_image_path")],
                             data["images"])
        if data["task"] == "context":
            key = "left_image_path" if command.edit else "image_path"
            self.assertEqual(str(call[key]), data["images"][0])
        if data["task"] == "redux":
            self.assertEqual(list(map(str, call["redux_image_paths"])), data["images"])
            self.assertEqual(call["redux_image_strengths"], data["strengths"])
        if command.task in ("control", "control_upscale"):
            if data.get("has_control", True):
                self.assertEqual(str(call["controlnet_image_path"]), data["images"][0])
                self.assertEqual(call["controlnet_strength"], data["strength"])
            if data.get("has_source"):
                self.assertEqual(str(call["image_path"]), data["images"][-2])
                self.assertEqual(str(call["mask_image"]), data["images"][-1])
        if command.task == "depth":
            key = "image_path" if data["estimate"] else "depth_image_path"
            self.assertEqual(str(call[key]), data["images"][0])
            if command.overlay:
                self.assertEqual(loaded["controlnet_strength"], data["strength"])
                self.assertEqual(Path(loaded["controlnet_path"]), self.root / "controlnet/krea-2-depth.safetensors")
        if command.task == "union":
            self.assertEqual(call["controlnet_strength"], data["strength"])
            self.assertEqual([(c.type.value, c.strength) for c in call["controls"]], data["controls"])
            self.assertEqual([str(c.image_path) for c in call["controls"]], data["images"])
        if command.task in ("concept", "concept_image"):
            self.assertEqual(call["concept"], data["concept"])
            self.assertEqual(call["heatmap_layer_indices"], [15, 18])
            remaining = command.active_steps(data, call["num_inference_steps"], len(data["images"]))
            self.assertEqual(call["heatmap_timesteps"], [0, 2] if data["timesteps"] else list(range(remaining)))
            if data["images"]:
                self.assertEqual(str(call["image_path"]), data["images"][0])
        if data["task"] == "edit":
            refs = data["images"][:-1] if data.get("has_mask") else data["images"]
            if "image_paths" in call:
                self.assertEqual(list(map(str, call["image_paths"])), refs)
            else:
                self.assertEqual([str(call["image_path"])], refs)
            if data.get("has_mask"):
                self.assertEqual(str(call.get("mask_path") or call.get("mask_image")), data["images"][-1])
            if data.get("auto_mask"):
                self.assertEqual(call["auto_mask"], data["auto_mask"])
                self.assertEqual(call["strength"], data["denoise"])
            if command.reference_budget:
                self.assertEqual(call["output_resolution"], data.get("reference_resolution", 1024))
                self.assertEqual((call["width"], call["height"]), (data["width"], data["height"]))
            if data["base_model"] == "dev-kontext":
                self.assertEqual(call["image_strength"], 1 - data.get("denoise", 1))
