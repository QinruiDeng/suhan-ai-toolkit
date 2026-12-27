---
name: suhan-paper-research
description: 普适性（领域无关）科研论文深度调研、1–5 大类 × 细分小方向动态聚类、单篇 5 项硬性证据卡（论文链接/GitHub 源码/数据集链接/摘要/创新点）、技术演进树、可证伪 Research Gap 雷达、复现门槛评估与 v1.xxxx 版本化报告导出技能。内置 VLN 21 篇偏数学化前沿精读预设库，并可通过标准接口联动 suhan-ai-team 与 internal-paper-writing-v2-1。每当用户要求调研任意科研大方向论文、梳理大类与小方向聚类、深挖论文创新点/开源代码/数据集，或为开题/论文写作/PyTorch 复现准备文献综述时触发。
---

# Suhan Paper Research — 普适性科研文献调研与选题雷达技能

吸收市面上 8 款代表性科研 Skill / Deep Research 框架（详参 [references/benchmark_skills_analysis.md](references/benchmark_skills_analysis.md)）的核心工程实践，适用于**任意科研方向**（具身智能/VLN/VLA、世界模型、3DGS、多模态推理、强化学习等）。

---

## 一、9 步标准化防幻觉调研流程

每次接到用户的大方向调研需求，依次执行以下 9 步（不跳步、不编造）：

1. **确定范围**：明确用户研究大方向、目标年份窗口（默认近 2–3 年前沿 + 经典里程碑）、关注偏重（理论/工程/真机）以及是否命中内置领域预设（例如 VLN 方向可直接参考 [references/presets/vln_frontier_papers.md](references/presets/vln_frontier_papers.md) 的 21 篇偏数学化精读库作为基线）。
2. **多源快速召回（引擎 1：`scripts/paper_scout.py`）**：
   运行内置纯 Python 3 标准库四源检索工具（arXiv + OpenAlex + Semantic Scholar + Crossref，零第三方依赖，自带 429 限流退避与优雅降级）：
   ```bash
   python3 scripts/paper_scout.py \
     --topic "<用户研究大方向>" \
     --since 2024 \
     --top 20 \
     --sources arxiv,openalex,s2,crossref \
     --format all \
     --out ./paper_survey_outputs
   ```
   - 如已确定该领域的专属两级分类，可通过 `--taxonomy <taxonomy.json>` 传入 1–5 大类 × 小方向规则；
   - 自动按 **`v1.0001`、`v1.0002`…**（`--bump major` 升为 `v2.0000`）导出 `survey_report_v1.xxxx.md`、`papers_v1.xxxx.json`、`references_v1.xxxx.bib`，并在新版本提交成功后自动将前代版本产物归档移入该项目目录的 `tmp/suhan-paper-research/`（可通过 `--tmp-dir` 显式指定项目 `tmp/` 路径）。
3. **版本对齐与跨源去重**：优先按 `DOI` / `arXiv ID` / 规范化标题对齐，区分正式录用顶会与 `arXiv preprint`，绝不把预印本脑补成顶会录用。
4. **深度原文取证（引擎 2：按需调用 `suhan-ai-team` 的 GPT-6.3-Astra `high`，多篇可 `--fleet` 并发）**：
   对于筛选出的核心代表论文，若摘要未披露 GitHub 仓库、数据集官方链接或完整创新点清单，**通过标准接口调用 Astra (`high`) 联网核验原文**（论文数量多时可用 `ask-sol --fleet` 拆成多个并发 `--research` Worker 提速）：
   ```bash
   bash ~/.local/bin/ask-sol --research --effort high \
     --caller suhan-paper-research --json <project_dir> \
     "逐篇联网核验以下论文的正式发表状态、论文链接、真实 GitHub 源码链接、数据集官方链接，并忠实提取原文 Introduction 中列出的全部创新点（查不到直说信息不足，严禁编造）：..."
   ```
5. **1–5 大类 → 小方向动态聚类**：
   - 使用单一主轴（默认按「解决的核心技术瓶颈」；用户指定比较方法时按「核心机制」）归纳为 **1–5 个大类**；
   - 每个大类下拆分为 **2–4 个细分小方向**；每篇论文只有 **1 个主归属**（跨路线贡献用次标签标出）；单篇先导论文明确标记，不硬凑空类。
6. **单篇 5 项硬性证据卡 + 偏数学化模块解析 + 复现雷达**：
   - **每篇论文必须逐项列出 5 项硬性信息**（完整模板见 [references/output_template.md](references/output_template.md)）：
     1. **论文链接**（优先正式出版/DOI/arXiv URL）
     2. **GitHub 源码链接**（核验真实仓库；未开源写 `未公开 / 未查到`）
     3. **数据集链接**（评测/发布的核心数据集官网、GitHub 或 HuggingFace 链接）
     4. **摘要**（精炼中文摘要 + 关键实验结论）
     5. **论文所提到的创新点**（忠实列出原文明确提出的**每一条**创新点，区分“原文明确宣称”与“仅基于摘要初提”）
   - 涉及方法深读时，逐模块给出**偏数学化形式化表达**（输入/输出张量或状态空间、核心方程/损失函数与解决的痛点）。
   - 附带**复现门槛与算力评级**：分别评估「推理/评测复跑」与「从头训练」的门槛（低/中/高/信息不足）与是否适合作为硕士论文 Baseline 魔改。
7. **技术演进脉络 + 可证伪 Research Gap 雷达**：
   - 用 **Mermaid 演进图** 梳理前序瓶颈 → 后续机制改变（作者明确继承画实线，综述机制推断画虚线）；
   - 提出 **2–3 条可证伪的 Research Gap**：每条写明近邻论文、未覆盖条件、最强反例及最小验证实验（基线、数据、指标、算力预算）。
8. **最优切入小方向决策卡（必交付项，直接服务开题与模块设计）**：
   - 结合用户算力、仿真/真机条件与发论文目标，在报告中（或同步导出独立文件 `focus_direction_brief_v1.xxxx.md`）必须交付以下 4 项：
     1. **锁定 1 个具体、可行且处于当前热点的细分小方向**（说明为何好发论文及与用户条件的匹配度）；
     2. **拆解该小方向目前的痛点（至少 3 个）**，写法必须直接面向后续模块设计；
     3. **逐痛点总结现有具体解决方法**：必须具体到**某篇论文中的具体方法/模块名称与核心机制**，并附上**经核验的论文直接下载链接（PDF / arXiv / 官方页面）**；
     4. **精选 3–4 篇核心必精读论文清单**：给出建议精读顺序、论文下载链接、开源代码链接以及每篇“读完应吸收的核心模块/代码资产”。
   - **【专有名词通俗释义规范】**：在阐述「细分小方向」「核心痛点」「论文具体方法」时，保持专业克制的学术行文，但凡首次出现专有名词或英文缩写（如 GRPO、参照系、SoM、CEM、TTA、6-DoF 等），须自然附带简明通俗的解释与贴切的场景示例，帮助读者快速建立直觉，避免纯术语堆砌（文档中勿使用“大白话”等口语化标签）。
9. **交付前引用反查与前代文件归档（移入项目 `tmp/`）**：
   - 核对报告正文、矩阵、演进图、Gap 表与最优小方向决策卡中的每篇论文 ID 均在 `references_v1.xxxx.bib` 与 `papers_v1.xxxx.json` 中存在且链接有效；明确汇报纳入篇数、已核验数、仅摘要数与来源警告。
   - **迭代旧版归档铁律**：每次使用本 Skill 进行调研更新迭代并验证新版本产物完整后，所有被替代的**废弃文件、老旧文件与前代版本文件**（包括前代 `survey_report_v1.xxxx.md`、`papers_v1.xxxx.json`、`references_v1.xxxx.bib`、`focus_direction_brief_v1.xxxx.md` 及废弃中间草稿/临时检索文件），一律**移入该项目目录的 `tmp/` 文件夹**（默认 `<project>/tmp/suhan-paper-research/`，保留原文件名或加时间戳防覆盖），**严禁直接永久删除**，也不移入系统废纸篓。新版本验证未通过前不得提前移出可用前代文件；活动目录始终保留最新有效版本与 `versions.json`。

---

## 二、与其他独立 Skill 的解耦联动

本 Skill 保持完全独立，通过标准文件与 CLI 接口按需联动：
- **向上联动 `suhan-ai-team` (`ask-sol v2.5.0`)**：单路用 `--research --effort high` 或多路线用 `--fleet` 并发多个 Astra 做深度原文/代码/数据集核验；选中目标基线论文后，直接把 GitHub 仓库与数学模块整理成 `--spec` 或 `--fleet` 任务单派给 **GPT-6.3-Astra (`high`)** 用 PyTorch 复现。
- **向下联动 `suhan-paper-writing`**：本 Skill 导出的 `references_v1.xxxx.bib` 与 `papers_v1.xxxx.json` 可直接作为写 Related Work 与全量 Google Scholar 引文核验的输入。
