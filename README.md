# Suhan AI Toolkit

面向人工智能算法、深度学习（PyTorch）、具身智能科研写作与多模型协作的个人 Skill 与插件合集。

## 目录结构

```text
suhan-ai-toolkit/
├── plugins/
│   └── suhan-ai-team/            # 多 Astra 并发科研协作插件 (v2.5.0)
│       ├── plugin.json           # 插件清单
│       ├── rules/AGENTS.md       # 总指挥与多执行官并发协作规则
│       ├── skills/gpt-prompt-architect/  # GPT-6.3-Astra 专用提示词编译器
│       ├── scripts/ask-sol       # 单路/舰队派活、worktree 隔离与合并脚本
│       ├── INTERFACES.md         # 跨 Skill 联动标准接口规范
│       └── USER_GUIDE.md         # 使用手册
└── skills/
    ├── suhan-paper-research/     # 3–4 个 2026 真实顶会痛点调研、论文级通俗阐释、顶会痛点审稿人委员会与全开源落地技能 (v1.7)
    ├── suhan-paper-experiment/   # 顶会/顶刊论文自研原创实验、实证模块故障诊断与事前症状矩阵、真实性压倒效率、双视角痛点可视化、双备选全量重训闭环、灵魂三问双阶段评判与 /goal 自治技能 (v1.4)
    ├── suhan-paper-writing/      # 通用 SOTA 顶会/顶刊论文写作技能 (v3.4：中性 Related Work + 字体/booktabs/表格红队 + 三态中文审阅包 + 183 单测)
    ├── suhan-ppt-skill/          # 科研论文汇报 PPTX 技能（用户自有模板优先 + 三套 UESTC 备选模板）
    └── suhan-cvpr-fig/           # CVPR/ICLR/NeurIPS 论文主图与模块图闭环绘制 + 原生可编辑 PPTX 与纯矢量 PDF 导出技能 (v1.2)
```

> **论文三部曲（Paper Trilogy）端到端闭环**：`suhan-paper-research (v1.7)`（3–4 个 2026 真实顶会痛点 + 论文级通俗阐释 + 2026 正式论文硬支撑 + 顶会审稿人充分性终审 + 开源方案）→ **`suhan-paper-experiment (v1.4)`**（通俗人话规划 + 灵感源自调研的原创自研模块 + 数学公式与大白话翻译 + 开工前模块故障症状与判别力矩阵 + 实证根基模块诊断卡 + 真实性压倒效率原则 + 数据集处理与表现逐步变好双视角可视化 + 基座/模块双备选全量重训闭环 + 审稿人灵魂三问双阶段评判 + `/goal` 自治闭环）→ `suhan-paper-writing (v3.4)`（顶会/顶刊成稿 + 三态中文审阅包），配套 `suhan-cvpr-fig (v1.2)` 绘图、`suhan-ppt-skill (v1.2)` 汇报，底层按需解耦调用 `suhan-ai-team (v2.5.0)`。

## 组件说明

| 组件 | 类型 | 位置 | 核心能力 |
|---|---|---|---|
| **Suhan AI Team** | Plugin (`v2.5.0`) | [plugins/suhan-ai-team](plugins/suhan-ai-team) | Gemini 总指挥同时并发调度单个或多个 GPT-6.3-Astra（默认 `high`），支持 `--fleet` 并发舰队、`--worktree` Git 强隔离与 `--merge` 安全合并、双边省 Token 加速引擎、项目 `tmp/` 归档与标准 Skill 接口 |
| **Suhan Paper Writing** | Skill (`v3.4`) | [skills/suhan-paper-writing](skills/suhan-paper-writing) | 通用 SOTA 顶会/顶刊论文写作技能（CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE）：核心交付 **`main.tex` + 本机实编 `main.pdf` + 六板块三篇原文并排对比文件 `exemplar_section_comparison.md` + 三态中文审阅包（`main_zh.md` + 同模板双栏 `XeLaTeX/xeCJK` 中文 PDF `build_venue_zh_pdf.py` + `.docx` `export_zh_docx.py`）**（另附论文外 `REFERENCE-AUDIT.md`）；固化 **Related Work 100% 客观中性综述**、**平行 `We <verb>` 贡献**、**Method 极简二句导语与 `module_registry`**、**全局 LaTeX 字体纯净（禁 `\texttt`/`\textsc`/公式缩字号/`pdffonts` 零 CM）**、**纯 `booktabs` 统一字号与防“自拆台”六条实验表格红队铁律**、**原子化「表上图下」双栏浮动体与 `source.zip` 干净解压复编门控**；`validate_paper_structure.py`（183 项纯标准库单测）全链路护航 |
| **Suhan Paper Research** | Skill (`v1.7`) | [skills/suhan-paper-research](skills/suhan-paper-research) | 10 步防幻觉文献调研与顶会痛点立项引擎（`v1.6` 已无损归档于 `tmp/suhan-paper-research-v1.6-backup/`）：强制每次调研精准产出 **3–4 个在 2026 年真实存在、由 2026 正式顶会/顶刊论文正文实证支撑并通过 2026 存活反证查新的核心痛点**（正式顶会与 2026 预印本硬隔离）；新增独立 **「顶会痛点审稿人委员会」**（4 盲审官 + AC + 6 项硬红线 + 5 维评分 + 3–4 痛点数量门控）正面回答“调研痛点是否足以支撑发顶会”；全面实行**顶会论文级通俗易懂中文铁律**（像优秀顶会论文引言一样平实讲清每个痛点的图 1 级画面、2026 失效因果与 3–4 痛点连贯串联动机段，人读 MD 与机读 JSON 分离、公式大白话翻译、零黑话/零超长 JSON）；配套纯标准库 `paper_scout.py`（`--anchor-year 2026`）、`research_gate.py`、`audit_workspace_deliverables.py` 全链路门控与 59 项离线单元测试，以及源码逐仓一票否决、本地复现定量诊断与 `tmp/` 无损归档 |
| **Suhan Paper Experiment** | Skill (`v1.4`) | [skills/suhan-paper-experiment](skills/suhan-paper-experiment) | 论文三部曲中游实验引擎（28 个文件，新增 `references/module-fault-diagnosis-protocol.md`；`v1.3` 已无损归档于 `tmp/suhan-paper-experiment-v1.3-backup/`，100% 向后兼容 `v1.0/v1.1/v1.2/v1.3`）：承接 `suhan-paper-research v1.7` 调研 MD 与痛点，延续**原创自研硬约束**、**数学逻辑解释 + 公式即刻大白话翻译**、**基座与模块双备选全量训练+消融重训闭环**（原生支持 TPAMI/IJCV/JMLR/T-RO 等顶刊）及**双阶段审稿人委员会强制“灵魂三问”**；`v1.4` 全面升级四大实证与诊断铁律：① **基于真实实验结果的模块故障诊断与 6 要素标准化表达卡**（严禁拍脑袋臆测，`HEALTHY`/`PARTIAL_FAULT`/`FAULT_CONFIRMED` 必须强绑 `experiment_ledger.jsonl` 真实试次编号与观测指标，无实测探针仅标 `INCONCLUSIVE`，保护已证实健康的模块并只对病灶精准单点修复）；② **开工前「模块故障诊断矩阵」与判别力自检**（按模型关键部件预先设想潜在故障、探针/对照、出问题后的可观测症状与跨部件判别排除规则，`module_diagnostic_matrix[]`）；③ **真实性压倒效率红线**（`authenticity_vs_efficiency_policy`，效率技巧仅限早期排雷，凡影响真实性的临时妥协须透明登记并由完整数据与全量训练替代定论）；④ **双视角痛点解决可视化预设与代码埋钩子**（开工前同步规划「数据集如何被模型一步步处理」`dataset_processing` 与「数据集表现如何一步步变好」`progressive_improvement` 两大视角及 `required_logging_hooks[]`，自动透传至 `writing_handoff/figure_blueprints.json`）；配套 `exp_gate.py check-plan --strict-v14`（自动涵盖 `--strict-v13` 与原创性审计）、8 项一票否决硬闸门、**SHA-256 哈希链防篡改台账 `experiment_ledger.jsonl`** 与原生 **Antigravity `/goal` 长程自治循环**，1:1 输出直供 `suhan-paper-writing v3.4` 与 `suhan-cvpr-fig v1.2` 的 `writing_handoff/` 交付包 |
| **Suhan PPT Skill** | Skill (`v1.2`) | [skills/suhan-ppt-skill](skills/suhan-ppt-skill) | 科研汇报 100% 原生可编辑 PPTX 技能：**用户自有模板优先**直接非破坏式修改（不设默认极简成电蓝），内置 UESTC 三套备选风格、论文溯源术语、纯黑 CVPR 三线表、指标备注、Google Scholar `Times New Roman` 参考文献、**联动 `suhan-cvpr-fig` 嵌入顶会级原生可编辑主图/模块图**、零依赖 OOXML 硬审计与前代迭代自动归档至项目 `tmp/` |
| **Suhan CVPR Fig** | Skill (`v1.2`) | [skills/suhan-cvpr-fig](skills/suhan-cvpr-fig) | CVPR/ICLR/NeurIPS 顶会论文主图与模块图双轨闭环技能：支持 **Mode A 从零生图（`fig.lingyansci.com` 参考 + GPT Image 2.5 `sunburst`/`flare` + Gemini 7 维质检 + Astra 原生 `.pptx` 重构）** 与 **Mode B 用户自有 `.pptx` 原稿非破坏式精修**；内置 **`T6` Editorial Oral 模板**、**无顶栏大标题 & 去公式墙美学门控**、**箭杆数学回缩防穿透修复**、多页渲染（`render --slide/--all-slides`）、**紧裁剪纯矢量 PDF 导出（`export-pdf --tight`）**、参考色板提取（`extract-palette`）、无损 `merge` 及防渐变/防缺字/防圆帽箭头 OOXML 硬审计（63 项单测） |

## 统一版本迭代归档约定（`tmp/`）

以上六个组件均遵循统一的**非破坏性迭代归档规范**：每次使用 Skill / 插件进行更新迭代并验证新版本产物后，所有被替代的**废弃文件、老旧文件与前代版本文件**统一移入**该项目目录内的 `tmp/` 文件夹**（按工具分子目录存放并防同名覆盖），不直接永久删除，也不移入系统废纸篓。

## 本地安装 / 恢复参考

```bash
# 1. 恢复 suhan-ai-team 插件与派活脚本
mkdir -p ~/.gemini/config/plugins ~/.local/bin
cp -R plugins/suhan-ai-team ~/.gemini/config/plugins/suhan-ai-team
cp plugins/suhan-ai-team/scripts/ask-sol ~/.local/bin/ask-sol
chmod +x ~/.local/bin/ask-sol

# 2. 恢复科研 Skills
mkdir -p ~/.gemini/config/skills
cp -R skills/suhan-paper-writing ~/.gemini/config/skills/suhan-paper-writing
cp -R skills/suhan-paper-research ~/.gemini/config/skills/suhan-paper-research
cp -R skills/suhan-paper-experiment ~/.gemini/config/skills/suhan-paper-experiment
cp -R skills/suhan-ppt-skill ~/.gemini/config/skills/suhan-ppt-skill
cp -R skills/suhan-cvpr-fig ~/.gemini/config/skills/suhan-cvpr-fig

# 3. 为 suhan-cvpr-fig 配置本机密钥（勿提交至仓库）
cp ~/.gemini/config/skills/suhan-cvpr-fig/.env.example ~/.gemini/config/skills/suhan-cvpr-fig/.env
chmod 600 ~/.gemini/config/skills/suhan-cvpr-fig/.env
# 编辑 .env 填入 SPACETIMEAI_API_KEY

# 4. 安装轻量依赖（供 suhan-ppt-skill 与 suhan-cvpr-fig 可编辑 PPTX 重构使用）
pip install python-pptx Pillow
```
