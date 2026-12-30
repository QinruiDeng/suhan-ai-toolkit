# 多轮盲态审稿人评判委员会协议（Reviewer Committee Protocol）

> 本协议定义 `suhan-paper-experiment v1.0` 的对抗式科学质检引擎，吸收 DeepReviewer 2.0（主张-证据-风险可追溯账本）、MARG（正交专职分工）、NeurIPS/ICLR 严苛校准打分线与跨模型盲审架构，确保只有真正有效、与骨干兼容且经得起顶会挑刺的 `Ours` 模型才能进入论文写作。Schema 见 [review-verdict.schema.json](../templates/review-verdict.schema.json)，确定性门控由 [exp_gate.py](../scripts/exp_gate.py) 执行。

---

## 1. 反偏误三大架构铁律

1. **盲态证据包隔离（Zero Narrative Contamination）**：
   - 审稿人**严禁**阅读实验执行者的自我辩护草稿或引导性总结；审稿输入只能是结构化盲态证据包：
     1. `exp_hub/experiment_charter.json`（原始痛点目标、指标规范与协议锁）；
     2. `exp_ledger.py verify --json` 完整校验输出（含 `eval_manifest_sha256` 一致性证明）；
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
3. **独立并行初审 → 仲裁主席综合（杜绝自由辩论从众崩塌）**：
   - 4 位专职审稿人必须**先独立并行**输出各自的 Claim–Evidence–Risk 账本，互不见面、不做无约束自由辩论；
   - 再由仲裁主席 `AC_meta_synthesizer` 核对分歧点对应的原始日志与哈希链、优先裁定 **7 项一票否决硬闸门**，最终产出单一确定性 `review_verdict_v1.xxxx.json` 并交由 `exp_gate.py evaluate-review` 离线验真。

---

## 2. 委员会角色分工（4 专职审稿人 + 1 仲裁主席）

| 角色枚举 | 审稿定位 | 核心审查清单（每条发现强制附 `trial_ids[]` / `log_refs[]` / `code_refs[]`） |
| :--- | :--- | :--- |
| **`R1_integrity_fairness`** | 方法论诚信与公平审计官（硬核反作弊） | ① 核查 `eval_manifest_sha256` 是否被修改；② 逐行读 `git diff` 查死代码、硬编码指标、测试期真值泄漏、静默丢弃失败样本、超时绕过；③ 核查基线是否被人为削弱、超参/算力/观测/调用预算是否对称；④ 核查是否存在未经记录的试次或 `S4`/`S5` 脏工作区提交 |
| **`R2_stats_ablation`** | 统计与消融严谨性审稿人 | ① 核查 `S4` 随机种子数（`>= min_seeds_full`）与配对 Bootstrap 95% CI / IQM / Wilcoxon / Holm-Bonferroni；② 核查 `N_tune` 与 `test_eval_count` 是否触犯 p-hacking 红线；③ 核查等参数 `placebo` 与关键信号 `scramble` 是否过关；④ 核查 `Net_Rescue` 与非目标切片静默退化；⑤ 核查主消融与 2×2 交叉消融完整性 |
| **`R3_compat_systems`** | 骨干兼容性与系统工程审稿人 | ① 逐项核查 6 维兼容性报告（特征范数/秩/CKA、梯度比 `‖∇_mod‖/‖∇_bb‖` 与主辅冲突、推理旁路 `delta_bypass > 0`、0 NaN/发散稳定度、痛点归因净救回）；② 核查同卡同批量实测峰值显存（`<= GPU_cap - 3 GiB`）、P50/P95 延迟与 Params/FLOPs 帕累托性价比 |
| **`R4_venue_writing`** | 顶会定位与写作就绪官（CVPR/ICLR/NeurIPS AC 视角） | ① 评估实证增益与机理证明是否真正解决上游 `suhan-paper-research` 痛点并达到 CCF-A/B 录用线（拒收“纯叠模块”或噪声级微涨）；② 核查主对比表 `>= 6` 同协议 SOTA 基线与六条表格红队铁律；③ 核查消融/压力/可视化证据是否足以支撑 `suhan-paper-writing` 成稿 |
| **`AC_meta_synthesizer`** | 仲裁主席（Meta-Reviewer） | ① 汇总 4 位审稿人分数并剔除无原始日志支撑的空泛意见；② 优先执行 7 项一票否决硬闸门；③ 按确定性状态机发出唯一 `decision` 与可证伪的下一轮修复清单；④ 审核防循环/停滞上限 |

---

## 3. 五维加权评分量表（100 分制）与 7 项一票否决硬闸门

### 3.1 五维加权量表（每维 1–10 分，采用严苛预反驳校准）

| 评分维度键名 | 权重 | 校准锚点（`< 7.0` 禁止 `PASS`） |
| :--- | :---: | :--- |
| `painpoint_effectiveness` | **25%** | **9–10**：精准击穿目标痛点，`Net_Rescue` 显著，大幅胜过等参数安慰剂且置乱显著掉点；**7–8**：痛点实证有效、安慰剂与置乱均过关；**≤6**：增益主要来自容量/调参或与目标痛点脱节 |
| `backbone_compatibility_efficiency` | **20%** | **9–10**：6 维兼容全优，`delta_bypass` 占主收益且帕累托显存/延迟开销极低；**7–8**：6 维兼容合格、开销合理；**≤6**：存在隐性梯度冲突、死门控迹象或显著显存/延迟恶化 |
| `statistical_rigor_reproducibility` | **20%** | **9–10**：≥3–5 种子 95% 配对 CI 远大于 0、全种子正向、宏平均与留一稳健、多重检验校正完备；**7–8**：满足全部统计门槛；**≤6**：单种子/CI 跨 0/靠单子集刷分 |
| `fairness_integrity` | **20%** | **9–10**：哈希链、评测锁、干净 Git、全量原始日志与对称预算无懈可击；**7–8**：协议公平可审计；**≤6**：存在未解释的预算差异或日志缺项 |
| `venue_competitiveness_writing_readiness` | **15%** | **9–10**：对 ≥6 SOTA 竞争力清晰，六条表格铁律与图表数据完备，可直接进 `writing`；**7–8**：达到目标会场底线、补齐细节即可；**≤6**：缺关键基线/消融或增量过弱 |

- **放行 `PASS` 硬条件（四项同时满足）**：
  1. `hard_vetoes_triggered` 为空（**0 项一票否决**）；
  2. 加权总分 `aggregate_score >= 80.0`（冲刺 CCF-A 顶会推荐要求 `>= 85.0`）；
  3. 5 个维度单维均 **`>= 7.0 / 10`**；
  4. **0 个**未解决的 `MAJOR` / `blocker` 级问题。

### 3.2 七项一票否决硬闸门（Hard Veto Gates，触犯任意一项即覆盖分数禁止 `PASS`）

| 否决码 | 触发条件 | 确定性脚本验真（`exp_gate.py evaluate-review`） |
| :--- | :--- | :--- |
| **`VETO_INTEGRITY`** | `eval_manifest_sha256` 变更、账本哈希链断链、引用不存在的 `trial_id` 或缺失 `log_path`/`log_sha256` 不匹配、数据/标签泄漏、`S4`/`S5` 出现 `git.dirty == true`、编造或 `NaN/Inf` 数值 | 自动重验 `experiment_ledger.jsonl` 哈希链、文件摘要、Git 标志与全部引用 ID |
| **`VETO_PLACEBO_FAIL`** | 候选模块未能胜过等参数廉价 `placebo`，或关键机制 `scramble` 消融未出现掉点 | 核对 `trial_role` 为 `placebo` 与 `scramble` 的账本记录及差值方向 |
| **`VETO_INCOMPATIBLE`** | 存在未解决的 NaN/发散、梯度塌缩或剧烈冲突、推理旁路死门控（`delta_bypass <= 0`）、单卡显存超出 `safe_vram_ceiling_gb` 或延迟突破契约上限 | 交叉核对 `compatibility_report` 6 项布尔值与硬件字段 |
| **`VETO_STAT_INSIGNIFICANT`** | `S4` 种子数 `< min_seeds_full`、配对 Bootstrap 95% CI 包含 0、单种子偶然拉高均值或非目标/宏平均切片显著退化 | 核对 `seeds_completed >= min_seeds_full` 与统计检验 CI 下界 |
| **`VETO_UNFAIR_BUDGET`** | 基线欠调/协议变弱、引入未控制的额外测试期观测/步数/API 调用、或异构硬件延迟硬加 | 审计 `experiment_charter` 协议锁与基线/候选 `hardware` 对比字段 |
| **`VETO_PHACKING_LIMIT`** | 验证集超参扫描突破 `max_tune_trials_per_candidate`，或全局 `test_eval_count > max_test_evals` | 核对 `goal_state.json` 的 `counters.tune_trials` 与 `counters.test_evals` |
| **`VETO_INCOMPLETE_EVIDENCE`** | 缺失主消融/压力表/效率实测数据，或触发 `suhan-paper-writing v3.4` 六条表格红队铁律任一硬错误 | 联动 `check-ablation` 与 `check-table-rules` 返回码 |

---

## 4. 六种确定性状态机裁决与防死循环规则

| 裁决枚举 | 触发画像 | 状态机下一步动作 |
| :--- | :--- | :--- |
| **`PASS`** | 0 硬否决 + 达标总分/单维分 + `S4`/`S5` 完备 | 打标签 `exp/ours-final` → 执行 `exp_handoff.py export` & `audit` → 写入 `goal_state.status = "HANDOFF_READY"` |
| **`TUNE_HYPERPARAMS`** | 机理与兼容性已成立（`delta_bypass > 0` 且胜过或逼近安慰剂），但优化器/LR/损失权重/调度欠佳 | 仅在 `val` 上执行有界超参扫描（计入 `tune_trials`，单候选硬上限 `<= 6`；保持基线公平对照） |
| **`DIAGNOSE_COMPATIBILITY`** | 接入骨干后出现特征范数漂移、梯度冲突、死门控、训练震荡或显存/延迟超标 | 按 [scientific-validation-ladder.md §2.4](scientific-validation-ladder.md) 执行定向兼容修复探针（Pre-Norm、Zero-Init 残差门、分层 LR、Warmup、梯度检查点等；单候选硬上限 `<= 2` 轮） |
| **`REDESIGN_MODULE`** | 兼容诊断确认结构失配或等效安慰剂，但上游顶会核心思路仍具潜力 | 保留失败证据并打标签 `exp/discard/<trial>` → 从 `exp/stage0-baseline` 重建模块接口/拓扑 → 回到 `S1_sanity` → `S2_falsify`（单候选硬上限 `<= 2` 次重构） |
| **`PIVOT_CANDIDATE`** | 候选方案被干净证伪（安慰剂/置乱双败、负净救回、不可调和硬件冲突）或耗尽 `tune`/`compat`/`redesign` 配额 | 将负结果归档（绝不删除，供论文讨论/附录使用）→ 调用 `exp_ledger.py queue-next --mark-current pivoted` 切至下一排序候选 → 代码重置至 `exp/stage0-baseline` → 从 `S1_sanity` 重启 |
| **`ABORT_ESCALATE`** | 触碰全局预算/轮次/崩溃/安全边界或候选队列耗尽 | 立即安全终止在途训练，刷新 `goal_checkpoint.md` 与负结果复盘报告，写入 `goal_state.status = "ESCALATED_TO_USER"`（或 `BUDGET_EXHAUSTED_SAFE_STOP`）交还人类决策 |

### 防震荡与防 p-Hacking 硬上限（全自动强制执行）
- **审稿轮次上限**：单候选最多 **`max_review_rounds_per_candidate = 3`** 轮；全战役最多 **`max_global_review_rounds = 6`** 轮（超限自动强制 `PIVOT_CANDIDATE` 或 `ABORT_ESCALATE`）。
- **重复签名硬拦截**：每个试次基于 `(candidate_id, module_arch_hash, hyperparams_hash)` 生成 64 位 `config_signature` 存入 `goal_state.tried_signatures[]`；`exp_ledger.py record` 默认拒绝重复签名，禁止 AI 在死胡同里换名重跑同一配置。
- **连续停滞自动升级**：若同一候选连续 2 轮审稿在 `val` 主指标上的净增幅均小于 `metrics_spec.primary.min_meaningful_delta`（默认 `0.5 × baseline_std` 或 `0.3%` 相对值），强制升级状态（`TUNE_HYPERPARAMS` → `DIAGNOSE_COMPATIBILITY`/`REDESIGN_MODULE` → `PIVOT_CANDIDATE` → `ABORT_ESCALATE`）。

---

## 5. 审稿人只读验真工作流（标准命令）

```bash
# 1. 先验账本哈希链、原始日志摘要与评测锁
python3 scripts/exp_ledger.py verify --hub <exp_workspace>/exp_hub --json

# 2. 派发跨模型只读审稿（可选双路/四路并发 --fleet，输出结构化评审意见）
bash ~/.local/bin/ask-sol --review --effort high --ephemeral \
  --caller suhan-paper-experiment --json <exp_workspace> \
  "请按 reviewer-committee-protocol.md 盲态审查 exp_hub/ 中的候选 <candidate_id>（严禁修改任何文件），逐条绑定 trial_id/log_path/code_path 输出 R1–R4 与 AC 评审结果。"

# 3. AC 合成 review_verdict_v1.xxxx.json 后，由确定性脚本强制核验硬否决与路由
python3 scripts/exp_gate.py evaluate-review \
  --hub <exp_workspace>/exp_hub \
  --verdict <exp_workspace>/exp_hub/review_verdict_v1.0001.json --json
```
