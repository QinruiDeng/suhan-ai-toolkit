# 双阶段盲态审稿人评判委员会协议（Dual-Phase Reviewer Committee Protocol，`v1.2`）

> 本协议定义 `suhan-paper-experiment v1.2` 的双阶段对抗式科学质检引擎：**阶段 A（开工前事前评判，`review_phase: "pre_experiment"`）**在烧算力之前审查“基座+创新模块组合为何有效、为何能解决每个痛点、**与最接近前作是否存在套壳/换基座/松散挂头风险**、有哪些适配隐患与顶会攻击点”；**阶段 B（跑完后事后数据评判，`review_phase: "post_experiment"`）**在完整全量实验结束后，仅基于原始日志与统计数据执行 **8 项一票否决硬闸门**（含 `VETO_INCREMENTAL_OR_DERIVATIVE` 原创性与反套壳红线）与 `top_venue_readiness` 顶会录用线判定，并输出人话版评判报告。Schema 见 [review-verdict.schema.json](../templates/review-verdict.schema.json)，确定性门控由 [exp_gate.py](../scripts/exp_gate.py) 执行。

---

## 0. 双阶段审稿全景对比（事前评判 + 事后数据评判）

| 维度 | 阶段 A：开工前事前评判（`review_phase: "pre_experiment"`） | 阶段 B：跑完后事后数据评判（`review_phase: "post_experiment"`，默认） |
| :--- | :--- | :--- |
| **触发时机** | **开工前**（撰写 `experiment_plan_v1.xxxx.md` 与 `experiment_charter.json` 阶段，启动全量训练之前） | **完整全量实验跑完后**（中期 `S3_compat` 节点与终审 `S5_ablation_stress` 节点） |
| **审查依据** | 基座选型与基准（`backbones[]`）、实证痛点（`painpoint_targets[]`）、逐痛点首选+备选方法、组合方案（`combination_plan`）与完整全量实验清单 | **盲态真实实验证据包**（`experiment_ledger.jsonl`、原始日志、代码 `git diff`、`compatibility_report`、`exp_stats.py` 统计结果、`table_blueprints`） |
| **核心回答的问题** | ① 为什么所选基座+模块组合在机理上有效？② 每个模块为何能解决对应痛点？③ 有哪些基座适配隐患与预案？④ 顶会审稿人最可能怎么怼、哪组全量实验回应？ | ① 全量数据上每个痛点到底解没解决？② 基座与模块 6 维适配过没过关？③ 统计与公平性是否经得起挑刺？④ **这批实测数据到底能不能发目标顶会（`top_venue_readiness`）？** |
| **合法裁决枚举** | `APPROVE_LAUNCH`（批准开工） / `REVISE_COMBINATION`（调整组合再开工） / `SWITCH_TO_BACKUP`（建议直接切备选方案） | `PASS` / `TUNE_HYPERPARAMS` / `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` / `ABORT_ESCALATE` |
| **面向用户交付物** | 直接写进 `experiment_plan_v1.xxxx.md` 第六节（按 [experiment-plan-template.md](../templates/experiment-plan-template.md)）；同步写入 `charter.pre_experiment_review` 或独立 `review_verdict` | 按 [experiment-review-report-template.md](../templates/experiment-review-report-template.md) 输出独立人话版 `experiment_review_report_v1.xxxx.md` + 机读 `review_verdict_v1.xxxx.json` |
| **确定性校验方式** | `exp_gate.py check-plan --strict-originality` + `exp_gate.py evaluate-review`（校验机理说明、痛点对应、兼容风险、**原创性边界/耦合深度/同基座对照**与人话摘要，**不要求**事后 `trial_ids` 或 `min_seeds_full`） | `exp_ledger.py verify` + `exp_gate.py evaluate-review`（强制校验全部 **8 项硬否决**、账本日志哈希、加权得分、原创性防套壳核验与 `top_venue_readiness.ready_for_top_venue`） |

---

## 1. 阶段 A：开工前审稿人事前评判（`review_phase: "pre_experiment"`）

开工前严禁把审稿流于形式（如泛泛写“方法有创新、值得尝试”）。事前评判必须把以下 5 项实质内容用通俗中文写进规划稿，并在机读 `pre_experiment_review` / `review_verdict` 中完整落盘：

1. **`why_effective_summary`（组合有效性机理总论）**：直白剖析原基座在表征、对齐、优化或决策环节的真实瓶颈，阐明新模块为什么能在**完整全量训练**中补齐该瓶颈而非靠额外参数刷分；
2. **`why_effective_and_solves_painpoints[]`（逐痛点机理与验真映射）**：每条绑定 `{painpoint_id, module_name, mechanism_why_effective, empirical_check}`，说明该模块为什么针对这个痛点有效，以及实验清单里的哪一组全量消融或对照直接证明它；
3. **`compatibility_risks[]`（事前预判的基座适配与冲突风险）**：提前列出可能出现的特征量级失配、梯度冲突、残差被绕过、显存超线或双模块互相干扰风险，并绑定对应工程预案或备选替换方案；
4. **`originality_audit`（v1.2 新增：原创性边界、耦合深度与反“套壳/换基座”审计）**：
   - 明确指定 `closest_prior_work`（最接近的强基线前作），在 `differentiation_matrix` 中至少拆解 **3 个核心维度**（表征/世界状态、训练目标/信用分配、闭环决策/推理）对比“前作 vs 我们 vs 为何非增量”；
   - 强制标定 `mechanism_coupling_depth`（`loose_auxiliary_head` / `inference_only_hook` / `optimization_coupled` / `paradigm_shift`）：冲击 CCF-A 顶会时，**若仍停留在 `loose_auxiliary_head`（仅挂松散辅助头而未深入策略优化/表示学习/闭环反馈）或未安排同基座对照（`backbone_swap_confound_controlled == false`）或判为 `INCREMENTAL_HIGH_RISK`，`exp_gate.py evaluate-review` 将确定性阻断 `APPROVE_LAUNCH` 并强制先升级架构再烧算力**；
5. **`top_venue_attack_rebuttals[]`（顶会审稿人高频攻击与反制清单）**：至少预判 2–3 个顶会审稿人最尖锐的质疑（如“只是前作换基座套壳”“只是堆参数”“换基座就不灵”“缺少强基线”），并明确对应哪一组完整全量实验直接回应；
6. **`plain_language_summary` 与事前裁决 `decision`**：
   - **`APPROVE_LAUNCH`**：机理闭环清晰、风险预案与备选方法齐备、全量实验设计能够正面回应顶会质疑 → 放行启动 `S0`–`S2_full_ablation`；
   - **`REVISE_COMBINATION`**：局部模块接入方式、消融对照或风险预案存在明显缺口 → 先修改组合与实验清单再开工；
   - **`SWITCH_TO_BACKUP`**：事前即发现首选方法与选定基座存在严重结构/算力冲突或机理说服力不足 → 建议直接把更稳妥的备选方法提为主攻组合。

---

## 2. 阶段 B：跑完后盲态评判反偏误三大架构铁律（`review_phase: "post_experiment"`）

1. **盲态证据包隔离（Zero Narrative Contamination）**：
   - 审稿人**严禁**阅读实验执行者的自我辩护草稿或引导性总结；审稿输入只能是结构化盲态证据包：
     1. `exp_hub/experiment_charter.json`（含 `experiment_mode`、基座清单、痛点目标、备选方案与协议锁）；
     2. `exp_ledger.py verify --json` 完整校验输出（含 `eval_manifest_sha256` 一致性及 `full_training` 校验结果）；
     3. 当前候选的 `git diff exp/stage0-baseline..HEAD` 源码补丁；
     4. 相关试次的 `exp_hub/experiment_ledger.jsonl` 切片与原始日志 `exp_hub/logs/<trial_id>.log`；
     5. `exp_hub/compatibility_report_v1.xxxx.json` 与 `exp_stats.py` 原始统计 JSON（含 `forensics`、`compare`、`holm`）；
     6. （终审时）`table_blueprints.json` 及 `exp_gate.py check-ablation` / `check-table-rules` 预检报告。
2. **跨模型与独立上下文盲审（抗自偏好偏误）**：
   - 推荐通过 `suhan-ai-team` 的只读独立审稿入口派发**异构模型（GPT-6.3-Astra `high`）**对 Gemini 编排的实验执行冷酷审计，或启用全新只读子 Agent 隔离上下文：
     ```bash
     bash ~/.local/bin/ask-sol --review --effort high --ephemeral \
       --caller suhan-paper-experiment --json <exp_workspace> \
       "你是盲态只读顶会审稿人，仅基于 exp_hub/ 原始账本、git diff 与日志审计候选 <candidate_id>..."
     ```
3. **独立并行初审 → 仲裁主席综合 → 人话版报告同步输出**：
   - 4 位专职审稿人必须**先独立并行**输出各自的 Claim–Evidence–Risk 账本，互不见面、不做无约束自由辩论；
   - 再由仲裁主席 `AC_meta_synthesizer` 核对原始日志与哈希链、优先裁定 **7 项一票否决硬闸门**与 **`top_venue_readiness`**，产出机读 `review_verdict_v1.xxxx.json` 交由 `exp_gate.py evaluate-review` 离线验真，并同步生成通俗中文的 `experiment_review_report_v1.xxxx.md` 呈交用户。

---

## 3. 委员会角色分工（4 专职审稿人 + 1 仲裁主席）

| 角色枚举 | 审稿定位 | 核心审查清单（事后每条发现强制附 `trial_ids[]` / `log_refs[]` / `code_refs[]`） |
| :--- | :--- | :--- |
| **`R1_integrity_fairness`** | 方法论诚信与公平审计官（硬核反作弊） | ① 核查 `eval_manifest_sha256` 是否被修改；② 逐行读 `git diff` 查死代码、硬编码指标、测试期真值泄漏、静默丢弃失败样本；③ 核查基座是否被人为削弱、超参/算力/预算是否对称；④ 核查 `full_train_first` 模式下核心阶段是否全部真实满足 `full_training: true` 且 `S4`/`S5` 满足 `git.dirty == false` |
| **`R2_stats_ablation`** | 统计与消融严谨性审稿人 | ① 核查 `S4` 随机种子数（`>= min_seeds_full`）与配对 Bootstrap 95% CI / IQM / Wilcoxon / Holm-Bonferroni；② 核查 `N_tune` 与 `test_eval_count` 是否触犯 p-hacking 红线；③ 核查全量消融是否逐模块证明净收益（若已跑 `placebo`/`scramble` 须核验胜出与掉点；在 `full_train_first` 模式下不因缺少冻结代理 `S2_falsify` 误判）；④ 核查 `Net_Rescue` 与非目标切片静默退化 |
| **`R3_compat_systems`** | 基座兼容性与系统工程审稿人 | ① 逐项核查 6 维兼容性报告（特征范数/秩/CKA、梯度比 `‖∇_mod‖/‖∇_bb‖` 与主辅冲突、推理旁路 `delta_bypass > 0`、0 NaN/发散稳定度、痛点归因净救回）；② 核查同卡同批量实测峰值显存（`<= GPU_cap - 3 GiB`）、P50/P95 延迟与 Params/FLOPs 帕累托性价比 |
| **`R4_venue_writing`** | 顶会定位、原创性与写作就绪官（CVPR/ICLR/NeurIPS AC 视角） | ① **严审原创性与反套壳边界**：对照 `closest_prior_work` 核查算法耦合深度（拒绝“前作训练框架换新基座 + 松散辅助头”），核验同基座纯基线全量对照是否完备；② 评估完整全量实证增益与机理证明是否真正解决上游痛点并达到 **`top_venue_readiness`** 目标顶会录用线；③ 核查主对比表 `>= 6` 同协议 SOTA 基线与六条表格红队铁律；④ 核查多基座/压力/消融/可视化证据是否足以直接进入 `suhan-paper-writing` 成稿 |
| **`AC_meta_synthesizer`** | 仲裁主席（Meta-Reviewer） | ① 汇总 4 位审稿人分数并剔除无原始日志支撑的空泛意见；② 优先执行 **8 项一票否决硬闸门**与 `top_venue_readiness` 审核；③ 按确定性状态机发出唯一 `decision`、通俗中文 `plain_language_summary` 与下一轮修复/重构/切换备选指令 |

---

## 4. 五维加权评分量表（100 分制）、顶会就绪度与 8 项一票否决硬闸门

### 4.1 五维加权量表（每维 1–10 分，严苛预反驳校准）

| 评分维度键名 | 权重 | 校准锚点（`< 7.0` 禁止 `PASS`） |
| :--- | :---: | :--- |
| `painpoint_effectiveness` | **25%** | **9–10**：全量消融精准击穿目标痛点，`Net_Rescue` 显著，大幅胜过等参数对照且置乱掉点；**7–8**：痛点全量实证有效、对照过关；**≤6**：增益主要来自容量/调参或与目标痛点脱节 |
| `backbone_compatibility_efficiency` | **20%** | **9–10**：6 维兼容全优，`delta_bypass` 占主收益且帕累托显存/延迟开销极低；**7–8**：6 维兼容合格、开销合理；**≤6**：存在隐性梯度冲突、死门控迹象或显著显存/延迟恶化 |
| `statistical_rigor_reproducibility` | **20%** | **9–10**：≥3–5 种子全量训练 95% 配对 CI 远大于 0、全种子正向、宏平均与留一稳健、多重检验校正完备；**7–8**：满足全部统计门槛；**≤6**：单种子/CI 跨 0/靠单子集刷分 |
| `fairness_integrity` | **20%** | **9–10**：哈希链、评测锁、干净 Git、全量原始日志与对称预算无懈可击；**7–8**：协议公平可审计；**≤6**：存在未解释的预算差异或日志缺项 |
| `venue_competitiveness_writing_readiness` | **15%** | **9–10**：对 ≥6 SOTA 竞争力清晰，六条表格铁律与图表数据完备，达到目标顶会录用线；**7–8**：达到目标会场底线、补齐细节即可；**≤6**：缺关键基线/消融或增量过弱 |

- **放行 `PASS` 硬条件（五项同时满足）**：
  1. `hard_vetoes_triggered` 为空（**0 项一票否决**）；
  2. 加权总分 `aggregate_score >= 80.0`（冲刺 CCF-A 顶会推荐要求 `>= 85.0`）；
  3. 5 个维度单维均 **`>= 7.0 / 10`**；
  4. **0 个**未解决的 `MAJOR` / `BLOCKER` 级问题；
  5. 若提供了 **`top_venue_readiness`**，必须满足 **`top_venue_readiness.ready_for_top_venue == true`**（若审稿人判断尚未达到目标顶会录用线，`exp_gate.py evaluate-review` 自动阻断 `PASS`！）。

### 4.2 八项一票否决硬闸门（Hard Veto Gates，触犯任意一项即覆盖分数禁止 `PASS`）

| 否决码 | 触发条件 | 确定性脚本验真（`exp_gate.py evaluate-review`） |
| :--- | :--- | :--- |
| **`VETO_INTEGRITY`** | `eval_manifest_sha256` 变更、账本哈希链断链、引用不存在的 `trial_id` 或缺失 `log_path`/`log_sha256` 不匹配、数据/标签泄漏、`full_train_first` 下核心阶段出现 `full_training: false`、`S4`/`S5` 出现 `git.dirty == true`、编造或 `NaN/Inf` 数值 | 自动重验 `experiment_ledger.jsonl` 哈希链、文件摘要、`full_training` 标志、Git 标志与全部引用 ID |
| **`VETO_PLACEBO_FAIL`** | 候选模块未能胜过等参数廉价 `placebo`，或关键机制 `scramble` 消融未出现掉点 | 核对已登记的 `placebo` 与 `scramble` 账本记录及差值方向 |
| **`VETO_INCOMPATIBLE`** | 存在未解决的 NaN/发散、梯度塌缩或剧烈冲突、推理旁路死门控（`delta_bypass <= 0`）、单卡显存超出 `safe_vram_ceiling_gb` 或延迟突破契约上限 | 交叉核对 `compatibility_report` 6 项布尔值与硬件字段 |
| **`VETO_STAT_INSIGNIFICANT`** | `S4` 种子数 `< min_seeds_full`、配对 Bootstrap 95% CI 包含 0、单种子偶然拉高均值或非目标/宏平均切片显著退化 | 核对 `seeds_completed >= min_seeds_full` 与统计检验 CI 下界 |
| **`VETO_UNFAIR_BUDGET`** | 基座欠调/协议变弱、引入未控制的额外测试期观测/步数/API 调用、或异构硬件延迟硬加 | 审计 `experiment_charter` 协议锁与基座/候选 `hardware` 对比字段 |
| **`VETO_PHACKING_LIMIT`** | 验证集超参扫描突破 `max_tune_trials_per_candidate`，或全局 `test_eval_count > max_test_evals` | 核对 `goal_state.json` 的 `counters.tune_trials` 与 `counters.test_evals` |
| **`VETO_INCOMPLETE_EVIDENCE`** | 缺失完整全量主消融/压力表/效率实测数据，或触发 `suhan-paper-writing v3.4` 六条表格红队铁律任一硬错误 | 联动 `check-ablation` 与 `check-table-rules` 返回码 |
| **`VETO_INCREMENTAL_OR_DERIVATIVE`** | **原创性与反套壳硬红线（v1.2）**：① 方法沦为最接近前作的松散挂头/表面换皮（`novelty_verdict == "INCREMENTAL_HIGH_RISK"` 或 CCF-A 目标仍为 `loose_auxiliary_head`）；② 更换更新一代基座却未提供同基座纯基线全量对照（`backbone_swap_confound_controlled == false` 或 `same_backbone_baseline_verified == false`）；③ 差异化对比不足 3 个实质维度 | 确定性核验 `originality_audit` 字段与 `same_backbone_baseline_verified`，触发后禁止 `PASS` 与单纯调参，直接路由 `REDESIGN_MODULE`（或 `PIVOT_CANDIDATE`） |

---

## 5. 六种事后确定性状态机裁决与防死循环规则

| 裁决枚举 | 面向用户的通俗含义 | 状态机下一步动作 |
| :--- | :--- | :--- |
| **`PASS`** | **通过放行，进入论文写作**（达到顶会录用线） | 打标签 `exp/ours-final` → 执行 `exp_handoff.py export` & `audit` → 写入 `goal_state.status = "HANDOFF_READY"` |
| **`TUNE_HYPERPARAMS`** | **方向与适配已成立，微调超参复验** | 仅在 `val` 上执行有界超参扫描（`tune_trials <= 6`，保持基座公平对照），跑完整全量复验 |
| **`DIAGNOSE_COMPATIBILITY`** | **存在基座适配隐患，定向修复后复验** | 按 [scientific-validation-ladder.md §2.4](scientific-validation-ladder.md) 执行 Pre-Norm / Zero-Init 残差门 / 分层 LR 等修复（单候选 `<= 2` 轮） |
| **`REDESIGN_MODULE`** | **模块结构与基座存在冲突，调整结构重训** | 打标签 `exp/discard/<trial>` 留证 → 从 `exp/stage0-baseline` 重建模块接口/拓扑 → 经 `<5 min` `S1_sanity` 后重跑 `S2_full_ablation`（单候选 `<= 2` 次） |
| **`PIVOT_CANDIDATE`** | **首选方法已证伪，切换备选方法重跑完整全量训练** | 将负结果归档（供论文讨论/附录加分）→ 调用 `exp_ledger.py queue-next --mark-current pivoted` 切至规划中预留的下一备选方案 → 回 `exp/stage0-baseline` → 经 `S1_sanity` 重启 `S2_full_ablation` |
| **`ABORT_ESCALATE`** | **达到预算上限或备选耗尽，安全停机交还人类** | 立即安全终止在途训练，刷新通俗中文 `goal_checkpoint.md` 与负结果复盘报告，写入 `goal_state.status = "ESCALATED_TO_USER"`（或 `BUDGET_EXHAUSTED_SAFE_STOP`） |

### 防震荡与防 p-Hacking 硬上限（全自动强制执行）
- **审稿轮次上限**：单候选最多 **`max_review_rounds_per_candidate = 3`** 轮；全战役最多 **`max_global_review_rounds = 6`** 轮（超限自动强制 `PIVOT_CANDIDATE` 或 `ABORT_ESCALATE`）。
- **重复签名硬拦截**：每个试次基于 `(candidate_id, stage, trial_role, active_modules, hyperparams_hash, split, seed)` 生成 64 位 `config_signature` 存入 `goal_state.tried_signatures[]`；`exp_ledger.py record` 默认拒绝重复签名，杜绝换名重跑同一失败配置。
- **连续停滞自动升级**：若同一候选连续 2 轮审稿在 `val` 主指标上的净增幅均小于 `metrics_spec.primary.min_meaningful_delta`，强制升级状态。

---

## 6. 双阶段审稿人只读验真工作流（标准命令）

```bash
# --- 阶段 A：开工前规划稿与事前评判验真 ---
python3 scripts/exp_gate.py check-plan \
  --plan <project_dir>/experiment_plan_v1.0001.md \
  --charter <exp_workspace>/exp_hub/experiment_charter.json \
  --mode full_train_first --json

python3 scripts/exp_gate.py evaluate-review \
  --hub <exp_workspace>/exp_hub \
  --verdict <exp_workspace>/exp_hub/pre_experiment_verdict_v1.0001.json --json

# --- 阶段 B：跑完完整全量实验后的盲态事后数据评判 ---
# 1. 先验账本哈希链、原始日志摘要、full_training 标志与评测锁
python3 scripts/exp_ledger.py verify --hub <exp_workspace>/exp_hub --json

# 2. 派发跨模型只读审稿（严禁修改任何文件）
bash ~/.local/bin/ask-sol --review --effort high --ephemeral \
  --caller suhan-paper-experiment --json <exp_workspace> \
  "请按 reviewer-committee-protocol.md 盲态审查 exp_hub/ 中的候选 <candidate_id>（严禁修改任何文件），逐条绑定 trial_id/log_path/code_path 输出 R1–R4 与 AC 评审及 top_venue_readiness 评估。"

# 3. AC 合成 review_verdict_v1.xxxx.json 后，由确定性脚本强制核验硬否决与顶会录用线
python3 scripts/exp_gate.py evaluate-review \
  --hub <exp_workspace>/exp_hub \
  --verdict <exp_workspace>/exp_hub/review_verdict_v1.0001.json --json
```
