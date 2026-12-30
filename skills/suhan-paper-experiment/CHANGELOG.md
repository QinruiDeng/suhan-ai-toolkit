# v1.0 — 2026-12-30

首次发布 **Suhan Paper Experiment（`v1.0`）**，正式补齐 **Suhan Paper Trilogy（`suhan-paper-research` → `suhan-paper-experiment` → `suhan-paper-writing` / `suhan-cvpr-fig`）** 的实证实验中枢，适用于 AI、机器学习、深度学习、PyTorch 与具身智能等全领域 CCF-A/B 顶会与顶刊实证迭代。

### 核心能力与交付物

- **6 阶段科学验证阶梯（`S0_baseline` → `S5_ablation_stress`）**：
  - 固化 [references/scientific-validation-ladder.md](references/scientific-validation-ladder.md)，系统性防御假阳性、静默退化、非对称超参过调、不公平算力/参数预算、数据泄漏、奖励劫持与骨干-模块不兼容七类科研实验失效模式；
  - 内置 `eval_manifest_sha256` 不可变评测锁、`val`-only 基线失败池取证（Empirical Baseline Forensics）、1–2 batch `S1_sanity` 冒烟门控、`S2_falsify` 四对照最小证伪（基线 / 等参数安慰剂 / 候选模块 / 关键信号置乱）、`S3_compat` 6 维骨干-模块兼容性诊断、`S4_full_multiseed` 多随机种子与受控 `test` 解锁（`git.dirty == false` 硬约束 + 全局 `test_eval_count <= 2`）。
- **多轮盲态审稿人评判委员会（Reviewer Committee）**：
  - 固化 [references/reviewer-committee-protocol.md](references/reviewer-committee-protocol.md)，采用盲态证据包 + 跨模型只读独立评审（4 专职审稿人 `R1_integrity_fairness` / `R2_stats_ablation` / `R3_compat_systems` / `R4_venue_writing` + 仲裁主席 `AC_meta_synthesizer`），杜绝同模型自偏误与多智能体讨论从众效应；
  - 定义 5 维加权 100 分制量表、7 项不可绕过的一票否决硬闸门（`VETO_INTEGRITY` 等）及 6 种确定性状态机路由裁决（`PASS` / `TUNE_HYPERPARAMS` / `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` / `ABORT_ESCALATE`），配套防循环与防 p-hacking 硬上限。
- **原生 Antigravity `/goal` 无人值守自治模式**：
  - 固化 [references/goal-mode-autonomy.md](references/goal-mode-autonomy.md)，提供抵抗 `/compact` 上下文压缩的磁盘状态机 `exp_hub/goal_state.json` 与 `<150` 行晨报 `exp_hub/goal_checkpoint.md`、混合 Git 分支树与原子试次提交（`exp/stage0-baseline` / `exp/cand-*` / `exp/discard/*`）、GPU 时/墙钟/试次/连续崩溃预算红线、与 Antigravity `.agents/hooks.json` `Stop` 契约兼容的防编造退出门控及 6 类显式人类接管边界（`require_human_approval_before_test_unlock` 默认 `false`，可按需设为 `true`）。
- **纯 Python 3.9+ 标准库零依赖工程脚手架与模板（`scripts/` & `templates/`）**：
  - 5 个核心 CLI 工具（`exp_ledger.py`、`exp_stats.py`、`exp_exec.py`、`exp_gate.py`、`exp_handoff.py`，全部支持 `--json` 与统一退出码 `0/1/2`）+ 1 个严格可选的零 CM 字体绘图脚本（`plot_figures_optional.py`）+ 全量纯标准库单元测试套件；
  - 5 份 Draft 2020-12 JSON Schema 与 `ask-sol --fleet` 并发派单模板（`experiment-charter.schema.json`、`experiment-ledger-entry.schema.json`、`review-verdict.schema.json`、`writing-handoff.schema.json`、`fleet-experiment-template.json`）。
- **全链路 Trilogy 无缝交接与无损 `tmp/` 归档**：
  - 固化 [references/writing-handoff-contract.md](references/writing-handoff-contract.md) 与 [references/compute-and-execution-guide.md](references/compute-and-execution-guide.md)，端到端对齐 `suhan-paper-research v1.4`、`suhan-paper-writing v3.4`（六条实验表格红队铁律、三类证据状态、`module_registry`、零 CM 字体与纯 `booktabs`）、`suhan-cvpr-fig v1.2`（Phase 0 五项事实表与字体安全）及 `suhan-ai-team`（`ask-sol v2.5.0`）；
  - 固化 `v1.xxxx` 产物版本化与 `<exp_workspace>/tmp/suhan-paper-experiment/` 无损归档铁律（附 `SHA256SUMS.txt`）。
- **SOTA 自动实验方法论对标**：
  - 新增 [references/benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md)，系统对标 AI Scientist v1/v2、Karpathy `autoresearch`、AIDE / AIDE²、Microsoft RD-Agent、DeepMind AI Co-Scientist、Agent Laboratory、MLE-bench / PaperBench / RE-Bench、CycleResearcher / DeepReviewer 2.0 / MARG 及顶会统计学标准（RLiable / Bouthillier / NeurIPS Checklist），逐条明确吸收与摒弃的工程机制。
