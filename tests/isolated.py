import argparse
import asyncio
import copy
import gc
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from PIL import Image
from fixtures import NIJI, REBEL, krea_at, model_at
from navigator import Navigator, stamp

if not __debug__:
    raise RuntimeError("Run without -O")
repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("core", type=Path)
parser.add_argument("--package", type=Path, default=repo, help="Test an extracted Runner package")
parser.add_argument("--schema-out", type=Path, help="Export node definitions for offline UI inspection")
parser.add_argument("--inventory-out", type=Path, help="Export only public Runner IDs, labels and socket types")
mode = parser.add_mutually_exclusive_group()
mode.add_argument(
    "--real", action="store_true", help="Run the one-image historical regression"
)
mode.add_argument(
    "--demo",
    action="store_true",
    help="Run two real navigator images and save the comparison",
)
args = parser.parse_args()
core = args.core.resolve()
real = args.real or args.demo
package = args.package.resolve()
if real and (package != repo or args.schema_out or args.inventory_out):
    parser.error("Package and schema tests are mock-only")
sys.argv = [sys.argv[0]]
sys.path.insert(0, str(core))
import comfy.cli_args  # noqa: E402

comfy.cli_args.args.cpu = True
import execution  # noqa: E402
import folder_paths  # noqa: E402
import nodes  # noqa: E402


def sample(pid=os.getpid()):
    return list(map(int, subprocess.check_output([sensor, str(pid)]).split()))


def cool(previous_exit=None):
    start = time.monotonic()
    while True:
        t, p, swap, _ = sample()
        ac = b"AC Power" in subprocess.check_output(["pmset", "-g", "batt"])
        now = time.monotonic()
        gap = now - previous_exit if previous_exit else None
        if args.demo:
            demo.cooling.append(
                dict(
                    local=stamp(),
                    thermal=t,
                    pressure=p,
                    ac=ac,
                    swapout_bytes=swap,
                    stable_s=round(now - start, 3),
                    gap_s=round(gap, 3) if gap else None,
                )
            )
            demo.write_csv("cooling", demo.cooling)
        if t != 0 or p != 1 or not ac:
            raise RuntimeError(
                f"Cold start unavailable: thermal={t}, pressure={p}, AC={ac}"
            )
        if now - start >= 60 and (gap is None or gap >= 180):
            return
        time.sleep(5)


def node_info(name):
    cls = nodes.NODE_CLASS_MAPPINGS[name]
    if hasattr(cls, "GET_NODE_INFO_V1"):
        return cls.GET_NODE_INFO_V1()
    inputs = cls.INPUT_TYPES()
    return dict(
        input=inputs,
        input_order={k: list(v) for k, v in inputs.items()},
        output=cls.RETURN_TYPES,
        output_name=getattr(cls, "RETURN_NAMES", cls.RETURN_TYPES),
        output_is_list=getattr(cls, "OUTPUT_IS_LIST", [False] * len(cls.RETURN_TYPES)),
        name=name,
        display_name=nodes.NODE_DISPLAY_NAME_MAPPINGS.get(name, name),
        python_module=getattr(cls, "RELATIVE_PYTHON_MODULE", "nodes"),
        description=getattr(cls, "DESCRIPTION", ""),
        category=getattr(cls, "CATEGORY", "sd"),
        output_node=getattr(cls, "OUTPUT_NODE", False),
    )


class NoInferenceImports:
    """Keep node discovery possible on extraction hosts without an MLX runtime."""

    @staticmethod
    def find_spec(fullname, path=None, target=None):
        if fullname.partition(".")[0] in ("mlx", "mflux"):
            raise AssertionError(f"The ComfyUI host tried to import {fullname}")


def inventory(names):
    public = []
    for name in sorted(names):
        info = node_info(name)
        public.append(dict(
            node_id=name, display_name=info["display_name"], category=info["category"],
            inputs={group: {key: spec[0] if isinstance(spec[0], str) else "COMBO"
                            for key, spec in info["input"].get(group, {}).items()}
                    for group in ("required", "optional")},
            outputs=info["output"],
        ))
    return public


def check_templates(root):
    # Use ComfyUI's actual discovery handler, entirely in memory, with no server.
    from aiohttp import web
    from app.custom_node_manager import CustomNodeManager

    link = root / "custom_nodes" / package.name
    link.parent.mkdir()
    link.symlink_to(package, target_is_directory=True)
    folder_paths.folder_names_and_paths["custom_nodes"] = ([str(link.parent)], set())
    routes = web.RouteTableDef()
    app = web.Application()
    CustomNodeManager().add_routes(routes, app, [(package.name, str(link))])
    handler = next(r.handler for r in routes if r.path == "/workflow_templates")
    listing = json.loads(asyncio.run(handler(None)).text)
    expected = sorted(p.stem for p in (package / "example_workflows").glob("*.json"))
    assert len(expected) == 9 and sorted(listing[package.name]) == expected, listing
    print("ComfyUI example discovery OK", len(expected))


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    sensor = root / "sensor"
    inputs = root / "input" / "Klein-Q8"
    inputs.mkdir(parents=True)
    if args.real:
        (inputs / "fox.png").write_bytes(
            (Path.home() / "ComfyUI/input/Klein-Q8/fox.png").read_bytes()
        )
    if not real:
        os.environ["HOME"] = tmp  # Hide any personal fallback model directory.
        for name in ("fox.png", "workshop.png", "train.png"):
            Image.new("RGB", (1024, 1024), "blue").save(inputs / name)
        models = root / "models"
        folder_paths.models_dir = str(models)
        folder_paths.folder_names_and_paths["mlx"] = ([str(models / "mlx")], set())
        folder_paths.folder_names_and_paths["loras"] = ([str(models / "loras")], {".safetensors"})
        fake = models / "loras" / REBEL
        fake.parent.mkdir(parents=True)
        check_templates(root)
    folder_paths.set_input_directory(str(inputs.parent))
    folder_paths.set_temp_directory(tmp)
    folder_paths.set_output_directory(tmp)
    import comfy_extras.nodes_post_processing  # noqa: F401 - initialize native circular imports

    for name in (
        "nodes_images",
        "nodes_mask",
        "nodes_compositing",
        "nodes_primitive",
        "nodes_post_processing",
    ):
        assert asyncio.run(
            nodes.load_custom_node(str(core / f"comfy_extras/{name}.py"))
        )
    if not real:
        sys.meta_path.insert(0, NoInferenceImports())
    assert asyncio.run(nodes.load_custom_node(str(package)))
    runner = sys.modules[
        next(
            k
            for k, v in list(sys.modules.items())
            if getattr(v, "__file__", None) == str(package / "runner.py")
        )
    ]
    graph = json.loads(
        (
            repo / ("extras/api/06.json" if args.demo else "tests/regression.json")
        ).read_text()
    )
    if not real:
        extension = sys.modules[runner.__package__]
        runtime_error = extension.runtime.runtime_error()
        if runtime_error:
            with TestCase().assertLogs(level="ERROR"):
                invalid = asyncio.run(execution.validate_prompt("runtime", copy.deepcopy(graph), None))
            assert not invalid[0] and runtime_error in str(invalid), invalid
            print("Diagnostic check OK", runtime_error)
            extension.runtime.runtime_error = lambda: None  # Remaining checks use a color fixture.

        # A stale graph fails clearly even before anything is installed.
        choices = extension.comfy_nodes.loaders.choices
        assert not choices("mlx") and not choices("loras")
        manifest = json.loads((package / "node_list.json").read_text())
        empty_inventory = inventory(manifest)
        assert not hasattr(extension, "NODE_CLASS_MAPPINGS")
        with TestCase().assertLogs(level="ERROR"):
            missing = asyncio.run(execution.validate_prompt("empty", copy.deepcopy(graph), None))
        assert not missing[0] and "Klein 4B Q8" in str(missing), missing
        model_at(models / "mlx")
        fake.write_text("green")
        (models / "loras" / NIJI).write_text("blue")
        types = set(manifest)
        actual = {k: v for k, v in nodes.NODE_CLASS_MAPPINGS.items()
                  if v.__module__.startswith(extension.__name__ + ".")}
        assert types == set(actual), (types, set(actual))
        assert {k: node_info(k)["display_name"] for k in actual} == manifest
        print("Runtime nodes match node_list.json", len(types))
        assert "mlx.core" not in sys.modules and "mflux" not in sys.modules
        print("V3 registration, empty catalog and offline fixtures OK")
    valid = asyncio.run(execution.validate_prompt("test", graph, None))
    assert valid[0] and not valid[3], valid
    server = SimpleNamespace(client_id=None, send_sync=lambda *a: None)
    from server import PromptServer

    server.send_progress_text = lambda *a: None
    PromptServer.instance = server
    executor = execution.PromptExecutor(
        server, cache_args={"ram": 0, "ram_inactive": 0}
    )
    if args.demo:
        demo = Navigator(repo / "artifacts", copy.deepcopy(graph))
    if real:
        subprocess.run(
            [
                "clang",
                "-framework",
                "Foundation",
                repo / "tests/sensor.m",
                "-o",
                sensor,
            ],
            check=True,
        )
        cool()
        before = sample()
    else:
        runner.WORKER = root / "mock.py"
        runner.WORKER.write_text("""
import json
from pathlib import Path
from PIL import Image

j=json.loads(Path("job.json").read_text())
assert len(j["images"]) == {736929:2,260128:1,563014:1,513889:1,174962:1}.get(j["seed"],0)
for path in j["images"]:
    with Image.open(path) as image:
        image.verify()
if j["task"] == "edit" and len(j["images"])==2:
    assert Image.open(j["images"][1]).getpixel((0,0))==(0,0,255)
colors={"blue":"blue","green":"green"}
color=colors.get(Path(j["adapters"][-1][0]).read_text(), "red") if j["adapters"] else "red"
Image.new("RGBA" if j["adapters"] else "RGB",(j["width"],j["height"]),color).save("out.png")
""")
    stats = []

    class Measured(subprocess.Popen):
        def __init__(self, *a, **kw):
            if not real:
                # Mock only inference. Check every packaged workflow with the
                # same request and filesystem validation as the real worker.
                self.job = extension.engine.read_job(Path(kw["cwd"]))
            if args.demo:
                self.work = Path(kw["cwd"])
            if args.demo and stats:
                print("Cooling between images...", flush=True)
                pause = time.monotonic()
                cool(stats[-1].ended)
                self.cooling = time.monotonic() - pause
                if sample()[2] != before[2]:
                    raise RuntimeError("Swap-out detected")
            if args.demo:
                self.case = demo.prepare(self.work)
            self.started = time.monotonic()
            super().__init__(*a, **kw)
            stats.append(self)

        def poll(self):
            code = super().poll()
            if (
                code is None
                and real
                and time.monotonic() - getattr(self, "last", 0) >= 0.2
            ):
                self.last = time.monotonic()
                t, p, s, m = sample(self.pid)
                if args.demo:
                    demo.record(
                        self.case, self.last - self.started, (t, p, s, m), sample()[3]
                    )
                self.peak = max(getattr(self, "peak", 0), m)
                if t >= 2 or p != 1 or s != before[2]:
                    self.kill()
                    self.wait()
                    raise RuntimeError((t, p, s))
            elif code is not None and not hasattr(self, "ended"):
                self.ended = time.monotonic()
                self.wall = self.ended - self.started
                if args.demo and code == 0:
                    demo.archive(self.case, self.work, self.wall, sample())
            return code

    runner.subprocess = SimpleNamespace(
        Popen=Measured,
        DEVNULL=subprocess.DEVNULL,
        STDOUT=subprocess.STDOUT,
        TimeoutExpired=subprocess.TimeoutExpired,
    )
    if args.demo:
        start = time.monotonic()
        result = executor.execute(graph, "demo", {}, valid[2])
        total = time.monotonic() - start
        assert (
            result.success and len(stats) == 2 and all(p.returncode == 0 for p in stats)
        )
        gc.collect()
        demo.finish(next(root.glob("*.png")), total, stats, before, sample())
    for i in range(0 if args.demo else 1 if real else 2):
        if not real:
            fake.write_text(["green", "blue"][i])
        start = time.monotonic()
        result = executor.execute(copy.deepcopy(graph), str(i), {}, valid[2])
        total = time.monotonic() - start
        assert result.success and len(stats) == i + 1, result.status_messages
        child = stats[-1]
        assert child.returncode == 0
        if not real:
            with Image.open(
                max(root.glob("*.png"), key=lambda p: p.stat().st_mtime_ns)
            ) as preview:
                assert preview.mode == "RGB", preview.mode
                assert (
                    preview.getpixel((1100, 0))
                    == [(0, 128, 0), (0, 0, 255)][i]
                )
        if real:
            gc.collect()
            after = sample()
            print(
                dict(
                    total=total,
                    child=child.wall,
                    peak=child.peak,
                    before=before,
                    after=after,
                )
            )
            with (
                Image.open(next(root.glob("*.png"))) as img,
                Image.open(
                    Path.home()
                    / "ComfyUI/output/Klein-Q8/mflux-ABC-20261218/B-RebelMJ-040-dynamic.png"
                ) as ref,
            ):
                assert img.size == (2056, 1024), img.size
                assert (
                    img.convert("RGB").crop((1032, 0, 2056, 1024)).tobytes()
                    == ref.convert("RGB").tobytes()
                )
            print("RGB identical")
    if not real:
        for path in sorted((package / "extras/api").glob("*.json")):
            graph = json.loads(path.read_text())
            valid = asyncio.run(execution.validate_prompt(path.stem, graph, None))
            assert valid[0] and not valid[3], valid
            count = len(stats)
            result = executor.execute(graph, path.stem, {}, valid[2])
            assert result.success and len(stats) == count + (
                2 if path.stem in {"06", "08"} else 1
            ), result.status_messages
            if path.stem in {"06", "08"}:
                with Image.open(
                    max(root.glob("*.png"), key=lambda p: p.stat().st_mtime_ns)
                ) as preview:
                    assert preview.convert("RGB").getpixel((0, 0)) == (255, 0, 0)
                    assert preview.convert("RGB").getpixel((1100, 0)) == (0, 0, 255)
            print(path.stem, "OK")
        assert len(stats) == 13
        assert stats[-1].job["steps"] == 4 and stats[-1].job["adapters"] == []
        for path in (fake, models / "loras" / NIJI):
            header = b'{"x.lora_down.weight":{}}'
            path.write_bytes(len(header).to_bytes(8, "little") + header)
        for model, base, bits, steps in (
            (krea_at(models / "mlx"), "krea-2", 6, 8),
            (model_at(models / "mlx", "Z-Image-Turbo-Q8"), "z-image-turbo", 8, 9),
            (model_at(models / "mlx", "Klein-9B-Q4", 4), "flux2-klein-9b", 4, 4),
            (model_at(models / "mlx", "Klein-4B-Q5", 5), "flux2-klein-4b", 5, 4),
        ):
            graph = json.loads((package / "extras/api/09.json").read_text())
            graph["1"]["inputs"]["model"] = model.name
            graph["3"]["inputs"].update(lora=REBEL, scale=0.5)
            graph["4"] = dict(class_type="RunnerDynamicLoRA",
                              inputs=dict(pipeline=["3", 0], lora=NIJI, scale=-0.2))
            graph["2"]["inputs"]["pipeline"] = ["4", 0]
            valid = asyncio.run(execution.validate_prompt(base, graph, None))
            assert valid[0] and not valid[3], valid
            count = len(stats)
            result = executor.execute(graph, base, {}, valid[2])
            assert result.success and len(stats) == count + 1, result.status_messages
            job = stats[-1].job
            assert (job["base_model"], job["bits"], job["steps"]) == (base, bits, steps)
            assert [(Path(p).name, s) for p, s in job["adapters"]] == [(REBEL, 0.5), (NIJI, -0.2)]
            if base in ("krea-2", "z-image-turbo"):
                config = extension.comfy_nodes.Config(str(model), base, bits)
                with TestCase().assertRaisesRegex(ValueError, "Unsupported task"):
                    extension.Edit.execute(config, "edit", 1024, 1024, steps, 42)
            print(base, bits, steps, "OK")
        assert len(stats) == 17
        from graph_cases import exercise
        exercise(extension, runner, execution, executor, models, inputs, stats)
        from advanced_cases import run_examples
        run_examples(package, extension, runner, execution, executor, models, inputs, stats)
        assert inventory(manifest) == empty_inventory
        print("Public node inventory stable with empty and populated catalogs", len(manifest))
        if args.inventory_out:
            args.inventory_out.write_text(json.dumps(empty_inventory, ensure_ascii=False, indent=2) + "\n")
        if args.schema_out:
            types.update(("MaskToImage", "JoinImageWithAlpha"))
            for api_file in (package / "extras/api").glob("*.json"):
                types.update(n["class_type"] for n in json.loads(api_file.read_text()).values())
            schemas = {name: node_info(name) for name in sorted(types)}
            args.schema_out.write_text(json.dumps(schemas, ensure_ascii=False, indent=2))
        assert all(child.returncode == 0 for child in stats)
        assert "mlx.core" not in sys.modules and "mflux" not in sys.modules
    print("passed", len(stats))
