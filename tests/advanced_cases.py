"""Execute the shipped advanced canvases through the actual isolated ComfyUI queue."""

import asyncio
import json
from pathlib import Path

from PIL import Image

from cases import export_at

WORKER = """
import json
from pathlib import Path
from PIL import Image

job = json.loads(Path("job.json").read_text())
for path in job["images"]:
    with Image.open(path) as image:
        image.verify()
Image.new("RGBA", (64, 80), (1, 2, 3, 51)).save("out.png")
if job["task"] in ("context", "try_on"):
    Image.new("RGB", (128, 80), "blue").save("out_full.png")
if job["task"].startswith("concept"):
    Image.new("RGB", (64, 80), "red").save("out_heatmap.png")
"""


def api_graph(document):
    links = {row[0]: row[1:] for row in document["links"]}
    result = {}
    for node in document["nodes"]:
        params = {}
        for index, socket in enumerate(node["inputs"]):
            key = socket["name"]
            if socket["link"] is not None:
                origin, out, dest, slot, kind = links.pop(socket["link"])
                assert (dest, slot, kind) == (node["id"], index, socket["type"])
                params[key] = [str(origin), out]
            elif "widget" in socket:
                params[key] = node["widgets_values_named"][key]
        result[str(node["id"])] = dict(class_type=node["type"], inputs=params)
    assert not links
    return result


def run_examples(package, extension, runner, execution, executor, models, inputs, stats):
    engine = extension.engine
    runner.WORKER.write_text(WORKER)
    for model in engine.REGISTRY.models:
        export_at(models / "mlx", model)
    for name in ("ic-edit", "ic-style"):
        (models / "loras" / (name + ".safetensors")).touch()
    assets = inputs.parent / "Runner"
    assets.mkdir()
    for name in ("scene", "person", "garment", "reference", "hint"):
        Image.new("RGBA", (64, 80), (10, 20, 30, 51)).save(assets / (name + ".png"))
    for name in ("pose_map.png", "depth_map.png"):
        source = package / "extras" / "maps" / "Runner" / name
        with Image.open(source) as hint:
            assert hint.mode == "RGB" and hint.size == (640, 640)
            assert hint.getbbox() is not None
        (assets / name).write_bytes(source.read_bytes())
    choices = extension.comfy_nodes.loaders.choices("models")
    keys = {engine.catalog.describe(Path(folder))[0] for folder in choices.values()}
    assert keys == {m.key for m in engine.REGISTRY.models}
    print("Model menu", len(keys), "profiles OK")
    examples = sorted((package / "extras" / "advanced").glob("*.json"))
    assert len(examples) == 17
    first = len(stats)
    for path in examples:
        tag = "example-" + path.stem[:2]
        graph = api_graph(json.loads(path.read_text()))
        outputs = [n for n in graph.values() if n["class_type"] == "PreviewImage"]
        assert outputs and all(n["class_type"] != "SaveImage" for n in graph.values())
        valid = asyncio.run(execution.validate_prompt(tag, graph, None))
        assert valid[0] and not valid[3], (tag, valid)
        before = len(stats)
        result = executor.execute(graph, tag, {}, valid[2])
        assert result.success, (tag, result.status_messages)
        expected = [n["inputs"]["model"] for n in graph.values() if n["class_type"] == "RunnerLocalModel"]
        jobs = [s.job for s in stats[before:]]
        assert sorted(expected) == sorted(Path(j["model"]).name for j in jobs)
        if tag in ("example-16", "example-17"):
            kind = "pose_map" if tag == "example-16" else "depth_map"
            assert jobs[0]["controls"] == [[kind, 1.0]]
            assert jobs[0]["strength"] == 0.9
        for job in jobs:
            assert not any(Path(p).exists() for p in job["images"])
            engine.REGISTRY.invocation(job)
    print("Advanced examples", len(examples), "workers", len(stats) - first, "OK")
