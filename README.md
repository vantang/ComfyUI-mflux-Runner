# mflux Runner for Apple Silicon

[简体中文](README.zh-CN.md) · [Choose a workflow](#choose-a-workflow) · [Install](#install) · [Models](docs/MODELS.md) · [M5 benchmarks](#macbook-air-m5-benchmarks) · [Security](SECURITY.md)

![mflux Runner for ComfyUI on Apple Silicon. Generate, edit, control and upscale with FLUX, Z-Image and SeedVR2.](assets/banner.png)

Run mflux locally in ComfyUI on an **Apple Silicon Mac**. Generate an image, edit it with references, guide a pose, upscale a crop or inspect a concept heatmap. Connect the standard `IMAGE` output to Preview Image, Save Image or any compatible node.

**One worker per image.** The model and LoRA nodes pass settings to a separate process. It loads the model, applies compatible LoRAs dynamically and exits after each image to release its memory. ComfyUI stays open. Reloading the model adds some startup time to each image.

| Version | What you get |
| --- | --- |
| **[v0.2.1-rc.1 · local candidate](CHANGELOG.md)** | Protects model settings and checks file locations before inference. [Security notes](SECURITY.md) · [Offline validation](VALIDATION.md). |
| **[v0.2.0](CHANGELOG.md)** | 20 V3 nodes, 52 model configurations, chained LoRAs and [17 advanced workflows](docs/WORKFLOWS.md). |
| **[v0.1.0 · archive](https://github.com/vantang/ComfyUI-mflux-Runner/releases/download/v0.1.0/ComfyUI-mflux-Runner-v0.1.0.zip)** | Four nodes for FLUX.2 Klein 4B Q8 and a single dynamic LoRA. [Release notes and checksums](https://github.com/vantang/ComfyUI-mflux-Runner/releases/tag/v0.1.0) · Registry ID `mflux-runner`. |

## Choose a workflow

We tested these four local exports on a **32 GiB MacBook Air M5**. Of the [72 combinations of models and tasks](docs/MODELS.md), **7 ran with real weights** and **65 have offline checks only**.

| Task | Tested export | Where to start |
| --- | --- | --- |
| Generate, restyle, edit or compare LoRAs | FLUX.2 Klein 4B Q8 | Start with [01 Text to Image](example_workflows/01%20Text%20to%20Image.json), try [04 Two references](example_workflows/04%20Edit%20with%20a%20Reference.json) or [08 LoRA comparison](#compare-a-lora). |
| Control pose, depth or edges | Z-Image Turbo Union 2.1 Q4 | Open [16 Pose](extras/advanced/16%20Z-Image%20-%20Pose%20Map.json) or [17 Depth](extras/advanced/17%20Z-Image%20-%20Depth%20Map.json). Copy the [two maps](extras/maps/Runner) into `input/Runner/`. [14 Union](extras/advanced/14%20Z-Image%20-%20Union.json) also accepts Canny, MLSD and HED. |
| Upscale a small image | SeedVR2 3B Q8 | In [09 Upscale](extras/advanced/09%20SeedVR2%20-%20Upscale.json), switch Q4 to Q8. Try a 320 × 320 input with `short edge` set to 512. [View the result](docs/benchmarks/m5-resize.png). |
| Generate, vary an image or inspect a concept | FLUX.1 Schnell Q4 | Choose Schnell in [09 Local Models](example_workflows/09%20Local%20Models%20-%20Auto%20Steps.json). In [15 Concept Attention](extras/advanced/15%20FLUX.1%20-%20Concept%20Attention.json), switch Dev to Schnell. Try 512 × 512. Disconnect the image for `generate` or supply a photo for `analyze`. |

| Pose control · Z-Image Union | Concept heatmap · FLUX.1 Schnell |
| --- | --- |
| [![A supplied skeleton guides a dancer in red](docs/benchmarks/m5-pose.png)](docs/WORKFLOWS.md#m5-examples-with-real-weights) | [![The cat heatmap peaks on the face in this generated image](docs/benchmarks/m5-concept.png)](docs/WORKFLOWS.md#m5-examples-with-real-weights) |

[Reproduce these results](docs/WORKFLOWS.md#m5-examples-with-real-weights) with the recorded settings. A supplied pose or depth map skips the detector. Automatic pose and depth estimation require separate weights. A heatmap shows where a concept draws attention and can miss its target.

**Offline checks only** include Krea 2 Turbo, other Klein variants, FLUX.3, Qwen Image and FIBO, as well as Fill, Redux and virtual try-on. Check [task requirements](docs/WORKFLOWS.md) before choosing weights. A model appearing in the menu does not guarantee that it fits in memory.

## Compare a LoRA

![ComfyUI workflow with a shared prompt, two generation branches and a side-by-side portrait preview](assets/workflow.png)

[Open workflow 08](example_workflows/08%20LoRA%20-%20Ars%20Niji%20Portrait.json) · [App](extras/apps/08%20LoRA%20-%20Ars%20Niji%20Portrait.app.json) · [API graph](extras/api/08.json)

Both branches use the same prompt, including the trigger word, seed `20261218`, 1024 × 1024, four steps, guidance 1.0 and `flow_match_euler_discrete`. A uses the base model. B adds [Ars Niji Style / Klein4B by ArsMachina](https://civitai.com/models/729510?modelVersionId=2734452) at 1.0. Both seed controls stay fixed when requeued.

The screenshot shows workflow 08 in the offline ComfyUI frontend with an earlier real comparison loaded into Preview Image. The workflow generates both sides from scratch. The preview and weights are separate from its JSON.

## Install

Use **macOS on Apple Silicon**, native arm64 Python 3.11 or newer, ComfyUI 0.49.2 or newer and a complete local mflux export. We tested inference on a 32 GiB M5 Air with Python 3.12.11, ComfyUI 0.49.2, frontend 1.61.21, mflux 0.24.0 and MLX 0.32.5. We also checked registration and workflows on ComfyUI 0.49.3 without running inference.

The local review archive is `ComfyUI-mflux-Runner-v0.2.1-rc.1.zip`. Check it against the accompanying `SHA256SUMS`. Public downloads have their own [release notes and checksums](https://github.com/vantang/ComfyUI-mflux-Runner/releases). Stop ComfyUI before updating and keep the previous folder outside `custom_nodes`. To roll back, stop ComfyUI and restore that folder. Leave models and personal workflows in place.

1. Put one complete copy of the extracted `ComfyUI-mflux-Runner` folder in your active `custom_nodes` directory. The plugin root should contain `__init__.py`, `worker.py`, `comfy_nodes/` and `engine/` alongside the other bundled files.
2. From the plugin folder, use the Python executable **that starts ComfyUI**. In the commands below, activate that environment first.

   ```sh
   python -I -B runtime.py
   ```

3. If this passes, skip dependency installation. The base requirements only list NumPy and Pillow. If mflux or MLX is missing, review the proposed changes in a separate environment first.

   ```sh
   python -m pip install --dry-run -r requirements-macos.txt
   ```

   mflux 0.24.0 requires Torch 2.13 to <3, Transformers 5.5 to <6, NumPy 2.0.1 to <3 and Pillow 13 or later. If the resolver would replace packages other nodes need, use a separate ComfyUI environment. Once the changes are acceptable, install the inference dependencies explicitly.

   ```sh
   python -m pip install -r requirements-macos.txt
   python -m pip check
   python -I -B runtime.py
   ```

   For a uv-managed environment without pip, use `uv pip install --python /path/to/comfy-python` with the same arguments and `uv pip check --python /path/to/comfy-python`. Installation may need internet access. Runner itself never installs packages or downloads weights.

4. Put each complete local export in its own folder under `models/mlx/`. Restart ComfyUI after the first installation. The following example shows the four exports used for the M5 tests. Install only the weights your workflow needs.

   ```text
   models/
   ├── mlx/
   │   ├── FLUX.2-klein-4B-Q8/
   │   ├── schnell-mflux-q4/
   │   ├── z-image-turbo-controlnet-union-2.1-mflux-q4/
   │   ├── seedvr2-3b-mflux-q8/
   │   └── annotators/ControlNetHED.pth
   └── loras/
       └── Niji2Klein4B.safetensors
   ```

   For **Klein 4B Q8**, use a distilled export with `tokenizer/tokenizer.json`, `transformer/`, `text_encoder/` and `vae/`. Each weight directory needs its `model.safetensors.index.json` and all referenced shards. Check for `quantization_level` 8 in the transformer index. Other models have their own layouts. The HED file is only needed for HED, and the LoRA is optional. See [companion files](docs/WORKFLOWS.md#companion-files).

Runner searches registered `mlx` and `loras` paths first, then the active `models` directory, then the legacy `~/ComfyUI-Shared/models` root. The first match for a relative name wins. Refresh the model list and reselect the file after changing paths.

## Local model selection

[09 Local Models](example_workflows/09%20Local%20Models%20-%20Auto%20Steps.json) and its [app](extras/apps/09%20Local%20Models%20-%20Auto%20Steps.app.json) show how to generate with a model from the local list. Set the adapter to `[none]` before switching. Set `steps = 0` for the model default or choose a manual step count. Here are a few examples.

| Generation model | Steps | Guidance | Sampler | Modes |
|---|---:|---:|---|---|
| [FLUX.2 Klein 4B / 9B](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/flux2/README.md) | 4 | 1.0 | `flow_match_euler_discrete` | Text, image, Edit with one or two references |
| FLUX.1 Schnell | 4 | Model default | mflux default | Text, image, concept heatmaps with the Concept Attention node |
| [Krea 2 Turbo](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/krea2/README.md) | 8 | 1.0 | `er_sde` | Text, image |
| [Z-Image Turbo](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/z_image/README.md) | 9 | Fixed at 0 by the model | `linear` | Text, image |

**Match the checkpoint to the task.** Plain Z-Image Turbo uses Generate. The Union 2.1 checkpoint requires **Z-Image Turbo · Union** with control inputs and defaults to 8 steps. For SeedVR2, connect **SeedVR2 · Upscale** and a source image. It needs no text prompt.

The generation models above use indexed mflux exports at Q3, Q4, Q5, Q6 or Q8. Keep all tokenizers, encoders, VAE files, indexes and shards together. FLUX.1 Schnell requires both text encoders. Krea 2 accepts its transformer index at the export root or in the earlier `transformer/` layout. Keep a single layout per folder.

Runner reads the stored bit depth from the index and checks the files before dispatch. Renaming a folder cannot change precision. Base, KV, Raw, ControlNet and other families have [separate requirements](docs/WORKFLOWS.md). GGUF and arbitrary single-file checkpoints are unsupported. Check the original model license and available memory before use. Runner never downloads or converts a model.

**Shared storage.** Register each trusted `mlx` or `loras` root in ComfyUI, for example via `extra_model_paths.yaml`. A registered root can be a symlink. Links beneath it must resolve inside that same root, including tokenizer files, weight shards and companions. If a model disappears from the menu or fails validation after the update, check for broken links, keep the complete export under one root, refresh and reselect it.

## First image

With Klein 4B Q8, open [01 Text to Image](example_workflows/01%20Text%20to%20Image.json), select the export and queue it. This example needs no LoRA or source image. The graph saves through ComfyUI's native Save Image node. For other models, [choose a workflow by task](#choose-a-workflow).

| Node in **mflux Runner** | Role |
|---|---|
| Klein 4B · Local Q8 | Select the model and return its configuration. |
| Local Model · mflux | Select a supported local export at its saved precision. |
| Dynamic LoRA | Choose `[none]` to pass through or select one local adapter and its strength. Chain nodes to apply multiple adapters in order. |
| Generate · Text or Image | Enter a prompt. Optionally connect one RGB image. Higher `image_strength` retains more of the input. |
| Klein · Edit | Connect the source to `image` and, optionally, a second image to `reference`. Describe the change. |

For these Klein nodes, use one RGB image per input and dimensions divisible by 16, between 64 and 2048. Manual steps range from 1 to 50. Four steps and 1024 × 1024 are the tested text-to-image settings. Larger images can require substantially more memory. Connect `IMAGE` to Preview Image, Save Image, Image Stitch or another compatible node.

## Workflows

Find the **9 basic examples** in ComfyUI's custom node templates or drag a [canvas JSON](example_workflows) onto the graph. The **17 advanced workflows** live in [extras/advanced](extras/advanced) and have their own numbering. Open them from disk. For example, basic 09 selects a generation model while advanced 09 upscales an image.

The [8 apps](extras/apps) use frontend 1.61.21 linear mode. Copy the desired `.app.json` files into a folder under the active profile's `workflows/`, then refresh Apps. The plugin leaves your profile untouched. Use [API graphs](extras/api) with the executor. The [9 personal node templates](extras/Runner-templates.json) are a separate import.

| Example | What it does | App |
|---|---|---|
| [01](example_workflows/01%20Text%20to%20Image.json) | Text to image with native saving | Yes |
| [02](example_workflows/02%20Image%20to%20Image.json) | Restyle one input and compare the images | Yes |
| [03](example_workflows/03%20Edit%20One%20Image.json) | Edit an object in a scene | Yes |
| [04](example_workflows/04%20Edit%20with%20a%20Reference.json) | Place a subject from a second reference | Yes |
| [05](example_workflows/05%20Protect%20a%20Masked%20Area.json) | Paint the area to keep and composite it back after generation | Canvas |
| [06](example_workflows/06%20LoRA%20-%20Observatory%20Navigator.json) | Compare RebelMidjourney 0.4 with the base model | Yes |
| [07](example_workflows/07%20Extend%20a%20Landscape.json) | Extend the sides of a center crop and blend the original back in | Yes |
| [08](example_workflows/08%20LoRA%20-%20Ars%20Niji%20Portrait.json) | Compare Ars Niji 1.0 with the base model | Yes |
| [09](example_workflows/09%20Local%20Models%20-%20Auto%20Steps.json) | Switch local models and use their default step counts | Yes |

For examples 02–05 and 07, replace `Klein-Q8/workshop.png` in Load Image. For 04 also replace `Klein-Q8/train.png`. In 05 use the Mask Editor. For 06 and 08 select the matching adapter. Both comparisons preview a stitched pair. Connect Save Image to the stitch output to keep it.

## MacBook Air M5 benchmarks

### Tested workflows on a 32 GiB Mac

These runs used real local weights and an isolated ComfyUI 0.49.2 executor on a MacBook Air M5. Each group began on AC power after at least 60 seconds at thermal state 0 and memory pressure 1. Time Machine and everyday apps stayed active. Each case ran once. Elapsed time includes model loading, inference, decoding and preview or save. The sampled peak sums the host and its children at the same instant. Swap-out measures the whole Mac through 60 seconds after completion.

| Model | Measured workflows | Elapsed | Process tree peak |
| --- | --- | ---: | ---: |
| Klein 4B Q8 | Lamp edit / two references | 39.92 / 64.26 s | 8.22 / 8.99 GiB |
| Klein 4B Q8 | Tram LoRA comparison / image-to-image with the same LoRA twice | 51.15 / 15.20 s | 7.90 / 8.93 GiB |
| Z-Image Turbo Union 2.1 Q4 | Supplied pose / depth map | 67.24 / 62.66 s | 10.07 / 9.97 GiB |
| Z-Image Turbo Union 2.1 Q4 | Canny, MLSD, HED, Canny + MLSD | 59.63–87.92 s | 10.13–10.48 GiB |
| SeedVR2 3B Q8 | 320 square to a 512 short edge / 2× to 640 | 6.44 / 14.49 s | 13.88 / 15.38 GiB |
| FLUX.1 Schnell Q4 | Text / image input at 512 square | 19.20 / 9.76 s | 11.56 / 11.43 GiB |
| FLUX.1 Schnell Q4 | Concept generation / source analysis | 26.99 / 18.82 s | 15.57 / 10.83 GiB |

All 17 workers across 16 workflows exited and left no job directories. **Start SeedVR2 with a 512 px short edge on this Mac.** The 640 px output coincided with 1.23 GiB of system swap-out. At 512 px the same input produced no additional swap-out. The generated `cat` heatmap highlighted the cat’s face. When analyzing the workshop photo, the brightest patch landed on the repairer’s face. Treat heatmaps as attention cues and avoid using them as segmentation masks.

[Measurements and RGB hashes](docs/benchmarks/m5-20261219.csv) · [Screenshots and reproduction steps](docs/WORKFLOWS.md) · [Validation record](VALIDATION.md)

### Klein 4B Q8 regression

Each build ran the [camera shop prompt](docs/benchmarks/camera-shop.txt) with seeds `491723`, `2806154` and `8371092` back to back. Settings were 1024 × 1024, four steps, guidance 1.0, `flow_match_euler_discrete` and no LoRA.

On 2026-12-20 we ran v0.1.0 first in round one and v0.2.0-rc.1 first in round two. The v0.2.0 inference code matches RC.1. **The six RC.1 jobs averaged 24.46 s and the six v0.1.0 jobs averaged 23.67 s. All 12 matched the historical RGB pixels for their seed.**

| Run order | Three jobs (s) | Mean (s) | Tree peak (GiB) | Host start → +60 s (MiB) | System swap-out (MiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| A1 · v0.1.0 | 23.81 / 26.82 / 28.65 | 26.43 | 7.831 | 393.7 → 439.7 | 0 |
| B1 · v0.2.0-rc.1 | 23.65 / 25.19 / 26.43 | 25.09 | 7.835 | 394.9 → 440.9 | 0 |
| B2 · v0.2.0-rc.1 | 22.51 / 24.75 / 24.23 | 23.83 | 7.873 | 394.9 → 441.4 | 0 |
| A2 · v0.1.0 | 19.24 / 20.76 / 22.75 | 20.92 | 7.850 | 393.5 → 439.4 | 0 |

The third RC.1 job took 2.25 s longer than the first on average. About 2.05 s of that increase fell between the first 0/4 and 4/4 progress updates. RC.1 took 5.05% less time than v0.1.0 in round one and 13.95% more in round two. With fixed seed order and two groups per build, the earlier 12.33% slowdown cannot be treated as a stable version difference. All workers exited and cleared their job directories.

[Job timings and RGB hashes](docs/benchmarks/klein-20261220.csv) · [Group measurements](docs/benchmarks/klein-groups-20261220.csv) · [Method, missing samples and previous runs](VALIDATION.md)

## Earlier builds and plugin comparisons

The comparisons in this section used local Klein 4B Q8 at 1024 × 1024, four steps, guidance 1.0 and `flow_match_euler_discrete` on one 32 GiB Mac. Earlier runs compared a development build with FLUX.2 Klein MLX (Apple Silicon) 0.1.0. The v0.1.0 runtime matches its RC.1, which was tested separately on text-to-image and single-image Edit.

#**Shared storage.** Register each trusted `mlx` or `loras` root in ComfyUI, for example via `extra_model_paths.yaml`. A registered root can be a symlink. Links beneath it must resolve inside that same root, including tokenizer files, weight shards and companions. If a model disappears from the menu or fails validation after the update, check for broken links, keep the complete export under one root, refresh and reselect it.

## First image with Ars Niji 1.0

The same rainy tram-stop prompt and seed `20261218` yielded a **14.62 GiB lower combined peak** for Runner, about 64%.

| Implementation | Recorded time | Peak footprint | System swap-out increase |
|---|---:|---:|---:|
| Klein MLX · merged | 36.02 s | 22.93 GiB | 6.94 GiB |
| **Runner · dynamic** | **≈25.58 s** | **8.31 GiB** | **0** |

The observed time difference was about 10.44 seconds. Klein MLX was timed from executor start through saving. Runner's time estimates the desktop worker lifetime, excluding the other branch and final preview. Background activity differed. The monitor stopped the second Klein MLX job under memory pressure, so the table covers one image per implementation.

In the same Runner desktop workflow, the base worker took about 25.21 s and the LoRA worker took 25.58 s. In five separate cold pairs, the extra worker peak with LoRA ranged from 6.5 to 87.7 MiB, with a median of 51.8 MiB. No additional system swap-out was observed in those ten images.

### Three consecutive images without LoRA

[Camera shop prompt](docs/benchmarks/camera-shop.txt) · Seeds `491723`, `2806154`, `8371092` in that order. Timings include saving. The executor remained open for 60 seconds after the third image.

| Implementation | Mean per image | Peak | After 60 s | System swap-out increase |
|---|---:|---:|---:|---:|
| Klein MLX | 25.79 s | 15.12 GiB | 15.08 GiB | 4.61 GiB |
| Runner | 39.23 s | 7.87 GiB | **0.43 GiB** | **0** |
| Runner repeat | 25.92 s | 7.85 GiB | **0.43 GiB** | **0** |
| **Runner v0.1.0-rc.1** | **25.58 s** | **7.85 GiB** | **0.43 GiB** | **0** |

All nine Runner workers exited. The RC.1 host retained 40.9 MiB above baseline at 60 seconds. Its peak was **48% lower** than Klein MLX. Decoded RGB matched Klein MLX for every corresponding seed. Time Machine was active during RC.1. Timing varied between runs, with no consistent speed advantage without LoRA.

![Combined process footprint over time, with one LoRA image and a three-image sequence without LoRA](docs/benchmarks/memory-en.png)

The plot shows the earlier runs. Peaks combine simultaneous process footprints. Swap-out is system-wide and includes the idle period for the three-image tests. The [measurement notes and individual timings](VALIDATION.md) include stopped attempts and sampling limits.

### Editing one image

In [example 03](example_workflows/03%20Edit%20One%20Image.json), changing a green desk lamp to red took **58.57 s** through saving, with an **8.19 GiB** combined peak and no additional swap-out. This edit took longer than the three text-to-image jobs above. The inputs and tasks differ, so one edit cannot predict the cost of other edits.

## Runtime and troubleshooting

- Each job uses a fresh local worker, including repeated seeds. The backend runs one worker at a time. Separate ComfyUI instances can overlap.
- The MLX idle cache limit is 2,500,000,000 bytes before model creation. Total memory can exceed that limit. Runner uses the native single-image MemorySaver behavior, dynamic `--no-bake-lora`, default precision, and no extra live decoding or `--low-ram`.
- If Manager shows **No nodes found**, check the local node search for `mflux Runner`. The listing depends on the selected version and search index. In frontend 1.61.21, selecting another pack and returning can help if the first lookup was cancelled. Check the startup log if local search is empty too.
- **Apple Silicon only.** Frontend 1.61.21 can flag the Apple Metal tag on compatible Macs. Runner keeps the macOS tag and temporarily omits the GPU tag. Manager may also show no warning on unsupported systems. Run `python -I -B runtime.py` with ComfyUI’s Python to check the architecture and dependencies. This check loads no weights and cannot predict whether a job will fit in memory.
- If a menu is empty, check the local export, filenames and registered paths. If a worker cannot import dependencies, run the version check in ComfyUI's Python. If only LoRA runs fail, check that the adapter matches the selected base model.
- Progress is best effort. Cancellation stops the worker process group. Temporary job files and logs are removed after ordinary completion, cancellation or failure. See [process and offline boundaries](SECURITY.md).

The [M5 column](docs/MODELS.md) tracks the exact model, task and bit depth tested. Automatic pose or depth estimation, two distinct LoRA files, Fill, Redux and virtual try-on still need real runs. Batch inputs are unsupported.

## Credits

Runner uses [ComfyUI](https://github.com/Comfy-Org/ComfyUI), [mflux](https://github.com/mflux-community/mflux) and [MLX](https://github.com/ml-explore/mlx). [AnyModel PR #9](https://github.com/fxd0h/ComfyUI-mflux-AnyModel/pull/9) informed the lifecycle review. Runner includes no code from that PR. [MIT](LICENSE) covers the original Runner code and documentation. Models, adapters, host software and their respective artwork remain subject to their own terms.
