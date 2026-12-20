"""Offline converter for the original single-loader Klein Q8 canvases, apps and templates.

Reads JSON only. Writes a new file exclusively. Never loads either legacy package or edits
the ComfyUI profile. Port numbers come from the new canvas, links are mapped by name.
"""

import argparse
import json
import math
from copy import deepcopy
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / "example_workflows"
LOADER = ("model_name", "quantize", "custom_model_path", "loras")
COMMON = ("height", "width", "num_inference_steps", "seed", "control_after_generate",
          "guidance", "filename_prefix")
GENERATE = ("prompt", *COMMON, "image_strength")
EDIT = ("prompt", "image_paths", *COMMON, "use_kv_cache")
RUNNER = ("prompt", "width", "height", "steps", "seed", "control_after_generate")
LINK = ("id", "origin_id", "origin_slot", "target_id", "target_slot", "type")
OLD = {"Flux2KleinModelLoader", "Flux2KleinEditModelLoader", "Flux2KleinGenerate", "Flux2KleinEdit"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def values(node, fields):
    positional = node["widgets_values"]
    if len(positional) != len(fields):
        raise ValueError(f"Unknown {node['type']} widget order")
    data = dict(zip(fields, positional))
    if node.get("widgets_values_named", data) != data:
        raise ValueError(f"Ambiguous {node['type']} widgets")
    return data


def widgets(node, data):
    node["widgets_values_named"] = data
    node["widgets_values"] = list(data.values())


def prototype(kind, node_id, pos, title):
    number = {"RunnerEdit": "03", "LoadImage": "03", "RunnerDynamicLoRA": "06"}.get(kind, "01")
    source = read(next(EXAMPLES.glob(f"{number} *.json")))
    node = next(n for n in source["nodes"] if n["type"] == kind)
    node.update(id=node_id, pos=pos, title=title)
    for item in node["inputs"]:
        item["link"] = None
    for item in node["outputs"]:
        item["links"] = []
    return node


def file_key(raw, root):
    """Resolve a legacy file to a ComfyUI-relative key within an approved root."""
    if not raw or root is None:
        raise ValueError("A local file and the corresponding root are required")
    base = root.resolve(strict=True)
    file = (base / Path(raw).expanduser()).resolve(strict=True)
    if not file.is_relative_to(base) or not file.is_file():
        raise ValueError("File outside the selected root")
    return file.relative_to(base).as_posix()


def adapters(raw, root):
    text = raw.strip()
    if text in ("", "[none]"):
        return []
    items = json.loads(text) if text.startswith("[") else text.splitlines()
    result = []
    for item in items:
        if isinstance(item, dict):
            name, scale = item.get("name") or item.get("path"), item.get("strength", 1)
        else:
            name, sep, scale = item.strip().rpartition(":")
            if not sep:
                name, scale = item.strip(), 1
        if name in ("", "[none]"):
            continue
        key = file_key(name.strip(), root)
        scale = float(scale)
        if not key.endswith(".safetensors") or not math.isfinite(scale) or not -2 <= scale <= 2:
            raise ValueError("Invalid LoRA or strength")
        result.append((key, scale))
    return result


def edges(graph):
    for link in graph["links"]:
        yield [link[k] for k in LINK] if isinstance(link, dict) else list(link)


def reconnect(graph, links):
    def accepts(slot, dtype):
        options = {t.strip() for t in slot["type"].split(",")}
        return "*" in options or dtype in options

    nodes = {n["id"]: n for n in graph["nodes"]}
    if len(nodes) != len(graph["nodes"]):
        raise ValueError("Duplicate node ID")
    for node in nodes.values():
        for slot in node.get("inputs", []):
            slot["link"] = None
        for slot in node.get("outputs", []):
            slot["links"] = []
    seen = set()
    for key, src, a, dst, b, dtype in links:
        out, inp = nodes[src]["outputs"][a], nodes[dst]["inputs"][b]
        if (key in seen or inp["link"] is not None or
                not accepts(out, dtype) or not accepts(inp, dtype)):
            raise ValueError(f"Invalid link {key}")
        seen.add(key)
        out["links"].append(key)
        inp["link"] = key
    if "clipboardId" in graph:
        graph["links"] = [dict(zip(LINK, link)) for link in links]
    else:
        graph["links"] = links
        graph["last_link_id"] = max([graph.get("last_link_id", 0), *seen])
        graph["last_node_id"] = max([graph.get("last_node_id", 0), *nodes])


def port(node, name):
    for i, slot in enumerate(node["inputs"]):
        if slot["name"] == name:
            return i
    raise ValueError(f"Unsupported connected field {name}")


def controls(graph, replacements, outputs):
    linear = graph.get("extra", {}).get("linearData")
    if not linear:
        return
    mapped = []
    for row in linear["inputs"]:
        uid, key, field = row[0].split(":")
        if uid != graph["id"] or row[1] != field:
            raise ValueError("Unknown app binding")
        fields = replacements.get((int(key), field))
        if fields is None:
            mapped.append(row)
        else:
            for node_id, name, description in fields:
                mapped.append([f"{uid}:{node_id}:{name}", name, {"description": description}])
    linear["inputs"] = mapped
    linear["outputs"] = [outputs.get(str(i), i) for i in linear["outputs"]]


def attach(graph, model, target, selected, title="动态 LoRA"):
    """Insert optional picker(s) in one branch without mutating a sibling's model."""
    links = list(edges(graph))
    edge, = [x for x in links if x[1] == model["id"] and x[3] == target["id"]
             and x[4] == port(target, "pipeline")]
    fields = []
    src = model["id"]
    existing = {n["id"] for n in graph["nodes"]}
    x, y = model["pos"]
    for index, (name, strength) in enumerate(selected or [("[none]", 1.0)]):
        new_id = next(i for i in range(3, max(existing) + 3) if i not in existing)
        existing.add(new_id)
        adapter = prototype("RunnerDynamicLoRA", new_id, [x, y + 154 + 165 * index], title)
        widgets(adapter, dict(lora=name, scale=strength))
        graph["nodes"].append(adapter)
        links.append([max(x[0] for x in links) + 1, src, 0, new_id, 0, edge[5]])
        fields.extend([(new_id, "lora", "选 [none] 可关闭此 LoRA"), (new_id, "scale", "动态 LoRA 强度")])
        src = new_id
    edge[1] = src
    reconnect(graph, links)
    return fields


def add_picker(graph, *, english=False):
    """Make LoRA optional on the single-branch text-to-image example and its app."""
    local, = [n for n in graph["nodes"] if n["type"] == "RunnerKleinQ8"]
    run, = [n for n in graph["nodes"] if n["type"] == "RunnerGenerate"]
    if run["inputs"][port(run, "image")]["link"] is not None:
        raise ValueError("Expected text-to-image")
    fields = attach(graph, local, run, [], "Optional dynamic LoRA" if english else "动态 LoRA · 可选")
    linear = graph.get("extra", {}).get("linearData")
    if linear:
        linear["inputs"] = [row for row in linear["inputs"] if row[1] != "image_strength"]
        for i, name, help_text in fields:
            if english:
                help_text = "Select [none] to skip the LoRA" if name == "lora" else "LoRA strength"
            linear["inputs"].append([f"{graph['id']}:{i}:{name}", name, {"description": help_text}])


def migrate(graph, mlx, inputs, loras=None):
    """Accept a known 4B Q8 topology. Fail closed on ambiguous or unsupported options."""
    g = deepcopy(graph)
    nodes = g["nodes"]
    legacy = [n for n in nodes if n["type"] in OLD]
    if g.get("definitions", {}).get("subgraphs") or g.get("subgraphs") or g.get("reroutes"):
        raise ValueError("Review subgraphs and reroutes manually")
    if not legacy:
        return g
    loader, = [n for n in legacy if n["type"].endswith("Loader")]
    source, = [n for n in legacy if not n["type"].endswith("Loader")]
    edit = source["type"] == "Flux2KleinEdit"
    mid, sid = loader["id"], source["id"]
    if edit != (loader["type"] == "Flux2KleinEditModelLoader") or any(n.get("mode", 0) for n in legacy):
        raise ValueError("Mismatched, muted or bypassed Klein nodes")
    model = values(loader, LOADER)
    job = values(source, EDIT if edit else GENERATE)
    folder = Path(model["custom_model_path"]).expanduser()
    if (model["model_name"] != "flux2-klein-4b" or str(model["quantize"]) != "8"
            or not folder.is_dir() or folder.resolve() != (mlx / folder.name).resolve()
            or not (folder / "transformer/model.safetensors.index.json").is_file()):
        raise ValueError("Expected an existing local Klein 4B Q8 under the selected mlx root")
    meta = read(folder / "transformer/model.safetensors.index.json").get("metadata", {})
    if str(meta.get("quantization_level")) != "8":
        raise ValueError("Expected local Q8 weights")
    if job["guidance"] != 1.0 or job.get("use_kv_cache", False):
        raise ValueError("Only guidance 1 and default attention are supported")
    if not 1 <= job["num_inference_steps"] <= 50 or not 0 <= job["seed"] < 2**32:
        raise ValueError("Unsupported step count or seed")
    selected = adapters(model["loras"], loras)
    x, y = loader["pos"]
    local = prototype("RunnerKleinQ8", mid, [x, y], "Klein 4B · 本地 Q8")
    widgets(local, dict(model=folder.name))
    kind = "RunnerEdit" if edit else "RunnerGenerate"
    run = prototype(kind, sid, source["pos"], source.get("title", kind))
    run["size"][0] = min(source["size"][0], run["size"][0])
    job["steps"] = job["num_inference_steps"]
    data = {key: job[key] for key in RUNNER}
    if not edit:
        data["image_strength"] = job["image_strength"]
    widgets(run, data)
    nodes[nodes.index(loader)] = local
    nodes[nodes.index(source)] = run
    links = list(edges(g))
    for edge in links:
        if edge[3] == mid or (edge[1] == mid and edge[3] != sid):
            raise ValueError("Unsupported loader connection")
        if edge[3] != sid:
            continue
        field = source["inputs"][edge[4]]["name"]
        if field == "pipeline":
            if edge[1] != mid:
                raise ValueError("Unexpected pipeline")
            edge[5] = local["outputs"][0]["type"]
        edge[4] = port(run, "steps" if field == "num_inference_steps" else field)
    # The old generation nodes saved an image even when the final graph also saved a composite.
    new_id = max(n["id"] for n in nodes) + 1
    link_id = max(link[0] for link in links) + 1
    sx, sy = run["pos"]
    save = prototype("SaveImage", new_id, [sx, sy + 470], "保存生成结果")
    save["size"] = [run["size"][0], 350]
    widgets(save, dict(filename_prefix=job["filename_prefix"]))
    nodes.append(save)
    links.append([link_id, sid, 0, new_id, 0, "IMAGE"])
    mapped = {(sid, "num_inference_steps"): [(sid, "steps", "采样步数")],
              (sid, "filename_prefix"): [(new_id, "filename_prefix", "保存前缀")]}
    if edit:
        paths = [s.strip() for s in job["image_paths"].splitlines() if s.strip()]
        if not 1 <= len(paths) <= 2:
            raise ValueError("Expected one or two local source images")
        refs = []
        for i, path in enumerate(paths, 1):
            title = "图一 · 场景" if i == 1 else "图二 · 参考"
            node = prototype("LoadImage", new_id + i, [sx + run["size"][0] + 90, sy + 440 * (i-1)], title)
            widgets(node, dict(image=file_key(path, inputs), upload="image"))
            nodes.append(node)
            slot = port(run, "image" if i == 1 else "reference")
            links.append([link_id + i, node["id"], 0, sid, slot, "IMAGE"])
            refs.append((node["id"], "image", title))
        mapped[sid, "image_paths"] = refs
    reconnect(g, links)
    mapped[mid, "loras"] = attach(g, local, run, selected)
    controls(g, mapped, {str(sid): str(new_id)})
    return g


def convert(doc, **roots):
    if isinstance(doc, dict) and "nodes" in doc:
        return migrate(doc, **roots)
    result = deepcopy(doc)
    for template in result if isinstance(result, list) else result["templates"]:
        graph = json.loads(template["data"])
        if any(n["type"] in OLD for n in graph["nodes"]):
            template["data"] = json.dumps(migrate(graph, **roots), ensure_ascii=False)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--mlx", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--loras", type=Path)
    args = parser.parse_args()
    converted = convert(read(args.source), mlx=args.mlx, inputs=args.inputs, loras=args.loras)
    with args.destination.open("x", encoding="utf-8") as file:
        json.dump(converted, file, ensure_ascii=False, indent=2)
        file.write("\n")
