"""Offline release checks and deterministic release ZIPs. No Registry requests."""

import argparse
import ast
import hashlib
import io
import json
import re
import subprocess
import time
import tomllib
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

import pathspec
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPO = "ComfyUI-mflux-Runner"
RUNTIME = {
    "__init__.py", "runner.py", "runtime.py", "worker.py",
    "comfy_nodes/composition.py", "comfy_nodes/edit.py",
    "comfy_nodes/concept.py", "comfy_nodes/control.py", "comfy_nodes/union.py",
    "comfy_nodes/execution.py", "comfy_nodes/upscale.py",
    "comfy_nodes/__init__.py", "comfy_nodes/generation.py", "comfy_nodes/loaders.py",
    "engine/__init__.py", "engine/catalog.py", "engine/exports.py", "engine/paths.py", "engine/registry.py",
    "engine/tasks/__init__.py", "engine/tasks/generation.py",
    "engine/families/__init__.py", "engine/families/klein.py",
    "engine/assets.py", "engine/tasks/concept.py", "engine/tasks/control.py",
    "engine/tasks/depth.py", "engine/tasks/union.py",
    "engine/families/depth_pro.py", "engine/families/flux_control.py",
    "engine/adapters.py", "engine/families/lens.py",
    "engine/tasks/edit.py", "engine/tasks/references.py",
    "engine/tasks/options.py", "engine/tasks/upscale.py",
    "engine/families/anima.py", "engine/families/iris.py", "engine/families/ming.py",
    "engine/families/seedvr2.py",
    "engine/families/boogu.py", "engine/families/ernie.py", "engine/families/fibo.py",
    "engine/families/fibo2.py", "engine/families/flux.py", "engine/families/flux3.py",
    "engine/families/ideogram.py", "engine/families/moss.py", "engine/families/qwen.py",
    "engine/families/qwen21.py",
    "engine/families/krea2.py", "engine/families/z_image.py",
}
LEGACY = {"RunnerKleinQ8", "RunnerLocalModel", "RunnerDynamicLoRA", "RunnerGenerate", "RunnerEdit"}
REQUIRED = RUNTIME | {
    "node_list.json",
    "docs/MODELS.md", "docs/WORKFLOWS.md", "docs/WORKFLOWS.zh-CN.md",
    "pyproject.toml", "LICENSE", "README.md", "README.zh-CN.md", "CHANGELOG.md",
    "SECURITY.md", "VALIDATION.md", "requirements.txt", "requirements-macos.txt",
    "assets/icon.png", "assets/banner.png", "assets/workflow.png",
    "extras/maps/Runner/depth_map.png", "extras/maps/Runner/pose_map.png",
    "docs/benchmarks/memory.png", "docs/benchmarks/memory-en.png",
    "docs/benchmarks/m5-20261219.csv", "docs/benchmarks/m5-pose.png", "docs/benchmarks/m5-depth.png",
    "docs/benchmarks/m5-resize.png", "docs/benchmarks/m5-concept.png", "docs/benchmarks/m5-inspect.png",
    "docs/benchmarks/klein-20261220.csv", "docs/benchmarks/klein-groups-20261220.csv",
    "docs/benchmarks/camera-shop.txt", "extras/Runner-templates.json",
}
PRIVATE = re.compile(
    r"/Users/[\w.-]+/|/home/[\w.-]+/|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_[a-zA-Z0-9]{30,}|github_pat_[\w]{40,}|hf_[a-zA-Z0-9]{30,})\b"
)
FORBIDDEN = re.compile(
    r"(^|/)(\.env[^/]*|\.venv|\.local|\.DS_Store|__pycache__|credentials|logs?|artifacts|"
    r"models|input|output|temp|dist|build)(/|$)|\.(?:pyc|log|safetensors|gguf|ckpt|pt|pth|pem|key|zip)$",
    re.IGNORECASE,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_entrypoint(tree, declared):
    """Match the bundled classes to the V3 list without importing ComfyUI in portable CI."""
    imports = {
        alias.asname or alias.name: (item.module, alias.name)
        for item in tree.body if isinstance(item, ast.ImportFrom) and item.level == 1
        for alias in item.names
    }

    def returned(body, name):
        methods = [n for n in body if isinstance(n, ast.AsyncFunctionDef) and n.name == name]
        require(len(methods) == 1, f"Expected a single async {name}")
        values = [n.value for n in methods[0].body if isinstance(n, ast.Return)]
        require(len(values) == 1, f"Expected a direct return in {name}")
        return values[0]

    entry = returned(tree.body, "comfy_entrypoint")
    require(isinstance(entry, ast.Call) and isinstance(entry.func, ast.Name), "Expected a V3 extension")
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == entry.func.id]
    require(len(classes) == 1, "Missing V3 extension class")
    nodes = returned(classes[0].body, "get_node_list")
    require(isinstance(nodes, ast.List) and all(isinstance(n, ast.Name) for n in nodes.elts),
            "Use an explicit list of V3 node classes")
    selected = [imports.get(n.id) for n in nodes.elts]
    require(len(selected) == len(declared) and set(selected) == set(declared),
            "V3 get_node_list differs from the bundled node classes")


def check_nodes(package):
    """Keep the static Manager scan, explicit list and V3 extension in sync."""
    def unique(pairs):
        require(len(pairs) == len(dict(pairs)), "Duplicate Manager node ID")
        return dict(pairs)

    manifest = json.loads(package["node_list.json"], object_pairs_hook=unique)
    require(isinstance(manifest, dict) and LEGACY <= manifest.keys(), "Missing Runner node IDs")
    require(all(isinstance(name, str) and name.strip() for name in manifest.values()), "Missing node titles")
    declarations = {}
    classes = []
    entrypoint = None
    for name, data in package.items():
        if not name.endswith(".py"):
            continue
        tree = ast.parse(data, filename=name)
        if name == "__init__.py":
            entrypoint = tree
            for item in ast.walk(tree):
                if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store):
                    require(item.id != "NODE_CLASS_MAPPINGS", "Legacy registration would supersede V3")
                if isinstance(item, ast.alias):
                    require((item.asname or item.name) != "NODE_CLASS_MAPPINGS", "Legacy registration import")
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            if not any(getattr(base, "attr", None) == "ComfyNode" for base in node.bases):
                continue
            schemas = [call for method in node.body if isinstance(method, ast.FunctionDef)
                       and method.name == "define_schema" for call in ast.walk(method)
                       if isinstance(call, ast.Call) and getattr(call.func, "attr", None) == "Schema"]
            require(len(schemas) == 1, f"Provide one static schema in {name}:{node.name}")
            fields = {kw.arg: kw.value.value for kw in schemas[0].keywords
                      if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)}
            key = fields.get("node_id")
            require(key and fields.get("display_name"), f"Use a literal V3 ID and title in {name}:{node.name}")
            require(key not in declarations, f"Duplicate V3 node ID {key}")
            declarations[key] = fields["display_name"]
            classes.append((name.removesuffix(".py").replace("/", "."), node.name))
    require(declarations == manifest, "Manager node_list.json and V3 declarations differ")
    if entrypoint is not None:
        require(len(classes) == len(set(classes)), "Duplicate V3 class name within a module")
        check_entrypoint(entrypoint, classes)
    return set(declarations)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def tracked_files():
    require(not git("diff", "--name-only"), "Stage tracked edits before checking the candidate")
    files = {}
    for name in git("ls-files", "-z").rstrip("\0").split("\0"):
        path = ROOT / name
        require(not FORBIDDEN.search(name), f"Unexpected tracked path {name}")
        require(not path.is_symlink() and path.is_file(), f"Invalid file {name}")
        require(path.stat().st_size < 4_000_000, f"Review large file {name}")
        data = path.read_bytes()
        if name.endswith(".png"):
            require(name in REQUIRED, f"Review unlisted binary {name}")
            with Image.open(io.BytesIO(data)) as img:
                require(not img.getexif() and not img.text, f"Remove image metadata from {name}")
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
        else:
            text = data.decode("utf-8")
            require(not PRIVATE.search(text), f"Possible private data in {name}")
            if name.endswith(".json"):
                json.loads(text)
            if name.endswith(".py"):
                ast.parse(text, filename=name)
        files[name] = data
    return files


def check_docs(files):
    for name, data in files.items():
        if not name.endswith(".md"):
            continue
        for href in re.findall(r"\]\(([^)\s]+)\)", data.decode()):
            link = urlparse(href)
            if link.scheme in {"https", "mailto"}:
                continue
            path = (ROOT / name).parent / unquote(link.path) if link.path else ROOT / name
            target = path.resolve().relative_to(ROOT).as_posix()
            require(target in files or any(k.startswith(target + "/") for k in files),
                    f"Missing link in {name} -> {target}")
            if link.fragment and target.endswith(".md"):
                headings = re.findall(r"^#{1,6} (.+)$", files[target].decode(), re.MULTILINE)
                anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                require(unquote(link.fragment) in anchors, f"Broken heading link in {name} -> {href}")


def check_github_release(files):
    path = ".github/workflows/release.yml"
    require(path in files, "Missing manual GitHub release workflow")
    workflow = yaml.load(files[path], Loader=yaml.BaseLoader)
    require(set(workflow["on"]) == {"workflow_dispatch"}, "GitHub releases must be manual")
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    require(inputs["confirmation"]["default"] == "preview" and inputs["approved_sha"]["required"] == "true",
            "Default to preview with an approved commit")
    require(workflow["permissions"] == {"contents": "read"} and "secrets." not in str(workflow),
            "The GitHub workflow must not need stored credentials")
    jobs = workflow["jobs"]
    require(set(jobs) == {"build", "release"} and "permissions" not in jobs["build"], "Build must be read-only")
    release = jobs["release"]
    require(release["needs"] == "build" and release["permissions"] == {"contents": "write"},
            "Only the gated release job may write")
    require(" ".join(release.get("if", "").split()) == (
        "${{ inputs.confirmation == 'release-mflux-runner' && github.repository == 'vantang/ComfyUI-mflux-Runner' "
        "&& github.ref_type == 'tag' && github.sha == inputs.approved_sha }}"), "Missing release confirmation")
    for job in jobs.values():
        checkout = job["steps"][0]["with"]
        require(checkout["ref"] == "${{ github.sha }}" and checkout["persist-credentials"] == "false",
                "Check out the approved SHA without saving credentials")
        for step in job["steps"]:
            if "uses" in step:
                require(re.fullmatch(r"actions/[\w-]+@[0-9a-f]{40}", step["uses"]), "Pin official actions by SHA")
    handoff = release["steps"][-2]["with"]
    require(handoff["artifact-ids"] == "${{ needs.build.outputs.artifact_id }}" and handoff["digest-mismatch"] == "error",
            "Use the verified artifact from this run")
    require(release["steps"][-1]["env"] == {
        "GH_TOKEN": "${{ github.token }}", "EXPECTED_DIGEST": "${{ needs.build.outputs.digest }}",
    }, "Release must recheck the installer against the build digest")


def check_ci(files):
    check_github_release(files)
    ci = yaml.load(files[".github/workflows/test.yml"], Loader=yaml.BaseLoader)
    publish = yaml.load(files[".github/workflows/publish.yml"], Loader=yaml.BaseLoader)
    require("pull_request" in ci["on"] and "push" in ci["on"], "Missing CI triggers")
    require(set(publish["on"]) == {"workflow_dispatch"}, "Release must be manual")
    require(publish["permissions"] == {"contents": "read"}, "Unexpected release permissions")
    jobs = publish["jobs"]
    require(jobs["publish"]["needs"] == "verify", "Missing verification job")
    require(jobs["publish"]["environment"] == "comfy-registry", "Missing protected environment")
    require("check_publish.py" in str(jobs["verify"]), "Missing release guard")
    require("secrets." not in str(jobs["verify"]) + str(ci), "Unexpected secret access")
    require("secrets.COMFYUI_REGISTRY_ACCESS_TOKEN" in str(jobs["publish"]), "Missing publisher secret")
    for job in jobs.values():
        checkout = job["steps"][0]
        require(checkout["with"]["ref"] == "${{ github.sha }}", "Checkout must use the approved SHA")
    steps = jobs["publish"]["steps"]
    publisher = steps[-2]["with"]
    require(publisher["repository"] == "Comfy-Org/publish-node-action"
            and publisher["ref"] == "${{ vars.COMFY_PUBLISH_ACTION_SHA }}"
            and steps[-1]["uses"] == "./" + publisher["path"], "Use the reviewed official publisher")
    require(steps[-1]["with"]["skip_checkout"] == "true",
            "Publisher must preserve the checked-out revision")


def requirements(data):
    return [s.strip() for s in data.decode().splitlines() if s.strip() and not s.startswith("#")]


def validate(files):
    meta = tomllib.loads(files["pyproject.toml"].decode())
    project, comfy = meta["project"], meta["tool"]["comfy"]
    version = project["version"]
    require(project["name"] == "mflux-runner" and re.fullmatch(r"\d+\.\d+\.\d+", version),
            "Invalid release metadata")
    require(project["dependencies"] == requirements(files["requirements.txt"]), "Host dependencies differ")
    require(project["optional-dependencies"]["inference"] == requirements(files["requirements-macos.txt"]),
            "Inference dependencies differ")
    require(comfy["PublisherId"] == "vantang" and comfy["requires-comfyui"] == ">=0.49.2",
            "Publisher or minimum version changed")
    require(project["license"]["file"] == "LICENSE" and files["LICENSE"].startswith(b"MIT License"),
            "Check the license")
    for kind in ("Icon", "Banner"):
        key = f"assets/{kind.lower()}.png"
        require(comfy[kind] == f"https://raw.githubusercontent.com/vantang/{REPO}/main/{key}",
                f"Unexpected {kind} source")
        with Image.open(io.BytesIO(files[key])) as img:
            w, h = img.size
            require(w == h <= 400 if kind == "Icon" else w * 9 == h * 21, f"Invalid {kind} size")
    spec = pathspec.GitIgnoreSpec.from_lines(files[".comfyignore"].decode().splitlines())
    package = {k: v for k, v in files.items() if not spec.match_file(k)}
    require(not REQUIRED - package.keys(), f"Missing runtime files {sorted(REQUIRED - package.keys())}")
    extras = set()
    for folder, count in (("example_workflows/", 9), ("extras/apps/", 8), ("extras/api/", 9),
                          ("extras/advanced/", 17)):
        names = [n for n in package if n.startswith(folder) and n.endswith(".json")]
        require(len(names) == count, f"Unexpected number of files in {folder}")
        extras.update(names)
    require(package.keys() == REQUIRED | extras, f"Review extra files {sorted(package.keys() - REQUIRED - extras)}")
    types = set()
    canvases = [json.loads(package[k]) for k in extras if not k.startswith("extras/api/")]
    canvases.extend(json.loads(t["data"])
                    for t in json.loads(package["extras/Runner-templates.json"])["templates"])
    for graph in canvases:
        for node in graph["nodes"]:
            if not node["type"].startswith("Runner"):
                continue
            props = node["properties"]
            require(props.get("cnr_id") == project["name"] and props.get("ver") == version,
                    "A workflow contains stale Registry metadata")
            types.add(node["type"])
    registered = check_nodes(package)
    require(types == registered, "The examples should cover every V3 node ID")
    check_docs(files)
    check_docs(package)
    check_ci(files)
    return version, package


def archive(files, prefix, stamp):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as z:
        for key, data in sorted(files.items()):
            item = zipfile.ZipInfo(prefix + key, stamp)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(output) as z:
        require(z.testzip() is None, "ZIP CRC failed")
        require(z.namelist() == [prefix + k for k in sorted(files)], "ZIP contents changed")
        for k, v in files.items():
            require(z.read(prefix + k) == v, f"ZIP mismatch for {k}")
    return output.getvalue()


def artifact_stem(version, rc=None):
    if rc is None:
        return f"{REPO}-v{version}"
    require(rc > 0, "RC number must be positive")
    return f"{REPO}-v{version}-rc.{rc}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write local release ZIPs from a clean commit")
    parser.add_argument("--rc", type=int, help="Add an optional release candidate suffix")
    args = parser.parse_args()
    files = tracked_files()
    version, package = validate(files)
    stem = artifact_stem(version, args.rc)
    stamp = time.gmtime(int(git("show", "-s", "--format=%ct", "HEAD")))[:6]
    print(f"{version} · {len(files)} source files · {len(package)} package files · {len(json.loads(package['node_list.json']))} V3 node IDs")
    if args.output:
        require(not git("diff", "HEAD", "--name-only"), "Commit the accepted source before packaging")
        args.output.mkdir(parents=True, exist_ok=True)
    lines = []
    for suffix, mapping, prefix in (
        ("", package, REPO + "/"), ("-registry-preview", package, ""), ("-source", files, REPO + "/")
    ):
        data = archive(mapping, prefix, stamp)
        name = f"{stem}{suffix}.zip"
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
        if args.output:
            (args.output / name).write_bytes(data)
        print(f"{name} · {len(data)} bytes · verified")
    if args.output:
        (args.output / "SHA256SUMS").write_text("".join(lines), encoding="ascii")
        (args.output / "COMMIT").write_text(git("rev-parse", "HEAD") + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
