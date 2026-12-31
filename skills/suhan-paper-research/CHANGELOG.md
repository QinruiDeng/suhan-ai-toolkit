# v1.5 — 2026-12-31

面向冲刺 CCF-A 顶会的原创性把关需求，发布 **Suhan Paper Research（`v1.5`）**（旧版 `v1.4` 已带 `SHA256SUMS.txt` 无损归档至 `suhan-ai-toolkit/tmp/suhan-paper-research-v1.4-backup/`）：

- **新增「原创性边界与反套壳/换基座预检」并升至 8 大审稿防拒底线**：
  - 在 [SKILL.md](SKILL.md) 第 8 步决策卡与 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md) 第 6.2 节新增第 8 道防线：要求在开题调研阶段即对**最接近强基线前作**做出 3 维本质差异矩阵（严格区分「通用训练底座」vs「真正原创机理」）、审查核心创新的**算法耦合深度**（拒绝仅靠松散辅助头或纯推理后处理冲刺 CCF-A），并强制预留**同基座公平对照**剥离基座代差，与下游 `suhan-paper-experiment v1.2` 的 `VETO_INCREMENTAL_OR_DERIVATIVE` 硬闸门 1:1 衔接。

---

# v1.4 — 2026-12-30（原 v1.0004 统一版本号格式为 vX.Y）

> 版本号规范对齐：将本 Skill 版本号由 `v1.0001–v1.0004` 统一规范为 `v1.1–v1.4`，与 `suhan-paper-writing`（`v3.4`）、`suhan-ppt-skill`（`v1.2`）、`suhan-cvpr-fig`（`v1.2`）保持一致；`paper_scout.py` 导出调研报告产物的 `v1.xxxx` 文件名版本规则维持不变。

从多轮真实顶会科研选题、跨方向融合与双路红队审查实战中沉淀出领域无关的通用工程方法，全面升级本 Skill：

- **新增 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md)**：系统固化 6 大通用方法论——① 跨方向融合的“主线继承 + 增量破局”范式；② 顶刊顶会官方名录核验与「正式主证据 vs 预印本撞车预警」双区硬隔离；③「正式顶会 + 真实可运行算法源码」双一票否决与四级源码实证法（正文级 / 目录级 / 淘汰空壳与仅数据仓库 / 预印本备查）；④ 本地复现原始日志离线定量诊断（Empirical Baseline Forensics，杜绝几何/协议误归因与修辞夸大）；⑤ 双路并发 `ask-sol --fleet --max-parallel 2` 文献红队模板（`audit-painpoints` + `audit-oss-solutions`）；⑥ 硬件可行性分阶段账本、先最小证伪后重训闸门与 CCF-B+ 7 大审稿防拒底线。
- **新增 [scripts/audit_workspace_deliverables.py](scripts/audit_workspace_deliverables.py)**：纯 Python 3 标准库零依赖交付审计脚本，一键核查正式目录下所有 `.md` 零断链、JSON/BibTeX/正文零孤儿引用以及零滞留前代版本/历史废弃文件。
- **升级 [SKILL.md](SKILL.md) 与 [references/output_template.md](references/output_template.md)**：将上述方法论无缝融入 9 步防幻觉流程与标准模板，补充“概念直觉桥梁”通俗阐释规范，并修正遗留旧名（`internal-paper-writing-v2-1` → `suhan-paper-writing`、`Sol 深度核验` → `GPT-6.3-Astra 深度核验`）。

# v1.3 — 2026-12-28（原 v1.0003）

- 对齐 `suhan-ai-team v2.5.0` 多 Astra 并发编排（`ask-sol --fleet`）与项目 `tmp/suhan-paper-research/` 自动归档规范；更新 `paper_scout.py` 归档与版本历史读取逻辑。

# v1.2 — 2026-12-14（原 v1.0002）

- 强化“最优切入小方向决策卡”必交付项与专有名词通俗释义规范，补充 `references/benchmark_skills_analysis.md` 对标分析。

# v1.1 — 2026-12-12（原 v1.0001）

- 初始发布：9 步防幻觉文献调研流程、纯标准库四源检索工具 `scripts/paper_scout.py`、1–5 大类 × 小方向动态聚类、单篇 5 项硬性证据卡与内置 VLN 21 篇精读预设库。
