---
name: suhan-cvpr-fig
description: >-
  Suhan AI Team 驱动的 CVPR/ICLR/NeurIPS 等人工智能顶会论文主图（Framework Overview）与模块图（Module Diagram）闭环绘制技能（v1.2）。
  支持双模式工作流：Mode A 从零生图（Gemini 读论文/源码 + fig.lingyansci.com 参考图定蓝图 → GPT Image 2.5 sunburst/flare 绘图与局部 edit 精修 → Gemini 7 维质检 → GPT-6.3-Astra 原生可编辑 .pptx 重构）与 Mode B 用户自有 .pptx 原稿非破坏式精修（extract-palette 锁定原色板 + 去顶栏重复大标题 + 去公式墙 + 箭头回缩防穿透 + 多图联动与 Method 1:1 双向同步 + export-pdf --tight 紧裁剪纯矢量 PDF 导出）。
  当用户需要绘制或修改 CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/AAAI 论文主图、方法框架图、网络结构图、模块细节图、
  方法对比示意图、基于自有 PPT 精修架构图、导出可编辑论文架构图 PPTX 与紧裁剪矢量 PDF，或提及 suhan-cvpr-fig / lingyansci 风格论文图 / GPT Image 2.5 画论文图时触发。
---

# suhan-cvpr-fig（v1.2 · Suhan AI Team 顶会论文主图与模块图闭环绘制 Skill）

版本：1.2，2026-12-30（前代 v1.1 快照无损归档于 `tmp/`，变更见 [CHANGELOG.md](CHANGELOG.md)）。本 Skill 实现 **「Mode A 从零绘建（Gemini 读论文/代码 + 灵研图库定蓝图 → GPT Image 2.5 生图/局部精修 → Gemini 7 维质检 → GPT-6.3-Astra 原生可编辑 PPTX 重构）」** 与 **「Mode B 用户自有 `.pptx` 原稿非破坏式精修」** 双轨流水线，并通过 `pptx_toolkit.py` 一键输出无箭杆穿透、无白边、嵌入式 `Times New Roman` 的纯矢量 PDF 直供 LaTeX。

> **三方协同角色边界（严格执行）**：
> - **Gemini（Leader / 审稿总指挥）**：唯一架构与审图权威——负责读懂论文和源码、在 `fig.lingyansci.com` 检索同领域参考图、定义真实模块与数据流、编译高精度英文绘图/修图 Prompt、亲自读图做 7 维质检并决策 `edit` 局部精修或 `generate` 重画，并在最终阶段验收可编辑 PPTX 预览图。
> - **GPT Image 2.5（高精生图/修图引擎，经 `spacetimeai.cc`）**：严格按蓝图与修图指令执行渲染，默认 **`gpt-image-2.5-sunburst`**（`quality=high`，强一致多轮精修），快速试错可切 **`gpt-image-2.5-flare`**。
> - **GPT-6.3-Astra（可编辑 PPTX 重构执行官，经 `ask-sol --effort high`）**：在最后一轮 PNG 通过质检后，以终版 PNG 与 Fact Sheet 为母版，用 `python-pptx` + `scripts/pptx_toolkit.py` 将架构图精准还原为 **100% 原生可编辑 `.pptx`**（支持 PowerPoint/Keynote 二次改字、挪框、换色与高清矢量 PDF 导出）。

---

## 1. 铁律（开工前必守）

1. **论文与代码 100% 忠实（零幻觉模块）**：图中出现的每一个模块名、符号、损失函数、输入输出、张量维度与连接关系，必须来自用户当前提供的论文（`.tex`/`.pdf`/`.md`）或代码（`forward()` / `model.py` / config）。**严禁**凭空编造原文没有的分支、模块或伪学术名词。
2. **LingyanSci 顶会美学 + 强制 `Times New Roman` + 无顶栏重复大标题 + 去公式墙**：纯白画布 `#FFFFFF`、低饱和粉彩语义分区、扁平 2D 或轻 2.5D 等距体块、正交/平滑清晰箭头（`cap="flat"` + 精确线杆回缩，0 处穿透箭尖）、行内算子徽章（原生矢量圆圈 `⊕`/`⊙`，严禁 macOS 缺字）、具象数据缩略图；**画布顶端严禁加整图大标题横幅**（图名由 LaTeX `\caption{}` 承担）；**模块卡片严禁塞入「公式墙」**（单框 `<= 1` 行短式 `<= 25` 字符，以 `(Eq. k)` 锚定推导）；**全图文字强制统一显式 `Times New Roman`**（`pptx_toolkit.py audit` 默认硬拦截非 `Times New Roman`、`a:gradFill`、圆帽箭头与 macOS 缺字）。完整规范见 [LingyanSci 顶会视觉语法](references/lingyansci-style-grammar.md)。
3. **用户参考 PPT 复用三铁律 & Mode B 非破坏式原稿精修**：
   - **Mode B（用户提供 `.pptx` 原稿）**：先将原稿无损备份至 `<项目目录>/tmp/`，调用 `pptx_toolkit.py extract-palette <ref.pptx> --json` 锁定原色板，直接原位精修（去顶栏大标题、同步公式号、修箭头回缩、紧裁剪导出矢量 PDF），严禁擅自推倒重画或覆写用户配色骨架；
   - **三铁律（色板锁定 / 质感保真 / 四图四骨架降重合）**：复用用户参考 PPT 风格时，锁定低饱和粉彩 Hex 色系，保留 2.5D 体块/彩色矩阵/迷你波形工艺质感，通过差异化宏观拓扑（而非砍掉质感退化为纯白框）降低多图重合度。
4. **先读图再下结论，绝不盲交**：每次产出 PNG 或 PPTX 渲染预览后，Gemini **必须**用 `read_file` 实际查看并逐条对照 [CVPR 7 维视觉质检标准](references/cvpr-audit-rubric.md)（含 200% 箭头交汇区抽检零线头穿尖、零顶栏大标题、零公式墙）打分。只跑完脚本不看图视为未完成。
5. **多图套件与 Method 双向同步 + 自包含构建脚本**：规划「1 总览图 + N 模块解剖图」时共享同一色卡、字号梯度与符号表；每次改图或改 Method 公式后必须执行「图内 `(Eq. k)`/符号 ↔ 英文正文 ↔ 中文正文」1:1 双向核对；并发构建多张 PPTX 时每个 `build_<fig>_pptx.py` 仅导入公共 `pptx_toolkit.py`，严禁跨图脚本互相 `import`。
6. **能局部 `edit` 不轻易重画 + `sunburst` HTTP 524 降级**：局部瑕疵优先 `edit`；若 Phase 2 高密度母版图调用 `sunburst` 触发 Cloudflare 120s `HTTP 524` 超时，立即改用 `--model flare --quality high` 完成构图定型再交 Phase 4 纯矢量重构，不盲等重试。
7. **版本化与 `tmp/` 归档**：所有迭代图片、Prompt、旧 PPTX 与元数据自动按 `v1.0001` 递增落盘，旧版草稿无损移入 `<out_dir>/tmp/fig-iterations/`，绝不永久删除。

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
2. **零依赖 OOXML 防伪造、字体与几何防坑硬审计**：
   ```bash
   python3 <SKILL_ROOT>/scripts/pptx_toolkit.py audit <out_dir>/<slug>_v1.xxxx.pptx --expected-aspect <aspect> --json
   ```
   确认 `ok: true`（单张嵌入图片面积占比 `< 45%`，原生形状与可编辑文本段达标，全页显式 `Times New Roman`，**`grad_fill_count == 0`**、**`round_cap_arrow_count == 0`**、**`forbidden_missing_glyphs == []`**，并复核无顶部重复大标题警告）。
3. **多页渲染预览、无损紧裁剪矢量 PDF 导出与 Gemini 视觉终检**：
   ```bash
   # 单页或多页逐页渲染预览
   python3 <SKILL_ROOT>/scripts/pptx_toolkit.py render <out_dir>/<slug>_v1.xxxx.pptx --out <out_dir>/<slug>_v1.xxxx_pptx_preview.png [--slide 1 | --all-slides] --json
   # 紧裁剪无白边、无箭杆穿透的纯矢量 PDF（直供 LaTeX \includegraphics）
   python3 <SKILL_ROOT>/scripts/pptx_toolkit.py export-pdf <out_dir>/<slug>_v1.xxxx.pptx --out <out_dir>/<slug>.pdf --tight --pad-pt 4 --json
   ```
   Gemini 用 `read_file` 打开预览图核查排版、对齐、箭头交汇区（0 穿透箭尖）、文字零溢出与公式克制度；若有缺陷则定向通知 Astra 微调（最多 2 轮）。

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
- 原生可编辑 PPTX 工具箱与审计/多页渲染/矢量 PDF 导出/色板提取 CLI：[scripts/pptx_toolkit.py](scripts/pptx_toolkit.py)
- 变更日志：[CHANGELOG.md](CHANGELOG.md)
