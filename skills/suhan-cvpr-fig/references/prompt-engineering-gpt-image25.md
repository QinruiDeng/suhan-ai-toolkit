# GPT Image 2.5 顶会论文配图 Prompt 编译规范

本规范用于将 Gemini Leader 从论文与代码中提炼的 **Fact Sheet** 与 **LingyanSci 视觉蓝图**，编译为面向 **`gpt-image-2.5-sunburst`**（及 `gpt-image-2.5-flare`）的高命中率英文绘图与局部修图指令。

> **核心原则**：GPT Image 2.5 在英文排版、精确空间布局、精准字符串拼写与多轮一致局部编辑上表现显著优于中文指令；**绘图/修图 Prompt 一律使用结构化、空间明确的英文编写**（除非论文图本身要求中文标签）。

---

## 1. 首轮生成 Prompt 模板（`generate` 模式）

> 若目标为 **开放白底 + 底部三联放大框 + 粗深炭描边 + 黑底 `0`/`sg` 角标** 的 Editorial Oral 高密度风格，直接使用内置模板 [T6 / T6-M 提示词模板](template-t6-editorial-oral.md)。

按以下 **6 段固定结构** 编写 `.txt` 提示词文件（每段紧凑、无废话、所有必须渲染在图上的英文文字一律用双引号 `"..."` 精确包裹）：

```text
[1. ROLE & STYLE ANCHOR]
Create a publication-ready CVPR / ICLR top-conference computer vision paper architecture diagram on a pure solid white background (#FFFFFF).
Visual style: clean flat 2D scientific vector illustration with subtle 2.5D isometric stacked slabs only for feature tensors (inspired by top-tier CVPR 2025 / ICLR Best Paper figures). Low-saturation pastel color coding with crisp 1.5px dark charcoal outlines (#2B2F36), strict academic Times New Roman serif typography (Times New Roman Bold for panel headers, stage banners, and module titles; Times New Roman Regular for descriptions and legends; Times New Roman Italic for mathematical variables), balanced whitespace, zero heavy drop shadows, zero glossy 3D effects, zero decorative background grids.

[2. CANVAS & PANEL LAYOUT]
Wide horizontal layout (aspect ratio 2:1), reading strictly from left to right.
Divide the canvas cleanly into two panels separated by a thin 1px light-gray vertical divider line:
- Left panel (~60% width), bold title at top-left: "(a) Overall Architecture"
- Right panel (~40% width), stacked vertically into two zoomed callout sub-panels separated by a thin horizontal line:
  - Top-right bold title: "(b) <Module A Name>"
  - Bottom-right bold title: "(c) <Module B Name>"

[3. EXACT COLOR SEMANTICS]
Use a strictly consistent, low-saturation academic pastel palette:
- Cool pastel blue (#D6EAF8, border #3B6EA5): shared encoders and backbone blocks
- Warm pastel peach (#FDE3CF, border #C97A3D): proposed core trainable modules
- Mint pastel green (#D4EFDF, border #3E8E63): convolutional/feature blocks and outputs
- Soft lavender (#E8DFF8, border #7B61B8): prompt/conditioning and memory blocks
- Light cool gray (#F2F4F7, dashed border #9AA5B1): outer grouping containers and frozen blocks
- Muted crimson red (#D93025): loss labels and dashed gradient/supervision arrows only

[4. COMPONENT-BY-COMPONENT SPATIAL BLUEPRINT & EXACT TEXT LABELS]
(Render EVERY quoted label with exact spelling, crisp spacing, and zero typos:)
- Panel (a) left-to-right flow:
  1. Far left input column: small realistic thumbnail of "<Input Name>" above a tiny 3x3 colored patch token grid, labeled "<Exact Input Label>".
  2. Arrow pointing right into a light-gray rounded rectangle labeled "<Frozen Encoder>" with a small blue snowflake icon indicating frozen weights.
  3. Output tensor shown as 3 subtle isometric stacked blue slabs labeled "F (C x H x W)", flowing right via orthogonal dark-gray solid arrow into a warm peach rounded rectangle labeled "<Core Module A>".
  ... (逐一写清每个模块的精确相对位置、形状、颜色、精确引号文字、算子徽章 ⊕ / ⊙ / ©、实线/虚线箭头起点与终点) ...
- Panel (b) zoomed detail (connected from "<Core Module A>" via thin dashed callout lines):
  ... (写清内部子层、输入 Q/K/V 或特征分支、算子圆圈与输出) ...
- Bottom compact legend bar:
  Small snowflake icon = "Frozen", small flame icon = "Trainable", solid black arrow = "Forward", dashed red arrow = "Loss / Gradient", circled "+" = "Element-wise Add".

[5. CONCRETE VISUAL THUMBNAILS]
Include clean, realistic miniature visual anchors rather than empty boxes:
- At input: <具体缩略图描述，如 RGB indoor image / video filmstrip / 3D point cloud / BEV grid>.
- At output: <具体缩略图描述，如 color-coded segmentation mask overlay / predicted trajectory>.

[6. STRICT NEGATIVE / QUALITY GUARDRAILS]
- Pure white (#FFFFFF) background extending cleanly to all four edges with generous outer margin (at least 4% white border on all sides so nothing is clipped).
- Every single English word, abbreviation, and math symbol must be spelled identically to the quoted strings above; NO gibberish text, NO garbled letters, NO extra invented modules, NO overlapping text or arrows.
- Orthogonal routing with clean 90-degree rounded corners for main pipelines; no tangled or crossing arrows through text labels.
- High contrast, razor-sharp vector-like edges readable even when scaled down to a two-column CVPR paper width.
```

---

## 2. 多轮局部精修 Prompt 模板（`edit` 模式 — 优先使用）

当 Gemini 读图后发现**整体架构正确、仅存在局部缺陷**时，调用 `scripts/generate_figure.py edit --image <prev.png>`，严格使用“锁定保留区 + 编号定点修改”模板，防止模型顺手把画好的区域改崩：

```text
This is a precision localized revision of the attached CVPR paper architecture diagram.

PRESERVE UNCHANGED (CRITICAL):
Keep the overall layout, pure white background (#FFFFFF), panel proportions, color palette, typography style, and ALL correctly rendered blocks, thumbnails, and arrows completely unchanged unless explicitly listed in EDITS below.

EXACT EDITS TO APPLY:
1. [TEXT FIX - Top-left Panel (a)]: Fix the misspelled label currently reading "<错误文字>" inside the pastel blue box so it reads exactly "<正确文字>" in the same crisp Times New Roman Bold serif font, centered cleanly with no overlap.
2. [ARROW FIX - Center of Panel (a)]: Reroute the solid black arrow from "<Module X>" so it cleanly enters the left side of the circled "+" operator instead of crossing over the text label.
3. [ADD / REMOVE - Panel (b) bottom]: Remove the hallucinated extra box labeled "<多余框>"; extend the dashed red supervision arrow directly to "<Loss Label>".
4. [MARGIN FIX]: Add slight clean white outer padding on the right edge so the label "<边缘文字>" is fully inside the canvas with comfortable margin.

QUALITY VERIFICATION RULES:
- Do NOT introduce any new boxes, extra text, or stylistic changes outside the listed edits.
- Keep all quoted strings spelled with 100% accuracy and crisp legibility.
```

---

## 3. `edit` 局部精修 vs `generate` 从头重画决策表

| 质检发现的典型问题 | 推荐动作 | 原因 |
| :--- | :--- | :--- |
| 个别单词拼错 / 字母粘连 / 公式上下标不清 | **`edit`**（`sunburst`） | 整体拓扑已成立，局部改字命中率最高 |
| 1–3 条箭头起终点错位 / 实虚线画反 / 轻微穿字 | **`edit`**（`sunburst`） | 定点修连线可保持其余 90% 画面稳定 |
| 单个模块颜色归组错 / 缺雪花徽章 / 轻微触边 | **`edit`**（`sunburst`） | 局部微调性价比最高 |
| 整体布局严重拥挤重叠 / 阅读方向混乱 / 多处漏画核心分支 | **`generate`**（优化 Prompt） | 骨架已歪，强行 `edit` 只会越补越乱 |
| 画幅比例不合适（如超宽 5 阶段塞进方形图） | **`generate`**（更换 `--size`） | 必须重选画幅与版式模板 |
| 出现严重 AI 油腻 3D 质感 / 暗色背景 / 大面积乱码 | **`generate`**（强化 Style Anchor & 拆分精简标签） | 需重定风格基调并降低单图文字过载 |

---

## 4. 防乱码与降噪技巧（实战经验）

1. **单图文字预算控制**：一张跨双栏主图内的独立文字标签尽量控制在 **25–40 个短语**以内；每个模块框内文字不超过 **2–3 行、每行 ≤ 20 字符**。标签越多，AI 拼写出错概率越高——过细的数学推导应留给正文或拆成独立的模块图（`T5`）。
2. **复杂数学公式简化写法**：在图中优先写简明规范记号（如 `L_CE`、`Q, K, V`、`C × H × W`、`Eq. (4)`），避免把 3 行长积分/多重求和公式硬塞进生图 Prompt。
3. **拆解复杂模块**：如果论文同时包含“宏观 4 阶段框架 + 3 个极其复杂的内部注意力块”，建议拆成 **Figure 2（主架构总览图 `T2`/`T4`）+ Figure 3（核心模块解剖图 `T5`）** 两张独立图，远胜把所有细节硬挤在一张图里导致字小如蚁。
4. **先快后精策略（可选）**：当用户尚未定版式构图时，可用 `--model flare --quality medium` 快速出 1 版构图草稿对齐大结构，确认版式后立即切回 `--model sunburst --quality high`（或 `xhigh`）出精修终图。
5. **单跳回溯锚点防多跳漂移（实证经验）**：在多轮局部 `edit` 时，若发现连续 2–3 跳编辑（`v1 → v2 → v3`）导致未修改角落的小字出现轻微重编码漂移，应**从画质最锐利、拼写最准的前代基图（如 `tmp/fig-iterations/..._v1.0001.png`）发起单跳整合编辑**，一次性合并修复全部缺陷，避免叠代漂移。
