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
    ├── suhan-paper-writing/      # 通用 SOTA 顶会/顶刊论文写作技能 (v3.3：核心四件套 + >=30 实引文献 + 完整中文稿 + 逐句真仿写 + 0 问句)
    ├── suhan-paper-research/     # 普适科研文献深度调研、红队审查与全开源落地技能 (v1.0004)
    ├── suhan-ppt-skill/          # 科研论文汇报 PPTX 技能（用户自有模板优先 + 三套 UESTC 备选模板）
    └── suhan-cvpr-fig/           # CVPR/ICLR/NeurIPS 论文主图与模块图闭环绘制 + 原生可编辑 PPTX 重构技能 (v1.1：内置 T6 模板与 merge)
```

## 组件说明

| 组件 | 类型 | 位置 | 核心能力 |
|---|---|---|---|
| **Suhan AI Team** | Plugin (`v2.5.0`) | [plugins/suhan-ai-team](plugins/suhan-ai-team) | Gemini 总指挥同时并发调度单个或多个 GPT-6.3-Astra（默认 `high`），支持 `--fleet` 并发舰队、`--worktree` Git 强隔离与 `--merge` 安全合并、双边省 Token 加速引擎、项目 `tmp/` 归档与标准 Skill 接口 |
| **Suhan Paper Writing** | Skill (`v3.3`) | [skills/suhan-paper-writing](skills/suhan-paper-writing) | 通用 SOTA 顶会/顶刊论文写作技能（CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE）：核心交付 **`main.tex` + 本机实编 `main.pdf` + 六板块三篇原文并排对比文件 `exemplar_section_comparison.md` + 完整等义中文 Markdown 翻译稿 `main_zh.md`**（另附论文外谷歌学术引文核验清册 `REFERENCE-AUDIT.md`）；支持第三方框架降权与多数据集剖析（`repo_analyzer.py`）、自动导出三篇标杆分段原文 `exemplar_sections.json`（`exemplar_scout.py`）、逐段逐句风格仿写与 **10-gram 零抄袭硬检**；`validate_paper_structure.py`（纯标准库单测全覆）自动硬检 **全篇 ≥ 30 篇去重实引 / 中文翻译稿完整同步 / 全文 0 问句 / 一式一行一序号 / 正文轻行内公式 / 会刊全长篇幅 / Conclusion 末句具体 Limitation**，配合 Stage 2 与 Gemini 终审逐条落实 **Google Scholar 定位溯源与官方出版纠错（零绕过验证码/零伪称）** 与项目 `tmp/` 归档 |
| **Suhan Paper Research** | Skill (`v1.0004`) | [skills/suhan-paper-research](skills/suhan-paper-research) | 9 步防幻觉文献调研与双路并发红队审查（四源检索 `paper_scout.py` + 顶会/预印本硬隔离 + 源码逐仓一票否决筛查 + 本地复现日志离线定量诊断 + 硬件可行性与先证伪后重训闸门 + 零断链交付审计 `audit_workspace_deliverables.py` + 前代自动归档 `tmp/`，内置 VLN 21 篇预设库） |
| **Suhan PPT Skill** | Skill (`v1.2`) | [skills/suhan-ppt-skill](skills/suhan-ppt-skill) | 科研汇报 100% 原生可编辑 PPTX 技能：**用户自有模板优先**直接非破坏式修改（不设默认极简成电蓝），内置 UESTC 三套备选风格、论文溯源术语、纯黑 CVPR 三线表、指标备注、Google Scholar `Times New Roman` 参考文献、**联动 `suhan-cvpr-fig` 嵌入顶会级原生可编辑主图/模块图**、零依赖 OOXML 硬审计与前代迭代自动归档至项目 `tmp/` |
| **Suhan CVPR Fig** | Skill (`v1.1`) | [skills/suhan-cvpr-fig](skills/suhan-cvpr-fig) | CVPR/ICLR/NeurIPS 顶会论文主图与模块图全链路闭环技能：Gemini 读论文/源码 + 在线检索 `fig.lingyansci.com` 同领域参考图定蓝图 → GPT Image 2.5 (`sunburst`/`flare`) 生图与多轮局部 `edit` 精修 → Gemini 7 维视觉质检 → GPT-6.3-Astra 重构 **100% 原生可编辑 `.pptx`**（**内置 `T6` Editorial Oral 开放白底 + 底部三联放大框模板、全套原生矢量原语、`pptx_toolkit.py merge` 多图 `1.0×` 无损合并**、OOXML 防伪审计、旋转文本渲染预览与 `tmp/fig-iterations/` 归档） |

## 统一版本迭代归档约定（`tmp/`）

以上五个组件均遵循统一的**非破坏性迭代归档规范**：每次使用 Skill / 插件进行更新迭代并验证新版本产物后，所有被替代的**废弃文件、老旧文件与前代版本文件**统一移入**该项目目录内的 `tmp/` 文件夹**（按工具分子目录存放并防同名覆盖），不直接永久删除，也不移入系统废纸篓。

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
cp -R skills/suhan-ppt-skill ~/.gemini/config/skills/suhan-ppt-skill
cp -R skills/suhan-cvpr-fig ~/.gemini/config/skills/suhan-cvpr-fig

# 3. 为 suhan-cvpr-fig 配置本机密钥（勿提交至仓库）
cp ~/.gemini/config/skills/suhan-cvpr-fig/.env.example ~/.gemini/config/skills/suhan-cvpr-fig/.env
chmod 600 ~/.gemini/config/skills/suhan-cvpr-fig/.env
# 编辑 .env 填入 SPACETIMEAI_API_KEY

# 4. 安装轻量依赖（供 suhan-ppt-skill 与 suhan-cvpr-fig 可编辑 PPTX 重构使用）
pip install python-pptx Pillow
```
