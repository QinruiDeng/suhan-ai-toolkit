# suhan-ppt-skill（电子科技大学科研论文汇报 PPT Skill）

面向电子科技大学（UESTC）科研论文精读、组会汇报、开题与答辩的自包含原生 `.pptx` Agent Skill。以 `zhusang-ppt-skill` 的科研论证与标杆审计机制为底座，融合头部开源 PPT Skill 的工程化实践，**不依赖外部 `ppt-master` 或 Windows PowerPoint**，在 macOS / Linux / Windows 均可一键生成 **100% 原生可编辑 PPTX**。

## 三套内置官方风格

| 主题 ID | 视觉风格 | 核心特征 | 预览总览 |
|---|---|---|---|
| **`uestc-blue`**（默认） | 成电蓝 · 经典学术风 | 成电蓝 `#004098` 主色、官方矢量校徽与郭沫若书法横标、电深实景大楼封面、圆角章节徽章、17 种科研证据布局 | [21 页总览](assets/templates/uestc-blue-layouts-overview.png) |
| **`uestc-ginkgo`** | 成电银杏金 × 深蓝 · 现代科研风 | 深海成电蓝 `#0B2D5C` + 银杏暖金 `#C88A1E`、右侧全出血斜切电深大楼封面、无重框顶线卡片、三线表风味表格 | [21 页总览](assets/templates/uestc-ginkgo-layouts-overview.png) |
| **`academic-red`** | 学术红 · 科研虚线框图风 | 学术红 `#A61C1C` 圆角虚线框图与嵌顶红标签、共用 UESTC 官方封面与致谢末页 | [21 页总览](assets/templates/academic-red-layouts-overview.png) |

### 封面效果预览

| 成电蓝（默认） | 成电银杏金 × 深蓝（全出血斜切） |
|---|---|
| ![成电蓝封面](assets/templates/uestc-blue-cover-preview.png) | ![银杏金封面](assets/templates/uestc-ginkgo-cover-preview.png) |

## 核心特性

1. **电子科技大学官方视觉资产**：内置官方矢量渲染圆徽、郭沫若书法横标、以及电子科技大学（深圳）高等研究院实景大楼封面底图；全部模板保留干净占位符（`[汇报人]`、`[指导老师]`、`[学院名称]`），零个人隐私残留。
2. **17 种科研证据布局（`L01–L17`）+ 4 种结构页（`C01–C04`）**：覆盖双输入方法框架、多面板消融矩阵、三线对比表、阶段流程、证据缺口与结论边界、里程碑甘特图等典型论文汇报场景。
3. **严格中英文混排与微软系字体**：默认中文微软雅黑（`Microsoft YaHei`，允许微软全系中文字体），非封面英文与数字自动按字符拆 run 设为 `Times New Roman`，绝不依赖未解析主题继承。
4. **零依赖 OOXML 硬审计 + 主张句角色契约**：`audit_pptx.py` 与 `audit_roles.py` 仅用 Python 标准库直拆 OOXML，校验中英字体、来源格式、占位符残留、省略号截断及每页主张句显式加粗/主色。
5. **跨平台预览与科研质量标准**：支持 `LibreOffice` 或 OOXML + Headless Chrome 导出 1600×900 逐页 PNG 与 3 列总览图；内置“不足三段链 / 启发三层级 / 换论文名试金石”内容质量规范及 `suhan-paper-graph` 架构图联动协议。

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
