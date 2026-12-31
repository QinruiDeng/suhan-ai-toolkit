# v1.2 — 2026-12-31

针对真实 CCF-A 顶会实验规划与双卡服务器启动中的痛点，发布 **Suhan Paper Experiment（`v1.2`）**（旧版 `v1.1` 已带 `SHA256SUMS.txt` 无损归档至 `suhan-ai-toolkit/tmp/suhan-paper-experiment-v1.1-backup/`），在 100% 向后兼容 `v1.0`/`v1.1` 全部台账与 121 项既有测试的基础上，新增 **原创性反套壳硬闸门** 与 **全链路工程冒烟加固**：

### 核心升级内容

- **新增第 8 项一票否决硬闸门 `VETO_INCREMENTAL_OR_DERIVATIVE` 与 `originality_audit` 确定性审计**：
  - 在 `templates/review-verdict.schema.json`、`templates/experiment-charter.schema.json` 与 `scripts/exp_gate.py` 新增 `originality_audit` 结构化契约与 `VETO_INCREMENTAL_OR_DERIVATIVE` 否决码，支持 `schema_version: "1.2"`；
  - **阶段 A（开工前事前评判）与阶段 B（跑完后事后数据评判）双阶段拦截**：① 要求对最接近强基线前作给出 `≥ 3` 维本质差异化对比矩阵；② 校验 `mechanism_coupling_depth`（`loose_auxiliary_head` / `inference_only_hook` / `optimization_coupled` / `paradigm_shift`），冲击 CCF-A 时确定性阻断仍停留在松散辅助头的方案；③ 强制核查 `backbone_swap_confound_controlled` / `same_backbone_baseline_verified`（防止更换新一代基座却缺同基座纯基线对照）；④ 触犯即路由 `REVISE_COMBINATION`（事前）或 `REDESIGN_MODULE` / `PIVOT_CANDIDATE`（事后），绝不允许靠单纯调参或 `PASS` 蒙混过关；
  - 升级 `exp_gate.py check-plan` 支持 `--strict-originality`（并对 `schema_version: "1.2"` 或含 `originality_audit` 的契约自动开启），核验通俗规划稿是否包含前作原创性边界、同基座对照与耦合深度说明。
- **强化 `S1_sanity` `<5 min` 工程冒烟四项必检与远程持久化环境规范**：
  - 在 [SKILL.md](SKILL.md) 与 [references/compute-and-execution-guide.md](references/compute-and-execution-guide.md) 固化 4 项源自双卡 RTX 4090 实战的硬经验：① 附加可训练头必须走 `DDP(module).forward()`（严禁 `_unwrap` 绕过梯度规约）；② `--system-site-packages` 虚拟环境统一调用 `python -m torch.distributed.run`；③ 长期虚拟环境建在用户持久化共享盘规范目录并配合 `constraints.txt`；④ `S1_sanity` 必须同步验证后置评测脚本与仿真依赖导入。
- **单测扩充**：新增 6 项 `v1.2` 纯标准库单测，全套测试扩至 **127 项** 全部通过。

---

# v1.1 — 2026-12-31

基于真实顶会项目首轮实战反馈，发布 **Suhan Paper Experiment（`v1.1`）**（共 27 个文件，旧版 `v1.0` 已带 `SHA256SUMS.txt` 无损归档至 `suhan-ai-toolkit/tmp/suhan-paper-experiment-v1.0-backup/`），在 100% 向后兼容 `v1.0` 账本与测试的前提下，围绕 **通俗表达、全量训练优先、清晰四段式规划、双阶段审稿评判** 完成四大核心升级：

### 核心升级内容

- **面向用户的通俗表达铁律（Plain-Language Iron Rule）与人机文档分层**：
  - 在 [SKILL.md](SKILL.md) 确立“人读 Markdown 说人话 + 机读 JSON 放 `exp_hub/`”铁律：禁止在面向用户的规划稿、审稿报告与进度晨报中粘贴超过 25 行的原始 JSON 块，禁止在标题与正文裸露未解释的内部状态码/脚本枚举/哈希字段名，要求专业统计/ML 术语首次出现附 1 句大白话解释；
  - 在 `scripts/exp_gate.py` 新增 **`check-plan`** 确定性审计子命令（`--plan <md> [--charter <json>] [--mode full_train_first|proxy_then_full] --json`），自动拦截长 JSON 倾倒、内部黑话泄漏、四段式结构缺项与默认全量模式下的代理冒充；
  - 升级 `scripts/exp_ledger.py state --write-checkpoint`，默认输出 `<150` 行通俗中文“人话版实验进度简报” `exp_hub/goal_checkpoint.md`。
- **完整全量训练优先（`experiment_mode: "full_train_first"` 默认范式）**：
  - 将 `full_train_first` 设为 [SKILL.md](SKILL.md)、[references/scientific-validation-ladder.md](references/scientific-validation-ladder.md) 与 [templates/experiment-charter.schema.json](templates/experiment-charter.schema.json) 的默认模式，新增阶段枚举 **`S2_full_ablation`** 与账本字段 **`full_training`**（boolean）：核心验证与消融均跑**基座 + 创新模块的完整全量训练**（`纯基座全量 → +模块 A 全量 → +模块 A+B 全量 → 完整 Ours 全量`），并强制在 `full_train_first` 模式下拦截核心阶段 `full_training: false` 的记录；
  - 明确 **`S1_sanity` 仅作 `<5 min` 工程冒烟检查**（只防拼写/维度/显存崩溃，绝不充当实验结果）；保留 `proxy_then_full`（`S2_falsify`）作为算力极紧时由用户显式启用的可选降级方案。
- **新增 2 份面向用户的通俗中文 Markdown 模板**：
  - 新增 [templates/experiment-plan-template.md](templates/experiment-plan-template.md)：按“一页纸总览 → 确定的基座模型（含多基座 `backbones[]` 与单次全量耗时/显存）→ 核心痛点（每个痛点一句大白话）→ 逐痛点首选方法 + 多套备选方法与切换条件 → 组合后的完整模型方案与完整全量实验清单 → 开工前审稿人事前评判 + 跑完后顶会评判标准 → 3–5 个简单待拍板问题”直观编排；
  - 新增 [templates/experiment-review-report-template.md](templates/experiment-review-report-template.md)：在完整全量实验结束后，用通俗中文输出“30 秒顶会结论 → 全量核心数据总表 → 逐痛点有效性核查 → 6 维基座适配体检 → 盲审分项评语与顶会录用线评估 → 下一步确定性行动清单”。
- **双阶段审稿人委员会（开工前事前评判 + 跑完后顶会数据评判）**：
  - 升级 [references/reviewer-committee-protocol.md](references/reviewer-committee-protocol.md)、[templates/review-verdict.schema.json](templates/review-verdict.schema.json) 与 `exp_gate.py evaluate-review`，支持 `review_phase: "pre_experiment"`（论证为何模块+基座有效并解决每个痛点、适配隐患与顶会攻击应对，裁决 `APPROVE_LAUNCH | REVISE_COMBINATION | SWITCH_TO_BACKUP`）与 `review_phase: "post_experiment"`（保留 7 项一票否决硬闸门并新增 `top_venue_readiness` 顶会录用线硬校验）；
  - 同步升级 [references/goal-mode-autonomy.md](references/goal-mode-autonomy.md)、[references/compute-and-execution-guide.md](references/compute-and-execution-guide.md) 与 [references/writing-handoff-contract.md](references/writing-handoff-contract.md)，打通 `S2_full_ablation`、`full_training`、多基座 `backbones[]` 与 `top_venue_readiness` 全链路。

---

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
