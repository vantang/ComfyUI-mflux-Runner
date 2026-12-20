# Model selection and advanced workflows

[Model matrix](MODELS.md) · [Installation and basic workflows](../README.md) · [简体中文](WORKFLOWS.zh-CN.md)

**Applies to v0.2.0.** The earlier v0.1.0 archive has four nodes for Klein 4B Q8. Look up the M5 column in the [model matrix](MODELS.md) and follow the [tested examples](#m5-examples-with-real-weights). The remaining combinations have offline checks only. Check licenses and available memory first.

## Connect a model

1. Pick a task and model in the [matrix](MODELS.md). Place a complete export directly under `models/mlx/`. Use the model key and precision for the folder name, for example `qwen-image-2.1-mflux-q4`. Keep the original `mflux_model.json` if present, configuration files, tokenizer, indexes, shards and companion files.
2. Refresh the list and add **Local Model · mflux** from the `mflux Runner` category. This passes a configuration. Chain **Dynamic LoRA** nodes in the order you want them applied. Choose `[none]` before switching models. Match the adapter to the architecture, size and task. Runner rejects Z-Image direct `.diff` and `.diff_b` updates because they require merging.
3. Connect `pipeline` to a task. For text or an optional starting image use **Generate · Advanced**. For an instruction, use **Edit · References & Mask** with a source and optional ordered references. Supply a single image per socket.
4. Connect `IMAGE` to a preview or save node. Where available, the `MASK` output contains inverse alpha. A value of 1 means transparent. Use **Join Image with Alpha** to restore RGBA as in example 03. Opaque images return an all-zero mask.

Most models use indexed mflux exports at Q3, Q4, Q5, Q6 or Q8. The index determines the saved bit depth. Matching a file name alone cannot establish weight compatibility. Arbitrary single-file checkpoints and GGUF are unsupported.

## Seventeen examples

The numbers below refer to [extras/advanced](../extras/advanced), separate from the basic workflows. Drag a JSON file onto the canvas. Replace the placeholder model, input files and any required LoRA with local selections. Use the Mask Editor on Load Image to mark edits. The mask must match the source size. White marks the region to change. The examples use fixed seeds and end at Preview Image. Connect Save Image to keep an output.

| Canvas | How to use it |
| --- | --- |
| [01 Anima](../extras/advanced/01%20Anima%20-%20Guidance.json) | Control guidance and a negative prompt. Clear the negative when switching to a model without that branch. |
| [02 Qwen 2.1 Edit](../extras/advanced/02%20Qwen%202.1%20-%20Mask%20and%20Reference.json) | Connect the source to `image` and the second image through **Reference · Append**. The mask applies to the first image. |
| [03 FIBO background removal](../extras/advanced/03%20FIBO%20-%20Remove%20Background.json) | Use `fibo-edit-rmbg`. Keep the prompt empty for the default instruction. Preview the result with alpha restored. |
| [04 FLUX.1 Fill](../extras/advanced/04%20FLUX.1%20-%20Fill.json) | Use `dev-fill` and paint the area to replace. In basic example 05 the painted subject is protected instead. |
| [05 Redux](../extras/advanced/05%20FLUX.1%20-%20Redux.json) | Set `redux_strength` separately on each **Reference · Append**. Chain 1–10 images through `previous`. |
| [06 In-Context](../extras/advanced/06%20FLUX.1%20-%20In%20Context.json) | Combine `dev` and a matching local IC LoRA. The reference is on the left and the result on the right. |
| [07 IC-Edit](../extras/advanced/07%20FLUX.1%20-%20IC%20Edit.json) | Use `dev-fill` and a local IC-Edit LoRA. Examples 06–08 set dimensions per panel and return the right panel and full canvas. |
| [08 CatVTON](../extras/advanced/08%20CatVTON%20-%20Try%20On.json) | Supply the person, a mask over the clothing and the garment separately. Use an export that already contains the trained CatVTON weights. Renaming a Fill folder cannot add them. |
| [09 SeedVR2](../extras/advanced/09%20SeedVR2%20-%20Upscale.json) | Select 3B or 7B. Choose 2x, 3x or a target short edge. Scaled short edges round down to a multiple of 16. Limits after alignment are 4096 per side and 8,388,608 pixels. No prompt or LoRA. |
| [10 FLUX.1 Canny](../extras/advanced/10%20FLUX.1%20-%20Canny.json) | Select Dev or Schnell Canny. Connect RGB to `control_image` for native edge extraction. |
| [11 Qwen 2.1 Union](../extras/advanced/11%20Qwen%202.1%20-%20Control%20and%20Inpaint.json) | Supply a hint, an image and mask pair, or both. Keep strength at 1 when there is no hint. |
| [12 Depth Pro and Krea 2](../extras/advanced/12%20Depth%20Pro%20-%20Krea%202.json) | Preview and reuse a depth map. Select `depth map` for an existing map with near objects in white. `source image` estimates depth with local Depth Pro. |
| [13 Guided upscale](../extras/advanced/13%20FLUX.1%20-%20Guided%20Upscale.json) | Use `dev-controlnet-upscaler`, target dimensions and a prompt. |
| [14 Z-Image Turbo Union](../extras/advanced/14%20Z-Image%20-%20Union.json) | Chain 1–10 **Control Image · Append** nodes. Choose `canny`, `mlsd`, `depth`, `hed` or `pose` and weight per source. Set combined strength on Union. |
| [15 Concept attention](../extras/advanced/15%20FLUX.1%20-%20Concept%20Attention.json) | Use Dev, Schnell or Krea Dev. Supply an image for `analyze` or an optional starting image for `generate`. Outputs include the image and heatmap. Layers run from 0–18 and default to 15–18. Timesteps are zero-based after any skipped steps. Leave blank for all active steps. |
| [16 Z-Image pose map](../extras/advanced/16%20Z-Image%20-%20Pose%20Map.json) | Select `pose_map` for a colored skeleton on black. Check the directions of the arms and the stance. |
| [17 Z-Image depth map](../extras/advanced/17%20Z-Image%20-%20Depth%20Map.json) | Select `depth_map` for a grayscale image with near objects in white. Compare the overlap of the sphere, cylinder and arch. |

### Using prepared controls

Copy the two PNGs from [extras/maps/Runner](../extras/maps/Runner) to ComfyUI's `input/Runner/` or upload them in **Load Image**. The skeleton uses hand-placed joints. The depth map comes from a geometric scene. Replace either with your own RGB map. Match the output aspect ratio to avoid distortion when the input is resized.

Both `_map` options feed prepared hints to Union without OpenPose or Depth Pro. For automatic extraction from a photo, choose `pose` or `depth` and install the corresponding local weights below. You can combine prepared maps and photos. Each input weight is multiplied by the overall Union strength. Conditional generation can still shift individual joints and contours.

## Switching models

- **Steps and guidance.** Prefer `steps = 0` and `guidance = -1` on advanced nodes. Most sizes are multiples of 16 between 64 and 2048. The manual step limit is 150 with tighter limits for some models. Iris 3B Turbo uses four steps. Iris Base defaults to 100. Ideogram 4 starts at 256 pixels and accepts 12, 20 or 48 steps, defaulting to 20. Krea 2 Raw is a training configuration. The experimental adapter requires explicit steps and guidance and has no validated inference preset.
- **Edits.** The source counts toward the limit. Klein accepts up to two images, FLUX.3 and Qwen up to ten, FIBO 2 up to five or a single source with a mask. See the matrix for single-image models. Keep `redux_strength` at 1 for editing. Only Kontext and Qwen 2.1 use `denoise`. Use RGB. Qwen 2.1 Edit also accepts RGBA.
- **Qwen 2.1.** Use dimensions divisible by 32 and at least two steps. Turbo fixes guidance at 1. Regular generation requires a negative prompt when guidance exceeds 1. For editing, supply an object name in `auto_mask` or connect a mask. `reference_resolution` is the square root of the pixel budget per reference. Zero keeps the native 1024 default. Other values must be multiples of 32. Output width and height are independent.
- **FIBO.** Plain text is wrapped in `short_description` or `edit_instruction` to avoid a separate prompt expansion model. FIBO 2 also accepts inline captions such as `{"short_description":"A shop sign","text_render":[{"text":"OPEN"}]}` with native text image conditioning.
- **Depth control.** Use `dev-depth` at strength 1 for FLUX.1. Krea 2 uses Turbo and a separate control file. A zero strength may still condition the result on depth. Use ordinary generation for a baseline.

## Companion files

Place companions in the same `mlx` root as the selected model. Missing files produce a local error. Use trusted sources and check licenses, particularly for `.pt` and `.pth`. See [security notes](../SECURITY.md).

| Use | Location relative to `models/mlx` |
| --- | --- |
| Depth estimation and Union depth | `depth-pro/depth_pro.pt` |
| Krea 2 Depth | `controlnet/krea-2-depth.safetensors` |
| Union HED and pose | `annotators/ControlNetHED.pth` and `annotators/body_pose_model.pth` |
| Lens Turbo | `lens-turbo/diffusion_models/lens_turbo_bf16.safetensors`, GPT-OSS 20B MXFP4-Q8 config, tokenizer and weights in `lens-turbo/encoder/`, Klein 4B VAE in `lens-turbo/vae/` |
| Ideogram 4 | Supports native indexed FP8 in addition to quantized exports. Keep `unconditional_transformer/`. |

An existing depth map supplied to **Depth Control** does not need Depth Pro. Z-Image `depth` estimates depth from the input. Iris does not need a VAE. See the [component table](MODELS.md#indexed-exports--分片目录) for other files.

## M5 examples with real weights

Use seed `2806154` throughout. Open 16 and 17 as supplied. For 09, 14 and 15, change the template settings as described below. These screenshots show the measured PNGs loaded into the offline ComfyUI frontend. See the [validation record](../VALIDATION.md) and [measurements](benchmarks/m5-20261219.csv).

### 16 and 17 · Supplied maps

Select `z-image-turbo-controlnet-union-2.1-mflux-q4`. Keep 640 × 640, eight native steps, weight 1 and global strength 0.9. The arms followed the asymmetric pose, with some drift at the right knee. The depth example placed the sphere on the left, the cylinder on the right and the arch behind both. The model added an opening to the cylinder. Neither example ran an estimator.

![Supplied pose map and generated dancer in red](benchmarks/m5-pose.png)

![Supplied depth map and generated sphere, cylinder and arch](benchmarks/m5-depth.png)

### 14 · Compare edge controls

Create a source image with Klein 4B Q8, the [camera shop prompt](benchmarks/camera-shop.txt), the seed above, 1024 × 1024, four steps, guidance 1.0 and no LoRA. Reuse it for upscaling and concept analysis. Use the Union model, dimensions, steps and global strength from 16. Set the prompt to the following text.

> A hand-printed illustration of an adult woman in a blue apron repairing a vintage camera at a wooden desk, a green desk lamp and a ginger cat, a yellow tram outside the rainy window. Navy ink outlines, flat blocks of warm ochre, vermilion and teal on ivory paper.

For individual runs, connect one **Control Image · Append** set to `canny`, `mlsd` or `hed` at weight 1. HED also requires the local annotator. For the combined test, feed the same photo to both nodes and chain Canny at 0.65 into MLSD at 0.35. Compare the window, lamp and cat. All four runs changed the sign text.

### 09 · Small image upscaling

Select `seedvr2-3b-mflux-q8`. With the native **ImageScale** node, reduce the workshop image to 320 × 320 using `area` and no crop. Feed the result into both Preview Image and **SeedVR2 · Upscale**. Leave `softness = 0`. The screenshot uses `short edge` set to 512. The separate `2x` test returned 640 × 640 with 1.23 GiB of system swap-out. The planned 736 px run was skipped.

![Reduced source and 512 px output with the short edge setting](benchmarks/m5-resize.png)

### 15 · Generate and analyze concept heatmaps

Switch the template from Dev to `schnell-mflux-q4`. Both modes use 512 × 512, four native steps, `concept = cat`, `layers = 15,16,17,18`, empty timesteps and default guidance. Connect both preview outputs to see the image and heatmap together.

**Generate** with the image input disconnected. Choose `generate` and enter this prompt. In this run, the RGB pixels matched the ordinary text-to-image result exactly. The brightest patches fell on the cat’s face.

> Color photograph of a ginger cat lying on the left side of a wooden counter. A silver vintage film camera on the right. A deep blue wall behind them. Warm window light.

![Generated cat and camera with the cat attention heatmap](benchmarks/m5-concept.png)

**Analyze** the original workshop photograph using `analyze` and the following prompt. The first output is reconstructed through encoding, denoising and decoding. The heatmap responded to the cat at lower right, but the brightest patch fell on the repairer’s face. Supply a separate mask when precise boundaries matter.

> An adult woman with glasses in a blue apron repairing a silver vintage film camera in a small workshop. A ginger cat sits on the right side of her desk. A green desk lamp, a rainy window and a yellow tram.

![Workshop photo and reconstruction with the brightest cat response on the repairer](benchmarks/m5-inspect.png)
