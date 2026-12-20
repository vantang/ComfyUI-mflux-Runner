"""The common subset of native CLI arguments. Never forward arbitrary job options."""

import math

from . import CACHE_BYTES


def number(value, label, minimum, maximum, *, integer=False):
    valid_type = type(value) is int if integer else type(value) in (int, float)
    if not valid_type or not minimum <= value <= maximum or not math.isfinite(value):
        unit = "an integer " if integer else ""
        raise ValueError(f"{label} must be {unit}between {minimum} and {maximum}.")
    return value


def check_seed(job):
    number(job["seed"], "Seed", 0, 2**32 - 1, integer=True)


def check_adapters(job, supported):
    if job["adapters"] and not supported:
        raise ValueError("Dynamic LoRA is not supported for this task.")
    for _, scale in job["adapters"]:
        number(scale, "LoRA strength", -2, 2)


def model_args(name, job, *, base=True, output="out.png"):
    args = [name, "--model", job["model"]]
    if base:
        args.extend(["--base-model", job["base_model"]])
    if job["bits"]:
        args.extend(["--quantize", str(job["bits"])])
    return [
        *args,
        "--mlx-cache-limit-gb", str(CACHE_BYTES / 1e9),
        "--no-exif", "--output", output,
    ]


def adapter_args(job):
    args = []
    for path, scale in job["adapters"]:
        args.extend(["--lora", path, str(scale)])
    if args:
        args.append("--no-bake-lora")
    return args
