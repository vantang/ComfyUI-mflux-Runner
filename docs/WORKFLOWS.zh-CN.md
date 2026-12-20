# 多模型与专业工作流

[模型与任务表](MODELS.md) · [安装与基础工作流](../README.zh-CN.md) · [English](WORKFLOWS.md)

**适用版本**　这些节点和示例适用于 v0.2.0。上一版 v0.1.0 的 4 个节点适用于 Klein 4B Q8。先查[模型表的 M5 列](MODELS.md)，再按[实测示例](#m5-实测示例)复现。其余组合只做了离线验证，使用前请核对许可和内存。

## 从模型开始

1. 在[模型与任务表](MODELS.md)里选任务和底模。将完整导出放到 `models/mlx/` 的一级子目录。目录名可用表里的模型键加量化位数，如 `qwen-image-2.1-mflux-q4`。保留原有 `mflux_model.json`、配置、分词器、索引、分片和其他配套文件。
2. 刷新模型列表，从 `mflux Runner` 分类添加 **Local Model · mflux**。它只传配置。需要 LoRA 时串联 **Dynamic LoRA**，按从前到后的顺序应用。换底模先选 `[none]`。LoRA 要与底模、任务及变体匹配。Z-Image 中含 `.diff` 或 `.diff_b` 直接增量的权重需要合并，Runner 会拒绝加载。
3. 将 `pipeline` 接到任务节点。一般文生图选 **Generate · Advanced**。模型支持图生图时接入一张 `image`。有明确编辑指令时选 **Edit · References & Mask**，接入原图及按需追加的参考图。每个端口接单图，多个参考图按顺序串联。
4. 将 `IMAGE` 接到预览或保存。提供 `MASK` 输出的节点返回反向透明度，值 1 表示透明。用 **Join Image with Alpha** 合回 RGBA，示例 03 展示了接法。没有透明通道时返回全零遮罩。

多数导出使用 mflux 分片格式，量化位数取自权重索引，支持 Q3、Q4、Q5、Q6、Q8。目录名不能转换精度。保留实际导出的全套文件，仅有文件名匹配不能确认权重能用。GGUF 和任意单文件检查点不在支持范围内。

## 17 个可拖入画布的例子

以下编号属于 [extras/advanced](../extras/advanced)。基础版的 01–09 在另一个目录。打开后，先换成本机的模型、输入图和所需 LoRA。文件名是占位示例。使用遮罩时在 Load Image 的遮罩编辑器中涂出需修改的区域。遮罩与原图等大，白色代表修改。示例固定种子，输出只接预览，保存时另接原生 Save Image。

| 画布 | 要点 |
| --- | --- |
| [01 Anima](../extras/advanced/01%20Anima%20-%20Guidance.json) | 用引导和负面提示词控制生成。切换到没有负面分支的模型时清空负面词。 |
| [02 Qwen 2.1 编辑](../extras/advanced/02%20Qwen%202.1%20-%20Mask%20and%20Reference.json) | 原图接 `image`，第二张通过 **Reference · Append** 接入。遮罩只作用于第一张。 |
| [03 FIBO 去背](../extras/advanced/03%20FIBO%20-%20Remove%20Background.json) | 选择 `fibo-edit-rmbg`，留空提示词使用原生去背指令。查看合并透明度后的预览。 |
| [04 FLUX.1 Fill](../extras/advanced/04%20FLUX.1%20-%20Fill.json) | 选 `dev-fill`，涂白需重绘的部分。基础工作流 05 的白色区域用于保护，含义不同。 |
| [05 Redux](../extras/advanced/05%20FLUX.1%20-%20Redux.json) | 在各个 **Reference · Append** 上设置 `redux_strength`。下一张的 `previous` 接前一张，可串联 1–10 张。 |
| [06 In-Context](../extras/advanced/06%20FLUX.1%20-%20In%20Context.json) | `dev` 与本地专用 LoRA 配合，参考图在左，目标在右。 |
| [07 IC-Edit](../extras/advanced/07%20FLUX.1%20-%20IC%20Edit.json) | `dev-fill` 需要本地 IC-Edit LoRA。06–08 的宽高按单幅设置，同时返回右图与完整画布。 |
| [08 CatVTON](../extras/advanced/08%20CatVTON%20-%20Try%20On.json) | 分别接人物、人物服装区域的遮罩和衣物。导出需已包含专用训练权重。普通 Fill 更名无效。 |
| [09 SeedVR2](../extras/advanced/09%20SeedVR2%20-%20Upscale.json) | 3B / 7B。选 2 倍、3 倍或目标短边。倍率模式短边向下对齐到 16，限制为对齐后每边 ≤4096 且总像素 ≤8,388,608。无需提示词，不接 LoRA。 |
| [10 FLUX.1 Canny](../extras/advanced/10%20FLUX.1%20-%20Canny.json) | 使用 Dev 或 Schnell 的 Canny 导出，`control_image` 接普通 RGB，交给原生预处理器提取边缘。 |
| [11 Qwen 2.1 Union](../extras/advanced/11%20Qwen%202.1%20-%20Control%20and%20Inpaint.json) | 可单接控制图、成对接原图与遮罩，或三者都接。没有控制图时强度保持 1。 |
| [12 Depth Pro 与 Krea 2](../extras/advanced/12%20Depth%20Pro%20-%20Krea%202.json) | 独立预览深度图并复用。已有近白远黑的深度图可直接接 `depth map`。`source image` 模式会调用本地 Depth Pro。 |
| [13 引导放大](../extras/advanced/13%20FLUX.1%20-%20Guided%20Upscale.json) | 选 `dev-controlnet-upscaler`，用目标宽高和提示词引导细节。 |
| [14 Z-Image Turbo Union](../extras/advanced/14%20Z-Image%20-%20Union.json) | 串联 1–10 个 **Control Image · Append**，每张选择 `canny`、`mlsd`、`depth`、`hed` 或 `pose` 及权重。生成节点另设整体强度。 |
| [15 概念注意力](../extras/advanced/15%20FLUX.1%20-%20Concept%20Attention.json) | Dev / Schnell / Krea Dev。`analyze` 需要原图，`generate` 可接起始图。分别输出图像和热图。层索引 0–18，留空用 15–18。时间步按跳步后实际采样序列从 0 计，留空全选。 |
| [16 Z-Image 预制姿态图](../extras/advanced/16%20Z-Image%20-%20Pose%20Map.json) | 选 `pose_map`，接入黑底彩色人体骨架。观察两臂的方向和双脚位置。 |
| [17 Z-Image 预制深度图](../extras/advanced/17%20Z-Image%20-%20Depth%20Map.json) | 选 `depth_map`，接入近白远黑的灰度图。观察球、圆柱与拱门的遮挡关系。 |

### 使用预制控制图

把 [extras/maps/Runner](../extras/maps/Runner) 中的两张 PNG 放到 ComfyUI 的 `input/Runner/`，也可在 **Load Image** 分别上传。16 的骨架由手工标注的关节坐标绘制，17 的深度来自几何场景。两张图都可以替换。建议按输出宽高比准备 RGB 图像，尺寸不一致时会缩放到目标画幅。

两个 `_map` 选项直接使用给定条件图，无需 OpenPose 或 Depth Pro。若输入原照片并需要自动提取，请改选 `pose` 或 `depth` 并准备下方对应的权重。每个输入可单独选类型和权重，最终强度为该权重乘以 Union 节点的整体强度。控制图会影响构图，不能保证每个关节或轮廓精确重合。

## 切换模型时检查什么

- **步数与引导**　高级节点常用 `steps = 0` 和 `guidance = -1`，按模型取值。常规尺寸是 64–2048 且按 16 对齐。手动步数上限 150，部分模型限制更严格。Iris 3B Turbo 固定 4 步，Base 默认 100 步。Ideogram 4 从 256 起，使用 12、20 或 48 步预设，默认 20。Krea 2 Raw 是训练用配置，实验入口要求手动给步数和引导值，尚无推荐实测参数。
- **编辑**　参考图总数包含原图。Klein 最多 2 张，FLUX.3 与 Qwen 最多 10 张，FIBO 2 最多 5 张，FIBO 2 接遮罩时只接原图。其他单图限制见模型表。编辑时 `redux_strength` 保持 1，`denoise` 仅适用于 Kontext 和 Qwen 2.1。用普通 RGB 输入，Qwen 2.1 Edit 也能接 RGBA。
- **Qwen 2.1**　宽高按 32 对齐，至少 2 步。Turbo 引导固定 1。普通版文生图使用大于 1 的引导时须给负面词。编辑时用 `auto_mask` 写对象名或接显式遮罩，二选一。`reference_resolution` 指每张参考图的像素预算平方根，0 使用原生 1024，其他值按 32 对齐，不改变输出宽高。
- **FIBO**　普通文本会包装成 `short_description` 或 `edit_instruction`，无需自动扩写模型。FIBO 2 还接受内联结构化提示词，如 `{"short_description":"A shop sign","text_render":[{"text":"OPEN"}]}`，保留原生文字图像条件。
- **深度控制**　FLUX.1 选 `dev-depth` 并保持强度 1。Krea 2 使用 Turbo 主模型和独立控制文件。将强度设为 0 依然可能有深度条件。无控制的对照请改接普通生成节点。

## 特殊文件

配套权重放在所选模型所在的同一个 `mlx` 根目录。缺少时会提示文件名。仅使用来源可信、许可合适的文件，尤其是 `.pt` 和 `.pth`，详见[安全说明](../SECURITY.md)。

| 用途 | 相对 `models/mlx` 的路径 |
| --- | --- |
| 深度估计与 Union 的 depth | `depth-pro/depth_pro.pt` |
| Krea 2 Depth | `controlnet/krea-2-depth.safetensors` |
| Union 的 HED 与姿态 | `annotators/ControlNetHED.pth`、`annotators/body_pose_model.pth` |
| Lens Turbo | `lens-turbo/diffusion_models/lens_turbo_bf16.safetensors`，同目录树下 `encoder/` 放 GPT-OSS 20B MXFP4-Q8 的配置、分词器和权重，`vae/` 放 Klein 4B VAE |
| Ideogram 4 | 除量化分片外可用原生 FP8 索引导出，保留 `unconditional_transformer/` |

显式提供深度图给 **Depth Control** 时不需要 Depth Pro。Z-Image 的 `depth` 类型会对输入重新估计深度。Iris 不要求 VAE。其他组件、分词器和配置文件见[分片目录表](MODELS.md#indexed-exports--分片目录)。

## M5 实测示例

以下示例使用种子 `2806154`，每项都从本地导出启动新进程。16、17 直接使用上面的工作流，09、14、15 则按下文调整。截图来自离线 ComfyUI 前端，预览载入实测 PNG。测量范围和分项数据见[验证记录](../VALIDATION.md)与 [CSV](benchmarks/m5-20261219.csv)。

### 16、17 · 预制控制图

选择 `z-image-turbo-controlnet-union-2.1-mflux-q4`。保持 640 × 640、原生 8 步、控制图权重 1、整体强度 0.9。骨架保留了两臂的不对称方向，右膝弯曲有偏差。深度图保留了左球、右柱与后方拱门的位置，圆柱顶部出现了开口。这两例都没有加载估计器。

![预制姿态图和红衣舞者的实测输出](benchmarks/m5-pose.png)

![灰度深度图与金属球、圆柱、拱门的实测输出](benchmarks/m5-depth.png)

### 14 · 同题比较边缘控制

用 Klein 4B Q8、[相机铺提示词](benchmarks/camera-shop.txt)、1024 方图、4 步、guidance 1.0 和上述种子生成源图，不加 LoRA。此处及后面的放大和概念分析共用这张图。14 改用上述 Union 模型，尺寸、步数、整体强度与 16 相同。手动换成这一条提示词。

> A hand-printed illustration of an adult woman in a blue apron repairing a vintage camera at a wooden desk, a green desk lamp and a ginger cat, a yellow tram outside the rainy window. Navy ink outlines, flat blocks of warm ochre, vermilion and teal on ivory paper.

只接一个 **Control Image · Append** 时分别用 `canny`、`mlsd`、`hed`，权重为 1。HED 另需本地标注器。双控制把同一图接到两个节点，分别用 Canny 0.65 和 MLSD 0.35，按顺序串联。观察窗框、台灯和猫背。招牌文字在四次生成中都不可靠。

### 09 · 小图放大

在 09 中改选 `seedvr2-3b-mflux-q8`。用原生 **ImageScale** 的 `area` 将相机铺缩至 320 × 320，关闭裁切。将缩小后的图同时接到预览与 **SeedVR2 · Upscale**。保持 `softness = 0`。用 `short edge` 和 512 得到下图。另测 `2x` 得到 640 × 640，整机新增换出约 1.23 GiB。原计划的 736 未执行。

![同一张 320 输入和指定短边 512 的 SeedVR2 输出](benchmarks/m5-resize.png)

### 15 · 生成与分析概念热图

将模板中的 Dev 改为 `schnell-mflux-q4`。两种模式都用 512 × 512、原生 4 步、`concept = cat`、`layers = 15,16,17,18`，时间步留空。保持模型默认引导值。接两个预览，分别查看图像和热图。

**生成**　断开输入图，选 `generate`，使用下方提示词。与普通文生图相比，本次两个图像输出的 RGB 完全一致，热图最亮的区域在猫脸。

> Color photograph of a ginger cat lying on the left side of a wooden counter. A silver vintage film camera on the right. A deep blue wall behind them. Warm window light.

![生成的猫与相机照片、cat 热图](benchmarks/m5-concept.png)

**分析**　接入原始相机铺照片，选 `analyze` 和下方提示词。图像端口输出经过编码、去噪与解码的重建图。热图右下角对猫有响应，最亮位置却在修理师的脸上。需要准确轮廓时请单独准备遮罩。

> An adult woman with glasses in a blue apron repairing a silver vintage film camera in a small workshop. A ginger cat sits on the right side of her desk. A green desk lamp, a rainy window and a yellow tram.

![分析相机铺原图，cat 热图的最亮区域偏向修理师](benchmarks/m5-inspect.png)
