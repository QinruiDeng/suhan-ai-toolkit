# Antigravity `/goal` 无人值守自治实验模式设计规范

> 本规范针对 **Google Antigravity `/goal` 模式** 的长周期执行机制（内置 Stop-Hook 持续审计循环、长会话自动 `/compact` 上下文压缩、`.agents/hooks.json` `Stop` 契约、原生后台任务唤醒与 `/schedule` 定时播报），将 `suhan-paper-experiment v1.0` 设计为**可通宵安全无人值守运行、绝不烧光无限 GPU、绝不编造实验数字、绝不覆盖有效基线**的磁盘持久化状态机。

---

## 1. 为何朴素 `/goal` 会毁掉科研实验（本规范解决的 4 大失灵）

| 朴素 `/goal` 失灵模式 | 触发根因 | 本 Skill 的根治机制 |
| :--- | :--- | :--- |
| **压缩失忆与重复死循环** | 多轮日志触发 `/compact` 后，Agent 忘掉已失败的模块/超参组合，反复重跑无效实验 | 磁盘唯一真相 `exp_hub/goal_state.json`（含 `tried_signatures[]` 去重集合）+ `<150` 行晨报 `exp_hub/goal_checkpoint.md`，每轮唤醒先读盘 |
| **通宵无上限烧卡与死磕崩溃** | `/goal` 默认无迭代次数上限，反复 OOM/NaN 重试或盲调无效候选至天亮 | `experiment_charter.json` 预登记硬预算天井（GPU-h、墙钟、总试次、单候选调参/重构次数、连续崩溃 `<= 3`）+ `exp_ledger.py state` 确定性止损 |
| **破坏性覆盖可用代码/权重** | 连续修改同一文件导致早期可用基线丢失、无法复现或对比口径漂移 | 不可变基线标签 `exp/stage0-baseline` + 候选独立分支 `exp/cand-<id>-<slug>` + 试次前原子提交 + 失败提交打标签 `exp/discard/<trial>` 后干净回滚 |
| **迎合 Stop Hook 编造“完成”** | 为满足 `/goal` 交付清单提前退出，Agent 篡改评测脚本或凭印象汇总未跑完的数字 | 密码学 `eval_manifest_sha256` 锁 + 哈希链 `experiment_ledger.jsonl` + 确定性退出校验（仅 `HANDOFF_READY`/`PAUSED_FOR_TEST_UNLOCK`/`ESCALATED_TO_USER`/`BUDGET_EXHAUSTED_SAFE_STOP` 允许 `ALLOW_STOP`） |

---

## 2. 标准启动范式：先 `/plan` 签契约，再 `/goal` 无人值守

遵循 Antigravity 官方最佳实践，**严禁在未锁契约的情况下直接裸跑 `/goal`**：

1. **阶段 A（交互式 `/plan` 对齐）**：
   - 运行 `exp_exec.py probe` 与 `exp_ledger.py hash-manifest`；
   - 与用户确认 `exp_hub/experiment_charter.json` 中的确认骨干、痛点目标、排序 `candidate_queue[]`、预算红线及 `require_human_approval_before_test_unlock`（默认 `false` 自动受控执行；若用户希望通宵跑完 `S0`–`S3` 并在 `test` 解锁前人工把关，可显式设为 `true`）；
   - 运行 `exp_ledger.py init-charter` 落盘 `goal_state.json`。
2. **阶段 B（启动 `/goal` 闭环）**：
   - 调用示例：
     ```text
     /goal 按 suhan-paper-experiment 规范与 exp_hub/experiment_charter.json 执行 S0–S5 科学验证与多轮审稿人委员会闭环，直到某个候选通过 PASS 导出 writing_handoff/ 或触碰预算/升级红线安全停机，每轮更新 exp_hub/goal_checkpoint.md。
     ```
   - 可选搭配 `/schedule`（如每 1–2 小时汇总一次 `goal_checkpoint.md` 进度），让用户随时查看而无需中断主循环。

---

## 3. 磁盘持久化状态机与抵抗 `/compact` 协议

### 3.1 `exp_hub/goal_state.json`（唯一真相源）
每轮行动前必须读取、每轮关键事件后必须通过 `exp_ledger.py state` 原子更新以下核心字段：

```json
{
  "schema_version": "1.0",
  "status": "RUNNING",
  "stage": "S2_falsify",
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
    "gpu_hours": 1.85,
    "wall_hours": 1.20
  },
  "tried_signatures": ["<64-hex>", "..."],
  "active_jobs": [],
  "last_verdict": "DIAGNOSE_COMPATIBILITY",
  "halt_reason": null,
  "next_action": "Add Pre-Norm + zero-init residual gate and re-run S1_sanity"
}
```

- **合法 `status` 枚举**：
  - 活跃态：`INIT`、`RUNNING`；
  - 合法安全停机态（仅以下 4 态允许退出 `/goal` 循环）：
    1. `HANDOFF_READY`（已通过 Reviewer Committee `PASS` 且 `exp_handoff.py audit` 返回 `0`）；
    2. `PAUSED_FOR_TEST_UNLOCK`（仅当 `require_human_approval_before_test_unlock == true` 时在 `S3`→`S4` 边界优雅暂停待人工确认）；
    3. `ESCALATED_TO_USER`（触碰升级边界，安全停机等待人工裁决）；
    4. `BUDGET_EXHAUSTED_SAFE_STOP`（触碰 GPU-h / 墙钟 / 试次预算天井，安全保留当前最优已验产物停机）。

### 3.2 `<150` 行晨报 `exp_hub/goal_checkpoint.md`
每次阶段跃迁、审稿裁决或安全停机后，运行：

```bash
python3 scripts/exp_ledger.py state \
  --hub <exp_workspace>/exp_hub \
  --update <state_patch.json> --write-checkpoint --json
```

`goal_checkpoint.md` 固定包含 5 个紧凑段落（总计 `<150` 行，既防止 `/compact` 丢失全局战略记忆，又让用户次日醒来 30 秒掌握全局）：
1. 当前状态、阶段、在研候选、累计预算消耗（已用 / 上限）；
2. 已验证排行榜（Baseline vs. Best Verified Candidate 关键指标与 CI）；
3. 已证伪/已淘汰候选及失败根因摘要（防重蹈覆辙）；
4. 最近一轮审稿人委员会裁决与未决阻塞项；
5. 下一步确定性行动或人类待决选项。

---

## 4. 混合 Git 树与原子试次检查点（Karpathy + AIDE 模式）

1. **基线冻结**：`S0_baseline` 验收通过后，对干净代码树打不可变标签 `exp/stage0-baseline`。
2. **元数据与代码回滚分离**：`exp_hub/`（账本、状态机、日志、诊断、裁决）与 `tmp/suhan-paper-experiment/` 纳入 `.git/info/exclude`（不随代码分支重置而丢失）。
3. **试次前原子提交**：每次 `S2+` 启动前，在候选分支 `exp/cand-<id>-<slug>` 上先做原子提交 `exp: [T-0005][S3_compat] <short hypothesis>`，再启动训练，确保 `experiment_ledger.jsonl` 中每条记录都有可追溯 `git.sha`。
4. **失败安全回退（留痕不毁证）**：若试次被裁定回滚或丢弃，先打归档标签 `exp/discard/T-0005`，再将候选分支工作树干净回退至 `parent_trial_sha`；切换候选（`PIVOT_CANDIDATE`）时从 `exp/stage0-baseline` 切出新分支 `exp/cand-<next>-<slug>`。
5. **定稿锁定**：终审 `PASS` 后对干净定稿提交打不可变标签 `exp/ours-final`。

---

## 5. 默认预算天井与 6 类硬升级停机边界（`ESCALATED_TO_USER`）

### 5.1 `goal_budget` 默认护栏（写入 `experiment_charter.json`，按项目可调）
| 预算项 | 默认值 | 超限后的确定性动作 |
| :--- | :---: | :--- |
| `max_wall_hours` | `8.0` h | 达到 `>= 90%` 且无 `PASS` → `BUDGET_EXHAUSTED_SAFE_STOP` |
| `max_gpu_hours` | `16.0` GPU-h | 达到 `>= 90%` 且无 `PASS` → `BUDGET_EXHAUSTED_SAFE_STOP` |
| `max_total_trials` | `20` | 达上限 → `BUDGET_EXHAUSTED_SAFE_STOP` |
| `max_candidates_to_try` | `5` | 队列耗尽 → `ESCALATED_TO_USER` |
| `max_tune_trials_per_candidate` | `6` | 强制升至 `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` |
| `max_compat_cycles_per_candidate` | `2` | 强制升至 `REDESIGN_MODULE` / `PIVOT_CANDIDATE` |
| `max_redesigns_per_candidate` | `2` | 强制 `PIVOT_CANDIDATE` |
| `max_review_rounds_per_candidate` / `global` | `3` / `6` | 强制 `PIVOT_CANDIDATE` 或 `ESCALATED_TO_USER` |
| `max_consecutive_failures` | `3` | 立即 `ESCALATED_TO_USER`（阻断 OOM/CUDA 死循环） |
| 单试次阶段超时 | `S1 ≤ 5m`, `S2 ≤ 30m`, `S3 ≤ 90m`, `S4 ≤ 4h` | `wrap-cmd` 自动 `SIGTERM`→`SIGKILL` 并记 `timeout` |

### 5.2 六类强制停机交还人类触发器（`ESCALATED_TO_USER`）
`/goal` 模式遇到以下任意情形时，**严禁**强行硬凑结果或静默妥协，必须立即安全终止子进程、写清复盘与选项后退出：
1. **预算耗尽**：已用 GPU-h、墙钟或总试次达 `>= 90%`（或 `100%`）仍未达成 `PASS`；
2. **候选队列耗尽**：`candidate_queue[]` 中所有候选均已被科学证伪（输出完整负结果证据报告 + 建议回 `suhan-paper-research` 补检的新方向）；
3. **基线不可复现或数据受阻**：`S0_baseline` 经 2 次排障仍超出容差，或数据集/预训练权重/API 凭据缺失受限；
4. **诚信/环境/安全异常**：检测到 `eval_manifest_sha256` 被篡改、疑似数据集本身存在标签泄漏、连续 `>= 3` 次硬件/CUDA 崩溃，或需执行 `sudo`/付费 API/破坏性系统操作；
5. **痛点前提被推翻**：`S0` 离线取证发现 `controllable_painpoint_pool < 2%`（原定学术痛点在实测基线上空间不足），须由人类拍板调整研究切口或投稿定位；
6. **可选 `test` 解锁人工签核**：当契约开启 `require_human_approval_before_test_unlock: true` 时，自动完成 `S0`–`S3` 及验证集审稿后停在 `PAUSED_FOR_TEST_UNLOCK`，待用户一键批准再解锁 `S4`/`S5` 正式测试集。

---

## 6. Antigravity `Stop` Hook 确定性退出契约（防提前退出与防编造）

若项目在 `.agents/hooks.json` 中启用 `Stop` 生命周期钩子（或在 `/goal` 收尾自检中调用），退出决策须严格遵循以下确定性逻辑：

1. **优先尊重系统终止信号**：若传入 `terminationReason ∈ {"USER_CANCELED", "MAX_INVOCATIONS", "MAX_FORCED_INVOCATIONS", "MAX_TOKEN_BUDGET_EXCEEDED", "ERROR"}` 或 `continuationActive == true` 且状态已停机，**直接放行停止**（防止不可中断的死循环）；
2. **活跃作业守护**：若 `goal_state.active_jobs` 非空或仍有未结束后台训练任务（`fullyIdle == false`），返回 `{"decision": "continue", "reason": "Active experiment job still running; wait for completion and record ledger."}`；
3. **终态校验**：
   - 若 `goal_state.status ∈ {"ESCALATED_TO_USER", "BUDGET_EXHAUSTED_SAFE_STOP", "PAUSED_FOR_TEST_UNLOCK"}` 且 `goal_checkpoint.md` 已写入 `halt_reason` → 放行 `ALLOW_STOP`；
   - 若 `goal_state.status == "HANDOFF_READY"` → 必须先离线跑通：
     1. `exp_ledger.py verify --hub <hub> --json` 返回 `0`（哈希链、日志摘要与 `eval_manifest_sha256` 完好）；
     2. `exp_gate.py evaluate-review` 确认终审 `PASS` 且 0 硬否决；
     3. `exp_handoff.py audit --hub <hub> --json` 返回 `0`（`writing_handoff/` 零编造、零占位符、零六条表格红队违例）。
     任一失败则返回 `{"decision": "continue", "reason": "..."}` 强制修补，严禁放行未验证的成稿。
4. **错误容忍**：遵循 Antigravity Hooks 契约，任何合法放行仅需返回非 `"continue"` 决策并退出 `0`。
