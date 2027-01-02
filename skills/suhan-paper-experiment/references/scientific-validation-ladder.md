# 六阶段科学验证阶梯、实证模块故障诊断与 6 维基座兼容性诊断手册（`S0`–`S5`，`v1.4`）

> 本手册定义 `suhan-paper-experiment v1.4` 的核心科学方法论，确立 **「完整全量训练 + 完整全量消融优先（`experiment_mode: "full_train_first"`）→ 实证模块故障诊断（精准单点修病灶、保护健康部件）→ 顶会/顶刊录用线判定 → 未达标自动回上游调研 MD 挑选备选重训」** 闭环范式，强化 **真实性压倒效率铁律、开工前模块故障诊断矩阵（含判别力自检）、双视角痛点可视化预设与钩子预埋、双备份基座/模块选型、自研原创约束与数学逻辑自洽解释**，并系统性拦截顶会/顶刊实验中最常见的 **9 类实证失效模式**：① 单种子运气/假阳性、② 静默退化（总指标微升但非目标切片或历史正确样本受损）、③ 非对称超参过调（基线欠调而 `Ours` 精调）、④ 算力/参数/观测/调用预算不公、⑤ 数据或标签泄漏、⑥ 奖励劫持与指标造假、⑦ 基座-模块结构/优化不兼容、⑧ 照搬拼装/换基座套壳与伪原创、⑨ 拍脑袋误判模块故障（误拆健康部件）或拿失真效率捷径冒充完整痛点验证。模块故障诊断细则详参 [module-fault-diagnosis-protocol.md](module-fault-diagnosis-protocol.md)。

---

## 0. 双轨实验模式、真实性压倒效率与全量闭环原则（默认 `full_train_first`）

`exp_hub/experiment_charter.json`（`schema_version: "1.4"`，向后兼容 `1.0`/`1.1`/`1.2`/`1.3`）的 `experiment_mode` 与 `authenticity_vs_efficiency_policy` 字段共同决定 Stage 2 及全局验证底线：

| 模式枚举 | 定位 | 核心验证方式 | 适用场景 |
| :--- | :---: | :--- | :--- |
| **`full_train_first`**<br>**（v1.1–v1.4 默认值）** | **首选标准范式** | 每轮均将 **`基座 + 自研创新模块` 的完整全量训练与完整全量消融实验**（`S2_full_ablation`，`full_training: true`：`纯基座全量 → +模块 A 全量 → +模块 A+B 全量 → 完整 Ours 全量`，按需附全量 `placebo`/`scramble`）**彻底跑完后再分析结果与做顶会/顶刊评判** | **所有常规与主力科研实验**——杜绝“冻结基座+轻量头代理结果与全量端到端训练脱节”的假象，确保自研模块与基座在真实全量训练中完成深度耦合 |
| **`proxy_then_full`**<br>（显式可选降级） | 算力极紧时的预筛后备 | 仅在用户因 GPU 算力严重受限而**显式选择**时启用：先经 `S2_falsify`（冻结基座+轻量头或代表性 `val` 子集）执行低成本四对照证伪，过关后再进入 `S3`–`S5` 完整全量训练 | 单次全量训练耗时极长、必须先低成本淘汰明显无效设想的场景 |

> **v1.4 七条硬铁律（全面继承 v1.3 五条，新增实证诊断与真实性红线）**：
> 1. **双备份兜底约束**：`backbones[]` 必须登记主基座（`role: "primary"`）与**备选基座（`role: "backup"` + `fallback_trigger` 切换触发条件）**，并可附加 `secondary` / `cross_backbone` 跨基座验证；每个痛点（`painpoint_targets[]`）必须具备首选自研模块（`primary_method`）与源自上游 `suhan-paper-research` 调研 MD 的多套备选自研模块（`backup_methods[]`）；
> 2. **自研原创性铁律**：模块思想灵感可源自上游调研论文（`inspiration_from_survey` + `survey_md_ref`），但**结构、数学算子与基座耦合机制必须自己原创设计**（`design_origin: "self_designed_from_survey_idea" | "novel_from_scratch"` + `self_designed_architecture`）；`exp_ledger.py` 与 `exp_gate.py` 确定性拒绝 `design_origin == "direct_port_forbidden"`（抛出 `DIRECT_PORT_FORBIDDEN` 并触发 `VETO_INCREMENTAL_OR_DERIVATIVE`）；
> 3. **数学自洽 + 双视角痛点可视化预设与钩子预埋**：每个自研模块在开工前即须落盘 `math_formulation` + `math_plain_explanation`（面向用户 MD 中紧跟“大白话翻译这个公式：……”），并在 `painpoint_visualization_plan[]` 中同时规划 **`viz_perspective: "dataset_processing"`（数据集如何被模型一步步处理）** 与 **`viz_perspective: "progressive_improvement"`（数据集表现如何一步步变好）** 两大视角，提前在代码中埋好 `required_logging_hooks[]`；
> 4. **开工前「模块故障诊断矩阵」+ 实证根基诊断（零拍脑袋）**：训练前在契约 `module_diagnostic_matrix[]` 与规划稿 §5.4 逐部件预设故障症状、观察探针、**判别力自检（`identifiability_rule` + `disambiguates_from[]`）**与精准单点修复；跑完后严格以真实账本 `trial_id` 产出 `module_fault_diagnosis[]`（无探针仅标 `INCONCLUSIVE`），保护已证健康的部件、只修确诊病灶（详参 [module-fault-diagnosis-protocol.md](module-fault-diagnosis-protocol.md)）；
> 5. **真实性压倒效率铁律（`authenticity_vs_efficiency_policy`）**：`authenticity_overrides_efficiency` 恒为 `true`（设为 `false` 直接报 `AUTHENTICITY_POLICY_VIOLATION`）；任何早期提速妥协（缓存、局部池化、轻探针）必须透明登记在 `efficiency_compromises[]`，绝不替代完整真实数据与完整全量训练的最终痛点定论；
> 6. **`S1_sanity` 永远只是 `<5 min` 纯工程冒烟**：绝不可当作实验结果或替代完整全量训练；在 `full_train_first` 模式下，`S2_full_ablation` / `S3_compat` / `S4_full_multiseed` / `S5_ablation_stress` 若登记 `full_training: false`，`exp_ledger.py record/verify` 报 `FULL_TRAINING_REQUIRED`（退出码 `1`），`exp_gate.py check-compat` 报 `NON_FULL_TRAINING_RUN`；
> 7. **未达顶会/顶刊水平先单点修病灶、方案本体不足则自动回调研 MD 重开全量轮次**：若整轮完整全量训练 + 消融结束后，实证诊断锁定局部病灶则单点修复复验；若事后审稿判定方案本体尚未达到目标**顶会 / 顶刊**录用水平，则保留失败档案，调用 `exp_ledger.py queue-next` 回到上游 `suhan-paper-research` 调研 MD 文档（`survey_report_path` / `focus_brief_path`）挑选下一套备选创新模块（或当基座自身受限时切换备选基座），重新完成自研原创设计、数学/双视角可视化/故障诊断矩阵规划与事前审稿，开启下一轮完整全量训练。

---

## 1. 六阶段验证阶梯全景与硬退出门控（7 个合法阶段枚举）

账本与状态机严格使用以下 7 个阶段枚举（与 [experiment-ledger-entry.schema.json](../templates/experiment-ledger-entry.schema.json) 1:1 对齐，100% 兼容 `v1.0`/`v1.1`/`v1.2`/`v1.3`）：

| 阶段枚举 | `full_training` 约束 | 阶段目标 | 允许使用划分 | Git 洁净度约束 | 必须通过的硬退出门控 | 失败去向 |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| **`S0_baseline`** | `true`（默认） | 双备份与自研规划、故障诊断矩阵与真实性政策预设、灵魂三问事前审稿、契约锁、算力探测、主基座复现与 `val` 失败池取证 | `train` / `val`（**严禁触碰 `test`**） | 锁定不可变标签 `exp/stage0-baseline` | ① 规划稿通过 `exp_gate.py check-plan --strict-v14` 且事前评判为 `APPROVE_LAUNCH`（故障诊断矩阵、真实性策略、双视角可视化、灵魂三问、数学、双备份与非照搬全过）；② 复现基线落入官方容差内；③ `eval_manifest_sha256` 已锁；④ `val` 取证确认 `controllable_painpoint_pool` 真实非微不足道 | 主基座排障 `<= 2` 次失败 → 按 `fallback_trigger` 切换**备选基座**重建档；全部基座失败 → `ABORT_ESCALATE` |
| **`S1_sanity`** | `false`（纯工程冒烟） | `<5 min` 1–2 batch PyTorch 冒烟、DDP 梯度路由、显存安全、后置评测/仿真导入与诊断探针/双视角可视化钩子预检（**非实验结论**） | `train` / `val` 小批量 | 允许 `dirty: true`（调试期） | ① 耗时 `< 5 min`；② 显式形状/dtype/device 断言通过；③ Loss 有限且新模块参数梯度非零（且经 `DDP(module).forward()` 规约）；④ 单卡峰值显存 `<= safe_vram_ceiling_gb`；⑤ 后置评测/仿真导入与 `required_logging_hooks[]` / 诊断探针落盘预检通过 | 修复代码或环境缺陷（连续崩溃 `>= 3` → `ABORT_ESCALATE`） |
| **`S2_full_ablation`**<br>**（默认核心阶段）** | **`true`（强制）** | **完整全量训练与完整全量消融**（纯基座 → +Mod A → +Mod A+B → Full Ours，含可选全量 `placebo`/`scramble` 与可视化日志采集） | `train` / `val` 全量 | 建议干净提交（登记 `diff_patch_sha256`） | ① 每组核心变体均完成 `full_training: true` 完整全量训练后再分析；② `val` 主指标与痛点切片配对 Bootstrap 95% CI 下界 `> 0`；③ 非痛点切片回撤 `<= 0.5%` 相对值；④ 若跑了等参数 `placebo`/`scramble` 须全部过关；⑤ 0 NaN/OOM | `TUNE_HYPERPARAMS` / `DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE` / 调用 `queue-next` 回上游调研 MD 切换备选模块或备选基座（`PIVOT_CANDIDATE`）重开新一轮全量训练 |
| **`S2_falsify`**<br>（仅 `proxy_then_full` 可选） | 可为 `false`（受控代理） | 算力受限时的低成本最小证伪（冻结基座/轻量头或代理子集四对照） | `train` / `val`（代理或分层子集） | 建议干净提交 | ① 仅在 `experiment_mode == "proxy_then_full"` 启用；② 胜过基线与等参数 `placebo`；③ `scramble` 显著掉点；④ 非痛点无退化 | 证伪即淘汰或 `PIVOT_CANDIDATE` |
| **`S3_compat`** | **`true`（强制）** | 完整全量集成下的实证模块故障诊断（零拍脑袋）+ 6 维基座-模块兼容性诊断 + 双视角痛点可视化验证集初检 | `train` / `val` 全量 | 强烈推荐干净提交（分支 `exp/cand-*`） | ① 全量 `val` 胜过同基座纯基线（及对照）且全部早期 `efficiency_compromises[]` 已替换为高保真全量实现；② 实证模块诊断无未决 `FAULT_CONFIRMED`；③ 6 维兼容性诊断全部通过（`exp_gate.py check-compat` 返回 `0`）；④ 双视角痛点可视化初检呈现预期机理与改善趋势；⑤ 阶段审稿放行进入多随机种子 | 单点修病灶（`DIAGNOSE_COMPATIBILITY` / `REDESIGN_MODULE`）或 `TUNE_HYPERPARAMS` / `PIVOT_CANDIDATE` |
| **`S4_full_multiseed`** | **`true`（强制）** | 锁仓多随机种子完整全量验证与受控 `test` 解锁 | `train` / `val` + **受控解锁 `test`** | **`git.dirty == false` 硬门控** | ① 架构/超参已完全冻结；② 同基座纯基线与 `Ours` 同协议各跑 `>= min_seeds_full`（默认 `>= 3`，RL/具身 `>= 5`）；③ 配对 Bootstrap 95% CI 严格不含 0 且多数种子正向；④ 全局 `test_eval_count <= 2`；⑤ Holm-Bonferroni 与宏平均/留一稳健 | 不显著或静默退化 → `REDESIGN_MODULE` / `PIVOT_CANDIDATE`（严禁反复刷 `test`） |
| **`S5_ablation_stress`** | **`true`（强制）** | 顶会/顶刊级全量消融、压力/OOD、跨基座、≥6 SOTA 矩阵、痛点解决系列可视化 + 终审交接 | `val`（超参敏感性）+ `test`（锁定对比） | **`git.dirty == false` 硬门控** | ① 渐进或留一主消融零 `--` 空格；② 压力/OOD 表禁混中间子模块；③ `>= 6` 同协议 SOTA 基线按年份升序；④ 痛点可视化系列全部生成且 `painpoint_visualization_verified == true`；⑤ 事后审稿委员会（含灵魂三问）终审 `PASS` 且 `top_venue_readiness.ready_for_top_venue == true` → 冻结 `exp/ours-final` 并导出 `writing_handoff/` | 缺项补测或回退修补；若仍未达顶会/顶刊线则通过 `queue-next` 回上游调研 MD 选下一套备选重开全量轮次 |

---

## 2. 分阶段操作细则与反作弊护栏

### 2.1 `S0_baseline`：双备份立项、自研原创与故障诊断矩阵/双视角可视化规划、不可变评测锁与 `val` 失败池离线取证

1. **人机双文件立项与开工前 `v1.4` 质检**：
   - 先落盘机读契约 `exp_hub/experiment_charter.json`（`schema_version: "1.4"`，含 `experiment_mode`、`upstream_research.survey_report_path`、主/备 `backbones[]`、逐痛点自研原创 `design_origin`/`inspiration_from_survey`/`self_designed_architecture`/`math_formulation`/`math_plain_explanation`、双视角 `painpoint_visualization_plan[]`（`viz_perspective` + `required_logging_hooks[]`）、**`module_diagnostic_matrix[]`**、**`authenticity_vs_efficiency_policy`**、`combination_plan` 与含审稿人灵魂三问的 `pre_experiment_review`），并按 [experiment-plan-template.md](../templates/experiment-plan-template.md) 撰写大白话规划稿 `experiment_plan_v1.xxxx.md`；
   - 运行 `exp_gate.py check-plan --plan <md_path> --charter <charter.json> --mode full_train_first --strict-v14 --json` 确认 0 长 JSON 倾倒、0 内部黑话泄漏、四段式结构、双备份基座、自研原创边界、数学+大白话翻译、双视角痛点可视化与钩子、事前模块故障诊断矩阵与判别力自检、真实性压倒效率红线、调研 MD 备选回捞闭环与审稿人灵魂三问全部通过，用户拍板后再启动实验。
2. **评测锁（`eval_manifest_sha256`）**：在首次运行前，把官方评测脚本、指标计算模块、`val`/`test` 划分清单与数据集索引文件全部输入 `exp_ledger.py hash-manifest`，将输出的 64 位 SHA-256 写入 `experiment_charter.json`。后续所有试次自动比对哈希——任何私自改动立即触发 `VETO_INTEGRITY`。
3. **基线失败池离线取证（Empirical Baseline Forensics）**：
   - 使用 `exp_stats.py forensics` 逐样本拆解基线在 `val` 上的原始预测记录，严格分离三类错误：
     - `protocol_unreachable`：物理边界、几何自由度、评测阈值锁死的硬不可达样本（**严禁**宣称为模型缺少某模块所致）；
     - `code_bug`：数据加载、坐标系转换、后处理等工程缺陷（应直接修 Bug 并对基线同步生效，**严禁**留给基线而只给 `Ours` 修）；
     - `controllable_painpoint_pool`：模型在真正可控决策时刻犯错且理论可挽回的样本集合，锁定其 `sample_id` 构成 `painpoint_slice`，据实记录诚实理论提升上界（`controllable_upper_bound`）。
4. **测试集隔离铁律**：在 `S0`–`S3` 阶段，任何阈值标定、门控训练、损失权重搜索、数据增强选型、超参扫描与失败案例分析，**必须 100% 在 `train`/`val` 完成**。

### 2.2 `S1_sanity`：`<5 min` 纯工程冒烟四项必检（v1.2–v1.4 加固）

每次提交新自研模块代码或修改基座集成钩子后，在启动多小时全量训练（`S2_full_ablation`）或可选代理（`S2_falsify`）前，必须先通过 `S1_sanity`（`<5 min`，`full_training: false`）：
1. **前向/反向数值与张量契约检查**：跑 1–2 个真实或同分布 batch（`sanity_max_steps <= 20`），显式断言关键张量形状、`dtype` 与 `device`，验证输出不含 `NaN`/`Inf`、损失有限、且新模块所有可训练参数的 `grad.norm() > 0`（`dead_param_ratio == 0`），单卡实测 `peak_vram_gb <= safe_vram_ceiling_gb`（单卡总显存扣除 `3.0 GiB`）。
2. **多卡 DDP 前向梯度规约必检**：凡在多卡分布式训练下附加可训练模块/头，必须验证其经由 `DDP(module)(...)` 走 `forward()` 参与梯度规约（**严禁**在训练步中用 `_unwrap` / `.module` 直接调用绕过 DDP 通信钩子导致各卡参数静默失同步）。
3. **分布式启动与持久化环境必检**：`--system-site-packages` 虚拟环境统一使用 `python -m torch.distributed.run` 启动（防止调用到系统级错误 `torchrun`），且长期虚拟环境建于用户持久化共享盘规范目录并固定 `constraints.txt`。
4. **后置评测、仿真、诊断探针与可视化钩子导入预检**：在 `S1_sanity` 内同步验证评测脚本、仿真环境、§5.4 预埋诊断探针以及 `required_logging_hooks[]` 双视角可视化保存钩子的全部模块可正常 `import` 并跑通最小样本落盘，彻底杜绝“跑完 15 小时全量训练后在评测/画图一步因缺包崩断或漏存特征”的惨剧。
- **明确边界**：`S1_sanity` 仅证明“代码与全链路环境能跑通且不会立刻炸卡”，其输出的 loss/指标**严禁**写入结果对比表或用作模块有效证据。

### 2.3 `S2_full_ablation`（默认完整全量训练与全量消融）与上游调研 MD 回捞闭环

#### A. 默认路径：`S2_full_ablation`（`experiment_mode: "full_train_first"`, `full_training: true`）
在完整训练集与基座标准完整训练配方下，**必须把本轮「基座 + 自研创新模块」的完整全量训练与完整全量消融全部跑完后再进行结果分析**：

| `trial_role` | 实验分组 | `full_training` | 核心验证目的与通过判据 |
| :--- | :--- | :---: | :--- |
| **`baseline`** | 同基座纯基线（`Pure Backbone`） | **`true`** | 完整全量训练下的真实起跑线锚点（同时彻底剥离基座代差混淆） |
| **`ablation`** | `+ 自研模块 A`、`+ 自研模块 A + 模块 B` 等逐模块全量消融 | **`true`** | 逐一核实每个自研模块在完整全量训练中对对应痛点的真实净增量；痛点切片配对 Bootstrap 95% CI 下界 `> 0`，非痛点切片回撤 `<= 0.5%` 相对值 |
| **`candidate`** | 完整组合方案（`Full Ours`） | **`true`** | 证明所有入选自研模块在完整全量训练中协同增益且无明显互斗，同步导出痛点可视化原始日志 |
| **`placebo`**<br>（强烈推荐全量跑） | **等参数/等 FLOPs 简单对照**（同参数量普通 MLP/Conv/线性层替换自研模块，跑完整全量训练） | **`true`** | 排除“仅仅因为多加了参数或计算量而涨分”的假有效；若已登记 `placebo`，`candidate` 必须胜过它，否则触发 `VETO_PLACEBO_FAIL` |
| **`scramble`**<br>（强烈推荐） | **关键机制置乱消融**（打乱或置零自研模块宣称依赖的关键信号，保持参数量不变） | **`true`** | 证明提分确实来自所宣称的数学机理；若置乱后不掉点则触发机制证伪 |

#### B. 全量闭环与上游调研 MD 自动回捞协议
- 当本轮完整全量训练与全量消融全部结束后，先汇总分析并进入审稿人评判：
  - **达到目标顶会 / 顶刊录用线** → 推进至 `S3`–`S5` 补齐全部证据并 `PASS` 交接写作；
  - **未达到目标顶会 / 顶刊录用线** → 先排除超参/适配问题；若方案本体增益不足或被证伪，完整记录本轮全量教训，执行：
    ```bash
    python3 scripts/exp_ledger.py queue-next \
      --hub <exp_workspace>/exp_hub --mark-current pivoted --json
    ```
    依据返回的下一排队候选、`backup_backbones[]`、`upstream_survey_sources`（`survey_report_path` / `focus_brief_path` / `papers_json_path`）与 `next_step_guidance`，**回到上游 `suhan-paper-research` 调研 MD 文档挑选下一套备选创新模块（若诊断瓶颈在基座自身则切换 `role: "backup"` 的备选基座）** → 重新完成自研原创设计、数学公式+大白话翻译、痛点可视化规划与阶段 A 灵魂三问事前审稿 → 回到干净基座分支重开新一轮完整全量训练与全量消融。

#### C. 可选降级路径：`S2_falsify`（仅当 `experiment_mode: "proxy_then_full"`）
仅当用户因显卡算力极度紧张而显式选择 `proxy_then_full` 时启用：在冻结基座+轻量头或代表性 `val` 子集上登记 `baseline` / `placebo` / `candidate` / `scramble` 四对照快速淘汰无效方案，过关后仍须进入 `S3_compat`–`S5_ablation_stress` 完整全量训练与验证。

### 2.4 `S3_compat`：完整全量集成下的 6 维基座-模块兼容性诊断协议

大量论文模块在原任务有效，但接入另一基座时会发生隐性失效（如被残差连接绕过、破坏预训练特征流形或引发梯度灾难）。`S3_compat` 要求在完整全量训练（`full_training: true`）模型上实测 `compat_signals` 并通过 `exp_gate.py check-compat` 全部 6 项检验：

| # | 诊断维度 | 量化指标与采集方式 | 合格阈值 / 参考区 | 典型不兼容病灶与定向修复处方（`DIAGNOSE_COMPATIBILITY`） |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **特征接口对齐（Feature Alignment）** | 注入点模块输出与基座残差流 L2 范数比 `feat_norm_ratio = ‖h_mod‖ / ‖h_bb‖`、余弦/CKA 漂移、特征有效秩/方差塌缩检测 | 初始阶段 `feat_norm_ratio ∈ [0.05, 1.5]`；训练中无特征方差塌缩（`std > 1e-3`）或范数爆炸（`< 10×`） | 范数失配/破坏预训练流形 → 在模块入口/出口加入 **Pre-Norm（LayerNorm/RMSNorm）** 与 **零初始化可学习残差门控（Zero-Init / LayerScale `γ=1e-3`）** |
| **2** | **梯度流与尺度平衡（Gradient Balance）** | 早/中/晚训练步采集 `grad_ratio = ‖∇_mod‖ / ‖∇_bb‖`、零梯度参数占比 `dead_param_ratio`、若含辅助损失则测 `cos(∇_main, ∇_aux)` | `grad_ratio ∈ [1e-2, 1e2]`；`dead_param_ratio < 0.05`；主辅损失梯度无持续强负冲突（`cos > -0.3`） | 新模块梯度过小/过大 → 对新模块启用**分层学习率（如基座 `0.1×`、新模块 `1×`）+ 独立 Warmup + `clip_grad_norm_`**；梯度冲突 → 调小辅损失权重、改用 stop-gradient 隔离或两阶段解耦训练 |
| **3** | **推理旁路 / 死门控检验（Bypass / Dead-Gate Test）** | 在已收敛 `candidate` 权重上跑一次 `trial_role: "bypass"` 评测：推理期将新模块输出强制置零/恒等直通，计算 `delta_bypass = metric(candidate) - metric(bypass)`（按指标方向统一为正向收益） | **`delta_bypass > 0`** 且占总收益主要比例（如 `>= 40%` 相对 `candidate - baseline`） | `delta_bypass ≈ 0` 说明基座学会将残差门控压成 0（模块成摆设，涨点仅来自额外迭代或随机扰动）→ 需改用信息瓶颈/显式路由或重设计接入层位（`REDESIGN_MODULE`） |
| **4** | **优化稳定性（Optimization Stability）** | 全程 `nan_inf_count`、Loss 尖峰次数（单步跳升 `> 3×` 滑窗均值）、梯度裁剪饱和率、同调度器下收敛步数比 | `nan_inf_count == 0`；无持续发散或震荡不收敛 | 数值震荡/NaN → 检查 BF16/FP16 混合精度下 `softmax`/`log`/`norm` 的 `float32` 升精度保护、降低 LR 或加 Warmup、启用 `exp_exec.py wrap-cmd --nan-abort` |
| **5** | **痛点归因与净救回（Painpoint Attribution & Net Rescue）** | 调用 `exp_stats.py forensics` 在 `val` 上统计 `fixed`（基线错→候选对）、`broken`（基线对→候选错）与 `net_rescue = fixed - broken`，并核查目标 `painpoint_slice` 贡献占比与痛点可视化初检 | **`net_rescue > 0`**；目标 `painpoint_slice` 呈正向净救回；非目标切片无显著回撤 | 总分持平或 `broken >= fixed`（拆东墙补西墙/多步覆盖反转）→ 增加置信度门控或条件触发机制，仅在不确定/痛点状态激活模块 |
| **6** | **系统与硬件帕累托兼容（Systems & Hardware）** | 同 GPU、同精度、同 batch size 实测 `peak_vram_gb`、`params_m`、`flops_g`、`latency_p50_ms`、`latency_p95_ms` | `peak_vram_gb <= safe_vram_ceiling_gb`（单卡总显存 `- 3 GiB`）；延迟/参数增幅在契约帕累托容忍范围内 | VRAM 超限 → 梯度检查点、降微批+梯度累积或压缩中间通道维度；延迟超标 → 用轻量线性/局部注意力替代重型模块或切换备选（`PIVOT_CANDIDATE`） |

- **对称调参公平原则（反非对称过调）**：若对 `Ours` 调整了学习率、优化器或训练轮数，必须如实登记 `tune_trials`（每候选硬上限 `max_tune_trials_per_candidate = 6`），并确认基线采用的是官方已调优配方或享有同等验证集调参预算，绝不允许“用欠调基线衬托精调 `Ours`”。

---

## 3. 统计显著性、防 p-Hacking 与多随机种子规范（`S4_full_multiseed`）

遵循 Agarwal 等人（NeurIPS 2021 *RLiable*）、Bouthillier 等人（ML 基准方差研究）与 NeurIPS 可复现性清单，并全部通过纯标准库 [exp_stats.py](../scripts/exp_stats.py) 离线复算：

1. **最低随机种子数**：
   - 标准视觉/NLP/监督学习：`min_seeds_full >= 3`（如 `[42, 1337, 2025]`）；
   - 强化学习、具身智能（VLN/VLA/操作）、小样本或高方差任务：推荐 `>= 5` 个随机种子；
   - 同基座纯基线与 `Ours` 必须使用**同一套种子列表、同一套硬件、同一套数据划分与同一套训练/推理预算**，且全部满足 `full_training: true` 与 `git.dirty == false`。
2. **报告指标与检验方法**：
   - 聚合统计（`exp_stats.py aggregate`）：同时报告 `mean ± std`、`median`、`IQR` 与 **IQM（Interquartile Mean，四分位均值）**。
   - 配对对比（`exp_stats.py compare`）：
     - 首选 **配对分层 Bootstrap 95% 置信区间**（固定 `--seed 42`，`--resamples 10000`）与 Phipson-Smyth 双侧 p 值：要求 `(Ours - Baseline)` 的 95% CI 严格不包含 0；
     - 同步提供 **Wilcoxon 符号秩检验**与 **Welch t 检验**以及效应量（Cohen's `d` / Cliff's `δ`）；
     - 若基线指标为 `0`，严格禁止除零（`rel_gain` 置 `null` 并输出告警，仅汇报绝对差值 `abs_gain`）。
   - 多重假设检验校正（`exp_stats.py holm`）：凡同时在多个指标、多个数据集或多个候选方案上做检验，必须对原始 p 值序列执行 **Holm-Bonferroni 步降校正**。
3. **防隐式测试集 p-Hacking（Hold-Out Test Seal）**：
   - 任何设计迭代、消融初筛、超参敏感性曲线（`sensitivity_curve`）一律仅在 `val` 上进行；
   - 全局 `test` 集评测次数硬封顶为 `max_test_evals = 2`（`goal_state.json` 的 `counters.test_evals` 自动累加）；若首次 `test` 失败后发生 `PIVOT_CANDIDATE` 并解锁第二次 `test`，两次结果均须如实留档于 `EXPERIMENT-AUDIT.md` 并施加 Holm-Bonferroni 校正。

---

## 4. `S5_ablation_stress`：顶会与顶刊完整证据矩阵 + 痛点解决系列可视化底线

通过 `S4_full_multiseed` 后，在提交事后终审委员会前补齐以下 **6 类完整全量实测与可视化证据**（具体排版与红队规则见 [writing-handoff-contract.md](writing-handoff-contract.md)）：
1. **主全量消融矩阵**：渐进叠加（`Pure Backbone → +A → +A+B → Full Ours`）或留一法（`w/o A`、`w/o B`），每个自研模块独立完整全量验证；若结合表征模块与 RL/GRPO 后训练，必做 **2×2 交叉消融** 剥离各自独立增益；
2. **反安慰剂与同预算对照**：全量等参数 `-Ctrl`、关键信号 `scramble`、同推理预算下无触发/总触发/随机触发 vs. 学习门控（按任务适用项）；
3. **公平 SOTA 主对比矩阵**：不少于 **6 个同协议 SOTA 基线**（严格隔离官方论文报告值 vs. 本地同协议复现值、顶会/顶刊正式版 vs. 预印本）；
4. **压力 / OOD / 跨基座泛化矩阵**：仅对比完整 `Ours` 与外部基线（**严禁混入中间消融子模块**），若契约配置了 `backbones[]` 副基座/跨基座，在此汇总跨基座验证成绩，并补充宏平均与留一场景敏感性；
5. **同硬件效率与帕累托实测矩阵**：在同一 GPU、同一精度与同一 batch size 下实测 `Params`、`FLOPs`、`Peak VRAM`、`P50/P95 Latency` 与 `GPU-hours`；
6. **双视角痛点解决系列可视化证据矩阵（v1.4 必交）**：按 `painpoint_visualization_plan[]` 同时产出 **视角 A（`dataset_processing`：数据集如何被模型一步步处理**——特征提纯/噪声抑制、注意力聚焦、门控激活热图、潜空间迁移）与 **视角 B（`progressive_improvement`：数据集表现如何一步步变好**——完整全量消融阶梯跃升、逐样本净救回流转、分桶误差收缩 ECDF、典型难例逐步救回对比 + 1 例真实残余失败案例），并确保由预埋 `required_logging_hooks[]` 原生采集，供阶段 B 审稿委员会核验 `painpoint_visualization_verified: true` 并自动透传至 `writing_handoff/figure_blueprints.json`。
