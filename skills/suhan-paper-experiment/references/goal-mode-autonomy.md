# Antigravity `/goal` 无人值守自治实验模式设计规范（`v1.4`）

> 本规范针对 **Google Antigravity `/goal` 模式** 的长周期执行机制（内置 Stop-Hook 持续审计循环、长会话自动 `/compact` 上下文压缩、`.agents/hooks.json` `Stop` 契约、原生后台任务唤醒与 `/schedule` 定时播报），将 `suhan-paper-experiment v1.4` 设计为**每轮跑完完整全量训练与全量消融、严格基于实证探针做模块故障诊断（只修确诊病灶、保护健康部件）、坚守真实性压倒效率底线、同步产出双视角痛点可视化、未达顶会/顶刊水平自动回到上游 `suhan-paper-research` 调研 MD 挑选备选模块（或切备选基座）重开全量轮次、晨报全程说人话、绝不烧光无限 GPU、绝不编造实验数字、绝不覆盖有效基座**的磁盘持久化状态机。模块实证诊断细则见 [module-fault-diagnosis-protocol.md](module-fault-diagnosis-protocol.md)。

---

## 1. 为何朴素 `/goal` 会毁掉科研实验（本规范解决的 6 大失灵）

| 朴素 `/goal` 失灵模式 | 触发根因 | 本 Skill 的根治机制 |
| :--- | :--- | :--- |
| **压缩失忆与重复死循环** | 多轮日志触发 `/compact` 后，Agent 忘掉已失败的模块/超参组合或已试过的备选方向，反复重跑无效实验 | 磁盘唯一真相 `exp_hub/goal_state.json`（含 `tried_signatures[]` 去重集合）+ `<150` 行通俗中文晨报 `exp_hub/goal_checkpoint.md`（记录主/备基座、事前故障诊断规则与实证健康状态、真实性原则与调研 MD 回捞状态），每轮唤醒先读盘 |
| **拍脑袋盲目推倒重写正常模块或拿捷径充结论** | 总分没涨时靠猜测把原本健康的部件一起重写，或为了省时间用简化特征/缓存结果代替完整全量验证 | 强制开工前在 `module_diagnostic_matrix[]` 预埋判别力探针、跑完后用 `module_fault_diagnosis[]` 绑定真实 `trial_id` 精准单点修病灶（`UNGROUNDED_MODULE_DIAGNOSIS` 触发 `VETO_INTEGRITY`），并锁定 `authenticity_overrides_efficiency: true` |
| **首轮效果一般就草草收工或盲目硬凑** | 跑完一轮未达顶会/顶刊水平便停在“勉强涨一点”交差，或者无章法瞎改代码 | 明确**全量闭环 + 上游调研 MD 自动回捞机制**：每轮跑完完整全量训练与消融后再由事后审稿委员会检验 `top_venue_readiness`；未达标即调用 `exp_ledger.py queue-next` 自动回到上游调研 MD（`survey_report_path` / `focus_brief_path`）选下一套备选或切 `backup_backbones[]` 重开新一轮全量训练 |
| **通宵无上限烧卡与死磕崩溃** | `/goal` 默认无迭代次数上限，反复 OOM/NaN 重试或盲调无效候选至天亮 | `experiment_charter.json` 预登记硬预算天井（GPU-h、墙钟、总试次、单候选调参/重构次数、连续崩溃 `<= 3`）+ `exp_ledger.py state` 确定性止损 |
| **破坏性覆盖可用代码/权重** | 连续修改同一文件导致早期可用基座丢失、无法复现或对比口径漂移 | 不可变基座标签 `exp/stage0-baseline` + 候选独立分支 `exp/cand-<id>-<slug>` + 试次前原子提交 + 失败提交打标签 `exp/discard/<trial>` 后干净回滚 |
| **迎合 Stop Hook 编造“完成”** | 为满足 `/goal` 交付清单提前退出，Agent 篡改评测脚本、拿代理充全量、跳过可视化或凭印象汇总未跑完的数字 | 密码学 `eval_manifest_sha256` 锁 + 哈希链 `experiment_ledger.jsonl`（全量 `full_training` 校验）+ 确定性退出校验（仅 4 个合法安全终态允许 `ALLOW_STOP`） |

---

## 2. 标准启动范式：先 `/plan` 签人话规划与契约，再 `/goal` 无人值守

遵循 Antigravity 官方最佳实践，**严禁在未完成规划质检与契约锁定的情况下直接裸跑 `/goal`**：

1. **阶段 A（交互式 `/plan` 对齐与开工前灵魂三问 + 故障矩阵事前评判）**：
   - 运行 `exp_exec.py probe` 与 `exp_ledger.py hash-manifest`；
   - 分别生成**机读契约** `exp_hub/experiment_charter.json`（`schema_version: "1.4"`，默认 `experiment_mode: "full_train_first"`，含 `upstream_research.survey_report_path`、主/备 `backbones[]`、逐痛点自研原创 `design_origin`/`math_formulation`/`math_plain_explanation`、双视角 `painpoint_visualization_plan[]`（`viz_perspective` + `required_logging_hooks[]`）、**`module_diagnostic_matrix[]`**、**`authenticity_vs_efficiency_policy`**、`combination_plan` 与含灵魂三问的 `pre_experiment_review`）和**人读规划稿** `experiment_plan_v1.xxxx.md`（严格套用 [experiment-plan-template.md](../templates/experiment-plan-template.md)，不贴长 JSON、不堆内部黑话、公式紧跟大白话翻译）；
   - 运行 `exp_gate.py check-plan --plan <md_path> --charter <charter.json> --mode full_train_first --strict-v14 --json` 通过后，向用户呈现 3–5 个简单待拍板问题（含是否开启 `require_human_approval_before_test_unlock`）；
   - 用户拍板后运行 `exp_ledger.py init-charter` 落盘 `goal_state.json`。
2. **阶段 B（启动 `/goal` 全量训练 + 实证单点修病灶 + 上游调研 MD 自动回捞闭环）**：
   - 调用示例：
     ```text
     /goal 按 suhan-paper-experiment v1.4 规范与 exp_hub/experiment_charter.json（默认完整全量训练模式，坚持真实性压倒效率）执行 S0–S5 科学验证、双视角痛点可视化采集、基于真实试次的模块故障诊断与双阶段灵魂三问审稿闭环：每轮跑完基座 + 自研创新模块全量训练与完整全量消融后再分析；若达到目标顶会/顶刊录用线则导出 writing_handoff/ 与人话版审稿报告；若实证诊断卡锁定局部病灶则保护健康部件不动并单点修复复验；若方案本体未达标则记录教训并调用 exp_ledger.py queue-next 回到上游调研 MD 挑选下一套备选创新模块（或切备选基座）重做自研原创设计、数学/双视角可视化/故障矩阵规划与事前审稿后重启新一轮全量训练，直到达标或触碰预算安全红线停机，每轮更新通俗中文晨报 exp_hub/goal_checkpoint.md。
     ```
   - 可选搭配 `/schedule`（如每 1–2 小时汇总一次 `goal_checkpoint.md` 进度），让用户随时掌握全量训练进展而无需打断主循环。

---

## 3. 磁盘持久化状态机与抵抗 `/compact` 协议

### 3.1 `exp_hub/goal_state.json`（机读唯一真相源）
每轮行动前必须读取、每轮关键事件后必须通过 `exp_ledger.py state` 原子更新以下核心字段（支持全部 7 个阶段枚举，默认由 `S1_sanity` 冒烟通过后进入 `S2_full_ablation`）：

```json
{
  "schema_version": "1.4",
  "status": "RUNNING",
  "stage": "S2_full_ablation",
  "active_candidate_id": "C-01",
  "active_branch": "exp/cand-C-01-gated-fusion",
  "current_trial_id": "T-0005",
  "best_verified_trial_id": "T-0003",
  "eval_manifest_sha256": "<64-hex>",
  "counters": {
    "total_trials": 5,
    "tune_trials": 0,
    "compat_cycles": 0,
    "redesigns": 0,
    "review_rounds_candidate": 1,
    "review_rounds_global": 1,
    "consecutive_failures": 0,
    "test_evals": 0
  },
  "budget_used": {
    "gpu_hours": 6.40,
    "wall_hours": 3.20
  },
  "tried_signatures": ["<64-hex>", "..."],
  "active_jobs": [],
  "last_verdict": "DIAGNOSE_COMPATIBILITY",
  "halt_reason": null,
  "next_action": "Add Pre-Norm + zero-init residual gate, pass <5m S1_sanity, and re-run full training"
}
```

- **合法 `status` 枚举**：
  - 活跃态：`INIT`、`RUNNING`；
  - 合法安全停机态（仅以下 4 态允许退出 `/goal` 循环）：
    1. `HANDOFF_READY`（已通过事后 Reviewer Committee `PASS` + `top_venue_readiness.ready_for_top_venue == true` + 灵魂三问与痛点可视化全通，且 `exp_handoff.py audit` 返回 `0`）；
    2. `PAUSED_FOR_TEST_UNLOCK`（仅当 `require_human_approval_before_test_unlock == true` 时在 `S3`→`S4` 边界优雅暂停待人工确认）；
    3. `ESCALATED_TO_USER`（触碰升级边界，安全停机等待人工裁决）；
    4. `BUDGET_EXHAUSTED_SAFE_STOP`（触碰 GPU-h / 墙钟 / 试次预算天井，安全保留当前最优已验产物停机）。

### 3.2 `<150` 行通俗中文晨报 `exp_hub/goal_checkpoint.md`（“人话版实验进度简报”）
每次阶段跃迁、审稿裁决、回上游调研 MD 切备选或安全停机后，运行：

```bash
python3 scripts/exp_ledger.py state \
  --hub <exp_workspace>/exp_hub \
  --update <state_patch.json> --write-checkpoint --json
```

`v1.4` 的 `exp_ledger.py state --write-checkpoint` 默认输出**清晰易读的大白话中文晨报**（严格 `<150` 行，绝不堆砌未解释的内部状态码或原始 JSON，既防 `/compact` 失忆，又让用户次日醒来 30 秒看懂全局）：
1. **当前进度与状态**：用人话说明目前处在哪一步（如“正在跑完整全量消融训练”/“已跑完验证集，等你确认解锁测试集”）、已消耗预算与剩余预算；
2. **主基座 + 备选基座概况**：清晰展示当前在跑的主基座、已备好的备选基座（及切换触发条件），防止单基座受阻；
3. **自研原创模块、事前故障诊断与真实性红线状态**：列明当前自研创新模块的灵感来源、事前预设模块故障诊断规则数、最新实证模块健康/病灶诊断摘要、真实性压倒效率政策核查与双视角可视化采集进展；
4. **最新完整全量实测排行**：同基座纯基线 vs. 当前最优已验证完整全量组合的主指标对比与置信区间；
5. **已淘汰方案与上游调研 MD 备选池回捞状态**：记录哪些首选/备选方案在全量训练中未达顶会/顶刊线、已归档原因，以及上游调研 MD 文档路径与剩余备选队列；
6. **最近一轮审稿人结论与下一步确定性动作或待拍板选项**。

### 3.3 未达顶会/顶刊水平时的自动回捞命令（`exp_ledger.py queue-next`）
当一轮完整全量训练与全量消融跑完后被事后审稿判定未达到目标顶会/顶刊水平（`PIVOT_CANDIDATE`）时，调用：

```bash
python3 scripts/exp_ledger.py queue-next \
  --hub <exp_workspace>/exp_hub --mark-current pivoted --json
```

`v1.3`/`v1.4` 的 `queue-next` 除返回下一排队候选外，还同时返回：
- `backup_backbones[]`：契约中所有 `role == "backup"` 的备选基座及其 `fallback_trigger`；
- `upstream_survey_sources`：`survey_report_path`、`focus_brief_path`、`papers_json_path`；
- `next_step_guidance`：当预置 `candidate_queue` 耗尽时，明确指导 Agent **不要立刻放弃，而是回到 `upstream_survey_sources` 指定的上游 `suhan-paper-research` 调研 MD 文档挖掘下一套备选创新模块（或当基座自身是瓶颈时切换 `backup_backbones[]`）**，完成自研原创设计、数学+大白话解释、痛点可视化规划与事前审稿后，更新契约并开启新一轮完整全量训练！

---

## 4. 混合 Git 树与原子试次检查点（Karpathy + AIDE 模式）

1. **基座冻结**：`S0_baseline` 验收通过后，对干净代码树打不可变标签 `exp/stage0-baseline`（若后续切至备选基座，打对应标签 `exp/stage0-backup-backbone`）。
2. **元数据与代码回滚分离**：`exp_hub/`（账本、状态机、日志、诊断、裁决）与 `tmp/suhan-paper-experiment/` 纳入 `.git/info/exclude`（不随代码分支重置而丢失）。
3. **试次前原子提交**：每次 `S2+` 启动前，在候选分支 `exp/cand-<id>-<slug>` 上先做原子提交 `exp: [T-0005][S2_full_ablation] <short hypothesis>`，再启动完整全量训练，确保每条账本记录都有可追溯 `git.sha`。
4. **失败安全回退（留痕不毁证）**：若试次被裁定回滚或丢弃，先打归档标签 `exp/discard/T-0005`，再将候选分支工作树干净回退至 `parent_trial_sha`；切换备选方法（`PIVOT_CANDIDATE`）时从 `exp/stage0-baseline` 切出新分支 `exp/cand-<next>-<slug>`。
5. **定稿锁定**：终审 `PASS` 后对干净定稿提交打不可变标签 `exp/ours-final`。

---

## 5. 默认预算天井与 6 类硬升级停机边界（`ESCALATED_TO_USER`）

### 5.1 `goal_budget` 默认护栏（写入 `experiment_charter.json`，按项目单次全量训练耗时合理调整）
| 预算项 | 默认值 | 超限后的确定性动作 |
| :--- | :---: | :--- |
| `max_wall_hours` | `8.0` h（大型多轮全量任务按需在契约上调） | 达到 `>= 90%` 且无 `PASS` → `BUDGET_EXHAUSTED_SAFE_STOP` |
| `max_gpu_hours` | `16.0` GPU-h（大型多轮全量任务按需上调） | 达到 `>= 90%` 且无 `PASS` → `BUDGET_EXHAUSTED_SAFE_STOP` |
| `max_total_trials` | `20` | 达上限 → `BUDGET_EXHAUSTED_SAFE_STOP` |
| `max_candidates_to_try` | `5` | 候选与调研 MD 备选均耗尽 → `ESCALATED_TO_USER` |
| `max_tune_trials_per_candidate` | `6` | 强制升至 `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` |
| `max_compat_cycles_per_candidate` | `2` | 强制升至 `REDESIGN_MODULE` / `PIVOT_CANDIDATE` |
| `max_redesigns_per_candidate` | `2` | 强制 `PIVOT_CANDIDATE` |
| `max_review_rounds_per_candidate` / `global` | `3` / `6` | 强制 `PIVOT_CANDIDATE` 或 `ESCALATED_TO_USER` |
| `max_consecutive_failures` | `3` | 立即 `ESCALATED_TO_USER`（阻断 OOM/CUDA 死循环） |
| 单试次阶段超时 | `S1 ≤ 5m`, `S2_full_ablation` 按 `full_train_est_hours × 1.5`（默认 `≤ 4h`）, `S2_falsify ≤ 30m`（可选）, `S3 ≤ 4h`, `S4 ≤ 8h` | `wrap-cmd` 自动 `SIGTERM`→`SIGKILL` 并记 `timeout` |

### 5.2 六类强制停机交还人类触发器（`ESCALATED_TO_USER`）
`/goal` 模式遇到以下任意情形时，**严禁**强行硬凑结果或静默妥协，必须立即安全终止子进程、写清通俗中文复盘与选项后退出：
1. **预算耗尽**：已用 GPU-h、墙钟或总试次达 `>= 90%`（或 `100%`）仍未达成 `PASS`；
2. **备选模块与备选基座均耗尽**：不仅预置 `candidate_queue` 全部证伪，而且上游 `suhan-paper-research` 调研 MD 中可挖掘的备选创新模块与契约预留的 `backup_backbones[]` 均已验证未达顶会/顶刊录用线（输出完整负结果证据报告 + 建议回 `suhan-paper-research` 扩展新调研方向）；
3. **主/备基座均不可复现或数据受阻**：主基座 `S0_baseline` 经 2 次排障仍超出容差，且切换备选基座后仍复现受阻，或数据集/预训练权重/API 凭据缺失受限；
4. **诚信/环境/安全异常**：检测到 `eval_manifest_sha256` 被篡改、疑似数据集标签泄漏、连续 `>= 3` 次硬件/CUDA 崩溃，或需执行 `sudo`/付费 API/破坏性系统操作；
5. **痛点前提被推翻**：`S0` 离线取证发现 `controllable_painpoint_pool < 2%`（原定学术痛点在实测基座上空间不足），须由人类拍板调整研究切口；
6. **可选 `test` 解锁人工签核**：当契约开启 `require_human_approval_before_test_unlock: true` 时，自动完成 `S0`–`S3` 及验证集审稿后停在 `PAUSED_FOR_TEST_UNLOCK`，待用户审阅通俗晨报并点头后再解锁 `S4`/`S5` 正式测试集。

---

## 6. Antigravity `Stop` Hook 确定性退出契约（防提前退出与防编造）

若项目在 `.agents/hooks.json` 中启用 `Stop` 生命周期钩子（或在 `/goal` 收尾自检中调用），退出决策须严格遵循以下确定性逻辑：

1. **优先尊重系统终止信号**：若传入 `terminationReason ∈ {"USER_CANCELED", "MAX_INVOCATIONS", "MAX_FORCED_INVOCATIONS", "MAX_TOKEN_BUDGET_EXCEEDED", "ERROR"}` 或 `continuationActive == true` 且状态已停机，**直接放行停止**；
2. **活跃作业守护**：若 `goal_state.active_jobs` 非空或仍有未结束后台训练任务（`fullyIdle == false`），返回 `{"decision": "continue", "reason": "Active experiment job still running; wait for completion and record ledger."}`；
3. **终态校验**：
   - 若 `goal_state.status ∈ {"ESCALATED_TO_USER", "BUDGET_EXHAUSTED_SAFE_STOP", "PAUSED_FOR_TEST_UNLOCK"}` 且 `goal_checkpoint.md` 已写入 `halt_reason` → 放行 `ALLOW_STOP`；
   - 若 `goal_state.status == "HANDOFF_READY"` → 必须先离线跑通：
     1. `exp_ledger.py verify --hub <hub> --json` 返回 `0`（哈希链、日志摘要、`full_training` 约束与 `eval_manifest_sha256` 完好）；
     2. `exp_gate.py evaluate-review` 确认事后终审 `PASS`、0 项硬否决（8 项全清零）、`v1.4` 实证模块故障诊断全部绑定真实 `trial_id` 且无未决 `FAULT_CONFIRMED`、灵魂三问与双视角 `painpoint_visualization_verified` 全过，且 `top_venue_readiness.ready_for_top_venue == true`；
     3. `exp_handoff.py audit --hub <hub> --json` 返回 `0`（`writing_handoff/` 零编造、零占位符、零六条表格红队违例、双视角痛点可视化蓝图已导出）且人话版 `experiment_review_report_v1.xxxx.md` 已落盘。
     任一失败则返回 `{"decision": "continue", "reason": "..."}` 强制修补，严禁放行未验证的成稿。
4. **错误容忍**：遵循 Antigravity Hooks 契约，任何合法放行仅需返回非 `"continue"` 决策并退出 `0`。
