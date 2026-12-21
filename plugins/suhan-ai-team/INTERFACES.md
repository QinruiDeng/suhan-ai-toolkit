# GPT Codex Team (`ask-sol`) — Skill 联动标准接口规范

本文档定义 `gpt-codex-team` 对外暴露的标准接口，使**任何独立的 Skill**（如论文写作 `internal-paper-writing-v2-1`、文献调研、实验分析、绘图等）都可以在**不合并、不侵入彼此实现**的前提下，随时调用 GPT（Astra / Sol）并获取结构化结果。

---

## 1. 核心 CLI 接口

入口脚本：`bash ~/.local/bin/ask-sol`

### 原子能力端点
| 能力 | 命令模式 | 强制模型与默认强度 | 典型用途 |
| :--- | :--- | :--- | :--- |
| 写代码 / 跑实验 | `ask-sol <dir> "<task>"` | `gpt-6.3-astra`（默认 `high`，按需 `medium`/`xhigh`） | PyTorch 模型实现、训练/评测脚本、消融实验、具身仿真代码 |
| 严谨终审 (只读) | `ask-sol --review <dir> ["<criteria>"]` | `gpt-6.3-astra`（默认 `high`，大重构可用 `xhigh`） | 代码/公式/论文逐条审稿，输出 `通过/不通过` 与 `【挡上线】/【建议】` |
| 联网调研 | `ask-sol --research <dir> "<question>"` | `gpt-6.3-astra`（默认 `high`） | 论文检索、出版状态与源码核验、SOTA 对比（附来源网址） |
| 科研配图/参考图 | `ask-sol --image <dir> "<prompt>"` | `gpt-6.3-astra`（默认 `high`） | 架构图概念稿、3D/具身场景参考图（存 `<dir>/images/`） |
| 查询项目会话 | `ask-sol --session-info <dir>` | — | 查询该工作区当前绑定的 Codex 会话 ID |
| 实时状态检测 | `ask-sol --status <dir>` | — | 检测 GPT 当前是否在跑、是否已完成及最新日志尾部 |
| 手动归档旧版至 `tmp/` | `ask-sol --cleanup <dir>` | — | 立即将 `.ask-sol/dialogs/` 前代版本与废弃缓存移入 `<dir>/tmp/suhan-ai-team/`（不永久删除） |
| 连通性自检 | `ask-sol --check` | `gpt-6.3-astra`（`medium`） | 检查 Codex CLI 与登录状态 |

### 通用联动参数（可任意组合）
- `-m, --model astra|<model>`：保留向后兼容；脚本强制锁定使用 `gpt-6.3-astra`。
- `--effort medium|high|xhigh`：推理强度（默认 `high`；传入 `low`/`none` 会自动提升为 `medium`）。
- `--pack <auto|路径列表>`：去程 0-Token 本地 AST 符号骨架/行段预打包（支持 `auto` 或 `a.py,b.py:10-80`），减少 Astra 前期探索轮次。
- `--lean` / `--full`：默认开启 Lean 模式（无头批处理时临时关闭 `browser`/`computer-use`/`node_repl` 与外部 MCP，叠加 `model_verbosity="low"`；如需加载 `agy_dart` MCP 可加 `--with-mcp`）。
- `--fast` / `--no-fast`：默认开启 `service_tier="fast"` 加速输出（保持 `--effort high` 不降级）。
- `--compact` / `--verbose`：默认开启 `--output-schema` 结构化极简回传与 `<=2500` 字 `last-digest.md`（节省 Gemini 端上下文）。
- `--ephemeral` / `--persist`：单次无痕模式（`--review`/`--research`/`--image`/`--check` 默认无痕，不污染主会话 KV-Cache）。
- `--allow-subagents`：允许 Codex 内部拉起 subagent（默认 `--no-subagents` 控成本）。
- `--new`：强制为当前项目目录开启全新 Codex 会话（默认策略 A 会自动续接同目录已有会话，且 `resume` 时不再重复注入 `$RULES`）。
- `--session <session_id>`：显式指定要续接的会话 ID。
- `--spec <file.json|file.md>`：从任务单文件读取输入，避免命令行转义问题（JSON 支持 `"pack"` / `"ephemeral"` / `"lean"` / `"compact"` 字段）。
- `-i, --attach <img_path>`：附加图片给 GPT（可重复传入多次，适用于论文公式截图、实验曲线、报错截图、PDF 页面图）。
- `--json`：向 stdout 输出标准 JSON 结果，供下游 Skill / 脚本直接解析。
- `--caller <skill_name>`：记录调用方 Skill 名称，写入 `last-result.json` 便于追踪。

---

## 2. 标准输入契约 (`--spec task.json`)

其他 Skill 可在项目临时目录生成如下 JSON 文件并调用 `bash ~/.local/bin/ask-sol --spec task.json --json`：

```json
{
  "caller": "internal-paper-writing-v2-1",
  "mode": "research",
  "model": "gpt-6.3-astra",
  "effort": "high",
  "workspace": "/abs/path/to/project",
  "new_session": false,
  "attachments": [
    "/abs/path/to/figure.png"
  ],
  "task": "核验以下 5 篇目标检测论文的正式发表年份、期刊/会议全称与 DOI，并附来源网址。",
  "acceptance": [
    "每篇给出正式出版状态与可验证 URL",
    "查不到的条目明确标注信息不足，严禁编造"
  ]
}
```

> 也支持直接传纯文本/Markdown 文件（`--spec prompt.md`），此时通过命令行提供 `<dir>` 和模式参数。

---

## 3. 标准输出契约 (`--json` & 产物落盘)

每次执行（除 `--check` 与 `--session-info`）都会：
1. 若传了 `--json`，在 stdout 输出如下 JSON；
2. 自动写入 `<workspace>/.ask-sol/last-digest.md`（≤2500 字极简交接卡，供总指挥单次读取）、`<workspace>/.ask-sol/last-result.json`（含 `tokens_used`、`structured_report`）和 `<workspace>/.ask-sol/last-report.md`（若项目是 git 仓库，会自动将 `.ask-sol/` 及未跟踪的 `tmp/` 加入 `.git/info/exclude`，**不污染 git status**），并将被替代的前代对话与过期 `.tmp` 自动移入 `<workspace>/tmp/suhan-ai-team/`。

```json
{
  "ok": true,
  "timestamp": "2026-12-11T22:15:00+08:00",
  "mode": "work",
  "model": "gpt-6.3-astra",
  "workspace": "/abs/path/to/project",
  "session_id": "01a26557-...",
  "resumed": true,
  "caller": "internal-paper-writing-v2-1",
  "report_path": "/Users/suhan/.ask-sol/20261211-221500-work.md",
  "log_path": "/Users/suhan/.ask-sol/20261211-221500-work.log",
  "result_file": "/abs/path/to/project/.ask-sol/last-result.json",
  "changed_files": ["train.py", "results/ablation.csv"],
  "archive_dir": "/abs/path/to/project/tmp/suhan-ai-team",
  "archived_files": [{"from": "/abs/path/to/project/.ask-sol/dialogs/dialog_v1.0001.md", "to": "/abs/path/to/project/tmp/suhan-ai-team/dialogs/dialog_v1.0001.md"}],
  "summary": "GPT 的完整中文汇报正文..."
}
```

---

## 4. 与独立 Skill 联动的典型范式（以 `internal-paper-writing-v2-1` 为例）

两个 Skill **完全独立安装、互不修改源码**，由总指挥 (Gemini) 按任务阶段通过上述接口串联：

1. **PyTorch 实验 → 论文写作（正向交付）**
   - `gpt-codex-team` 用 `--model astra` 在 `<project>` 跑完训练/消融脚本与 Python 绘图脚本，结果自动落盘到 `<project>/.ask-sol/last-result.json`。
   - 随后触发 `internal-paper-writing-v2-1` 读取真实实验表格与图像产物，按“观察—差值—意义”写入论文实验章节。
2. **论文写作 → Sol 文献/引文核验**
   - `internal-paper-writing-v2-1` 需要核对参考文献出版状态时，调用：
     ```bash
     bash ~/.local/bin/ask-sol --research --model sol --caller internal-paper-writing-v2-1 --json <project> "核验 references.bib 中以下条目的正式出版信息与网址：..."
     ```
3. **论文写作 → Sol 科研架构图/示意图**
   - `internal-paper-writing-v2-1` 生成架构图提示词后，通过 `--spec` 调用：
     ```bash
     bash ~/.local/bin/ask-sol --image --model sol --caller internal-paper-writing-v2-1 --json --spec fig_prompt.md <project>
     ```
4. **论文写作 → Sol 独立红队审稿（只看不改）**
   - `main.tex` 与编译出的 PDF 截图准备好后，调用：
     ```bash
     bash ~/.local/bin/ask-sol --review --model sol --caller internal-paper-writing-v2-1 --attach page1.png --json <project> "按 IEEE 审稿清单逐条核查数值一致性、公式编号与图文对应"
     ```
