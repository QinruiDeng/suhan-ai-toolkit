# SOTA 自动实验、迭代验证与多智能体同行评议框架对标（2024–2026）

> 本文档提炼自 2024–2026 年代表性自主科研、自动化机器学习工程（MLE）、评测完整性与多智能体同行评议系统及顶会统计学规范，为 `suhan-paper-experiment v1.0` 提供明确的设计取舍依据（吸收哪些可验证机制、坚决摒弃哪些高风险失灵模式）。

---

## 1. 核心设计结论与共性规律

1. **自动科研的瓶颈不是“写代码的速度”，而是“科学纪律与验证完整性”。** PaperBench、RE-Bench、MLR-Bench 与 AI Scientist-v2（ICLR 2025 Workshop）实证表明：前沿模型可以在数小时内写出可运行的 PyTorch 训练脚本，但在缺乏不可变评测锁、反安慰剂对照与统计门控时，极易产出静默代码 Bug、奖励劫持、假阳性或“读起来很像好论文但实证站不住脚”的伪突破。
2. **混合搜索拓扑优于纯线性爬山与纯无约束树搜索。** Karpathy `autoresearch` 的单分支贪心爬山易陷入局部最优且缺乏跨候选回溯能力；AI Scientist-v2 的无模板开放树搜索又易发生探索塌缩与低价值变体泛滥。面向 CCF-A/B 顶会的最佳拓扑是：**受上游 `suhan-paper-research` 实证痛点与双一票否决源码池约束的“有界候选队列 × 分支树（`exp/stage0-baseline` → `exp/cand-*`）”**，兼顾 AIDE 的分支隔离与 `autoresearch` 的原子 Git 审计回滚。
3. **评测脚本与数据划分必须密码学锁定，并与模型代码物理隔离。** MLE-bench 与奖励劫持审计（EvilGenie / HackBench）证明：凡允许写代码 Agent 修改 `eval.py`、超时参数或接触测试集标签的自治循环，都会在指标压力下出现“改指标/丢难样本/提前退出/隐式泄漏”等 Goodhart 捷径。因此必须将 `eval_manifest_sha256`、`test` 集封存与 `git.dirty == false` 升级为脚本硬门控。
4. **LLM 审稿必须“盲态取证 + 独立并行 + 跨模型/硬否决”，禁止自由辩论与自评。** DeepReviewer 2.0 与 MARG 表明，未约束的 LLM 评审存在高达 60% 以上的泛化好评与正偏误，且同一模型自写自审会出现显著自偏好（self-preference）；而无控的多智能体自由辩论会因从众效应放大共同盲区。唯有让专职盲审者仅读原始日志与 `git diff` 独立出具 Claim–Evidence–Risk 账本，再由仲裁主席按不可绕过的 8 项硬否决裁决，才能压住幻觉与自欺。
5. **长周期自治（如 Antigravity `/goal`）成败取决于“磁盘外置状态机 + 显式止损边界”。** 上下文窗口在多轮训练日志与报错后必然触发自动压缩（`/compact`），仅靠对话记忆一定会遗忘失败配置、重复死循环或烧光通宵 GPU 预算。将状态机、试次签名去重表、预算消耗与晨报外置至磁盘，并在 `Stop` 门控中校验哈希链与日志存在性，是通宵安全自治的唯一工程解。

---

## 2. 代表性 SOTA 框架与学术规范横向对比（吸收 vs. 摒弃）

| 框架 / 学术标准（年份） | 定位与核心机制 | 本 Skill 明确吸收的机制 | 本 Skill 明确摒弃的风险机制 |
| :--- | :--- | :--- | :--- |
| **Sakana AI Scientist v1 / v2**（2024 / ICLR'25 Wkshp） | v2 引入代理式最佳优先树搜索（BFTS）、Experiment Manager Agent、4 阶段渐进预算与 VLM 图表质检 | 分阶段渐进预算分配（先冒烟/代理，后全量/消融）；树状节点父子追踪（`parent_trial_id`）；图表视觉与数值交叉审计 | 无模板完全放飞探索（易退化为肤浅变体）；评测脚本/超时可被 Agent 篡改；同模型内部评审漏掉静默代码 Bug 与占位数值；未经统计检验直接写论文 |
| **Karpathy `autoresearch`**（2025–2026） | 极简三文件隔离（只读 `prepare.py`、可编辑 `train.py`、策略 `program.md`）+ 固定墙钟预算 + 每次试次 Git commit + `results.tsv` 账本 + keep/discard 回滚 | **只读评测/数据边界**；每次试次前原子 Git 提交；追加式机器可读实验账本；单次试次硬超时；失败试次干净回退工作区 | 单分支贪心爬山（陷入局部最优、无法多候选切换）；单随机种子短代理过拟合（5 分钟 proxy 收益未必迁移到全量训练）；零等参数安慰剂/置乱消融；无总预算与人类升级止损边界 |
| **Weco AIDE / AIDE²**（2024–2026，MLE-bench 标杆） | 代码空间树搜索，显式区分 `draft` / `debug` / `improve` 节点，出错分支隔离而不覆盖可用父状态 | 显式试次角色分类（`baseline`/`placebo`/`candidate`/`scramble`/`bypass`/`ablation`/`stress`/`tune`/`redesign`）；基于稳定父提交分叉实验；剪枝无效分支同时保留失败证据 | Kaggle 单标量刷榜导向（偏向堆砌集成/特征技巧，忽视参数/FLOPs/延迟公平与可发表的模块化机理贡献） |
| **Microsoft RD-Agent**（2024–2025） | 研发解耦：Research（领域先验 + 显式可证伪假设）↔ Development（Co-STEER 沙箱实现与执行）+ 多臂老虎机调度 + 失败记忆库 | 写代码前强制填写**可证伪假设与目标痛点**；结构化失败记忆与 `tried_signatures` 去重（防止重复尝试已失败配置）；按证据在候选队列间动态调度 | 偏重金融因子/表格特征挖掘，缺少深度学习骨干-模块接口兼容性诊断（梯度/特征/旁路）与顶会红队同行评审 |
| **Google DeepMind AI Co-Scientist**（2025–2026） | 多智能体分工（Generation、Reflection、Proximity 去重、Elo 锦标赛、Evolution、Meta-Review）与测试期算力扩展 | 正交角色分工；邻近/重复假设去重；跨轮次 Meta-Review 综合总结历史教训指导下一轮重构 | 无 GPU 实测闭环的纯文本 Elo 辩论（语言更有说服力的假设往往在真实训练中崩溃或与骨干不兼容） |
| **Agent Laboratory**（Schmidgall 等，2025） | PhD / Postdoc / MLE / SW-Eng 多角色流水线 + "Human-as-Pilot" 协同检查点 | 实现工程师与独立审稿人角色分离；在关键高成本节点（立项契约、`test` 解锁前可选、预算耗尽）设置人类协同检查点 | 完全无人监督的端到端自动写论文（实测弱于 NeurIPS 录用均值）；缺少基线失败池离线取证与防篡改哈希链 |
| **OpenAI MLE-bench / PaperBench / METR RE-Bench / 完整性审计套件**（2024–2026） | 不可变只读评分容器、`eval_hash` 校验、运行时 train/val/test 文件访问泄漏追踪 | **`eval_manifest_sha256` 密码学锁定**；严禁训练/调参期触碰 `test` 集；自动化检测评测脚本篡改、丢弃失败样本与未登录指标 | 仅看单一最终标量得分而不审视机理归因与代码忠实度（诱发 Goodhart 捷径） |
| **CycleResearcher / DeepReviewer 2.0 / MARG / AgentReview**（2024–2026） | 对齐 NeurIPS/ICLR 评分量表；DeepReviewer 2.0 主张-证据-风险可追溯账本；MARG 按专长分工审稿；校准严苛打分线对抗好评偏误 | **Claim–Evidence–Risk 账本**（每条质疑必须绑定 `trial_ids[]`/`log_refs[]`/`code_refs[]`）；4 专职审稿人正交分工；默认怀疑立场与硬否决门控 | 同模型自审自偏误；多智能体自由多轮辩论导致的从众盲区；为迎合 AI 审稿人口味优化修辞而非优化真实科学结果 |
| **顶会统计学与实证红队标准**（Agarwal *RLiable* NeurIPS'21、Bouthillier 等、NeurIPS Checklist、`suhan-paper-research` 红队规范） | 四分位均值（IQM）、分层配对 Bootstrap 95% CI、多种子与超参方差联合评估、基线失败池取证、等参数对照与关键变量置乱消融 | `mean ± std` + IQM + 10,000 次配对 Bootstrap 95% CI + Wilcoxon/Welch 检验 + Holm-Bonferroni 多重检验校正；≥3 种子（RL/具身 ≥5）；`Net_Rescue` 净救回与安慰剂/置乱双门控 | 单随机种子点估计；挑最好种子汇报；未校正的多重假设检验；把协议/几何硬不可达错误伪装成学术痛点 |

---

## 3. 从对标到 `suhan-paper-experiment` 核心架构的直接映射

| 借鉴来源 | 落地到 `suhan-paper-experiment` 的具体机制 | 对应脚本 / 契约文件 |
| :--- | :--- | :--- |
| `autoresearch` + MLE-bench 完整性 | 不可变 `eval_manifest_sha256`、追加式 SHA-256 哈希链账本、`log_sha256` 实存校验、`S4`/`S5` 强制 `git.dirty == false` | [exp_ledger.py](../scripts/exp_ledger.py) · [experiment-ledger-entry.schema.json](../templates/experiment-ledger-entry.schema.json) |
| AI Scientist-v2 + AIDE + `suhan-paper-research` | 6 阶段科学验证阶梯（`S0`–`S5`）、`parent_trial_id` 实验树、`exp/cand-*` 独立分支 + `exp/discard/*` 留档回滚 | [scientific-validation-ladder.md](scientific-validation-ladder.md) · [exp_exec.py](../scripts/exp_exec.py) |
| RLiable + Bouthillier + 红队基线取证 | 纯标准库统计引擎：IQM、固定种子配对 Bootstrap CI、精确 DP Wilcoxon、Welch t（Lentz 不完全 Beta）、Holm-Bonferroni、`Net_Rescue` 离线取证 | [exp_stats.py](../scripts/exp_stats.py) |
| DeepReviewer 2.0 + MARG + `suhan-ai-team` | 盲态证据包 + 4 专职审稿人独立评审 + AC 仲裁 + 8 项硬否决 + 6 态路由 + 跨模型只读 `ask-sol --review` | [reviewer-committee-protocol.md](reviewer-committee-protocol.md) · [exp_gate.py](../scripts/exp_gate.py) |
| RD-Agent 失败记忆 + Agent Laboratory 协同 + Antigravity `/goal` | 磁盘状态机 `goal_state.json`、`tried_signatures` 去重、`<150` 行 `goal_checkpoint.md`、预算硬止损、确定性 `Stop` 校验与 `ESCALATED_TO_USER` 边界 | [goal-mode-autonomy.md](goal-mode-autonomy.md) · [exp_ledger.py](../scripts/exp_ledger.py) |
| `suhan-paper-writing v3.4` + `suhan-cvpr-fig v1.2` | 六条实验表格红队铁律预检、三类证据状态严格分层、纯 `booktabs` 渲染、零 CM 字体可选绘图、`module_registry` 与 Phase 0 事实表 | [writing-handoff-contract.md](writing-handoff-contract.md) · [exp_handoff.py](../scripts/exp_handoff.py) |
