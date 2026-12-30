# mflux Runner for Apple Silicon

[English](README.md) · [按任务选工作流](#按任务选工作流) · [安装](#安装) · [模型表](docs/MODELS.md) · [M5 实测](#macbook-air-m5-实测) · [安全说明](SECURITY.md)

![mflux Runner，适用于 Apple Silicon 的 ComfyUI 节点包。支持 FLUX、Z-Image 和 SeedVR2 的生成、编辑、控制与放大。](assets/banner.png)

在 **Apple Silicon Mac** 上用 ComfyUI 运行本地 mflux 模型。可以从提示词出图、用参考图编辑、控制人物姿态、放大图片或查看概念热图。标准 `IMAGE` 输出可直接接预览、保存、拼图等节点。

**每张图使用独立进程。** 模型与 LoRA 节点只传配置。子进程加载模型、动态挂载兼容的 LoRA，出图后退出并释放占用的内存。ComfyUI 可以一直开着，代价是每张图都要重新加载模型。

| 版本 | 功能范围 |
| --- | --- |
| **[v0.2.1-rc.1 · 本地候选版](CHANGELOG.md)** | 保护加载器配置，推理前复核模型与 LoRA 的真实路径。[安全说明](SECURITY.md) · [离线回归](VALIDATION.md)。 |
| **[v0.2.0](CHANGELOG.md)** | 20 个 V3 节点，适配 52 种模型配置，支持串联 LoRA，提供 [17 个专业工作流](docs/WORKFLOWS.zh-CN.md)。 |
| **[v0.1.0 · 历史版本](https://github.com/vantang/ComfyUI-mflux-Runner/releases/download/v0.1.0/ComfyUI-mflux-Runner-v0.1.0.zip)** | 4 个节点，支持 FLUX.2 Klein 4B Q8 和单个动态 LoRA。[发行说明与校验值](https://github.com/vantang/ComfyUI-mflux-Runner/releases/tag/v0.1.0) · Registry ID `mflux-runner`。 |

## 按任务选工作流

以下四款模型在 **32 GiB MacBook Air M5** 上跑过。[模型与任务表](docs/MODELS.md)共列出 72 种组合，其中 **7 种用真实权重出图，65 种仅通过离线检查**。

| 想做什么 | 实测模型 | 示例入口 |
| --- | --- | --- |
| 文生图、图生图、参考编辑、LoRA 对照 | FLUX.2 Klein 4B Q8 | 从 [01 文生图](example_workflows/01%20Text%20to%20Image.json) 开始，再试 [04 双图参考](example_workflows/04%20Edit%20with%20a%20Reference.json) 或 [08 LoRA 对照](#看-lora-带来的变化)。 |
| 控制姿态、深度和边缘 | Z-Image Turbo Union 2.1 Q4 | 打开 [16 姿态](extras/advanced/16%20Z-Image%20-%20Pose%20Map.json) 或 [17 深度](extras/advanced/17%20Z-Image%20-%20Depth%20Map.json)，把[两张控制图](extras/maps/Runner)放入 `input/Runner/`。[14 Union](extras/advanced/14%20Z-Image%20-%20Union.json) 还可接 Canny、MLSD 和 HED。 |
| 放大小图 | SeedVR2 3B Q8 | 在 [09 放大](extras/advanced/09%20SeedVR2%20-%20Upscale.json) 中把 Q4 改为 Q8。建议先用 320 × 320 输入，选择 `short edge` 并设为 512。[查看实测效果](docs/benchmarks/m5-resize.png)。 |
| 文生图、图生图、概念热图 | FLUX.1 Schnell Q4 | 在 [09 本地模型](example_workflows/09%20Local%20Models%20-%20Auto%20Steps.json) 中选择 Schnell。打开 [15 概念热图](extras/advanced/15%20FLUX.1%20-%20Concept%20Attention.json) 后，把 Dev 改为 Schnell，先试 512 × 512。生成模式 `generate` 断开输入图，分析模式 `analyze` 接入照片。 |

| Z-Image Union · 姿态控制 | FLUX.1 Schnell · 概念热图 |
| --- | --- |
| [![给定人体骨架后生成的红衣舞者](docs/benchmarks/m5-pose.png)](docs/WORKFLOWS.zh-CN.md#m5-实测示例) | [![本次生成图中 cat 热图最亮的区域位于猫脸](docs/benchmarks/m5-concept.png)](docs/WORKFLOWS.zh-CN.md#m5-实测示例) |

[按实测参数复现](docs/WORKFLOWS.zh-CN.md#m5-实测示例)。预制姿态图和深度图可直接使用，从照片自动提取则需要额外权重。热图可以观察模型对概念的关注区域，也可能偏离目标。

**仅做离线检查**的还有 Krea 2 Turbo、其他 Klein 规格、FLUX.3、Qwen Image、FIBO，以及 Fill、Redux、虚拟试衣等模式。选模型前先查[专业工作流指南](docs/WORKFLOWS.zh-CN.md)。模型出现在列表里，也要核实可用内存和配套权重。

## 看 LoRA 带来的变化

![ComfyUI 双分支工作流，左侧原模型，右侧动态挂载 Ars Niji 1.0](assets/workflow.png)

[08 蛛网仙姬工作流](example_workflows/08%20LoRA%20-%20Ars%20Niji%20Portrait.json) · [应用](extras/apps/08%20LoRA%20-%20Ars%20Niji%20Portrait.app.json) · [API 图](extras/api/08.json)

左右两侧读取同一条朴素人像提示词，均保留触发词 `ArsNijiStyle`。左图使用底模，右图动态挂载 [ArsMachina 的 Ars Niji Style / Klein4B](https://civitai.com/models/729510?modelVersionId=2734452)，强度 1.0。两边均为种子 20261218、1024 × 1024、4 步、guidance 1.0 和 `flow_match_euler_discrete`。两边的生成后控制均为固定，重复排队时种子保持一致。

截图在离线 ComfyUI 前端中打开工作流 08，预览节点载入此前实测的拼图。可以比较面部、发束、胸针和远山的细节。工作流本身会重新生成两侧图像，JSON 中没有预置底图或权重。

## 安装

需要 macOS、Apple Silicon、原生 arm64 Python 3.11 或更高版本、ComfyUI 0.49.2 或更高版本，以及完整的本地 mflux 模型。实机推理环境为 M5 MacBook Air 32 GiB、Python 3.12.11、ComfyUI 0.49.2、前端 1.61.21、mflux 0.24.0、MLX 0.32.5。另在 ComfyUI 0.49.3 验证了节点注册和工作流，未在该版本重复推理。

本地验收包为 `ComfyUI-mflux-Runner-v0.2.1-rc.1.zip`，请对照随包的 `SHA256SUMS` 校验。公开版本请查看对应的 [GitHub 发行说明和校验值](https://github.com/vantang/ComfyUI-mflux-Runner/releases)。升级前先停止 ComfyUI，将旧版目录完整保留在 `custom_nodes` 之外。回退时停止 ComfyUI，再恢复原目录。模型和个人工作流可保持原位。

1. 将解压出的 `ComfyUI-mflux-Runner` 整个目录放到当前实例的 `custom_nodes` 下。确认插件根目录内直接可见 `__init__.py`、`worker.py`、`comfy_nodes/` 和 `engine/`，并保留其余文件。同一实例只保留一个启用的副本。
2. 激活**实际启动 ComfyUI 的 Python 环境**，进入插件目录，运行只读版本检查。

   ```sh
   python -I -B runtime.py
   ```

3. 如果检查通过，可以跳过依赖安装。插件基础依赖只列 NumPy 和 Pillow。缺少 mflux 或 MLX 时，先在独立环境预览依赖变动。

   ```sh
   python -m pip install --dry-run -r requirements-macos.txt
   ```

   mflux 0.24.0 要求 Torch ≥2.13 且 <3、Transformers ≥5.5 且 <6、NumPy ≥2.0.1 且 <3、Pillow ≥13。如果会替换其他插件需要的版本，建议使用独立的 ComfyUI 环境。确认兼容后才执行安装。

   ```sh
   python -m pip install -r requirements-macos.txt
   python -m pip check
   python -I -B runtime.py
   ```

   使用 uv 且环境中没有 pip 时，改用 `uv pip install --python /path/to/comfy-python` 加同样的参数，检查命令为 `uv pip check --python /path/to/comfy-python`。请把路径换成实际解释器。安装依赖可能需要联网，节点自身不会运行安装命令或下载权重。

4. 每套完整导出单独放在当前 ComfyUI 的 `models/mlx/` 下。初次安装后重新启动该实例。下面是 M5 实测用的四套模型，只需准备所选工作流用到的权重。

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

   **Klein 4B Q8** 使用蒸馏版导出，需有 `tokenizer/tokenizer.json`、`transformer/`、`text_encoder/` 和 `vae/`。三个权重目录均需包含 `model.safetensors.index.json` 及索引引用的所有分片，transformer 索引中的 `quantization_level` 应为 8。其他模型保留各自的目录结构。仅使用 HED 时需要上面的标注器文件，LoRA 可选。另见[配套权重说明](docs/WORKFLOWS.zh-CN.md#特殊文件)。

优先查找 ComfyUI 已登记的 `mlx` 和 `loras` 路径，其次为当前 `models` 根目录，最后兼容原有 `~/ComfyUI-Shared/models`。相同相对名称取先找到的文件。改动路径后请刷新列表并重新选择。

## 本地模型选择

打开 [09 本地模型](example_workflows/09%20Local%20Models%20-%20Auto%20Steps.json) 或[同名应用](extras/apps/09%20Local%20Models%20-%20Auto%20Steps.app.json)，在 **Local Model · mflux** 中选择支持生成的模型。换模型前先将 LoRA 设为 `[none]`。生成节点的 `steps` 填 0 时使用模型默认值，手动指定的 1 至 50 步保持原值。下表列出部分示例。

| 本地预量化模型 | 默认步数 | guidance | 采样器 | 支持的输入 |
|---|---:|---:|---|---|
| [FLUX.2 Klein 4B / 9B 蒸馏版](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/flux2/README.md) | 4 | 1.0 | `flow_match_euler_discrete` | 文生图、图生图、单图或双参考编辑 |
| FLUX.1 Schnell | 4 | 模型默认 | mflux 默认 | 文生图、图生图，另可接 Concept Attention 生成热图 |
| [Krea 2 Turbo](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/krea2/README.md) | 8 | 1.0 | `er_sde` | 文生图、图生图 |
| [Z-Image Turbo](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/z_image/README.md) | 9 | 模型固定为 0 | `linear` | 文生图、图生图 |

**按任务选择节点。** 普通 Z-Image Turbo 接生成节点。Union 2.1 要接 **Z-Image Turbo · Union** 和控制图，默认 8 步。SeedVR2 要接 **SeedVR2 · Upscale** 和输入图，无需提示词。

上表的生成模型支持 mflux 导出的 Q3、Q4、Q5、Q6、Q8。用可识别的目录名，如 `FLUX.2-klein-9B-Q4`、`krea-2-turbo-mflux-q6` 或 `Z-Image-Turbo-Q8`，也可保留 mflux 生成的 `mflux_model.json` 标明底模。请保留本地 tokenizer、文本编码器、VAE 及主模型索引和分片。FLUX.1 Schnell 需要两个文本编码器。Krea 2 的主模型索引可放在根目录或旧版 `transformer/` 中，两种布局择一。

量化位数来自导出索引。修改目录名不能转换精度。Base、KV、Raw、ControlNet 和其他系列的用法见[专业工作流指南](docs/WORKFLOWS.zh-CN.md)。不支持 GGUF 和任意单文件检查点。列表只显示已发现的本地模型，排队时再检查文件是否齐全。节点不会下载或转换模型。各模型的许可和内存需求不同，请按实际用途核对原模型条款和可用内存。

**共享目录。** 可在 ComfyUI 的 `extra_model_paths.yaml` 中登记可信的 `mlx` 和 `loras` 根目录。根目录本身可以是符号链接。目录内的链接必须指向同一根目录内的文件或子目录，包括分词器、权重分片和辅助权重。升级后若模型消失或校验失败，请检查断链，将完整导出放在同一根目录下，刷新列表并重新选择。

## 工作流

使用 Klein 4B Q8 时，建议打开 [01 文生图](example_workflows/01%20Text%20to%20Image.json)，选中本地模型后排队，无需输入图或 LoRA，使用 ComfyUI 原生节点保存。其他模型请先[按任务选工作流](#按任务选工作流)。

1. 在 `mflux Runner` 分类中选择 **Klein 4B · Local Q8** 或 **Local Model · mflux**。01 默认关闭 LoRA，可在 **Dynamic LoRA** 中选择文件和强度。串联多个节点可按顺序加载，其他分支仍可使用原配置。
2. **Generate · Text or Image** 不接图时做文生图，接入 `image` 后做图生图。`image_strength` 越大保留的原图信息越多。**Klein · Edit** 的 `image` 为第一张图，`reference` 为可选的第二张参考图。
3. 这组 Klein 节点每个输入只接一张 RGB 图。宽高需为 64 至 2048 之间的 16 的倍数，步数为 1 至 50。已实测文生图的常用配置为 1024 × 1024、4 步。大尺寸会增加内存需求。
4. 将 `IMAGE` 接到 Preview Image、Save Image 或 Image Stitch。06 和 08 默认预览拼图，需要落盘时在 Image Stitch 后接 Save Image。

**9 个基础工作流**可以从 ComfyUI 的自定义节点模板中打开，也可以把[画布 JSON](example_workflows) 拖到画布上。**17 个专业工作流**放在 [extras/advanced](extras/advanced)，单独编号，从本地文件打开。比如基础 09 用来选择生成模型，专业 09 用来放大图片。

[8 个应用](extras/apps)使用前端 1.61.21 的 linearData 格式。把需要的 `.app.json` 复制到当前用户 `workflows/` 下的子目录，再刷新应用列表。插件本身不会改写用户目录。[API 图](extras/api)提供给执行器使用。

| 工作流 | 用法 | 应用 | 个人模板编号 |
|---|---|---|---|
| 01 文生图 | 自选画幅，默认山间红色缆车 | 有 | 01 |
| 02 图生图 | 约 1 MP 等比缩放，原图与木刻效果并排 | 有 | 02、03 |
| 03 单图编辑 | 修改修理铺台灯颜色 | 有 | 04 |
| 04 双图参考 | 图一为修理铺，图二选择 01 的缆车成图，生成桌面模型 | 有 | 05 |
| 05 涂抹保护 | 在遮罩编辑器涂出要保留的主体，反转并柔化遮罩后回贴。属于生成后合成 | 仅画布 | 06 |
| 06 LoRA 对照 | 领航员双分支与通用拼图 | 有 | 07、08 |
| 07 横向扩图 | 中心裁至 768 方图，两侧各补 288 像素再合成 | 有 | 09 |
| 08 蛛网仙姬 | 朴素人像双分支，底模对照 Ars Niji 1.0 | 有 | 可复用 08 拼图 |
| 09 本地模型 | 选择预量化模型，默认步数随模型变化，可选动态 LoRA | 有 | — |

图片输入示例引用 `input/Klein-Q8/workshop.png`。04 的第二张 `Klein-Q8/train.png` 是占位名，需上传或选择自己的图片。API 用户替换相应 LoadImage 的 image 值。仓库不分发输入图或权重。可在个人节点模板管理中导入 [Runner 模板集](extras/Runner-templates.json)，名称独立于旧模板。

## MacBook Air M5 实测

### 功能实测范围

在 32 GiB 的 MacBook Air M5 上，用本机 ComfyUI 0.49.2 的隔离执行器离线运行真实权重。每组开始前接电，热状态 0、内存压力 1 连续保持至少 60 秒。保留 Time Machine 等后台负载。下表每项跑一次，耗时包含加载、推理、解码及预览或保存。峰值取宿主和子进程同一时刻的物理占用之和，换出量统计整机到任务结束后 60 秒的增量。

| 模型 | 实测任务 | 工作流耗时 | 进程树峰值 |
| --- | --- | ---: | ---: |
| Klein 4B Q8 | 单图改色、双参考编辑 | 39.92 / 64.26 秒 | 8.22 / 8.99 GiB |
| Klein 4B Q8 | 电车 LoRA 双分支、同一 LoRA 串联图生图 | 51.15 / 15.20 秒 | 7.90 / 8.93 GiB |
| Z-Image Turbo Union 2.1 Q4 | 预制姿态图、预制深度图 | 67.24 / 62.66 秒 | 10.07 / 9.97 GiB |
| Z-Image Turbo Union 2.1 Q4 | Canny、MLSD、HED、Canny + MLSD | 59.63–87.92 秒 | 10.13–10.48 GiB |
| SeedVR2 3B Q8 | 320 方图指定短边 512、2 倍到 640 | 6.44 / 14.49 秒 | 13.88 / 15.38 GiB |
| FLUX.1 Schnell Q4 | 512 方图文生图、图生图 | 19.20 / 9.76 秒 | 11.56 / 11.43 GiB |
| FLUX.1 Schnell Q4 | 生成概念热图、分析已有图像 | 26.99 / 18.82 秒 | 15.57 / 10.83 GiB |

16 条工作流共启动 17 个推理进程，观察结束时全部退出，未遗留任务目录。**SeedVR2 建议先试短边 512**。同一输入放大到 640 时整机新增换出 1.23 GiB，512 这次为 0。Schnell 生成模式的 `cat` 热图覆盖猫脸，分析相机铺原图时最亮处却在修理师脸上。热图适合观察注意力，不能当作分割蒙版。

[逐项数据与 RGB 摘要](docs/benchmarks/m5-20261219.csv) · [实测画布和复现步骤](docs/WORKFLOWS.zh-CN.md) · [全部验证记录](VALIDATION.md)

### Klein 4B Q8 回归

固定[雨夜相机铺提示词](docs/benchmarks/camera-shop.txt)，种子依次为 `491723`、`2806154`、`8371092`。1024 × 1024、4 步、guidance 1.0、`flow_match_euler_discrete`，不挂 LoRA。各组连续跑三张，组内不冷却。

2026-12-20 做了两轮交叉对照，第一轮先跑 v0.1.0，第二轮先跑 v0.2.0-rc.1。v0.2.0 与 RC.1 使用相同的推理代码。**RC.1 的 6 张平均 24.46 秒，v0.1.0 平均 23.67 秒。12 张均与对应历史图的 RGB 像素完全一致。**

| 执行顺序 | 三张耗时（秒） | 均值（秒） | 树峰值 GiB | 宿主开始 → 完成后 60 秒 MiB | 整机换出增量 MiB |
| --- | --- | ---: | ---: | ---: | ---: |
| A1 · v0.1.0 | 23.81 / 26.82 / 28.65 | 26.43 | 7.831 | 393.7 → 439.7 | 0 |
| B1 · v0.2.0-rc.1 | 23.65 / 25.19 / 26.43 | 25.09 | 7.835 | 394.9 → 440.9 | 0 |
| B2 · v0.2.0-rc.1 | 22.51 / 24.75 / 24.23 | 23.83 | 7.873 | 394.9 → 441.4 | 0 |
| A2 · v0.1.0 | 19.24 / 20.76 / 22.75 | 20.92 | 7.850 | 393.5 → 439.4 | 0 |

RC.1 第三张比首张平均多用 2.25 秒，其中约 2.05 秒发生在四步采样期间。RC.1 相对 v0.1.0 的平均耗时，第一轮为 -5.05%，第二轮为 +13.95%。两轮方向相反，且种子顺序固定，前一晚单轮开发版慢 12.33% 的结果不能视为稳定的版本差距。四组均无残留子进程和任务目录。

[逐张计时与 RGB 哈希](docs/benchmarks/klein-20261220.csv) · [各组环境及释放记录](docs/benchmarks/klein-groups-20261220.csv) · [分段测量、缺测说明和历史对照](VALIDATION.md)

## 早期版本与其他插件的对照

早期对照使用开发版。v0.1.0 正式版与其 RC.1 的运行代码相同，当时的 RC.1 另做了文生图和单图编辑实测。测试机配备 32 GiB 统一内存。这一节的两款插件均使用 Klein 4B Q8，1024 × 1024，原生 4 步，guidance 1.0，`flow_match_euler_discrete`。对照插件为 FLUX.2 Klein MLX (Apple Silicon) 0.1.0，下文简称 Klein MLX。表中内存峰值取同一时刻执行进程与子进程物理占用之和的最大值。

### 挂载 LoRA 的首张表现

两边都挂载 Ars Niji，强度 1.0，使用同一条[「雨中等电车」提示词](VALIDATION.md#挂载-lora-的首张)和种子 20261218。Runner 的内存峰值低 **14.62 GiB（约 64%）**，记录到的首张耗时短约 **10.44 秒**。

| 插件 | 首张耗时 | 内存峰值 | 首张期间整机新增换出 |
|---|---:|---:|---:|
| Klein MLX · 合并权重 | 36.02 秒 | 22.93 GiB | 6.94 GiB |
| **Runner · 动态挂载** | **约 25.58 秒** | **8.31 GiB** | **0** |

Klein MLX 计时覆盖模型加载、LoRA 合并、生成和保存。Runner 取桌面端动态 LoRA 子进程的估算用时。Klein MLX 生成第二张时，测试工具因内存压力持续偏高、换出快速增加而中止任务。**两边计时范围不同，仅首张可供参考。**

### Runner 动态挂载的开销

在同一个 [Runner 桌面工作流](VALIDATION.md#runner-桌面端双分支)中生成「雨中等电车」，无 LoRA 的子进程用时约 25.21 秒，动态挂载 Ars Niji 1.0 约 25.58 秒。两条分支共用提示词和种子。

另有 [5 组冷机对照](VALIDATION.md#2026-12-18-runner-冷机单图)。与同题无 LoRA 相比，挂载后生成子进程的内存峰值增加 **6.5–87.7 MiB**，中位数为 **51.8 MiB**。这 10 次生成均未观察到整机新增换出。

### 不挂 LoRA，连续生成三张

使用同一条[「雨夜相机铺」提示词](docs/benchmarks/camera-shop.txt)，依次使用三个固定种子。计时均从工作流开始执行到保存返回。第三张完成后保持执行进程运行 60 秒，全程不手动清缓存。

| 插件 | 平均每张 | 内存峰值 | 60 秒后占用 | 整机新增换出 |
|---|---:|---:|---:|---:|
| Klein MLX | 25.79 秒 | 15.12 GiB | 15.08 GiB | 4.61 GiB |
| Runner 首轮 | 39.23 秒 | 7.87 GiB | **0.43 GiB** | **0** |
| Runner 复测 | 25.92 秒 | 7.85 GiB | **0.43 GiB** | **0** |
| **Runner v0.1.0-rc.1** | **25.58 秒** | **7.85 GiB** | **0.43 GiB** | **0** |

三轮 Runner 的内存峰值均比 Klein MLX 低约 **48%**，九个生成进程全部退出。RC.1 结束 60 秒后仅比起点多 **40.9 MiB**。每张图的解码 RGB 均与 Klein MLX 对应种子的结果一致。RC.1 运行时 Time Machine 正在备份。无 LoRA 时未观察到稳定的速度优势。

下图展示早期对照。无 LoRA 组的换出统计包含 60 秒观察期。整机新增换出也受其他应用影响。

![两组实测的内存曲线。挂载 LoRA 时首张峰值为 22.93 和 8.31 GiB。无 LoRA 时 Runner 每张结束后都回落，Klein MLX 仍保留模型。](docs/benchmarks/memory.png)

[逐张数据、桌面端有无 LoRA 对照与测量方法](VALIDATION.md#2026-12-19-文生图对照)

### 单图编辑

用[工作流 03](example_workflows/03%20Edit%20One%20Image.json)把绿色台灯改成红色，从执行到保存用了 **58.57 秒**，进程合计峰值 **8.19 GiB**，整机新增换出为零。这次单图编辑比上面的三次文生图更耗时。输入和任务不同，不能用一个案例推算其他编辑任务的耗时。

## 潮汐天文台的领航员

[06 工作流](example_workflows/06%20LoRA%20-%20Observatory%20Navigator.json) · [06 应用](extras/apps/06%20LoRA%20-%20Observatory%20Navigator.app.json) · [API 图](extras/api/06.json)

默认提示词只写人物、物件和地点。

> A woman holds an astrolabe on the balcony of a seaside observatory.

一位女士在海边天文台的阳台上拿着星盘。两次生成读取同一个文本节点。左图使用原模型，右图挂载 RebelMidjourney 0.4。两边默认均为 1024 × 1024、种子 20261217、4 步、guidance 1.0 和 `flow_match_euler_discrete`。没有额外触发词或预存底图。应用只开放共用提示词、LoRA 文件和强度。手动编辑工作流时请保持两个生成节点的尺寸、步数和种子一致。

观察模型自行选择的画风、光线、配色和取景，再对照人物、衣料、星盘与背景细节。改变提示词后，应在同一条提示词下比较左右图，避免把两条提示词之间的差异归给 LoRA。

## 运行机制与限制

- 每次生成用当前 Python 的独立进程调用 mflux 原生入口，任务参数和输入图保存在独立临时目录。主进程只处理配置与图像。默认启用 Hugging Face 和 Transformers 离线模式并拦截 Python 网络连接，不提供下载功能。请只使用可信本地权重。
- 在构造模型前将 MLX 空闲缓存上限设为 2,500,000,000 字节（2.5 GB）。这个值只限制可复用的空闲缓存，推理时还需要内存存放模型和中间结果。沿用原生单图 MemorySaver，不启用 low-ram、实时解码或额外精度选项。固定种子再次排队也会重算。
- 一个后端进程内串行推理，多个独立实例之间没有全局锁。约每 0.1 秒检查中断。取消时先终止进程组，超时再强制结束并等待回收。进度读取原生 tqdm，格式变化时可能只显示启动和结束。异常退出或缺少输出时先核对模型分片、LoRA 兼容性及依赖版本。临时日志随任务清除。系统强杀宿主时无法保证清理。
- 如果 Manager 详情页显示 **No nodes found**，先在本机节点搜索中检查 `mflux Runner`。市场列表依赖版本元数据和搜索索引。前端 1.61.21 可能取消首次查询，可以切换到其他包再回来。本机也搜不到时，再检查启动日志。
- **仅支持 Apple Silicon Mac。** 前端 1.61.21 可能在兼容的 Mac 上误报 Apple Metal 冲突。Runner 保留 macOS 分类，暂时移除 GPU 分类。其他平台也可能看不到安装警告。请用启动 ComfyUI 的 Python 运行 `python -I -B runtime.py`，核对架构和依赖。此检查不加载权重，也不判断具体任务能否装进内存。
- [M5 列](docs/MODELS.md)只标出实测的模型、任务和量化规格。自动姿态与深度提取、两个不同的 LoRA 叠加、Fill、Redux、虚拟试衣等仍待实测。每个输入只接受单张图。
- [进程、临时文件和离线边界](SECURITY.md) · [验证记录及复现方法](VALIDATION.md)

## 致谢与许可

依托 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)、[mflux](https://github.com/mflux-community/mflux) 和 [MLX](https://github.com/ml-explore/mlx)。[AnyModel PR #9](https://github.com/fxd0h/ComfyUI-mflux-AnyModel/pull/9) 仅作生命周期设计参考，未引入其代码。原创代码和文档采用 [MIT 许可](LICENSE)。模型、LoRA、宿主软件和相关作品各自适用原有条款。
