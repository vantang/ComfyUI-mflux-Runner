"""Load the bundled native entry points under -I using the real worker restrictions."""

import json
import os
import runpy
import sys
from pathlib import Path

assert sys.flags.isolated and sys.flags.dont_write_bytecode
assert os.environ["HF_HUB_OFFLINE"] == "1"
assert os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] == "1"
worker = runpy.run_path(str(Path(__file__).resolve().parents[1] / "worker.py"))
sys.addaudithook(worker["offline"])
engine = worker["_load_engine"]()
assert "mflux" not in sys.modules and "mlx.core" not in sys.modules

import mlx.core as mx  # noqa: E402

mx.set_cache_limit(engine.CACHE_BYTES)
# Only import the modules. Never dispatch their main functions or create a model.
entries = {}
for model in engine.REGISTRY.models:
    for command in model.commands:
        cli = command.load_cli()
        assert callable(cli.main)
        entries[command.name] = cli.__name__

from huggingface_hub import constants  # noqa: E402
from mflux.cli.defaults import defaults  # noqa: E402

assert Path(constants.HF_HUB_CACHE).resolve() == Path.cwd() / "hub"
assert defaults.MFLUX_CACHE_DIR == Path.cwd() / "mflux-cache"
assert not {"comfy_api", "folder_paths", "comfy_nodes"} & sys.modules.keys()
Path("imports.json").write_text(json.dumps(entries))
