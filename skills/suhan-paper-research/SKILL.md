---
name: suhan-paper-research
description: 普适性（领域无关）科研论文深度调研、跨方向融合选题、双路并发红队审查与顶会全开源落地筛查技能。涵盖 9 步防幻觉调研流程、1–5 大类 × 细分小方向动态聚类、单篇 5 项硬性证据卡、顶会/预印本硬隔离、源码逐仓静态一票否决核验、本地复现日志离线定量诊断、硬件可行性与先证伪后重训立项闸门、v1.xxxx 版本化导出、零断链自动化审计与项目 tmp/ 归档。内置 VLN 21 篇偏数学化前沿精读预设库，并可通过标准接口联动 suhan-ai-team（--fleet 并发）与 suhan-paper-writing。每当用户要求调研任意科研大方向论文、将新方向融入既有研究主线、红队审查选题痛点与开源方案、评估硬件可行性或为开题/投稿 CCF-B 以上论文做文献综述时触发。
---

# Suhan Paper Research（v1.5）— 普适性科研文献调研、红队审查、原创性边界预检与开源落地方案技能

吸收市面上 8 款代表性科研 Skill / Deep Research 框架（详参 [references/benchmark_skills_analysis.md](references/benchmark_skills_analysis.md)）与多轮 CCF-A/B 科研选题红队实战方法论（详参 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md)），适用于**任意科研方向**（具身智能/VLN/VLA、世界模型、3DGS、多模态推理、强化学习、检测分割等）。

---

## 一、9 步标准化防幻觉调研与红队审查流程

每次接到用户的科研调研、跨方向融合或选题痛点审查需求，依次执行以下 9 步（不跳步、不编造）：

1. **确定范围与主线继承**：
   - 明确研究大方向、目标年份窗口（默认近 2–3 年前沿 + 经典里程碑）、目标投稿档次（如 CCF-B/A 顶会顶刊）、硬件算力与仿真/真机约束，以及是否命中内置领域预设（例如 VLN 方向可参考 [references/presets/vln_frontier_papers.md](references/presets/vln_frontier_papers.md)）。
   - **既有资产优先继承**：若工作区已有前期调研报告、痛点手册或本地基线复现结果，先完整读取并继承为根基，再围绕主线做增量融合或红队纠偏，不另起炉灶丢弃已有成果。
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
   - 自动按 **`v1.0001`、`v1.0002`…**（`--bump major` 升为 `v2.0000`）导出 `survey_report_v1.xxxx.md`、`papers_v1.xxxx.json`、`references_v1.xxxx.bib`，并在新版本提交成功后自动将前代版本产物归档移入该项目目录的 `tmp/suhan-paper-research/`（可通过 `--tmp-dir` 显式指定）。
3. **版本对齐与「顶刊顶会 vs 预印本」硬隔离**：
   - 优先按 `DOI` / `arXiv ID` / 规范化标题对齐；
   - **正式录用硬核查**：严禁轻信社区整理清单（如飞书/Awesome 列表）或作者自标会议标签；凡作为主痛点或正式方案依据的“顶会/顶刊”，必须经官方录用名单、CVF OpenAccess、OpenReview、PMLR、ACL Anthology、AAAI OJS、NeurIPS/ECCV Accepted Papers 或出版商 DOI 独立核验并附出处 URL。
   - **双区硬隔离**：未独立证实的 `arXiv preprint` 严禁混入顶会主证据表或顶会开源方案表，一律隔离在「撞车预警与最新预印本备查区」。
4. **深度原文取证与双路并发红队审查（引擎 2：`suhan-ai-team` 的 GPT-6.3-Astra `high`）**：
   - **单路轻量核验**：常规补齐论文链接、源码、数据集与原文 Introduction 创新点，通过标准接口调用单路 `ask-sol --research --effort high`：
     ```bash
     bash ~/.local/bin/ask-sol --research --effort high \
       --caller suhan-paper-research --json <project_dir> \
       "逐篇联网核验以下论文的正式发表状态、论文链接、真实 GitHub 源码链接、数据集官方链接，并忠实提取原文 Introduction 中列出的全部创新点（查不到直说信息不足，严禁编造）：..."
     ```
   - **双路并发红队审查（高标准开题 / 投稿 CCF-B 以上 / 要求全开源方案时强烈推荐）**：按 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md) 使用 `ask-sol --fleet --max-parallel 2` 并行派发两路只读正交 Astra (`high`)（每路提示词均经 `gpt-prompt-architect` 编译）：
     - **Worker 1（`audit-painpoints` · 顶会痛点红队）**：逐篇核验正式顶会录用状态、排查预印本撑腰/伪痛点/撞车风险，并结合本地基线原始日志做逐样本离线定量诊断；
     - **Worker 2（`audit-oss-solutions` · 开源源码一票否决审计）**：**严禁仅凭 HTTP 200 或项目主页放行**，必须逐仓静态核查真实算法源文件（区分 `正文级实证`、`目录级实证` 与一票否决淘汰项：空壳仓库、仅数据集无源码、`Code Coming Soon`、未公开/404、非目标级别会议），同步交付入选表、淘汰名单与精确到 `.py` 文件的最小模块拼装蓝图。
5. **1–5 大类 → 小方向动态聚类**：
   - 使用单一主轴（默认按「解决的核心技术瓶颈」；用户指定比较方法时按「核心机制」）归纳为 **1–5 个大类**；
   - 每个大类下拆分为 **2–4 个细分小方向**；每篇论文只有 **1 个主归属**（跨路线贡献用次标签标出）；单篇先导论文明确标记，不硬凑空类。
6. **单篇 5 项硬性证据卡 + 偏数学化模块解析 + 复现雷达**：
   - **每篇论文必须逐项列出 5 项硬性信息**（完整模板见 [references/output_template.md](references/output_template.md)）：
     1. **论文链接**（优先正式出版/DOI/官方录用 URL + PDF 链接）
     2. **GitHub 源码链接与实证等级**（标明核验到的核心代码文件/目录；空壳、未开源明确标注）
     3. **数据集链接**（评测/发布的核心数据集官网、GitHub 或 HuggingFace 链接）
     4. **摘要**（精炼中文摘要 + 精确表号与关键定量结果）
     5. **论文所提到的创新点**（忠实列出原文明确提出的**每一条**创新点，区分 `原文 Introduction 核验` 与 `仅摘要初提`）
   - 涉及方法深读时，逐模块给出**偏数学化形式化表达**（输入/输出张量或状态空间、核心方程/损失函数与解决的痛点）。
   - 附带**复现门槛与算力评级**：分别评估「推理/评测复跑」与「从头训练」的门槛（低/中/高/信息不足）及局部模块移植成本。
7. **技术演进脉络 + 本地复现定量反证 + 可证伪 Research Gap 与硬件可行性**：
   - 用 **Mermaid 演进图** 梳理前序瓶颈 → 后续机制改变（作者明确继承画实线，综述机制推断画虚线）；
   - **本地基线日志离线取证（Empirical Baseline Forensics）**：若用户已有复现基线日志（如 `records_*.jsonl`、`metrics.csv`），必须离线逐样本量化拆分失败池（例如严格剥离几何/协议不可达、源码工程 Bug、可控决策节点可挽回池、多轮预测覆盖反转率），彻底杜绝“为了找 Gap 而找 Gap”或把工程缺陷/几何限制错误归因成学术痛点；
   - 提出 **3–4 条真实可证伪的 Research Gap**：每条须由 ≥2 篇正式顶会/顶刊正文实证（含表号）+ 本地实测锚定，写明近邻竞品、未覆盖条件、最强反例及**最小否决验证实验**（等参数廉价基线 + 关键变量置乱消融 + 配对置信区间）；
   - **硬件可行性账本与算力红线**：按用户真实显卡规格（如单卡/双卡 24GB/48GB）给出分阶段显存/耗时账本与**算力禁入红线清单**，严禁把异构设备延迟直接相加，确立**“先做冻结特征/轻量头最小证伪 → 通过再上重型微调/RL”**的立项顺序。
8. **最优切入小方向决策卡（必交付项，直接服务开题、模块设计与审稿防拒）**：
   - 在报告中（或同步导出独立手册 `选定方向精读与痛点解析手册_v1.xxxx.md` / `focus_direction_brief_v1.xxxx.md`）必须交付以下 5 项：
     1. **锁定具体可行的细分小方向与核心直觉说明**；
     2. **拆解 3–4 个面向模块设计的实证痛点**（标清目标投稿档次及 CCF-B 以上创新门槛）；
     3. **痛点 → 顶会具体解法与源码映射表**（当用户要求有源码才入选时严格执行一票否决制，每项附正式会议级别、PDF、GitHub 链接、实测核心 `.py` 文件、最小模块级代码拼装方案；淘汰项与预印本预警单列隔离）；
     4. **审稿人高频拒稿质疑、原创性边界预检与必做对照实验底线**（显式列出与最接近顶会强基线的「共享通用训练底座 vs 真正原创机理」3 维差异矩阵，校验核心创新是否深入表示学习/策略优化/闭环决策而非松散辅助头，并强制预留同基座纯基线对照剥离基座代差，直接对接 `suhan-paper-experiment v1.2` 的 `originality_audit`）；
     5. **精选核心必精读论文清单**（建议阅读顺序、下载/源码链接与可吸收的代码资产）。
   - **【专有名词通俗释义与概念直觉桥梁规范】**：在文档正文保持专业克制的学术行文，凡首次出现专有名词或英文缩写（如 GRPO、JEPA、参照系、SoM、CEM、TTA、6-DoF 等），自然附带简明通俗释义与贴切场景示例（勿使用“大白话”等口语化标签）；当用户进一步要求“通俗讲解新概念如何与现有方向结合”时，按**“一句话生活类比 → 破除核心误区/分流派 → 按单幕完整流程对比融入前后差异”**三段式输出直观解读。
9. **交付前自动化审计（零孤儿引用 / 零断链 / 零旧版残留）与 `tmp/` 归档**：
   - **迭代旧版归档铁律**：新版本产物生成并校验通过后，所有被替代的**废弃文件、老旧文件、历史审计底账、旧版决策手册与历史保留参考文件**一律**无损移入该项目目录的 `tmp/` 文件夹**（默认 `<project>/tmp/suhan-paper-research/`，按子目录分类并防覆盖），**严禁直接永久删除**，也不移入系统废纸篓；并同步更新项目索引 `README.md` 与内部相对链接。
   - **运行内置零依赖审计脚本**验证正式目录洁净度与引用完整性：
     ```bash
     python3 scripts/audit_workspace_deliverables.py \
       --project-dir "<项目正式目录>" \
       --papers-json "<papers_v1.xxxx.json>" \
       --bib "<references_v1.xxxx.bib>"
     ```
   - 明确汇报纳入篇数、正式顶会 vs 预印本数、全文核验 vs 摘要初提数、源码入选 vs 淘汰数、本地零断链校验结果、归档至 `tmp/` 清单与接口警告。

---

## 二、与其他独立 Skill 的解耦联动

本 Skill 保持完全独立，通过标准文件与 CLI 接口按需联动：
- **向上联动 `suhan-ai-team` (`ask-sol v2.5.0`)**：单路用 `--research --effort high` 或双路红队用 `--fleet --max-parallel 2` 并发多个 GPT-6.3-Astra 做原文录用核验与源码逐仓静态审计；选中目标基线与模块代码资产后，整理成 `--spec` 或 `--fleet` 任务单派给 **GPT-6.3-Astra (`high`)** 用 PyTorch 实施最小证伪实验与复现。
- **向下联动 `suhan-paper-experiment`（论文三部曲中游）**：本 Skill 导出的 `papers_v1.xxxx.json`、`focus_direction_brief_v1.xxxx.md`、实证痛点与最小证伪规格、双一票否决开源代码拼装蓝图及硬件可行性账本，可直接导入 `experiment_charter.json` 驱动骨干复现、候选创新模块受控迭代、兼容性诊断与多轮审稿人委员会验收。
- **向下联动 `suhan-paper-writing`**：本 Skill 导出的 `references_v1.xxxx.bib`、`papers_v1.xxxx.json` 与审稿防拒实验底线可直接输入写 Related Work、Introduction 痛点论证与全量 Google Scholar 引文核验。
- **向下联动 `suhan-ppt-skill` / `suhan-cvpr-fig`**：实证重校准后的痛点表、复现诊断图与模块拼装架构可直接转化为组会定题汇报 PPTX 与顶会级原生可编辑框架图。
