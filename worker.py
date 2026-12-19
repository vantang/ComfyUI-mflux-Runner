import json
import socket
import sys
from pathlib import Path


def offline(event, args):
    if event == "socket.connect" and args[0].family in (
        socket.AF_INET,
        socket.AF_INET6,
    ):
        raise RuntimeError("Local inference only")


def arguments(j):
    args = [
        "mflux-generate-flux2",
        "--model",
        j["model"],
        "--base-model",
        "flux2-klein-4b",
        "--quantize",
        "8",
        "--guidance",
        "1.0",
        "--mlx-cache-limit-gb",
        "2.5",
        "--no-exif",
        "--output",
        "out.png",
        "--prompt=" + j["prompt"],
    ]
    for key in ("width", "height", "steps", "seed"):
        args.extend(["--" + key, str(j[key])])
    if j["lora"]:
        args.extend(["--lora", j["lora"], str(j["scale"]), "--no-bake-lora"])
    if j["edit"]:
        args.extend(["--image-paths", *j["images"]])
    elif j["images"]:
        args.extend(["--image", j["images"][0], str(j["image_strength"])])
    return args


if __name__ == "__main__":
    sys.addaudithook(offline)
    job = json.loads(Path("job.json").read_text())
    sys.argv = arguments(job)
    try:
        import mlx.core as mx

        mx.set_cache_limit(2_500_000_000)
        if job["edit"]:
            from mflux.models.flux2.cli import flux2_edit_generate as cli
        else:
            from mflux.models.flux2.cli import flux2_generate as cli
    except ImportError:
        sys.exit(72)
    cli.main()
