"""Tiny catalog fixtures with no usable model weights."""

import json
from pathlib import Path

MODEL = "FLUX.2-klein-4B-Q8"
REBEL = "RebelMidjourney (KLEIN 4B).safetensors"
NIJI = "Niji2Klein4B.safetensors"


def model_at(root: Path, name=MODEL, bits=8):
    model = root / name
    (model / "tokenizer").mkdir(parents=True)
    (model / "tokenizer/tokenizer.json").write_text("{}")
    for component in ("transformer", "text_encoder", "vae"):
        directory = model / component
        directory.mkdir()
        (directory / "weights.safetensors").touch()
        (directory / "model.safetensors.index.json").write_text(json.dumps({
            "metadata": {"quantization_level": bits},
            "weight_map": {"dummy": "weights.safetensors"},
        }))
    return model


def krea_at(root: Path, bits=6):
    """mflux-save puts Krea 2's transformer shards at the model root."""
    model = model_at(root, f"krea-2-turbo-mflux-q{bits}", bits)
    for entry in (model / "transformer").iterdir():
        entry.rename(model / entry.name)
    (model / "transformer").rmdir()
    return model
