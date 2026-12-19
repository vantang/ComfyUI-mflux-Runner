# Changelog

## 0.1.0 · 2026-12-19

The first release targets native Apple Silicon Macs and local FLUX.2 Klein 4B Q8 exports.

- Four ComfyUI V3 nodes select a local model, apply a single dynamic LoRA, generate from text or one image, and edit with one or two references.
- Each job owns an isolated mflux worker. Interrupts, progress, error handling and temporary files follow the worker lifetime.
- Automatic discovery honors registered model paths, the active model directory and the legacy shared directory. The diagnostic command checks dependency versions without loading model weights.
- Eight canvas workflows, seven app files, eight API graphs and nine personal templates include fixed-seed LoRA comparisons. The four existing node IDs and the pipeline type are preserved.
- English and Chinese documentation include measured memory curves and the timing boundaries of earlier text-to-image runs.

The accepted RC.1 runtime completed three consecutive 1024 × 1024 text-to-image jobs without LoRA and a separate single-image edit. The three jobs averaged 25.58 seconds with a combined peak of 7.85 GiB on a 32 GiB M5 Air. The edit took 58.57 seconds. Earlier runs cover dynamic LoRA. Image-to-image, two-reference Edit and compositing have offline and simulated validation only. See the [test record](VALIDATION.md).
