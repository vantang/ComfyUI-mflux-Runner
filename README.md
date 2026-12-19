# mflux Runner for Apple Silicon

[简体中文](README.zh-CN.md) · [Install](#install) · [Workflows](#workflows) · [Benchmarks](#macbook-air-m5-benchmarks) · [Security](SECURITY.md)

![mflux Runner for ComfyUI on Apple Silicon](assets/banner.png)

Run a **local FLUX.2 Klein 4B Q8** model in ComfyUI. Generate from text or an image, edit with one or two references, and apply a compatible LoRA without merging weights. The four V3 nodes return a configuration or a standard ComfyUI `IMAGE`.

**One image runs in one short-lived process.** The worker owns the MLX model and releases its memory on exit. ComfyUI can stay open between jobs. Reloading the model costs time, especially on short runs.

**[Download v0.1.0 for macOS](https://github.com/vantang/ComfyUI-mflux-Runner/releases/download/v0.1.0/ComfyUI-mflux-Runner-v0.1.0.zip)** · [Release notes and checksums](https://github.com/vantang/ComfyUI-mflux-Runner/releases/tag/v0.1.0) · Registry ID `mflux-runner`

## Compare a LoRA

![ComfyUI workflow with a shared prompt, two generation branches and a side-by-side portrait preview](assets/workflow.png)

[Open workflow 08](example_workflows/08%20LoRA%20-%20Ars%20Niji%20Portrait.json) · [App](extras/apps/08%20LoRA%20-%20Ars%20Niji%20Portrait.app.json) · [API graph](extras/api/08.json)

Both branches use the same prompt, including the trigger word, seed `20261218`, 1024 × 1024, four steps, guidance 1.0 and `flow_match_euler_discrete`. A uses the base model. B adds [Ars Niji Style / Klein4B by ArsMachina](https://civitai.com/models/729510?modelVersionId=2734452) at 1.0. Both seed controls stay fixed when requeued.

The screenshot shows workflow 08 in the offline ComfyUI frontend with an earlier real comparison loaded into Preview Image. The workflow generates both sides from scratch. The preview and weights are separate from its JSON.

## Install

Use **macOS on Apple Silicon**, native arm64 Python 3.11 or newer, ComfyUI 0.49.2 or newer and a complete local mflux export. The verified configuration used Python 3.12.11, ComfyUI 0.49.2, frontend 1.61.21, mflux 0.24.0 and MLX 0.32.5 on a 32 GiB M5 Air. Other versions and memory sizes need independent testing.

1. Put one copy of the extracted `ComfyUI-mflux-Runner` folder in your active `custom_nodes` directory. Its top level must contain `__init__.py` and `worker.py`. Keep any existing installation outside that directory while trying a different copy.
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

4. Place the local files under the active ComfyUI model root and restart ComfyUI after first installation.

   ```text
   models/
   ├── mlx/
   │   └── FLUX.2-klein-4B-Q8/
   │       ├── tokenizer/tokenizer.json
   │       ├── transformer/
   │       ├── text_encoder/
   │       └── vae/
   └── loras/
       └── Niji2Klein4B.safetensors
   ```

   Use a distilled Klein 4B export. Each of the three weight directories must contain `model.safetensors.index.json` and its referenced shards. The transformer index must specify `quantization_level` 8. LoRAs are optional. Keep the model directory directly under `mlx`. LoRA subdirectories are supported.

Runner searches registered `mlx` and `loras` paths first, then the active `models` directory, then the legacy `~/ComfyUI-Shared/models` root. The first match for a relative name wins. Refresh the model list and reselect the file after changing paths.

## First image

Open [01 Text to Image](example_workflows/01%20Text%20to%20Image.json), select your model and queue it. This example needs no LoRA or source image. The graph saves through ComfyUI's native Save Image node.

| Node in **mflux Runner** | Role |
|---|---|
| Klein 4B · Local Q8 | Select the model and return its configuration. |
| Klein · Dynamic LoRA | Return a copy of the configuration with one local adapter. Connect Local Q8 directly to bypass it. |
| Klein · Generate | Enter a prompt. Optionally connect one RGB image. Higher `image_strength` retains more of the input. |
| Klein · Edit | Connect the source to `image` and, optionally, a second image to `reference`. Describe the change. |

Use one RGB image per input and dimensions divisible by 16, between 64 and 2048. The controls allow 1–50 steps. Four steps and 1024 × 1024 are the tested text-to-image settings. Larger images can require substantially more memory. Connect `IMAGE` to Preview Image, Save Image, Image Stitch or another compatible node.

## Workflows

Find the eight examples in ComfyUI's custom node templates or drag the [canvas JSON](example_workflows) onto the graph. [App files](extras/apps) use frontend 1.61.21 linear mode. Use [API graphs](extras/api) with the executor. The [nine personal node templates](extras/Runner-templates.json) are a separate import.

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

For examples 02–05 and 07, replace `Klein-Q8/workshop.png` in Load Image. For 04 also replace `Klein-Q8/train.png`. In 05 use the Mask Editor. For 06 and 08 select the matching adapter. Both comparisons preview a stitched pair. Connect Save Image to the stitch output to keep it.

## MacBook Air M5 benchmarks

All measurements used local Klein 4B Q8 at 1024 × 1024, four steps, guidance 1.0 and `flow_match_euler_discrete` on one 32 GiB Mac. Earlier runs compared a development build with FLUX.2 Klein MLX (Apple Silicon) 0.1.0. The final runtime matches RC.1, which was tested separately on text-to-image and single-image Edit.

### First image with Ars Niji 1.0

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
| **Runner RC.1** | **25.58 s** | **7.85 GiB** | **0.43 GiB** | **0** |

All nine Runner workers exited. The RC.1 host retained 40.9 MiB above baseline at 60 seconds. Its peak was **48% lower** than Klein MLX. Decoded RGB matched Klein MLX for every corresponding seed. Time Machine was active during RC.1. Timing varied between runs, with no consistent speed advantage without LoRA.

![Combined process footprint over time, with one LoRA image and a three-image sequence without LoRA](docs/benchmarks/memory-en.png)

The plot shows the earlier runs. Peaks combine simultaneous process footprints. Swap-out is system-wide and includes the idle period for the three-image tests. The [measurement notes and individual timings](VALIDATION.md) include stopped attempts and sampling limits.

### Editing one image

In [example 03](example_workflows/03%20Edit%20One%20Image.json), changing a green desk lamp to red took **58.57 s** through saving, with an **8.19 GiB** combined peak and no additional swap-out. This edit took longer than the three text-to-image jobs above. The inputs and tasks differ, so one edit cannot predict the cost of other edits.

## Runtime and troubleshooting

- Each job uses a fresh local worker, including repeated seeds. The backend runs one worker at a time. Separate ComfyUI instances can overlap.
- The MLX idle cache limit is 2,500,000,000 bytes before model creation. Total memory can exceed that limit. Runner uses the native single-image MemorySaver behavior, dynamic `--no-bake-lora`, default precision, and no extra live decoding or `--low-ram`.
- If a menu is empty, check the local export, filenames and registered paths. If a worker cannot import dependencies, run the version check in ComfyUI's Python. If only LoRA runs fail, retry without the adapter and check Klein 4B compatibility.
- Progress is best effort. Cancellation stops the worker process group. Temporary job files and logs are removed after ordinary completion, cancellation or failure. See [process and offline boundaries](SECURITY.md).

Real runs cover text-to-image, dynamic LoRA and single-image Edit. Image-to-image, two-reference Edit and composite examples have frontend and simulated execution checks only. The current scope excludes other model families, multiple LoRAs and batched inputs.

## Credits

Runner uses [ComfyUI](https://github.com/Comfy-Org/ComfyUI), [mflux](https://github.com/mflux-community/mflux) and [MLX](https://github.com/ml-explore/mlx). [AnyModel PR #9](https://github.com/fxd0h/ComfyUI-mflux-AnyModel/pull/9) informed the lifecycle review. Runner includes no code from that PR. [MIT](LICENSE) covers the original Runner code and documentation. Models, adapters, host software and their respective artwork remain subject to their own terms.
