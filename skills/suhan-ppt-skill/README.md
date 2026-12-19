# suhan-ppt-skill（科研论文汇报 PPT Skill）

面向科研论文精读、组会汇报、开题与答辩的自包含原生 `.pptx` Agent Skill。**严格遵循“用户自有模板优先”原则**——直接在用户提供的 `.pptx` 模板上进行非破坏式修改与扩展（不设默认极简成电蓝覆盖用户风格），同时内置电子科技大学（UESTC）三套备选风格，**不依赖外部 `ppt-master` 或 Windows PowerPoint**，在 macOS / Linux / Windows 均可输出 **100% 原生可编辑 PPTX**。

## 模板策略：用户模板优先 + 三套内置备选风格

- **首选（用户自带模板）**：提供自己的 `.pptx` 模板或历史汇报时，直接沿用其母版、配色、封面与页眉页脚骨架进行修改与增删页，仅统一注入科研论证、排版、三线表与原生可编辑图形规范。
- **备选（无自带模板时择一，不设默认）**：

| 主题 ID | 视觉风格 | 核心特征 | 预览总览 |
|---|---|---|---|
| **`uestc-blue`** | 成电蓝 · 经典学术风 | 成电蓝 `#004098` 主色、官方矢量校徽与郭沫若书法横标、电深实景大楼封面、圆角章节徽章、17 种科研证据布局 | [21 页总览](assets/templates/uestc-blue-layouts-overview.png) |
| **`uestc-ginkgo`** | 成电银杏金 × 深蓝 · 现代科研风 | 深海成电蓝 `#0B2D5C` + 银杏暖金 `#C88A1E`、右侧全出血斜切电深大楼封面、无重框顶线卡片、三线表风味表格 | [21 页总览](assets/templates/uestc-ginkgo-layouts-overview.png) |
| **`academic-red`** | 学术红 · 科研虚线框图风 | 学术红 `#A61C1C` 圆角虚线框图与嵌顶红标签、共用 UESTC 官方封面与致谢末页 | [21 页总览](assets/templates/academic-red-layouts-overview.png) |

### 内置备选封面预览

| 成电蓝（内置备选） | 成电银杏金 × 深蓝（内置备选） |
|---|---|
| ![成电蓝封面](assets/templates/uestc-blue-cover-preview.png) | ![银杏金封面](assets/templates/uestc-ginkgo-cover-preview.png) |

## 核心特性

1. **用户模板优先 + 非破坏式编辑**：默认尊重并直接修改用户自带 `.pptx` 模板，不强行重置视觉风格；无模板时提供三套 UESTC 官方视觉备选模板（内置矢量校徽、书法横标与电深实景大楼，零个人隐私残留）。
2. **组会汇报精炼规范与论文术语溯源**：默认不插入纯装饰性章节过渡页，正文左对齐、去第一人称与 AI 申报书腔；**全部专有名词严格来源于论文原文**并在小字结合任务场景自然解释（禁用 `"直白："` 标签）；页面涉及评测指标时自动在演讲者备注（`notes_slide`）写入指标定义。
3. **100% 原生可编辑图形 + `suhan-cvpr-fig` 联动 + 纯黑 CVPR 三线表**：流程图、架构图、奖励公式与条形图全部用原生 PowerPoint 形状/连接线与真上下标绘制；需要高密度顶会方法主图或模块图时，可直接联动 [`suhan-cvpr-fig`](../suhan-cvpr-fig) 完成 `fig.lingyansci.com` 参考构图 + GPT Image 2.5 精修 + GPT-6.3-Astra 原生可编辑 PPTX 重构并合入汇报页；关键数据表格采用经典纯黑 CVPR Booktabs 三线表（零竖线、零彩色底纹）。
4. **严格中英文混排、Google Scholar 参考文献与零依赖 OOXML 硬审计**：中文微软雅黑，非封面英文/数字显式拆分为 `Times New Roman`，页脚参考文献统一为纯 `Times New Roman` 的 `Reference: Author et al. (Year). Title. Venue.`；`audit_pptx.py` 与 `audit_roles.py` 仅用 Python 标准库直拆 OOXML，支持用户自定义模板主色校验。
5. **跨平台预览与项目 `tmp/` 迭代归档**：支持 `LibreOffice` 或 OOXML + Headless Chrome 导出 1600×900 逐页 PNG 与 3 列总览图；每次迭代替换的旧版 `.pptx`、规格、审计与预览文件统一归档至当前项目目录下的 `tmp/` 文件夹，保持活跃目录整洁且不丢历史。

## 快速使用

```bash
# 安装轻量依赖
pip install python-pptx Pillow

# 1. 从 deck_spec.json 构建原生可编辑 PPTX
python3 scripts/build_deck.py deck_spec.json -o output/report.pptx --role-contract output/role-contract.json

# 2. 基于已有模板做非破坏式局部替换与选页（默认拦截多匹配防误改）
python3 scripts/edit_template.py assets/templates/uestc-ginkgo-layouts.pptx edits.json -o output/report_edited.pptx

# 3. 零依赖 OOXML 字体/来源/占位符与主张句角色审计
python3 -S scripts/audit_pptx.py output/report.pptx --output output/audit.json
python3 -S scripts/audit_roles.py output/report.pptx output/role-contract.json --output output/role-audit.json
# （审计内置空模板本身时请加 --allow-template-placeholders）

# 4. 导出逐页 PNG 与 21 页总览图
python3 scripts/render_previews.py output/report.pptx output/preview --spec deck_spec.json

# 5. 一键重建全部 4 套内置模板
python3 scripts/build_deck.py --emit-builtin-templates
```

## 目录结构

```text
suhan-ppt-skill/
├── SKILL.md                  # 精简编排总纲（Agent 入口）
├── README.md                 # 本说明文档
├── assets/
│   ├── catalog.json          # 模板、布局、配色与标杆资产索引
│   ├── uestc/                # UESTC 官方矢量校徽、书法横标、电深大楼与背景资产
│   └── templates/            # 4 套即用原生 .pptx 模板 + .spec.json + 预览总览图
├── references/               # 单点权威规范（流程、视觉、17布局、科研内容质量、Schema、架构图联动）
└── scripts/                  # build_deck / edit_template / audit_pptx / audit_roles / render_previews
```
