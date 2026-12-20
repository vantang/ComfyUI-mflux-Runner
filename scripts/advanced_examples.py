"""Build model-specific ComfyUI canvases from the real, offline object_info schema."""

import argparse
import json
import tomllib
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "extras" / "advanced"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
SIZES = {
    "RunnerLocalModel": 90, "RunnerDynamicLoRA": 120, "RunnerReference": 110,
    "RunnerControlImage": 145, "RunnerDepthPro": 96, "RunnerSeedVR2": 236,
    "LoadImage": 325, "PreviewImage": 360, "JoinImageWithAlpha": 90,
}


class Canvas:
    """Create normal linked nodes. All input order, socket types and defaults come from ComfyUI."""

    def __init__(self, schema, name):
        self.schema = schema
        self.name = name
        self.nodes = []
        self.links = []

    def add(self, kind, column, y, title, /, **settings):
        info = self.schema[kind]
        idx = len(self.nodes) + 1
        props = {"Node name for S&R": kind}
        if kind.startswith("Runner"):
            props["cnr_id"] = "mflux-runner"
            props["ver"] = VERSION
        inputs, widgets = [], {}
        for group in ("required", "optional"):
            for name in info["input_order"].get(group, ()):
                socket, *fields = info["input"][group][name]
                opts = fields[0] if fields else {}
                if isinstance(socket, list):
                    socket = "COMBO"
                value = settings.pop(name, opts.get("default"))
                slot = dict(name=name, type=socket, link=None)
                if isinstance(value, tuple):
                    origin, out = value
                    port = self.nodes[origin - 1]["outputs"][out]
                    if port["type"] != socket:
                        raise ValueError(f"{kind}.{name} expects {socket}, got {port['type']}")
                    link = len(self.links) + 1
                    self.links.append([link, origin, out, idx, len(inputs), socket])
                    port["links"].append(link)
                    slot["link"] = link
                elif socket in ("INT", "FLOAT", "STRING", "COMBO"):
                    if value is None:
                        raise ValueError(f"Missing widget {kind}.{name}")
                    slot["widget"] = dict(name=name)
                    widgets[name] = value
                    if name == "seed":
                        widgets["control_after_generate"] = "fixed"
                    if opts.get("image_upload"):
                        widgets["upload"] = "image"
                elif group == "required":
                    raise ValueError(f"Connect {kind}.{name}")
                inputs.append(slot)
        if settings:
            raise ValueError(f"Unknown inputs for {kind}: {list(settings)}")
        outputs = [dict(name=label, type=t, links=[], slot_index=i)
                   for i, (label, t) in enumerate(zip(info["output_name"], info["output"], strict=True))]
        self.nodes.append(dict(id=idx, type=kind, pos=[40 + column * 535, y],
                               size=[460, SIZES.get(kind, 550)], flags={}, order=idx - 1, mode=0,
                               inputs=inputs, outputs=outputs, properties=props, title=title,
                               widgets_values=list(widgets.values()), widgets_values_named=widgets))
        return idx, 0

    def model(self, key, y=55, col=0):
        folder = key if key == "depth-pro" else key + "-mflux-q4"
        return self.add("RunnerLocalModel", col, y, "Local model · " + key, model=folder)

    def image(self, title="Source image", file="scene", y=225):
        return self.add("LoadImage", 0, y, title, image=f"Runner/{file}.png")

    def preview(self, node, col, second=None):
        self.add("PreviewImage", col, 55, "Result", images=node)
        if second:
            self.add("PreviewImage", col, 485, second, images=(node[0], 1))

    def document(self):
        cols = max(n["pos"][0] for n in self.nodes)
        scale = min(0.8, 1270 / (cols + 540))
        return dict(id=str(uuid.uuid5(uuid.NAMESPACE_URL, "mflux-runner/advanced/" + self.name)),
                    revision=0, last_node_id=len(self.nodes), last_link_id=len(self.links),
                    nodes=self.nodes, links=self.links, groups=[], config={}, version=0.4,
                    extra=dict(ds=dict(scale=round(scale, 2), offset=[35, 45])))


def examples(schema):
    c = Canvas(schema, "01 Anima - Guidance")
    pipeline = c.add("RunnerDynamicLoRA", 0, 220, "Optional Anima LoRA", pipeline=c.model("anima-base"),
                     lora="[none]", scale=0.5)
    task = c.add("RunnerGenerateAdvanced", 1, 55, "Anima Base · Text to image", pipeline=pipeline,
                 prompt="A seaside observatory with a copper dome at dusk.", guidance=4.0, negative_prompt="fog")
    c.preview(task, 2)
    yield c

    c = Canvas(schema, "02 Qwen 2.1 - Mask and Reference")
    pipeline = c.model("qwen-image-2.1")
    source = c.image("Source · mask marks the area to edit")
    second = c.image("Reference · the new window", "reference", 625)
    refs = c.add("RunnerReference", 1, 615, "Reference 2 · preserve order", image=second)
    task = c.add("RunnerEditAdvanced", 2, 55, "Qwen 2.1 · Repaint the mask", pipeline=pipeline,
                 image=source, mask=(source[0], 1), references=refs, reference_resolution=768,
                 prompt="Replace the masked window with the round window from the second image.")
    c.preview(task, 3)
    yield c

    c = Canvas(schema, "03 FIBO - Remove Background")
    task = c.add("RunnerEditAdvanced", 1, 55, "FIBO · Remove background", pipeline=c.model("fibo-edit-rmbg"),
                 image=c.image("Foreground subject"), prompt="")
    alpha = c.add("JoinImageWithAlpha", 2, 55, "Restore the transparent background",
                  image=task, alpha=(task[0], 1))
    c.preview(alpha, 3)
    yield c

    c = Canvas(schema, "04 FLUX.1 - Fill")
    pipeline = c.model("dev-fill")
    source = c.image("Source · paint a mask in the mask editor")
    task = c.add("RunnerFill", 1, 55, "FLUX.1 Fill · White selects repainting", pipeline=pipeline,
                 image=source, mask=(source[0], 1), prompt="A small wooden boat moored at the quay.")
    c.preview(task, 2)
    yield c

    c = Canvas(schema, "05 FLUX.1 - Redux")
    pipeline = c.model("dev-redux")
    first = c.add("RunnerReference", 1, 245, "Reference 1 · Strong", image=c.image(), redux_strength=0.8)
    refs = c.add("RunnerReference", 1, 625, "Reference 2 · Subtle",
                 image=c.image("Second reference", "reference", 625), redux_strength=0.35, previous=first)
    task = c.add("RunnerRedux", 2, 55, "FLUX.1 Redux · Blend two references",
                 pipeline=pipeline, references=refs, prompt="A coastal village at sunset.")
    c.preview(task, 3)
    yield c

    for name, key, adapter, text in (
        ("06 FLUX.1 - In Context", "dev", "ic-style", "A lighthouse and a small fishing boat in the same style."),
        ("07 FLUX.1 - IC Edit", "dev-fill", "ic-edit", "Change the color of the roof to teal."),
    ):
        c = Canvas(schema, name)
        pipeline = c.add("RunnerDynamicLoRA", 1, 55, "Choose the matching local IC LoRA", pipeline=c.model(key),
                         lora=adapter + ".safetensors", scale=1.0)
        task = c.add("RunnerInContext", 2, 55, "Two panels · size per panel", pipeline=pipeline,
                     reference=c.image(), width=512, height=512, prompt=text)
        c.preview(task, 3, "Full canvas")
        yield c

    c = Canvas(schema, "08 CatVTON - Try On")
    pipeline = c.model("dev-fill-catvton")
    person = c.image("Person · mask only the clothing", "person")
    task = c.add("RunnerTryOn", 1, 55, "CatVTON · Match the garment", pipeline=pipeline,
                 person=person, person_mask=(person[0], 1), garment=c.image("Garment", "garment", 625),
                 width=512, height=768, prompt="")
    c.preview(task, 2, "Full canvas")
    yield c

    c = Canvas(schema, "09 SeedVR2 - Upscale")
    task = c.add("RunnerSeedVR2", 1, 55, "SeedVR2 · Double the size", pipeline=c.model("seedvr2-3b"),
                 image=c.image(), mode="2x")
    c.preview(task, 2)
    yield c

    c = Canvas(schema, "10 FLUX.1 - Canny")
    task = c.add("RunnerControl", 1, 55, "Schnell · Extract edges from RGB",
                 pipeline=c.model("schnell-controlnet-canny"), control_image=c.image(),
                 prompt="An old harbor with red roofs.", strength=0.65)
    c.preview(task, 2)
    yield c

    c = Canvas(schema, "11 Qwen 2.1 - Control and Inpaint")
    pipeline = c.model("qwen-image-2.1-turbo-controlnet-union")
    source = c.image("Source · mask marks the area to edit")
    task = c.add("RunnerControl", 1, 55, "Qwen Union · Hint plus mask", pipeline=pipeline,
                 control_image=c.image("Control hint · edges, depth or pose", "hint", 625),
                 source=source, mask=(source[0], 1), strength=0.75, prompt="A green garden gate.")
    c.preview(task, 2)
    yield c

    c = Canvas(schema, "12 Depth Pro - Krea 2")
    depth = c.add("RunnerDepthPro", 1, 240, "Estimate depth once", pipeline=c.model("depth-pro"), image=c.image())
    task = c.add("RunnerDepthControl", 2, 55, "Krea 2 · Use the supplied map", pipeline=c.model("krea-2", col=1),
                 image=depth, mode="depth map", prompt="A riverside street on a rainy day.")
    c.preview(task, 3)
    c.add("PreviewImage", 1, 425, "Depth map · near is white", images=depth)
    yield c

    c = Canvas(schema, "13 FLUX.1 - Guided Upscale")
    task = c.add("RunnerControlUpscale", 1, 55, "Dev · Choose output size",
                 pipeline=c.model("dev-controlnet-upscaler"), image=c.image(), width=1536, height=1024,
                 prompt="A row of fishing boats in the harbor.")
    c.preview(task, 2)
    yield c

    c = Canvas(schema, "14 Z-Image - Union")
    pipeline = c.model("z-image-turbo-controlnet-union-2.1")
    first = c.add("RunnerControlImage", 1, 245, "Control 1 · Edges", image=c.image(), kind="canny", weight=0.6)
    stack = c.add("RunnerControlImage", 1, 625, "Control 2 · Lines", previous=first,
                  image=c.image("Architecture reference", "reference", 625), kind="mlsd", weight=0.35)
    task = c.add("RunnerUnion", 2, 55, "Z-Image Turbo Union · Global strength",
                 pipeline=pipeline, controls=stack, prompt="A brick observatory with a high stone arch.")
    c.preview(task, 3)
    yield c

    c = Canvas(schema, "15 FLUX.1 - Concept Attention")
    task = c.add("RunnerConcept", 1, 55, "Analyze the supplied image", pipeline=c.model("dev"),
                 image=c.image(), mode="analyze", prompt="A house by the sea with a round window.",
                 concept="window", layers="15,16,17,18")
    c.preview(task, 2, "Concept heatmap")
    yield c

    for name, kind, label, prompt in (
        ("16 Z-Image - Pose Map", "pose_map", "Pose",
         "Full-length studio photograph of an adult contemporary dancer wearing a flowing red jumpsuit. "
         "Simple pale background, soft side light, the whole body and both feet in frame."),
        ("17 Z-Image - Depth Map", "depth_map", "Depth",
         "Minimalist still life of a sculptural arch, a polished brass sphere and a terracotta cylinder "
         "on a pale stone floor. Soft afternoon shadows, warm plaster walls, architectural photography."),
    ):
        c = Canvas(schema, name)
        pipeline = c.model("z-image-turbo-controlnet-union-2.1")
        control = c.add("RunnerControlImage", 1, 55, label + " map · Skip detection",
                        image=c.image("Prepared " + label.lower() + " map", kind), kind=kind, weight=1.0)
        task = c.add("RunnerUnion", 1, 285, "Z-Image Turbo Union · " + label, pipeline=pipeline,
                     controls=control, prompt=prompt, strength=0.9, width=640, height=640, seed=2806154)
        c.preview(task, 2)
        c.nodes[-1]["size"] = [580, 630]
        yield c


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    docs = {OUT / (c.name + ".json"): c.document() for c in examples(json.loads(args.schema.read_text()))}
    if args.check:
        if set(OUT.glob("*.json")) != set(docs):
            parser.error("The advanced example list has changed.")
        for path, doc in docs.items():
            if json.loads(path.read_text()) != doc:
                parser.error("Regenerate " + path.name)
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        for path, doc in docs.items():
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    print(len(docs), "advanced workflows", "verified" if args.check else "written")


if __name__ == "__main__":
    main()
