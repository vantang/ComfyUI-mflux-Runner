# Manager 硬件兼容性、节点列表与 Registry 提取

## Apple Metal 分类的临时调整与恢复

v0.2.0 沿用 RC.2 的设置，在 [pyproject.toml](../pyproject.toml) 中保留 `Operating System :: MacOS`，暂时移除 `Environment :: GPU :: Apple Metal`。市场简介首句写明需要 Apple Silicon Mac 和原生 arm64 Python。[运行时检查](../runtime.py)与 RC.1 一致，仍在加载权重前拒绝不支持的架构和系统。

本机 comfy-cli-slim 1.29.0.post6 识别 `MacOS`，会忽略 `macOS`。前端 1.61.21 恰好只识别后一种大小写。保留发布工具支持的写法，避免发布时丢失系统分类。临时方案下，Windows 和 Linux 用户也可能看不到安装警告。

| 离线检查 | RC.1 | RC.2 |
| --- | --- | --- |
| 包和版本的 `supported_os` | `["MacOS"]` | `["MacOS"]` |
| 包和版本的 `supported_accelerators` | `["GPU :: Apple Metal"]` | `[]` |
| macOS 首次检查 | CPU 冲突 | 无 GPU 警告 |
| 读取 MPS 设备后 | Metal 冲突 | 无 GPU 警告 |

**恢复步骤**

1. 上游发布修复后，按[贡献指南](../CONTRIBUTING.md)准备前端、Playwright 和隔离生成的节点定义。先运行常规测试，再运行 `node tests/manager.cjs "$STATIC" output/playwright/nodes.json --probe-metal`。后者只在离线测试中还原旧分类，前端 1.61.21 会报出原来的冲突。
2. 在新页面首次选中 Runner，随后切换到其他包再回来。待设备信息读取完成后再核对一次。在支持的 Mac 上，卡片和详情页都应能正常显示安装按钮，无 GPU 冲突。再用纯 CPU 和非 macOS 环境核对兼容性提示。仅修复设备初始化仍可能留下 `Metal` 与 `GPU :: Apple Metal` 的名称差异。
3. 验证通过后，将原分类加回 `pyproject.toml`，同步修改 `tests/test_publish.py`、`tests/manager.cjs` 的默认预期和安装说明。重新检查发布工具解析出的包与版本字段，随下一次获准的版本发布。上线后复核搜索索引和 Manager 面板。

此调整只针对设备匹配。版本审核、风险提示、节点索引和首次选择取消需要分别验证。已发布的 v0.1.0 不会随本地修改而变化。

## 如何区分

1. 本机运行时从 `comfy_entrypoint` 加载 V3 节点。隔离测试直接核对 ComfyUI 注册表与 `node_info` 的 ID 和显示名。无需安装模型。
2. [Manager 的源码扫描器](https://github.com/Comfy-Org/ComfyUI-Manager/blob/main/scanner.py#L929-L1024)从直接继承 `io.ComfyNode` 的类读取 `define_schema` 内的字面量 ID。它也[合并仓库根目录的 node_list.json 键名](https://github.com/Comfy-Org/ComfyUI-Manager/blob/main/scanner.py#L1540-L1591)。这个文件随包分发，不能使 Registry 自动重新提取旧版本。
3. 1.61.21 的 Manager 详情页优先取指定版本的节点定义，缺失时还能使用搜索索引中的节点名。两处都空会显示 “No nodes found”。此处的空列表不证明本机加载失败。硬件兼容性警告另见[迭代记录](ROADMAP.md)。

## 2026-12-19 19:33 UTC+8 只读复核

| 公开版本 | 版本状态 | comfy_node_extract_status |
| --- | --- | --- |
| [mflux-runner 0.1.0](https://api.comfy.org/versions?nodeId=mflux-runner) | Flagged | pending |
| [mediahub-cloud 0.1.0](https://api.comfy.org/versions?nodeId=mediahub-cloud) | Active | pending |

审核与提取是不同字段。仅凭 pending 无法判断服务器何时调度、是否尝试过或失败原因为何。参考 [registry-backend #185](https://github.com/Comfy-Org/registry-backend/issues/185) 和 [Manager #3044](https://github.com/Comfy-Org/ComfyUI-Manager/issues/3044)。

用 Manager 2.0.13 的 V3 提取函数单独解析发布源码，只得到两个正确 ID 和一个类名 `Generate`。发布版使用了条件 ID 和间接继承。首批重构又有一个加载器因间接继承而漏检。本地改用直接继承、独立 schema、固定 ID，共享实现放到辅助函数或非节点基类。保留纯 V3 注册。ComfyUI 0.49.2 的 `load_custom_node` 会优先处理旧式 `NODE_CLASS_MAPPINGS` 并跳过 V3 入口。

## 本地修复与前端复现

开发版的 20 个 ID 在三个位置逐项一致。分别是 Manager 扫描器的 V3 解析结果、根目录 [node_list.json](../node_list.json) 和 ComfyUI 0.49.2 的实际注册结果。扫描检查使用官方 `scanner.py` 中的 V3 解析函数（文件对象 `aff8e385474c8680d6524df42f6042ad70315113`）。不执行扫描器的仓库拉取、插件安装或远端写入。禁止宿主导入 mflux 和 MLX、清空模型列表后再加载，20 个节点的公开名称和插口仍然一致。

[Manager 浏览器测试](../tests/manager.cjs)在安装的前端 1.61.21 中打开实际的 Nodes Manager，所有请求由离线测试数据应答。测试用版本 0.0.0 只用于区分测试页面。每组开始时都核对画布已注册 20 个节点。

| 离线场景 | 右侧 NODES 面板结果 |
| --- | --- |
| 两处都没有节点数据 | 显示 No nodes found |
| 只有搜索索引的 `comfy_nodes` 名称 | 显示 20 个名称，没有插口预览 |
| 搜索索引为空，版本返回完整定义 | 显示 20 个节点预览，含高级编辑的 `reference_resolution` |
| 新页面首先选中目标包，模拟版本也提供完整定义 | 1.61.21 取消了首次读取，仍显示 No nodes found |

前三组先选另一个包再切换到目标包。最后一组从未选择状态直接进入单选。本地前端的 `ManagerDialog.vue` 用 `InfoPanelMultiItem` 显示空选择。该组件卸载时调用共享的 `getNodeDefs.cancel()`，会取消单选面板 `NodesTabPanel` 刚发起的读取。`useCachedRequest` 还可以把取消后得到的空结果放进缓存。通过模拟请求的取消事件、调用位置和两种选择顺序交叉核对。未修改前端、Manager、ComfyUI 或正式配置。

**控件预览。** 画布能为没有显式默认值的文本和下拉框使用空文本或第一个选项。前端 1.61.21 的 Manager 预览会把未声明的值显示为 `undefined`。使用同一套测试数据，补全默认值前有 18 个预览出现该占位词，补全后为 0。浏览器测试会在加载工作流前新建 20 个节点，核对实际控件和公开定义，另查预览中是否有缺失的值。这一显示问题和整个节点列表为空可以分别出现。

**如何判断。** 如果版本已经有节点定义，可以在全新页面中先选其他包，再切到目标包做对比。若版本和搜索索引都没有可用数据，选择顺序无效。前端行为可以独立复现，不能据此判定用户截图的唯一原因。要定位线上这一次，还需要对应版本和搜索结果的实际响应。

## 新增节点与复核

- 更新 `comfy_nodes`、扩展返回的节点列表和根目录 `node_list.json`。显示名用实际英文名称，键用原始节点 ID。
- 按 [贡献指南](../CONTRIBUTING.md) 运行单测、隔离加载和 `scripts/check_release.py`。打包检查只解析源码与清单。隔离测试逐项比较真实注册，跳过任何推理。`--inventory-out` 生成仅包含本插件 ID、显示名、分类与端口类型的脱敏清单。`--schema-out` 保留前端需要的完整测试定义。禁止提交本机全量对象信息、日志和模型列表。
- 待获准后，可在已有问题中请维护者核对具体版本的提取任务及搜索索引。线上验收要再查版本状态、指定版本的节点定义和 Manager 详情页。用已发布版本的节点集合比对，不能混入开发版 ID。无需为查原因重复发布。

## Registry 复核草稿（未发送）

> Could you check the node extraction job for publisher vantang, pack mflux-runner, version 0.1.0? The public versions API reports Flagged and extraction pending. Manager shows “No nodes found”. The published V3 extension registers RunnerKleinQ8, RunnerDynamicLoRA, RunnerGenerate and RunnerEdit. The last two share a conditional schema in this version. Could you confirm whether extraction is waiting on review, share any parser error, and re-run extraction and refresh the index when eligible? We have made the IDs static and added a Manager node list locally for a future version.

## 前端复核草稿（未发送）

> Manager 1.61.21 can cancel the first selected pack's node definitions. In a fresh offline browser context, provide an empty search name list and 20 valid version definitions for pack B. Open Manager and select B. The request is aborted and the panel shows “No nodes found”. In a fresh context select pack A first and then B. All 20 previews render with the same B fixtures. The shared getNodeDefs.cancel() in InfoPanelMultiItem's unmount hook aborts requests started by the incoming single-pack panel. Consider scoping cancellation to the originating request, keeping aborted results out of the cache and covering both selection orders in a regression test.
