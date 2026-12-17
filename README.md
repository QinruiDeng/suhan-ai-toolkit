# Suhan AI Toolkit

面向人工智能算法、深度学习（PyTorch）、具身智能科研写作与多模型协作的个人 Skill 与插件合集。

## 目录结构

```text
suhan-ai-toolkit/
├── plugins/
│   └── suhan-ai-team/            # 双模型科研协作插件 (v2.2.0)
│       ├── plugin.json           # 插件清单
│       ├── rules/AGENTS.md       # 总指挥与执行官协作规则
│       ├── skills/gpt-prompt-architect/  # GPT-6.3-Astra 专用提示词编译器
│       ├── scripts/ask-sol       # 派活与会话管理脚本
│       ├── INTERFACES.md         # 跨 Skill 联动标准接口规范
│       └── USER_GUIDE.md         # 使用手册
└── skills/
    ├── suhan-paper-writing/      # IEEE 视觉论文写作与审稿技能 (v2.0001 / v2.1)
    ├── suhan-paper-research/     # 普适科研文献深度调研与选题雷达技能 (v1.0002)
    └── suhan-ppt-skill/          # 科研论文汇报 PPTX 技能（用户自有模板优先 + 三套 UESTC 备选模板）
```

## 组件说明

| 组件 | 类型 | 位置 | 核心能力 |
|---|---|---|---|
| **Suhan AI Team** | Plugin (`v2.3.0`) | [plugins/suhan-ai-team](plugins/suhan-ai-team) | Gemini 总指挥 + GPT-6.3-Astra (`medium`/`high`/`xhigh`) 协作插件，支持共享项目会话续接、状态追踪、对话归档、前代文件自动归档至项目 `tmp/` 与标准 Skill 接口 |
| **Suhan Paper Writing** | Skill (`v2.2`) | [skills/suhan-paper-writing](skills/suhan-paper-writing) | 基于「问题—机制—证据」的 IEEE 检测/分割论文撰写、反防御性写作检查、全量文献核验、双语同步与更新后旧版自动归档至项目 `tmp/` |
| **Suhan Paper Research** | Skill (`v1.0003`) | [skills/suhan-paper-research](skills/suhan-paper-research) | 9 步防幻觉文献调研（四源检索 `paper_scout.py` + 1–5 大类动态聚类 + 5 项硬性证据卡 + Research Gap 雷达 + 前代报告自动归档至项目 `tmp/`，内置 VLN 21 篇精读预设库） |
| **Suhan PPT Skill** | Skill (`v1.1`) | [skills/suhan-ppt-skill](skills/suhan-ppt-skill) | 科研汇报 100% 原生可编辑 PPTX 技能：**用户自有模板优先**直接非破坏式修改（不设默认极简成电蓝），内置 UESTC 三套备选风格、论文溯源术语、纯黑 CVPR 三线表、指标备注、Google Scholar `Times New Roman` 参考文献、零依赖 OOXML 硬审计与前代迭代自动归档至项目 `tmp/` |

## 统一版本迭代归档约定（`tmp/`）

以上四个组件均遵循统一的**非破坏性迭代归档规范**：每次使用 Skill / 插件进行更新迭代并验证新版本产物后，所有被替代的**废弃文件、老旧文件与前代版本文件**统一移入**该项目目录内的 `tmp/` 文件夹**（按工具分子目录存放并防同名覆盖），不直接永久删除，也不移入系统废纸篓。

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

# 3. 安装 suhan-ppt-skill 轻量依赖
pip install python-pptx Pillow
```
