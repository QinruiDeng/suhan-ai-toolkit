---
name: suhan-ppt-skill
description: 为科研论文汇报、组会、开题与答辩制作或修改 100% 原生可编辑 PPTX。严格遵循“用户自有模板优先”原则，直接在用户提供的 .pptx 模板上非破坏式修改与扩展（无需默认覆盖为极简成电蓝），并内置电子科技大学（UESTC）三套备选风格、17 种科研证据布局、论文溯源术语规范、纯黑 CVPR 三线表、suhan-cvpr-fig 顶会原生可编辑架构图联动与项目 tmp/ 迭代归档标准。当用户提及 suhan ppt skill、成电 PPT、电子科大汇报 PPT、论文汇报 PPTX、组会/答辩 PPT 或基于自己模板修改汇报 PPT 时使用。
---

# suhan-ppt-skill（电子科技大学科研论文汇报 PPT Skill）

自包含、适配 macOS 的原生可编辑 `.pptx` 科研汇报技能。以 `zhusang-ppt-skill` 的科研质量契约与认可标杆机制为底座，融合头部 PPT Skill 的确定性构建、字号/容量底线与零依赖 OOXML 审计，**不依赖外部 `ppt-master` 或 Windows PowerPoint**。

## 1. 先确定当次任务（零默认污染原则）

- **不设默认时长、页数、固定大纲、研究方向或具体论文**。绝不将历史案例或模板示例的数据、结论带入新汇报。
- **简约优先与零冗余结构**：组会与学术汇报坚持“精炼简洁、留白大方”，绝非文字与元素越多越好；**默认不插入纯装饰性 `C03` Section 过渡页**（仅超长答辩或用户明确要求分章时才使用）。
- **自我介绍默认关闭**：仅用户明确要求时才读取 [个人介绍分支](references/profile.md)。
- **指标备注自动开启，全文演讲稿按需开启**：凡页面中出现评测指标（如 `SR / OSR / SPL / NE / IoU / AP` 等）或双口径对比，**自动在对应页的 PPT 演讲者备注（`notes_slide`）中逐项写清指标定义**，保持正文清爽；长段口述逐字稿仍仅在用户要求时生成，不主动加动画、配音或自动翻页。
- **用户自有模板优先（Template-First，不设默认极简成电蓝）**：
  - **首选路径（用户提供了 `.pptx` 模板或历史汇报）**：以用户当次提供的 `.pptx` 为唯一视觉母版，**直接沿用其模板母版、配色、封面/页眉/页脚骨架与版式，在其基础上非破坏式修改与增删页**并另存为新版本（纯局部改字/选页优先用 `scripts/edit_template.py`，多页重组或精雕原生图表时直接基于该模板 `.pptx` 加载编辑），**严禁擅自用极简成电蓝或其他内置风格覆盖用户自有模板**，绝不覆盖原模板文件。
  - **备选路径（仅当用户未提供任何模板时）**：不设默认强制风格，提供 3 套内置 UESTC 备选风格由用户选择——**`uestc-blue`**（成电蓝 `#004098` 简约学术风）、**`uestc-ginkgo`**（深海成电蓝 `#0B2D5C` + 银杏暖金 `#C88A1E` 现代科研风）、**`academic-red`**（学术红 `#A61C1C` 虚线框图风），均配备 UESTC 官方矢量校徽与深高院实景封面；若用户已指定风格则不重复确认。

## 2. 科研内容与视觉硬规范

- **论证质量与术语溯源底线**：制作前必读 [科研内容质量标准](references/content-quality.md)。每页只承载一个核心判断；**PPT 中出现的全部专有名词与核心术语必须严格来源于对应论文原文**（严禁生造伪学术黑话或申报书式套话），并在小字中结合具体研究任务场景自然解释清楚（严禁使用 `"直白："` 等生硬前缀）；正文采用客观学术语态，**严禁出现“我在……/我方/我计划”等第一人称表述**；“研究不足”与痛点归因须严格区分基线自身复现证据与后续年份文献，不提前混用；逐条通过**“替换论文名后这句话是否照样成立”**反水货检查。
- **证据优先、100% 原生可编辑与 CVPR 纯黑三线表**：原论文图、实验对比图与动态演示（GIF 等比最大化并排）优先承担证据；以双图展示为主的页面优先采用**“左图 + 右图 + 底部 1 行左对齐总结”**的极简结构，删去两侧文字墙与顶部冗余条件卡；**所有流程图、方法架构图、奖励公式与对比条形图必须用原生可编辑 PowerPoint 形状/表格/连接线与 `<a:rPr baseline>` 真上下标绘制**（需要顶会级复杂方法主图或模块图时，按 [suhan-cvpr-fig 联动规范](references/cvpr-fig-bridge.md) 调用 `suhan-cvpr-fig` 完成生图闭环并由 GPT-6.3-Astra 重构为 100% 原生可编辑 PPTX 嵌入，禁止拍扁成不可编辑 PNG）；关键数据页优先“图 + 表互补”，表格默认采用**经典纯黑 CVPR Booktabs 三线表**（顶底 `1.5 pt #000000`、表头中线 `0.75 pt #000000`、零竖线、零彩色底纹）。
- **中英文与排版铁律**：详见 [视觉与排版规范](references/visual-style.md)。**所有正文说明、卡片文字、图注与总结条一律左对齐**（严禁在窄框中多行居中）；中文默认统一使用**微软雅黑（`Microsoft YaHei`）**，**非封面英文与数字一律显式拆分为 `Times New Roman`**；主张句显式设置 `bold=True` 与主题强调色；投屏正文最小 `14pt`（推荐 `15–18pt`）、页脚参考文献 `10.5–12pt`；**严禁用省略号 `...` 硬截断句子**，超长时优先提炼改写或拆页。
- **参考文献规范（Google Scholar · 纯 `Times New Roman`）**：需要引用的页面页脚统一使用 `Reference: ` + 标准英文 Google Scholar 引文格式（`Author et al. (Year). Title. Venue.`，≤ 235 字符），**整段显式设置 `lang="en-US"` 与 `Times New Roman`**，确保标点与字母均为标准西文衬线体（无需引用的页面留空，不机械强加）。
- **版本迭代归档至项目 `tmp/` 目录**：每次在同一项目文件夹内进行 PPT 更新迭代时，凡是被新版本替代的废弃老旧文件（旧版 `.pptx`、旧版 `deck_spec*.json`、`audit*.json`、`role-*.json`、旧版 `preview*/`、旧版临时脚本与废弃配图），**必须统一移入该项目目录下的 `tmp/` 文件夹**，保持项目根目录整洁、仅保留当前最新成品与活跃脚本（严禁散落一堆旧版本，也不随意永久删毁）。
- **17 种科研证据布局**：按证据关系从 [学术证据布局库](references/academic-layouts.md)（`L01–L17`）选型，严禁连续 3 页机械重复同一双栏或三卡片结构。

## 3. 端到端标准工作流（5 步门控）

详细命令与返工边界见 [制作与验收流程](references/workflow.md)：

1. **读材料与定大纲**：读取当前论文/笔记/要求；产出逐页“页面判断—原图/表证据—布局 `Lxx`—拆页评估”大纲（草稿阶段严禁提前写最终 `.pptx`），非委托模式下与用户对齐。
2. **标杆对照（若已归档 Golden Case）**：检查 `assets/catalog.json` 中是否登记认可成品；若有，开工前必须实际打开其 `overview.png` 与关键单页对照，但严禁复用旧内容（`content_reuse: false`）。
3. **基于模板修改或新建构建 `.pptx`（按需联动 `suhan-cvpr-fig`）**：
   - **顶会架构图/模块图按需前置生成**：若汇报缺少高清方法主图或模块细节图（如自研算法、PyTorch 代码或开题/答辩），先按 [suhan-cvpr-fig 联动规范](references/cvpr-fig-bridge.md) 联动 `suhan-cvpr-fig` 产出终检通过的原生可编辑 `.pptx`（优先 Mode A 原生融合，快捷场景可选 Mode B 等比嵌入）。
   - **已有用户模板（首选）**：直接以用户提供的 `.pptx` 为底版另存编辑（局部改字/选页用 `scripts/edit_template.py <user_template.pptx> edits.json -o output/<deck>.pptx`；多页重排与原生图表绘制直接基于该模板母版与配色扩展，不覆盖原模板，也不重置为内置风格）。
   - **无用户模板（备选新建）**：按 [JSON 规格契约](references/deck-spec-schema.md) 写出 `deck_spec.json` 与 `role-contract.json`，执行：
     ```bash
     python3 <SKILL_ROOT>/scripts/build_deck.py deck_spec.json -o output/<deck>.pptx --role-contract output/role-contract.json
     ```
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
- 顶会架构图联动（`suhan-cvpr-fig`）：[references/cvpr-fig-bridge.md](references/cvpr-fig-bridge.md)
- 个人介绍分支（默认关闭）：[references/profile.md](references/profile.md)
