---
name: suhan-paper-experiment
description: >-
  Universal SOTA top-venue AI/ML/PyTorch/Embodied AI autonomous experimentation
  skill (v1.0) — the middle pillar of the Suhan Paper Trilogy bridging
  suhan-paper-research (upstream) and suhan-paper-writing / suhan-cvpr-fig
  (downstream). Enforces a 6-stage Scientific Validation Ladder (S0 baseline
  reproduction & val-only failure-pool forensics -> S1 1-batch sanity & VRAM
  probe -> S2 fail-cheap minimal falsification vs equal-param placebo &
  key-signal scramble -> S3 modular integration & 6-point backbone-module
  compatibility diagnostics -> S4 full-scale multi-seed validation & controlled
  hold-out test unlock -> S5 top-venue ablation/stress/>=6 SOTA matrix &
  writing_handoff export), a SHA-256 tamper-evident experiment_ledger.jsonl,
  a multi-round adversarial Reviewer Committee (4 blind specialist reviewers +
  Area Chair, 7 Hard Veto gates, 6 deterministic state-machine verdicts),
  native Antigravity /goal-mode long-horizon overnight autonomy with Stop-hook
  guardrails, decoupled PyTorch delegation via ask-sol v2.5.0, pure-stdlib
  Python 3 CLI validation/statistics/handoff scripts, and lossless
  tmp/suhan-paper-experiment/ archival. Trigger whenever the user wants to
  design, run, diagnose, iterate, or audit top-venue experiments (CVPR/ICCV/
  ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE), validate whether innovative modules
  are genuinely effective and compatible with a backbone, run /goal overnight
  experimentation loops, or compile verified tables/figures/module_registry for
  suhan-paper-writing.
---

# Suhan Paper Experiment（v1.0）— 通用 SOTA 顶会实证实验、骨干兼容性诊断与多轮审稿人闭环 Skill

版本：1.0，2026-12-30。作为 **Suhan Paper Trilogy（调研 → 实验 → 写作）** 的中枢实证支柱，本 Skill 向上承接 `suhan-paper-research`（`v1.4`）的实证痛点、顶会全开源候选池与硬件账本，向下向 `suhan-paper-writing`（`v3.4`）与 `suhan-cvpr-fig`（`v1.2`）交付 **100% 溯源可审计的定稿 `Ours` 骨干+模块组合、精确表格/图表蓝图、纯 `booktabs` LaTeX 表格片段与 Phase 0 架构图事实表**。变更历史见 [CHANGELOG.md](CHANGELOG.md)，2024–2026 顶会自动实验框架对标见 [benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md)。

> **核心理念：并非每个顶会候选解法接入目标骨干都能真正生效——唯有经受多阶段受控实验、6 维骨干兼容性诊断与多轮盲审红队委员会检验的 `Ours`，才具备 CCF-A/B 顶会竞争力。**
> - **六阶段科学验证阶梯（`S0`–`S5`）**：依次穿过 `S0_baseline`（锁定不可变评测集哈希 + 本地基线复现 + 仅 `val` 失败池取证）→ `S1_sanity`（1–2 batch 前反向/张量/显存冒烟）→ `S2_falsify`（低成本证伪：等参数廉价安慰剂对照 + 关键信号置乱消融）→ `S3_compat`（6 维骨干-模块兼容性诊断）→ `S4_full_multiseed`（`git.dirty == false` 多随机种子 + 受控 `test` 解锁 + 配对 Bootstrap 95% CI / Holm-Bonferroni）→ `S5_ablation_stress`（对齐 `suhan-paper-writing v3.4` 六条表格红队铁律的完整消融/压力/≥6 SOTA 对比矩阵与交接导出）。详参 [scientific-validation-ladder.md](references/scientific-validation-ladder.md)。
> - **防篡改实验账本与纯标准库工程脚手架**：项目内持久化至 `<exp_workspace>/exp_hub/`，采用 SHA-256 哈希链 `experiment_ledger.jsonl`（每条绑定 `git_sha`、`eval_manifest_sha256`、`log_sha256` 与 `config_signature`），配套 5 个零第三方依赖 Python 3.9+ CLI 工具（`exp_ledger.py`、`exp_stats.py`、`exp_exec.py`、`exp_gate.py`、`exp_handoff.py`）与 1 个严格可选的零 CM 字体绘图脚本（`plot_figures_optional.py`）。
> - **多轮审稿人评判委员会（Reviewer Committee）**：4 位盲态专职审稿人（`R1` 反作弊与公平、`R2` 统计与消融、`R3` 骨干兼容与系统、`R4` 顶会定位与写作就绪）独立审查盲态证据包，由仲裁主席 `AC_meta_synthesizer` 执行 **7 项一票否决硬闸门**并路由 **6 种确定性状态机裁决**（`PASS` / `TUNE_HYPERPARAMS` / `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` / `ABORT_ESCALATE`）。详参 [reviewer-committee-protocol.md](references/reviewer-committee-protocol.md)。
> - **原生兼容 Antigravity `/goal` 无人值守自治模式**：磁盘持久化状态机 `goal_state.json` + `<150` 行晨报 `goal_checkpoint.md`（自动抵抗 `/compact` 上下文压缩）、混合 Git 分支树（`exp/stage0-baseline` + `exp/cand-<id>` + `exp/discard/<trial>`）、预算/耗时/连续崩溃硬上限、确定性 `Stop` 退出门控与显式 `ESCALATED_TO_USER` 人类接管边界。详参 [goal-mode-autonomy.md](references/goal-mode-autonomy.md)。
> - **优先级仲裁铁律**：**科学真实性与原始日志溯源 > 不可变评测锁与防作弊硬闸门 > 统计显著性与骨干兼容性 > `/goal` 预算与硬件安全水位 > 单次指标涨幅**。严禁编造/插值/补零任何实验数字，严禁修改评测脚本或偷看测试集调参。

---

## 一、6 阶段门控实证流水线（Stage 0–Stage 5，不跳步、不造数）

> 所有核心脚本均支持 `--json` 输出，并遵循统一退出码：`0` = 通过，`1` = 门控/审计未通过，`2` = 输入/Schema 异常。实验项目结构、JSON Schema 模板见 [templates/](templates/experiment-charter.schema.json) 下 5 份契约文件。

### Stage 0（`S0_baseline`）：立项契约锁、硬件探测、基线复现与 `val` 失败池取证

1. **承接上游调研与锁定立项契约**：读取 `suhan-paper-research` 导出的 `papers_v1.xxxx.json`、`focus_direction_brief_v1.xxxx.md`、痛点表、双一票否决开源模块蓝图与硬件账本，按 [experiment-charter.schema.json](templates/experiment-charter.schema.json) 编写 `exp_hub/experiment_charter.json`（含确认骨干、痛点目标、排序候选队列 `candidate_queue[]`、主/副/效率指标规范、评测协议与 `/goal` 预算上限）。**在进入 `/goal` 自治循环前，必须先以 `/plan` 模式请用户确认该契约**。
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
   - 物理单卡安全显存上限严格按 `单卡总显存 - 3.0 GiB` 计算（多卡显存不自动合并）。
   - 将已验证的基线源码锁定为不可变 Git 标签 `exp/stage0-baseline`。
3. **基线复现与仅 `val` 失败池离线取证（Empirical Baseline Forensics）**：
   - 复现确认骨干，按 [experiment-ledger-entry.schema.json](templates/experiment-ledger-entry.schema.json) 登记基线记录（`stage: "S0_baseline"`, `trial_role: "baseline"`, `split: "val"`）；
   - 运行逐样本离线取证，严格剥离“协议/几何硬不可达”与“工程 Bug”，锁定真实的 `controllable_painpoint_pool` 与 `painpoint_slice`：
     ```bash
     python3 scripts/exp_stats.py forensics \
       --base-records <val_base_records.jsonl> \
       --cand-records <val_base_records.jsonl> \
       --id-key sample_id --outcome-key passed --slice-key subset --json
     ```
   - **退出门控**：基线指标落在官方报告容差内、`eval_manifest_sha256` 已锁、真实可控痛点池非微不足道（否则 ≤2 次排障失败即触发 `ABORT_ESCALATE` 并写入 `goal_state.status = "ESCALATED_TO_USER"`）。**严禁在 Stage 0–2 触碰 `test` 集做任何调参或阈值标定**。

### Stage 1（`S1_sanity`）：1–2 Batch PyTorch 冒烟、形状/梯度与显存安全门控

每个新候选模块或新代码分支（`exp/cand-<id>-<slug>`）在启动任何正式训练前，**强制**先过 `<5 min` 冒烟校验（可由 `ask-sol --worktree` 委托 GPT-6.3-Astra 按 [compute-and-execution-guide.md](references/compute-and-execution-guide.md) 与 [fleet-experiment-template.json](templates/fleet-experiment-template.json) 实现）：

```bash
python3 scripts/exp_exec.py plan-run \
  --hub <exp_workspace>/exp_hub --trial-spec <sanity_spec.json> --json

python3 scripts/exp_exec.py wrap-cmd \
  --trial-id T-0002 --log <exp_workspace>/exp_hub/logs/T-0002.log \
  --cmd "<sanity_train_cmd>" --timeout-sec 300 --nan-abort --oom-abort --json
```

- **核查底线**：显式断言输入/输出张量 `shape`/`dtype`/`device`（禁静默 `squeeze`/`reshape`）、1–2 batch 前向+反向损失有限且新模块参数梯度非零、单卡峰值显存 `<= safe_vram_ceiling_gb`、随机种子固定。
- 登记账本（`stage: "S1_sanity"`）后方可解锁 `S2+`（`exp_exec.py plan-run` 对未过 `S1_sanity` 的 `S2+` 自动硬拦截）。

### Stage 2（`S2_falsify`）：低成本最小证伪门控（先证伪、后重训）

按 [scientific-validation-ladder.md](references/scientific-validation-ladder.md) 在时间/算力受控的代理协议（冻结骨干+轻量头，或含代表性 `painpoint_slice` 与非痛点对照切片的短周期 `val`）执行 **四组受控对照**：
1. `baseline`：未改动基线；
2. `placebo`：**等参数/等 FLOPs 廉价安慰剂基线**（同参数量 MLP/线性/平滑头，排除“加参数涨点”假象）；
3. `candidate`：自研创新模块；
4. `scramble`：**关键机制置乱消融**（打乱/置零所宣称核心输入或动力学信号，**必须显著掉点**方证明增益来自所宣称机理）。

```bash
python3 scripts/exp_ledger.py record \
  --hub <exp_workspace>/exp_hub --entry <trial_entry.json> --check-git --json

python3 scripts/exp_stats.py compare \
  --hub <exp_workspace>/exp_hub --base-ids T-0001 --cand-ids T-0003 \
  --metric <primary_metric> --test bootstrap --seed 42 --resamples 10000 --json
```

- **退出门控**：`val` 痛点切片配对 Bootstrap 95% CI 下界 `> 0` + 胜过等参数 `placebo` + `scramble` 显著掉点 + 非痛点对照切片无退化（默认回撤 `<= 0.5%` 相对值）+ 0 NaN/OOM。未过者立即触发快速回滚（打标签 `exp/discard/<trial_id>`）并进入诊断/重构/换候选，绝不浪费长训算力。

### Stage 3（`S3_compat`）：骨干受控集成与 6 维兼容性诊断

将通过 Stage 2 的模块接入骨干完整训练/推理管线（同算力/同观测/对称调参预算，仅限 `val`），执行 **6 维骨干-模块兼容性诊断**：
1. **特征接口对齐**：注入点特征 L2 范数比、余弦/CKA 漂移与方差/秩塌缩检测；
2. **梯度尺度与冲突**：早/中/晚阶段 `‖∇_module‖ / ‖∇_backbone‖` 比值、死神经元检测及主辅损失梯度余弦冲突；
3. **推理旁路 / 死门控检验（`trial_role: "bypass"`）**：在已训权重上推理期置零/旁路新模块，要求 `Δ_bypass > 0`（证明骨干真正依赖该模块而非学会忽略）；
4. **优化稳定性**：Loss 尖峰比、梯度裁剪触发率、0 NaN/Inf、收敛速度对照；
5. **痛点归因与净救回率**：`Net_Rescue = Fixed_on_Painpoint - Regressed_on_Previously_Correct > 0`，确认收益确实来源于目标痛点而非破坏原有正确样本；
6. **系统与硬件帕累托兼容**：同卡实测峰值显存 `<= GPU_cap - 3.0 GiB`、P50/P95 推理延迟与 FLOPs 增幅在契约预算内。

```bash
python3 scripts/exp_gate.py check-compat \
  --hub <exp_workspace>/exp_hub --candidate <candidate_id> \
  --out <exp_workspace>/exp_hub/compatibility_report_v1.0001.json --json
```

- **退出门控**：全量 `val` 胜过复现基线与安慰剂、6 项兼容检测全部通过，并经 **多轮审稿人委员会** 阶段审阅放行（未通过则按裁决路由至 `TUNE_HYPERPARAMS` / `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE`）。

### Stage 4（`S4_full_multiseed`）：全量多随机种子统计检验与受控 `test` 解锁

- **锁仓铁律**：在触碰官方 `test` 集前，**必须冻结架构、模块与全部超参**，且 `git.dirty == false`（`exp_ledger.py record` 与 `verify` 在 `S4`/`S5` 对脏工作区自动硬报错）。若契约配置 `require_human_approval_before_test_unlock: true`，`/goal` 将自动停在 `PAUSED_FOR_TEST_UNLOCK` 待用户确认后继续（默认 `false` 自动受控执行）。
- **多随机种子与防 p-hacking**：基线与 `Ours` 在同硬件同协议下均至少跑 **≥ 3 个独立随机种子**（RL / 具身 / 高方差任务建议 **≥ 5 个**）；全局 `test_eval_count <= 2`；多指标或跨候选比较须经 Holm-Bonferroni 校正：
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
- **退出门控**：主指标 `(Ours - Baseline)` 配对 Bootstrap 95% CI 严格不含 0、多数种子一致正向提升、宏平均与留一场景/子集稳健、`eval_manifest_sha256` 全程一致。

### Stage 5（`S5_ablation_stress` + 终审与写作交接）：顶会级消融/压力/SOTA 矩阵、终审委员会 `PASS` 与 `writing_handoff/` 导出

1. **补齐顶会实验矩阵并预检六条表格红队铁律**（详参 [writing-handoff-contract.md](references/writing-handoff-contract.md)）：
   - 完整渐进叠加（`Baseline → +A → +A+B → Full`）或留一法（`w/o`）消融（零 `--` 空格，跨协议拆左右双面板 `(a)/(b)`；表征+RL 须做 2×2 交叉消融）；
   - 等参数 `-Ctrl` 与置乱消融、≥ 6 个同协议 SOTA 基线（按年份升序，顶会与预印本隔离）、纯净压力/OOD 表（禁混入中间消融子模块）、同卡实测效率/帕累托数据；
   ```bash
   python3 scripts/exp_gate.py check-ablation \
     --hub <exp_workspace>/exp_hub --candidate <candidate_id> \
     --table-blueprints <table_blueprints.json> --json

   python3 scripts/exp_gate.py check-table-rules \
     --tables <table_blueprints.json> --json
   ```
2. **多轮审稿人委员会终审与硬闸门验真**（详参 [reviewer-committee-protocol.md](references/reviewer-committee-protocol.md)，Schema 见 [review-verdict.schema.json](templates/review-verdict.schema.json)）：
   - 4 位盲态审稿人（`R1`–`R4`，推荐跨模型只读 `ask-sol --review --effort high`）独立产出 Claim–Evidence–Risk 账本，`AC_meta_synthesizer` 合成 `review_verdict_v1.xxxx.json`，随后由确定性脚本硬核验全部引用 `trial_id`/日志哈希与 7 项一票否决：
   ```bash
   python3 scripts/exp_ledger.py verify --hub <exp_workspace>/exp_hub --json

   python3 scripts/exp_gate.py evaluate-review \
     --hub <exp_workspace>/exp_hub \
     --verdict <exp_workspace>/exp_hub/review_verdict_v1.0001.json --json
   ```
   - **仅当 `0` Hard Vetoes + `aggregate_score >= 80`（CCF-A 推荐 `>= 85`）+ 5 维均 `>= 7.0/10` + `0` 未解决 `MAJOR` 阻断项**时放行 `PASS`；否则按确定性裁决回环迭代或 `PIVOT_CANDIDATE` / `ABORT_ESCALATE`。
3. **冻结 `Ours`、导出 `writing_handoff/` 与无损 `tmp/` 归档**（Schema 见 [writing-handoff.schema.json](templates/writing-handoff.schema.json)）：
   - 为定稿提交打标签 `exp/ours-final`；导出全套写作与绘图标定资产（并按需生成零 CM 字体矢量图）：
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
   - 每次 `v1.xxxx` 升级或归档均通过 `exp_handoff.py archive` 将旧版产物无损移入 `<exp_workspace>/tmp/suhan-paper-experiment/` 并生成 `SHA256SUMS.txt`；严禁永久删除，亦不移入系统废纸篓。

---

## 二、与其他独立 Skill 的解耦联动

本 Skill 严格保持独立，仅通过标准文件契约与 CLI 参数与其他组件交互（绝不侵入或合并外部 Skill 内部规则）：

- **上游承接 `suhan-paper-research`（`v1.4`）**：见 [suhan-paper-research/SKILL.md](../suhan-paper-research/SKILL.md)。直接消费其 `papers_v1.xxxx.json`、`references_v1.xxxx.bib`、`focus_direction_brief_v1.xxxx.md`、双一票否决 OSS 模块代码蓝图、硬件可行性账本与最小证伪规范，映射生成 `experiment_charter.json`。
- **代码实现与独立盲审联动 `suhan-ai-team`（`ask-sol v2.5.0`）**：契约见 [INTERFACES.md](../../plugins/suhan-ai-team/INTERFACES.md)，模板见 [fleet-experiment-template.json](templates/fleet-experiment-template.json) 与 [compute-and-execution-guide.md](references/compute-and-execution-guide.md)。Gemini 任唯一总指挥（负责实验设计、统计裁决、`/goal` 推进与终审仲裁），通过 `ask-sol --worktree` / `--fleet`（`--caller suhan-paper-experiment`）并行派发 **GPT-6.3-Astra (`high`/`xhigh`)** 实现隔离分支的 PyTorch 模块，并通过只读 `ask-sol --review --effort high` 充当跨模型独立红队审稿人，破除同模型自偏误。
- **下游交付 `suhan-paper-writing`（`v3.4`）**：见 [suhan-paper-writing/SKILL.md](../suhan-paper-writing/SKILL.md) 与 [writing-handoff-contract.md](references/writing-handoff-contract.md)。`exp_hub/writing_handoff/` 下的 `module_registry.json`、`table_blueprints.json`、`figure_blueprints.json`、`tables/*.tex`、`csv/*.csv`、`experiment_handoff.json` 与 `EXPERIMENT-AUDIT.md` 可无缝输入 `writing` Stage 0 / Stage 3 / Stage 4（`repo_analyzer.py` 自动忽略 `tmp/` 与 `.ask-sol/` 并识别 `writing_handoff/csv/*.csv`）。
- **下游交付 `suhan-cvpr-fig`（`v1.2`）与 `suhan-ppt-skill`（`v1.2`）**：见 [suhan-cvpr-fig/SKILL.md](../suhan-cvpr-fig/SKILL.md) 与 [suhan-ppt-skill/SKILL.md](../suhan-ppt-skill/SKILL.md)。`cvpr_fig_fact_sheet.md` 原生满足 Phase 0 五项事实表与 `figure_symbol_registry`（零顶栏大标题、零公式墙、Times New Roman 字体安全），同时实验结果与消融图可直接转化为组会/答辩 PPTX。

---

## 三、按需加载专项手册与维护铁律

| 场景 / 阶段 | 必读手册或模板 |
| :--- | :--- |
| 了解 2024–2026 自动实验框架选型取舍 | [references/benchmark-frameworks-analysis.md](references/benchmark-frameworks-analysis.md) |
| 执行 Stage 0–5 科学验证、6 维兼容诊断与防 p-hacking | [references/scientific-validation-ladder.md](references/scientific-validation-ladder.md) |
| 运行多轮盲态审稿人委员会、7 项否决门控与裁决状态机 | [references/reviewer-committee-protocol.md](references/reviewer-committee-protocol.md) |
| 配置本地/SSH/Slurm 算力、OOM/NaN 监控与 `ask-sol` 派单 | [references/compute-and-execution-guide.md](references/compute-and-execution-guide.md) |
| 在 Antigravity `/goal` 模式下通宵安全自治迭代 | [references/goal-mode-autonomy.md](references/goal-mode-autonomy.md) |
| 对齐 `suhan-paper-writing v3.4` 六条表格铁律与 `suhan-cvpr-fig` 交接 | [references/writing-handoff-contract.md](references/writing-handoff-contract.md) |
| JSON Schema 与 `--fleet` 配置模板 | [experiment-charter.schema.json](templates/experiment-charter.schema.json) · [experiment-ledger-entry.schema.json](templates/experiment-ledger-entry.schema.json) · [review-verdict.schema.json](templates/review-verdict.schema.json) · [writing-handoff.schema.json](templates/writing-handoff.schema.json) · [fleet-experiment-template.json](templates/fleet-experiment-template.json) |

### 维护与归档铁律
- **无损归档原则**：用户实验项目内所有被替代的旧版报告、兼容性诊断、审稿裁决与交接快照，一律通过 `exp_handoff.py archive` 无损移入 `<exp_workspace>/tmp/suhan-paper-experiment/`（防重名子目录 + `SHA256SUMS.txt`），**严禁永久删除或移入系统废纸篓**；大模型权重清理遵循 `exp_exec.py clean-ckpts --dry-run` 先审后删原则（仅用户确认或显式 `--apply` 时清理丢弃分支的临时 `.pt`/`.ckpt`）。
- **本 Skill 升级规范**：普通科研实验任务**严禁**顺手修改本 Skill 目录；仅当用户明确要求升级本 Skill 或发现根因缺陷时方可修改，修改前须带 `SHA256SUMS.txt` 将旧版完整备份至 `suhan-ai-toolkit/tmp/suhan-paper-experiment-vX.Y-backup/`，修改后必须跑通全量纯标准库单元测试：
  ```bash
  python3 -B -m unittest discover -s skills/suhan-paper-experiment/scripts/tests -v
  ```
