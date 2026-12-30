# `T6` Editorial Oral 顶会模板规范（Open-Canvas Master + Triple Zoom-in Callouts）

`T6`（主图）与 `T6-M`（模块图）是从 ICLR / CVPR / NeurIPS Oral 高密度编辑风格中抽象出的**通用、领域无关**原生模板，已内置于 `suhan-cvpr-fig`（`v1.2`）。与传统 `T1`/`T2` 大外框分区风格不同，`T6` 采用**纯白开放主画布 + 粗深炭描边 + 梯形编解码器 + 竖向高亮桥接胶囊 + 多彩低饱和矩阵与 2.5D 等距薄片 + 实心黑底 `0`/`sg` 微徽章 + 底部三联彩色虚线放大框**，信息密度高、层次锐利、印刷与双栏缩放辨识度极强。

![T6 Generic Template Preview](assets/t6_template_preview.png)

> **适用场景**：双分支/多路径网络、含 2–3 个核心可插拔模块与 1 个训练期损失/监督子系统的顶会论文主图（`T6`）与独立模块解剖图（`T6-M`）。

---

## 1. 视觉设计系统（`T6_PALETTE`）

- **画布背景**：纯白 `#FFFFFF`，上层主架构直接悬浮在开放白底上（**不套**巨大的蓝/橙外框）。仅**训练期独有区域（Train-Only）**用深炭粗虚线框（`#1F242B`）圈出，底部放大区用对应色系粗虚线框圈出。
- **描边规范**：主容器/梯形/胶囊统一 **`#1F242B`**（`1.2–1.6 pt`）；矩阵格与内部小框 `0.5–0.8 pt`；正交折线箭头实心三角头，零重阴影，零渐变发光。
- **强制字体**：全图显式统一 **`Times New Roman`**（标题/模块名加粗，正文常规，数学变量斜体）。

| 语义角色 | 填充 Hex | 虚线/强调边 Hex | 典型用途 |
| :--- | :--- | :--- | :--- |
| **主干 / 共享编码（Lavender）** | `#DFD1F2` | `#1F242B` / `#7B61B8` | Encoder 梯形、2.5D 输入张量薄片 |
| **创新模块 A（Aqua-Teal）** | `#BFE8F0` / 底带 `#E4F6FA` | `#3799AB` | 跨注意力 / 特征桥接主块、左下放大区 |
| **创新模块 B（Apricot / Hero Coral）** | `#FCD5B5` / 竖胶囊 `#F27D52` / 底带 `#FDEEE2` | `#D97745` | 门控修复 / 关键竖向桥接胶囊、中下放大区 |
| **读出 / 训练损失（Sage-Mint）** | `#CFE8CE` / 胶囊 `#DCEFD5` | `#3E8E63` | Decoder/Readout 梯形、Loss 汇总胶囊 |
| **融合 / 路由（Periwinkle）** | `#CAD9F5` / 底带 `#EBF2FC` | `#5A7FC4` | 右侧竖向融合胶囊、右下放大区 |
| **多彩矩阵 / Token 网格** | `#F4D06F`（黄）、`#E88D72`（珊瑚）、`#6ABEA7`（青绿）、`#7BAED9`（天蓝）、`#F2EFE9`（米白） | `#1F242B` | `5×5` / `4×4` 可靠性/注意力矩阵、门控 Token 条 |
| **对角掩码格（Masked Cell）** | `#4E5560`（内嵌白色 `×`） | `#1F242B` | 对角屏蔽自注意力 / 因果屏蔽格 |
| **微徽章（零缺失纯矢量）** | 黑底 `#1F242B` 白字 `0` / `sg`；火焰 `#FF6B1A`；雪花 `#1D9BE5` | — | `Zero-Init`、`Stop-Grad`、`Trainable`、`Frozen` |

---

## 2. 标准版式骨架

### `T6` 主图总览（`13.333 × 8.000 in`，比例 `1.6667:1`，安全留白 ≥ `0.24 in`）

- **上层开放主架构（`y ≈ 0.25–5.00 in`，严格左→右）**：
  1. **左列输入栈**：2–3 张纯白圆角波形/图像缩略卡（可选灰斜线掩码 + 小锁头表示缺失/因果约束）；
  2. **竖向细灰胶囊**：如 `Norm + Patch`（逆时针旋转 `90°` 排字）；
  3. **右收窄梯形编码器**：配火焰（可训练）或雪花（冻结）角标，后接 2.5D 等距叠层薄片或 `5×5` 多彩矩阵；
  4. **核心桥接层**：上支创新块（Aqua-Teal + 火焰 + 黑底 `0`）→ 梯形 Readout → 竖胶囊 `Denorm` → 分支输出卡；中下竖向高亮珊瑚胶囊（Hero Coral + 火焰 + 黑底 `0`）接收统计/条件/可选 `sg` 分支；中间空腔放**黑色粗虚线框 `Train-Only Supervision`**（内置迷你频谱柱/区间条/损失汇总胶囊）；
  5. **右上紧凑黑框 `Legend` 卡**：双列整齐排布（`Trainable`、`Frozen`、`Causal`、`Zero-Init`、`Stop-Grad`、`Add`、`Mul`、`Sigmoid`、`DWConv`、`Concat`、`Diff` + 5 色 Token 图例），必须完整留在画布内（绝不触顶裁切）；
  6. **右侧融合与输出**：竖向蓝紫胶囊 `Fusion Head`（火焰 + 黑底 `0`）→ 右侧输出波形/预测置信带卡片。
- **底部三联彩色虚线放大框（`y ≈ 5.26–7.74 in`）**：
  - 左（浅青 `#E4F6FA`）放大创新模块 A，青虚线引线向上直连上支模块；
  - 中（浅桃 `#FDEEE2`）放大创新模块 B，珊瑚虚线引线向上直连竖向珊瑚胶囊；
  - 右（浅蓝紫 `#EBF2FC`）放大融合/门控头，蓝虚线引线向上直连右侧蓝紫胶囊。

### `T6-M` 单模块精细解剖图（`12.000 × 8.000 in`，比例 `1.5:1`，上边距 `0.18–0.24 in`，其余三边留白 ≥ `0.26 in`）

支持三种高频变体，均搭配底部单行圆角 `Legend` 条：
1. **双路并行型**：上 `Path 1a`（浅青虚线框）+ 下 `Path 1b`（浅蓝紫虚线框）+ 顶部/底部恒等残差跳跃直达输出 `⊕`（配 `Zero-Init 0` 投影）。
2. **双行四阶段型**：第一行 `Inputs → Stage 1 (Peach) → Stage 2 (Lavender)`，第二行 `Stage 3 (Aqua-Blue) → Stage 4 (Periwinkle) → Forecast`，行间空白带分层走正交控制总线（严禁压标题或跨框穿字）。
3. **三面板训练监督型**：上方全宽浅青带 `(a)`（2.5D 等距彩色频谱/分布柱）+ 下左浅桃 `(b)`（分段轴/区间条）+ 下右浅薄荷 `(c)`（精确比例堆叠条 + 冻结主干与红 `×` 止梯屏障）。

---

## 3. 通用 GPT Image 2.5 提示词模板

### `T6` 主图模板（`--size 2048x1024 --quality high`，重构 PPTX 时画布拉至 `13.333 × 8.000 in` 留足上下呼吸空间）

```text
[1. ROLE & STYLE ANCHOR]
Create a publication-ready CVPR / ICLR Oral-tier neural architecture master diagram on a pure solid white background (#FFFFFF).
Visual style: high-density flat-2D + subtle 2.5D isometric scientific vector illustration. Bold crisp dark charcoal outlines (#1F242B, 1.6px on major shapes, 0.8px on grid cells). Keep the upper architecture floating directly on open white canvas (NO giant outer pastel boxes wrapping the main branches). Use tapering trapezoid encoders/decoders, thin vertical rotated pill bars, tall vertical hero bridge pills, multi-hue pastel 5x5 matrices (#F4D06F, #E88D72, #6ABEA7, #7BAED9, #F2EFE9), stacked 2.5D isometric tensor slabs, solid-black rounded-square "0" badges for Zero-Init, solid-black "sg" badges for Stop-Gradient, flat orange flame icons (Trainable), blue snowflake icons (Frozen), and small padlocks (Causal/Mask). Strict academic Times New Roman serif typography (Bold headers, Regular labels, Italic math variables). Zero heavy shadows, zero glossy 3D effects.

[2. CANVAS & PANEL LAYOUT]
- Upper ~67% height (left-to-right open canvas):
  - Far-left: stacked crisp input cards ("<Input A>", "<Input B>", "<Input C / Optional Masked>").
  - Thin vertical pill: "<Norm + Patch>".
  - Two stacked tapering trapezoid encoders ("<Encoder A>", "<Encoder B>") -> 2.5D tensor slabs and 5x5 pastel matrix.
  - Central core: upper aqua-teal module ("<Module A>", flame + black "0") -> green trapezoid "<Readout>" -> vertical pill "<Denorm>" -> branch output card; middle tall vertical coral-orange pill ("<Module B>", #F27D52, flame + black "0"); dashed-black enclosure "<Train-Only Supervision>" holding mini spectrum/regime icons and sage-green loss pill.
  - Right: tall vertical periwinkle pill ("<Fusion Head>", #CAD9F5, flame + black "0") -> final output card with translucent confidence band.
  - Top-right corner: compact black-bordered 2-column "Legend" box fully inside canvas margins.
- Lower ~31% height: 3 side-by-side color-tinted DASHED Zoom-in Callout panels linked upward by matching dashed leader arrows:
  - Bottom-left (#E4F6FA, teal dashed): "<Module A Full Name>"
  - Bottom-center (#FDEEE2, coral dashed): "<Module B Full Name>"
  - Bottom-right (#EBF2FC, blue dashed): "<Fusion Head Full Name>"

[3. EXACT TEXT LABELS]
(Quote every exact label from the paper's Fact Sheet; zero invented modules.)

[4. STRICT NEGATIVE GUARDRAILS]
- Pure white (#FFFFFF) background with at least 3.5% clean white margin on all four edges (do NOT clip top Legend or bottom panels).
- Strict Times New Roman serif font everywhere; NO gibberish text, NO unrelated module names from reference figures.
```

### `T6-M` 模块图模板（`--size 1536x1024 --quality high`）

```text
[1. ROLE & STYLE ANCHOR]
Create a publication-ready CVPR / ICLR Oral-tier standalone module diagram on a pure solid white background (#FFFFFF) matching the T6 editorial style: bold crisp dark charcoal outlines (#1F242B), lavender/aqua-teal/apricot/coral/sage-mint/periwinkle pastels, multi-hue 4x4/5x5 pastel attention or reliability grids, solid-black rounded-square "0" (Zero-Init) and "sg" (Stop-Gradient) badges, flat orange flames, blue snowflakes, padlocks, circular single-letter operator badges ("σ", "G", "C", "N", "⊕", "⊙"), and strict Times New Roman serif typography.

[2. CANVAS & PANEL LAYOUT]
Horizontal 3:2 layout (1536x1024): start the panel labels or upper module frame 0.18–0.24 in below the top edge on a 12 × 8 in canvas. Omit the full-width figure title. Keep 1–2 compact status pills at the top right. Use clean dashed pastel sub-panels with strictly orthogonal arrows and explicit Q/K/V or gate routing. Place a single-row bordered legend strip at the bottom.

[3. EXACT TEXT LABELS & GUARDRAILS]
Use exact tensor shapes, equation tags and labels from the Fact Sheet. Leave at least 0.26 in on the left, right and bottom. Keep each formula to one line and at most 25 characters. Replace long expansions with (Eq. k). Omit heavy shadows and unrelated labels.
```

---

### 用户参考 PPT 复用三铁律

1. **锁定原色板**。先执行 `python3 scripts/pptx_toolkit.py extract-palette reference.pptx --json`。逐项核对填充、描边和文字的高频 Hex，按原稿语义绑定到模块。参考稿已有的颜色优先于 `T6_PALETTE`。
2. **保留工艺质感**。沿用原稿的 2.5D 薄片角度与层距、矩阵格密度和波形线宽，以可编辑形状重建这些细节。核对缩小后的清晰度。
3. **四图四骨架**。新作套图可用开放总览、双路并行、双行四阶段、三面板监督分别组织四图。依据真实数据流重排面板和连线路由，降低与参考稿的拓扑重合，保持方法依赖不变。用户自有原稿精修遵循 Mode B，保留原骨架。

### 图内公式克制守则

**Visual Flow > Formula Wall**。单框公式 `<= 1` 行且 `<= 25` 字符。保留关键变量、运算和方向，多求和展开式放回 Method，图中只标 `(Eq. k)`。逐一核对正文编号、上下标与算子含义。

## 4. Phase 4 原生可编辑 PPTX 落地清单（避坑实证）

`scripts/pptx_toolkit.py` 已内置以下 `T6` 常用原生矢量原语（全部 `pic_count = 0`，零贴图）：
- `T6_PALETTE`（标准色板字典）
- `add_trapezoid(...)`（左/右收窄梯形编码器、解码器、MLP）
- `add_vertical_pill(...)`（竖向 `90°` 胶囊条 / 竖向桥接柱）
- `add_zero_init_badge(...)`（实心黑底白 **`0`**）
- `add_stop_grad_badge(...)`（实心黑底白 **`sg`**）
- `add_pastel_matrix(...)`（多彩低饱和 `r×c` 矩阵，支持 `mask_diag=True` 绘制深灰 `×` 对角屏蔽格）
- `add_isometric_slabs(...)`（2.5D 等距叠层张量薄片）
- `add_vector_op_circle(...)`（原生圆+十字 `⊕` / 圆+点 `⊙`）
- `add_flame_icon(...)` / `add_snowflake_icon(...)` / `add_lock_icon(...)`
- CLI **`merge`**：`python3 scripts/pptx_toolkit.py merge --out merged.pptx fig1.pptx fig2.pptx ...`（按 `1.0×` 原始比例无损居中合并多张纯矢量 PPTX 到统一画布）

**三条实战避坑铁律**：
1. **禁用 `a:gradFill` 画小图标/黑底徽章**：Chrome headless 渲染极小渐变填充易出现透明失色，火焰与黑底 `0`/`sg` 徽章一律使用**纯色 `a:solidFill`**。
2. **缺失字形改用原生矢量几何**：macOS 版 `Times New Roman` 缺少 `ℝ`、`∈`、`∅`、`⊕`、`⊙`、`⊥` 等字形，优先使用 `add_vector_op_circle` 或自由路径线段补绘，杜绝回退豆腐块。
3. **多图合稿**：统一画布为 `13.333 × 8.000 in`（`1.6667:1`）时，主图 `13.333 × 8.000 in` 满幅排布，模块图 `12.000 × 8.000 in` 水平居中留白 `0.667 in`，所有形状与字号保持 **`1.0×` 零缩放**。
