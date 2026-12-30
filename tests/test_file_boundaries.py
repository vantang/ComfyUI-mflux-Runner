"""Only temporary, synthetic model data. No real weights or running server."""

import json
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cases import export_at, sample_job
from engine import REGISTRY, catalog
from engine.adapters import check_dynamic_lora
from engine.assets import FILES
from engine.exports import INDEX, MANIFEST
from engine.paths import open_regular
from fixtures import MODEL, NIJI, krea_at, model_at


class CatalogBoundaries(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.mlx = self.home / "mlx"
        self.loras = self.home / "loras"
        self.outside = self.home / "mlx-other"
        for root in (self.mlx, self.loras, self.outside):
            root.mkdir()
        self.paths = SimpleNamespace(models_dir=str(self.home), folder_names_and_paths={})

    @contextmanager
    def redirect(self, path):
        target = self.outside / path.name
        path.rename(target)
        path.symlink_to(target)
        try:
            yield
        finally:
            path.unlink()
            target.rename(path)

    def test_registered_shared_roots_and_in_root_links_still_work(self):
        models = self.outside / "Models"
        adapters = self.outside / "Adapters"
        model = model_at(models, ".bundle")
        (models / MODEL).symlink_to(model)
        shard = model / "vae/weights.safetensors"
        shard.rename(models / "common.safetensors")
        shard.symlink_to(models / "common.safetensors")
        (adapters / "nested").mkdir(parents=True)
        (adapters / NIJI).touch()
        (adapters / "nested/style.safetensors").symlink_to(adapters / NIJI)
        for kind, target in (("mlx", models), ("loras", adapters)):
            link = self.home / ("shared-" + kind)
            link.symlink_to(target)
            self.paths.folder_names_and_paths[kind] = ([str(link)], set())
        self.assertEqual(Path(catalog.select(self.paths, "mlx", MODEL)).resolve(), model)
        self.assertEqual(Path(catalog.select(self.paths, "loras", "nested/style.safetensors")).resolve(),
                         adapters / NIJI)

    def test_model_and_adapter_links_must_stay_in_their_own_root(self):
        (self.mlx / MODEL).symlink_to(model_at(self.outside))
        (self.outside / NIJI).touch()
        (self.loras / NIJI).symlink_to(self.outside / NIJI)
        for kind, name in (("models", MODEL), ("mlx", MODEL), ("loras", NIJI)):
            with self.subTest(kind=kind):
                self.assertNotIn(name, catalog.choices(self.paths, kind))
                with self.assertRaises(ValueError):
                    catalog.select(self.paths, kind, name)

    def test_menu_skips_external_manifest_index_and_transformer_directory(self):
        model = model_at(self.mlx)
        (model / MANIFEST).write_text(json.dumps({"base_model": "flux2-klein-4b"}))
        for path in (model / MANIFEST, model / "transformer" / INDEX, model / "transformer"):
            with self.subTest(entry=path.name):
                with self.redirect(path):
                    self.assertNotIn(MODEL, catalog.choices(self.paths, "models"))

    def test_invalid_links_do_not_break_other_menu_entries(self):
        model_at(self.mlx)
        for name in ("Klein-4B-Q8", "Klein-9B-Q8"):
            folder = model_at(self.mlx, name)
            manifest = folder / MANIFEST
            manifest.symlink_to(manifest if name.startswith("Klein-4") else self.outside / "missing")
        self.assertEqual(list(catalog.choices(self.paths, "models")), [MODEL])

    def test_link_cycles_and_special_files_in_a_selected_bundle_fail_closed(self):
        folder = model_at(self.mlx)
        loop = folder / "tokenizer/loop"
        loop.symlink_to(folder)
        with self.assertRaises(ValueError):
            catalog.select(self.paths, "models", MODEL)
        loop.unlink()
        os.mkfifo(folder / "not-weights")
        with self.assertRaises(ValueError):
            catalog.select(self.paths, "models", MODEL)

    def test_header_open_does_not_follow_a_link_substituted_after_selection(self):
        directory = self.loras / "nested"
        directory.mkdir()
        path = directory / NIJI
        header = b'{"sample.lora_up.weight":{}}'
        path.write_bytes(len(header).to_bytes(8, "little") + header)
        selected = catalog.select(self.paths, "loras", "nested/" + NIJI)
        check_dynamic_lora("z-image", selected)
        for entry in (path, directory):
            with self.subTest(entry=entry.name), self.redirect(entry), self.assertRaises(ValueError):
                check_dynamic_lora("z-image", selected)

    def test_portable_open_rejects_replaced_ancestors_and_final_links(self):
        folder = model_at(self.mlx)
        config = folder / "tokenizer/tokenizer.json"
        with patch.object(os, "O_NOFOLLOW_ANY", 0, create=True):
            with open_regular(config) as stream:
                self.assertEqual(stream.read(), b"{}")
            for entry in (config, config.parent):
                with self.subTest(entry=entry.name), self.redirect(entry), self.assertRaises(ValueError):
                    with open_regular(config):
                        pass

    def test_selected_export_rejects_cross_root_components_and_extra_files(self):
        model = model_at(self.mlx)
        (model / "optional.json").write_text("{}")
        for relative in ("vae/" + INDEX, "tokenizer/tokenizer.json", "text_encoder/weights.safetensors",
                         "text_encoder", "optional.json"):
            with self.subTest(relative=relative):
                path = model / relative
                with self.redirect(path):
                    with self.assertRaises(ValueError) as error:
                        catalog.select(self.paths, "models", MODEL)
                    self.assertNotIn(str(self.home), str(error.exception))

    def test_nonstandard_layouts_cannot_redirect_weights(self):
        paths = (
            krea_at(self.mlx) / INDEX,
            export_at(self.mlx, REGISTRY.model("depth-pro")) / "depth_pro.pt",
            export_at(self.mlx, REGISTRY.model("lens-turbo")) / "encoder",
            export_at(self.mlx, REGISTRY.model("seedvr2-3b")) / "vae/empty.safetensors",
        )
        for path in paths:
            model = path.relative_to(self.mlx).parts[0]
            with self.subTest(model=model):
                with self.redirect(path), self.assertRaises(ValueError):
                    catalog.select(self.paths, "models", model)

    def test_companions_cannot_leave_mlx_even_with_a_valid_filename(self):
        for key, relative in FILES.items():
            with self.subTest(key=key):
                source = self.mlx / relative
                source.parent.mkdir(exist_ok=True)
                source.touch()
                if key == "krea":
                    model = REGISTRY.model("krea-2")
                    job = sample_job(export_at(self.mlx, model), model, "depth", 1, strength=1, estimate=False)
                else:
                    model = REGISTRY.model("z-image-turbo-controlnet-union-2.1")
                    job = sample_job(export_at(self.mlx, model), model, "union", 1, controls=[(key, 1)], strength=1)
                command, _ = REGISTRY.plan(job, 1)
                with self.redirect(source), self.assertRaises(ValueError):
                    REGISTRY.check_files(job, command)
