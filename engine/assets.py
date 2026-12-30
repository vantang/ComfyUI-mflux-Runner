"""Fixed local auxiliary weights. Workflow values never specify files or cache locations."""

from pathlib import Path

from .paths import checked

# mflux 0.24.0 pins both annotators to the same snapshot.
ANNOTATORS = "982e7edaec38759d914a963c48c4726685de7d96"
FILES = {
    "depth": "depth-pro/depth_pro.pt",
    "hed": "annotators/ControlNetHED.pth",
    "pose": "annotators/body_pose_model.pth",
    "krea": "controlnet/krea-2-depth.safetensors",
}


def path_for(job, key):
    if job["base_model"] == "depth-pro" and key == "depth":
        return Path(job["model"]) / "depth_pro.pt"
    return Path(job["model"]).parent / FILES[key]


def required_assets(job, command):
    keys = getattr(command, "assets", lambda _: ())(job)
    for key in dict.fromkeys(keys):
        source = path_for(job, key)
        try:
            checked(Path(job["model"]).parent, source)
        except ValueError:
            raise ValueError(f"Missing or unsafe companion mlx/{FILES[key]}. No weights will be downloaded.") from None
        yield key, source


def mount_assets(assets, root):
    """Reproduce native *local* cache lookups inside the temporary job only."""
    for key, source in assets:
        if key == "depth":
            target = root / "mflux-cache" / "depth_pro" / source.name
        elif key in ("hed", "pose"):
            target = root / "hub" / "models--lllyasviel--Annotators" / "snapshots" / ANNOTATORS / source.name
        else:
            continue  # Krea accepts a direct path.
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source)
