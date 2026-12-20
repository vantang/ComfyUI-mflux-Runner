"""Negative-path tests for ordered images, masks and two-output worker contracts."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cases import sample_job
from engine import REGISTRY
import runner


class Edits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_image_fixtures_stay_in_their_temporary_directory(self):
        sibling = self.root / "input 0.png"
        sibling.write_bytes(b"keep")
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            job = sample_job(folder, REGISTRY.model("dev-fill"), "fill", 2)
            inputs = [Path(p) for p in job["images"]]
            self.assertTrue(all(p.parent == Path(folder) and p.is_file() for p in inputs))
        self.assertEqual(sibling.read_bytes(), b"keep")
        self.assertFalse(any(p.exists() for p in inputs))

    def test_edit_capabilities_are_checked_before_dispatch(self):
        for key, count, options in (
            ("fibo2", 3, dict(has_mask=True)),
            ("fibo-edit", 1, dict(prompt='{"foo": "bar"}')),
            ("flux3-image-klein", 11, {}),
            ("flux2-klein-4b", 3, dict(has_mask=True)),
            ("qwen-image-edit", 2, dict(auto_mask="window")),
            ("qwen-image-2.1", 2, dict(has_mask=True, auto_mask="window")),
            ("qwen-image-2.1", 2, dict(width=1008)),
            ("qwen-image-2.1", 1, dict(guidance=0.9)),
            ("qwen-image-2.1-turbo", 1, dict(guidance=4)),
            ("qwen-image-2.1", 1, dict(steps=1)),
            ("qwen-image-2.1", 1, dict(reference_resolution=8000)),
            ("qwen-image-2.1", 1, dict(reference_resolution=780)),
            ("qwen-image-edit", 1, dict(reference_resolution=768)),
            ("fibo2", 1, dict(has_alpha=True)),
            ("dev-kontext", 1, dict(denoise=0)),
            ("fibo2-edit-turbo", 1, dict(denoise=0.4)),
        ):
            with self.subTest(key=key, options=options), self.assertRaises(ValueError):
                REGISTRY.invocation(sample_job(self.root, REGISTRY.model(key), "edit", count, **options))

    def test_professional_inputs_must_be_complete(self):
        for key, task, count, fields in (
            ("dev", "context", 1, {}),
            ("dev-fill", "context", 1, {}),
            ("dev-fill", "fill", 1, {}),
            ("dev-fill-catvton", "try_on", 2, {}),
            ("dev-redux", "redux", 2, dict(strengths=[0.25])),
            ("dev-redux", "redux", 2, dict(strengths=[1.1, 0.25])),
            ("dev-redux", "redux", 2, dict(strengths=[float("nan"), 0.25])),
        ):
            with self.subTest(key=key, task=task), self.assertRaises(ValueError):
                REGISTRY.invocation(sample_job(self.root, REGISTRY.model(key), task, count, **fields))

    def test_secondary_output_is_required_and_both_files_are_reclaimed(self):
        worker = self.root / "fixture.py"
        with patch.object(runner, "WORKER", worker), patch("tempfile.tempdir", str(self.root)):
            for task, extra in (("try_on", "out_full.png"), ("concept", "out_heatmap.png")):
                with self.subTest(task=task):
                    worker.write_text("from PIL import Image\nImage.new('RGB', (5, 5)).save('out.png')\n")
                    data = dict(steps=4, task=task)
                    with self.assertRaisesRegex(RuntimeError, "expected"):
                        runner.run(data, lambda: None, lambda _: None)
                    worker.write_text(worker.read_text() + f"Image.new('L', (10, 5)).save('{extra}')\n")
                    primary, secondary = runner.run(data, lambda: None, lambda _: None)
                    self.assertEqual((primary.mode, secondary.size), ("RGB", (10, 5)))
                    self.assertFalse(list(self.root.glob("mflux-runner-*")))
