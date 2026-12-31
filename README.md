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
    ├── suhan-paper-research/     # 普适科研文献深度调研、红队审查、原创性边界预检与全开源落地技能 (v1.5)
    ├── suhan-paper-experiment/   # 顶会论文受控迭代实验、通俗规划、原创性反套壳门控、全量训练优先、双阶段审稿人评判与 /goal 自治闭环技能 (v1.2)
    ├── suhan-paper-writing/      # 通用 SOTA 顶会/顶刊论文写作技能 (v3.4：中性 Related Work + 字体/booktabs/表格红队 + 三态中文审阅包 + 183 单测)
    ├── suhan-ppt-skill/          # 科研论文汇报 PPTX 技能（用户自有模板优先 + 三套 UESTC 备选模板）
    └── suhan-cvpr-fig/           # CVPR/ICLR/NeurIPS 论文主图与模块图闭环绘制 + 原生可编辑 PPTX 与纯矢量 PDF 导出技能 (v1.2)
```

> **论文三部曲（Paper Trilogy）端到端闭环**：`suhan-paper-research (v1.5)`（真实痛点 + 原创性边界预检 + 顶会开源方案 + 最小证伪规格）→ **`suhan-paper-experiment (v1.2)`**（人话规划 + 原创性反套壳硬闸门 + 全量训练优先 + 创新模块受控迭代 + 6 维兼容性诊断 + 事前/事后双阶段审稿人评判 + `/goal` 自治闭环）→ `suhan-paper-writing (v3.4)`（顶会成稿 + 三态中文审阅包），配套 `suhan-cvpr-fig (v1.2)` 绘图、`suhan-ppt-skill (v1.2)` 汇报，底层按需解耦调用 `suhan-ai-team (v2.5.0)`。

## 组件说明

| 组件 | 类型 | 位置 | 核心能力 |
|---|---|---|---|
| **Suhan AI Team** | Plugin (`v2.5.0`) | [plugins/suhan-ai-team](plugins/suhan-ai-team) | Gemini 总指挥同时并发调度单个或多个 GPT-6.3-Astra（默认 `high`），支持 `--fleet` 并发舰队、`--worktree` Git 强隔离与 `--merge` 安全合并、双边省 Token 加速引擎、项目 `tmp/` 归档与标准 Skill 接口 |
| **Suhan Paper Writing** | Skill (`v3.4`) | [skills/suhan-paper-writing](skills/suhan-paper-writing) | 通用 SOTA 顶会/顶刊论文写作技能（CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE）：核心交付 **`main.tex` + 本机实编 `main.pdf` + 六板块三篇原文并排对比文件 `exemplar_section_comparison.md` + 三态中文审阅包（`main_zh.md` + 同模板双栏 `XeLaTeX/xeCJK` 中文 PDF `build_venue_zh_pdf.py` + `.docx` `export_zh_docx.py`）**（另附论文外 `REFERENCE-AUDIT.md`）；固化 **Related Work 100% 客观中性综述**、**平行 `We <verb>` 贡献**、**Method 极简二句导语与 `module_registry`**、**全局 LaTeX 字体纯净（禁 `\texttt`/`\textsc`/公式缩字号/`pdffonts` 零 CM）**、**纯 `booktabs` 统一字号与防“自拆台”六条实验表格红队铁律**、**原子化「表上图下」双栏浮动体与 `source.zip` 干净解压复编门控**；`validate_paper_structure.py`（183 项纯标准库单测）全链路护航 |
| **Suhan Paper Research** | Skill (`v1.5`) | [skills/suhan-paper-research](skills/suhan-paper-research) | 9 步防幻觉文献调研与双路并发红队审查（四源检索 `paper_scout.py` + 顶会/预印本硬隔离 + 源码逐仓一票否决筛查 + 本地复现日志离线定量诊断 + **原创性边界与反套壳/换基座预检（8 大审稿防拒底线）** + 硬件可行性与先证伪后重训闸门 + 零断链交付审计 `audit_workspace_deliverables.py` + 前代自动归档 `tmp/`，内置 VLN 21 篇预设库） |
| **Suhan Paper Experiment** | Skill (`v1.2`) | [skills/suhan-paper-experiment](skills/suhan-paper-experiment) | 论文三部曲中游实验引擎（27 个文件，前代已带 `SHA256SUMS.txt` 无损归档于 `tmp/`）：承接 `suhan-paper-research v1.5` 痛点与候选开源方案，固化**面向用户的通俗中文规划与评审文档**（`experiment-plan-template.md` / `experiment-review-report-template.md` + `exp_gate.py check-plan --strict-originality` 严禁长段原始 JSON 与内部黑话泄漏）、**全量训练优先默认范式（`full_train_first` + `S2_full_ablation` + `full_training` 门控，`S1_sanity` 覆盖训练+评测导入+DDP `forward()` 路由四项必检）**、**多基座（`backbones[]`）+ 一句人话痛点 + 逐痛点首选/备选方法 + 组合全量消融清单**；内置 **事前/事后双阶段审稿人委员会**与 **8 项一票否决硬闸门**（新增 **`VETO_INCREMENTAL_OR_DERIVATIVE` 原创性、耦合深度与同基座对照防套壳红线** + `top_venue_readiness` 顶会达标评判做 6 态确定性路由）、**SHA-256 哈希链防篡改台账 `experiment_ledger.jsonl`**（127 项纯标准库单测）与原生 **Antigravity `/goal` 长程自治循环**，1:1 输出直供 `suhan-paper-writing v3.4` 与 `suhan-cvpr-fig v1.2` 的 `writing_handoff/` 交付包 |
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
