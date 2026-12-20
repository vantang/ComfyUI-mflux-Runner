# Model matrix · 模型与任务

[中文使用指南](WORKFLOWS.zh-CN.md) · [English guide](WORKFLOWS.md) · [验证记录](../VALIDATION.md)

**适配范围**　mflux 0.24.0 的 52 个配置、40 个图像命令，另含 Depth Pro。全部 72 个组合通过离线检查。M5 列标出 7 个组合实跑过的量化规格，空缺（—）表示仅有离线验证。实测只覆盖[记录中的输入和参数](benchmarks/m5-20261219.csv)。

**Coverage** · 52 upstream configs and 40 image commands plus Depth Pro. All 72 routes have offline checks. The M5 column lists the precision used on 7 routes with real weights. A dash means offline checks only. See the [individual cases](benchmarks/m5-20261219.csv) for the settings tested.

首列是本地目录可用的模型键。`steps = 0` 和 `guidance = -1` 选择下表的默认值。✓ 表示可用参数，Negative 列表示负面提示词生效所需的 guidance。LoRA 均指本地动态加载。

Use the model key in the folder name. Set `steps = 0` and `guidance = -1` for the defaults shown. A check mark denotes an available option. Negative shows the guidance needed to use a negative prompt. LoRA columns refer to dynamic loading only.

## Generation · 生成

**Generate · Advanced**

| Model | Steps | Guidance | Image to image | Negative | LoRA | M5 |
| --- | --- | --- | --- | --- | --- | --- |
| `flux2-klein-4b` | 4 | 1 fixed | ✓ | — | ✓ | Q8 |
| `flux2-klein-9b` | 4 | 1 fixed | ✓ | — | ✓ | — |
| `flux2-klein-base-4b` | 50 | 1 | ✓ | — | ✓ | — |
| `flux2-klein-base-9b` | 50 | 1 | ✓ | — | ✓ | — |
| `flux2-klein-9b-kv` | 4 | 1 fixed | ✓ | — | ✓ | — |
| `krea-2` | 8 | 1 | ✓ | ≠ 1 | ✓ | — |
| `krea-2-raw` | manual | manual | ✓ | ≠ 1 | ✓ | — |
| `z-image-turbo` | 9 | — | ✓ | — | ✓ | — |
| `z-image` | 50 | 0 | ✓ | > 1 | ✓ | — |
| `anima-turbo` | 10 | 1 | — | ≠ 1 | ✓ | — |
| `anima-aesthetic` | 30 | 4 | — | ≠ 1 | ✓ | — |
| `anima-base` | 30 | 4 | — | ≠ 1 | ✓ | — |
| `boogu-image-turbo` | 4 | — | — | — | — | — |
| `ernie-image` | 50 | 4 | ✓ | > 1 | ✓ | — |
| `ernie-image-turbo` | 8 | — | ✓ | — | ✓ | — |
| `fibo` | 50 | 5 | ✓ | ≠ 1 | — | — |
| `fibo-lite` | 8 | 1 | ✓ | ≠ 1 | — | — |
| `fibo2` | 50 | auto | — | > 1 | ✓ | — |
| `fibo2-edit-turbo` | 4 | 1 | — | > 1 | ✓ | — |
| `dev` | 25 | auto | ✓ | — | ✓ | — |
| `schnell` | 4 | — | ✓ | — | ✓ | Q4 |
| `krea-dev` | 25 | auto | ✓ | — | ✓ | — |
| `flux3-image-klein` | 16 | — | — | — | ✓ | — |
| `flux3-image-klein-base` | 50 | auto | — | — | ✓ | — |
| `ideogram-4-fp8` | 20 | — | — | — | ✓ | — |
| `iris-3b` | 4 | — | — | — | — | — |
| `iris-3b-base` | 100 | auto | — | ≠ 1 | — | — |
| `lens-turbo` | 4 | — | — | — | — | — |
| `ming-image-design` | 12 | auto | — | — | — | — |
| `moss-image-sft` | 50 | 3 | — | ≠ 1 | ✓ | — |
| `moss-image-base` | 50 | 3 | — | ≠ 1 | ✓ | — |
| `qwen-image` | 20 | auto | ✓ | ≠ 1 | ✓ | — |
| `qwen-image-2.1` | 40 | 1 | ✓ | > 1 | ✓ | — |
| `qwen-image-2.1-turbo` | 8 | 1 fixed | ✓ | — | ✓ | — |

## Editing · 编辑

**Edit · References & Mask**

| Model | Steps | Guidance | Max images | Mask | Negative | LoRA | M5 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `flux2-klein-4b` | 4 | 1 fixed | 2 | — | — | ✓ | Q8 |
| `flux2-klein-9b` | 4 | 1 fixed | 2 | — | — | ✓ | — |
| `flux2-klein-base-4b` | 50 | 1 | 2 | — | — | ✓ | — |
| `flux2-klein-base-9b` | 50 | 1 | 2 | — | — | ✓ | — |
| `flux2-klein-9b-kv` | 4 | 1 fixed | 2 | — | — | ✓ | — |
| `fibo-edit` | 50 | auto | 1 | ✓ | ≠ 1 | — | — |
| `fibo-edit-rmbg` | 10 | 1 | 1 | ✓ | ≠ 1 | — | — |
| `fibo2` | 50 | auto | 5 | ✓ | > 1 | ✓ | — |
| `fibo2-edit-turbo` | 4 | 1 | 5 | ✓ | > 1 | ✓ | — |
| `dev-kontext` | 25 | auto | 1 | — | — | ✓ | — |
| `flux3-image-klein` | 16 | — | 10 | — | — | ✓ | — |
| `flux3-image-klein-base` | 50 | auto | 10 | — | — | ✓ | — |
| `qwen-image-edit` | 20 | auto | 10 | — | ≠ 1 | ✓ | — |
| `qwen-image-edit-2511` | 20 | auto | 10 | — | ≠ 1 | ✓ | — |
| `qwen-image-2.1` | 40 | 1 | 10 | ✓ + auto | > 1 | ✓ | — |
| `qwen-image-2.1-turbo` | 8 | 1 fixed | 10 | ✓ + auto | — | ✓ | — |

## Specialized tasks · 专业功能

Krea 2 Depth 使用 `krea-2` 和独立控制文件。Krea 2 Depth reuses the Turbo export.

| Model | Node | Steps | Guidance | Negative | LoRA | M5 |
| --- | --- | --- | --- | --- | --- | --- |
| `dev-fill` | FLUX.1 · Fill | 25 | auto | — | ✓ | — |
| `dev-redux` | FLUX.1 · Redux | 25 | auto | — | ✓ | — |
| `dev` | FLUX.1 · In-Context | 25 | auto | — | ✓ | — |
| `dev-fill` | FLUX.1 · In-Context | 25 | auto | — | ✓ | — |
| `dev-fill-catvton` | FLUX.1 · CatVTON | 25 | auto | — | ✓ | — |
| `seedvr2-3b` | SeedVR2 · Upscale | — | — | — | — | Q8 |
| `seedvr2-7b` | SeedVR2 · Upscale | — | — | — | — | — |
| `dev-controlnet-upscaler` | FLUX.1 · Control Upscale | 25 | auto | — | ✓ | — |
| `dev-controlnet-canny` | ControlNet · Canny / Qwen | 25 | auto | — | ✓ | — |
| `schnell-controlnet-canny` | ControlNet · Canny / Qwen | 4 | — | — | ✓ | — |
| `qwen-image-2.1-controlnet-union` | ControlNet · Canny / Qwen | 40 | 1 | > 1 | ✓ | — |
| `qwen-image-2.1-turbo-controlnet-union` | ControlNet · Canny / Qwen | 8 | 1 fixed | — | ✓ | — |
| `krea-2` | Depth Control · FLUX.1 / Krea 2 | 8 | 1 | ≠ 1 | ✓ | — |
| `dev-depth` | Depth Control · FLUX.1 / Krea 2 | 25 | auto | — | ✓ | — |
| `depth-pro` | Depth Pro · Depth Map | — | — | — | — | — |
| `z-image-turbo-controlnet-union-2.1` | Z-Image Turbo · Union | 8 | — | — | ✓ | Q4 |
| `dev` | FLUX.1 · Concept Attention · generate | 25 | auto | — | ✓ | — |
| `schnell` | FLUX.1 · Concept Attention · generate | 4 | auto | — | ✓ | Q4 |
| `krea-dev` | FLUX.1 · Concept Attention · generate | 25 | auto | — | ✓ | — |
| `dev` | FLUX.1 · Concept Attention · analyze | 25 | auto | — | ✓ | — |
| `schnell` | FLUX.1 · Concept Attention · analyze | 4 | auto | — | ✓ | Q4 |
| `krea-dev` | FLUX.1 · Concept Attention · analyze | 25 | auto | — | ✓ | — |

## Indexed exports · 分片目录

每个组件目录需包含 `model.safetensors.index.json` 及引用的分片。`./` 表示根目录，Krea 2 也识别旧式 `transformer/`。保留完整导出，包括未列出的辅助文件。

Each component needs its index and shards. `./` denotes the root. Krea 2 also accepts the earlier `transformer/` layout. Keep the full export including any additional files.

| Model | Components | Additional checks |
| --- | --- | --- |
| `flux2-klein-4b`, `flux2-klein-9b`, `flux2-klein-base-4b`, `flux2-klein-base-9b`, `flux2-klein-9b-kv`, `krea-2`, `krea-2-raw`, `z-image-turbo`, `z-image`, `ernie-image`, `ernie-image-turbo`, `fibo`, `fibo-edit`, `fibo-edit-rmbg`, `fibo-lite`, `moss-image-sft`, `moss-image-base`, `qwen-image`, `qwen-image-edit`, `qwen-image-edit-2511` | `text_encoder`, `transformer`, `vae` | `tokenizer/tokenizer.json` |
| `z-image-turbo-controlnet-union-2.1` | `controlnet`, `text_encoder`, `transformer`, `vae` | `tokenizer/tokenizer.json` |
| `anima-turbo`, `anima-aesthetic`, `anima-base` | `text_encoder`, `transformer`, `vae` | `tokenizer/tokenizer.json`<br>`tokenizer_2/spiece.model or tokenizer_2/tokenizer.json` |
| `boogu-image-turbo` | `mllm`, `transformer`, `vae` | `mllm/tokenizer.json` |
| `fibo2`, `fibo2-edit-turbo` | `text_encoder`, `transformer`, `vae` | `processor/tokenizer.json`<br>`processor/processor_config.json or processor/preprocessor_config.json` |
| `dev`, `schnell`, `krea-dev`, `dev-kontext`, `dev-fill`, `dev-fill-catvton`, `dev-depth` | `text_encoder`, `text_encoder_2`, `transformer`, `vae` | `tokenizer/tokenizer.json or tokenizer/vocab.json`<br>`tokenizer_2/spiece.model or tokenizer_2/tokenizer.json` |
| `dev-redux` | `image_embedder`, `image_encoder`, `text_encoder`, `text_encoder_2`, `transformer`, `vae` | `tokenizer/tokenizer.json or tokenizer/vocab.json`<br>`tokenizer_2/spiece.model or tokenizer_2/tokenizer.json` |
| `dev-controlnet-canny`, `schnell-controlnet-canny`, `dev-controlnet-upscaler` | `text_encoder`, `text_encoder_2`, `transformer`, `transformer_controlnet`, `vae` | `tokenizer/tokenizer.json or tokenizer/vocab.json`<br>`tokenizer_2/spiece.model or tokenizer_2/tokenizer.json` |
| `flux3-image-klein`, `flux3-image-klein-base` | `text_encoder`, `transformer`, `vae` | `text_encoder/tokenizer.json` |
| `ideogram-4-fp8` | `text_encoder`, `transformer`, `unconditional_transformer`, `vae` | `tokenizer/tokenizer.json` |
| `iris-3b`, `iris-3b-base` | `text_encoder`, `transformer` | `tokenizer/tokenizer.json` |
| `ming-image-design` | `connector`, `mllm`, `mlp`, `transformer`, `vae` | `mllm/tokenizer.json` |
| `qwen-image-2.1`, `qwen-image-2.1-turbo` | `text_encoder`, `transformer`, `vae` | `processor/tokenizer.json`<br>`edit → vae/config.json`<br>`edit → transformer/config.json`<br>`edit → text_encoder/config.json` |
| `qwen-image-2.1-controlnet-union`, `qwen-image-2.1-turbo-controlnet-union` | `controlnet`, `text_encoder`, `transformer`, `vae` | `processor/tokenizer.json`<br>`vae/config.json`<br>`transformer/config.json`<br>`text_encoder/config.json` |
| `seedvr2-3b`, `seedvr2-7b` | `transformer`, `vae` | — |
