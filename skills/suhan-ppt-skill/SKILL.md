---
name: suhan-ppt-skill
description: 为电子科技大学（UESTC）科研论文汇报、组会、开题与答辩制作或修改 100% 原生可编辑 PPTX，统一成电蓝（默认）或学术红双套视觉规范、17 种科研证据布局、中英混排字体与学术论证质量标准。当用户提及 suhan ppt skill、成电 PPT、电子科大汇报 PPT、论文汇报 PPTX、组会/答辩 PPT 或沿用本套科研模板时使用。
---

# suhan-ppt-skill（电子科技大学科研论文汇报 PPT Skill）

自包含、适配 macOS 的原生可编辑 `.pptx` 科研汇报技能。以 `zhusang-ppt-skill` 的科研质量契约与认可标杆机制为底座，融合头部 PPT Skill 的确定性构建、字号/容量底线与零依赖 OOXML 审计，**不依赖外部 `ppt-master` 或 Windows PowerPoint**。

## 1. 先确定当次任务（零默认污染原则）

- **不设默认时长、页数、固定大纲、研究方向或具体论文**。绝不将历史案例或模板示例的数据、结论带入新汇报。
- **自我介绍默认关闭**：仅用户明确要求时才读取 [个人介绍分支](references/profile.md)。
- **口述备注默认关闭**：仅用户明确要求演讲稿/备注时才生成自然第一人称读图备注，不主动加动画、配音或自动翻页。
- **三套官方风格选择（均配备 UESTC 官方矢量校徽与深高院实景封面）**：
  - **`uestc-blue`（成电蓝，默认）**：经典学术蓝体系（主色 `#004098` / `#1D4E89`、浅蓝辅色、编号章节徽章、干净白底），支持完整 `L01–L17` 学术证据布局。
  - **`uestc-ginkgo`（成电银杏金 × 深蓝，现代科研风）**：深海成电蓝 `#0B2D5C` + 银杏暖金 `#C88A1E` 点缀、无重框极简顶线卡片、三线表风味表格、右侧深高院建筑画框封面。
  - **`academic-red`（学术红，可选）**：深学术红 `#A61C1C` 虚线框图体系 + 同样 `L01–L17` 布局，首尾页仍统一采用电子科技大学标准封面与致谢页。
  - 用户未指定风格且非整体委托时，说明默认成电蓝并给出银杏金与学术红备选；已指定则不重复确认。
- **修改现有 PPTX**：以用户当次提供的最新 `.pptx` 为唯一依据，优先用 `scripts/edit_template.py` 做非破坏式局部修改并另存，绝不覆盖原文件或破坏用户手调版式。

## 2. 科研内容与视觉硬规范

- **论证质量底线**：制作前必读 [科研内容质量标准](references/content-quality.md)。每页只承载一个核心判断；“研究不足”必须满足 `论文依据 → 证据缺口 → 受限结论`；“启发”按用户要求严格停留在 `思路 / 设计 / 验证` 对应层级；逐条通过**“替换论文名后这句话是否照样成立”**反水货检查。
- **证据优先与原图保护**：原论文图、表、框架优先承担证据；多面板过密时按子结论拆页，保留图例、坐标与必要上下文；汇报自身算法/具身系统且缺少高清架构图时，按 [paper-graph 联动规范](references/paper-graph-bridge.md) 调用 `suhan-paper-graph`。
- **中英文与排版铁律**：详见 [视觉与排版规范](references/visual-style.md)。中文默认统一使用**微软雅黑（`Microsoft YaHei`）**（允许按需选用等线 `DengXian` / 黑体 `SimHei` / 楷体 `KaiTi` / 宋体 `SimSun` 等微软系列中文字体），**非封面英文与数字一律显式拆分为 `Times New Roman`**；主张句显式设置 `bold=True` 与主题强调色；投屏正文最小 `14pt`（推荐 `15–18pt`）、页脚来源 `10.5–12pt`；**严禁用省略号 `...` 硬截断句子**，超长时优先提炼改写或拆页。
- **来源规范**：需要来源的页面统一写 `来源：对应论文的完整名称`，不拼接图表号、章节号或页码；不机械给每页强加来源。
- **17 种科研证据布局**：按证据关系从 [学术证据布局库](references/academic-layouts.md)（`L01–L17`）选型，严禁连续 3 页机械重复同一双栏或三卡片结构。

## 3. 端到端标准工作流（5 步门控）

详细命令与返工边界见 [制作与验收流程](references/workflow.md)：

1. **读材料与定大纲**：读取当前论文/笔记/要求；产出逐页“页面判断—原图/表证据—布局 `Lxx`—拆页评估”大纲（草稿阶段严禁提前写最终 `.pptx`），非委托模式下与用户对齐。
2. **标杆对照（若已归档 Golden Case）**：检查 `assets/catalog.json` 中是否登记认可成品；若有，开工前必须实际打开其 `overview.png` 与关键单页对照，但严禁复用旧内容（`content_reuse: false`）。
3. **编写规格与构建 `.pptx`**：按 [JSON 规格契约](references/deck-spec-schema.md) 写出 `deck_spec.json` 与 `role-contract.json`，执行：
   ```bash
   python3 <SKILL_ROOT>/scripts/build_deck.py deck_spec.json -o output/<deck>.pptx --role-contract output/role-contract.json
   ```
   （已有模板纯文字替换改用 `scripts/edit_template.py`。）
4. **机器硬审计（零依赖 OOXML）**：
   ```bash
   python3 <SKILL_ROOT>/scripts/audit_pptx.py output/<deck>.pptx --output output/audit.json
   python3 <SKILL_ROOT>/scripts/audit_roles.py output/<deck>.pptx output/role-contract.json --output output/role-audit.json
   ```
   （审计内置空模板本身时追加 `--allow-template-placeholders`；成品汇报严禁开启该开关。）继承未知字体/字重不等于通过；报错必须修复后重跑。
5. **渲染预览与视觉终检**：
   ```bash
   python3 <SKILL_ROOT>/scripts/render_previews.py output/<deck>.pptx output/preview --spec deck_spec.json
   ```
   打开 `output/preview/overview.png` 及关键单页做视觉核查（对齐、遮挡、裁切、字重层级、证据占比）。最多返工 2 轮，仍不达标须如实报告阻塞项，绝不将仅过脚本的产物伪报为视觉达标。

## 4. 资源导航（Single Authoritative Home）

- 资产索引：[assets/catalog.json](assets/catalog.json)（UESTC 校徽、三套原生 `.pptx` 模板、认可案例登记）
- 流程与门控：[references/workflow.md](references/workflow.md)
- 视觉与字体：[references/visual-style.md](references/visual-style.md)
- 17 种学术布局：[references/academic-layouts.md](references/academic-layouts.md)
- 科研论证标准：[references/content-quality.md](references/content-quality.md)
- 规格与契约 Schema：[references/deck-spec-schema.md](references/deck-spec-schema.md)
- 架构图联动：[references/paper-graph-bridge.md](references/paper-graph-bridge.md)
- 个人介绍分支（默认关闭）：[references/profile.md](references/profile.md)
