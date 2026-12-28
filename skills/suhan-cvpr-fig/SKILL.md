---
name: suhan-cvpr-fig
description: >-
  Suhan AI Team 驱动的 CVPR/ICLR/NeurIPS 等人工智能顶会论文主图（Framework Overview）与模块图（Module Diagram）闭环绘制技能。
  工作流由 Gemini 担任总指挥（Leader）深度研读用户提供的论文稿件与源码（PyTorch 模型/前向流/公式），
  根据当前论文的研究领域与图类型主动到 https://fig.lingyansci.com 检索 1–3 张同领域顶会参考图并提炼构图与视觉锚点，
  再基于 fig.lingyansci.com 顶会视觉语法设计结构化蓝图与英文提示词，指挥中转站（spacetimeai.cc）的
  GPT Image 2.5（默认 gpt-image-2.5-sunburst，可选 flare）绘制与多轮局部精修，再由 Gemini 逐项视觉质检；
  任一阻断缺陷不通过即自动触发 edit 精修或重画，直至达到顶会投稿水准；最后一轮 PNG 验收通过后，
  自动调度 GPT-6.3-Astra（ask-sol）将其重构为 100% 原生可编辑 PowerPoint（.pptx）并经 OOXML 审计与渲染终检。
  当用户需要绘制或修改 CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/AAAI 论文主图、方法框架图、网络结构图、模块细节图、
  方法对比示意图、可编辑论文架构图 PPTX，或提及 suhan-cvpr-fig / lingyansci 风格论文图 / GPT Image 2.5 画论文图时触发。
---

# suhan-cvpr-fig（Suhan AI Team · 顶会论文主图与模块图闭环绘制 Skill）

本 Skill 实现 **「Gemini 读论文与代码 + 灵研图库参考定蓝图 → GPT Image 2.5 精准绘图/局部修图 → Gemini 7 维视觉质检闭环 → GPT-6.3-Astra 原生可编辑 PPTX 重构与审验」** 的顶会科研配图全链路流水线，视觉美学严格对标 `https://fig.lingyansci.com`（3,528 篇顶会论文配图实证语法）。

> **三方协同角色边界（严格执行）**：
> - **Gemini（Leader / 审稿总指挥）**：唯一架构与审图权威——负责读懂论文和源码、在 `fig.lingyansci.com` 检索同领域参考图、定义真实模块与数据流、编译高精度英文绘图/修图 Prompt、亲自读图做 7 维质检并决策 `edit` 局部精修或 `generate` 重画，并在最终阶段验收可编辑 PPTX 预览图。
> - **GPT Image 2.5（高精生图/修图引擎，经 `spacetimeai.cc`）**：严格按蓝图与修图指令执行渲染，默认 **`gpt-image-2.5-sunburst`**（`quality=high`，强一致多轮精修），快速试错可切 **`gpt-image-2.5-flare`**。
> - **GPT-6.3-Astra（可编辑 PPTX 重构执行官，经 `ask-sol --effort high`）**：在最后一轮 PNG 通过质检后，以终版 PNG 与 Fact Sheet 为母版，用 `python-pptx` + `scripts/pptx_toolkit.py` 将架构图精准还原为 **100% 原生可编辑 `.pptx`**（支持 PowerPoint/Keynote 二次改字、挪框、换色与高清矢量 PDF 导出）。

---

## 1. 铁律（开工前必守）

1. **论文与代码 100% 忠实（零幻觉模块）**：图中出现的每一个模块名、符号、损失函数、输入输出、张量维度与连接关系，必须来自用户当前提供的论文（`.tex`/`.pdf`/`.md`）或代码（`forward()` / `model.py` / config）。**严禁**凭空编造原文没有的分支、模块或伪学术名词。
2. **LingyanSci 顶会美学 + 强制 `Times New Roman` 学术字体**：纯白画布 `#FFFFFF`、低饱和粉彩语义分区、扁平 2D 或轻 2.5D 等距体块、正交/平滑清晰箭头、行内算子徽章（`⊕`/`⊙`/`⊗`/`©`）、具象数据缩略图（拒绝全篇纯白框套字）；**全图文字强制统一采用 `Times New Roman`（面板标题与模块主名使用 `Times New Roman` 加粗版，正文注释使用常规版，数学变量使用斜体版）**，无论是 GPT Image 2.5 生图 Prompt 还是 Phase 4 可编辑 PPTX 均严格强制执行（`pptx_toolkit.py audit` 默认硬拦截非 `Times New Roman` 字体）。完整规范见 [LingyanSci 顶会视觉语法](references/lingyansci-style-grammar.md)。
3. **先读图再下结论，绝不盲交**：每次 `generate_figure.py` 产出 PNG 后，Gemini **必须**用 `read_file` 实际查看生成原图并逐条对照 [CVPR 7 维视觉质检标准](references/cvpr-audit-rubric.md) 打分。只跑完脚本不看图视为未完成。
4. **能局部 `edit` 不轻易重画**：当整体构图、布局和主要流程已正确，仅存在局部拼写错误、个别箭头错位、局部配色或细节瑕疵时，**优先使用 `edit` 子命令**（传入上一轮原图 + 局部定点修正指令），充分利用 `gpt-image-2.5-sunburst` 的高保真一致性保住已画好的部分；仅当整体拓扑错乱、布局坍塌或画幅选错时才改用 `generate` 重画。
5. **版本化与 `tmp/` 归档**：所有迭代图片、Prompt 与元数据自动按 `v1.0001` 递增落盘，旧版草稿自动移入 `<out_dir>/tmp/fig-iterations/`，绝不覆盖丢失历史版本。

---

## 2. 端到端闭环工作流（6 阶段门控）

### Phase 0：环境核验与素材吸收（Gemini Leader）

1. 若首次运行或怀疑接口异常，先执行连通性自检（不消耗生图额度）：
   ```bash
   python3 <SKILL_ROOT>/scripts/generate_figure.py check --json
   ```
2. 全面读取用户提供的全部素材：
   - **论文资料**：Abstract、Method 章节、公式定义、原图 caption 或草图；
   - **代码资料**：核心网络 `nn.Module`、`forward()` 数据流、特征维度注释、Loss 计算、训练/推理阶段差异；
   - **参考图（如有）**：若用户提供了 `fig.lingyansci.com` 参考图或手绘草图，用 `read_file` 查看并提取构图与配色锚点。
3. 提炼出一份 **真实事实表（Fact Sheet）**（内部核对，必要时向用户简短确认关键歧义）：
   - 图类型：`overview`（方法总览主图） / `module`（核心模块放大图） / `comparison`（方法对比图） / `pipeline`（概念/训练推理流程图）；
   - 精确模块清单（含原文英文缩写、冻结 `❄️` vs 可训练 `🔥` 状态）；
   - 数据流向与拓扑（前向实线、反向梯度/Loss 虚线、跳跃连接、循环迭代）；
   - 关键数学符号与张量形状（如 `F ∈ R^{C×H×W}`、`L_align`）；
   - 具象视觉锚点（如输入 RGB 图像/视频帧、Token 网格、特征图叠层、3D 网格/BEV 栅格、输出分割掩码）。

---

### Phase 0.5：在线检索 `https://fig.lingyansci.com` 同领域参考图（动态视觉锚定）

每当用户提供新的论文/代码绘图需求时，在设计蓝图之前，**主动到 `https://fig.lingyansci.com` 检索 1–3 张同领域、同图类型的顶会参考图**，将真实顶会标杆的版式节奏、色块配比与领域缩略图写法注入本轮蓝图：

1. **检索方式**：通过 `browser` 子代理打开 `https://fig.lingyansci.com`，在底部搜索框（*“描述你想找的图”*）或三标签筛选器（`论文信息` / `排版样式` / `研究任务`）中按当前论文领域检索，例如：
   - 具身智能 / 无人机 / 自动驾驶 / 导航规划：`具身智能` / `强化学习与决策` / `自动驾驶` / `多模态大模型` + `方法总览` / `系统框架`；
   - 视觉检测分割 / 3D 视觉 / 图像恢复：`3D 视觉` / `检测与分割` + `模型结构` / `主视觉`；
   - 优先勾选 `CVPR` / `ICLR` / `NeurIPS` 与 `最佳论文` / `Oral` / `Spotlight` 标签。
2. **参考图吸收原则（学风格、绝不抄内容）**：
   - 从选中的 1–3 张顶会参考图中提炼：**面板切分比例、主色与辅助色搭配、阶段容器画法、领域具象缩略图表达（如轨迹图、第一视角帧、Token 序列、思维链/规划框、仿真场景缩略图）**，写入 Phase 1 蓝图；
   - **严禁**把参考图里其他论文的模块名、数据或方法结构搬入当前论文图；
   - **盲测/复现防泄漏铁律**：若当前任务是“盲画某篇论文原图”或用户要求不得偷看目标论文原图，检索时**严禁搜索目标论文标题，并在筛选结果中严格跳过目标论文自身配图**，仅参考其他无关论文的视觉语法。
   - 若离线或网站临时不可达，自动回退使用本地沉淀的 [LingyanSci 顶会视觉语法](references/lingyansci-style-grammar.md)，不阻塞主流程。

---

### Phase 1：顶会图谱蓝图与 Prompt 编译（Gemini Leader）

1. 按 [LingyanSci 顶会视觉语法](references/lingyansci-style-grammar.md) 确定：
   - **版式模板**（`T1` 左总览+右局部放大、`T2` 三段式横向流 `(a)/(b)/(c)`、`T3` 上下双行对比、`T4` 多阶段无框淡底带、`T5` 单模块精细解剖图、**`T6` 开放白底高密度主架构 + 底部三联虚线放大框 / `T6-M` 模块解剖模板**，见 [T6 Editorial Oral 模板](references/template-t6-editorial-oral.md)）；
   - **目标画幅与分辨率**：
     - 跨双栏横向主图：`2048x1024`（2:1，默认）或 `2560x1024`（超宽单行）；
     - 多面板模块/对比图：`1536x1024`（3:2）或 `1792x1280`（约 1.4:1）；
     - 紧凑单栏模块图：`1024x1024`（1:1）或 `1024x1280`（4:5）。
   - **语义配色表**：把每个模块/阶段映射到低饱和 Hex 色系，避免同类乱撞色或高饱和刺眼色。
2. 按 [GPT Image 2.5 Prompt 编译规范](references/prompt-engineering-gpt-image25.md) 编写高精度英文提示词，保存至 `<out_dir>/<slug>_prompt_round1.txt`（并在 Prompt 中用双引号逐字锁定所有英文标签拼写、指定纯白底、显式排除 AI 伪文字/厚阴影/多余装饰）。
   - 若用户对复杂主图结构有高定制要求，可在首轮出图前用 5–8 行简明列出 Panel 划分与核心标签让用户快速确认；若用户已明确指令全自动生成，则直接进入 Phase 2。

---

### Phase 2：指挥 GPT Image 2.5 绘制（CLI 调用）

- **第 1 轮（首图生成）**：
  ```bash
  python3 <SKILL_ROOT>/scripts/generate_figure.py generate \
    --prompt-file <out_dir>/<slug>_prompt_round1.txt \
    --out-dir <out_dir> \
    --name <slug> \
    --model sunburst \
    --size 2048x1024 \
    --quality high \
    --json
  ```
  *(快速构图试错阶段可临时传 `--model flare --quality medium`；正式出图与精修默认 `--model sunburst --quality high`，需极致清晰度时可用 `--quality xhigh` 或 `--quality max`。)*

- **第 2..N 轮（局部精修 — 优先）**：
  ```bash
  python3 <SKILL_ROOT>/scripts/generate_figure.py edit \
    --image <prev_image_path> \
    --prompt-file <out_dir>/<slug>_edit_round2.txt \
    --out-dir <out_dir> \
    --name <slug> \
    --model sunburst \
    --size 2048x1024 \
    --quality high \
    --json
  ```
  *(如中转站不支持某可选参数或返回 400，详见 [API 参数与排错手册](references/api-spec.md) 的降级策略。)*

---

### Phase 3：Gemini 7 维视觉质检与闭环决策（Gemini Leader）

1. **查看自动 `inspect` 指标**：读取脚本返回的 JSON `inspect`（实际分辨率、近白底占比 `white_bg_ratio`、四边触边裁切预警 `edge_touch_risk`）。
2. **Gemini 亲自看图审稿**：用 `read_file` 打开 `image_path` 对应的 PNG 原图，逐项对照 [CVPR 7 维视觉质检标准](references/cvpr-audit-rubric.md) 核查：
   - **D1 论文/代码忠实度**（无幻觉模块、无缺失关键分支）
   - **D2 英文拼写与公式可读性**（零乱码、零拼错、零叠字截断）
   - **D3 箭头拓扑与数据流**（起点终点准确、实虚线规范、无乱穿遮挡）
   - **D4 排版与边界安全**（纯白底、对齐工整、四边留白无裁切）
   - **D5 LingyanSci 顶会美学**（低饱和学术配色、语义分组一致、无 AI 油腻拟物/厚阴影）
   - **D6 具象视觉表达**（关键输入/特征/输出具象缩略图准确生动）
   - **D7 双栏缩放可读性**（缩至 CVPR 印刷宽度后文字与算子依然清晰）
3. **形成结构化质检单并决定下一步**：
   - **通过（PASS）**：`0` 个【阻断项】且总评达顶会投稿水准 → 进入 **Phase 4** 由 GPT-6.3-Astra 转为原生可编辑 `.pptx`。
   - **不通过（FAIL）且当前轮次 < 最大轮次（默认 `4` 轮，即 1 次生成 + 最多 3 次精修）**：
     - 写出精确的 **Defect List**（指出具体位置、错误现状、期望修正值）；
     - 若整体构图合格、仅局部错误 → 编写局部增量修图指令（明确声明“保留其余全部区域不变”），调用 `edit` 进入下一轮；
     - 若整体布局错乱或拓扑根本错误 → 修正全局构图 Prompt，调用 `generate` 重画。
   - **达到轮次上限仍有瑕疵**：停止继续消耗额度，向用户如实汇报当前最佳版本、剩余具体瑕疵（并在 Phase 4 生成可编辑 PPTX 时一并修正文字/符号微瑕）。

---

### Phase 4：GPT-6.3-Astra 原生可编辑 PPTX 重构与审验（终版收官）

当最后一轮 PNG 定稿后（除非用户明确说明仅需 PNG 跳过 PPTX），按 [原生可编辑 PPTX 重构规范](references/editable-pptx-export.md) 执行：

1. **派发 GPT-6.3-Astra（`--effort high`）**：通过 `bash ~/.local/bin/ask-sol --effort high --spec <pptx_task.md> --caller suhan-cvpr-fig <work_dir>`（在任务单 `# Context` 中传入终版 PNG 与 Prompt 的绝对路径）调度 Astra，调用 `scripts/pptx_toolkit.py` 裁剪少量真实摄影/3D 缩略图，并用 `python-pptx` 原生形状、折线箭头、真上下标构建 `<out_dir>/<slug>_v1.xxxx.pptx`（顺手修正位图中任何极微小的字形或符号残瑕）。
2. **零依赖 OOXML 防伪造与字体硬审计**：
   ```bash
   python3 <SKILL_ROOT>/scripts/pptx_toolkit.py audit <out_dir>/<slug>_v1.xxxx.pptx --expected-aspect <aspect> --json
   ```
   确认 `ok: true`（单张嵌入图片面积占比 `< 45%`，原生形状与可编辑文本段达标，**且全页文本强制显式为 `Times New Roman` 常规/加粗/斜体，拦截 `Arial`/主题继承字体**，严禁整张 PNG 贴片糊弄）。
3. **渲染真实 PPTX 预览并由 Gemini 视觉终检**：
   ```bash
   python3 <SKILL_ROOT>/scripts/pptx_toolkit.py render <out_dir>/<slug>_v1.xxxx.pptx --out <out_dir>/<slug>_v1.xxxx_pptx_preview.png --json
   ```
   Gemini 用 `read_file` 打开 `<slug>_v1.xxxx_pptx_preview.png` 核查排版、对齐、箭头与文字零溢出；若有缺陷则定向通知 Astra 微调（最多 2 轮）。

---

### Phase 5：最终交付与归档整理

交付时向用户提供：
1. **双格式终版产物**（带可点击 `file://` 链接）：
   - 高清位图终版：`<out_dir>/<slug>_v1.xxxx.png`（分辨率/画幅/预检说明）；
   - **100% 原生可编辑 PPTX 终版**：`<out_dir>/<slug>_v1.xxxx.pptx` + 渲染预览图 `<slug>_v1.xxxx_pptx_preview.png` + OOXML 审计统计（原生形状数/箭头数/文本段数/最大图占比）；
2. **质检闭环摘要**：`fig.lingyansci.com` 参考图摘录、PNG 共迭代几轮及每轮修复内容、PPTX 审验结论；
3. **历史草稿归档位置**：`<out_dir>/tmp/fig-iterations/`（保留全套前代图、旧 PPTX 与 Prompt 便于回溯对比）；
4. **LaTeX 插入片段**（按需给出单栏 `\begin{figure}` 或跨双栏 `\begin{figure*}` 模板与推荐 `\caption` 框架）。

---

## 3. 资源导航

- 顶会视觉语法与色板：[references/lingyansci-style-grammar.md](references/lingyansci-style-grammar.md)
- 内置 `T6` Editorial Oral 模板与提示词（`v1.1`）：[references/template-t6-editorial-oral.md](references/template-t6-editorial-oral.md)
- 通用 `T6` 可编辑演示模板生成器：[scripts/build_t6_demo_template.py](scripts/build_t6_demo_template.py)
- GPT Image 2.5 提示词编译规范：[references/prompt-engineering-gpt-image25.md](references/prompt-engineering-gpt-image25.md)
- Gemini 7 维视觉质检量表：[references/cvpr-audit-rubric.md](references/cvpr-audit-rubric.md)
- 原生可编辑 PPTX 重构规范：[references/editable-pptx-export.md](references/editable-pptx-export.md)
- SpacetimeAI 接口与排错手册：[references/api-spec.md](references/api-spec.md)
- 生图/编辑/版本归档引擎：[scripts/generate_figure.py](scripts/generate_figure.py)
- 原生可编辑 PPTX 工具箱与审计/渲染 CLI：[scripts/pptx_toolkit.py](scripts/pptx_toolkit.py)
