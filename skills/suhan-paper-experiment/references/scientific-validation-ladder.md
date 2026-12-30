# 六阶段科学验证阶梯与 6 维骨干兼容性诊断手册（`S0`–`S5`）

> 本手册定义 `suhan-paper-experiment v1.0` 的核心科学方法论，旨在彻底拦截顶会实验中最常见的 **7 类实证失效模式**：① 单种子运气/假阳性、② 静默退化（总指标微升但非目标切片或历史正确样本受损）、③ 非对称超参过调（基线欠调而 `Ours` 精调）、④ 算力/参数/观测/调用预算不公、⑤ 数据或标签泄漏、⑥ 奖励劫持与指标造假、⑦ 骨干-模块结构/优化不兼容。

---

## 1. 六阶段验证阶梯全景与硬退出门控

账本与状态机严格使用以下 6 个阶段枚举（与 [experiment-ledger-entry.schema.json](../templates/experiment-ledger-entry.schema.json) 1:1 对齐）：

| 阶段枚举 | 阶段目标 | 允许使用划分 | Git 洁净度约束 | 必须通过的硬退出门控 | 失败去向 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`S0_baseline`** | 契约锁、算力探测、基线复现与失败池取证 | `train` / `val`（**严禁触碰 `test`**） | 锁定不可变标签 `exp/stage0-baseline` | ① 复现基线在官方报告容差内；② `eval_manifest_sha256` 已锁；③ `val` 离线取证确认 `controllable_painpoint_pool` 真实非微不足道；④ 硬件安全水位已登记 | 排障 `<= 2` 次仍失败 → `ABORT_ESCALATE` |
| **`S1_sanity`** | 1–2 batch PyTorch 冒烟、形状/梯度与显存安全 | `train` / `val` 小批量 | 允许 `dirty: true`（调试期） | ① 耗时 `< 5 min`；② 显式形状/dtype/device 断言通过；③ Loss 有限且新模块参数梯度非零；④ 峰值显存 `<= safe_vram_ceiling_gb` | 修复代码缺陷（连续崩溃 `>= 3` → `ABORT_ESCALATE`） |
| **`S2_falsify`** | 低成本最小证伪（先证伪、后重训） | `train` / `val`（代理或分层子集） | 建议干净提交（登记 `diff_patch_sha256`） | ① `val` 痛点切片配对 Bootstrap 95% CI 下界 `> 0`；② 胜过等参数廉价 `placebo`；③ 关键信号 `scramble` 消融显著掉点；④ 非痛点对照切片回撤 `<= 0.5%` 相对值；⑤ 0 NaN/OOM | `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` |
| **`S3_compat`** | 完整骨干受控集成与 6 维兼容性诊断 | `train` / `val` 全量 | 强烈推荐干净提交（分支 `exp/cand-*`） | ① 全量 `val` 胜过复现基线与 `placebo`；② 6 维兼容性诊断全部通过（`exp_gate.py check-compat` 返回 `0`）；③ 审稿人委员会中期审阅放行进入全量多种子 | `TUNE_HYPERPARAMS` / `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / `PIVOT_CANDIDATE` |
| **`S4_full_multiseed`** | 全量多种子统计检验与受控 `test` 解锁 | `train` / `val` + **受控解锁 `test`** | **`git.dirty == false` 硬门控** | ① 架构/超参已完全冻结；② 基线与 `Ours` 同协议各跑 `>= min_seeds_full`（默认 `>= 3`，RL/具身 `>= 5`）；③ 配对 Bootstrap 95% CI 严格不含 0 且多数种子一致正向；④ 全局 `test_eval_count <= 2`；⑤ Holm-Bonferroni 与宏平均/留一稳健 | 不显著或静默退化 → `REDESIGN_MODULE` / `PIVOT_CANDIDATE`（记入审计账本，严禁重复刷 `test`） |
| **`S5_ablation_stress`** | 顶会级消融、压力/OOD 与 ≥6 SOTA 矩阵 | `val`（超参敏感性）+ `test`（锁定对比） | **`git.dirty == false` 硬门控** | ① 渐进或留一主消融零 `--` 空格；② 压力/OOD 表禁混中间子模块；③ `>= 6` 同协议 SOTA 基线按年份升序；④ 审稿人委员会终审 `PASS`（0 硬否决）→ 冻结 `exp/ours-final` 并导出 `writing_handoff/` | 缺项补测或回退修补；硬否决未消则禁出交接包 |

---

## 2. 分阶段操作细则与反作弊护栏

### 2.1 `S0_baseline`：不可变评测锁与 `val` 失败池离线取证

1. **评测锁（`eval_manifest_sha256`）**：在首次运行前，把官方评测脚本、指标计算模块、`val`/`test` 划分清单与数据集索引文件全部输入 `exp_ledger.py hash-manifest`，将输出的 64 位 SHA-256 写入 `experiment_charter.json`。后续所有试次（`record`、`verify`、`evaluate-review`、`export`）自动比对当前文件哈希——任何对评测逻辑或划分的私自修改立即触发 `VETO_INTEGRITY`。
2. **基线失败池离线取证（继承 `suhan-paper-research` 红队方法论）**：
   - 使用 `exp_stats.py forensics` 逐样本拆解基线在 `val` 上的原始预测记录（`records_*.jsonl`），严格分离三类错误：
     - `protocol_unreachable`：物理边界、几何自由度、评测阈值锁死的硬不可达样本（**严禁**宣称为模型缺少某模块所致）；
     - `code_bug`：数据加载、坐标系转换、后处理等工程缺陷（应直接修 Bug 并对基线同步生效，**严禁**留给基线而只给 `Ours` 修）；
     - `controllable_painpoint_pool`：模型在真正可控决策时刻犯错且理论可挽回的样本集合，锁定其 `sample_id` 构成 `painpoint_slice`，并据实记录诚实理论提升上界（`controllable_upper_bound`）。
3. **测试集隔离铁律**：在 `S0`–`S3` 阶段，任何阈值标定、门控训练、损失权重搜索、数据增强选型、超参扫描与失败案例分析，**必须 100% 在 `train`/`val` 完成**。

### 2.2 `S1_sanity`：强制冒烟门控（防无意义排队与显存踩雷）

每次提交新模块代码或修改骨干集成钩子后，在启动 `S2+` 前必须通过 `S1_sanity`（`<5 min`）：
- **前向/反向数值检查**：跑 1–2 个真实或同分布 batch（`sanity_max_steps <= 20`），验证输出不含 `NaN`/`Inf`、损失有限、且新模块所有可训练参数的 `grad.norm() > 0`（捕获断图/未接入计算图/`detach()` 误用）。
- **张量契约检查**：显式断言关键张量形状 `(B, T, C)` / `(B, C, H, W)`、`dtype` 与 `device`，杜绝静默广播导致的静默错误。
- **单卡安全显存检查**：实测 `peak_vram_gb <= safe_vram_ceiling_gb`（单卡总显存扣除 `vram_safety_margin_gb = 3.0 GiB`）。多卡训练时以**单卡峰值**而非总显存池判别。

### 2.3 `S2_falsify`：四对照最小证伪（防安慰剂与伪机理）

在冻结骨干+轻量头（或短周期/含 `painpoint_slice` + 非痛点对照切片的 `val` 代理集）上，**必须同时登记以下 4 类 `trial_role`**：

| `trial_role` | 设计目的 | 必须满足的判据 |
| :--- | :--- | :--- |
| **`baseline`** | 同代理协议下的未改动骨干基准 | 作为配对差值锚点 |
| **`placebo`** | **等参数/等 FLOPs 廉价基线**（如普通 MLP、1×1 Conv、线性投影或简单移动平滑，参数量与 FLOPs 匹配候选模块 ±5%） | 若 `candidate` 无法胜过 `placebo`，说明收益仅来自容量扩增或额外计算，触发 `VETO_PLACEBO_FAIL` |
| **`candidate`** | 待验证的自研创新模块 | `painpoint_slice` 配对 Bootstrap 95% CI 下界 `> 0`，且胜过 `baseline` 与 `placebo`；非痛点对照切片回撤 `<= 0.5%` 相对值 |
| **`scramble`** | **关键机制置乱消融**（对创新模块宣称依赖的核心输入、时序/空间对齐、动力学预测或门控信号进行随机置换或置零，保持参数量不变） | 相对 `candidate` 必须出现可观测显著掉点；若置乱后性能不降反升或持平，证明收益并非来自所宣称机理，直接证伪！ |

### 2.4 `S3_compat`：6 维骨干-模块兼容性诊断协议（核心核心防线）

大量顶会论文模块在原论文有效，但直接拼接到另一骨干时会发生隐性失效（如被残差连接绕过、破坏预训练特征流形或引发梯度灾难）。`S3_compat` 要求在 `compat_signals` 中实测并经 `exp_gate.py check-compat` 校验全部 6 项指标：

| # | 诊断维度 | 量化指标与采集方式 | 合格阈值 / 参考区 | 典型不兼容病灶与定向修复处方（`DIAGNOSE_COMPATIBILITY`） |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **特征接口对齐（Feature Alignment）** | 注入点模块输出与骨干残差流 L2 范数比 `feat_norm_ratio = ‖h_mod‖ / ‖h_bb‖`、余弦/CKA 漂移、特征有效秩/方差塌缩检测 | 初始阶段 `feat_norm_ratio ∈ [0.05, 1.5]`；训练中无特征方差塌缩（`std > 1e-3`）或范数爆炸（`< 10×`） | 范数失配/破坏预训练流形 → 在模块入口/出口加入 **Pre-Norm（LayerNorm/RMSNorm）** 与 **零初始化可学习残差门控（Zero-Init / LayerScale `γ=1e-3`）** |
| **2** | **梯度流与尺度平衡（Gradient Balance）** | 早/中/晚训练步采集 `grad_ratio = ‖∇_mod‖ / ‖∇_bb‖`、零梯度参数占比 `dead_param_ratio`、若含辅助损失则测 `cos(∇_main, ∇_aux)` | `grad_ratio ∈ [1e-2, 1e2]`；`dead_param_ratio < 0.05`；主辅损失梯度无持续强负冲突（`cos > -0.3`） | 新模块梯度过小/过大 → 对新模块启用**分层学习率（如骨干 `0.1×`、新模块 `1×`）+ 独立 Warmup + `clip_grad_norm_`**；梯度冲突 → 调小辅损失权重、改用 stop-gradient 隔离或两阶段解耦训练 |
| **3** | **推理旁路 / 死门控检验（Bypass / Dead-Gate Test）** | 在已收敛 `candidate` 权重上跑一次 `trial_role: "bypass"` 评测：推理期将新模块输出强制置零/恒等直通，计算 `delta_bypass = metric(candidate) - metric(bypass)`（按指标方向统一为正向收益） | **`delta_bypass > 0`** 且占总收益主要比例（如 `>= 40%` 相对 `candidate - baseline`） | `delta_bypass ≈ 0` 说明骨干学会将残差门控压成 0（模块成摆设，涨点仅来自额外迭代或随机扰动）→ 需改用信息瓶颈/显式路由或重设计接入层位（`REDESIGN_MODULE`） |
| **4** | **优化稳定性（Optimization Stability）** | 全程 `nan_inf_count`、Loss 尖峰次数（单步跳升 `> 3×` 滑窗均值）、梯度裁剪饱和率、同调度器下收敛步数比 | `nan_inf_count == 0`；无持续发散或震荡不收敛 | 数值震荡/NaN → 检查 BF16/FP16 混合精度下 `softmax`/`log`/`norm` 的 `float32` 升精度保护、降低 LR 或加 Warmup、启用 `exp_exec.py wrap-cmd --nan-abort` |
| **5** | **痛点归因与净救回（Painpoint Attribution & Net Rescue）** | 调用 `exp_stats.py forensics` 在 `val` 上统计 `fixed`（基线错→候选对）、`broken`（基线对→候选错）与 `net_rescue = fixed - broken`，并核查目标 `painpoint_slice` 贡献占比 | **`net_rescue > 0`**；目标 `painpoint_slice` 呈正向净救回；非目标切片无显著回撤 | 总分持平或 `broken >= fixed`（拆东墙补西墙/多步覆盖反转）→ 增加置信度门控或条件触发机制，仅在不确定/痛点状态激活模块 |
| **6** | **系统与硬件帕累托兼容（Systems & Hardware）** | 同 GPU、同精度、同 batch size 实测 `peak_vram_gb`、`params_m`、`flops_g`、`latency_p50_ms`、`latency_p95_ms` | `peak_vram_gb <= safe_vram_ceiling_gb`（单卡总显存 `- 3 GiB`）；延迟/参数增幅在契约帕累托容忍范围内 | VRAM 超限 → 梯度检查点、降微批+梯度累积或压缩中间通道维度；延迟超标 → 用轻量线性/局部注意力替代重型模块或 `PIVOT_CANDIDATE` |

- **对称调参公平原则（反非对称过调）**：若对 `Ours` 调整了学习率、优化器或训练轮数，必须如实登记 `tune_trials`（每候选硬上限 `max_tune_trials_per_candidate = 6`），并确认基线采用的是官方已调优配方或享有同等验证集调参预算，绝不允许“用欠调基线衬托精调 `Ours`”。

---

## 3. 统计显著性、防 p-Hacking 与多随机种子规范（`S4_full_multiseed`）

遵循 Agarwal 等人（NeurIPS 2021 *RLiable*）、Bouthillier 等人（ML 基准方差研究）与 NeurIPS 可复现性清单，并全部通过纯标准库 [exp_stats.py](../scripts/exp_stats.py) 离线复算：

1. **最低随机种子数**：
   - 标准视觉/NLP/监督学习：`min_seeds_full >= 3`（如 `[42, 1337, 2025]`）；
   - 强化学习、具身智能（VLN/VLA/操作）、小样本或高方差任务：推荐 `>= 5` 个随机种子；
   - 复现基线与 `Ours` 必须使用**同一套种子列表、同一套硬件、同一套数据划分与同一套推理预算**。
2. **报告指标与检验方法**：
   - 聚合统计（`exp_stats.py aggregate`）：同时报告 `mean ± std`、`median`、`IQR` 与 **IQM（Interquartile Mean，四分位均值，适用于多任务/多场景基准防离群值拉偏）**。
   - 配对对比（`exp_stats.py compare`）：
     - 首选 **配对分层 Bootstrap 95% 置信区间**（固定 `--seed 42`，`--resamples 10000`）与 Phipson-Smyth 双侧 p 值：要求 `(Ours - Baseline)` 的 95% CI 严格不包含 0；
     - 同步提供 **Wilcoxon 符号秩检验**（`n <= 20` 无并列采用精确动态规划，否则带连续性与并列校正正态近似）与 **Welch t 检验**（Welch-Satterthwaite 自由度 + 精确不完全 Beta 函数）以及效应量（Cohen's `d` / Cliff's `δ`）；
     - 若基线指标为 `0`，严格禁止除零（`rel_gain` 置 `null` 并输出告警，仅汇报绝对差值 `abs_gain`）。
   - 多重假设检验校正（`exp_stats.py holm`）：凡同时在多个指标、多个数据集或多个候选方案上做检验，必须对原始 p 值序列执行 **Holm-Bonferroni 步降校正**。
3. **防隐式测试集 p-Hacking（Hold-Out Test Seal）**：
   - 任何设计迭代、消融初筛、超参敏感性曲线（`sensitivity_curve`）一律仅在 `val` 上进行；
   - 全局 `test` 集评测次数硬封顶为 `max_test_evals = 2`（`goal_state.json` 的 `counters.test_evals` 自动累加）；若首次 `test` 失败后发生 `PIVOT_CANDIDATE` 并解锁第二次 `test`，两次结果均须如实留档于 `EXPERIMENT-AUDIT.md` 并施加 Holm-Bonferroni 校正，严禁事后抹除失败记录。

---

## 4. `S5_ablation_stress`：顶会完整证据矩阵底线

通过 `S4_full_multiseed` 后，在提交终审委员会前补齐以下 5 类实测矩阵（具体排版与红队规则见 [writing-handoff-contract.md](writing-handoff-contract.md)）：
1. **主消融矩阵**：渐进叠加（`Baseline → +A → +A+B → Full`）或留一法（`w/o A`、`w/o B`），每个模块独立验证；若结合表征模块与 RL/GRPO 后训练，必做 **2×2 交叉消融** 剥离各自独立增益；
2. **反安慰剂与同预算对照**：等参数 `-Ctrl`、关键信号 `scramble`、同推理预算下无触发/总触发/随机触发 vs. 学习门控（按任务适用项）；
3. **公平 SOTA 主对比矩阵**：不少于 **6 个同协议 SOTA 基线**（严格隔离官方论文报告值 vs. 本地同协议复现值、顶会正式版 vs. 预印本）；
4. **压力 / OOD / 分难度与分场景稳健矩阵**：仅对比完整 `Ours` 与外部基线（**严禁混入中间消融子模块**），补充宏平均与留一场景敏感性；
5. **同硬件效率与帕累托实测矩阵**：在同一 GPU、同一精度与同一 batch size 下实测 `Params`、`FLOPs`、`Peak VRAM`、`P50/P95 Latency` 与 `GPU-hours`（严禁把异构设备耗时直接相加）。
