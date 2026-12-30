# Runner 架构与模型接入

每个模型系列在 [engine/families](../engine/families) 维护一份定义。模型负责声明能执行哪些任务，任务负责输入约束和参数，节点负责 ComfyUI 交互。宿主与子进程各自读取同一套随包定义。只有子进程加载推理库。

[模型与任务表](MODELS.md)由注册表生成。mflux 0.24.0 的 52 个配置中，Krea 2 Depth 在原有 Turbo 权重上叠加独立控制文件，另有不属于这 52 个配置的 Depth Pro。模型选择器共定义 51 个主模型键和 1 个深度估计键。40 个图像命令加 `mflux-save-depth`，按底模与任务展开为 72 种组合。

## 改动从哪里开始

| 需求 | 主要改动 | 现有示例 |
|---|---|---|
| 已接入系列的新规格 | 在该系列文件中加入一个 `Model` 并纳入本文件的 `MODELS` | [Klein 4B 与 9B 共用命令](../engine/families/klein.py) |
| 新系列，沿用已有任务 | 新建系列文件，在[内置系列列表](../engine/families/__init__.py)显式注册，将文件加入[打包清单](../scripts/check_release.py)的 `RUNTIME` | [Z-Image Turbo](../engine/families/z_image.py) |
| 导出布局不同 | 配置 [IndexedExport](../engine/exports.py) 的分量、必需文件、量化规格或查找函数 | [Krea 2 的两种目录布局](../engine/families/krea2.py) |
| 新任务，输入或结果不同 | 在 [engine/tasks](../engine/tasks) 实现 `Command` 接口，声明支持的系列。需要新端口时在 [comfy_nodes](../comfy_nodes) 定义节点并在[扩展入口](../__init__.py)注册 | [有序参考图编辑](../engine/tasks/edit.py)及[无提示词的超分任务](../engine/tasks/upscale.py) |

所有新增运行文件都要通过打包清单审核。新增节点还要更新[节点清单](../node_list.json)、示例、模型表生成脚本与前端测试。每个节点直接继承 `io.ComfyNode`，在自己的 `define_schema` 里声明字面量 ID 和显示名，见 [Manager 静态扫描与市场提取](REGISTRY.md)。仅增加模型规格时，主进程的调度、进度、取消和临时文件逻辑可以保持原样。

## 一次任务如何运行

1. [加载节点](../comfy_nodes/loaders.py)从 [catalog](../engine/catalog.py) 查询本地目录。先解析 ComfyUI 的可信根目录，再按名称选择。刷新菜单时先核对路径，再读取身份和精度。选中模型后检查整个导出目录的链接、分片、索引与必需文件。节点间只传不可变的路径、模型 ID、量化位数和有序 LoRA 列表。
2. [任务节点](../comfy_nodes/execution.py)显式声明参数，按任务的 `_OPTIONS` 校验字段，再调用 [Registry.plan](../engine/registry.py) 校验量化、图像数量、尺寸、LoRA 能力与自动步数。新增任务时同时声明允许的选项。模型、适配器、目录与输入图路径由宿主提供。提交前核对当前目录与加载器选择，检查[本地辅助权重](../engine/assets.py)。需要时保留 RGBA，单通道遮罩与原图分开存放。
3. [runner.py](../runner.py)按实例串行调度，在私有临时目录写入 `job.json` 和编号输入图。子进程固定执行 `python -I -B worker.py`。工作流不能指定脚本、模块、命令或额外参数。[任务读取函数](../engine/__init__.py)复核所选根目录、模型身份、量化和 LoRA 路径，拒绝重定向的任务文件与输入图。Runner 自己打开的索引、清单与 Z-Image 文件头使用[防跟随链接的读取函数](../engine/paths.py)。
4. [worker.py](../worker.py)从自身目录加载固定的 `engine` 包。子进程再次校验任务，在一次性目录内设置已登记的本地文件别名。按注册的函数选择 CLI 入口。先设置 2,500,000,000 字节的 MLX 空闲缓存上限，再加载相应 mflux 命令。默认离线，保持动态 LoRA、单图 MemorySaver 和关闭实时解码预览。
5. 子进程输出临时 PNG。宿主回收进程组，复制像素并清理临时目录。传输层保留原始通道。基础节点继续返回 RGB `IMAGE`。高级生成、编辑及 Qwen 控制可额外返回反向透明度 `MASK`。双幅构图返回右半幅与完整画布。概念节点返回主图和热图。双输出文件名在 `runner._SECONDARY` 中静态指定，任意一个缺失都算任务失败。

[Python 隔离模式](https://docs.python.org/3.11/using/cmdline.html#cmdoption-I)会排除脚本目录。固定包路径允许子进程复用注册表，同时保持 `sys.path` 不变。模型目录只用于查找数据，避免自动导入目录中的代码。节点注册沿用 [ComfyUI V3 官方示例](https://github.com/Comfy-Org/ComfyUI/blob/master/custom_nodes/example_node.py.example)。

## 何时需要专用适配

- 通用生成与编辑尽量交给原生命令。只有 CLI 会丢失本地路径、追加远端模型、强制合并 LoRA 或忽略参数时，才在任务中声明 `invoke`，继续用 mflux 的解析器、模型 API 和回调。例如 [Kontext 与 In-Context](../engine/tasks/references.py)、[Z-Image Union](../engine/tasks/union.py)。
- [Depth](../engine/tasks/depth.py) 区分直接传入深度图和按原图估计深度两种路径，前者避免加载多余模型。[Lens](../engine/families/lens.py) 在私有目录内创建两个固定别名，分别对应本地编码器与 VAE。辅助权重不会作为工作流路径传入。
- 模型选择、LoRA、参考图和控制图节点只组合配置或张量。生成任务一次只持有一个子进程。若要增加现有模型的其他量化位数，先确认导出索引和实际加载器都支持。标注真实权重验证范围。新选项应有范围检查和拒绝无效组合的测试。

## 接入同类模型

以 [Z-Image Turbo](../engine/families/z_image.py) 为例，系列模块里的 `_generate` 函数延迟导入固定 CLI。下面的定义让生成命令省略该模型不使用的 guidance 参数。

```python
TURBO = Model(
    key="z-image-turbo",
    label="Z-Image Turbo",
    pattern=r"z-?image-?turbo",
    steps=9,
    commands=(Generate("mflux-generate-z-image-turbo", _generate, guidance=None, allow_guidance=False),),
)
MODELS = (TURBO,)
```

- `key` 使用 mflux 的规范 ID。目录别名先转为小写，分隔符统一为短横线。移除导出后缀后按完整名称匹配。重名、目录与清单冲突、未声明的特殊变体均拒绝加载。不要依赖注册先后选择模型。
- `steps` 只作用于允许自动步数的任务。显式步数不应被替换。按实际能力设置 `guidance`、`scheduler`、`img2img`、`dynamic_lora` 和 `size_multiple`。只支持文生图的模型应设置 `img2img=False`。不兼容动态 LoRA 时明确拒绝，避免自动合并权重。
- `IndexedExport` 默认检查 Q3、Q4、Q5、Q6、Q8 及三个分量。其他布局先在系列内描述差异。维持目录、清单和权重索引的精度一致性检查。
- 遇到超分等无提示词任务，可以实现独立的 `validate` 与 `arguments`。前者核验输入并返回进度总步数，后者只构建固定选项。入口函数只在子进程内调用。不同的结果类型需要单独测试输入、输出和清理方式。

## 验证与兼容

[扩展测试](../tests/test_registry.py)用只接受 Q4、没有 VAE 的测试模型验证新增系列和变体，也验证无提示词的测试任务。两个示例均未注册到正式列表。[原生命令检查](../tests/test_matrix.py)对照 mflux 的配置表和命令发现结果，使用原生解析器和替身模型，检查构造函数签名、任务参数、回调和输出调用。[目录测试](../tests/test_native_exports.py)用不同标记值逐个写入并回读各组件，检查离线加载路径。未安装 mflux 时自动跳过原生检查。

```sh
python -B -m unittest discover -s tests -p test_registry.py -v
python -B -m unittest discover -s tests -p test_matrix.py -v
python -B -m scripts.model_matrix --check
python -B -m unittest discover -s tests -p test_worker_bootstrap.py -v
python -B -m unittest discover -s tests -v
```

按[贡献指南](../CONTRIBUTING.md)完成隔离执行和前端回归。原有五个节点的 ID、输入顺序、默认值和 `MFLUX_RUNNER_Q8` 插口需要保持兼容。修改私有任务协议后，部署时整体替换包并重启加载，避免新旧文件混用。

验证时分别记录目录结构、原生解析、隔离执行和真机推理。测试替身可以验证调用路径与参数。画质、速度、峰值内存和特定 LoRA 兼容性需要匹配权重实测，见[验证记录](../VALIDATION.md)。
