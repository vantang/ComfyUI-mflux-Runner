"""Local model discovery. No writes, network, model imports or changes to ComfyUI paths."""

import json
import re
from pathlib import Path

INDEX = "model.safetensors.index.json"
MISSING = {
    "mlx": "No Klein 4B Q8 model found. Add it to models/mlx and refresh.",
    "loras": "No LoRA found. Add a .safetensors file to models/loras or bypass this node.",
}


def roots(paths, kind):
    """Honor extra_model_paths.yaml, ComfyUI's active model root, then the legacy root."""
    registered = paths.folder_names_and_paths.get(kind, ([],))[0]
    candidates = [
        *map(Path, registered),
        Path(paths.models_dir) / kind,
        Path.home() / "ComfyUI-Shared" / "models" / kind,
    ]
    return dict.fromkeys(p for p in candidates if p.is_dir())


def read_index(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def is_q8(model):
    name = model.name.lower()
    if "klein" not in name or not re.search(r"(?<![0-9])4b(?![0-9])", name) or "base" in name:
        return False
    meta = read_index(model / "transformer" / INDEX).get("metadata")
    return isinstance(meta, dict) and str(meta.get("quantization_level")) == "8"


def choices(paths, kind):
    if kind not in MISSING:
        raise ValueError("Unknown model category")
    found = {}
    for root in roots(paths, kind):
        pattern = "*/transformer/" + INDEX if kind == "mlx" else "**/*.safetensors"
        for entry in sorted(root.glob(pattern)):
            if not entry.is_file():
                continue
            path = entry.parent.parent if kind == "mlx" else entry
            if kind == "mlx" and not is_q8(path):
                continue
            key = path.relative_to(root).as_posix()
            found.setdefault(key, str(path.absolute()))
    return found


def validate_model(model):
    """Check the local mflux export before a worker can try to resolve missing weights."""
    if not is_q8(model):
        raise ValueError(MISSING["mlx"])
    if not (model / "tokenizer" / "tokenizer.json").is_file():
        raise ValueError("Incomplete Klein Q8 model. Missing tokenizer/tokenizer.json.")
    for component in ("transformer", "text_encoder", "vae"):
        directory = model / component
        weights = read_index(directory / INDEX).get("weight_map")
        if not isinstance(weights, dict) or not weights:
            raise ValueError(f"Missing or invalid {component}/{INDEX} in the local Q8 model.")
        for name in weights.values():
            if not isinstance(name, str) or Path(name).name != name or not name.endswith(".safetensors") or "\x00" in name:
                raise ValueError(f"Invalid {component} shard name. Use a local mflux export.")
        for name in sorted(set(weights.values())):
            if not (directory / name).is_file():
                raise ValueError(f"Missing {component}/{name}. Restore the local Q8 export.")


def select(paths, kind, key):
    # Workflow values are catalog keys, never arbitrary filesystem paths.
    path = choices(paths, kind).get(key) if isinstance(key, str) else None
    if path is None:
        raise ValueError(MISSING[kind] + " Refresh the model list and reselect the file.")
    if kind == "mlx":
        validate_model(Path(path))
    return path
