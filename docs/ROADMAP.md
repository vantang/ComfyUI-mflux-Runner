# Runner 本地迭代计划

2026-12-20 · 以 v0.1.0 为起点。本页记录本地开发和验收顺序，发布版本以 GitHub Release 为准。

## 1 · 旧工作流迁移

- [x] 核对仍在使用的工作流、应用、个人节点模板及引用图片，分别列出两个旧插件的依赖。保留独立旧图和历史对照。
- [x] 保留提示词、画幅、步数、种子、图生图强度、参考图顺序、保存前缀与应用输入输出。补齐 01 的可选 LoRA，保留 06 的基准图对照。新示例仍用同题双分支。
- [x] 在没有两个旧插件的环境验证节点、应用表单、模板和队列。遇到无法等价迁移的选项要报告并停止转换。
- [x] 备份原件，验证回退，再停用 `comfyui-mlx-vision` 与 `comfyui-flux2klein-mlx`。区分磁盘切换与重启生效。保留其他插件、模型及共享 Python 依赖。

## 2 · 多模型

- [x] 按模型系列和任务拆分，宿主与隔离进程共用显式注册表。用测试模型验证量化、无 VAE 布局和任务限制，保留五个节点的输入输出。新增系列与任务见[架构及接入指南](ARCHITECTURE.md)。
- [x] 接入 Krea 2 Turbo、Klein 4B / 9B 预量化规格与 Z-Image Turbo。保留 Klein 4B Q8 的节点 ID、接口和精度。增加按模型选择默认步数的 09 工作流与应用。
- [x] 完成参数、权重目录、串联 LoRA 参数与可用模式的离线检查。旧版 Krea 的分片布局和当前布局都已覆盖。见[验证记录](../VALIDATION.md)。
- [x] 对照 mflux 0.24.0 的配置与命令，分批接入常规生成、参考编辑、去背、重绘、试衣、深度、条件控制、超分及概念热图。见[模型与任务表](MODELS.md)及 [17 个工作流](WORKFLOWS.zh-CN.md)。
- [x] 支持 Z-Image Union 直接读取预制姿态图和深度图。用 Klein 4B Q8、Z-Image Turbo Union 2.1 Q4、SeedVR2 3B Q8 和 Schnell Q4 完成[首轮实测](../VALIDATION.md)，覆盖 7 个组合、图生图、双参考编辑和同文件 LoRA 串联。
- [x] 以 v0.2.0-rc.1 的运行代码对照 v0.1.0 完成[两轮反序回归](../VALIDATION.md)。12 张输出逐像素一致，四组均无新增换出、残留子进程或临时任务目录。
- [ ] 若需分离张次与种子效应，另做不同种子顺序的短组测试。继续评估 SeedVR2 输出尺寸与峰值的关系。
- [ ] 其余 65 个组合按许可、权重和内存预算分批验收，包括 Krea 2 Turbo、自动估计器和 FLUX.1 专业任务。另测两个不同的 LoRA 及其顺序。未授权时不额外获取权重。

按四层记录证据，分别是本地文件校验、原生参数解析、ComfyUI 隔离执行、实机推理。缺少权重时不自动下载，不把模拟执行列为实测。按模型记录首图时间、重复运行、峰值内存、释放、换出与取消结果。

## 3 · 待处理的市场兼容性问题

- [x] 修正开发版的 V3 静态识别，附带 `node_list.json`，在打包和隔离加载时交叉核对。详见[节点提取与复核](REGISTRY.md)。
- [x] 在前端 1.61.21 离线复现版本节点、索引名称及首次选择取消。保存独立测试与两份上游反馈草稿。
- [ ] 跟进已上架的 0.1.0 节点提取和索引。当前没有申请重提取，不能用本地检查结果替代市场验收。
- [x] 2026-12-19 18:35（北京时间）在两项本地开发及切换验收后复查。[前端问题 #15364](https://github.com/Comfy-Org/ComfyUI_frontend/issues/15364) 与 [修复 #15468](https://github.com/Comfy-Org/ComfyUI_frontend/pull/15468) 仍开放。主分支已在[检测时补读当前设备](https://github.com/Comfy-Org/ComfyUI_frontend/blob/main/src/platform/customNodes/manager/composables/useConflictDetection.ts#L558-L579)，仍按[加速器原值比较](https://github.com/Comfy-Org/ComfyUI_frontend/blob/main/src/platform/customNodes/manager/utils/systemCompatibility.ts#L73-L96)。
- [x] 2026-12-20 在 v0.2.0-rc.1 打包前复测本机前端 1.61.21。使用之前记录的 Registry 字段与模拟设备，重现了下述两种误报。候选版保留 macOS、Apple Metal 分类和原生 arm64 运行时检查。
- [x] 2026-12-20 本地 v0.2.0-rc.2 暂时移除 GPU 分类，保留 macOS 分类和原生 arm64 检查。市场简介首句明确硬件要求。离线验证了卡片与详情页的安装按钮。
- [ ] 上游更新后按[恢复步骤](REGISTRY.md)运行 `--probe-metal`。确认首次选中和设备信息就绪后都能识别 Apple Metal，并复测不受支持的平台，再恢复原分类。

2026-12-19 在前端 1.61.21 复现误报。新检测器可能显示 CPU，读取 MPS 后得到的 `Metal` 仍与市场的 `GPU :: Apple Metal` 不匹配。模拟去掉 GPU 分类时，前端因大小写差异[过滤掉了 `MacOS`](https://github.com/Comfy-Org/ComfyUI_frontend/blob/main/src/platform/customNodes/manager/utils/systemCompatibility.ts#L104-L124)，Windows 和 Linux 也收不到提醒。

复查时从新建检测器直接打开市场详情，同时验证原生 Apple Silicon、纯 CPU 和非 macOS 场景。版本人工审核、节点提取、Manager 收录和硬件误报分别跟踪。

## 后续候选

新模型实机验收先确认可信权重来源、许可、完整目录和可用内存。优先检查单图和取消回收，再测多参考、透明边缘、控制图强度和大尺寸。CatVTON 需核实专用训练权重，Krea 2 Raw 需另行确认训练配置的可用推理参数。SeedVR2 的输出像素限制不能保证内存够用。批量输入、分块策略和队列诊断留待后续评估。
