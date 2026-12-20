"""Real ComfyUI validation and queue execution with a synthetic file worker."""

import asyncio
from pathlib import Path

from PIL import Image

from cases import export_at

MOCK = """
import json
from pathlib import Path
from PIL import Image
job = json.loads(Path("job.json").read_text())
for i, path in enumerate(job["images"]):
    assert Path(path) == Path.cwd() / f"input-{i}.png"
    with Image.open(path) as source:
        if job["task"] in ("edit", "fill", "try_on", "context", "redux"):
            if ((job["task"] in ("fill", "try_on") and i == 1)
                    or (job.get("has_mask") and i == len(job["images"]) - 1)):
                assert source.mode == "L" and source.getpixel((0, 0)) == 204
            elif job.get("has_alpha") and not i:
                assert source.mode == "RGBA" and source.getpixel((0, 0)) == (1, 2, 3, 51)
            else:
                expected = (4, 5, 6) if i else (1, 2, 3)
                assert source.mode == "RGB" and source.getpixel((0, 0)) == expected
        elif job["task"] == "control" and job.get("has_source"):
            expected = [(1, 2, 3), 204]
            if job["has_control"]:
                expected.insert(0, (4, 5, 6))
            assert source.getpixel((0, 0)) == expected[i]
        elif job["task"] == "union":
            assert source.getpixel((0, 0)) == [(1, 2, 3), (4, 5, 6)][i]
if job["task"] in ("context", "try_on"):
    Image.new("RGB", (128, 80), "blue").save("out_full.png")
if job["task"] in ("concept", "concept_image"):
    Image.new("RGB", (64, 80), "red").save("out_heatmap.png")
Image.new("RGBA", (64, 80), (45, 56, 123, 51)).save("out.png")
"""


def graph_for(folder, node, **values):
    return {
        "1": dict(class_type="RunnerLocalModel", inputs=dict(model=folder.name)),
        "2": dict(class_type=node, inputs=dict(pipeline=["1", 0], **values)),
        "3": dict(class_type="SaveImage", inputs=dict(images=["2", 0], filename_prefix="matrix")),
        "4": dict(class_type="LoadImage", inputs=dict(image="Klein-Q8/test.png")),
    }


def exercise(extension, runner, execution, executor, models, inputs, stats):
    engine = extension.engine
    runner.WORKER.write_text(MOCK)
    start = len(stats)
    covered = set()
    Image.new("RGBA", (64, 80), (1, 2, 3, 51)).save(inputs / "test.png")
    prompt = dict(prompt="window", width=1024, height=1024, steps=0, seed=6, guidance=-1,
                  negative_prompt="")

    Image.new("RGB", (80, 96), (4, 5, 6)).save(inputs / "next.png")

    def run(key, node, values, task, *, stack=(), adapter=False):
        model = engine.REGISTRY.model(key)
        folder = export_at(models / "mlx", model)
        graph = graph_for(folder, node, **values)
        if adapter:
            from fixtures import REBEL
            graph["7"] = dict(class_type="RunnerDynamicLoRA",
                              inputs=dict(pipeline=["1", 0], lora=REBEL, scale=0.6))
            graph["2"]["inputs"]["pipeline"] = ["7", 0]
        graph["8"] = dict(class_type="LoadImage", inputs=dict(image="Klein-Q8/next.png"))
        if values.get("image") == ["12", 0]:
            graph["12"] = dict(class_type="JoinImageWithAlpha", inputs=dict(image=["4", 0], alpha=["4", 1]))
        for pos, strength in enumerate(stack):
            reference = "4" if pos == 0 and task == "redux" else "8"
            ref = dict(image=[reference, 0], redux_strength=strength)
            if pos:
                ref.update(previous=[str(9 + pos), 0])
            graph[str(10 + pos)] = dict(class_type="RunnerReference", inputs=ref)
            graph["2"]["inputs"]["references"] = [str(10 + pos), 0]
        if task == "union":
            graph["10"] = dict(class_type="RunnerControlImage", inputs=dict(image=["4", 0], kind="canny", weight=0.5))
            graph["11"] = dict(class_type="RunnerControlImage",
                               inputs=dict(image=["8", 0], kind="pose", weight=0.8, previous=["10", 0]))
            graph["2"]["inputs"]["controls"] = ["11", 0]
        if task in ("try_on", "context", "concept", "concept_image"):
            name = "heatmap" if task.startswith("concept") else "full"
            graph["5"] = dict(class_type="SaveImage", inputs=dict(images=["2", 1], filename_prefix=name))
        if node in ("RunnerGenerateAdvanced", "RunnerControl", "RunnerEditAdvanced"):
            graph["5"] = dict(class_type="MaskToImage", inputs=dict(mask=["2", 1]))
            graph["6"] = dict(class_type="SaveImage", inputs=dict(images=["5", 0], filename_prefix="alpha"))
        tag = f"mock-{len(stats)}"
        valid = asyncio.run(execution.validate_prompt(tag, graph, None))
        assert valid[0] and not valid[3], valid
        before = len(stats)
        result = executor.execute(graph, tag, {}, valid[2])
        assert result.success and len(stats) == before + 1, result.status_messages
        job = stats[-1].job
        assert job["base_model"] == key and job["task"] == task, job
        assert not any(Path(p).exists() for p in job["images"])
        engine.REGISTRY.invocation(job)
        covered.add((key, task))
        return job

    for key in ("anima-aesthetic", "iris-3b-base", "ming-image-design"):
        job = run(key, "RunnerGenerateAdvanced", dict(prompt, image_strength=0.3), "generate")
        assert job["steps"] == engine.REGISTRY.model(key).steps
    with Image.open(next(inputs.parents[1].glob("alpha*.png"))) as mask:
        assert mask.getpixel((0, 0))[0] == 204  # 1 - 51/255
    job = run("seedvr2-7b", "RunnerSeedVR2",
              dict(image=["4", 0], mode="3x", short_edge=1024, softness=0.25, seed=6), "upscale")
    assert job["resolution"] == "3x" and job["source_size"] == [64, 80]
    edit = dict(prompt, image=["4", 0], denoise=1.0, auto_mask="")
    for key, refs in (("flux2-klein-9b-kv", 2), ("flux3-image-klein", 10), ("qwen-image-edit-2511", 3),
                      ("fibo2-edit-turbo", 5), ("dev-kontext", 1)):
        job = run(key, "RunnerEditAdvanced", edit, "edit", stack=[1.0] * (refs - 1))
        assert len(job["images"]) == refs
    for key in ("qwen-image-2.1", "fibo-edit", "fibo2"):
        job = run(key, "RunnerEditAdvanced", dict(edit, mask=["4", 1]), "edit")
        assert job["has_mask"]
    job = run("qwen-image-2.1-turbo", "RunnerEditAdvanced",
              dict(edit, image=["12", 0], mask=["4", 1], reference_resolution=768), "edit", stack=[1.0])
    assert job["has_mask"] and job["has_alpha"] and job["reference_resolution"] == 768
    run("fibo-edit-rmbg", "RunnerEditAdvanced", dict(edit, prompt=""), "edit")
    positive = {k: v for k, v in prompt.items() if k != "negative_prompt"}
    run("dev-fill", "RunnerFill", dict(positive, image=["4", 0], mask=["4", 1]), "fill")
    job = run("dev-redux", "RunnerRedux", positive, "redux", stack=[0.8, 0.4])
    assert job["strengths"] == [0.8, 0.4]
    for key in ("dev", "dev-fill"):
        run(key, "RunnerInContext", dict(positive, reference=["4", 0]), "context", adapter=True)
    run("dev-fill-catvton", "RunnerTryOn",
        dict(positive, person=["4", 0], person_mask=["4", 1], garment=["8", 0]), "try_on")
    with Image.open(next(inputs.parents[1].glob("full*.png"))) as full:
        assert full.size == (128, 80) and full.getpixel((0, 0)) == (0, 0, 255)
    for file in ("controlnet/krea-2-depth.safetensors", "annotators/body_pose_model.pth"):
        path = models / "mlx" / file
        path.parent.mkdir(exist_ok=True)
        path.touch()
    run("depth-pro", "RunnerDepthPro", dict(image=["4", 0]), "depth_map")
    for key in ("dev-depth", "krea-2"):
        for mode in ("source image", "depth map"):
            job = run(key, "RunnerDepthControl", dict(prompt, image=["4", 0], mode=mode, strength=1), "depth")
            assert job["estimate"] == (mode == "source image")
    for key in ("dev-controlnet-canny", "schnell-controlnet-canny"):
        run(key, "RunnerControl", dict(prompt, control_image=["8", 0], strength=0.4), "control")
    for union in ("qwen-image-2.1-controlnet-union", "qwen-image-2.1-turbo-controlnet-union"):
        pair = dict(prompt, source=["4", 0], mask=["4", 1], strength=1)
        run(union, "RunnerControl", pair, "control")
        run(union, "RunnerControl", dict(pair, control_image=["8", 0], strength=0.2), "control")
    run("dev-controlnet-upscaler", "RunnerControlUpscale",
        dict(positive, image=["4", 0], strength=0.7), "control_upscale")
    basic = {k: v for k, v in positive.items() if k != "guidance"}
    job = run("z-image-turbo-controlnet-union-2.1", "RunnerUnion", dict(basic, strength=0.75), "union")
    assert job["controls"] == [["canny", 0.5], ["pose", 0.8]]
    concept = dict(positive, mode="generate", image_strength=0.2, concept="window", layers="13,14", timesteps="1")
    run("dev", "RunnerConcept", concept, "concept")
    run("schnell", "RunnerConcept", dict(concept, image=["4", 0]), "concept")
    run("krea-dev", "RunnerConcept", dict(concept, image=["4", 0], mode="analyze"), "concept_image")
    with Image.open(next(inputs.parents[1].glob("heatmap*.png"))) as heatmap:
        assert heatmap.size == (64, 80) and heatmap.getpixel((0, 0)) == (255, 0, 0)

    # Every registered combination must also be reachable through a real ComfyUI node.
    expected = {(m.key, cmd.task) for m in engine.REGISTRY.models for cmd in m.commands}
    for key, task in sorted(expected - covered):
        model = engine.REGISTRY.model(key)
        cmd = next(c for c in model.commands if c.task == task)
        if task == "generate":
            settings = dict(prompt, image_strength=0.3)
            if model.steps is None:
                settings.update(steps=30, guidance=3.5)
            if cmd.img2img:
                settings["image"] = ["4", 0]
            run(key, "RunnerGenerateAdvanced", settings, task, adapter=cmd.dynamic_lora)
        elif task == "edit":
            run(key, "RunnerEditAdvanced", edit, task, adapter=cmd.dynamic_lora)
        elif task == "upscale":
            run(key, "RunnerSeedVR2",
                dict(image=["4", 0], mode="2x", short_edge=1024, softness=0.4, seed=6), task)
        elif task in ("concept", "concept_image"):
            mode = "generate" if task == "concept" else "analyze"
            run(key, "RunnerConcept", dict(concept, image=["4", 0], mode=mode), task)
    assert covered == expected, expected - covered
    print("Task matrix", len(covered), "routes", len(stats) - start, "workers OK")
