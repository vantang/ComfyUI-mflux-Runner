"""Check the worker environment without importing MLX or loading weights."""

import importlib.metadata as metadata
import platform
import sys


def runtime_error():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return "mflux Runner requires a native arm64 Python on an Apple Silicon Mac."
    if sys.version_info < (3, 11):
        return "mflux Runner requires Python 3.11 or newer. Python 3.12 was tested."
    for name, prefix in (("mflux", "0.24."), ("mlx", "0.32.")):
        try:
            version = metadata.version(name)
        except metadata.PackageNotFoundError:
            return f"Missing {name}. See README for requirements-macos.txt in ComfyUI's Python."
        if not version.startswith(prefix):
            return f"Incompatible {name} {version}. This release targets {name} {prefix}x."
    # Read mflux's own bounds instead of assuming all patch releases are identical.
    try:
        from packaging.requirements import Requirement
    except ImportError:
        return "Missing packaging. Check the mflux installation in ComfyUI's Python."
    for item in metadata.requires("mflux") or ():
        req = Requirement(item)
        if req.name.lower() not in {"torch", "transformers", "pillow", "numpy"}:
            continue
        if req.marker and not req.marker.evaluate():
            continue
        try:
            installed = metadata.version(req.name)
        except metadata.PackageNotFoundError:
            return f"Missing {req.name}. mflux requires {req}. Check the worker environment."
        if not req.specifier.contains(installed, prereleases=True):
            return f"Found {req.name} {installed}. mflux requires {req}. Check the worker environment."
    return None


if __name__ == "__main__":
    error = runtime_error()
    if error:
        sys.exit(error)
    print(
        f"Apple Silicon · Python {platform.python_version()} · "
        f"mflux {metadata.version('mflux')} · MLX {metadata.version('mlx')}"
    )
    print("Version check passed. No weights were loaded.")
