"""Local model catalog samples, without weights, for both CLI and ComfyUI tests."""

import json
from pathlib import Path

from PIL import Image


def export_at(root, model, bits=4, *, name=None):
    if model.key == "depth-pro":
        folder = root / "depth-pro"
        folder.mkdir(exist_ok=True, parents=True)
        (folder / "depth_pro.pt").touch()
        return folder
    if model.key == "lens-turbo":
        folder = root / (name or "lens-turbo")
        for f in (*model.layout.required_files, "encoder/model.safetensors", "vae/model.safetensors"):
            (folder / f).parent.mkdir(parents=True, exist_ok=True)
            (folder / f).write_text("{}")
        return folder
    folder = root / (name or (f"{model.key}-mflux-q{bits}" if bits else f"{model.key}-mflux-fp8"))
    folder.mkdir(parents=True, exist_ok=True)
    layout = model.layout
    manifest = dict(model_name=model.key, base_model=None, quantize=bits or None)
    (folder / "mflux_model.json").write_text(json.dumps(manifest))
    for f in layout.required_files:
        (folder / f).parent.mkdir(parents=True, exist_ok=True)
        (folder / f).write_text("{}")
    for options in layout.alternatives:
        (folder / options[0]).parent.mkdir(parents=True, exist_ok=True)
        (folder / options[0]).touch()
    for command in model.commands:
        for f in getattr(command, "required_files", ()):
            (folder / f).parent.mkdir(parents=True, exist_ok=True)
            (folder / f).write_text("{}")
    for key in layout.components:
        subdir = folder / key
        if key == "transformer" and model.key == "krea-2":
            subdir = folder
        subdir.mkdir(exist_ok=True)
        (subdir / "empty.safetensors").touch()
        weights = {"fixture": "empty.safetensors"}
        if model.key.startswith("seedvr2") and key == "transformer":
            n = 32 if model.key.endswith("3b") else 36
            weights = {f"blocks.{i}.fixture": "empty.safetensors" for i in range(n)}
        data = {"weight_map": weights, "metadata": {"quantization_level": str(bits or None), "mflux_version": "0.24.0"}}
        (subdir / "model.safetensors.index.json").write_text(json.dumps(data))
    return folder


def sample_job(folder, model, task, count=0, **kwargs):
    images = []
    for i in range(count):
        # Some validators receive the fixture's temporary root itself. Never
        # write outside that directory, even when running tests concurrently.
        p = Path(folder) / f"input {i}.png"
        Image.new("RGB", (64, 80), (1, 2, 3 + i)).save(p)
        images.append(str(p))
    job = dict(model=str(folder), base_model=model.key, bits=4 if 4 in model.layout.bits else 0, adapters=[],
               steps=0, seed=42, width=1024, height=1024,
               prompt="--output=unexpected.png\nwindow", task=task, images=images,
               source_size=[64, 80], image_strength=0.3)
    job.update(kwargs)
    return job
