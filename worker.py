"""Fixed entry point for one isolated inference. Never add job paths to sys.path."""

import importlib.util
import json
import socket
import sys
from pathlib import Path


def offline(event, args):
    if event in ("urllib.Request", "socket.getaddrinfo") or (
        event == "socket.connect" and args[0].family in (socket.AF_INET, socket.AF_INET6)
    ):
        raise RuntimeError("Local inference only")


def _load_engine():
    # Python -I removes the script directory. Load only our sibling package, without
    # importing the ComfyUI entry point or exposing the job directory to imports.
    path = Path(__file__).resolve().with_name("engine") / "__init__.py"
    spec = importlib.util.spec_from_file_location("_mflux_runner_engine", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    sys.addaudithook(offline)
    engine = _load_engine()
    job = json.loads(Path("job.json").read_text())
    load_cli, sys.argv = engine.REGISTRY.invocation(job)
    engine.REGISTRY.prepare_worker(job, Path.cwd())
    try:
        import mlx.core as mx

        mx.set_cache_limit(engine.CACHE_BYTES)
        cli = load_cli()
    except ImportError:
        sys.exit(72)
    engine.REGISTRY.invoke(job, cli)


if __name__ == "__main__":
    main()
