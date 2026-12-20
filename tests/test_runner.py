import importlib.util
import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import runner
from engine import REGISTRY

base = Path(__file__).resolve().parents[1]


class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = self.root / "test worker.py"
        for obj, key, value in [
            (runner, "WORKER", self.script),
            (tempfile, "tempdir", tmp.name),
        ]:
            ctx = patch.object(obj, key, value)
            ctx.start()
            self.addCleanup(ctx.stop)

    def run_job(self, seed=1, check=lambda: None, progress=lambda n: None):
        return runner.run(dict(steps=4, seed=seed), check, progress)

    def tearDown(self):
        self.assertFalse(list(self.root.glob("mflux-runner-*")))

    def test_cancel(self):
        self.script.write_text(
            'import time,os\nopen("../pid","w").write(str(os.getpid()))\ntime.sleep(30)'
        )

        def check():
            if (self.root / "pid").exists():
                raise InterruptedError

        with self.assertRaises(InterruptedError):
            self.run_job(check=check)
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.root / "pid").read_text()), 0)

    def test_error(self):
        for code in ("raise SystemExit(12)", "pass"):
            self.script.write_text(code)
            with self.assertRaises(RuntimeError):
                self.run_job()

    def test_transport_preserves_alpha_after_cleanup(self):
        self.script.write_text(
            'from PIL import Image\nImage.new("RGBA", (1, 1), (9, 8, 7, 6)).save("out.png")'
        )
        result = self.run_job()
        self.assertEqual(result.getpixel((0, 0)), (9, 8, 7, 6))

    def test_concurrent(self):
        self.script.write_text("""import json,time,pathlib
from PIL import Image
with open("../busy","x"):
    print("50%|test| 2/4 [00:01]",flush=True)
    time.sleep(.3)
    seed=json.load(open("job.json"))["seed"]
    Image.new("RGB",(1,1),(seed,0,0)).save("out.png")
    pathlib.Path("../busy").unlink()
""")

        def task(i):
            stages = []
            image = self.run_job(i, progress=stages.append)
            self.assertIn(3, stages)
            return image.getpixel((0, 0))[0]

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(task, [8, 9])), [8, 9])


class Examples(unittest.TestCase):
    def test_graphs(self):
        examples = base / "extras"
        for folder, count in [(examples / "apps", 8), (base / "example_workflows", 9)]:
            files = list(folder.glob("*.json"))
            self.assertEqual(len(files), count)
            for f in files:
                g = json.loads(f.read_text())
                api = json.loads(
                    (examples / "api" / (f.name[:2] + ".json")).read_text()
                )
                ns = {str(n["id"]): n for n in g["nodes"]}
                self.assertEqual(ns.keys(), api.keys())
                for i, n in ns.items():
                    self.assertEqual(n["type"], api[i]["class_type"])
                    for k, v in api[i]["inputs"].items():
                        if isinstance(v, list):
                            j = next(
                                j for j, x in enumerate(n["inputs"]) if x["name"] == k
                            )
                            link = n["inputs"][j]["link"]
                            self.assertEqual(
                                g["links"][link - 1][:5],
                                [link, int(v[0]), v[1], int(i), j],
                            )
                            self.assertIn(link, ns[v[0]]["outputs"][v[1]]["links"])
                        else:
                            self.assertEqual(n["widgets_values_named"][k], v)
                data = g["extra"]["linearData"]
                for key, k, _ in data["inputs"]:
                    uid, i, field = key.split(":")
                    self.assertEqual(uid, g["id"])
                    self.assertEqual(field, k)
                    self.assertIn(k, ns[i]["widgets_values_named"])
                for i in data["outputs"]:
                    self.assertIn(ns[i]["type"], ["PreviewImage", "SaveImage"])
        templates = json.loads((examples / "Runner-templates.json").read_text())[
            "templates"
        ]
        self.assertEqual(len(templates), 9)
        for template in templates:
            g = json.loads(template["data"])
            ids = {n["id"] for n in g["nodes"]}
            for edge in g["links"]:
                self.assertTrue({edge["origin_id"], edge["target_id"]} <= ids)

    def test_comparison(self):
        graph = json.loads((base / "extras/api/06.json").read_text())
        self.assertFalse(any(n["class_type"] == "LoadImage" for n in graph.values()))
        left, right = [graph[i]["inputs"].copy() for i in ("5", "2")]
        self.assertEqual(left.pop("pipeline"), ["1", 0])
        self.assertEqual(right.pop("pipeline"), ["3", 0])
        self.assertEqual(left, right)
        self.assertEqual(
            [left[k] for k in ("seed", "width", "height", "steps", "prompt")],
            [20261217, 1024, 1024, 4, ["4", 0]],
        )
        self.assertEqual(graph["3"]["inputs"]["scale"], 0.4)
        # Canvas widgets and the personal template also store positional values.
        prompt = graph["4"]["inputs"]["value"]
        examples = base / "extras"
        copies = [
            json.loads(next(folder.glob("06 *.json")).read_text())
            for folder in (base / "example_workflows", examples / "apps")
        ]
        templates = json.loads((examples / "Runner-templates.json").read_text())
        template = next(
            t for t in templates["templates"] if t["name"].startswith("Runner 07 ")
        )
        copies.append(json.loads(template["data"]))
        for copy in copies:
            field = next(n for n in copy["nodes"] if n["id"] == 4)
            self.assertEqual(field["widgets_values"], [prompt])
            self.assertEqual(field["widgets_values_named"]["value"], prompt)

    def test_comparison_seeds_stay_fixed_in_the_frontend(self):
        def check(graph):
            nodes = [n for n in graph["nodes"] if n["type"] == "RunnerGenerate"]
            self.assertEqual(len(nodes), 2)
            for node in nodes:
                self.assertEqual(node["widgets_values_named"]["control_after_generate"], "fixed")
                self.assertEqual(node["widgets_values"][5], "fixed")
                self.assertEqual(node["widgets_values"][6], node["widgets_values_named"]["image_strength"])
            self.assertEqual(nodes[0]["widgets_values"][4], nodes[1]["widgets_values"][4])

        for folder in (base / "example_workflows", base / "extras/apps"):
            for number in ("06", "08"):
                check(json.loads(next(folder.glob(number + " *.json")).read_text()))
        templates = json.loads((base / "extras/Runner-templates.json").read_text())["templates"]
        check(json.loads(next(t["data"] for t in templates if t["name"].startswith("Runner 07 "))))

    def test_niji(self):
        graph = json.loads((base / "extras/api/08.json").read_text())
        left, right = [graph[i]["inputs"].copy() for i in ("5", "2")]
        self.assertEqual(left.pop("pipeline"), ["1", 0])
        self.assertEqual(right.pop("pipeline"), ["3", 0])
        self.assertEqual(left, right)
        self.assertEqual(
            [left[k] for k in ("seed", "width", "height", "steps", "prompt")],
            [20261218, 1024, 1024, 4, ["4", 0]],
        )
        self.assertEqual(graph["3"]["inputs"]["scale"], 1.0)
        self.assertEqual(graph["3"]["inputs"]["lora"], "Niji2Klein4B.safetensors")
        self.assertTrue(graph["4"]["inputs"]["value"].startswith("ArsNijiStyle, "))
        self.assertFalse(any(n["class_type"] == "LoadImage" for n in graph.values()))

    @unittest.skipUnless(importlib.util.find_spec("mflux"), "Optional Mac mflux parser")
    def test_native_parser(self):
        os.environ["HF_HUB_OFFLINE"] = "1"
        from mflux.models.flux2.cli import flux2_edit_generate, flux2_generate

        graph = json.loads((base / "tests/regression.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            models = Path(tmp) / "models"
            (models / "mlx" / graph["1"]["inputs"]["model"]).mkdir(parents=True)
            (models / "loras").mkdir()
            (models / "loras" / graph["3"]["inputs"]["lora"]).touch()
            refs = [str(Path(tmp) / f"{i}.png") for i in range(2)]
            for path in refs:
                Image.new("RGB", (64, 64)).save(path)
            for edit, count in [(False, 0), (False, 1), (True, 1), (True, 2)]:
                job = dict(
                    graph["2"]["inputs"],
                    task="edit" if edit else "generate",
                    images=refs[:count],
                    base_model="flux2-klein-4b", bits=8,
                    model=str(models / "mlx" / graph["1"]["inputs"]["model"]),
                    adapters=[(str(models / "loras" / graph["3"]["inputs"]["lora"]), 0.4)],
                )
                cli = flux2_edit_generate if edit else flux2_generate
                _, arguments = REGISTRY.invocation(job)
                with patch.object(sys, "argv", arguments):
                    a = cli.build_parser().parse_args()
                self.assertEqual(
                    (
                        a.bake_lora,
                        a.low_ram,
                        a.quantize,
                        a.lora_scales,
                        a.mlx_cache_limit_gb,
                    ),
                    (False, False, 8, [0.4], 2.5),
                )
                if edit:
                    self.assertEqual(list(map(str, a.image_paths)), refs[:count])
                elif count:
                    self.assertEqual(
                        (str(a.image_path), a.image_strength), (refs[0], 0.3)
                    )
