# Suhan AI Team (`ask-sol`) v2.0

面向 **AI 算法 / 深度学习 (PyTorch) / 具身智能** 科研与工程研发的 Antigravity 协作插件：
- **Gemini 4 Neon**：唯一 Leader / 总指挥（定方案、选模型、定接口、做验收、绝不被执行模型带偏）。
- **GPT (Codex CLI：Astra / Sol，均默认 `high` 推理强度)**：执行官，按需动态切换 `gpt-6.2-astra`（写代码/跑实验）与 `gpt-6.2-sol`（终审/调研/出图）。
- **共享项目空间会话自动续接（策略 A）**：同目录自动查找并续接 Codex 会话（兼容 Codex 桌面端已有对话），无则自动新建并绑定；加 `--new` 可随时开新会话。
- **解耦式 Skill 联动接口**：通过 `--spec`、`--json`、`--attach`、`--caller` 和 `<workspace>/.ask-sol/last-result.json`，可与论文写作 (`internal-paper-writing-v2-1`) 等任意独立 Skill 随时联动。

## 目录结构
- `plugin.json`：插件清单
- `rules/AGENTS.md`：总指挥团队规则与科研研发流程（插件启用时自动生效）
- `skills/gpt-prompt-architect/SKILL.md`：GPT 专用提示词编译器（含 PyTorch/具身科研扩展模块）
- `INTERFACES.md`：对外 Skill 联动标准接口规范与联动范式
- `scripts/ask-sol`：派活脚本备份（实际执行路径 `~/.local/bin/ask-sol`）

## 快速验证
```bash
bash ~/.local/bin/ask-sol --check
bash ~/.local/bin/ask-sol --session-info /path/to/your/project
```
