"""Regenerate the model tables from trusted local declarations. No ComfyUI import."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from engine import REGISTRY
from engine.exports import IndexedExport

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/MODELS.md"
NODES = {
    "generate": "RunnerGenerateAdvanced",
    "edit": "RunnerEditAdvanced",
    "fill": "RunnerFill",
    "redux": "RunnerRedux",
    "context": "RunnerInContext",
    "try_on": "RunnerTryOn",
    "upscale": "RunnerSeedVR2",
    "control_upscale": "RunnerControlUpscale",
    "control": "RunnerControl",
    "depth": "RunnerDepthControl",
    "depth_map": "RunnerDepthPro",
    "union": "RunnerUnion",
    "concept": "RunnerConcept",
    "concept_image": "RunnerConcept",
}


def table(headers, rows):
    return ["| " + " | ".join(row) + " |" for row in (headers, ["---"] * len(headers), *rows)] + [""]


def yes(flag):
    return "✓" if flag else "—"


def defaults(model, cmd):
    if cmd.task in ("depth_map", "upscale"):
        return "—"
    return str(model.steps) if model.steps else "manual"


def negative(cmd):
    if not getattr(cmd, "negative", False):
        return "—"
    return "> 1" if cmd.negative_above_one else "≠ 1"


def guidance(cmd):
    if not getattr(cmd, "allow_guidance", False):
        return "—"
    if not cmd.auto_steps and cmd.guidance is None:
        return "manual"
    if cmd.fixed_guidance:
        return f"{cmd.guidance:g} fixed"
    return "auto" if cmd.guidance is None else f"{cmd.guidance:g}"


def layout_rows():
    layouts = defaultdict(list)
    for model in REGISTRY.models:
        spec = model.layout
        if not isinstance(spec, IndexedExport):
            continue
        directories = set(spec.components)
        if spec.transformer(Path("root")) == Path("root"):
            directories.remove("transformer")
            directories.add("./")
        files = [*spec.required_files, *(" or ".join(group) for group in spec.alternatives)]
        for cmd in model.commands:
            files.extend(f"{cmd.task} → {s}" for s in getattr(cmd, "required_files", ())
                         if s not in spec.required_files)
        layouts[tuple(sorted(directories)), tuple(files)].append(model.key)
    for (dirs, files), models in layouts.items():
        yield (", ".join(f"`{m}`" for m in models), ", ".join(f"`{d}`" for d in dirs),
               "<br>".join(f"`{file}`" for file in files) or "—")


def measured_routes(jobs):
    """Only mark exact model, task and precision combinations backed by a real run."""
    routes = {(model.key, cmd.task) for model, cmd in jobs}
    measured = defaultdict(set)
    with (ROOT / "docs/benchmarks/m5-20261219.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["model"], row["task"]
            if key not in routes or row["bits"] not in {"3", "4", "5", "6", "8"}:
                raise ValueError(f"Unknown model, task or precision in M5 case {row['case']}")
            measured[key].add("Q" + row["bits"])
    return {key: ", ".join(sorted(values)) for key, values in measured.items()}


def render():
    names = json.loads((ROOT / "node_list.json").read_text())
    jobs = [(model, cmd) for model in REGISTRY.models for cmd in model.commands]
    measured = measured_routes(jobs)
    configs = {getattr(c, "overlay", None) or m.key for m, c in jobs if c.task != "depth_map"}
    entries = {c.name for _, c in jobs if c.task != "depth_map"}
    report = [
        "# Model matrix · 模型与任务",
        "",
        "[中文使用指南](WORKFLOWS.zh-CN.md) · [English guide](WORKFLOWS.md) · [验证记录](../VALIDATION.md)",
        "",
        f"**适配范围**　mflux 0.24.0 的 {len(configs)} 个配置、{len(entries)} 个图像命令，另含 Depth Pro。"
        f"全部 {len(jobs)} 个组合通过离线检查。M5 列标出 {len(measured)} 个组合实跑过的量化规格，"
        "空缺（—）表示仅有离线验证。实测只覆盖[记录中的输入和参数](benchmarks/m5-20261219.csv)。",
        "",
        f"**Coverage** · {len(configs)} upstream configs and {len(entries)} image commands plus "
        f"Depth Pro. All {len(jobs)} routes have offline checks. The M5 column lists the precision used "
        f"on {len(measured)} routes with real weights. A dash means offline checks only. "
        "See the [individual cases](benchmarks/m5-20261219.csv) for the settings tested.",
        "",
        "首列是本地目录可用的模型键。`steps = 0` 和 `guidance = -1` 选择下表的默认值。"
        "✓ 表示可用参数，Negative 列表示负面提示词生效所需的 guidance。LoRA 均指本地动态加载。",
        "",
        "Use the model key in the folder name. Set `steps = 0` and `guidance = -1` for the defaults shown. "
        "A check mark denotes an available option. Negative shows the guidance needed to use a negative prompt. "
        "LoRA columns refer to dynamic loading only.",
        "",
    ]
    for group, title in (("generate", "Generation · 生成"), ("edit", "Editing · 编辑")):
        report += [f"## {title}", "", "**" + names[NODES[group]] + "**", ""]
        rows = []
        generation = group == "generate"
        headers = ["Model", "Steps", "Guidance", "Image to image" if generation else "Max images"]
        if not generation:
            headers.append("Mask")
        headers += ["Negative", "LoRA", "M5"]
        for model, cmd in jobs:
            if cmd.task != group:
                continue
            row = [f"`{model.key}`", defaults(model, cmd), guidance(cmd)]
            if generation:
                row.append(yes(cmd.img2img))
            else:
                row.extend([str(cmd.max_images), "✓ + auto" if cmd.auto_mask else yes(cmd.mask_flag)])
            rows.append([*row, negative(cmd), yes(cmd.dynamic_lora), measured.get((model.key, cmd.task), "—")])
        report.extend(table(headers, rows))
    report += ["## Specialized tasks · 专业功能", "",
               "Krea 2 Depth 使用 `krea-2` 和独立控制文件。Krea 2 Depth reuses the Turbo export.", ""]
    rows = []
    for task, node_id in NODES.items():
        if task in ("generate", "edit"):
            continue
        for model, cmd in jobs:
            if cmd.task != task:
                continue
            mode = {"concept_image": " · analyze", "concept": " · generate"}.get(task, "")
            rows.append([f"`{model.key}`", names[node_id] + mode, defaults(model, cmd), guidance(cmd),
                         negative(cmd), yes(getattr(cmd, "dynamic_lora", False)), measured.get((model.key, task), "—")])
    report.extend(table(["Model", "Node", "Steps", "Guidance", "Negative", "LoRA", "M5"], rows))
    report += ["## Indexed exports · 分片目录", "",
               "每个组件目录需包含 `model.safetensors.index.json` 及引用的分片。"
               "`./` 表示根目录，Krea 2 也识别旧式 `transformer/`。保留完整导出，包括未列出的辅助文件。",
               "",
               "Each component needs its index and shards. `./` denotes the root. Krea 2 also accepts the "
               "earlier `transformer/` layout. Keep the full export including any additional files.", ""]
    report.extend(table(["Model", "Components", "Additional checks"], layout_rows()))
    return "\n".join(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        if OUT.read_text() != render():
            parser.error("Model documentation is stale. Run python -B -m scripts.model_matrix")
    else:
        OUT.write_text(render())
