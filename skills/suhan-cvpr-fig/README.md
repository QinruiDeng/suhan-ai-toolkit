# suhan-cvpr-fig（`v1.2`）

**Suhan AI Team** 驱动的 CVPR / ICLR / NeurIPS / ICCV / ECCV 顶会论文主图（Framework Overview）与模块图（Module Diagram）闭环绘制与原生可编辑 PPTX / 矢量 PDF 导出 Skill。支持 **Mode A 从零绘建** 与 **Mode B 用户自有 `.pptx` 原稿非破坏式精修**；内置 **`T6` Editorial Oral** 高密度开放白底模板、数学级箭杆回缩防穿透修复、多页渲染（`render --slide/--all-slides`）、无白边紧裁剪纯矢量 PDF 导出（`export-pdf --tight`）、参考色板提取（`extract-palette`）、多图 **`1.0×` 无损合并（`merge`）**及防缺字/防渐变/防圆帽箭头 OOXML 硬审计（55 项单测全过）。

## 核心工作流

```text
用户论文 / PyTorch 源码
   │
   ▼  Phase 0 & 0.5（Gemini Leader）
读论文与源码提炼 Fact Sheet + 在线检索 https://fig.lingyansci.com 同领域顶会参考图
   │
   ▼  Phase 1 & 2（GPT Image 2.5 via spacetimeai.cc）
编译高精度英文蓝图 Prompt → 调度 gpt-image-2.5-sunburst / flare 生图与局部 edit 精修
   │
   ▼  Phase 3（Gemini 7 维视觉质检闭环，默认上限 4 轮）
read_file 实看成图 + inspect 白底/触边检测 → 不达标自动 edit 或重画，旧版归档至 tmp/fig-iterations/
   │
   ▼  Phase 4（GPT-6.3-Astra via ask-sol --effort high）
以终版 PNG 为母版重构 100% 原生可编辑 .pptx → OOXML 防伪造硬审计 → 渲染预览并由 Gemini 终检
   │
   ▼  Phase 5 交付
高清终版 PNG + 100% 原生可编辑 PPTX + 迭代归档 + LaTeX 插入代码
```

## 快速配置

1. 复制环境模板并填入你的 `spacetimeai.cc` API Key（`.env` 已被 `.gitignore` 严格排除，严禁提交到 Git）：
   ```bash
   cp .env.example .env
   chmod 600 .env
   # 编辑 .env 设置 SPACETIMEAI_API_KEY=sk-...
   ```
2. 确认 Python 环境具备 `Pillow` 与 `python-pptx`（生图 CLI 零第三方网络依赖；可编辑 PPTX 重构需 `python-pptx`）：
   ```bash
   pip install python-pptx Pillow
   ```
3. 连通性自检与单元测试：
   ```bash
   python3 scripts/generate_figure.py check --json
   python3 -m unittest discover -s scripts/tests -v
   ```

## 目录结构

```text
suhan-cvpr-fig/
├── SKILL.md                                   # Mode A/B 双轨端到端闭环规范 (v1.2)
├── CHANGELOG.md                               # 版本变更记录 (v1.0 → v1.2)
├── .env.example                               # SpacetimeAI API 配置模板（不含真实密钥）
├── references/
│   ├── lingyansci-style-grammar.md            # fig.lingyansci.com 8 维顶会视觉语法、T1–T6 版式与检索清单
│   ├── template-t6-editorial-oral.md          # 内置 T6 / T6-M Editorial Oral 模板规范与提示词
│   ├── assets/t6_template_preview.png         # 通用 T6 模板预览图（零论文隐私内容）
│   ├── prompt-engineering-gpt-image25.md      # GPT Image 2.5 生图/局部 edit/防多跳漂移规范
│   ├── cvpr-audit-rubric.md                   # Gemini 7 维视觉质检量表与闭环退出门控
│   ├── editable-pptx-export.md                # GPT-6.3-Astra 原生可编辑 PPTX 重构、T6 原语与 merge 规范
│   └── api-spec.md                            # spacetimeai.cc 参数契约、计费保护与排错手册
└── scripts/
    ├── generate_figure.py                     # check / generate / edit / inspect + 版本归档引擎
    ├── pptx_toolkit.py                        # 原生 PPTX / T6 矢量原语 + crop / audit / render(--slide/--all-slides) / export-pdf(--tight) / extract-palette / merge CLI
    ├── build_t6_demo_template.py              # 通用 T6 Editorial Oral 可编辑 PPTX 演示模板生成器
    └── tests/
        ├── test_generate_figure.py            # 28 项生图引擎单元测试
        └── test_pptx_toolkit.py               # PPTX 构建/防伪审计/裁剪/渲染单元测试
```
