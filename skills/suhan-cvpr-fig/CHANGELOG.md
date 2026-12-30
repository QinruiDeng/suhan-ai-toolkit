# Changelog — `suhan-cvpr-fig`

## v1.2 — 2026-12-30

基于 DualBridge 与 CREST-Net 两场端到端顶会四图套件实战复盘完成几何精度、多页矢量导出与复用工作流升级；旧版 v1.1 快照已无损归档至 `tmp/suhan-cvpr-fig-v1.1-backup/`。

- **修复箭头线杆穿透箭尖 Bug（DualBridge CF-02 / CREST CF-01）**：
  - `scripts/pptx_toolkit.py` 的 `add_arrow()` 强制写入 `<a:ln cap="flat"/>` 与显式 `w="med" len="med"`（支持 `arrow_w`/`arrow_len` 配置）；
  - 重构 `_shape_svg()` 箭头渲染，采用沿线段单位向量的数学精准回缩算法（`trim = min(2.8 * sw, 0.72 * seg_len)` + `stroke-linecap="butt"` + 锐利燕尾三角 `<marker>`），彻底根治线杆穿透箭尖与虚线毛刺。
- **扩展多页渲染、紧裁剪纯矢量 PDF 导出与参考色板提取（DualBridge CF-05 / CREST CF-01 & CF-03）**：
  - `pptx_toolkit.py render` 新增 `--slide <1-based>` 与 `--all-slides`；
  - 新增 `pptx_toolkit.py export-pdf <deck.pptx> (--out <fig.pdf> | --out-dir <dir> --all-slides) [--slide N] [--tight] [--pad-pt 4] [--svg] [--png] [--json]`，直出无多余白边、零栅格位图、嵌入 `Times New Roman` 的纯矢量 PDF 供 LaTeX `\includegraphics` 嵌入；
  - 新增 `pptx_toolkit.py extract-palette <ref.pptx> --json`，自动提取用户参考 PPT 的填充/描边/字色 Hex 色板。
- **升级 `audit()` 防坑硬门控与顶会美学规范（CF-01 / CF-03 / CF-04 / CF-05）**：
  - `audit()` 新增 `grad_fill_count == 0`（禁 `a:gradFill`）、`round_cap_arrow_count == 0`（禁 `cap="rnd"`）、`forbidden_missing_glyphs == 0`（拦截 macOS `Times New Roman` 缺字集 `∈⊕⊙∇⌊⌋✓ℝ∅⊥`）与画布顶部重复大标题横幅预警；
  - 全链路手册与模板删除「图顶端内置大标题」冲突要求，固化 **Mode B 用户自有 `.pptx` 原稿非破坏式精修**、**参考 PPT 复用三铁律（色板锁定/质感保真/四图四骨架）**、**1 总览 + N 模块图双向同步**、**去公式墙守则（Visual Flow > Formula Wall）**、**并发自包含构建脚本铁律**与 **`sunburst` HTTP 524 → `flare` 降级策略**；
  - 单元测试扩展至 **63 项**全部通过（覆盖原生表格与预设箭头形状导出、背景 `a:gradFill` 拦截、短箭头比例缩放与 `--out-dir` 独立调用），并完成 `build_t6_demo_template.py` 端到端 0 错误/0 告警审计与纯矢量 PDF 导出验证。

## v1.1 — 2026-12-29

- 内置 `T6` Editorial Oral 高密度开放白底主图与 `T6-M` 模块解剖模板（`references/template-t6-editorial-oral.md`、`scripts/build_t6_demo_template.py`），在 `pptx_toolkit.py` 新增梯形、竖向胶囊、多彩矩阵、2.5D 等距薄片、黑底 `0`/`sg` 微徽章、纯色火焰/雪花/锁头与无损 `1.0×` 多图合并 CLI `merge`；42 项单测通过。

## v1.0 — 2026-12-20

- 初始发布：`fig.lingyansci.com` 在线参考检索 + GPT Image 2.5（`sunburst`/`flare`）生图与局部 `edit` 精修 + Gemini 7 维质检闭环 + GPT-6.3-Astra 原生可编辑 `.pptx` 重构与 `Times New Roman` 硬审计。
