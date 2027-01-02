---
name: suhan-paper-experiment
description: >-
  Universal SOTA top-venue & top-journal AI/ML/PyTorch/Embodied AI autonomous
  experimentation skill (v1.4) — the middle pillar of the Suhan Paper Trilogy
  bridging suhan-paper-research (upstream) and suhan-paper-writing /
  suhan-cvpr-fig (downstream). Enforces plain-language Chinese user-facing
  plans and review reports (zero >25-line raw JSON dumps, zero unexplained
  internal jargon, every math formula immediately followed by a plain-Chinese
  translation, audited via exp_gate.py check-plan --strict-v14), evidence-first
  module fault diagnosis (zero armchair attribution: every HEALTHY /
  PARTIAL_FAULT / FAULT_CONFIRMED conclusion MUST cite real experiment_ledger
  trial_ids in a standardized 6-part module_fault_diagnosis[] card, while
  missing probes stay INCONCLUSIVE), pre-experiment module fault-symptom &
  identifiability matrices (module_diagnostic_matrix[] pre-registering per-part
  probes, symptoms, cross-component disambiguation, and surgical fixes that
  protect healthy modules), an Authenticity-Overrides-Efficiency redline
  (authenticity_vs_efficiency_policy & efficiency_compromises[] ensuring speed
  shortcuts never replace full-fidelity painpoint validation), dual-backup
  selection for both backbones (primary + backup + fallback_trigger) and
  painpoint innovation modules (primary + upstream survey-MD backups),
  self-designed originality (ideas may draw inspiration from surveyed papers
  while module architecture and math operators must be self-designed, rejecting
  direct_port_forbidden), coherent mathematical formulations plus dual-perspective
  pre-planned painpoint visualizations (painpoint_visualization_plan[] covering
  both dataset_processing and progressive_improvement with pre-registered
  required_logging_hooks[] propagated to figure_blueprints.json), a
  Full-Training-First closed loop (experiment_mode: full_train_first running
  complete Backbone + Innovation Modules full training and complete full-training
  ablations per round before analysis, keeping S1_sanity as a <5 min engineering
  smoke check covering train + eval/simulator/hook imports & DDP forward routing,
  and automatically returning to upstream suhan-paper-research survey MDs to
  select backup modules or switching to a backup backbone whenever a completed
  round falls short of Top-Venue / Top-Journal acceptance level), a SHA-256
  tamper-evident experiment_ledger.jsonl, an upgraded Dual-Phase adversarial
  Reviewer Committee mandating the Reviewer's 3 Core Questions in both Phase A
  pre_experiment and Phase B post_experiment plus 4 blind specialists + Area
  Chair and 8 Hard Vetoes including VETO_INCREMENTAL_OR_DERIVATIVE, native
  Antigravity /goal-mode overnight autonomy with Stop-hook guardrails,
  decoupled PyTorch delegation via ask-sol v2.5.0, pure-stdlib Python 3 CLI
  scripts supporting conferences & top journals (CVPR/ICCV/ECCV/NeurIPS/ICLR/
  ICML/ACL/EMNLP/IEEE/ACM MM/TPAMI/IJCV/JMLR/T-RO/RA-L/TIP/TNNLS/TMM), and
  lossless tmp/suhan-paper-experiment/ archival. Trigger whenever the user
  wants to design, plan, run, diagnose, iterate, or audit top-venue or
  top-journal experiments, pre-register fault-symptom matrices and run
  evidence-based module fault diagnosis, enforce authenticity over efficiency,
  self-design original modules with coherent math and dual-perspective painpoint
  visualizations, validate modules via complete full training and full ablation
  loops, run /goal overnight experimentation loops, or compile verified
  tables/figures/module_registry for suhan-paper-writing.
---

# Suhan Paper Experiment（v1.4）— 通用 SOTA 顶会/顶刊实证实验、模块实证诊断、自研原创门控、全量消融闭环与双阶段审稿 Skill

版本：1.4，2027-01-02。作为 **Suhan Paper Trilogy（调研 → 实验 → 写作）** 的中枢实证支柱，本 Skill 向上承接 `suhan-paper-research`（`v1.5`+）的实证痛点、调研 MD 候选方法池、原创性边界预检与硬件账本，向下向 `suhan-paper-writing`（`v3.4`）与 `suhan-cvpr-fig`（`v1.2`）交付 **100% 溯源可审计的定稿 `Ours` 基座+自研模块组合、双视角痛点解决可视化蓝图、实证模块诊断与真实性审计记录、精确表格/图表数据、纯 `booktabs` LaTeX 表格片段（全面支持顶会与顶刊会刊排版）与 Phase 0 架构图事实表**。变更历史见 [CHANGELOG.md](CHANGELOG.md)，模块实证诊断核心手册见 [module-fault-diagnosis-protocol.md](references/module-fault-diagnosis-protocol.md)，2024–2026 顶会自动实验框架对标见 [benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md)。

> **v1.4 三大核心实证升级（全面继承 v1.1–v1.3 七大支柱，100% 向后兼容 `v1.0`–`v1.3`）**：
> - **支柱 A（实证根基模块故障诊断 + 标准化 6 要素表达卡）**：严格禁止拍脑袋猜哪个模块坏了！任何部件的 `HEALTHY` / `PARTIAL_FAULT` / `FAULT_CONFIRMED` 结论都**必须绑定 `experiment_ledger.jsonl` 中真实存在的 `trial_id` 与实测现象**（`module_fault_diagnosis[]`），缺失探针仅允许标 `INCONCLUSIVE（证据不足待补探针）`；`exp_gate.py evaluate-review` 确定性拦截无据诊断（`VETO_INTEGRITY` `UNGROUNDED_MODULE_DIAGNOSIS`）与未修复的确诊病灶（`VETO_INCOMPATIBLE` `UNRESOLVED_MODULE_FAULT`），并强制**保护经实测证实健康的部件、仅对确诊病灶做精准单点修复**（详参 [module-fault-diagnosis-protocol.md](references/module-fault-diagnosis-protocol.md)）。
> - **支柱 B（开工前「模块故障诊断矩阵」+ 判别力自检）**：训练前必须把模型沿数据流拆为关键部件（输入/候选生成、特征编码/池化、基座适配、核心自研算子、决策/门控/输出头、损失与优化），在规划稿 §5.4 与契约 `module_diagnostic_matrix[]` 中逐部件预设“可能出什么问题 → 预埋观察探针 → 出问题后的具体实验状况 → **判别力自检（凭此状况能否精准锁定并交叉排除相邻部件）** → 精准单点修复动作”，同时支持捕获超出预设的**意外实证线索（`unexpected_clue: true`）**。
> - **支柱 C（真实性压倒效率铁律 + 双视角痛点可视化预设与钩子预埋）**：
>   - **真实性第一原则（`authenticity_vs_efficiency_policy`）**：效率技巧（缓存、轻烟雾、简化池化）仅可用于工程排雷与早期病灶定位，凡可能扭曲“模块是否真解决痛点”的临时简化必须透明记入 `efficiency_compromises[]`，**绝不替代完整真实数据与完整全量训练的最终定论**（`authenticity_overrides_efficiency` 强制为 `true`）；
>   - **双视角痛点可视化预设（`painpoint_visualization_plan[]` 升级 `viz_perspective` + `required_logging_hooks[]`）**：开工前同步设想两大视角并在代码中预埋保存钩子——① **`dataset_processing`（数据集如何被模型一步步处理）**；② **`progressive_improvement`（数据集表现如何一步步变好）**，跑第一遍全量实验时同步落盘并自动透传至 `writing_handoff/figure_blueprints.json`。
>
> **全面继承的 v1.1–v1.3 七大支柱**：
> 1. **面向用户的通俗表达铁律（说人话 + 数学公式必配大白话 + 人机分层）**：所有给用户阅读的 Markdown 文档（`experiment_plan_v1.xxxx.md`、`experiment_review_report_v1.xxxx.md`、`goal_checkpoint.md`）必须用清晰、直观的大白话中文撰写；**严禁**粘贴超过 25 行的原始 JSON 块（机器契约单独存放在 `exp_hub/experiment_charter.json`），**严禁**在标题和正文裸露未经解释的内部状态码/脚本枚举/哈希字段名；**凡写出证明痛点机理的数学公式，公式下方必须紧跟 1–2 句“大白话翻译这个公式：……”**；规划稿须经 `exp_gate.py check-plan --strict-v14` 自动化把关。
> 2. **双备份选型 + 自研原创铁律（思想源自调研，模块必须自己原创设计）**：**基座模型**与**痛点创新模块**双双具备首选 + 备选（`backbones[]` + `fallback_trigger` 与上游调研 MD `backup_methods[]`）；明确区分「借鉴自上游调研哪篇论文的思想灵感（`inspiration_from_survey`）」与「我们自己原创设计的结构与数学算子（`self_designed_architecture`）」，硬拒绝直接照搬开源模块简单拼装（`direct_port_forbidden`）。
> 3. **数学逻辑自洽解释 + 双视角痛点解决可视化规划**：每个自研创新模块都必须给出逻辑自洽的数学语言解释并紧跟大白话翻译，配合 `dataset_processing` + `progressive_improvement` 双视角可视化与代码钩子预埋。
> 4. **完整全量训练 + 完整消融闭环 → 顶会/顶刊达标判定 → 精准单点修病灶或回上游调研 MD 选备选重训**：默认 `experiment_mode: "full_train_first"`，每轮跑完 `基座 + 创新模块` 完整全量训练与完整全量消融（`S2_full_ablation`）后再分析与事后审稿（`S1_sanity` 仅作 `<5 min` 工程冒烟）；未达顶会/顶刊水平先按实证诊断卡单点修病灶，方案本体不足则通过 `exp_ledger.py queue-next` 自动回到上游调研 MD 挑选下一套备选（或切备选基座）开启新一轮完整全量训练。
> 5. **直观升级版实验规划模板**：[experiment-plan-template.md](templates/experiment-plan-template.md) 按科研自然思维编排，完整覆盖主/备基座、一句话痛点、逐痛点自研首选+数学翻译+调研 MD 备选、双视角可视化与钩子、全量清单、**§5.4 开工前模块故障诊断矩阵**、**§5.5 效率与真实性红线**、灵魂三问事前评判与 3–5 条待拍板问题。
> 6. **双阶段审稿人委员会「审稿人灵魂三问」+ 实证模块诊断审计**：阶段 A（`pre_experiment`）与阶段 B（`post_experiment`，4 位盲审专家 + 仲裁主席）均强制逐痛点回答 **灵魂三问**（为什么能解决痛点、比别人好在哪里、别人为什么想不到或没做到），并在 v1.4 联动强制审计事前诊断矩阵与事后实证模块诊断卡。
> 7. **原创性与反套壳硬闸门（`originality_audit` + 8 项硬否决，含 `VETO_INCREMENTAL_OR_DERIVATIVE`）**：双阶段确定性校验最接近前作 3 维本质差异矩阵、算法耦合深度、同基座纯基线对照、拒绝 `direct_port_forbidden` 与灵魂三问完整性。
> - **优先级仲裁铁律**：**科学真实性（真实性压倒效率）与原始日志溯源 > 不可变评测锁与防作弊硬闸门 > 实证模块诊断（零拍脑袋）、自研原创性、数学/双视角可视化闭环、完整全量验证与基座兼容性 > `/goal` 预算与硬件安全水位 > 单次指标涨幅**。严禁编造/插值/补零任何实验数字，严禁修改评测脚本或偷看测试集调参。

---

## 一、面向用户的通俗表达铁律（Plain-Language Iron Rule）

本 Skill 严格实行**「人读 Markdown」与「机读 JSON」双层分离**：

| 文档层级 | 典型文件 | 读者 | 强制表达规范 |
| :--- | :--- | :---: | :--- |
| **人读文档（通俗中文）** | `experiment_plan_v1.xxxx.md`、`experiment_review_report_v1.xxxx.md`、`exp_hub/goal_checkpoint.md` | 人类研究者 / 导师 | ① 全程清晰大白话中文；② **禁止**贴 `>25` 行原始 JSON；③ **禁止**在标题与正文裸露未解释的内部状态/枚举/脚本字段名；④ 首次出现统计/ML 专业术语时立即附 **1 句大白话解释**；⑤ **每写出一条证明痛点机理的数学公式，紧跟其后必须附 1–2 句“大白话翻译这个公式：……”** |
| **机读契约（严格 Schema）** | `exp_hub/experiment_charter.json`、`exp_hub/experiment_ledger.jsonl`、`exp_hub/review_verdict_v1.xxxx.json`、`exp_hub/goal_state.json` | Python CLI 脚本与盲审程序 | 100% 遵循 `templates/*.schema.json`（`v1.4`，向后兼容 `v1.0`/`v1.1`/`v1.2`/`v1.3`）精确字段、枚举与 SHA-256 哈希链 |

### 内部术语 → 面向用户“人话”翻译对照表

撰写面向用户的规划稿、审稿报告和进度晨报时，**必须**将下表左侧的内部机读标识翻译为右侧的人话（技术字段名仅可留在单独的 `exp_hub/*.json` 或极简“附录/技术对照”小节）：

| 内部机读标识（正文禁止裸露） | 面向用户的规范“人话”表达 |
| :--- | :--- |
| `eval_manifest_sha256` | **防篡改测评锁**（把官方评测脚本和数据划分锁成指纹，防止实验中途改口径） |
| `S1_sanity` | **`<5 分钟` 工程冒烟检查**（只排查代码拼写、维度报错、评测依赖和爆显存，不算实验结果） |
| `S2_full_ablation` (`full_training: true`) | **完整全量训练与全量消融实验**（基座 + 自研创新模块从头/完整跑满，逐个验真提分） |
| `S2_falsify` (`proxy_then_full`) | **低成本快速预筛（仅在算力极紧且你同意时启用）** |
| `direct_port_forbidden` | **严禁直接照搬现成开源模块简单拼装**（灵感可来自调研论文，但模块结构与数学算子必须自己原创设计） |
| `placebo` / `scramble` | **等参数简单对照**（防堆参数假涨分） / **关键信号打乱对照**（验证提分真来自所宣称机理） |
| `bypass` (`delta_bypass`) | **推理期关闭模块体检**（把模块临时关掉看会不会掉分，防止模块沦为摆设） |
| `VETO_*` | **顶会/顶刊硬红线拦截**（如“诚信与测评锁红线”“未赢等参数对照红线”“基座不兼容红线”“原创反套壳红线”等） |
| `git.dirty == false` | **代码版本已干净锁定**（无未提交临时改动，确保结果 100% 可复现） |
| `tried_signatures` | **历史配置去重清单**（防止忘记以前试过的失败配置而重复浪费显卡） |
| `PAUSED_FOR_TEST_UNLOCK` / `BUDGET_EXHAUSTED_SAFE_STOP` | **已跑完验证集，暂停等你确认解锁测试集** / **已达预算上限，安全停机保存现有最优成果** |
| `module_diagnostic_matrix[]` / `identifiability_rule` | **开工前「模块故障诊断矩阵」** / **判别力自检（能否精准锁定该部件并交叉排除其他正常模块）** |
| `module_fault_diagnosis[]`（`HEALTHY` / `PARTIAL_FAULT` / `FAULT_CONFIRMED` / `INCONCLUSIVE`） | **基于真实实验结果的「模块健康与故障诊断卡」**（**健康保留** / **局部异常** / **确诊病灶单点修复** / **证据不足待补探针**） |
| `authenticity_vs_efficiency_policy` / `efficiency_compromises[]` | **真实性压倒效率红线** / **早期临时效率妥协与完整全量高保真替换清单** |
| `viz_perspective`（`dataset_processing` / `progressive_improvement`）& `required_logging_hooks[]` | **痛点解决双视角可视化**（**数据集如何被模型一步步处理** ＋ **数据集表现如何一步步变好**）与**代码提前埋设的数据/特征保存钩子** |

### 规划稿自动化通俗度、原创性与 v1.4 完整质检（开工前必跑）

生成 `experiment_plan_v1.xxxx.md` 后，**必须**在交付用户拍板前运行 `exp_gate.py check-plan --strict-v14`（当 `charter.schema_version == "1.4"` 时自动启用 `--strict-v14` 且联动 `--strict-v13` 与 `--strict-originality`，退出码 `0` 才允许呈交用户）：

```bash
python3 scripts/exp_gate.py check-plan \
  --plan <project_dir>/experiment_plan_v1.0001.md \
  --charter <exp_workspace>/exp_hub/experiment_charter.json \
  --mode full_train_first --strict-v14 --json
```

该命令确定性拦截 **9 类常见毛病**：
1. 正文夹带超过 25 行的原始 `json` 代码块；
2. 正文/标题泄漏未解释的内部枚举与脚本黑话；
3. 缺失「确定基座 / 一句话痛点 / 逐痛点首选+备选方法 / 组合全量清单 / 事前评判与跑完后顶会或顶刊标准」任一必选章节；
4. 在默认 `full_train_first` 模式下拿冻结基座/子集代理冒充完整全量训练；
5. 缺失 v1.2 原创性边界（最接近前作差异化、同基座纯基线对照、深度耦合）；
6. 缺失 **v1.3 设计与数学可视化五项**：① 备选基座定义、② 灵感源自调研+自己原创设计并拒绝照搬拼装、③ 数学解释+大白话翻译、④ 痛点解决系列可视化规划、⑤ 未达顶会/顶刊水平则回上游调研 MD 选备选重开下一轮全量训练；
7. 缺失 **v1.3 审稿人灵魂三问**：① 为什么能解决痛点、② 比别人好在哪里、③ 别人为什么想不到或没做到；
8. 缺失 **v1.4 事前模块故障诊断三项（`v14_module_fault_pre_registration`）**：① 开工前模块故障症状矩阵、② 部件判别力自检（交叉排除相邻部件）、③ 以真实实验结果为唯一根基的诊断声明；
9. 缺失 **v1.4 真实性与双视角可视化三项（`v14_authenticity_and_dual_viz`）**：① 真实性压倒效率原则与妥协登记、② 数据集如何被模型一步步处理视角、③ 数据集表现如何一步步变好视角与保存钩子预埋。

---

## 二、6 阶段门控实证流水线（默认 `full_train_first`，跑完完整全量再分析，不达标即回调研 MD 换备选重训）

> 所有核心脚本均支持 `--json` 输出，并遵循统一退出码：`0` = 通过，`1` = 门控/审计未通过，`2` = 输入/Schema 异常。5 份 JSON Schema 与 2 份用户向 Markdown 模板位于 [templates/](templates/experiment-plan-template.md)。

### Stage 0（`S0_baseline`）：双备份立项、自研原创与双视角可视化/故障矩阵规划、灵魂三问事前评判、基线复现与 `val` 取证

1. **双文件立项（人读规划 + 机读契约）**：
   - 读取 `suhan-paper-research` 上游产物（`survey_report_path` 调研主报告、`focus_direction_brief_v1.xxxx.md`、`papers_v1.xxxx.json`、痛点表、开源核验与硬件账本）；
   - 按 [experiment-charter.schema.json](templates/experiment-charter.schema.json)（`schema_version: "1.4"`）在 `exp_hub/experiment_charter.json` 落盘机读契约：
     - `experiment_mode: "full_train_first"`，`target_venue` 支持顶会与顶刊（`cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|acmmm|tpami|ijcv|jmlr|tro|ral|tip|tnnls|tmm|top_journal`）；
     - `upstream_research` 记录 `survey_report_path` / `focus_brief_path` / `papers_json_path`，供未达标轮次自动回捞备选方法；
     - `backbones[]` 登记**主基座（`role: "primary"`）+ 备选基座（`role: "backup"` + `fallback_trigger`）+ 可选跨基座验证**；
     - 每个 `painpoint_targets[]` 登记 `one_sentence_summary`、首选与备选自研模块（均填 `design_origin: "self_designed_from_survey_idea" | "novel_from_scratch"`、`inspiration_from_survey`、`self_designed_architecture`、`math_formulation`、`math_plain_explanation`、`survey_md_ref`；CLI 自动拒收 `direct_port_forbidden`）以及**双视角 `painpoint_visualization_plan[]`**（`viz_perspective: "dataset_processing" | "progressive_improvement" | "both"` + `required_logging_hooks[]`）；
     - **`module_diagnostic_matrix[]`（v1.4 必填）**逐部件预填故障症状、观察探针、**判别力自检（`identifiability_rule` + `disambiguates_from[]`）**与精准单点修复动作；
     - **`authenticity_vs_efficiency_policy`（v1.4 必填）**强制锁定 `authenticity_overrides_efficiency: true` 并透明登记任何早期 `efficiency_compromises[]` 及其完整全量高保真替换方案；
     - `pre_experiment_review` 逐痛点回答 **审稿人灵魂三问**（`math_justification`、`why_better_than_prior`、`why_others_missed_or_failed`）并完成 `originality_audit`；
   - 按 [experiment-plan-template.md](templates/experiment-plan-template.md) 撰写通俗中文规划稿 `experiment_plan_v1.xxxx.md`；
   - 运行 `exp_gate.py check-plan --strict-v14` 与 `exp_gate.py evaluate-review`（验证事前诊断矩阵 `MISSING_MODULE_DIAGNOSTIC_MATRIX`、灵魂三问、原创边界与放行结论 `APPROVE_LAUNCH | REVISE_COMBINATION | SWITCH_TO_BACKUP`），再以 `/plan` 模式交由用户拍板 3–5 个简单问题。
2. **探测算力环境并锁定评测集哈希（防奖励劫持铁律）**：
   ```bash
   python3 scripts/exp_exec.py probe --vram-margin-gb 3.0 \
     --out <exp_workspace>/exp_hub/compute_profile.json --json

   python3 scripts/exp_ledger.py hash-manifest \
     --paths "<eval_script.py>,<val_split.json>,<test_split.json>" \
     --out <exp_workspace>/exp_hub/eval_manifest.json --json

   python3 scripts/exp_ledger.py init-charter \
     --charter <exp_workspace>/exp_hub/experiment_charter.json \
     --hub <exp_workspace>/exp_hub --json
   ```
   - 物理单卡安全显存上限严格按 `单卡总显存 - 3.0 GiB` 计算（多卡显存不自动合并）；
   - 将已验证基线代码锁定为不可变 Git 标签 `exp/stage0-baseline`。
3. **基线完整复现与仅 `val` 失败池离线取证**：
   - 按基座完整流程复现确认主基座，按 [experiment-ledger-entry.schema.json](templates/experiment-ledger-entry.schema.json) 登记基线记录（`stage: "S0_baseline"`, `trial_role: "baseline"`, `split: "val"`, `full_training: true`）；
   - 运行逐样本离线取证，剥离协议不可达与工程 Bug，锁定真实的 `controllable_painpoint_pool` 与 `painpoint_slice`：
     ```bash
     python3 scripts/exp_stats.py forensics \
       --base-records <val_base_records.jsonl> \
       --cand-records <val_base_records.jsonl> \
       --id-key sample_id --outcome-key passed --slice-key subset --json
     ```
   - **退出门控**：主基座指标落入官方报告容差内（若 `<= 2` 次排障仍不可复现或硬件不匹配，按 `fallback_trigger` 切换至**备选基座**重新建档；全部基座失败则 `ABORT_ESCALATE`）、`eval_manifest_sha256` 已锁、真实可控痛点池非微不足道。**严禁在 Stage 0–3 触碰 `test` 集调参或标定阈值**。

### Stage 1（`S1_sanity`）：`<5 min` 纯工程冒烟门控（只防代码报错，绝不算实验结果）

每个新自研候选模块或新代码分支（`exp/cand-<id>-<slug>`）在启动任何多小时完整全量训练前，**强制**先过 `<5 min` 工程冒烟（可由 `ask-sol --worktree` 委托 GPT-6.3-Astra 按 [compute-and-execution-guide.md](references/compute-and-execution-guide.md) 与 [fleet-experiment-template.json](templates/fleet-experiment-template.json) 实现）：

```bash
python3 scripts/exp_exec.py plan-run \
  --hub <exp_workspace>/exp_hub --trial-spec <sanity_spec.json> --json

python3 scripts/exp_exec.py wrap-cmd \
  --trial-id T-0002 --log <exp_workspace>/exp_hub/logs/T-0002.log \
  --cmd "<sanity_train_cmd>" --timeout-sec 300 --nan-abort --oom-abort --json
```

- **唯一职责（v1.2–v1.4 四项必检）**：① 验证输入/输出张量 `shape`/`dtype`/`device` 显式断言、1–2 batch 全阶段前向+反向损失有限且新模块参数梯度非零（`dead_param_ratio == 0`）、单卡峰值显存 `<= safe_vram_ceiling_gb`、随机种子固定；② 验证附加模块经由 `DDP(module)(...)` 走 `forward()`（严禁 `_unwrap` 绕过 DDP 梯度规约）；③ `--system-site-packages` 虚拟环境统一用 `python -m torch.distributed.run` 启动且建于持久化共享盘；④ 同步完成**后置评测脚本、仿真环境、诊断探针与 `required_logging_hooks[]` 双视角可视化保存钩子预检**（防止 15 小时全量训练结束后因缺评测包崩断或漏存中间特征）。
- 登记账本（`stage: "S1_sanity"`, `full_training: false`）后即可解锁 `S2_full_ablation`（或 opt-in `S2_falsify`）。**严禁把 `S1_sanity` 跑出的任意数字写成实验结论或替代完整全量训练**。

### Stage 2（默认 `S2_full_ablation` 完整全量训练与全量消融 / 可选 `S2_falsify` 低成本预筛）

- **默认模式（`experiment_mode: "full_train_first"` → `stage: "S2_full_ablation"`, `full_training: true`）**：
  - 按 [scientific-validation-ladder.md](references/scientific-validation-ladder.md) **完整跑完本轮 `基座 + 自研创新模块` 全量训练与完整全量消融实验后再分析结果**：
    1. `Pure Backbone (full_training: true)`：同基座纯基线完整全量训练基准（彻底剥离基座代差）；
    2. `Backbone + Mod A (full_training: true)`：验证痛点 1 自研模块在完整全量训练下的独立净收益；
    3. `Backbone + Mod A + Mod B (full_training: true)` → `Full Ours (full_training: true)`：验证完整组合在完整全量训练下的协同收益，并顺手落盘 `painpoint_visualization_plan[]` 所需的注意力/特征/门控/轨迹原始日志；
    4. 按需并行登记完整全量训练的 **等参数简单对照（`trial_role: "placebo"`, `full_training: true`）** 与 **关键信号置乱对照（`trial_role: "scramble"`）**，从根源排除“加参数红利”与“伪机理”。
  - **硬拦截铁律**：在 `full_train_first` 模式下，`exp_ledger.py record/verify` 与 `exp_gate.py check-compat/check-ablation` 强制拒绝任何在 `S2_full_ablation` / `S3_compat` / `S4_full_multiseed` / `S5_ablation_stress` 标记 `full_training: false` 的记录（返回退出码 `1`）。
- **可选降级模式（`experiment_mode: "proxy_then_full"` → `stage: "S2_falsify"`）**：
  - **仅当用户明确因显卡算力受限、主动要求先做低成本代理预筛时**，才在 `experiment_charter.json` 显式设 `experiment_mode: "proxy_then_full"`，先在冻结基座+轻量头或代表性 `val` 子集上跑四对照证伪，通过后再进入完整全量训练。

```bash
python3 scripts/exp_ledger.py record \
  --hub <exp_workspace>/exp_hub --entry <trial_entry.json> --check-git --json

python3 scripts/exp_stats.py compare \
  --hub <exp_workspace>/exp_hub --base-ids T-0001 --cand-ids T-0003 \
  --metric <primary_metric> --test bootstrap --seed 42 --resamples 10000 --json
```

- **退出门控与备选回捞闭环**：`val` 主指标与痛点切片配对 Bootstrap 95% CI 下界 `> 0` + 非痛点切片无明显退化（默认回撤 `<= 0.5%` 相对值）+ 0 NaN/OOM（若跑了等参数 `placebo` / `scramble` 亦须全部过关）。若整轮全量消融跑完后发现增益不足以冲击目标顶会/顶刊，立即打标签 `exp/discard/<trial_id>` 留证，调用 `exp_ledger.py queue-next --hub <hub> --mark-current pivoted --json` 查看下一备选模块、`backup_backbones[]` 与 `upstream_survey_sources`（`survey_report_path` / `focus_brief_path` / `papers_json_path`），回到上游调研 MD 文档挑选下一套备选创新模块（或切备选基座），完成自研原创设计、数学+可视化规划与事前审稿后重跑新一轮完整全量训练与全量消融。

### Stage 3（`S3_compat`）：完整全量集成、实证模块故障诊断、6 维基座兼容性诊断与双视角可视化初检

在完整全量训练（`full_training: true`，仅限 `val`，且确保早期 `efficiency_compromises[]` 均已替换为高保真实现）的收敛模型上，同步执行 **[module-fault-diagnosis-protocol.md](references/module-fault-diagnosis-protocol.md) 实证模块故障诊断**（按 `module_diagnostic_matrix[]` 探针数据逐部件产出 6 要素诊断卡：保健康部件、仅单点修确诊病灶、捕获意外实证线索）、**6 维基座-模块兼容性体检**（详参 [scientific-validation-ladder.md](references/scientific-validation-ladder.md)）并导出验证集**双视角痛点解决可视化**（`dataset_processing` + `progressive_improvement`）：
1. **特征接口对齐**：注入点特征范数比、余弦/CKA 漂移与方差/秩塌缩检测；
2. **梯度尺度与冲突**：早/中/晚步 `‖∇_module‖ / ‖∇_backbone‖`、死参数比例及主辅损失梯度余弦；
3. **推理旁路 / 死门控体检（`trial_role: "bypass"`）**：推理期置零/旁路新模块，要求 `delta_bypass > 0`（证明基座真在用新模块而非当摆设）；
4. **优化稳定性**：全程 `nan_inf_count == 0`、无持续发散尖峰；
5. **痛点归因、净救回与可视化佐证**：`net_rescue = fixed - broken > 0`，并结合注意力/特征/轨迹/门控可视化确认提分源于目标痛点机理而非拆东墙补西墙；
6. **系统与硬件帕累托兼容**：同卡实测单卡峰值显存 `<= GPU_cap - 3.0 GiB`、P50/P95 延迟与参数/FLOPs 在契约预算内。

```bash
python3 scripts/exp_gate.py check-compat \
  --hub <exp_workspace>/exp_hub --candidate <candidate_id> \
  --out <exp_workspace>/exp_hub/compatibility_report_v1.0001.json --json
```

### Stage 4（`S4_full_multiseed`）：锁仓多随机种子完整全量验证与受控 `test` 解锁

- **锁仓铁律**：触碰官方 `test` 集前必须冻结架构、模块与全部超参，且满足干净工作区（`git.dirty == false`）与 `full_training: true`。若契约开启 `require_human_approval_before_test_unlock: true`，`/goal` 自动暂停待用户确认晨报后再解锁。
- **多随机种子与防 p-hacking**：基座与 `Ours` 同硬件同协议各跑 **≥ 3 个独立随机种子**（RL/具身高方差任务建议 **≥ 5 个**）；全局 `test_eval_count <= 2`；多指标/多候选比较须经 Holm-Bonferroni 校正：
  ```bash
  python3 scripts/exp_stats.py aggregate \
    --hub <exp_workspace>/exp_hub --group-by candidate_id,trial_role \
    --metric <primary_metric> --split test --json

  python3 scripts/exp_stats.py compare \
    --hub <exp_workspace>/exp_hub \
    --base-ids T-0010,T-0011,T-0012 --cand-ids T-0013,T-0014,T-0015 \
    --metric <primary_metric> --test auto --seed 42 --resamples 10000 --json

  python3 scripts/exp_stats.py holm --pvalues <pvals.json> --alpha 0.05 --json
  ```

### Stage 5（`S5_ablation_stress` + 事后灵魂三问审稿与写作交接）：顶会/顶刊完整矩阵、痛点可视化核验、`PASS` 与 `writing_handoff/` 导出

1. **补齐顶会/顶刊完整全量矩阵、痛点解决系列可视化并预检六条表格红队铁律**（详参 [writing-handoff-contract.md](references/writing-handoff-contract.md)）：
   - 完整渐进或留一全量消融（零 `--` 空格，跨协议拆左右双面板 `(a)/(b)`；表征+RL 须做 2×2 交叉消融）；
   - 等参数对照与置乱验证、≥ 6 个同协议 SOTA 基线（年份升序，顶会/顶刊与预印本隔离）、纯净压力/OOD 表（禁混中间子模块）、跨基座验证（如契约规划了副/跨基座）、同卡实测效率/帕累托数据，以及**完整痛点解决系列可视化图组**；
   ```bash
   python3 scripts/exp_gate.py check-ablation \
     --hub <exp_workspace>/exp_hub --candidate <candidate_id> \
     --table-blueprints <table_blueprints.json> --json

   python3 scripts/exp_gate.py check-table-rules \
     --tables <table_blueprints.json> --json
   ```
2. **阶段 B 跑完后盲态审稿人委员会数据评判（含灵魂三问实证核验 + 模块故障实证诊断审计）**（详参 [reviewer-committee-protocol.md](references/reviewer-committee-protocol.md) 与 [module-fault-diagnosis-protocol.md](references/module-fault-diagnosis-protocol.md)，Schema 见 [review-verdict.schema.json](templates/review-verdict.schema.json)）：
   - 4 位盲审专家（`R1`–`R4`，推荐跨模型只读 `ask-sol --review --effort high`）只看真实账本、代码 diff、双视角痛点可视化图与原始日志，`AC_meta_synthesizer` 合成机读 `review_verdict_v1.xxxx.json`（`schema_version: "1.4"`, `review_phase: "post_experiment"`，含 **`module_fault_diagnosis[]` 6 要素实证模块诊断卡**、`why_effective_and_solves_painpoints[]` 灵魂三问实证与 `visualization_evidence_refs[]`、`painpoint_visualization_verified`、`top_venue_readiness`（含 `venue_type: "top_conference" | "top_journal" | "both"`）与 `plain_language_summary`），同时按 [experiment-review-report-template.md](templates/experiment-review-report-template.md) 输出面向用户的**人话版《实验结果审稿与顶会/顶刊评判报告》**（`experiment_review_report_v1.xxxx.md`，§3.2 双视角可视化核验 + §四实证模块健康与故障诊断卡）；
   ```bash
   python3 scripts/exp_ledger.py verify --hub <exp_workspace>/exp_hub --json

   python3 scripts/exp_gate.py evaluate-review \
     --hub <exp_workspace>/exp_hub \
     --verdict <exp_workspace>/exp_hub/review_verdict_v1.0001.json --json
   ```
   - **放行 `PASS` 硬条件**：0 项一票否决硬红线（8 项全清零，含 `VETO_INCREMENTAL_OR_DERIVATIVE`；`v1.4` 同时强制校验 `module_fault_diagnosis[]` 非空、每条非 `INCONCLUSIVE` 项均绑定真实账本 `trial_id` 否则触发 `VETO_INTEGRITY` `UNGROUNDED_MODULE_DIAGNOSIS`，且无未决 `FAULT_CONFIRMED` 否则触发 `VETO_INCOMPATIBLE` `UNRESOLVED_MODULE_FAULT`）+ `aggregate_score >= 80`（CCF-A / 顶刊推荐 `>= 85`）+ 5 维均 `>= 7.0/10` + 0 未决 `MAJOR` + 灵魂三问与双视角痛点可视化验证齐全 + `top_venue_readiness.ready_for_top_venue == true`。
   - **未达顶会/顶刊录用线的精准闭环**：若实证诊断卡锁定了局部确诊病灶，**保护健康部件不动，仅对病灶单点修复复验**；若本轮方案本体经全量验证仍未能 `PASS`，立即归档全量实证教训，调用 `exp_ledger.py queue-next --mark-current pivoted` **回到上游调研 MD 文档挑选下一套备选创新模块（或切备选基座）**，重新完成自研原创设计、数学/双视角可视化/故障矩阵规划与事前审稿，开启下一轮完整全量训练与全量消融！
3. **冻结 `Ours`、导出 `writing_handoff/` 与无损 `tmp/` 归档**（Schema 见 [writing-handoff.schema.json](templates/writing-handoff.schema.json)）：
   ```bash
   python3 scripts/exp_handoff.py export \
     --hub <exp_workspace>/exp_hub \
     --venue <cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|acmmm|tpami|ijcv|jmlr|tro|ral|tip|tnnls|tmm|top_journal> \
     --method-name "<MethodName>" \
     --table-blueprints <table_blueprints.json> \
     --figure-blueprints <figure_blueprints.json> --json

   python3 scripts/exp_handoff.py audit --hub <exp_workspace>/exp_hub --json

   # 可选：若本机已安装 matplotlib，生成零 CM 字体（TNR/STIX, pdf.fonttype=42）实验图
   python3 scripts/plot_figures_optional.py render \
     --blueprints <exp_workspace>/exp_hub/writing_handoff/figure_blueprints.json \
     --out-dir <exp_workspace>/exp_hub/writing_handoff/figures --formats pdf,png --json
   ```
   - 导出清单包含：`experiment_handoff.json`、`module_registry.json`、`table_blueprints.json`、`figure_blueprints.json`（自动透传 `painpoint_mechanism_visualizations[]` 及其 `viz_perspective` 与 `required_logging_hooks[]`）、`cvpr_fig_fact_sheet.md`、`EXPERIMENT-AUDIT.md`（含自研原创性与数学/双视角可视化映射、审稿人灵魂三问核验、真实性压倒效率审计与实证模块故障诊断摘要）、`tables/*.tex`（纯 `booktabs`、零 `|`/`\resizebox`/`?`/`\texttt`/`\textsc`/`snake_case`，顶会与顶刊默认表题在表上，仅 `acl`/`emnlp` 在表下）与 `csv/*.csv`。
   - 每次 `v1.xxxx` 升级均通过 `exp_handoff.py archive` 将旧版产物无损移入 `<exp_workspace>/tmp/suhan-paper-experiment/` 并生成 `SHA256SUMS.txt`；严禁永久删除，亦不移入系统废纸篓。

---

## 三、与其他独立 Skill 的解耦联动

本 Skill 严格保持独立，仅通过标准文件契约与 CLI 参数与其他组件交互（绝不侵入或合并外部 Skill 内部规则）：

- **上游承接 `suhan-paper-research`（`v1.5`）**：见 [suhan-paper-research/SKILL.md](../suhan-paper-research/SKILL.md)。直接消费其调研主报告（`survey_report_path`）、`focus_direction_brief_v1.xxxx.md`、`papers_v1.xxxx.json`、`references_v1.xxxx.bib`、痛点表、开源核验与硬件账本，并在本轮未达顶会/顶刊水平时自动回查调研 MD 文档挖掘备选创新思路。
- **代码实现与独立盲审联动 `suhan-ai-team`（`ask-sol v2.5.0`）**：契约见 [INTERFACES.md](../../plugins/suhan-ai-team/INTERFACES.md)，模板见 [fleet-experiment-template.json](templates/fleet-experiment-template.json) 与 [compute-and-execution-guide.md](references/compute-and-execution-guide.md)。Gemini 任唯一总指挥，通过 `ask-sol --worktree` / `--fleet`（`--caller suhan-paper-experiment`）派发 **GPT-6.3-Astra (`high`/`xhigh`)** 实现隔离分支的自研 PyTorch 模块（端到端接入完整全量训练管线并输出可视化探针日志），并以只读 `ask-sol --review --effort high` 充当跨模型盲审红队。
- **下游交付 `suhan-paper-writing`（`v3.4`）**：见 [suhan-paper-writing/SKILL.md](../suhan-paper-writing/SKILL.md) 与 [writing-handoff-contract.md](references/writing-handoff-contract.md)。`exp_hub/writing_handoff/` 下的 `module_registry.json`、`table_blueprints.json`、`figure_blueprints.json`（含痛点解决系列可视化）、`tables/*.tex`、`csv/*.csv`、`experiment_handoff.json` 与 `EXPERIMENT-AUDIT.md` 可无缝输入 `writing` Stage 0 / Stage 3 / Stage 4。
- **下游交付 `suhan-cvpr-fig`（`v1.2`）与 `suhan-ppt-skill`（`v1.2`）**：见 [suhan-cvpr-fig/SKILL.md](../suhan-cvpr-fig/SKILL.md) 与 [suhan-ppt-skill/SKILL.md](../suhan-ppt-skill/SKILL.md)。`cvpr_fig_fact_sheet.md` 原生满足 Phase 0 五项事实表与 `figure_symbol_registry`，实验结果、痛点可视化与消融图亦可直接转化为组会/答辩 PPTX。

---

## 四、按需加载专项手册、模板清单与维护铁律

| 场景 / 阶段 | 必读手册或模板 |
| :--- | :--- |
| **撰写面向用户的通俗中文规划稿（开工前含双备份、自研数学、双视角可视化与钩子、故障诊断矩阵、真实性红线与灵魂三问事前评判）** | [templates/experiment-plan-template.md](templates/experiment-plan-template.md) |
| **撰写跑完后的通俗中文审稿与顶会/顶刊评判报告（含双视角可视化核验、实证模块故障诊断卡与灵魂三问实证）** | [templates/experiment-review-report-template.md](templates/experiment-review-report-template.md) |
| **执行实证根基模块故障诊断、开工前症状矩阵判别力自检、真实性压倒效率与双视角可视化钩子设计（v1.4 核心）** | [references/module-fault-diagnosis-protocol.md](references/module-fault-diagnosis-protocol.md) |
| 了解 2024–2026 自动实验框架选型取舍 | [references/benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md) |
| 执行 Stage 0–5 全量验证、全量闭环回捞、6 维兼容诊断与防 p-hacking | [references/scientific-validation-ladder.md](references/scientific-validation-ladder.md) |
| 运行双阶段审稿人委员会（灵魂三问事前+事后）、8 项否决与状态机 | [references/reviewer-committee-protocol.md](references/reviewer-committee-protocol.md) |
| 配置本地/SSH/Slurm 算力、OOM/NaN 监控与 `ask-sol` 派单 | [references/compute-and-execution-guide.md](references/compute-and-execution-guide.md) |
| 在 Antigravity `/goal` 模式下通宵安全自治迭代与上游调研 MD 自动回捞 | [references/goal-mode-autonomy.md](references/goal-mode-autonomy.md) |
| 对齐 `suhan-paper-writing v3.4` 六条表格铁律、顶刊表题、痛点可视化与 `suhan-cvpr-fig` 交接 | [references/writing-handoff-contract.md](references/writing-handoff-contract.md) |
| 机读 JSON Schema 与 `--fleet` 配置模板 | [experiment-charter.schema.json](templates/experiment-charter.schema.json) · [experiment-ledger-entry.schema.json](templates/experiment-ledger-entry.schema.json) · [review-verdict.schema.json](templates/review-verdict.schema.json) · [writing-handoff.schema.json](templates/writing-handoff.schema.json) · [fleet-experiment-template.json](templates/fleet-experiment-template.json) |

### 维护与归档铁律
- **无损归档原则**：用户实验项目内所有被替代的旧版规划稿、审稿报告、兼容性诊断与交接快照，一律通过 `exp_handoff.py archive` 无损移入 `<exp_workspace>/tmp/suhan-paper-experiment/`（防重名子目录 + `SHA256SUMS.txt`），**严禁永久删除或移入系统废纸篓**；权重清理遵循 `exp_exec.py clean-ckpts --dry-run` 先审后删原则。
- **本 Skill 升级规范**：普通科研实验任务**严禁**顺手修改本 Skill 目录；仅当用户明确要求升级本 Skill 或发现根因缺陷时方可修改，修改前须带 `SHA256SUMS.txt` 将旧版完整备份至 `suhan-ai-toolkit/tmp/suhan-paper-experiment-vX.Y-backup/`，修改后必须跑通全量纯标准库单元测试：
  ```bash
  python3 -B -m unittest discover -s skills/suhan-paper-experiment/scripts/tests -v
  ```
