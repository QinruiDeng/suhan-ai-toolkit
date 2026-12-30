# Phase 4：GPT-6.3-Astra 原生可编辑 PPTX 重构规范

当 `suhan-cvpr-fig` 在 Phase 3 产出的最终高分 PNG（`<slug>_v1.xxxx.png`）通过 Gemini 7 维视觉质检后，进入 **Phase 4**：由 Gemini 总指挥调度 **GPT-6.3-Astra（`ask-sol --effort high --spec <pptx_task.md>`）**，以终版 PNG 与终版 Prompt 为精确母版，用 `python-pptx` + `scripts/pptx_toolkit.py` 将整张论文主图/模块图重构为 **100% 原生可编辑 PowerPoint（`.pptx`）**。

---

## 1. 核心红线（真矢量可编辑，严禁贴大图糊弄）

1. **所有架构元素必须 100% 原生可编辑**：
   - 面板标题 `(a)/(b)/(c)`、外层虚线/淡底阶段容器、圆角模块卡片、标签胶囊、数学公式与真上下标（`<a:rPr baseline="-25000">` / `"30000"`）、算子徽章（`⊕`/`⊙`/`+`）、正交实线/虚线带箭头连接线、图例条，**全部必须由 `python-pptx` 原生形状、文本框和原生折线箭头绘制**。
   - 用户在 PowerPoint / Keynote / WPS 中打开后，**可以任意点选修改每一个单词、移动每一个模块框、改任意色块配色与箭头位置**。
2. **仅真实摄影/3D 缩略图允许裁剪嵌入**：
   - 例如航拍语义地图、街景 RGB 帧、分割掩码图、3D 城市无人机/点云渲染缩略图等非矢量位图素材，使用 `scripts/pptx_toolkit.py crop` 从终版 PNG 精准裁出到 `<out_dir>/crops/` 后以小图嵌入。
   - `audit` 硬门控：**任意单张 `<p:pic>` 占整页面积超过 `45%`**、或原生形状数 `< 8`、或可编辑文本段 `< 12`，一律判 `FAIL` 拒收。
3. **Python 解释器解析顺序**：
   - 优先检测带 `python-pptx` 的解释器：先查 `python3 -c "import pptx"`，若无则使用 `/opt/miniconda3/bin/python3`（若均未安装，提示用户执行 `pip install python-pptx Pillow`）。

---

## 2. 按输入选择工作流（v1.2）

### Mode B：用户自有 `.pptx` 原稿非破坏式精修工作流

1. **先备份**。把原稿按版本完整复制到项目 `tmp/`，核对备份可打开。保留原文件，另存工作副本，记录原页序和形状位置。
2. 用 `python3 scripts/pptx_toolkit.py extract-palette original.pptx --json` 锁定填充、描边和文字原色。逐页比对预览，保留原拓扑、分组、2.5D 薄片、矩阵与波形，**绝不推倒重画**。
3. 在工作副本原位删除重复的顶部图名，修正连接线端帽、箭头方向与遮挡，同步 Method 公式号和符号。只调整受影响的对象，保留可编辑文本与原连接关系。
4. 工作副本通过 `audit` 后逐页 `render`，与原稿并排检查。用 `export-pdf --tight` 导出每页矢量稿，复查边距、字体和箭尖，保留精修 PPTX 与原稿备份。

### Mode A｜从终版 PNG 重构可编辑 PPTX

#### Step 4.1 准备派活单并调度 GPT-6.3-Astra（`--effort high`）

Gemini 将终版 PNG 路径、终版 Prompt 路径与画幅比例写入任务单 `<out_dir>/<slug>_pptx_task.md`，并执行（在 `# Context` 中直接给出终版 PNG 路径供 Astra 通过原生读图与 Pillow 精确采样颜色/裁剪坐标，避免 CLI `--attach` 参数被吞）：

```bash
bash ~/.local/bin/ask-sol --effort high \
  --spec <out_dir>/<slug>_pptx_task.md \
  --caller suhan-cvpr-fig \
  <work_dir>
```

#### 标准任务单模板（已按 `gpt-prompt-architect` 预编译）

```markdown
# Goal & Role
你是严格执行官 (GPT-6.3-Astra)，向总指挥 (Gemini) 汇报。唯一交付物：基于附件中的终版顶会配图 PNG，编写构建脚本 `<out_dir>/build_<slug>_pptx.py` 并生成 **100% 原生可编辑** 的 PowerPoint 文件 `<out_dir>/<slug>_v1.xxxx.pptx`（同时保留渲染预览 `<out_dir>/<slug>_v1.xxxx_pptx_preview.png`）。

# Context
- 终版视觉母版（已通过 `--attach` 传入）：`<abs_path_to_final_png>`（尺寸 `<W>x<H>`，宽高比 `<aspect>`）。
- 终版文字与结构事实表：`<abs_path_to_final_prompt_txt>`（以此为 100% 拼写与数学符号唯一权威，**若母版图存在任何极微小字形瑕疵如 `==`/`δ`/多余重复行，在 PPTX 中直接修正为标准正确文字与符号**）。
- 可复用工具库：`<SKILL_ROOT>/scripts/pptx_toolkit.py`（提供 `create_canvas`、`add_rounded_box`、`add_rich_text`、`add_arrow`、`add_badge_circle`、`add_cropped_image`，以及 CLI `crop` / `audit` / `render`）。
- 带 `python-pptx` 的 Python 解释器：`<PYTHON_PPTX_BIN>`（例如 `/opt/miniconda3/bin/python3`）。

# Constraints
- **画幅对齐**：按母版图精确宽高比建单页纯白画布（如 `13.333 in × 8.333 in` 对应 `1.6:1`，或 `13.333 in × 6.667 in` 对应 `2:1`）。
- **真可编辑底线**：面板标签、阶段虚线框、模块圆角卡片、算子圆圈、正交实线/虚线箭头、公式上下标（使用 `sub=True`/`sup=True` 写真 OOXML baseline）、图例全部用原生 `python-pptx` 对象构建；**严禁**把整张母版 PNG 或大块区域截图直接贴入 PPTX。
- **具象缩略图裁剪**：仅对母版中的真实摄影/地图/3D 场景小图使用 `pptx_toolkit.py crop` 裁至 `<out_dir>/crops/` 后用 `add_cropped_image` 嵌入对应占位框，保证单图占比远低于 20%。
- **强制 `Times New Roman` 字体与零溢出**：**全页每一个文本框与形状内的全部文字 run 必须显式设置为 `Times New Roman`**（面板标题、阶段标题与模块主名使用 **`Times New Roman` 加粗版（`bold=True`）**，常规标签与图例使用常规版（`bold=False`），数学变量字母使用斜体版（`italic=True`）），**严禁使用 `Arial`、`Helvetica`、`Calibri` 或未显式声明的主题继承字体**（`pptx_toolkit.py audit` 默认强制校验 `Times New Roman`，违规直接判 FAIL）。字号层次清晰（面板标题 15–18pt 加粗、模块主名 10–12pt 加粗、细节与公式 8.5–10pt、图例 9.5–10.5pt），所有框留足内边距、不截断、箭头绝不压字。
- **旧版归档**：若目录已有旧版 `<slug>_v*.pptx`，先移入 `<out_dir>/tmp/fig-iterations/`，绝不永久删除。

# Done When (Closed-Loop Verification)
1. 运行 `<PYTHON_PPTX_BIN> <out_dir>/build_<slug>_pptx.py` 成功生成 `<out_dir>/<slug>_v1.xxxx.pptx`。
2. 运行 OOXML 硬审计且退出码 `0`（`ok: true`）：
   `<PYTHON_PPTX_BIN> <SKILL_ROOT>/scripts/pptx_toolkit.py audit <out_dir>/<slug>_v1.xxxx.pptx --expected-aspect <aspect> --json`
3. 失败自治策略：若构建或 `audit` 报错，读取真实报错自主修复（最多 3 轮）；仍失败立即如实上报。（注：macOS 下 `ask-sol` 沙箱可能禁止 Chrome 启动，故真实渲染预览 `pptx_toolkit.py render` 由 Leader 在宿主机环境执行并亲自审图。）
```

#### Step 4.2 Gemini 视觉终审与闭环微调

1. Gemini 用 `read_file` **实际打开 `<out_dir>/<slug>_v1.xxxx_pptx_preview.png`**，与终版 PNG 并排比对：
   - 核对版式几何、低饱和配色、箭头方向/起终点、文字零溢出/零遮挡、数学上下标与英文拼写 100% 正确（且顺手清零了位图可能残留的微瑕）；
   - 核对 `audit` 返回的 `sp_count`、`cxn_count`、`text_run_count` 与 `max_pic_area_ratio`，确保 100% 真矢量可编辑。
2. 若发现局部错位、箭头偏离或文字折行挤压 → 向 GPT-6.3-Astra 下发定点微调指令（修改 `build_<slug>_pptx.py` 坐标/字号并重跑 `audit` + `render`，最多 2 轮）。
3. 达标后与终版 PNG 一同交付，并归档所有旧草稿与过渡脚本至 `<out_dir>/tmp/fig-iterations/`。

---

## 3. 内置 `T6` 原生矢量原语与多图无损合并（`v1.2`）

当采用 **`T6` Editorial Oral** 模板（详见 [T6 模板规范](template-t6-editorial-oral.md)）时，可直接在构建脚本中复用 `scripts/pptx_toolkit.py` 提供的零贴图原语：
- `T6_PALETTE`、`add_trapezoid`、`add_vertical_pill`、`add_zero_init_badge`、`add_stop_grad_badge`、`add_pastel_matrix(..., mask_diag=True)`、`add_isometric_slabs`、`add_vector_op_circle`、`add_flame_icon`（纯色填充，兼容 Chrome headless）、`add_snowflake_icon`、`add_lock_icon`。
- 多张单页纯矢量 PPTX 无损合并为 1 个总稿（保持 **`1.0×`** 原始尺寸并居中排布，自动重排唯一 ID 并统一 `Times New Roman` 字体）：
  ```bash
  python3 <SKILL_ROOT>/scripts/pptx_toolkit.py merge \
    fig1.pptx fig2.pptx fig3.pptx fig4.pptx \
    --out merged_4_figures.pptx --json
  ```

### 多图联动套件（1 总览 + N 模块图）与 Method 公式/符号 1:1 双向同步检查表

- [ ] 总览每个放大入口对应唯一模块图。按图号维护“模块名、输入输出、变量/维度、算子、公式号、Method 小节”对照表。
- [ ] **Method → 图**。逐项核对正文中相关变量的大小写、上下标、张量维度、分支方向、冻结与止梯状态。在图中用 `(Eq. k)` 引用长公式，单框公式最多一行、25 字符。
- [ ] **图 → Method**。逐个反查总览、模块图与图例中的符号、损失项和公式号，确认正文定义唯一、链接有效，删除孤立编号。正文重排后按最终编译编号再查一次。
- [ ] **合稿后**。核对页序、色板和符号一致性。逐页看双栏缩印图，并在 200% 放大下抽检实线、虚线及交汇区，确认零穿尖、零脱节、零遮字。

**100% 自包含构建脚本铁律**。并发构建时，每个 `build_<fig>_pptx.py` 自带本图布局、常量和入口，项目内仅导入公共 `pptx_toolkit.py`，严禁跨图脚本互相 `import`。单独运行每个脚本并审计，全部通过再合并。

## 4. v1.2 命令与交付核验

在技能根目录执行。单页默认第 1 页，`--slide` 从 1 开始，与 `--all-slides` 互斥。

```bash
tool=scripts/pptx_toolkit.py
python3 "$tool" extract-palette original.pptx --json
python3 "$tool" audit merged.pptx --json
python3 "$tool" render merged.pptx --slide 2 --out second.png --width 1920 --json
python3 "$tool" render merged.pptx --all-slides --out previews --json
python3 "$tool" export-pdf merged.pptx --slide 2 --out second.pdf --tight --pad-pt 4.0 --svg --png --json
python3 "$tool" export-pdf merged.pptx --all-slides --out figures.pdf --out-dir paper --tight --json
```

- `extract-palette` 仅用标准库读取所有页显式的 `a:srgbClr`。`fills`、`strokes`、`texts` 分别给出 Hex 和频次。`recommended` 从原色中选出粉彩、文字和描边候选。主题继承色需对照原稿核实。
- `render` 逐页校验 PNG 尺寸。`--all-slides --out previews` 写入 `previews/slide_1.png` 等，`--out overview.png` 则写入 `overview_slide1.png` 等。`preview_path` 保留首张路径，`preview_paths` 按页序列出全部结果。
- `export-pdf` 每页生成独立 PDF。默认保留画布，`--tight` 按图形、连线与箭头外沿裁剪，每边默认加 4 pt。`--svg` 保留含 `foreignObject` 的矢量文本，`--png` 另存 1.5× 预览。批量指定 `--out-dir paper` 时生成 `paper/fig1.pdf` 至 `paper/figN.pdf`，省略该参数则采用 `figures_slide1.pdf` 等名称。
- 优先由无头 Chrome 打印，失败时回退到 LibreOffice。回退紧裁剪需要 `python-pptx`，生成 PNG 还需 `pdftoppm`。在装有 Times New Roman 的主机核对 `pdfinfo` 页数和 `pdffonts` 嵌入状态，纯矢量图用 `pdfimages -list` 确认无位图。源稿含摄影缩略图时，该部分保留原位图。

### audit 三项新增门控与标题预警

| 字段 | 判定与处理 |
| --- | --- |
| `grad_fill_count` | 发现 `a:gradFill` 即 ERROR。改为 `a:solidFill`，避免 Chrome 失色。明确豁免用 `--allow-grad-fill`。 |
| `round_cap_arrow_count` | 箭头 `cap="rnd"` 即 ERROR，其余非 `flat` 或缺失端帽为 WARNING。`add_arrow(..., arrow_w="med", arrow_len="med")` 自动写入平端和三角箭头，SVG 回缩箭杆并使用平端。 |
| `forbidden_missing_glyphs` | Times New Roman 或默认字体命中 `∈⊕⊙∇⌊⌋✓ℝ∅⊥` 即 ERROR。用 `add_vector_op_circle` 或原生路径补绘，明确豁免用 `--allow-missing-glyphs`。 |
| `warnings` | 顶部 12% 内独立文本框宽度超过画布 50%、字号至少 16 pt 时预警。人工确认与 LaTeX `\caption{}` 重复即 FAIL，删除整图标题横幅。 |
