---
name: suhan-paper-experiment
description: >-
  Universal SOTA top-venue AI/ML/PyTorch/Embodied AI autonomous experimentation
  skill (v1.2) — the middle pillar of the Suhan Paper Trilogy bridging
  suhan-paper-research (upstream) and suhan-paper-writing / suhan-cvpr-fig
  (downstream). Enforces plain-language Chinese user-facing plans and review
  reports (zero >25-line raw JSON dumps, zero unexplained internal jargon,
  audited via exp_gate.py check-plan [--strict-originality]), a Full-Training-First
  default (experiment_mode: full_train_first with S2_full_ablation complete full
  training of Backbone + Innovation Modules, keeping S1_sanity as a <5 min
  engineering smoke check covering train + eval/simulator imports & DDP forward
  routing, and proxy_then_full/S2_falsify strictly as an opt-in fallback), a
  6-stage Scientific Validation Ladder (S0 baseline & val forensics -> S1 <5 min
  sanity -> S2_full_ablation full-training ablations -> S3 6-point backbone-module
  compatibility -> S4 locked multi-seed & controlled test unlock -> S5 top-venue
  >=6 SOTA matrix & writing_handoff export), a SHA-256 tamper-evident
  experiment_ledger.jsonl, a Dual-Phase adversarial Reviewer Committee (Phase A
  pre_experiment critique with originality/coupling-depth/anti-derivative audit
  + Phase B post_experiment data-driven top_venue_readiness verdict with 4 blind
  specialists + Area Chair, 8 Hard Vetoes including VETO_INCREMENTAL_OR_DERIVATIVE,
  deterministic routing), native Antigravity /goal-mode overnight autonomy with
  Stop-hook guardrails, decoupled PyTorch delegation via ask-sol v2.5.0,
  pure-stdlib Python 3 CLI scripts, and lossless tmp/suhan-paper-experiment/
  archival. Trigger whenever the user wants to design, plan, run, diagnose,
  iterate, or audit top-venue experiments (CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/
  EMNLP/IEEE), validate whether innovative modules are genuinely effective,
  original, and compatible with a backbone via complete full training, run /goal
  overnight experimentation loops, or compile verified tables/figures/
  module_registry for suhan-paper-writing.
---

# Suhan Paper Experiment（v1.2）— 通用 SOTA 顶会实证实验、原创性反套壳门控、全量消融与双阶段审稿闭环 Skill

版本：1.2，2026-12-31。作为 **Suhan Paper Trilogy（调研 → 实验 → 写作）** 的中枢实证支柱，本 Skill 向上承接 `suhan-paper-research`（`v1.5`）的实证痛点、原创性边界预检、顶会全开源候选池与硬件账本，向下向 `suhan-paper-writing`（`v3.4`）与 `suhan-cvpr-fig`（`v1.2`）交付 **100% 溯源可审计的定稿 `Ours` 基座+模块组合、精确表格/图表蓝图、纯 `booktabs` LaTeX 表格片段与 Phase 0 架构图事实表**。变更历史见 [CHANGELOG.md](CHANGELOG.md)，2024–2026 顶会自动实验框架对标见 [benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md)。

> **v1.2 五大核心支柱（针对真实 CCF-A 科研与原创性防拒全面升级）**：
> 1. **面向用户的通俗表达铁律（说人话 + 人机分层）**：所有给用户阅读的 Markdown 文档（`experiment_plan_v1.xxxx.md`、`experiment_review_report_v1.xxxx.md`、`goal_checkpoint.md`）必须用清晰、直观的大白话中文撰写；**严禁**粘贴超过 25 行的原始 JSON 块（机器契约单独存放在 `exp_hub/experiment_charter.json`），**严禁**在标题和正文裸露未经解释的内部状态码/脚本枚举/哈希字段名；规划稿须经 `exp_gate.py check-plan` 自动化把关。
> 2. **完整全量训练优先（`experiment_mode: "full_train_first"`，默认模式）**：所有用于验证“创新模块有没有用、能不能解决痛点”的核心实验与消融实验（`S2_full_ablation`、`S3_compat`、`S4_full_multiseed`、`S5_ablation_stress`），均默认执行 **`基座 + 创新模块` 的完整全量训练**（`full_training: true`：纯基座全量 → `+模块 A` 全量 → `+模块 A+B` 全量 → 完整 `Ours` 全量，并按需附全量等参数对照与关键信号置乱对照）。`S1_sanity` 仅作 `<5 min` 工程冒烟（防代码拼写/形状/OOM 崩溃，绝不充当实验结果）；低成本代理预筛（`experiment_mode: "proxy_then_full"` / `S2_falsify`）仅在用户因算力极度紧张而显式要求时启用。
> 3. **直观四段式实验规划模板**：[experiment-plan-template.md](templates/experiment-plan-template.md) 按科研人员的自然思维组织规划稿：一页纸总览 → **确定的基座模型（有哪几个）** → **核心痛点（每个痛点一句大白话）** → **逐痛点首选方法 + 多套备选方法** → **组合方案与完整全量实验清单** → **开工前审稿人事前评判 + 跑完后顶会评判标准** → **3–5 条简单待拍板问题**。
> 4. **双阶段审稿人委员会（开工前事前评判 + 跑完后数据评判）**：
>    - **阶段 A（`review_phase: "pre_experiment"`）**：开工前直接写入规划稿，硬核论证“为什么所选模块+基座有效、为何能解每个痛点、**与最接近前作的原创性边界/耦合深度/同基座对照是否过关**、有哪些适配隐患、顶会审稿人会怎么怼”，给出事前放行结论（`APPROVE_LAUNCH` / `REVISE_COMBINATION` / `SWITCH_TO_BACKUP`）；
>    - **阶段 B（`review_phase: "post_experiment"`）**：完整全量实验跑完后，4 位盲审专家 + 仲裁主席只看真实日志与统计数据，执行 **8 项一票否决硬闸门**与 `top_venue_readiness` 顶会录用线判定，输出人话版 [experiment-review-report-template.md](templates/experiment-review-report-template.md) 与机读裁决，决定放行写作还是微调/修适配/重构/切换备选方案重跑完整全量训练。
> 5. **原创性与反套壳硬闸门（`v1.2` 新增：`originality_audit` + 第 8 项硬否决 `VETO_INCREMENTAL_OR_DERIVATIVE`）**：
>    - 开工前与跑完后双阶段确定性校验 **最接近前作 3 维本质差异矩阵**、**算法耦合深度**（冲击 CCF-A 时阻断仅挂松散辅助头 `loose_auxiliary_head` 而未深入策略优化/表示学习/闭环反馈的方案）以及 **同基座纯基线对照**（严禁仅凭更换新一代基座宣称超越旧基座竞品），触犯即由 `exp_gate.py evaluate-review` 阻断放行并路由架构重构。
> - **优先级仲裁铁律**：**科学真实性与原始日志溯源 > 不可变评测锁与防作弊硬闸门 > 完整全量验证、统计显著性与基座兼容性 > `/goal` 预算与硬件安全水位 > 单次指标涨幅**。严禁编造/插值/补零任何实验数字，严禁修改评测脚本或偷看测试集调参。

---

## 一、面向用户的通俗表达铁律（Plain-Language Iron Rule）

本 Skill 严格实行**「人读 Markdown」与「机读 JSON」双层分离**：

| 文档层级 | 典型文件 | 读者 | 强制表达规范 |
| :--- | :--- | :---: | :--- |
| **人读文档（通俗中文）** | `experiment_plan_v1.xxxx.md`、`experiment_review_report_v1.xxxx.md`、`exp_hub/goal_checkpoint.md` | 人类研究者 / 导师 | ① 全程清晰大白话中文；② **禁止**贴 `>25` 行原始 JSON；③ **禁止**在标题与正文裸露未解释的内部状态/枚举/脚本字段名；④ 首次出现统计/ML 专业术语时立即附 **1 句大白话解释**（是什么 + 防什么坑） |
| **机读契约（严格 Schema）** | `exp_hub/experiment_charter.json`、`exp_hub/experiment_ledger.jsonl`、`exp_hub/review_verdict_v1.xxxx.json`、`exp_hub/goal_state.json` | Python CLI 脚本与盲审程序 | 100% 遵循 `templates/*.schema.json` 精确字段、枚举与 SHA-256 哈希链 |

### 内部术语 → 面向用户“人话”翻译对照表

撰写面向用户的规划稿、审稿报告和进度晨报时，**必须**将下表左侧的内部机读标识翻译为右侧的人话（技术字段名仅可留在单独的 `exp_hub/*.json` 或极简“附录/技术对照”小节）：

| 内部机读标识（正文禁止裸露） | 面向用户的规范“人话”表达 |
| :--- | :--- |
| `eval_manifest_sha256` | **防篡改测评锁**（把官方评测脚本和数据划分锁成指纹，防止实验中途改口径） |
| `S1_sanity` | **`<5 分钟` 工程冒烟检查**（只排查代码拼写、维度报错和爆显存，不算实验结果） |
| `S2_full_ablation` (`full_training: true`) | **完整全量训练与全量消融实验**（基座 + 创新模块从头/完整跑满，逐个验真提分） |
| `S2_falsify` (`proxy_then_full`) | **低成本快速预筛（仅在算力极紧且你同意时启用）** |
| `placebo` / `scramble` | **等参数简单对照**（防堆参数假涨分） / **关键信号打乱对照**（验证提分真来自所宣称机理） |
| `bypass` (`delta_bypass`) | **推理期关闭模块体检**（把模块临时关掉看会不会掉分，防止模块沦为摆设） |
| `VETO_*` | **顶会硬红线拦截**（如“诚信与测评锁红线”“未赢等参数对照红线”“基座不兼容红线”等） |
| `git.dirty == false` | **代码版本已干净锁定**（无未提交临时改动，确保结果 100% 可复现） |
| `tried_signatures` | **历史配置去重清单**（防止忘记以前试过的失败配置而重复浪费显卡） |
| `PAUSED_FOR_TEST_UNLOCK` / `BUDGET_EXHAUSTED_SAFE_STOP` | **已跑完验证集，暂停等你确认解锁测试集** / **已达预算上限，安全停机保存现有最优成果** |

### 规划稿自动化通俗度与结构质检（开工前必跑）

生成 `experiment_plan_v1.xxxx.md` 后，**必须**在交付用户拍板前运行 `exp_gate.py check-plan`（退出码 `0` 才允许呈交用户）：

```bash
python3 scripts/exp_gate.py check-plan \
  --plan <project_dir>/experiment_plan_v1.0001.md \
  --charter <exp_workspace>/exp_hub/experiment_charter.json \
  --mode full_train_first --json
```

该命令确定性拦截 4 类常见毛病：① 正文夹带超过 25 行的原始 `json` 代码块；② 正文/标题泄漏未解释的内部枚举与脚本黑话；③ 缺失「确定基座 / 一句话痛点 / 逐痛点首选+备选方法 / 组合全量清单 / 审稿人事前评判与事后标准」任一必选章节；④ 在默认 `full_train_first` 模式下拿冻结基座/子集代理冒充完整全量训练。

---

## 二、6 阶段门控实证流水线（默认 `full_train_first`，不跳步、不造数）

> 所有核心脚本均支持 `--json` 输出，并遵循统一退出码：`0` = 通过，`1` = 门控/审计未通过，`2` = 输入/Schema 异常。5 份 JSON Schema 与 2 份用户向 Markdown 模板位于 [templates/](templates/experiment-plan-template.md)。

### Stage 0（`S0_baseline`）：立项规划、开工前审稿人事前评判、基线复现与 `val` 失败池取证

1. **双文件立项（人读规划 + 机读契约）**：
   - 读取 `suhan-paper-research` 上游产物（`papers_v1.xxxx.json`、`focus_direction_brief_v1.xxxx.md`、痛点表、开源核验与硬件账本）；
   - 按 [experiment-charter.schema.json](templates/experiment-charter.schema.json) 在 `exp_hub/experiment_charter.json` 落盘机读契约（默认 `experiment_mode: "full_train_first"`，填入 `backbones[]`、带 `one_sentence_summary` / `primary_method` / `backup_methods[]` 的 `painpoint_targets[]`、`combination_plan` 与 `pre_experiment_review`）；
   - 按 [experiment-plan-template.md](templates/experiment-plan-template.md) 撰写通俗中文规划稿 `experiment_plan_v1.xxxx.md`，其中第 6 节必须包含实质性的**开工前审稿人事前评判（Phase A，`review_phase: "pre_experiment"`）**；
   - 运行 `exp_gate.py check-plan` 与 `exp_gate.py evaluate-review`（验证事前评判机制论证与放行结论 `APPROVE_LAUNCH | REVISE_COMBINATION | SWITCH_TO_BACKUP`），再以 `/plan` 模式交由用户拍板 3–5 个简单问题。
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
   - 按基座完整流程复现确认基座，按 [experiment-ledger-entry.schema.json](templates/experiment-ledger-entry.schema.json) 登记基线记录（`stage: "S0_baseline"`, `trial_role: "baseline"`, `split: "val"`, `full_training: true`）；
   - 运行逐样本离线取证，剥离协议不可达与工程 Bug，锁定真实的 `controllable_painpoint_pool` 与 `painpoint_slice`：
     ```bash
     python3 scripts/exp_stats.py forensics \
       --base-records <val_base_records.jsonl> \
       --cand-records <val_base_records.jsonl> \
       --id-key sample_id --outcome-key passed --slice-key subset --json
     ```
   - **退出门控**：基线指标落入官方报告容差内、`eval_manifest_sha256` 已锁、真实可控痛点池非微不足道（否则 `<= 2` 次排障失败即触发 `ABORT_ESCALATE`）。**严禁在 Stage 0–3 触碰 `test` 集调参或标定阈值**。

### Stage 1（`S1_sanity`）：`<5 min` 纯工程冒烟门控（只防代码报错，绝不算实验结果）

每个新候选模块或新代码分支（`exp/cand-<id>-<slug>`）在启动任何多小时完整全量训练前，**强制**先过 `<5 min` 工程冒烟（可由 `ask-sol --worktree` 委托 GPT-6.3-Astra 按 [compute-and-execution-guide.md](references/compute-and-execution-guide.md) 与 [fleet-experiment-template.json](templates/fleet-experiment-template.json) 实现）：

```bash
python3 scripts/exp_exec.py plan-run \
  --hub <exp_workspace>/exp_hub --trial-spec <sanity_spec.json> --json

python3 scripts/exp_exec.py wrap-cmd \
  --trial-id T-0002 --log <exp_workspace>/exp_hub/logs/T-0002.log \
  --cmd "<sanity_train_cmd>" --timeout-sec 300 --nan-abort --oom-abort --json
```

- **唯一职责（v1.2 四项必检）**：① 验证输入/输出张量 `shape`/`dtype`/`device` 显式断言、1–2 batch 全阶段前向+反向损失有限且新模块参数梯度非零（`dead_param_ratio == 0`）、单卡峰值显存 `<= safe_vram_ceiling_gb`、随机种子固定；② 验证附加模块经由 `DDP(module)(...)` 走 `forward()`（严禁 `_unwrap` 绕过 DDP 梯度规约）；③ `--system-site-packages` 虚拟环境统一用 `python -m torch.distributed.run` 启动且建于持久化共享盘；④ 同步完成**后置评测脚本与仿真环境导入预检**（防止 15 小时全量训练结束后因缺评测包崩断）。
- 登记账本（`stage: "S1_sanity"`, `full_training: false`）后即可解锁 `S2_full_ablation`（或 opt-in `S2_falsify`）。**严禁把 `S1_sanity` 跑出的任意数字写成实验结论或替代完整全量训练**。

### Stage 2（默认 `S2_full_ablation` 完整全量消融 / 可选 `S2_falsify` 低成本预筛）

- **默认模式（`experiment_mode: "full_train_first"` → `stage: "S2_full_ablation"`, `full_training: true`）**：
  - 按 [scientific-validation-ladder.md](references/scientific-validation-ladder.md) 执行**基座 + 创新模块的完整全量训练与渐进消融**：
    1. `Pure Backbone (full_training: true)`：纯基座完整全量训练基准；
    2. `Backbone + Mod A (full_training: true)`：验证痛点 1 模块在完整全量训练下的独立净收益；
    3. `Backbone + Mod A + Mod B (full_training: true)` → `Full Ours (full_training: true)`：验证完整组合在完整全量训练下的协同收益；
    4. 按需并行登记完整全量训练的 **等参数简单对照（`trial_role: "placebo"`, `full_training: true`）** 与 **关键信号置乱对照（`trial_role: "scramble"`）**，从根源排除“加参数红利”与“伪机理”。
  - **硬拦截铁律**：在 `full_train_first` 模式下，`exp_ledger.py record/verify` 与 `exp_gate.py check-compat/check-ablation` 强制拒绝任何在 `S2_full_ablation` / `S3_compat` / `S4_full_multiseed` / `S5_ablation_stress` 标记 `full_training: false` 的记录（返回退出码 `1`）。
- **可选降级模式（`experiment_mode: "proxy_then_full"` → `stage: "S2_falsify"`）**：
  - **仅当用户明确因显卡算力受限、主动要求先做低成本代理预筛时**，才在 `experiment_charter.json` 显式设 `experiment_mode: "proxy_then_full"`，先在冻结基座+轻量头或代表性 `val` 子集上跑四对照（`baseline` / `placebo` / `candidate` / `scramble`）证伪，通过后再进入完整全量训练。

```bash
python3 scripts/exp_ledger.py record \
  --hub <exp_workspace>/exp_hub --entry <trial_entry.json> --check-git --json

python3 scripts/exp_stats.py compare \
  --hub <exp_workspace>/exp_hub --base-ids T-0001 --cand-ids T-0003 \
  --metric <primary_metric> --test bootstrap --seed 42 --resamples 10000 --json
```

- **退出门控**：`val` 主指标与痛点切片配对 Bootstrap 95% CI 下界 `> 0` + 非痛点切片无明显退化（默认回撤 `<= 0.5%` 相对值）+ 0 NaN/OOM（若跑了等参数 `placebo` / `scramble` 亦须全部过关）。未过者立即打标签 `exp/discard/<trial_id>` 留证，并按诊断切入调参、修适配、重构或直接切换规划中预留的**备选方法**重跑完整全量训练。

### Stage 3（`S3_compat`）：完整全量集成与 6 维基座-模块兼容性诊断

在完整全量训练（`full_training: true`，仅限 `val`）的收敛模型上执行 **6 维基座-模块兼容性体检**（详参 [scientific-validation-ladder.md](references/scientific-validation-ladder.md)）：
1. **特征接口对齐**：注入点特征范数比、余弦/CKA 漂移与方差/秩塌缩检测；
2. **梯度尺度与冲突**：早/中/晚步 `‖∇_module‖ / ‖∇_backbone‖`、死参数比例及主辅损失梯度余弦；
3. **推理旁路 / 死门控体检（`trial_role: "bypass"`）**：推理期置零/旁路新模块，要求 `delta_bypass > 0`（证明基座真在用新模块而非当摆设）；
4. **优化稳定性**：全程 `nan_inf_count == 0`、无持续发散尖峰；
5. **痛点归因与净救回**：`net_rescue = fixed - broken > 0`，确认提分源于目标痛点而非拆东墙补西墙；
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

### Stage 5（`S5_ablation_stress` + 事后审稿委员会与写作交接）：顶会完整矩阵、数据评判 `PASS` 与 `writing_handoff/` 导出

1. **补齐顶会完整全量矩阵并预检六条表格红队铁律**（详参 [writing-handoff-contract.md](references/writing-handoff-contract.md)）：
   - 完整渐进或留一全量消融（零 `--` 空格，跨协议拆左右双面板 `(a)/(b)`；表征+RL 须做 2×2 交叉消融）；
   - 等参数对照与置乱验证、≥ 6 个同协议 SOTA 基线（年份升序，顶会与预印本隔离）、纯净压力/OOD 表（禁混中间子模块）、跨基座验证（如契约规划了 `backbones[]` 副基座）、同卡实测效率/帕累托数据；
   ```bash
   python3 scripts/exp_gate.py check-ablation \
     --hub <exp_workspace>/exp_hub --candidate <candidate_id> \
     --table-blueprints <table_blueprints.json> --json

   python3 scripts/exp_gate.py check-table-rules \
     --tables <table_blueprints.json> --json
   ```
2. **阶段 B 跑完后盲态审稿人委员会数据评判**（详参 [reviewer-committee-protocol.md](references/reviewer-committee-protocol.md)，Schema 见 [review-verdict.schema.json](templates/review-verdict.schema.json)）：
   - 4 位盲审专家（`R1`–`R4`，推荐跨模型只读 `ask-sol --review --effort high`）只看真实账本、代码 diff 与原始日志，`AC_meta_synthesizer` 合成机读 `review_verdict_v1.xxxx.json`（`review_phase: "post_experiment"`，含 `top_venue_readiness` 与 `plain_language_summary`），同时按 [experiment-review-report-template.md](templates/experiment-review-report-template.md) 输出面向用户的**人话版《实验结果审稿与顶会评判报告》**（`experiment_review_report_v1.xxxx.md`）；
   ```bash
   python3 scripts/exp_ledger.py verify --hub <exp_workspace>/exp_hub --json

   python3 scripts/exp_gate.py evaluate-review \
     --hub <exp_workspace>/exp_hub \
     --verdict <exp_workspace>/exp_hub/review_verdict_v1.0001.json --json
   ```
   - **放行 `PASS` 硬条件**：0 项一票否决硬红线（8 项全清零，含 `VETO_INCREMENTAL_OR_DERIVATIVE`）+ `aggregate_score >= 80`（CCF-A 推荐 `>= 85`）+ 5 维均 `>= 7.0/10` + 0 未决 `MAJOR` + `top_venue_readiness.ready_for_top_venue == true`。未通过则按确定性裁决回环调参 / 修适配 / 重构 / 切换备选方法重跑完整全量训练 / 安全升级交还人类。
3. **冻结 `Ours`、导出 `writing_handoff/` 与无损 `tmp/` 归档**（Schema 见 [writing-handoff.schema.json](templates/writing-handoff.schema.json)）：
   ```bash
   python3 scripts/exp_handoff.py export \
     --hub <exp_workspace>/exp_hub --venue <cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee> \
     --method-name "<MethodName>" \
     --table-blueprints <table_blueprints.json> \
     --figure-blueprints <figure_blueprints.json> --json

   python3 scripts/exp_handoff.py audit --hub <exp_workspace>/exp_hub --json

   # 可选：若本机已安装 matplotlib，生成零 CM 字体（TNR/STIX, pdf.fonttype=42）实验图
   python3 scripts/plot_figures_optional.py render \
     --blueprints <exp_workspace>/exp_hub/writing_handoff/figure_blueprints.json \
     --out-dir <exp_workspace>/exp_hub/writing_handoff/figures --formats pdf,png --json
   ```
   - 导出清单包含：`experiment_handoff.json`、`module_registry.json`、`table_blueprints.json`、`figure_blueprints.json`、`cvpr_fig_fact_sheet.md`、`EXPERIMENT-AUDIT.md`、`tables/*.tex`（纯 `booktabs`、零 `|`/`\resizebox`/`?`/`\texttt`/`\textsc`/`snake_case`）与 `csv/*.csv`。
   - 每次 `v1.xxxx` 升级均通过 `exp_handoff.py archive` 将旧版产物无损移入 `<exp_workspace>/tmp/suhan-paper-experiment/` 并生成 `SHA256SUMS.txt`；严禁永久删除，亦不移入系统废纸篓。

---

## 三、与其他独立 Skill 的解耦联动

本 Skill 严格保持独立，仅通过标准文件契约与 CLI 参数与其他组件交互（绝不侵入或合并外部 Skill 内部规则）：

- **上游承接 `suhan-paper-research`（`v1.4`）**：见 [suhan-paper-research/SKILL.md](../suhan-paper-research/SKILL.md)。直接消费其 `papers_v1.xxxx.json`、`references_v1.xxxx.bib`、`focus_direction_brief_v1.xxxx.md`、双一票否决开源模块蓝图与硬件账本，映射生成人读 `experiment_plan_v1.xxxx.md` 与机读 `exp_hub/experiment_charter.json`。
- **代码实现与独立盲审联动 `suhan-ai-team`（`ask-sol v2.5.0`）**：契约见 [INTERFACES.md](../../plugins/suhan-ai-team/INTERFACES.md)，模板见 [fleet-experiment-template.json](templates/fleet-experiment-template.json) 与 [compute-and-execution-guide.md](references/compute-and-execution-guide.md)。Gemini 任唯一总指挥，通过 `ask-sol --worktree` / `--fleet`（`--caller suhan-paper-experiment`）派发 **GPT-6.3-Astra (`high`/`xhigh`)** 实现隔离分支的 PyTorch 模块（端到端接入完整全量训练管线），并以只读 `ask-sol --review --effort high` 充当跨模型盲审红队。
- **下游交付 `suhan-paper-writing`（`v3.4`）**：见 [suhan-paper-writing/SKILL.md](../suhan-paper-writing/SKILL.md) 与 [writing-handoff-contract.md](references/writing-handoff-contract.md)。`exp_hub/writing_handoff/` 下的 `module_registry.json`、`table_blueprints.json`、`figure_blueprints.json`、`tables/*.tex`、`csv/*.csv`、`experiment_handoff.json` 与 `EXPERIMENT-AUDIT.md` 可无缝输入 `writing` Stage 0 / Stage 3 / Stage 4。
- **下游交付 `suhan-cvpr-fig`（`v1.2`）与 `suhan-ppt-skill`（`v1.2`）**：见 [suhan-cvpr-fig/SKILL.md](../suhan-cvpr-fig/SKILL.md) 与 [suhan-ppt-skill/SKILL.md](../suhan-ppt-skill/SKILL.md)。`cvpr_fig_fact_sheet.md` 原生满足 Phase 0 五项事实表与 `figure_symbol_registry`，实验结果与消融图亦可直接转化为组会/答辩 PPTX。

---

## 四、按需加载专项手册、模板清单与维护铁律

| 场景 / 阶段 | 必读手册或模板 |
| :--- | :--- |
| **撰写面向用户的通俗中文规划稿（开工前含事前评判）** | [templates/experiment-plan-template.md](templates/experiment-plan-template.md) |
| **撰写跑完后的通俗中文审稿与顶会评判报告** | [templates/experiment-review-report-template.md](templates/experiment-review-report-template.md) |
| 了解 2024–2026 自动实验框架选型取舍 | [references/benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md) |
| 执行 Stage 0–5 全量验证、6 维兼容诊断与防 p-hacking | [references/scientific-validation-ladder.md](references/scientific-validation-ladder.md) |
| 运行双阶段审稿人委员会（事前+事后）、7 项否决与状态机 | [references/reviewer-committee-protocol.md](references/reviewer-committee-protocol.md) |
| 配置本地/SSH/Slurm 算力、OOM/NaN 监控与 `ask-sol` 派单 | [references/compute-and-execution-guide.md](references/compute-and-execution-guide.md) |
| 在 Antigravity `/goal` 模式下通宵安全自治迭代 | [references/goal-mode-autonomy.md](references/goal-mode-autonomy.md) |
| 对齐 `suhan-paper-writing v3.4` 六条表格铁律与 `suhan-cvpr-fig` 交接 | [references/writing-handoff-contract.md](references/writing-handoff-contract.md) |
| 机读 JSON Schema 与 `--fleet` 配置模板 | [experiment-charter.schema.json](templates/experiment-charter.schema.json) · [experiment-ledger-entry.schema.json](templates/experiment-ledger-entry.schema.json) · [review-verdict.schema.json](templates/review-verdict.schema.json) · [writing-handoff.schema.json](templates/writing-handoff.schema.json) · [fleet-experiment-template.json](templates/fleet-experiment-template.json) |

### 维护与归档铁律
- **无损归档原则**：用户实验项目内所有被替代的旧版规划稿、审稿报告、兼容性诊断与交接快照，一律通过 `exp_handoff.py archive` 无损移入 `<exp_workspace>/tmp/suhan-paper-experiment/`（防重名子目录 + `SHA256SUMS.txt`），**严禁永久删除或移入系统废纸篓**；权重清理遵循 `exp_exec.py clean-ckpts --dry-run` 先审后删原则。
- **本 Skill 升级规范**：普通科研实验任务**严禁**顺手修改本 Skill 目录；仅当用户明确要求升级本 Skill 或发现根因缺陷时方可修改，修改前须带 `SHA256SUMS.txt` 将旧版完整备份至 `suhan-ai-toolkit/tmp/suhan-paper-experiment-vX.Y-backup/`，修改后必须跑通全量纯标准库单元测试：
  ```bash
  python3 -B -m unittest discover -s skills/suhan-paper-experiment/scripts/tests -v
  ```
