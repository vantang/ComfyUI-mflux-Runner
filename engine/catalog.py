"""Look up local model and LoRA keys inside configured ComfyUI roots."""

from pathlib import Path

from . import REGISTRY
from .exports import MANIFEST, read_index
from .families.klein import KLEIN_4B

LEGACY_Q8 = (KLEIN_4B.key, 8)
MISSING = {
    "mlx": "No Klein 4B Q8 model found. Add it to models/mlx and refresh.",
    "models": "Select a supported local model in models/mlx.",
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


def describe(folder):
    """Inspect only identity and stored precision while populating menus."""
    manifest = None
    if (folder / MANIFEST).exists():
        manifest = read_index(folder / MANIFEST)
    model = REGISTRY.identify(folder.name, manifest)
    return model.key, model.layout.precision(folder, manifest or {})


def choices(paths, kind):
    if kind not in MISSING:
        raise ValueError("Unknown model category")
    found = {}
    for root in roots(paths, "loras" if kind == "loras" else "mlx"):
        if kind == "loras":
            for entry in sorted(root.rglob("*.safetensors")):
                if entry.is_file():
                    found.setdefault(entry.relative_to(root).as_posix(), str(entry.absolute()))
            continue
        for folder in sorted(root.iterdir()):
            if not folder.is_dir() or folder.name.startswith("."):
                continue
            try:
                info = describe(folder)
            except ValueError:
                continue
            if kind == "models" or info == LEGACY_Q8:
                found.setdefault(folder.name, str(folder.absolute()))
    return found


def validate_model(model, kind="mlx"):
    """Check every referenced file before dispatch, without loading any tensors."""
    base, bits = describe(model)
    if kind == "mlx" and (base, bits) != LEGACY_Q8:
        raise ValueError(MISSING["mlx"])
    REGISTRY.model(base).layout.validate(model, bits)
    return base, bits


def lookup(paths, kind, key):
    # Workflow values are catalog keys, never arbitrary filesystem paths.
    path = choices(paths, kind).get(key) if isinstance(key, str) else None
    if path is None:
        raise ValueError(MISSING[kind] + " Refresh the model list and reselect the file.")
    return path


def select(paths, kind, key):
    path = lookup(paths, kind, key)
    if kind != "loras":
        validate_model(Path(path), kind)
    return path
