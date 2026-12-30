# Changelog

## 0.2.1

**Security update for v0.1.0 and v0.2.0.** Upgrade to v0.2.1 to keep model and LoRA reads within registered directories and protect the settings selected by the loader.

- Check the real locations of model files, indexes, shards, adapters and companion weights. The worker repeats these checks before inference and accepts only the host's private input images.
- Prevent task options from overriding the selected model, family, quantization or LoRA chain. Ten advanced nodes now accept only their declared inputs.
- Keep existing node IDs, sockets and inference defaults. If you use a shared model library, register its root in ComfyUI. Links inside a catalog must stay within that root. See [file access and trust boundaries](SECURITY.md).
- Verify Klein 4B Q8 with and without a dynamic LoRA on a MacBook Air M5. Both images matched their respective reference RGB pixels exactly. See the [regression results and coverage](VALIDATION.md).

## 0.2.0

- Use 20 ComfyUI V3 nodes for local generation, image editing, control maps, upscaling and concept heatmaps. The four original node IDs and the Klein pipeline socket remain compatible with v0.1.0.
- Choose a local mflux export, use model-specific step defaults and chain compatible dynamic LoRAs. Each image still runs in its own worker.
- Start with [9 basic workflows](example_workflows), [8 apps](extras/apps) or [17 advanced workflows](docs/WORKFLOWS.md). The English examples include shorter descriptions for narrow App Mode panels.
- Check the [model matrix](docs/MODELS.md) before choosing weights. Of 72 model and task combinations across 52 configurations, 7 ran with real weights on a 32 GiB M5 and 65 have offline checks only.
- Include all 20 node IDs in the Manager manifest. Keep the macOS classifier and temporarily omit the Apple Metal classifier to avoid a false conflict in frontend 1.61.21. Inference still requires an Apple Silicon Mac and native arm64 Python.
- See [validation details](VALIDATION.md) for the Klein pixel comparison, memory measurements and test boundaries. The inference code is unchanged since v0.2.0-rc.1.

## 0.2.0-rc.2 · 2026-12-20 · local review only

- Keep the macOS classifier and temporarily omit the Apple Metal classifier to avoid a false GPU conflict in Manager. The listing now leads with the Apple Silicon and native arm64 Python requirements. Some unsupported systems may also lose the installation warning.
- Add an offline Manager check for the current listing and a probe for restoring the Metal tag. Runtime checks, inference code, nodes and workflows match RC.1. All performance measurements below keep their original version labels.

## 0.2.0-rc.1 · 2026-12-20 · local review only

The archive name includes `-rc.1`. The project and workflow metadata use `0.2.0` for local verification. At the time of this test, the public release was v0.1.0.

- Separate the V3 nodes, local export checks, model families and task arguments. Keep the same node IDs, sockets and per-image worker.
- Preserve cancellation on macOS when a worker exits just before its process group is checked. Only treat the group as gone after reaping the worker and confirming the group has disappeared.
- Add a local model selector and model-specific defaults for distilled Klein 4B / 9B, Krea 2 Turbo and Z-Image Turbo. Keep the four v0.1.0 node IDs and the original pipeline socket.
- Restore optional LoRA selection in example 01, allow chains of dynamic adapters and add example 09 with a model picker and automatic steps.
- Add an offline converter for legacy Klein Q8 canvases, linear apps and personal templates in the source repository.
- Cover 52 mflux 0.24.0 configurations, its 40 image commands and the separate Depth Pro command through 20 V3 nodes. See the [model matrix](docs/MODELS.md) for supported inputs, negative guidance and dynamic LoRA by task. Krea 2 Raw requires explicit settings and remains experimental.
- Add advanced generation, ordered editing, masks and alpha output, Fill, Redux, In-Context and IC-Edit, try-on, depth, ControlNet, two upscalers and concept heatmaps. Include [17 advanced canvases](docs/WORKFLOWS.md) with fixed seeds.
- Use prepared pose or depth maps in Z-Image Union without loading detectors. Two example workflows include their input maps.
- Expose literal V3 IDs and labels plus a [Manager node list](node_list.json). Check the packaged declarations against the extension entry point and the isolated ComfyUI registry. This does not update any published version or hosted index.
- Record [M5 measurements](docs/benchmarks/m5-20261219.csv) for 16 workflows on seven model/task combinations across Klein 4B Q8, Z-Image Turbo Union 2.1 Q4, SeedVR2 3B Q8 and FLUX.1 Schnell Q4. The other 65 combinations have offline checks only. See [workflow screenshots](docs/WORKFLOWS.md#m5-examples-with-real-weights).
- Repeat the [Klein regression](docs/benchmarks/klein-20261220.csv) in both orders. The candidate averaged 24.46 s across six images and v0.1.0 averaged 23.67 s. All twelve results matched the historical RGB pixels. Most of the candidate's increase from the first image to the third fell within the four sampling steps. See [group measurements](docs/benchmarks/klein-groups-20261220.csv) and [limitations](VALIDATION.md).
- Update the Runner version metadata in the bundled workflows, apps and templates. The candidate keeps the macOS and Apple Metal classifiers. Manager 1.61.21 can still misreport accelerator compatibility or cancel the first node-details lookup.

## 0.1.0 · 2026-12-19

The first release targets native Apple Silicon Macs and local FLUX.2 Klein 4B Q8 exports.

- Four ComfyUI V3 nodes select a local model, apply a single dynamic LoRA, generate from text or one image, and edit with one or two references.
- Each job owns an isolated mflux worker. Interrupts, progress, error handling and temporary files follow the worker lifetime.
- Automatic discovery honors registered model paths, the active model directory and the legacy shared directory. The diagnostic command checks dependency versions without loading model weights.
- Eight canvas workflows, seven app files, eight API graphs and nine personal templates include fixed-seed LoRA comparisons. The four existing node IDs and the pipeline type are preserved.
- English and Chinese documentation include measured memory curves and the timing boundaries of earlier text-to-image runs.

The accepted RC.1 runtime completed three consecutive 1024 × 1024 text-to-image jobs without LoRA and a separate single-image edit. The three jobs averaged 25.58 seconds with a combined peak of 7.85 GiB on a 32 GiB M5 Air. The edit took 58.57 seconds. Earlier runs cover dynamic LoRA. Image-to-image, two-reference Edit and compositing have offline and simulated validation only. See the [test record](VALIDATION.md).
