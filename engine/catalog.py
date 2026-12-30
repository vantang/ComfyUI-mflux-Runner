"""Look up local model and LoRA keys inside configured ComfyUI roots."""

from pathlib import Path

from . import REGISTRY
from .exports import MANIFEST, read_index
from .families.klein import KLEIN_4B
from .paths import check_tree, checked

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
    found = {}
    for candidate in candidates:
        try:
            root = candidate.resolve(strict=True)
            if root.is_dir():
                found[root] = None
        except (OSError, RuntimeError, ValueError):
            continue
    return tuple(found)


def describe(folder):
    """Inspect only identity and stored precision while populating menus."""
    checked(folder.parent, folder, directory=True)
    manifest = None
    path = folder / MANIFEST
    if path.is_symlink() or path.exists():
        manifest = read_index(folder, path)
    model = REGISTRY.identify(folder.name, manifest)
    return model.key, model.layout.precision(folder, manifest or {})


def choices(paths, kind):
    if kind not in MISSING:
        raise ValueError("Unknown model category")
    found = {}
    for root in roots(paths, "loras" if kind == "loras" else "mlx"):
        if kind == "loras":
            for entry in sorted(root.rglob("*.safetensors")):
                try:
                    target = checked(root, entry)
                except ValueError:
                    continue
                if target.suffix == ".safetensors":
                    found.setdefault(entry.relative_to(root).as_posix(), str(target))
            continue
        for folder in sorted(root.iterdir()):
            if folder.name.startswith("."):
                continue
            try:
                info = describe(folder)
            except ValueError:
                continue
            if kind == "models" or info == LEGACY_Q8:
                found.setdefault(folder.name, str(folder))
    return found


def validate_model(model, kind="mlx"):
    """Check every referenced file before dispatch, without loading any tensors."""
    base, bits = describe(model)
    if kind == "mlx" and (base, bits) != LEGACY_Q8:
        raise ValueError(MISSING["mlx"])
    check_tree(model)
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


def bind_roots(paths, job):
    """Bind only the selected, host-registered roots to the private worker request."""
    root = Path(job["model"]).parent
    if root not in roots(paths, "mlx"):
        raise ValueError(MISSING["models"])
    available = roots(paths, "loras") if job["adapters"] else ()
    selected = []
    for path, _ in job["adapters"]:
        owner = next((r for r in available if Path(path).is_relative_to(r)), None)
        if owner is None:
            raise ValueError(MISSING["loras"])
        selected.append(str(owner))
    job["roots"] = {"mlx": str(root), "loras": selected}
    verify_selection(job)


def verify_selection(job):
    """Revalidate after queueing as directories and metadata can change in place."""
    folder = Path(job["model"])
    owners = job.get("roots")
    if not isinstance(owners, dict) or set(owners) != {"mlx", "loras"}:
        raise ValueError("Missing catalog roots in the Runner job.")
    if str(folder.parent) != owners["mlx"] or not folder.is_absolute() or folder.name.startswith("."):
        raise ValueError(MISSING["models"])
    if validate_model(folder, "models") != (job["base_model"], job["bits"]):
        raise ValueError("The local model changed. Refresh the model list and reselect it.")
    for (name, _), root in zip(job["adapters"], owners["loras"], strict=True):
        path = Path(name)
        if path.suffix != ".safetensors" or checked(Path(root), path) != path:
            raise ValueError(MISSING["loras"])
