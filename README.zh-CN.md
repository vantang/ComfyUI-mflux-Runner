# mflux Runner for Apple Silicon

[English](README.md) · [安装](#安装) · [工作流](#工作流) · [实测](#macbook-air-m5-实测) · [安全说明](SECURITY.md)

![mflux Runner，适用于 Apple Silicon 的 ComfyUI 节点包](assets/banner.png)

在 Apple Silicon Mac 上用 ComfyUI 运行本地 **FLUX.2 Klein 4B Q8**。四个 V3 节点支持文生图、图生图、单图或双参考图编辑，以及单个动态 LoRA。输出标准 `IMAGE`，可直接接预览、保存或拼图节点。

**每张图使用独立的 mflux 进程。** 模型和 LoRA 节点只传配置。任务结束时生成进程退出，释放其持有的模型和缓存。ComfyUI 可以保持打开，每张图会重新加载模型，有一定启动开销。

**[下载 macOS 版 v0.1.0](https://github.com/vantang/ComfyUI-mflux-Runner/releases/download/v0.1.0/ComfyUI-mflux-Runner-v0.1.0.zip)** · [发行说明与校验值](https://github.com/vantang/ComfyUI-mflux-Runner/releases/tag/v0.1.0) · Registry ID `mflux-runner`

## 看 LoRA 带来的变化

![ComfyUI 双分支工作流，左侧原模型，右侧动态挂载 Ars Niji 1.0](assets/workflow.png)

[08 蛛网仙姬工作流](example_workflows/08%20LoRA%20-%20Ars%20Niji%20Portrait.json) · [应用](extras/apps/08%20LoRA%20-%20Ars%20Niji%20Portrait.app.json) · [API 图](extras/api/08.json)

左右两侧读取同一条朴素人像提示词，均保留触发词 `ArsNijiStyle`。左图使用底模，右图动态挂载 [ArsMachina 的 Ars Niji Style / Klein4B](https://civitai.com/models/729510?modelVersionId=2734452)，强度 1.0。两边均为种子 20261218、1024 × 1024、4 步、guidance 1.0 和 `flow_match_euler_discrete`。两边的生成后控制均为固定，重复排队时种子保持一致。

截图在离线 ComfyUI 前端中打开工作流 08，预览节点载入此前实测的拼图。可以比较面部、发束、胸针和远山的细节。工作流本身会重新生成两侧图像，JSON 中没有预置底图或权重。

## 安装

需要 macOS、Apple Silicon、原生 arm64 Python 3.11 或更高版本、ComfyUI 0.49.2 或更高版本，以及完整的本地 mflux 模型。已验证组合为 M5 MacBook Air 32 GiB、Python 3.12.11、ComfyUI 0.49.2、前端 1.61.21、mflux 0.24.0、MLX 0.32.5。其他版本和内存容量仍需分别验证。

1. 将解压出的 `ComfyUI-mflux-Runner` 放到当前实例的 `custom_nodes` 下。确保目录内直接可见 `__init__.py` 和 `worker.py`，同一实例只保留一个启用的副本。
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

4. 把模型放在当前 ComfyUI 的模型根目录下。初次安装后重新启动该实例。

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

   使用蒸馏版 Klein 4B。三个权重目录均需包含 `model.safetensors.index.json` 及索引引用的所有分片，transformer 索引中的 `quantization_level` 应为 8。模型目录直接放在 `mlx` 下。LoRA 可选，支持子目录。

优先查找 ComfyUI 已登记的 `mlx` 和 `loras` 路径，其次为当前 `models` 根目录，最后兼容原有 `~/ComfyUI-Shared/models`。相同相对名称取先找到的文件。改动路径后请刷新列表并重新选择。

## 工作流

首次使用建议打开 [01 文生图](example_workflows/01%20Text%20to%20Image.json)，选中本地模型后排队，无需输入图或 LoRA，使用 ComfyUI 原生节点保存。

1. 在 `mflux Runner` 分类中选择 **Klein 4B · Local Q8**。需要 LoRA 时，把 **Klein · Dynamic LoRA** 串在模型与生成节点之间。原配置仍能直接接到另一条分支。
2. **Klein · Generate** 不接图时做文生图，接入 `image` 后做图生图。`image_strength` 越大保留的原图信息越多。**Klein · Edit** 的 `image` 为第一张图，`reference` 为可选的第二张参考图。
3. 每个输入只接一张 RGB 图。宽高需为 64 至 2048 之间的 16 的倍数，步数为 1 至 50。已实测文生图的常用配置为 1024 × 1024、4 步。大尺寸会增加内存需求。
4. 将 `IMAGE` 接到 Preview Image、Save Image 或 Image Stitch。06 和 08 默认预览拼图，需要落盘时在 Image Stitch 后接 Save Image。

可从 ComfyUI 的自定义节点模板中打开 8 个工作流，或把 [画布 JSON](example_workflows) 拖到画布上。[应用](extras/apps) 使用前端 1.61.21 的 linearData 格式。[API 图](extras/api) 提供给执行器使用。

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

图片输入示例引用 `input/Klein-Q8/workshop.png`。04 的第二张 `Klein-Q8/train.png` 是占位名，需上传或选择自己的图片。API 用户替换相应 LoadImage 的 image 值。仓库不分发输入图或权重。可在个人节点模板管理中导入 [Runner 模板集](extras/Runner-templates.json)，名称独立于旧模板。

## MacBook Air M5 实测

早期对照使用开发版。正式版与 RC.1 的运行代码相同，RC.1 另做了文生图和单图编辑实测。测试机配备 32 GiB 统一内存。两款插件均使用 Klein 4B Q8，1024 × 1024，原生 4 步，guidance 1.0，`flow_match_euler_discrete`。对照插件为 FLUX.2 Klein MLX (Apple Silicon) 0.1.0，下文简称 Klein MLX。表中内存峰值取同一时刻执行进程与子进程物理占用之和的最大值。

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
| **Runner RC.1** | **25.58 秒** | **7.85 GiB** | **0.43 GiB** | **0** |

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
- 文生图、动态 LoRA 和单图编辑已有实跑记录。图生图、双参考编辑和合成示例仅完成前端及模拟执行检查。首版不支持其他模型系列、多 LoRA 或批量输入。
- [进程、临时文件和离线边界](SECURITY.md) · [验证记录及复现方法](VALIDATION.md)

## 致谢与许可

依托 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)、[mflux](https://github.com/mflux-community/mflux) 和 [MLX](https://github.com/ml-explore/mlx)。[AnyModel PR #9](https://github.com/fxd0h/ComfyUI-mflux-AnyModel/pull/9) 仅作生命周期设计参考，未引入其代码。原创代码和文档采用 [MIT 许可](LICENSE)。模型、LoRA、宿主软件和相关作品各自适用原有条款。
