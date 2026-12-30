"""Exercise the real package entry point, including its isolated imports."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runner
from cases import export_at
from engine import REGISTRY

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "worker.py"
PROBE = ROOT / "tests/worker_probe.py"


class WorkerBootstrap(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.models = self.root / "mlx"
        self.loras = self.root / "loras"
        self.loras.mkdir()
        self.model = export_at(self.models, REGISTRY.model("flux2-klein-4b"), 8)
        (self.root / "input-0.png").touch()
        # Neither the job directory nor PYTHONPATH may contribute model definitions.
        for name in ("__init__.py", "engine/__init__.py", "sitecustomize.py"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text('raise AssertionError("Untrusted path")')
        self.job = dict(
            base_model="flux2-klein-4b",
            task="generate",
            model=str(self.model),
            roots={"mlx": str(self.models), "loras": []},
            bits=8,
            width=512,
            height=512,
            steps=0,
            seed=42,
            adapters=[],
            images=[],
            prompt="--low-ram --output bad.png",
            module="unknown",
            flags=["--low-ram"],
        )

    def invoke(self, **changes):
        (self.root / "job.json").write_text(json.dumps(dict(self.job, **changes)))
        return subprocess.run(
            [sys.executable, "-I", "-B", PROBE, WORKER],
            cwd=self.root,
            capture_output=True,
            env={"PYTHONPATH": str(self.root)},
            text=True,
            timeout=15,
        )

    def test_cache_before_native_import_and_fixed_routes(self):
        for key, task, entry, command, steps in (
            ("flux2-klein-4b", "generate", "flux2_generate", "flux2", 4),
            ("flux2-klein-9b", "edit", "flux2_edit_generate", "flux2-edit", 4),
            ("krea-2", "generate", "krea2_generate", "krea2", 8),
            ("z-image-turbo", "generate", "z_image_turbo_generate", "z-image-turbo", 9),
        ):
            with self.subTest(key=key, task=task):
                result = self.invoke(
                    base_model=key,
                    model=str(export_at(self.models, REGISTRY.model(key), 8)),
                    task=task,
                    steps=4 if task == "edit" else 0,
                    images=[str(self.root / "input-0.png")] if task == "edit" else [],
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                events = json.loads(result.stdout)
                self.assertEqual(events[:-1], [["cache", 2_500_000_000], ["load", entry]])
                self.assertEqual(events[-1][0], "main")
                args = events[-1][1]
                self.assertEqual(args[0], "mflux-generate-" + command)
                self.assertEqual(int(args[args.index("--steps") + 1]), steps)
                self.assertIn("--prompt=" + self.job["prompt"], args)
                self.assertNotIn("--low-ram", args)
                self.assertNotIn("bad.png", args)
                self.assertNotIn("unknown", args)

    def test_rechecks_files_after_the_host_has_finished(self):
        moved = self.root / "moved"
        moved.mkdir()
        adapter = self.loras / "style.safetensors"
        adapter.touch()
        self.job["adapters"] = [[str(adapter), 0.4]]
        self.job["roots"]["loras"] = [str(self.loras)]
        self.assertEqual(self.invoke().returncode, 0)
        for path in (self.model, self.model / "vae/empty.safetensors", adapter):
            with self.subTest(path=path.name):
                target = moved / path.name
                path.rename(target)
                path.symlink_to(target)
                try:
                    result = self.invoke()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                finally:
                    path.unlink()
                    target.rename(path)

    def test_only_host_bound_paths_and_private_inputs_are_accepted(self):
        other = self.root / "other.png"
        other.touch()
        for changes in (
            {"roots": {}},
            {"base_model": "flux2-klein-9b"},
            {"bits": 4},
            {"images": [str(other)], "image_strength": 0.5},
        ):
            with self.subTest(changes=changes):
                result = self.invoke(**changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
        image = self.root / "input-0.png"
        image.unlink()
        image.symlink_to(other)
        result = self.invoke(images=[str(image)], image_strength=0.5)
        self.assertNotEqual(result.returncode, 0)

    def test_job_file_must_not_be_a_link(self):
        (self.root / "job.json").symlink_to(self.root / "other.json")
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_unregistered_task_fails_without_loading_cli(self):
        result = self.invoke(task="foreign.module")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unsupported task", result.stderr)
        self.assertNotIn("Untrusted path", result.stderr)
        self.assertEqual(result.stdout, "")

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Native worker imports require mflux")
    def test_all_native_imports_in_real_worker_environment(self):
        with patch.object(runner, "WORKER", ROOT / "tests/native_probe.py"), \
                patch.dict("os.environ", {"HOME": str(self.root)}), (self.root / "log").open("wb") as stream:
            proc = runner._launch(self.root, stream)
            try:
                proc.wait(timeout=90)
            finally:
                runner.stop(proc)
        self.assertEqual(proc.returncode, 0, (self.root / "log").read_text()[-1200:])
        modules = json.loads((self.root / "imports.json").read_text())
        self.assertEqual(set(modules), {c.name for m in REGISTRY.models for c in m.commands})
