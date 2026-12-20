import copy
import json
import tempfile
import unittest
from pathlib import Path

from fixtures import model_at
from scripts import migrate_klein as migration


class Migration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.roots = {k: root / k for k in ("mlx", "inputs", "loras")}
        for folder in self.roots.values():
            folder.mkdir()
        self.model = model_at(self.roots["mlx"])
        for f in ("a.png", "b.png"):
            (self.roots["inputs"] / f).touch()
        for f in ("a.safetensors", "b.safetensors"):
            (self.roots["loras"] / f).touch()

    def sample(self, edit=False):
        name = "Flux2KleinEdit" if edit else "Flux2KleinGenerate"
        model = "Flux2KleinEditModelLoader" if edit else "Flux2KleinModelLoader"
        old = "FLUX2KLEIN_EDIT_PIPELINE" if edit else "FLUX2KLEIN_PIPELINE"
        fields = ["change one item"]
        if edit:
            fields += ["a.png\nb.png"]
        fields += [768, 1344, 4, 42, "fixed", 1.0, "test/Draft", False if edit else 0.35]
        return {
            "id": "example",
            "nodes": [
                dict(id=1, type=model, pos=[0, 0], inputs=[], outputs=[],
                     widgets_values=["flux2-klein-4b", "8", str(self.model), ""]),
                dict(id=2, type=name, pos=[600, 0], size=[500, 600],
                     inputs=[{"name": "pipeline"}], outputs=[], widgets_values=fields),
            ],
            "links": [[1, 1, 0, 2, 0, old]],
            "extra": {"linearData": {"inputs": [["example:1:loras", "loras", {}]], "outputs": ["2"]}},
        }

    def test_plain_canvas_app_and_template_preserve_settings(self):
        graph = self.sample()
        original = copy.deepcopy(graph)
        result = migration.convert(graph, **self.roots)
        self.assertEqual(graph, original)
        self.assertEqual(migration.convert(result, **self.roots), result)
        nodes = {n["type"]: n for n in result["nodes"]}
        self.assertEqual(nodes["RunnerGenerate"]["widgets_values"],
                         ["change one item", 1344, 768, 4, 42, "fixed", 0.35])
        self.assertEqual(nodes["RunnerDynamicLoRA"]["widgets_values"], ["[none]", 1.0])
        self.assertEqual(nodes["SaveImage"]["widgets_values"], ["test/Draft"])
        form = result["extra"]["linearData"]
        self.assertEqual([r[1] for r in form["inputs"]], ["lora", "scale"])
        self.assertEqual(form["outputs"], [str(nodes["SaveImage"]["id"])])
        graph["clipboardId"] = "clip"
        graph["links"] = [dict(zip(migration.LINK, graph["links"][0]))]
        for doc in ([{"data": json.dumps(graph)}], {"templates": [{"data": json.dumps(graph)}]}):
            out = migration.convert(doc, **self.roots)
            rows = out if isinstance(out, list) else out["templates"]
            pasted = json.loads(rows[0]["data"])
            self.assertTrue(all("origin_id" in e for e in pasted["links"]))
            self.assertEqual(len(pasted["links"]), 3)

    def test_edit_images_and_multiple_loras_keep_order(self):
        graph = self.sample(True)
        graph["nodes"][0]["widgets_values"][-1] = "a.safetensors:0.5\nb.safetensors:-0.1"
        graph["extra"]["linearData"]["inputs"].append(["example:2:image_paths", "image_paths", {}])
        g = migration.convert(graph, **self.roots)
        self.assertEqual([n["widgets_values"] for n in g["nodes"] if n["type"] == "RunnerDynamicLoRA"],
                         [["a.safetensors", 0.5], ["b.safetensors", -0.1]])
        self.assertEqual([n["widgets_values"][0] for n in g["nodes"] if n["type"] == "LoadImage"],
                         ["a.png", "b.png"])
        self.assertEqual([f[1] for f in g["extra"]["linearData"]["inputs"]],
                         ["lora", "scale", "lora", "scale", "image", "image"])
        self.assertNotIn(str(self.model), json.dumps(g))

    def test_ambiguous_or_unsupported_inputs_stop_conversion(self):
        for index, value in [(1, "a.png\nb.png\na.png"), (1, "../loras/a.safetensors"),
                             (-1, True), (-3, 2.5), (5, 2**34)]:
            graph = self.sample(True)
            graph["nodes"][1]["widgets_values"][index] = value
            with self.assertRaises(ValueError):
                migration.convert(graph, **self.roots)
        for raw in ("a.safetensors:nan", "a.safetensors:2.1", "../inputs/a.png"):
            with self.assertRaises(ValueError):
                migration.adapters(raw, self.roots["loras"])
        graph = self.sample()
        graph["nodes"][1]["widgets_values_named"] = {"seed": 5}
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            migration.convert(graph, **self.roots)

    def test_rejects_missing_unsupported_and_unconnected_nodes(self):
        graph = self.sample()
        graph["nodes"][0]["widgets_values"][1] = "4"
        with self.assertRaises(ValueError):
            migration.convert(graph, **self.roots)
        graph = self.sample()
        graph["links"][0][3] = 1
        with self.assertRaises(ValueError):
            migration.convert(graph, **self.roots)
