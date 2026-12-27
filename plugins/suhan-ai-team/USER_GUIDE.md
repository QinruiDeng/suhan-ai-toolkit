# Suhan AI Team 使用说明书（v2.1）

这份说明书专门面向你的日常科研与开发场景（**AI 算法 / 深度学习 / 机器学习 / 具身智能 + PyTorch**），教你如何用最省心的方式驱动 **Gemini（总指挥）+ GPT（Astra / Sol 执行官）**，以及如何与论文写作等其他独立 Skill 解耦联动。

---

## 一、先看懂角色分工（你只需要做 3 件事）

在这套工作流里，团队分成三层：

| 角色 | 负责的事 | 不负责的事 |
| :--- | :--- | :--- |
| **你（老板）** | **提需求、拍板、验收** | 不用自己写复杂提示词、不用手敲底层派活命令 |
| **Gemini 4 Neon（唯一 Leader / 总指挥）** | 理需求、定架构与实验方案、**自主决定调用 Astra 还是 Sol**、把你的大白话编译成高精度任务单、做小改动、整合验收、用人话汇报 | 不把决策权让给 GPT |
| **GPT（Codex CLI：Astra / Sol 执行官）** | 按总指挥下发的任务单闷头落地：**Astra** 写 PyTorch 代码/训练评测脚本/仿真工程；**Sol** 做代码与公式终审、出参考图、联网查文献 | 不擅自改架构、不顺手加没要求的功能、不编造实验指标 |

> **核心原则**：Gemini 是唯一老大，GPT 只管执行与如实反馈阻断项，绝不让 GPT 反客为主带偏你的研究方案。

---

## 二、日常怎么用（你平时只管说人话）

### 1. 每次开机/换环境先测通
在 Antigravity 对话框里直接输入：
> 「检查一下」

Gemini 会自动运行 `bash ~/.local/bin/ask-sol --check`，如果返回 **「GPT 已接通」**，说明本机 Codex CLI 和登录状态一切正常。

---

### 2. 小事直接提（不走重流程）
像改几十行以内的代码、改几个字、修一个显而易见的小 Bug，直接告诉 Gemini，它会自己直接改完，不会绕一圈派给 GPT。

---

### 3. 大任务 / 科研实验的标准 7 步流程
当你布置一个完整的算法实现、PyTorch 训练管线或具身仿真任务时，Gemini 会自动按以下顺序推进（不会跳步）：

1. **理需求**：对齐一句话目标、必做/后做清单；不确定的标「待确认」，不瞎猜。
2. **出参考图（按需）**：如果涉及 3D 场景、具身仿真布局或论文架构图，先调 `Sol` 出参考图定构图。
3. **搭框架**：拆模块、标明每块用 `Astra` 还是 `Sol`、写死输入/输出与 **PyTorch 张量 Shape 契约**、列可逐条检查的验收标准和风险点。
4. **停下来等你拍板**：你确认“按这个方案开工”之前，不会乱动代码。
5. **派活开工**：Gemini 自动先用 `gpt-prompt-architect` 把任务单编译成 GPT 专用提示词（自动附带随机种子可复现、先跑通最小 sanity check、禁改超参等硬约束），再派给 GPT 干活；GPT 交回后，Gemini 会**亲自读改动并跑测试**，不轻信汇报。
6. **Sol 独立终审**：在只读模式下逐条核查 `git diff` 与验收标准，只修 `【挡上线】` 的致命问题（如算错指标、维度错配、不可复现、丢数据），最多审 2 轮，还不过就交给你拍板。
7. **用人话交付**：告诉你做成了什么、指标/效果有什么变化，未完成项或需要你亲自确认的单独列出。

#### 💬 科研场景对话示例
- **写 PyTorch 模型与实验**：
  > 「在 `/path/to/my-project` 里实现一个基于 PyTorch 的多模态融合模块，输入是图像特征 `[B, C, H, W]` 和状态向量 `[B, D]`，先帮我理一下接口和消融实验方案，等我拍板后再让 Astra 写代码并跑通单 batch sanity check。」
- **让 GPT 查文献/核对细节**：
  > 「帮我用 Sol 联网查一下最近两年 VLA 领域里关于 action chunking 的代表论文，列出出处链接和核心差异。」
- **单纯优化给 GPT 的提示词**：
  > 「帮我把下面这段大白话改写成给 GPT 用的精准提示词：……」

---

## 三、共享项目空间 & 会话自动续接（策略 A）

你在 Antigravity 和 Codex 桌面端打开的是**同一个本地项目文件夹**，脚本已经为你配置了自动会话绑定：

- **默认自动续接（策略 A）**：
  - 派活到 `<项目目录>` 时，脚本会先查 `~/.ask-sol/sessions.json`，如果没有记录，会自动扫描本机 `~/.codex/sessions/` 精确匹配同目录会话（**兼容你在 Codex 桌面端里给同一个项目开过的对话**）。
  - 找到就自动在同一个项目会话里继续布置任务，不用反复解释项目背景；找不到就自动新建并记录绑定。
- **什么时候重开新会话？**
  - 如果一个项目的旧会话聊太长变杂了，或者你要做完全不相关的支线实验，直接跟 Gemini 说：**「这个任务给 Codex 开个新会话（`--new`）」** 即可。
- **查看当前目录绑定了哪个会话**：
  ```bash
  bash ~/.local/bin/ask-sol --session-info /path/to/your/project
  ```

---

## 四、与其他 Skill 解耦联动（以论文写作 Skill 为例）

你的论文写作 Skill（`internal-paper-writing-v2-1`）与 `gpt-codex-team` 是**完全独立安装的**，两者互不耦合，但可以通过标准接口随时串联调用。

### 4 个高频科研联动玩法（你直接用自然语言指挥即可）

1. **PyTorch 实验跑完 → 直接写论文实验章节**
   - 先由 `gpt-codex-team`（Astra）在项目目录跑完训练/消融实验并生成数据表与实验图，结果会自动记录在 `<项目目录>/.ask-sol/last-result.json`。
   - 接着说：**「调用论文写作 skill，读取刚才的真实实验结果，把消融实验这一节写进 `main.tex` 和中文稿。」**
2. **写论文时需要核验参考文献 → 调 Sol 联网查证**
   - 直接说：**「用论文写作 skill 检查 `references.bib`，需要联网核验正式出版状态和 DOI 的部分，通过标准接口派给 Sol 查。」**
3. **写论文需要架构图/概念示意图 → 调 Sol 出参考图**
   - 先用论文写作 skill（`scientific-figure-prompts.md`）生成规范的科研绘图提示词，再说：**「把这段图提示词通过 `ask-sol --image` 派给 Sol 生成 2-3 版参考图。」**
4. **论文改完一版 → 让 Sol 做独立红队审稿（只看不改）**
   - 直接说：**「把当前论文目录和这几张 PDF 页面截图通过 `ask-sol --review --attach` 派给 Sol，对照论文写作 skill 的验收清单做一次只读审稿，只报挡上线问题。」**

### 以后你新装其他 Skill 时怎么联动？
任何新 Skill 只要通过以下标准接口调用 `ask-sol`，就能立刻复用 Astra / Sol 能力（完整字段说明见 `INTERFACES.md`）：
- `--spec <task.json|md>`：用文件传任务单（避免长文本转义问题）
- `--model astra|sol`：指定执行模型
- `--attach <图片路径>`：附带图片（公式截图、曲线图、报错图、PDF 渲染页，可传多个）
- `--json`：返回机器可直接解析的结构化 JSON
- `--caller <skill名>`：标记调用方 Skill 名称
- **自动落盘产物**：`<项目目录>/.ask-sol/last-result.json` 与 `last-report.md`（已自动写入 `.git/info/exclude`，不会污染 `git status`）

---

## 五、常用命令速查表（平时由 Gemini 自动调，供你备查）

```bash
# 1. 检查 GPT 连通性（默认 Astra；可加 --model sol 测 Sol）
bash ~/.local/bin/ask-sol --check
bash ~/.local/bin/ask-sol --check --model sol

# 2. 派活写代码/跑实验（默认 Astra，同目录自动续接会话）
bash ~/.local/bin/ask-sol /path/to/project "你的任务"

# 3. 强制为该目录开全新会话
bash ~/.local/bin/ask-sol --new /path/to/project "你的任务"

# 4. 指定模型（astra 或 sol）与推理强度（low / medium / high）
bash ~/.local/bin/ask-sol --model sol --effort high /path/to/project "严谨推导任务"

# 5. 只读终审（目录须是 git 仓库，默认 Sol）
bash ~/.local/bin/ask-sol --review /path/to/project "验收标准：..."

# 6. 生成参考图（默认 Sol，存进 <目录>/images/）
bash ~/.local/bin/ask-sol --image /path/to/project "画面要求"

# 7. 联网查文献/资料（默认 Sol，附来源网址）
bash ~/.local/bin/ask-sol --research /path/to/project "调研问题"

# 8. Skill 联动调用（任务单文件 + 附图 + 结构化 JSON 输出）
bash ~/.local/bin/ask-sol --spec task.json --attach fig1.png --caller internal-paper-writing-v2-1 --json

# 9. 查询项目目录当前绑定的 Codex 会话
bash ~/.local/bin/ask-sol --session-info /path/to/project

# 10. 实时检测 GPT 是否已输出完毕（告别空等）
bash ~/.local/bin/ask-sol --status /path/to/project

# 11. 手动将老旧/废弃/前代对话版本移入 <项目目录>/tmp/suhan-ai-team/（平时每次派活也会自动触发）
bash ~/.local/bin/ask-sol --cleanup /path/to/project

# 12. 重大版本升级（版本号从 v1.000x 升为 v2.0000）
bash ~/.local/bin/ask-sol --bump major /path/to/project "大版本重构任务"
```

### 多 Astra 并发指挥与 Worktree 隔离说明（v2.5.0 新增）
- **什么时候会同时开多个 Astra？** 当一个科研/工程大任务可以拆成互不耦合的子块（如编码器模块 + 数据管线 + 评测脚本，或多路线文献调研）时，Gemini 会在拍板阶段给出并行拆解方案，经你确认后用 `ask-sol --fleet` 或多个 `--worker --worktree` 同步开工加速。
- **会互相改乱代码吗？** 不会。Git 仓库下多个写手默认在各自独立的 `.ask-sol/worktrees/<worker>` 分支干活，非 Git 或共享目录写手会强制校验 `owned_paths` 互不重叠；完工后 Gemini 先看一屏联合交接卡 `.ask-sol/fleet-digest.md`，再用 `ask-sol --merge` 安全合入主分支（合并前自动把各分支 patch 备份到 `<项目目录>/tmp/suhan-ai-team/worktrees/`），最后跑通集成测试并统一终审。
- **并发度可控**：默认 `--max-parallel 3`（可按需调大或调小），且所有并发 Astra 默认保持 `--effort high` 不降级。

### 双边省 Token 与加速机制（v2.4.0 · 严格保留 Astra `high` 推理强度）
- **Lean + Fast 默认开启**：`ask-sol` 默认保留 `gpt-6.3-astra` + `--effort high`，无头批处理时自动关闭无关及受审批阻塞的插件/MCP、开启 `model_verbosity="low"` 与 `service_tier="fast"`（Codex 桌面端交互仍保留 `agy-dart`，如需在 `ask-sol` 启用可加 `--with-mcp`）。
- **去程零 Token 预打包（`--pack`）**：加 `--pack auto` 或 `--pack "model.py,train.py:1-120"` 直接把本地 Python AST 符号骨架和行号锚点送给 Astra；`--review` 自动预打包精简 `git diff`。
- **回程极简交接卡（`last-digest.md`）**：默认通过 `--output-schema` 强制 Astra 返回结构化字段，并由脚本在本地拼出 ≤2500 字的 `<项目目录>/.ask-sol/last-digest.md`（附真实 Token 数与去噪日志），让 Gemini 只读 1 屏即可验收。
- **KV-Cache 保护**：`resume` 续接同会话时不再重复拼入 `$RULES`；单次独立审稿/调研/自检默认无痕 `--ephemeral`。

### 自动对话留档与前代文件归档至 `tmp/` 说明（v2.3 更新）
- **实时状态追踪**：派活开始即写入 `<项目目录>/.ask-sol/status.json`，后台超时通知（60–90 秒）一到，Gemini 会立刻用 `--status` 核验 GPT 是否已完成，不再干等。
- **自动对话 MD 文件**：每次任务完成后自动生成 `<项目目录>/.ask-sol/dialogs/dialog_v1.0001.md`（依次递增 `v1.0002`…），完整记录总指挥任务单、GPT 汇报、变更文件、归档至 `tmp/` 的清单与日志摘要。
- **老旧/废弃/前代文件统一移入项目 `tmp/`（不直接删除）**：每次更新迭代时，被替代的前代版本文件、老旧对话文件（默认活动目录仅保留最新 **1** 版，可用环境变量 `ASK_SOL_KEEP_VERSIONS` 调整）与废弃 `*.tmp` 文件会自动移入 **`<项目目录>/tmp/suhan-ai-team/`**（全局过期日志移入 `~/.ask-sol/tmp/`），绝不永久删除，也绝不误动你的源码、数据集和模型权重。

---

## 六、文件位置与常见问题

### 关键文件清单
- **插件管理入口**：在 Antigravity 中点击 `Suhan AI Team`（`suhan-ai-team`）插件页，可一键启用/停用整套规则与技能。
- **插件目录**：`~/.gemini/config/plugins/suhan-ai-team/`
  - `rules/AGENTS.md`：总指挥规则与 7 步流程
  - `skills/gpt-prompt-architect/SKILL.md`：提示词编译 Skill
  - `INTERFACES.md`：Skill 联动接口规范
  - `USER_GUIDE.md`：本使用说明书
- **派活脚本**：`~/.local/bin/ask-sol`（日志存放在 `~/.ask-sol/`）
- **独立论文写作 Skill**：`~/.gemini/config/skills/internal-paper-writing-v2-1/SKILL.md`

### 常见问题
1. **提示“Codex 未登录”**：打开 Mac 上的 **ChatGPT 桌面版**确认已登录，再运行「检查一下」。
2. **提示“不是 git 仓库”**：`--review` 模式需要基于 `git diff` 审查改动；在新项目目录里先执行一次 `git init && git add . && git commit -m "init"` 即可。
3. **不想让某次对话套用总指挥规则**：在 Antigravity 插件管理页临时关闭 `gpt-codex-team` 即可（立即生效，无需重启；用完随时再打开）。
