# 写作与顶会/顶刊架构图下游交接契约（`suhan-paper-writing v3.4` & `suhan-cvpr-fig v1.2`，`v1.4`）

> 本契约确保 `suhan-paper-experiment v1.4` 产出的 `<exp_workspace>/exp_hub/writing_handoff/` 交付包与下游 `suhan-paper-writing`（`v3.4`）及 `suhan-cvpr-fig`（`v1.2`）**1:1 零摩擦对接**，完整携带 `v1.4` 升级的 **双视角痛点解决可视化透传（`painpoint_mechanism_visualizations[]` 含 `viz_perspective` 与 `required_logging_hooks[]`）**、**实证模块故障诊断与真实性压倒效率审计摘要**、**自研原创设计与数学解释溯源**、**审稿人灵魂三问核验摘要**、**双备份多基座清单（`backbones[]`）**、**全量训练标记（`S2_full_ablation` / `full_training`）** 以及 **顶会与顶刊全会刊表格排版支持**，从源头彻底消除“实验数据缺项、缺少痛点可视化、表格自拆台、命名不一致、LaTeX 字体泄漏与编造数字”六大返工根源。模块实证诊断与双视角可视化细则见 [module-fault-diagnosis-protocol.md](module-fault-diagnosis-protocol.md)，Schema 见 [writing-handoff.schema.json](../templates/writing-handoff.schema.json)，导出与审计由 [exp_handoff.py](../scripts/exp_handoff.py) 与 [exp_gate.py](../scripts/exp_gate.py) 执行。

---

## 1. 交付包目录与 `repo_analyzer.py` 卫生规范

```text
<exp_workspace>/
├── exp_hub/
│   ├── experiment_charter.json              # 机读实验契约（v1.4：含双备份 backbones[]、自研数学公式、故障诊断矩阵、真实性策略、双视角可视化与钩子）
│   ├── experiment_ledger.jsonl              # 防篡改原始试次账本（含 S2_full_ablation 与 full_training 标志）
│   ├── review_verdict_v1.xxxx.json          # 事后终审 PASS 机读裁决（含实证 module_fault_diagnosis[]、灵魂三问、双视角可视化核验与顶会/顶刊 top_venue_readiness）
│   ├── experiment_review_report_v1.xxxx.md  # 面向用户的通俗中文审稿与顶会/顶刊评判报告（排除出 source.zip）
│   └── writing_handoff/
│       ├── experiment_handoff.json          # 主实证契约：最终基座+自研模块、三态证据清单、局限与负结果
│       ├── module_registry.json             # 直接嵌入 writing_blueprint.json 的唯一模块命名表
│       ├── table_blueprints.json            # 全部已通过六条表格红队预检的表格结构蓝图
│       ├── figure_blueprints.json           # 对齐 7 类 viz_gap_signals、9 类顶会图规范与双视角 painpoint_mechanism_visualizations[]（含 viz_perspective & required_logging_hooks）
│       ├── cvpr_fig_fact_sheet.md           # suhan-cvpr-fig v1.2 Phase 0 五项事实表 + 符号表
│       ├── EXPERIMENT-AUDIT.md              # 端到端数字溯源 + 真实性压倒效率审计 + 实证模块故障诊断摘要 + 自研原创与灵魂三问核验（排除出 source.zip）
│       ├── tables/                          # 纯 booktabs 预渲染 LaTeX 片段（支持顶会与顶刊表题位置）
│       ├── csv/                             # 从已验证账本派生的干净绘图 CSV（自动被 repo_analyzer 识别）
│       └── figures/                         # 可选：plot_figures_optional.py 导出的零 CM 字体矢量 PDF/PNG
└── tmp/
    └── suhan-paper-experiment/              # 旧版 v1.xxxx 产物无损归档 + SHA256SUMS.txt（repo_analyzer 自动忽略 tmp/）
```

- **自动发现卫生协同**：`suhan-paper-writing` 的 `repo_analyzer.py` 自动跳过 `tmp/` 与 `.ask-sol/`，并扫描含 `result|metric|score|eval|report` 路径的 `.csv`/`.json`/`.jsonl`；将最终干净数据落盘在 `exp_hub/writing_handoff/csv/*.csv` 且旧版统一移入 `tmp/suhan-paper-experiment/`，可保证下游 Stage 0 零误报精准摄取。
- **`v1.4` 审计与交接增强**：
  - `exp_handoff.py export` 与 `audit` 全面兼容 `schema_version: "1.4"`（向后兼容 `1.0`–`1.3`）、`S2_full_ablation` 阶段、`full_training` 布尔溯源、`backbones[]`（`primary` / `backup` / `secondary` / `cross_backbone`）及终审 `top_venue_readiness`（含 `venue_type: "top_conference" | "top_journal" | "both"`）；
  - 自动将契约中（根级或 `painpoint_targets[]` 内）的 `painpoint_visualization_plan[]` 完整透传写入 `figure_blueprints.json`（`painpoint_mechanism_visualizations[]`，含 `viz_id`、`viz_type`、**`viz_perspective`（`dataset_processing` / `progressive_improvement` / `both`）**、**`required_logging_hooks[]`**、`title`、`what_it_shows`、`solves_painpoint_proof`、`viz_gap_category`、`required_data_logs`），确保下游写作与绘图兼顾“数据集处理过程”与“表现逐步变好”双视角；
  - 在 `EXPERIMENT-AUDIT.md` 中专节汇总 **Authenticity vs. Efficiency 策略与妥协替换核查**、**Evidence-Based Module Fault Diagnosis 实证模块故障诊断摘要**、自研原创性与数学/双视角可视化映射、审稿人灵魂三问核验、每组表格数字的全量训练状态、以及目标顶会/顶刊录用线结论（保持 `experiment_handoff.json` 顶层 Schema 100% 向后兼容）。

---

## 2. 三类证据状态与零编造铁律

`experiment_handoff.json` 的 `evidence_inventory[]` 必须将每一项计划写入论文 Experiments 的主张严格分类为以下 **3 种互斥状态**（与 `suhan-paper-writing/references/section-playbooks/experiments-viz-planner.md` 1:1 一致）：

| 证据状态枚举 | 中文定义 | 准入硬要求 | 下游写作允许用途 |
| :--- | :--- | :--- | :--- |
| **`measured`** | 已有实测数值 | 必须绑定已通过 `exp_ledger.py verify` 的 `trial_id` + `git.sha` + `log_path` + `log_sha256` + 真实 `(dataset, split, seed, hardware, full_training)`，禁止 `NaN`/插值/补零 | 可直接进入主表、全量消融表、压力/跨基座表与矢量图 |
| **`code_only_unrun`** | 代码支持但尚未跑出日志 | 仓库代码支持该分支/消融，但账本中尚无实测日志 | 仅可列入 P0/P1/P2《可补充实验建议单》，**严禁写成已测数据** |
| **`missing`** | 缺失待补 | 既无代码也无实测（如高成本跨仿真器泛化或真机实验） | 如实写入 `supplemental_experiment_suggestions[]` 或 `claim_boundaries_and_negative_results[]` |

- **外部基线隔离**：来自第三方已发表论文的指标必须显式标为 `source_type: "paper_reported"` 并附 `bib_key`，严禁伪装为本地 `local_repro`；
- **真实 Limitation 直通 Conclusion**：`claim_boundaries_and_negative_results[]` 必须记录经实证观察到的边界条件、残余失败案例特征或已证伪备选方案的代价，供 `suhan-paper-writing` 填写入 `conclusion.closing_limitation_spec`（满足全稿 Conclusion 末句必须为具体可验证 Limitation 的硬门控）。

---

## 3. `module_registry.json` 唯一命名锁定规范

为无缝满足 `suhan-paper-writing v3.4` 的 `validate_paper_structure.py --blueprint` 禁用别名硬报错拦截，`module_registry.json` 必须为定稿 `Ours` 的每个自研原创模块精确声明：

```json
[
  {
    "full_name": "Uncertainty-Aware Gate Fusion",
    "acronym": "UAGF",
    "forbidden_aliases": ["GateModule", "uagf_block", "use_gate", "fusion_v2"],
    "trainable_status": "trainable",
    "source_files": ["models/modules/uagf.py"],
    "backbone_hook": "BackboneEncoder.stage3_out -> UAGF -> DecoderHead"
  }
]
```

- **零代码腔泄漏**：所有导出的 `tables/*.tex`、`csv/*.csv` 列名、图例与 `cvpr_fig_fact_sheet.md` 一律使用规范学术全称或 `acronym`，**严禁出现 `snake_case` 代码标识符（如 `w_future`、`wo_gate`、`use_ema`）、`\texttt{}`、`\textsc{}` 或问句（`?`/`？`）**。

---

## 4. 六条防“自拆台”实验表格红队铁律与纯 `booktabs` 顶会/顶刊渲染规范

`exp_gate.py check-table-rules` 与 `exp_handoff.py render-tables` 在导出前强制把关 `suhan-paper-writing v3.4` 的全部六条红队表格铁律：

| 铁律 | 核心禁令与结构要求 | 自动化校验方式 |
| :--- | :--- | :--- |
| **Rule 1：年份升序与表 I/II 拆分** | 多领域/多数据集基准时：**Table I** 呈分领域与总均值汇总，按外部方法**发表年份 `Year` 升序**排列（附 `bib_key`）；**Table II** 展开各数据集/步长细项且 `Year` 顺序严格对齐 | `check-table-rules` 核查 Table I/II 基线行 `year` 单调非减 |
| **Rule 2：禁复现/预印本双列** | 严禁对同一外部基线在同一张表内并列 `(Repr.)` 与 `(Preprint)` 两列造成口径混乱或版面稀释 | 拦截同基线名重复出现不同版本后缀 |
| **Rule 3：主对比表基线厚度** | 顶会/顶刊完整主对比表必须包含 **`>= 6` 个同协议 SOTA 基线**（严禁仅放 `Ours vs. Backbone` 两三行充当主表） | 统计同协议外部+基座基线数 `< 6` 报 `FAIL` |
| **Rule 4：压力/鲁棒表纯净隔离** | 压力测试、噪声鲁棒与跨域/OOD 对比表**仅允许放完整 `Ours` 与外部基线**，**严禁混入中间消融子模块**（防止某中间子模块在局部压力条件下反超 `Ours` 引发审稿人“自拆台”质疑） | 扫描 `table_kind == "stress_ood"` 行标签，发现中间子模块/消融角色即报错 |
| **Rule 5：消融表零 `--` 空格与 1:1 对齐** | 主消融优先 4–5 行渐进叠加（`Baseline → +A → +A+B → Full`）或留一法（`w/o`），**禁止单张消融表出现 `--` 空白单元格**；跨协议消融必须拆为同一 `table*` 内左右双面板 `(a)/(b)`；对应柱状图变体顺序与消融表行序 **1:1 严格一致**；等参数 `-Ctrl` 与负结果下沉正文分析或附录 | `check-ablation` + `check-table-rules` 拦 `--` 空格并校验 `aligns_with_table_id` 顺序 |
| **Rule 6：去冗余统计列与尾部微型小表** | 已汇报 `Mean` / `Overall` 时**删除冗余 `1st Count` 列**；若效率/显存/耗时指标仅有 `<= 3` 行对比，标记 `inline_in_prose: true` 写进正文行文，**不单立尾部微型小表** | 检测 `1st Count` 与 `<= 3` 行独立效率表并输出硬拦截/内联标志 |

### LaTeX `booktabs` 排版与顶会/顶刊会刊表题铁律（`exp_handoff.py render-tables` 强保）
- **纯 `booktabs` 零失真**：仅用 `\toprule` / `\midrule` / `\bottomrule`；**0 竖线 `|`**；**0 `\resizebox`**；统一原生字号（如 `\footnotesize`）；
- **精确数值与方向排名**：使用 Python `Decimal` 统一每列小数位数（绝不超过原始实测精度）；列头显式标注 `↑` 或 `↓`；在**每个独立协议块内**从原始浮点数自动重算 rank-1（`\textbf{}`）与 rank-2（`\underline{}`，正确处理并列），严禁跨协议混排或手工错标；
- **顶会与顶刊全会刊感知表题位置（v1.3 扩展）**：
  - **表题在表上（默认）**：全部视觉/AI/机器人顶会与顶刊 — `cvpr`、`iccv`、`eccv`、`neurips`、`iclr`、`icml`、`ieee`、`acmmm`、**`tpami`、`ijcv`、`jmlr`、`tro`、`ral`、`tip`、`tnnls`、`tmm`、`top_journal`**；
  - **表题在表下**：仅 `acl`、`emnlp`；
- **零问句与零代码腔**：表题、列头、行名、脚注均执行 `0 ?/？`、`0 \texttt/\textsc/snake_case` 硬审计。

---

## 5. 实验图表蓝图、双视角痛点解决可视化透传与零 Computer Modern 字体硬规

`figure_blueprints.json` 需系统覆盖 `suhan-paper-writing` Stage 0 的 **7 类 `viz_gap_signals`**（`pareto_efficiency`、`ablation_breakdown`、`feature_or_attention_viz`、`failure_case_analysis`、`sensitivity_curve`、`scaling_or_convergence`、`qualitative_comparison`）、**9 类顶会/顶刊实验图规范**，以及 `v1.4` 双视角增强的 **`painpoint_mechanism_visualizations[]`（痛点解决双视角可视化）**：

### 5.1 双视角痛点解决可视化交接规范（`painpoint_visualization_plan[]` → `figure_blueprints.json`）

`exp_handoff.py export` 会自动收集契约根级与各 `painpoint_targets[]` 中的 `painpoint_visualization_plan[]`，完整透传至 `writing_handoff/figure_blueprints.json` 的 `painpoint_mechanism_visualizations[]`（每项携带 `viz_id`、`viz_type`、**`viz_perspective`**、**`required_logging_hooks[]`**、`title`、`what_it_shows`、`solves_painpoint_proof`、`viz_gap_category`、`required_data_logs`）：

| 视角枚举（`viz_perspective`） | 典型痛点可视化类型（`viz_type`） | 对应 `viz_gap_category` | 肉眼证明的核心痛点机理与必须预埋的 `required_logging_hooks[]` |
| :---: | :--- | :---: | :--- |
| **`dataset_processing`**<br>（数据集如何被模型一步步处理） | **特征提纯与噪声抑制演化 / 注意力显著图对比 / 门控热图与潜空间迁移（t-SNE / UMAP）** | `feature_or_attention_viz` / `qualitative_comparison` | 拆开黑盒展示原始痛点样本经各部件处理前后的底噪抑制、注意力聚焦、门控按需开启与隐空间决策边界分离；钩子提前落盘注入点前后特征 `h_before`/`h_after`、注意力权重与门控标量 `g_t` |
| **`progressive_improvement`**<br>（数据集表现如何一步步变好） | **完整全量消融阶梯跃升 / 逐样本净救回流转（`Failed → Fixed` vs `Passed → Broken`）/ 分桶误差 ECDF / 难例逐步救回轨迹序列（含 1 例残余失败案例）** | `ablation_breakdown` / `failure_case_analysis` / `qualitative_comparison` | 从结果侧铁证整个数据集及痛点切片随模块叠加逐步变好、无拆东墙补西墙，并诚实保留残余失败案例支撑 Limitation；钩子提前落盘逐 `sample_id` 成败标记、误差标量、难度分桶与逐步预测轨迹 |
| **`both`**<br>（双视角联动） | **内部处理过程 + 分阶段输出逐步命中并排对比图** | `qualitative_comparison` | 左联内部特征/门控演化、右联逐步预测从翻车到命中；同步启用上述两类保存钩子 |

### 5.2 常规实验图表元数据与科学红线

| 图表类型 | `csv/*.csv` 必填元数据列与科学红线 |
| :--- | :--- |
| **帕累托效率前沿（Pareto）** | 标明 `device`、`precision`、`batch_size`、`input_scale`、`timing_window`、`repeats`；仅用同硬件实测非支配点绘制 |
| **消融柱状图 / 热力图** | 变体顺序与主消融表 1:1 对齐（`aligns_with_table_id`）；标明误差棒含义（`std` 或 `95% CI`）与种子数 `n` |
| **超参敏感性 / 缩放曲线** | **强制仅使用 `val` 划分数据（严禁使用 `test` 集画敏感性曲线）**，明确标出最终选定值 |
| **分桶误差 / ECDF / 轨迹回放** | 来源于逐样本日志，注明各分桶样本分母与成功阈值 |
| **收敛与训练稳定性曲线** | 注明种子数、阴影带定义（`±std` / `95% CI`），如实披露发散或早停曲线 |
| **定性正反例与特征/注意力图** | 必须同时包含成功救回案例（`fixed`）与真实残余失败案例（支撑 Limitation） |

- **PDF 零 Computer Modern 字体硬规（适配 `validate_paper_structure.py --pdf`）**：可选绘图脚本 [plot_figures_optional.py](../scripts/plot_figures_optional.py) 在检测到本机已安装 `matplotlib` 时，强制锁定：
  ```python
  plt.rcParams.update({
      "pdf.fonttype": 42,
      "ps.fonttype": 42,
      "font.family": "serif",
      "font.serif": ["Times New Roman", "Times", "STIXGeneral"],
      "mathtext.fontset": "stix",
  })
  ```
  彻底杜绝默认 Computer Modern（`CMR`/`CMMI`/`CMSY`）字体渗入最终论文 PDF。

---

## 6. `suhan-cvpr-fig v1.2` Phase 0 架构图事实表契约（`cvpr_fig_fact_sheet.md`）

`exp_handoff.py export` 自动生成可直接移交 `suhan-cvpr-fig`（`v1.2`）的 `cvpr_fig_fact_sheet.md`，强制包含 **5 项必交要素 + `figure_symbol_registry`**：

1. **图类型**：`overview`（整篇主框架图）/ `module`（自研原创模块解剖图）/ `comparison`（新旧范式对比图）/ `pipeline`（训练与推理管线图）；
2. **精确模块清单**：严格取自 `module_registry.json` 的规范英文名称 + 冻结/可训练标识（冻结 `❄️ Frozen` / 可训练 `🔥 Trainable`）；
3. **数据流向与拓扑**：前向主干实线、辅助损失/梯度反传虚线、残差跳连与条件门控回路；
4. **关键数学符号与张量形状**：直接取自 `S1_sanity` 实测断言通过的真实张量形状与自研模块公式编号槽位 `(Eq. k)`；
5. **具象视觉锚点**：对应领域可视觉化的输入/中间状态/输出锚点（直接呼应 `painpoint_visualization_plan[]` 中的注意力热图、轨迹节点、门控状态等）。

- **同步遵守 `suhan-cvpr-fig v1.2` 排版红线**：① **零顶栏重复大标题**（图内严禁放与论文 Caption 重复的顶部通栏标题）；② **零公式墙**（单个模块框内最多 1 条简短公式且 `<= 25` 字符）；③ **Times New Roman 字体安全**（PPTX 文本框中主动规避 macOS TNR 缺失字形 `∈ ⊕ ⊙ ∇ ⌊ ⌋ ✓ ℝ ∅ ⊥`，改用 ASCII/矢量形状或标准拉丁替代）；④ 矢量 PDF 导出时统一执行 `pptx_toolkit.py export-pdf --tight --pad-pt 4`。

---

## 7. 交付前终检与无损归档命令

```bash
# 1. 导出完整 writing_handoff/（支持全部顶会与顶刊 --venue，自动透传痛点可视化与灵魂三问审计摘要）
python3 scripts/exp_handoff.py export \
  --hub <exp_workspace>/exp_hub \
  --venue <cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|acmmm|tpami|ijcv|jmlr|tro|ral|tip|tnnls|tmm|top_journal> \
  --method-name "<MethodName>" \
  --table-blueprints <exp_workspace>/exp_hub/table_blueprints.json \
  --figure-blueprints <exp_workspace>/exp_hub/figure_blueprints.json --json

# 2. 独立审计交接包（全数溯源、零编造、零禁用别名、六条表格铁律、零问句/代码腔）
python3 scripts/exp_handoff.py audit --hub <exp_workspace>/exp_hub --json

# 3. 如有需要，手动归档除指定版本外的历史 v1.xxxx 快照（无损移入 tmp/ + SHA256SUMS.txt）
python3 scripts/exp_handoff.py archive \
  --hub <exp_workspace>/exp_hub --keep-version v1.0001 --json
```

> **外发投稿隔离提醒**：`EXPERIMENT-AUDIT.md`、`experiment_plan_v1.xxxx.md` 与 `experiment_review_report_v1.xxxx.md` 专供团队与导师内部复核，在 `suhan-paper-writing` Stage 5 打包对外 Overleaf `source.zip` 时应同 `REFERENCE-AUDIT.md`、`main_zh.md` 一并排除。
