import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from navigator import Navigator


class DemoCapture(unittest.TestCase):
    def test_preserves_originals_when_right_runs_first(self):
        graph = json.loads(
            (Path(__file__).resolve().parents[1] / "extras/api/06.json").read_text()
        )
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            root = Path(tmp)
            demo = Navigator(root, graph)
            preview = Image.new("RGB", (2056, 1024))
            job = dict(
                graph["5"]["inputs"],
                prompt=graph["4"]["inputs"]["value"],
                images=[],
                edit=False,
                model=graph["1"]["inputs"]["model"],
            )
            for lora, color, x in (
                (graph["3"]["inputs"]["lora"], "blue", 1032),
                ("", "red", 0),
            ):
                adapters = [(lora, 0.4)] if lora else []
                (root / "job.json").write_text(json.dumps(dict(job, adapters=adapters)))
                case = demo.prepare(root)
                img = Image.new("RGB", (1024, 1024), color)
                img.save(root / "out.png")
                preview.paste(img, (x, 0))
                (root / "log").write_text(
                    ("Applied to 100 layers (160/160 keys matched)\n" if lora else "")
                    + "Peak MLX memory: 5.75 GB\n"
                )
                demo.record(case, 0.1, (0, 1, 123, 1024), 100)
                demo.record(case, 0.3, (0, 1, 123, 900), 101)
                demo.archive(case, root, 1, [0, 1, 123, 103])
                self.assertEqual(
                    (demo.folder / f"{case}.png").read_bytes(),
                    (root / "out.png").read_bytes(),
                )
            preview.save(root / "preview.png")
            runs = [SimpleNamespace(ended=1), SimpleNamespace(started=181, cooling=180)]
            demo.finish(
                root / "preview.png", 183, runs, [0, 1, 123, 100], [0, 1, 123, 104]
            )
            data = json.loads((demo.folder / "metrics.json").read_text())
            self.assertEqual(data["workflow_excluding_cooling_s"], 3)
            self.assertEqual(data["swapout_delta_bytes"], 0)
            self.assertEqual(
                data["runs"]["B-RebelMJ-040"]["layers_matched_total"], [100, 160, 160]
            )
            self.assertEqual(data["runs"]["A-Klein-Q8"]["worker_peak_bytes"], 1024)
            self.assertTrue(data["rgb_verified"])
            with self.assertRaises(RuntimeError):
                demo.prepare(root)
