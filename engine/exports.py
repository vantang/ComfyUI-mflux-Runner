"""Read indexed mflux exports without reading tensors or importing inference code."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .paths import checked, open_regular

INDEX = "model.safetensors.index.json"
MANIFEST = "mflux_model.json"
BITS = (3, 4, 5, 6, 8)


class Layout(Protocol):
    @property
    def bits(self) -> tuple[int, ...]: ...

    def precision(self, folder: Path, manifest: dict) -> int: ...
    def validate(self, folder: Path, bits: int) -> None: ...


def read_index(folder, path):
    try:
        with open_regular(checked(folder.parent, path)) as stream:
            data = json.load(stream)
    except (OSError, ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def transformer_dir(folder):
    return folder / "transformer"


def _level(meta):
    if not isinstance(meta, dict):
        return ""
    value = meta.get("quantization_level")
    if value in (None, "None", "null", "") and meta.get("mflux_version"):
        return "0"  # Native export. Only allowed by layouts that explicitly opt in.
    return str(value) if value not in (0, "0") else ""


def _check_shards(folder, directory, bits):
    path = directory / INDEX
    index = read_index(folder, path)
    weights = index.get("weight_map")
    label = path.relative_to(folder)
    if not isinstance(weights, dict) or not weights:
        raise ValueError(f"Missing or invalid {label} in the local export.")
    meta = index.get("metadata")
    if _level(meta) != str(bits):
        raise ValueError(f"Inconsistent quantization metadata in {label}.")
    for name in weights.values():
        if (
            not isinstance(name, str)
            or Path(name).name != name
            or not name.endswith(".safetensors")
            or "\x00" in name
            or "\\" in name
        ):
            raise ValueError(f"Invalid shard name in {label}. Use a local mflux export.")
    for name in sorted(set(weights.values())):
        if not (directory / name).is_file():
            raise ValueError(
                f"Missing {(directory / name).relative_to(folder)}. Restore the local export."
            )


@dataclass(frozen=True)
class IndexedExport:
    """The common mflux-save layout. Model families can override individual requirements."""

    bits: tuple[int, ...] = BITS
    components: tuple[str, ...] = ("transformer", "text_encoder", "vae")
    required_files: tuple[str, ...] = ("tokenizer/tokenizer.json",)
    alternatives: tuple[tuple[str, ...], ...] = ()
    transformer: Callable[[Path], Path] = transformer_dir

    def precision(self, folder, manifest):
        meta = read_index(folder, self.transformer(folder) / INDEX).get("metadata")
        level = _level(meta)
        if level not in {str(i) for i in self.bits}:
            raise ValueError("Expected indexed mflux weights at a supported precision.")
        hints = re.findall(r"(?<![a-z0-9])q([0-9]+)(?![a-z0-9])", folder.name.lower())
        if "-mflux-fp8" in folder.name.lower():
            hints.append("0")
        if manifest.get("quantize") is not None:
            hints.append(str(manifest["quantize"]))
        if any(q != level for q in hints):
            raise ValueError("Model name or manifest disagrees with the stored precision.")
        return int(level)

    def validate(self, folder, bits):
        for name in self.required_files:
            if not (folder / name).is_file():
                raise ValueError(f"Incomplete export. Missing {name}.")
        for options in self.alternatives:
            if not any((folder / name).is_file() for name in options):
                raise ValueError("Incomplete export. Expected one of " + ", ".join(options))
        for component in self.components:
            directory = self.transformer(folder) if component == "transformer" else folder / component
            _check_shards(folder, directory, bits)
