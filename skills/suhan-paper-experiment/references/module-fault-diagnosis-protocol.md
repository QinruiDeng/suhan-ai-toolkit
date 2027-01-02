# 基于实证结果的模块故障诊断、真实性优先与双视角可视化手册（`v1.4`）

> 本手册沉淀自真实顶会科研实验中“靠实测探针精准定位模块病灶、保护健康部件、拒绝拍脑袋重做”的一线实证方法论，作为 `suhan-paper-experiment v1.4` 的核心实证诊断规范，面向全领域（视觉、NLP、多模态、世界模型、具身智能/VLN、3D、时序与强化学习）通用落地。本手册与 [experiment-charter.schema.json](../templates/experiment-charter.schema.json)、[review-verdict.schema.json](../templates/review-verdict.schema.json)、[exp_ledger.py](../scripts/exp_ledger.py)、[exp_gate.py](../scripts/exp_gate.py) 及 [exp_handoff.py](../scripts/exp_handoff.py) 保持 1:1 确定性字段对齐。

---

## §1 实证根基铁律（Evidence-First Iron Rule：无实测数据绝不下模块结论）

在复杂多模块科研实验（如“基座 + 候选生成 + 特征编码/池化 + 自研创新算子 + 决策/门控头”）中，跑完一轮发现总分未达预期是最常见的局面。**最致命的科研失误不是“模型暂时没涨点”，而是“不看探针数据、仅靠主观猜想或肉眼读代码，拍脑袋断定某个模块坏了，结果把原本健康的部件推倒重来，却放过了真正的病灶”。**

本 Skill 对所有模块健康/故障判断确立 **三条不可逾越的实证根基铁律**：

1. **有实测才下结论（Zero Armchair Attribution）**：
   - 判断模型中任何一个部件究竟是“健康”“局部异常”还是“确诊病灶”，**必须严格以真实实验结果为唯一根基**——包括主/副指标变化、中间层探针统计、正常 vs 打乱/旁路对照差值、动作或输出行为分布，并**硬绑定** `exp_hub/experiment_ledger.jsonl` 中真实存在的 `trial_id`（`evidence_trial_ids[]`）及原始日志路径（`log_path` / `log_refs[]`）。
   - **严禁**仅凭代码阅读直觉、文献经验或单一端到端总分下滑，就直接给某个具体模块贴“失效/坏了”或“完全健康”的标签。
2. **无实测探针仅标 `INCONCLUSIVE（证据不足待补探针）`**：
   - 若某部件尚未运行对应观察探针或缺少区分上下游的对照试次，**唯一允许标注的状态是 `INCONCLUSIVE`（证据不足，待补探针）**，并在修复动作中明确写出“下一轮需要补埋什么探针、跑什么对照”，绝不允许硬凑结论。
3. **脚本级确定性防拍脑袋闸门（与 `exp_gate.py evaluate-review` 强制联动）**：
   - 在 `review-verdict.schema.json`（`v1.4`）与 `exp_gate.py evaluate-review` 中，对 `module_fault_diagnosis[]` 执行强约束：

| 机读状态枚举（`health_status`） | 面向用户的通俗中文表达 | `evidence_trial_ids[]` 强制约束 | 触发的确定性门控与动作 |
| :--- | :--- | :--- | :--- |
| **`HEALTHY`** | **健康（经实测证实正常，坚决保留）** | 必须绑定 `>= 1` 条账本真实 `trial_id` + 实测指标 | 若无真实 `trial_id` → 触发 `VETO_INTEGRITY`（`UNGROUNDED_MODULE_DIAGNOSIS`）；确认健康后**禁止在下一轮盲目推倒或顺手修改** |
| **`PARTIAL_FAULT`** | **局部异常（有效但存在性能/噪声短板）** | 必须绑定 `>= 1` 条账本真实 `trial_id` + 实测现象 | 若无真实 `trial_id` → 触发 `VETO_INTEGRITY`；允许有针对性地定向改进或记录为待优化项 |
| **`FAULT_CONFIRMED`** | **确诊病灶（已实测锁定根因，必须单点修复）** | 必须绑定 `>= 1` 条账本真实 `trial_id` + 实测现象 | 若无真实 `trial_id` → 触发 `VETO_INTEGRITY`；只要 `resolved != true`，自动触发 `VETO_INCOMPATIBLE`（`UNRESOLVED_MODULE_FAULT`）阻断 `PASS`，路由 `DIAGNOSE_COMPATIBILITY` 或 `REDESIGN_MODULE` 做单点手术修复 |
| **`INCONCLUSIVE`** | **证据不足（待补探针，暂不下结论）** | 允许为空（因为确实缺探针） | 不触发诚信否决，但必须明确写出待补探针与对照方案，补齐证据后再判 |

---

## §2 开工前「模块故障诊断矩阵」（事前症状预设 + 判别力自检）

为了避免跑完实验对着一团下降的总分“抓瞎”，**在启动正式训练前**，必须在规划稿（`experiment_plan_v1.xxxx.md` §5.4）和机读契约（`experiment_charter.json` 的 `module_diagnostic_matrix[]`）中，沿数据流把整个实验模型拆解为关键部件，逐一完成**事前故障症状预设与判别力自检**。

### 2.1 模型通用 6 大拆解部件与每条规则必填 6 要素

任何 AI/ML/具身智能/多模态实验管线通常均可拆解为 6 个可独立观测的部件：① **输入预处理 / 候选生成层**、② **特征编码 / 空间-时序池化层**、③ **基座对接与适配接口**、④ **核心自研创新算子 / 预测模块**、⑤ **决策 / 门控 / 停止 / 输出头**、⑥ **损失函数与联合优化配方**。

每条事前诊断规则（对应 `experiment-charter.schema.json` `$defs.module_diagnostic_rule`）强制包含 **6 个核心要素**：

1. **部件编号与规范名称（`rule_id` + `component_name`）**：唯一编号（如 `DIAG-01`）与明确部件名（可选关联 `target_painpoint_ids[]`）；
2. **可能出什么问题（`potential_failure_mode`）**：用大白话预判该部件最容易发生的典型失效模式；
3. **事前埋设的观察探针与对照（`diagnostic_probes_and_controls`）**：提前在训练/评测代码里埋好哪些中间指标、分布统计或对照试次（如候选命中上限 Oracle、正常 vs 打乱信号余弦差、动作/停机分布、旁路关闭 `bypass`、简单几何/结构先验对照等）；
4. **出问题后实验结果会呈现什么具体状况（`expected_result_symptom`）**：一旦该部件坏了，上述探针与指标会呈现怎样可量化的异常特征；
5. **判别力自检（`identifiability_rule` + `disambiguates_from[]`）——最关键的防误诊闸门**：
   - 必须正面回答：**“仅凭第 4 条的异常状况，是否足以精准锁定就是这个部件坏了？会不会与上下游相邻部件的故障混淆？需要哪两个及以上的探针交叉比对，才能把相邻健康部件干净排除？”**
6. **命中后的精准单点修复动作（`targeted_fix_action`）**：明确写出只动病灶的最小外科手术方案，并写明“保留哪些已证实健康的部件不动”。

### 2.2 通用跨域实证诊断矩阵范例（附交叉排除逻辑链）

下表展示一套可跨视觉、具身导航、世界模型、多模态决策与序列建模直接复用的事前「模块故障诊断矩阵」范例：

| 规则与部件 | 可能出什么问题 | 事前埋设的观察探针与对照 | 出问题后的具体可观测状况 | 判别力自检（如何精准锁定并排除相邻部件） | 命中后的精准单点修复（保健康部件） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`DIAG-01`**<br>输入预处理 / 候选生成层 | 候选覆盖不全、坐标/对齐出错或输入信号被截断，导致后续模块“巧妇难为无米之炊” | ① 理想选择上限（Oracle / 候选命中天花板）；② 原始输入与候选覆盖率统计 | 候选上限相比纯基座不升反降或明显偏低，即使给完美下游选择器也无法提升主指标 | **可精准锁定输入端**：用「候选上限」与「端到端主指标」双探针交叉——若候选上限已显著高于纯基座（例如 `+10%`），则**铁证排除输入/候选层故障**（确认其健康、坚决保留），将排查焦点下移至编码/预测/决策层 | 修复候选采样范围、对齐逻辑或输入归一化；若上限已显著提升则**严禁改动本层** |
| **`DIAG-02`**<br>核心自研创新算子 / 动力学预测模块 | 预测头彻底学废、陷入恒等映射，或对动作/条件信号完全不敏感 | ① 正常条件 vs 随机打乱条件（`scramble`）的输出表征余弦相似度差 $\Delta_{\cos}$；② 推理期关闭模块（`bypass`）掉分值 | $\Delta_{\cos} \approx 0$（给真信号和给乱序信号预测结果没区别）且 `bypass` 几乎不掉分 | **排除特征噪声与决策头混淆**：用「$\Delta_{\cos}$」与「打乱底噪 $\cos_{\text{scrambled}}$」交叉——只要 $\Delta_{\cos}$ 显著为正且统计稳定，即**排除预测头彻底失效**；若 $\Delta_{\cos}$ 显著为正但端到端仍差，病灶不在“没学到动力学”，而在特征底噪或下游决策头 | 仅当 $\Delta_{\cos} \approx 0$ 时重设计核心算子或强化条件注入与对比损失；若 $\Delta_{\cos}$ 显著为正则保护该核心预测结构 |
| **`DIAG-03`**<br>特征编码与池化层 | 为省算力/显存采用过粗的全局均值池化，抹平局部空间/结构差异，导致所有表征高度同质化 | ① 打乱对照本身的余弦底噪 $\cos_{\text{scrambled}}$；② 不同状态/位置特征的有效秩与方差分布 | 虽然 $\Delta_{\cos} > 0$，但打乱余弦底噪异常偏高（如任意错配对相似度仍挤在 `0.85+`），有效秩显著偏低 | **精准锁定池化失真**：结合「$\Delta_{\cos} > 0$（预测头已学到方向）」+「$\cos_{\text{scrambled}}$ 底噪过高（特征本身区分度塌缩）」，干净排除预测头学废与输入端缺失，精准锁死特征编码/池化噪声病灶 | 撤除过粗全局均值池化，升级为保留空间/局部拓扑的 token 注意力池化、多尺度局部特征或残差差异编码，同时保留健康的候选层与核心预测框架 |
| **`DIAG-04`**<br>决策 / 门控 / 停止 / 输出头 | 门控阈值失衡、动作/停机（STOP）先验塌陷，或未能把上游好表征转化为正确决策 | ① 动作/停机（STOP）概率与触发步长分布直方图；② 决策输出熵；③ 固定上游表征时的简单先验/线性头对照 | 出现严重动作分布塌陷（如几乎从不输出 STOP、或 >90% 偏向单一动作导致过冲/早停），输出熵骤降 | **精准锁定决策输出端**：在 `DIAG-01`（候选上限健康）与 `DIAG-02`（核心模块动力学信号有效）均过关的前提下，结合「动作/STOP 分布塌陷」即可排他锁定决策/门控头故障，绝不误伤上游特征与预测模块 | 单点校准决策头温度/阈值、重设停机/类别平衡损失或引入显式置信度门控，上游健康模块完全冻结或保持原结构不动 |
| **`DIAG-05`**<br>基座对接与适配接口 | 新模块输出量级远超或远小于基座残差流，被基座跳过或破坏预训练流形 | ① 注入点范数比 `feat_norm_ratio`；② 推理旁路 `delta_bypass`；③ 特征 CKA/方差漂移 | 范数比失配（`<0.05` 或 `>5×`）或 `delta_bypass <= 0`（模块沦为摆设） | 结合「`feat_norm_ratio` 异常」与「`delta_bypass <= 0`」区分“接口没接顺”与“算子本身无信号” | 注入点加 Pre-Norm + 零初始化可学习残差门控（LayerScale）+ 分层学习率 |
| **`DIAG-06`**<br>损失函数与联合优化配方 | 主辅损失梯度互相打架、新模块死参数过多或混合精度数值溢出 | ① 早/中/晚步梯度范数比；② 主辅损失梯度余弦 $\cos(\nabla_{\text{main}}, \nabla_{\text{aux}})$；③ 死参数比与 `nan_inf_count` | 梯度余弦持续 `< -0.3`、死参数 `> 5%` 或出现 Loss 尖峰/NaN | 结合「梯度冲突/NaN 发生在训练早期」与「单步前向本身正常」，排除模型表达上限问题，锁定优化配方故障 | 调整辅损失权重、引入梯度隔离（stop-gradient）、开启 `float32` 关键算子升精度与梯度裁剪 |

- **上述范例中的关键动力学判别公式**：
  $$
  \Delta_{\cos} = \mathbb{E}\!\left[\cos\!\big(\hat{z}_{t+1}(a_t),\, z_{t+1}\big)\right] - \mathbb{E}\!\left[\cos\!\big(\hat{z}_{t+1}(\tilde{a}_t),\, z_{t+1}\big)\right], \qquad \cos_{\text{noise}} = \mathbb{E}\!\left[\cos\!\big(\hat{z}_{t+1}(\tilde{a}_t),\, z_{t+1}\big)\right]
  $$
  - **大白话翻译这个公式**：`Δ_cos` 看的是“给模型看真实动作预测出的下一刻特征”比“胡乱打乱动作预测出的特征”到底准了多少——只要它稳稳大于 0，就证明预测模块确实学到了真实因果规律、不是瞎猜；而 `cos_noise` 看的是“胡乱打乱动作时，预测结果居然还和正确答案有多像”——如果它本身高得离谱（比如 0.85 以上），就说明特征在池化时被糊成一团、失去细节区分度，病根在特征池化而不是预测头。
- **意外实证线索（`unexpected_clue: true`）捕获机制**：
  - 真实科研常会出现超出事前列表的高价值线索——例如**为了对照而跑的一个极简几何/结构先验基线，居然在主指标上反超了复杂的自研主模块**。
  - 遇到此类现象**严禁遮掩或硬圆**：必须在诊断卡中标记 `unexpected_clue: true`，正面剖析“为什么极简几何/结构先验反而赢了”（往往意味着任务痛点高度依赖显式几何/结构归纳偏置，而被隐式黑盒网络平滑丢弃了），直接将这一实证线索转化为下一轮单点架构升级的黄金指南！

### 2.3 开工前门控自动校验（`schema_version: "1.4"`）
- 规划稿必须通过 `exp_gate.py check-plan --strict-v14`（校验 `v14_module_fault_pre_registration` 三项：`pre_experiment_fault_symptom_matrix`、`component_identifiability_rule`、`evidence_first_diagnosis_rule`）；
- 阶段 A 事前审稿（`exp_gate.py evaluate-review`）在 `v1.4` 模式下强制检查 `module_diagnostic_matrix[]` 至少含 1 条同时具备非空 `component_name`、`expected_result_symptom`、`identifiability_rule` 的有效规则，缺失则报 `MISSING_MODULE_DIAGNOSTIC_MATRIX` 并阻断 `APPROVE_LAUNCH`（路由 `REVISE_COMBINATION`）。

---

## §3 跑完后规范化「模块问题诊断表达卡」（6 要素统一格式）

每当一轮实验（或关键诊断试次）跑完后，无论是面向用户的 `experiment_review_report_v1.xxxx.md`（§四），还是面向程序审计的 `review_verdict_v1.xxxx.json`（`module_fault_diagnosis[]`），**严禁再写模糊笼统的归因段落**，必须严格采用统一的 **6 要素「模块问题诊断表达卡」**：

| 序号 | 卡片要素（面向用户中文列） | 机读字段（`review_verdict.schema.json` `$defs.module_fault_item`） | 必填要求与规范写法 |
| :---: | :--- | :--- | :--- |
| **1** | **被诊断部件** | `component_name` | 精确写明子部件名称（如“特征编码与池化层”“决策停机输出头”），严禁笼统写“整个模型” |
| **2** | **健康状态** | `health_status` | 四选一：`HEALTHY`（健康留用）/ `PARTIAL_FAULT`（局部异常）/ `FAULT_CONFIRMED`（确诊病灶）/ `INCONCLUSIVE`（证据不足待补探针） |
| **3** | **实测现象与试次编号** | `evidence_trial_ids[]` + `observed_metrics` + `observed_symptom` + `log_refs[]` | 必须给出具体实测数字、对照差值、现象描述，并绑定账本真实 `trial_id`（如 `T-0006`, `T-0007`）与原始日志行号 |
| **4** | **命中事前规则或意外实证线索** | `matched_rule_id` / `unexpected_clue` | 明确写出命中了事前矩阵哪条编号（如 `DIAG-03`）；若属于事前未预料的新发现（如极简几何先验反超主模块），标明 `unexpected_clue: true` 并写清该线索 |
| **5** | **大白话根因与已排除的健康模块** | `plain_root_cause` + `ruled_out_healthy_components[]` | 先用大白话讲透为什么会出这个毛病，再**显式列出哪些部件已被实测排除故障、必须保留不动**（防误伤正常模块！） |
| **6** | **精准单点修复动作与复验预期** | `targeted_fix` + `verification_expectation` + `resolved` | 写明只修当前病灶的具体改动，并写明复验时哪个探针指标应如何变化才算修好（修好复验后标 `resolved: true`） |

### 正确规范表达 vs 禁止的“拍脑袋”反例

- **禁止的反例（会被 `VETO_INTEGRITY` 或盲审直接打回）**：
  > “本轮主指标掉了 2 个点，估计是自研世界模型预测头没训好，也可能是候选生成有问题，我们打算把整套架构重写换一个新方法。”（既无试次与探针证据，又混淆多个部件，还顺手推翻了原本健康的模块！）
- **规范的 6 要素表达卡范例**：
  > - **被诊断部件**：特征编码与空间池化层
  > - **健康状态**：确诊病灶（`FAULT_CONFIRMED`）
  > - **实测现象与试次编号**：在 `T-0006`（正常）与 `T-0007`（动作打乱对照）中，动力学余弦差 $\Delta_{\cos} = +0.042$ 显著为正，但打乱对照余弦底噪高达 `0.89`；同时 `T-0005` 实测候选命中上限比纯基座提高 `+11.4%`。
  > - **命中规则**：命中事前诊断规则 `DIAG-03`（打乱余弦底噪过高锁定池化信息塌缩）。
  > - **大白话根因与已排除的健康模块**：早期为了提速用全局均值池化把整张空间特征图拍扁成一个向量，导致不同位置长相几乎一样、底噪太高，掩盖了真实动力学信号；**已由实测数据明确排除并坚决保留的健康部件**：「输入/候选生成层」（候选上限显著提升 `+11.4%`）与「动力学预测头基础结构」（$\Delta_{\cos} > 0$ 证明确有预测能力）。
  > - **精准单点修复与复验预期**：仅将特征编码层的全局均值池化替换为空间区域 Token 注意力池化（不动候选层与预测头主干）；复验预期打乱余弦底噪由 `0.89` 降至 `< 0.55`，同时 $\Delta_{\cos}$ 进一步扩大并带动端到端主指标转正。

---

## §4 效率与真实性优先级铁律（真实性压倒效率）

> **核心原则**：工程效率很重要，但 **真实性永远第一、压倒效率**。我们做实验的核心目的不是“多快跑出一个捷径分数”，而是 **真实、扎实地验证自研模块到底有没有解决目标痛点**。

### 4.1 清晰划界：效率技巧该用在哪、绝不该用在哪

| 场景 | 是否允许使用效率技巧 | 真实性边界说明 |
| :--- | :---: | :--- |
| `<5 分钟` `S1_sanity` 工程冒烟排雷 | **允许** | 只查张量形状、梯度非零、DDP 路由、显存与后置评测依赖导入，绝不算实验结果 |
| 早期单点探针快筛与病灶定位 | **有条件允许（须登记妥协）** | 可用预提特征缓存或小批次快速定位某一层是否出 Bug，但结论仅用于工程排障，必须记入 `efficiency_compromises[]` |
| 回答“模块是否真解决痛点”与最终性能定论 | **严禁使用失真捷径** | **必须**在完整真实数据、完整高保真特征提取与完整全量训练（`full_training: true`）+ 完整全量消融下跑出最终实证结果 |

### 4.2 `authenticity_vs_efficiency_policy` 透明登记契约

在 `experiment_charter.json`（`v1.4`）与 `experiment_plan_v1.xxxx.md`（§5.5）中：
- `authenticity_vs_efficiency_policy.authenticity_overrides_efficiency` **强制恒为 `true`**（若设为 `false`，`exp_ledger.py` 直接报错 `AUTHENTICITY_POLICY_VIOLATION` 拒收）；
- 凡实验前期为了加快排障速度采取的任何临时妥协，必须逐条登记在 `efficiency_compromises[]` 中，包含 4 个透明字段：
  1. `compromise_id`（如 `EC-01`）；
  2. `shortcut_taken`（采取了什么临时提速做法，如“早期排障时暂用离线缓存的均值池化特征”）；
  3. `authenticity_risk`（它可能如何扭曲痛点真实性，如“抹平细粒度空间几何差异，人为拉高余弦底噪、低估或扭曲自研模块真实表现”）；
  4. `full_fidelity_resolution`（最终如何彻底替换，如“在 `S2_full_ablation` 及后续全部正式验证中撤销均值池化缓存，改为端到端在线高保真空间 Token 完整全量训练与评测”）。
- 导出交接时，`exp_handoff.py` 自动将此策略与妥协清单写入 `EXPERIMENT-AUDIT.md` 供审稿与导师复核。

---

## §5 痛点真实解决的「双视角预设可视化方案」与代码钩子预埋

很多科研团队直到通宵全量训练结束、准备写论文画图时才发现“当时没保存中间特征、门控值和逐样本成败轨迹，只能重训或者只放一张枯燥的折线图”。`v1.4` 将痛点可视化升级为**开工前强制双视角预设 + 代码钩子提前预埋（`viz_perspective` + `required_logging_hooks[]`）**：

### 5.1 两大必选互补视角（`viz_perspective`）

| 视角枚举 | 中文视角名称 | 核心回答的问题 | 典型可视化图组 | 必须提前在代码中埋设的保存钩子（`required_logging_hooks[]`） |
| :--- | :--- | :--- | :--- | :--- |
| **`dataset_processing`** | **视角 A：数据集如何被模型一步步处理** | **拆开黑盒**：一条真实的痛点难样本进入模型后，每个部件到底对它做了什么加工、怎么把噪声洗掉并锁定关键信息？ | ① 原始痛点样本 → 特征编码/池化前后提纯与底噪抑制分布对比；② 纯基座 vs 完整 `Ours` 注意力/显著图聚焦对比；③ 自研模块门控激活/惊奇度/路由权重热图；④ 隐空间（t-SNE / UMAP）类间/决策边界逐步分离演化图 | `forward_hook` 保存关键注入点前后张量（`h_before` / `h_after`）、注意力权重图、门控标量 `g_t`、打乱对照中间表征快照与特征余弦分布统计 |
| **`progressive_improvement`** | **视角 B：数据集表现如何一步步变好** | **效果递进**：整个数据集（尤其是痛点切片）上的表现是如何随着自研模块逐步叠加而一步步变好、哪些难例被真救回？ | ① 完整全量消融阶梯跃升图（`纯基座 → +模块 A → +模块 A+B → 完整 Ours` 在全集与痛点切片上的逐步爬升）；② **逐样本净救回流转图**（`Failed → Fixed` 救回流 vs `Passed → Broken` 改错流，直观证明无拆东墙补西墙）；③ 分桶误差收缩 / ECDF 累积分布曲线；④ 典型难题样本从“纯基座翻车 → +模块 A 缓解 → 完整 Ours 命中”的逐步轨迹/案例对比（必附 1 例诚实残余失败案例） | 按 `sample_id` 持久化保存每个全量消融变体的逐样本成败标记、逐步预测轨迹/误差标量、样本难度/痛点分桶标签与统一评测快照 |
| **`both`** | **综合双视角联动图** | 同图并排展示“某典型难样本的内部处理过程”与“逐阶段预测结果如何由错变对” | 左侧展示内部特征/门控/注意力变化，右侧同步展示分阶段输出从翻车到命中的完整对比 | 同时开启上述处理过程钩子与逐样本轨迹快照钩子 |

### 5.2 全链路执行规范
1. **开工前强校验**：`experiment_plan_v1.xxxx.md`（§5.2）与 `experiment_charter.json`（`painpoint_visualization_plan[]`）必须在开工前同时覆盖 `dataset_processing` 与 `progressive_improvement` 两大视角，并逐项列清 `required_logging_hooks[]`；`exp_gate.py check-plan --strict-v14` 会自动审计 `v14_authenticity_and_dual_viz` 三项（`authenticity_over_efficiency`、`viz_dataset_processing_perspective`、`viz_progressive_improvement_perspective`）。
2. **`S1_sanity` 同步验钩子**：在 `<5 分钟` 工程冒烟阶段即触发一次钩子试写，确认张量快照与逐样本日志能正常落盘且不拖垮磁盘 I/O 或显存。
3. **跑完后双视角审稿与透传交接**：阶段 B 审稿报告（`experiment_review_report_v1.xxxx.md` §3.2）逐视角验真，终审通过后 `exp_handoff.py export` 自动将 `viz_perspective` 与 `required_logging_hooks[]` 透传写入 `writing_handoff/figure_blueprints.json`。

---

## §6 `v1.4` CLI 确定性门控与字段映射速查

```bash
# 1. 开工前规划稿全量质检（--strict-v14 自动联动 --strict-v13 与 --strict-originality）
python3 scripts/exp_gate.py check-plan \
  --plan <project_dir>/experiment_plan_v1.0001.md \
  --charter <exp_workspace>/exp_hub/experiment_charter.json \
  --mode full_train_first --strict-v14 --json

# 2. 阶段 A 事前审稿（v1.4 强制核验 module_diagnostic_matrix[] 含症状与判别力规则）
python3 scripts/exp_gate.py evaluate-review \
  --hub <exp_workspace>/exp_hub \
  --verdict <exp_workspace>/exp_hub/pre_experiment_verdict_v1.0001.json --json

# 3. 阶段 B 事后审稿（v1.4 强制核验 module_fault_diagnosis[] 真实 trial_id 溯源与无未决确诊病灶）
python3 scripts/exp_gate.py evaluate-review \
  --hub <exp_workspace>/exp_hub \
  --verdict <exp_workspace>/exp_hub/review_verdict_v1.0001.json --json
```

| 校验脚本与子命令 | `v1.4` 新增关键门控与报错码 |
| :--- | :--- |
| `exp_ledger.py init-charter` / `validate_charter` | 校验 `authenticity_vs_efficiency_policy`（`authenticity_overrides_efficiency == false` 抛出 `AUTHENTICITY_POLICY_VIOLATION`）、`module_diagnostic_matrix[]`（`rule_id` 唯一且 7 项必填完整）、`viz_perspective` 与 `required_logging_hooks[]` |
| `exp_gate.py check-plan --strict-v14` | 新增 `v14_module_fault_pre_registration`（故障诊断矩阵、判别力自检、实证根基声明）与 `v14_authenticity_and_dual_viz`（真实性压倒效率、数据集处理过程视角、表现逐步变好视角） |
| `exp_gate.py evaluate-review`（`pre_experiment`） | `v1.4` 下缺有效 `module_diagnostic_matrix[]` 触发 `MISSING_MODULE_DIAGNOSTIC_MATRIX`，阻断 `APPROVE_LAUNCH` |
| `exp_gate.py evaluate-review`（`post_experiment`） | `v1.4` 下缺 `module_fault_diagnosis[]` 触发 `VETO_INCOMPLETE_EVIDENCE`（`MISSING_MODULE_FAULT_DIAGNOSIS`）；任意非 `INCONCLUSIVE` 项缺真实 `trial_id` 或无效 `log_refs` 触发 `VETO_INTEGRITY`（`UNGROUNDED_MODULE_DIAGNOSIS`）；未解决 `FAULT_CONFIRMED` 触发 `VETO_INCOMPATIBLE`（`UNRESOLVED_MODULE_FAULT`） |
| `exp_handoff.py export` | 透传 `viz_perspective` 与 `required_logging_hooks[]` 至 `figure_blueprints.json`，并在 `EXPERIMENT-AUDIT.md` 汇总真实性策略与实证模块故障诊断卡 |
