# Suhan AI Team (`suhan-ai-team` / `ask-sol`) v2.5.0

面向 **AI 算法 / 深度学习（PyTorch）/ 具身智能（Embodied AI）** 科研与工程研发的多执行官并发协作 Antigravity 插件：由 **Gemini 4 Neon** 担任唯一总指挥（Leader），通过 `ask-sol` 调度单个或**多个并发 GPT-6.3-Astra（Codex CLI，默认 `high`，严格 `>= medium`）** 落地执行，内置 **`gpt-prompt-architect`** 提示词编译器、**Git Worktree 并行隔离与安全合并**、**双边省 Token 加速引擎**与标准化跨 Skill 联动接口。

---

## 核心架构与角色分工

| 角色 | 职责边界 | 约束 |
| :--- | :--- | :--- |
| **用户（决策者）** | 提需求、拍板方案、最终验收 | 无需手写复杂提示词或底层派活命令 |
| **Gemini 4 Neon（唯一 Leader）** | 理需求、定架构与实验方案、**自主指定 `--effort` 档位**、编译任务单、小改动直改、整合验收与汇报 | 严格保持主导权，不让执行模型反客为主干涉方案 |
| **GPT-6.3-Astra（Codex CLI 执行官）** | 按任务单实现 PyTorch 模型与训练/评测脚本、具身仿真控制、联网深度文献核验、科研参考图、只读终审 | 禁止擅自改架构/定死接口/超参，严禁编造文件或实验指标 |

> **模型与推理强度硬锁定**：`scripts/ask-sol` 强制路由至 **`gpt-6.3-astra`**，并硬性要求推理强度 **`>= medium`**（传入 `none` / `low` 时自动提升为 `medium`）。

### 推理强度分级策略（`--effort`）

| 档位 | 适用场景 | 原则 |
| :--- | :--- | :--- |
| **`high`（默认首选）** | 日常开发、PyTorch 模型与训练/评测脚本、具身仿真与控制落地、联网深度文献核验、科研参考图、严谨代码/公式终审 | 默认档位，不擅自降级 |
| **`medium`** | 仅当明确需要极轻量工具脚本或简单小修时显式指定 | 需显式传入 `--effort medium` |
| **`xhigh`** | 跨多文件大型架构重构、复杂 RL / 分布式训练攻关、顽固并发/数值 Bug 根因排查、长程深度自主调试 | **铁律**：仅用于边界极其清晰的高难度任务，严禁将模糊需求送入 `xhigh` |

---

## 多 Astra 并发指挥引擎（v2.5.0 新增 · 提速多模块/多实验任务）

在不稀释 Gemini 唯一总指挥权、且保持默认 **`--effort high`** 的前提下，支持同时并发驱动多个 GPT-6.3-Astra 协同加速：

1. **两种并发编排方式**：
   - **舰队编排（`--fleet <dir> <fleet.json>`，首选）**：按任务清单自动并发拉起多个命名 Astra（默认 `--max-parallel 3` 防限流，带错峰启动），完成后自动汇总 **1 份 ≤3500 字联合交接卡（`.ask-sol/fleet-digest.md`）**，含并行加速比、总 Token 统计与跨 Worker 文件重叠告警。
   - **命名 Worker 显式并发（`--worker <名> [--worktree]`）**：每个 Worker 拥有独立会话槽位（`<ws>::<worker>`）、独立 `status.json` / `last-digest.md` / `dialog_v1.xxxx_<worker>.md`，并通过 `fcntl.flock` 文件锁杜绝版本号、会话表与清理归档的并发竞态。
2. **双模式写权隔离（防互相覆盖）**：
   - **Git Worktree 强隔离（`--worktree`，多写手默认）**：每个写手在 `.ask-sol/worktrees/<worker>`（独立分支 `ask-sol/<worker>`）内独立编码与跑单测，互不干扰。
   - **互不重叠路径共享模式（`owned_paths`）**：非 Git 目录或只读调研/审稿 Worker 可共享目录，`--fleet` 启动前自动强校验路径无重叠并在提示词注入 `<worker_boundary>`。
3. **安全合并与一屏看板**：
   - `ask-sol --status <dir>` 一屏查看主任务 + 全部并发 Worker 与 Fleet 实时状态。
   - `ask-sol --merge <dir> [w1,w2...]`（支持 `--dry-run` 预检）：合并前自动将各分支完整 patch 归档至 `<dir>/tmp/suhan-ai-team/worktrees/`，采用 `--no-ff` 合并；若遇冲突自动 `merge --abort` 保留分支并列出冲突文件。

---

## 双边省 Token 与提速引擎（v2.4.0 · 默认开启且保持 `high`）

在**不降级 GPT-6.3-Astra `high` 推理深度**的前提下，同时降低 Gemini（总指挥）与 Astra（执行官）双边的 Token 消耗与端到端延迟：

1. **Lean + Fast 执行档（默认开启，`--full` / `--no-fast` / `--with-mcp` 可按需切换）**：
   - 无头 `ask-sol` 自动禁用纯编码/审稿无关或受非交互审批阻塞的 `browser`、`computer-use`、`node_repl` 及外部 MCP（每轮直省 ~6.5k 隐性工具 Schema 并消除 MCP 审批重试），叠加 `model_verbosity="low"`、`service_tier="fast"` 与 `--no-subagents`。
   - **Codex 桌面端交互会话**与 **Gemini 总指挥端**仍完整挂载 `agy_dart_fast` 与 `agy_dart_context`，互补提速。
2. **去程 0-Token 预打包（`--pack` & `--review` 自动 diff 打包）**：
   - 支持 `--pack auto` 或 `--pack "model.py,train.py:10-80"`，本地纯 Python AST（<50ms、0 Token）提取符号签名与行段锚点直喂 Astra，省去前 3–5 轮盲搜；`--review` 自动预打包精简 `git diff`。
3. **回程结构化极简交接卡（`--output-schema` + `last-digest.md`）**：
   - `work`/`resume` 默认用 Codex 原生 `--output-schema` 强制返回紧凑 JSON，并由 `ask-sol` 本地叠加 `git diff --stat`、去噪日志（剥离 ANSI / `tqdm` 进度条 / 重复 Warning）和实时 Token 统计，生成 **≤2500 字的 `.ask-sol/last-digest.md`**，Gemini 只读 1 屏即可验收。
4. **KV-Cache 友好的会话治理**：
   - `resume` 续接同会话时不再每轮重复注入 `$RULES`；单次 `--check`/`--review`/`--research`/`--image` 默认走 `--ephemeral` 无痕会话，避免污染主会话前缀缓存。

---

## 内置 Skill：`gpt-prompt-architect`（Antigravity → GPT-6.3-Astra 提示词编译器）

位于 [`skills/gpt-prompt-architect/SKILL.md`](skills/gpt-prompt-architect/SKILL.md)。每次向 GPT 派活（写代码、建模、出图、调研、追加修改）前，总指挥均先通过该技能将口语化/模糊需求编译为高精度、低冗余的执行任务单（只读终审无需编译）。

### 1. 对冲五大失效模式
针对前沿推理模型的实证特性，显式规避：
1. **过度字面化**（缺边界导致机械执行）
2. **模糊词静默锁定**（模型自行假设未言明前提）
3. **过度脚手架干扰原生推理**（**反过度脚手架原则**：严禁写“请一步步思考”“请展示推理过程”“请认真仔细”等冗长思考模板，避免与原生自适应推理循环冲突）
4. **长上下文衰减**（>3000 字时在末尾用 2 行重申核心 `Goal` 与 `Done When`）
5. **缺少闭环校验导致半途而废**

### 2. 五步编译流水线
1. **需求拆解（Less is More）**：坚持“一单一事”；阻塞性信息先确认，次要细节用最简可逆默认假设并在开头标明。
2. **强度匹配**：按任务难度由 Leader 指定 `--effort medium | high | xhigh`。
3. **四段式高信噪比结构 + 按需 XML 编译**：
   - `# Goal & Role`：锁定严格执行官定位与唯一交付物。
   - `# Context`：真实路径、关键函数/行号或报错日志 + **禁止修改的固定接口契约**。
   - `# Constraints`：肯定祈使句写明架构边界、禁触文件、需同步改动的同类位置及“先探后改”要求。
   - `# Done When (Closed-Loop Verification)`：必须执行的本地验证命令 + 失败自治策略（最多自主定位修复 3 轮；前提冲突则立即停下上报）。
   - `<uncertainty_and_ambiguity>`：严禁编造文件、链接、指标或结果，信息不足直标 `null` 或“信息不足”。
   - `<output_contract>`：中文交付、结论先行、自包含（改动文件、真实命令与输出、关键指标、未决项）。
4. **输出前静默审查**：剪枝废话 → 闭环审计（至少 1 条可机验/可逐条核对标准） → 冲突审计（杜绝隐性规则对立与模糊 `xhigh`）。
5. **交付、修复与联动**：新 Prompt 附建议 `--effort` 与补齐的隐含条件；修旧 Prompt 先引致错原句做最小改动；通过 `ask-sol --spec` 对接执行。

### 3. AI / PyTorch / 具身智能科研按需约束模块
涉及算法与实验代码时自动注入 `# Constraints` 与 `# Done When`：
- **PyTorch 张量与设备契约**：显式约定张量 Shape（如 `[B, T, C, H, W]`）、dtype、CPU/CUDA/MPS 兼容，禁止静默 `squeeze`/`reshape` 掩盖维度错配。
- **可复现与超参边界**：固定 `torch` / `numpy` / `random` 随机种子，超参集中于 config/CLI，禁止静默改学习率、batch size 或数据集划分。
- **最小闭环验证（Sanity Check）**：交付前必须跑通最小可验证测试（如 dummy tensor 前向+反向梯度检查、单 batch 过拟合或 10 步显存实测），如实汇报命令与指标。
- **具身智能 / 仿真专项**：明确坐标系约定（世界系/机体系/地图正北系）、观测与动作空间维度/范围、Headless 渲染参数与 episode 终止条件。

---

## 研发流程与工程保障（`rules/AGENTS.md` & `ask-sol`）

- **大任务 7 步不跳步**：`1. 理需求` → `2. 参考图（按需）` → `3. 搭框架定接口与验收` → `4. 停下来等用户拍板` → `5. 编译派活开工 & 总指挥亲自复查测试` → `6. 只读终审（只修【挡上线】，最多 2 轮）` → `7. 用人话交付`（几十行以内小改动由总指挥直接完成）。
- **共享项目空间与会话自动续接（策略 A）**：默认按项目目录查找 `~/.ask-sol/sessions.json` 并自动扫描 `~/.codex/sessions/` 续接同目录 Codex 会话（兼容 Codex 桌面端已有对话）；加 `--new` 可强制开启干净会话，`--session-info <dir>` 可查询绑定会话。
- **非阻塞实时状态监控**：派活即写 `<dir>/.ask-sol/status.json`，后台每 60–90 秒超时通知后通过 `--status <dir>` 检查进程存活与日志尾部，杜绝盲等。
- **版本化对话归档与前代文件统一移入项目 `tmp/`**：
  - 每次执行自动生成 `<dir>/.ask-sol/dialogs/dialog_v1.xxxx.md`（支持 `--bump major` 升级至 `v2.0000`），记录任务单、GPT 汇报、变更文件、归档清单与日志摘要。
  - 每次使用本插件进行更新迭代产生的**废弃文件、老旧文件与前代版本文件**，一律**移入该项目目录的 `tmp/` 文件夹**，**禁止直接永久删除**：`ask-sol` 默认在 `.ask-sol/dialogs/` 保留最新 **1** 版（可通过 `ASK_SOL_KEEP_VERSIONS` 调整），前代对话与过期 `.tmp` 自动移入 `<dir>/tmp/suhan-ai-team/`（全局过期日志移入 `~/.ask-sol/tmp/`），也可通过 `--cleanup <dir>` 手动触发；绝不触碰当前生效的用户源码、数据集或模型权重。
  - 若工作区是 Git 仓库，自动将 `.ask-sol/` 与未跟踪的 `tmp/` 写入 `.git/info/exclude`，不污染 `git status`。

---

## 跨 Skill 解耦联动标准接口

本插件遵循解耦设计，不将外部 Skill 规则硬合并进插件；任意独立 Skill（如 `suhan-paper-writing`、`suhan-paper-research` 等）均可通过以下标准参数调用 `ask-sol`（完整 Schema 见 [`INTERFACES.md`](INTERFACES.md)）：

- `--spec <task.json|md>`：通过任务单文件传参，规避命令行转义问题。
- `-i, --attach <img_path>`：附带图片（公式截图、实验曲线、报错图、PDF 页面图，可重复传入）。
- `--effort medium|high|xhigh`：指定推理强度。
- `--json`：输出标准结构化 JSON 至 stdout。
- `--caller <skill_name>`：记录调用方 Skill 名称。
- **标准落盘产物**：`<workspace>/.ask-sol/last-result.json` 与 `last-report.md`。

---

## 目录结构

```text
suhan-ai-team/
├── plugin.json                            # 插件清单 (v2.5.0)
├── README.md                              # 本说明文档
├── USER_GUIDE.md                          # 日常使用说明书与科研场景示例
├── INTERFACES.md                          # 跨 Skill 联动标准 CLI / JSON 接口规范
├── rules/
│   └── AGENTS.md                          # 总指挥团队规则、7 步流程与 tmp/ 归档规矩
├── skills/
│   └── gpt-prompt-architect/
│       └── SKILL.md                       # Antigravity -> GPT-6.3-Astra 提示词编译技能
└── scripts/
    └── ask-sol                            # Codex CLI 派活与会话管理脚本（部署至 ~/.local/bin/ask-sol）
```

---

## 快速安装与常用命令

### 本地安装脚本
```bash
mkdir -p ~/.local/bin
cp scripts/ask-sol ~/.local/bin/ask-sol
chmod +x ~/.local/bin/ask-sol
```

### 高频命令速查
```bash
# 连通性自检（在对话中直接说「检查一下」也会触发）
bash ~/.local/bin/ask-sol --check

# 派活写代码 / 跑实验（默认 gpt-6.3-astra + high + Lean + Fast + 极简交接卡，可配 --pack 预打包 AST 骨架）
bash ~/.local/bin/ask-sol --pack auto /path/to/project "编译后的任务单"
bash ~/.local/bin/ask-sol --pack "model.py,train.py:1-120" /path/to/project "定向修改任务单"

# 单次无痕任务（不污染主会话 KV-Cache）或指定 xhigh 重构
bash ~/.local/bin/ask-sol --ephemeral /path/to/project "独立脚本验证任务"
bash ~/.local/bin/ask-sol --effort xhigh --new /path/to/project "跨多文件重构任务单"

# 只读终审 / 联网深度调研 / 科研参考图
bash ~/.local/bin/ask-sol --review --effort high /path/to/project "验收标准：..."
bash ~/.local/bin/ask-sol --research --effort high /path/to/project "调研问题"
bash ~/.local/bin/ask-sol --image --effort high /path/to/project "架构图/场景提示词"

# 跨 Skill 联动调用（任务单文件 + 附图 + JSON 返回）
bash ~/.local/bin/ask-sol --spec task.json --attach fig1.png --effort high --caller suhan-paper-research --json

# 多 Astra 并发舰队编排 + 一屏状态看板 + 安全合并（v2.5.0）
bash ~/.local/bin/ask-sol --fleet /path/to/project /path/to/fleet.json --max-parallel 3
bash ~/.local/bin/ask-sol --worker encoder --worktree /path/to/project "编码器模块任务单"
bash ~/.local/bin/ask-sol --status /path/to/project
bash ~/.local/bin/ask-sol --merge /path/to/project --dry-run
bash ~/.local/bin/ask-sol --merge /path/to/project encoder,decoder

# 会话查询 / 实时状态检测 / 手动归档旧版至 tmp/ / 升大版本号
bash ~/.local/bin/ask-sol --session-info /path/to/project
bash ~/.local/bin/ask-sol --status /path/to/project
bash ~/.local/bin/ask-sol --cleanup /path/to/project
bash ~/.local/bin/ask-sol --bump major /path/to/project "大版本迭代任务"
```

更多日常使用示例与排错指引，请参阅 [`USER_GUIDE.md`](USER_GUIDE.md) 与 [`INTERFACES.md`](INTERFACES.md)。
