---
name: gpt-prompt-architect
description: 将口语化、模糊的中英文需求转化为面向 GPT-6.3-Astra (Codex CLI) 的高精度、低冗余专用 Prompt，并按任务难度匹配 medium/high/xhigh 推理强度；适配 AI/深度学习/PyTorch/具身智能科研任务，并提供与其他 Skill 联动的标准任务单接口。每当用户要求写或优化给 GPT 的指令/提示词、跟 GPT 发指令 (派活)、其他 Skill 需要调用 GPT-6.3-Astra 执行子任务，或提到 GPT 听不懂、答非所问、擅自脑补、胡编乱造、停在半路时，都必须触发本技能。
---

# gpt-prompt-architect（Antigravity → GPT-6.3-Astra 专用版）

基于前沿推理模型（GPT-6.3-Astra / Codex CLI）实证最佳实践设计：对冲五大失效模式（过度字面化、模糊词静默锁定、过度脚手架干扰原生推理、长上下文衰减、缺少闭环校验导致半途而废）。

> **决策权与强制模型声明**：
> - Gemini 是唯一 Leader（定方案、定接口、定验收标准、定 `--effort` 档位）；
> - 所有派活强制路由至 **`gpt-6.3-astra`** 且推理强度 **强制 `>= medium`（`medium` / `high` / `xhigh`）**；
> - 编译出的 Prompt 必须把 GPT-6.3-Astra 锁定在“严格执行官”定位，禁止其擅自修改既定架构或接口。

## Step 1 拆解需求，补齐隐含条件（Less is More 原则）
- **一单一事**：一条 Prompt 对应一个核心交付物；多个不相关目标先拆分。
- **反过度脚手架（关键）**：GPT-6.3-Astra 具备原生自适应推理能力，**严禁**写“请一步步思考”“请展示你的推理过程”“请认真仔细”或强行规定冗长思考模板——这会与模型内部推理循环冲突并导致提前截断。
- **缺阻塞性信息**：用途、输入文件或验收口径缺失时先确认；次要细节用最简可逆默认假设并在开头一行写明。

## Step 2 匹配 GPT-6.3-Astra 推理强度（默认 `high`，严格 `>= medium`）
由 Leader 指定 `--effort`（**默认保持 `high`，绝不使用 `none` 或 `low`**）：
- **`--effort high`（默认）**：PyTorch 模型与训练/评测脚本、常规功能开发、具身仿真与控制落地、联网深度文献核验、严谨代码/公式终审、科研配图。
- **`--effort medium`**：仅在用户明确要求轻量提速的极简工具脚本/纯局部小修时显式选用。
- **`--effort xhigh`**：跨多文件大型架构重构、复杂 RL/分布式训练攻关、顽固并发/数值 Bug 根因排查、长程深度自主调试。
  - *铁律*：高强度（`high`/`xhigh`）必须配**极度清晰的目标与边界**；模糊需求配 `xhigh` 只会花更多 token 原地打转。

> **双边省 Token 与加速配合**：派活时由 `ask-sol` 默认启用 Lean + Fast + `--output-schema` 极简交接卡（严格保留 `high` 推理深度，且无头模式自动屏蔽受审批阻塞的外部 MCP 避免无效重试），并在涉及具体代码文件时加 `--pack auto` 或 `--pack "file.py:start-end"`。

## Step 3 用「四段式高信噪比结构 + 按需 XML」编译
Antigravity 传给 GPT-6.3-Astra 的任务单以 **Goal / Context / Constraints / Done When（闭环验证）** 四大支柱为核心，按需组装、不堆空标签：

```markdown
# Goal & Role
你是严格执行官 (GPT-6.3-Astra)，向总指挥 (Gemini) 汇报。唯一交付物：[1-2 句写清最终目标与终态]。

# Context
- 工作区与关键文件：[直接给真实相对/绝对路径、关键函数/行号或报错日志，优先引导模型自行读取而非大段粘贴]
- 固定接口契约：[输入/输出、张量 Shape、CLI 参数、JSON Schema — 禁止修改]

# Constraints
- [肯定、直接的祈使句：架构边界、禁止触碰的文件/模块、依赖限制、要一并同步改动的同类位置]
- [先探后改 + 省 Token 定位：优先依据预打包的 `<context_pack>` 与原生高效命令（`rg` / `sed -n` / `apply_patch`）精准定位最小化读取，避免整文件盲读或打印冗长日志]
- [旧版归档：更新迭代产生的废弃文件、老旧文件与前代版本文件统一移入 `<项目目录>/tmp/`（保留子目录或版本号便于追溯），禁止直接永久删除]

# Done When (Closed-Loop Verification)
- [必须执行的本地验证命令，例如 pytest / 单 batch 前向反向 sanity check / 一致性校验脚本]
- [失败自治策略：若验证失败，读取真实报错并自主定位修复（最多 3 轮）；仍失败或发现前提与代码/公式冲突时立即停下如实上报，不擅自改方案]

<uncertainty_and_ambiguity>
- 严禁编造文件、链接、指标或实验结果；信息不足直接标 `null` 或“信息不足”并列缺失项。
</uncertainty_and_ambiguity>

<output_contract>
- 中文交付，结论先行，自包含、无过程碎念：列出改动文件、执行的验证命令与真实输出、关键指标与未决项。
</output_contract>
```

- 长上下文（>3000 字）时，在 Prompt 末尾用 2 行重申核心 `Goal` 与 `Done When`。

### AI / PyTorch / 具身智能科研按需约束模块（按需插入 `# Constraints` 与 `# Done When`）
- **PyTorch 张量与设备契约**：写明输入/输出张量 Shape（如 `[B, T, C, H, W]`）、dtype、device（CPU/CUDA/MPS 兼容），禁止静默 squeeze/reshape 掩盖维度错配。
- **可复现与超参边界**：固定 `torch`/`numpy`/`random` 随机种子，超参集中放 config/CLI，禁止静默改学习率、batch size 或数据集划分。
- **最小闭环验证（Sanity Check）**：交付前必须跑通最小可验证测试（如 dummy tensor 前向+反向梯度检查、单 batch 过拟合或 10 步显存实测），汇报真实命令与指标，严禁编造数字。
- **具身智能/仿真专项**：写明坐标系约定（如世界系/机体系/地图正北系）、观测与动作空间维度/范围、Headless 渲染参数与 episode 终止条件。

### 多 Astra 并发任务单专项模块（`--fleet` / `--worker` 并行派活必带）
当总指挥把大任务拆成多个并行 Astra 同时执行时，每个子任务单必须包含：
- **`<worker_boundary>` 写权白名单**：显式列出 `worker` 名称、隔离模式（`worktree` 或 `shared`）、`owned_paths`（唯一允许新建/修改的文件或目录路径）与禁止触碰的共享契约/其他 Worker 目录。
- **冻结接口契约前置**：把跨 Worker 对接的函数签名、张量 Shape、数据/配置 Schema 写死在 `# Context`，要求遇到契约冲突立刻停下上报总指挥，绝不私自修改对方模块或共享定义。
- **独立闭环测试**：每个 Worker 的 `# Done When` 必须只依赖自身模块 + Mock/Dummy 输入就能独立跑通单元测试/Sanity Check，不等待其他并发 Worker 完成。

## Step 4 输出前静默审查
- **剪枝**：删掉 GPT-6.3-Astra 默认就会做到的废话（请礼貌、请仔细、请一步步思考）。
- **闭环审计**：确认 `# Done When` 里至少有一条可机器验证或逐条核对的完成标准。
- **冲突审计**：排查规则隐性对立与模糊边界，确保不把模糊需求送进 `xhigh`。

## Step 5 交付、修复与 Skill 联动接口
- **新 Prompt**：代码块给出成品，并标注建议的 `--effort medium|high|xhigh` 及 2–3 条补齐的隐含条件。
- **修旧 Prompt**：先引用致错原句，再做最小修改，不破坏原本生效的规则。
- **Skill / 多 Astra 舰队联动**：
  - 单 Worker：`bash ~/.local/bin/ask-sol [--worker <名> --worktree] --spec <task.json|md> --pack auto --effort high --json --caller <skill名>`
  - 多 Astra 并发舰队：`bash ~/.local/bin/ask-sol --fleet <项目目录> <fleet.json> --max-parallel 3`（自动并发调度、worktree 隔离并产出联合交接卡 `.ask-sol/fleet-digest.md`，随后用 `ask-sol --merge <项目目录>` 安全合并；前代文件与补丁自动归档至 `<项目目录>/tmp/suhan-ai-team/`）。
