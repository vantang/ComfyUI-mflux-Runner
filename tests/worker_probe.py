"""Execute the shipped worker under -I with a fake native runtime. Used only in tests."""

import json
import runpy
import sys
from pathlib import Path
from types import ModuleType

worker = Path(sys.argv[1]).resolve()
original_path = list(sys.path)
assert sys.flags.isolated and sys.flags.dont_write_bytecode
assert str(worker.parent) not in sys.path and str(Path.cwd()) not in sys.path
events = []


def module(key):
    entry = ModuleType(key)
    entry.__path__ = []  # Never fall through to the installed inference package.
    sys.modules[key] = entry
    return entry


def main():
    events.append(["main", list(sys.argv)])


def cli_entry(package):
    def load(name):
        events.append(["load", name])
        entry = ModuleType(name)
        entry.main = main
        setattr(package, name, entry)
        return entry

    return load


module("mlx").core = module("mlx.core")
sys.modules["mlx.core"].set_cache_limit = lambda value: events.append(["cache", value])
module("mflux")
module("mflux.models")
for family in ("flux2", "krea2", "z_image"):
    base = "mflux.models." + family
    module(base)
    package = module(base + ".cli")
    package.__getattr__ = cli_entry(package)

runpy.run_path(str(worker), run_name="__main__")
assert sys.path == original_path
assert not {"folder_paths", "nodes", "torch", "comfy_api", "comfy_nodes"} & sys.modules.keys()
print(json.dumps(events))
