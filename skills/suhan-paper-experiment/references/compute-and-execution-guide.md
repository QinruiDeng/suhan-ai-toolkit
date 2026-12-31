# 算力环境抽象、全量训练守护与 `ask-sol v2.5.0` 工程派单指南（`v1.2`）

> 本手册规范 `suhan-paper-experiment v1.1` 在本地单/多卡、Apple Silicon MPS、远程 SSH GPU 服务器与 Slurm 集群上的统一执行方式、全量训练算力预算规划、OOM/NaN 实时早停守护、权重保留策略，以及与 `suhan-ai-team`（`ask-sol v2.5.0`）解耦协作的 PyTorch 端到端全量训练实现模板。配套脚本为 [exp_exec.py](../scripts/exp_exec.py)，并发配置模板见 [fleet-experiment-template.json](../templates/fleet-experiment-template.json)。

---

## 1. 五类算力后端统一抽象（`exp_hub/compute_profile.json`）

开工前先运行零 PyTorch 依赖的环境探测（纯标准库调用 `nvidia-smi` / `sysctl` / `ssh` / `sinfo`），固化硬件安全水位，并在 `experiment_charter.json` 的 `backbones[]` 中如实填报每个确定基座单次**完整全量训练**的预计耗时（`full_train_est_hours`）与单卡峰值显存（`est_vram_gb`）：

```bash
# 本地自动探测（默认预留 3.0 GiB CUDA 上下文安全冗余）
python3 scripts/exp_exec.py probe --vram-margin-gb 3.0 \
  --out <exp_workspace>/exp_hub/compute_profile.json --json

# 远程 SSH GPU 服务器探测
python3 scripts/exp_exec.py probe --ssh <gpu_alias> --vram-margin-gb 3.0 \
  --out <exp_workspace>/exp_hub/compute_profile.json --json

# Slurm 集群探测
python3 scripts/exp_exec.py probe --slurm --vram-margin-gb 3.0 \
  --out <exp_workspace>/exp_hub/compute_profile.json --json
```

| 后端标识 | 适用范围 | 关键执行与安全约束 |
| :--- | :--- | :--- |
| **`local-cuda`** | 本机单卡 / 多卡 NVIDIA GPU | 通过 `CUDA_VISIBLE_DEVICES` 显式绑卡；**单卡安全显存上限 = `单卡总显存 - 3.0 GiB`**（消费级多卡如 2×24GB 显存绝不自动合并，按 `<= 21 GiB/GPU` 判别）；多卡在使用 `--system-site-packages` 虚拟环境时**强制调用 `python -m torch.distributed.run --nproc_per_node`**（避免裸 `torchrun` 误调系统 Python 导致缺包） |
| **`local-mps`** | macOS Apple Silicon 调试与轻量全量训练 | 显式记录 `PYTORCH_ENABLE_MPS_FALLBACK=1`；强制检查 `float32`/`fp16` 算子兼容性，禁止在代码中硬编码 `.cuda()` |
| **`local-cpu`** | 单元测试、离线日志取证、小规模表格模型 | **默认硬拦截深度模型全量训练**（`S2_full_ablation` / `S3`–`S5` 仅当契约明确允许小模型 CPU 训练时放行） |
| **`ssh-gpu`** | 远程免密 SSH GPU 服务器 | 仅同步干净代码提交或 `rsync` 排除 `datasets/`、`checkpoints/`、`tmp/`；**持久化虚拟环境须建在用户持久化共享盘既有规范目录**（如 `/opt/data/<user>/envs/<env_name>` 并配合 `constraints.txt` 锁定容器内置 PyTorch/CUDA，严禁把长期环境建在容器临时本地盘）；远程使用 `setsid nohup` / `tmux` 后台启动并落盘 PID 与日志；使用 `watch-log --ssh <host>` 非阻塞查看摘要与拉取紧凑指标 JSON |
| **`slurm`** | 多节点/多卡 Slurm 计算集群 | 由 `exp_exec.py plan-run` 自动生成安全转义（`shlex.quote`）的 `.sbatch` 脚本（`#SBATCH --gres`、`--partition`、`--time`）；`sbatch --parsable` 提交，`watch-log --slurm-job <id>` 追踪，触发 OOM/NaN 立即 `scancel` |

- **全量训练预算核算原则**：`v1.1` 默认 `experiment_mode: "full_train_first"`，启动前须按 `单次完整全量训练小时数 ×（纯基座 + 逐模块全量消融组数 + 3–5 随机种子）` 诚实估算总 GPU-h 并写入 `experiment_plan_v1.xxxx.md`；**仅当**单次全量训练耗时远超现有硬件预算且用户明确点头同意时，才降级启用 `proxy_then_full`（`S2_falsify`）预筛。

---

## 2. 执行四大硬守护（Sanity-First、早停监控、非阻塞等待、权重清理）

### 2.1 `<5 min` 工程冒烟前置门控（Sanity-Check-First，v1.2 四项必检）
`exp_exec.py plan-run` 会读取 `exp_hub/experiment_ledger.jsonl`：凡试图为尚未通过 `<5 min` `S1_sanity` 工程冒烟的新候选或新代码提交启动 **`S2_full_ablation`**（默认完整全量训练）、`S2_falsify`（可选预筛）或 `S3+`，一律返回退出码 `1` 硬拦截，避免多小时全量训练因拼写/维度/显存/评测缺包等低级 Bug 白烧显卡。

**`S1_sanity` 必须同时覆盖 4 项工程核查**：
1. **端到端前向/反向与显存**：1–2 batch 跑通全部训练阶段（含 SFT/辅助损失/RL rollout），断言 `dead_param_ratio == 0.0`、0 NaN/Inf、单卡峰值显存 `<= safe_vram_ceiling_gb`；
2. **DDP 多卡同步真实性**：所有附加可训练模块（如辅助头/世界模型/门控）必须实现并经由 `DDP(module)(...)` 调用 `forward()`，严禁在训练步内调用 `_unwrap(ddp_module)` 绕过 DDP 梯度规约；
3. **虚拟环境启动入口一致**：在 `--system-site-packages` 虚拟环境中统一使用 `python -m torch.distributed.run`，确保子进程 `sys.executable` 指向目标虚拟环境而非系统 `/opt/conda`；
4. **后置评测/仿真依赖预检**：开工前 3 秒内完成评测脚本与仿真环境（如 `eval_*.py` / `NavGym` / `supervision` 等）全链路导入测试，严禁训完 15 小时后在评测阶段因缺包崩断。

```bash
# 为完整全量消融试次（stage: "S2_full_ablation", full_training: true）校验前置冒烟并生成运行脚本
python3 scripts/exp_exec.py plan-run \
  --hub <exp_workspace>/exp_hub \
  --trial-spec <trial_spec.json> \
  --out-script <exp_workspace>/exp_hub/logs/run_T0003.sh --json
```

### 2.2 OOM / NaN / 超时实时熔断包装器（`wrap-cmd` & `watch-log`）
所有本地完整全量训练与评测均应通过 `wrap-cmd` 包裹运行（自动 tee 写入不可变原始日志、计算 `wall_time_sec` 与 `log_sha256`、输出类型化状态 `ok | oom | nan_diverged | timeout | failed`）：

```bash
python3 scripts/exp_exec.py wrap-cmd \
  --trial-id T-0003 \
  --log <exp_workspace>/exp_hub/logs/T-0003.log \
  --cmd "python3 train.py --config configs/cand_a_full.yaml --seed 42" \
  --timeout-sec 14400 --nan-abort --oom-abort --json
```

- **实时触发熔断特征**：`CUDA out of memory`、`torch.OutOfMemoryError`、`MPS backend out of memory`、`loss[=:]\s*(nan|inf)`、`grad_norm[=:]\s*(nan|inf)` 及超时阈值；捕获后先发 `SIGTERM` 优雅回收显存，超限再 `SIGKILL`。
- **禁止忙等轮询**：长耗时完整全量训练必须借助 Antigravity 原生后台任务回调（设置合理的 `NotificationTimeoutSeconds`）或按需 `/schedule` 巡检，**严禁写 `while sleep` 空转循环消耗额度**。远程或 Slurm 作业通过 `watch-log` 一次性抽查尾部状态：
  ```bash
  python3 scripts/exp_exec.py watch-log \
    --log <remote_or_local_log> [--ssh <host>] [--slurm-job <id>] --tail-lines 80 --json
  ```

### 2.3 模型权重与磁盘配额治理（默认只读演练）
- 训练脚本内优先启用 `save_top_k=1` + `save_last=True`，保留 `exp/stage0-baseline` 基座权重与历史前 2 名已验证全量权重；
- 需要清理丢弃分支的大体积 `.pt`/`.ckpt` 二进制文件时，**默认 `--dry-run` 仅输出保留清单、绝不删文件**；仅经用户明确许可或满足契约显式清理策略时才附加 `--apply`：
  ```bash
  # 第一步：默认干跑审查保留清单（0 文件删除）
  python3 scripts/exp_exec.py clean-ckpts --dir <ckpt_dir> --keep-top-k 1 --dry-run --json
  # 第二步：确认后显式执行（绝不触碰 logs/、exp_hub/ 与 tmp/ 中的审计文本资产）
  python3 scripts/exp_exec.py clean-ckpts --dir <ckpt_dir> --keep-top-k 1 --apply --json
  ```

---

## 3. 与 `suhan-ai-team`（`ask-sol v2.5.0`）解耦派单规范

> 严格保持 Skill 独立：仅通过 `bash ~/.local/bin/ask-sol` CLI 与 JSON/Markdown 契约协作，绝不复制或侵入 `plugins/suhan-ai-team/` 内部脚本。详见 [INTERFACES.md](../../../plugins/suhan-ai-team/INTERFACES.md)。

### 3.1 权责边界
- **Gemini（唯一总指挥）**：负责产出通俗中文规划稿与机读契约、执行 `exp_gate.py check-plan` 质检、设计完整全量消融与对照实验矩阵、执行统计检验与 6 维兼容诊断、主持双阶段 Reviewer Committee 仲裁、管理 `/goal` 状态推进与最终合并验真。
- **GPT-6.3-Astra（严格执行官，`--effort high`；疑难分布式/RL/NaN 根因排查升至 `--effort xhigh`）**：负责在隔离 Git Worktree 中按规格将 PyTorch 创新模块**端到端接入基座完整全量训练管线**（默认 `full_train_first` 模式下绝不仅写脱节的冻结小头脚本），实现等参数对照/置乱/推理旁路开关，或以只读 `--review` 身份执行跨模型盲审。

### 3.2 单模块隔离开发（`--worktree` + `--spec`）
每个非 review 派单的 `task` 正文**必须**遵循 `gpt-prompt-architect` 四段式编译（`# Goal & Role`、`# Context`、`# Constraints`、`# Done When` + `<uncertainty_and_ambiguity>` + `<output_contract>`，**严禁使用“请一步步思考”等 CoT 脚手架**），并强制写入 PyTorch / 具身硬约束：

1. **端到端完整全量接线**：明确模块如何挂入基座完整训练入口，并提供 3 个配置开关（`enable_module` 关闭时逐位退化为原基座、`scramble_signal` 关键信号置乱、`bypass_inference` 推理旁路检测）；
2. **显式张量契约**：标明每处输入/输出张量 `shape`、`dtype`、`device`，严禁隐式 `squeeze`/`reshape` 广播；
3. **确定性与集中配置**：固定 `torch`/`numpy`/`random` 随机种子，全部超参走 CLI/YAML 集中配置，严禁在模块源码内静默硬编码学习率、Batch Size 或数据划分；
4. **强制 `<5 min` 冒烟交付**：执行官交付前必须在 worktree 内跑通 1–2 batch 前向+反向梯度非零与单卡峰值显存检查，并把真实命令与输出写入 `structured_report.commands_run`；
5. **只读评测红线**：在 `<worker_boundary>` 中声明严禁修改任何位于 `eval_manifest` 内的评测脚本、数据划分与基座评估主循环。

```bash
# 派发单模块隔离实现（自动在 .ask-sol/worktrees/<worker> 创建分支 ask-sol/<worker>）
bash ~/.local/bin/ask-sol \
  --worker cand-a-mod --worktree --effort high \
  --pack "models/backbone.py:1-120,configs/base.yaml" \
  --spec <exp_workspace>/exp_hub/task_cand_a.json \
  --caller suhan-paper-experiment --json <exp_workspace>

# 后台运行时：用 NotificationTimeoutSeconds: 90，并通过 --status 核查进度
bash ~/.local/bin/ask-sol --status <exp_workspace>

# 交付后先干跑检查合并冲突，再正式合并并跑 S1_sanity 复验，随后进入 S2_full_ablation 完整全量训练
bash ~/.local/bin/ask-sol --merge <exp_workspace> cand-a-mod --dry-run
bash ~/.local/bin/ask-sol --merge <exp_workspace> cand-a-mod
```

### 3.3 多候选/多备选模块并发编排（`--fleet`）
当需要并行实现多个互不冲突的首选/备选创新模块（如痛点 1 首选模块 vs. 备选方法 1）或同步生成独立模块 + 离线取证解析器时，直接基于 [fleet-experiment-template.json](../templates/fleet-experiment-template.json) 调用 `--fleet`（自动执行 `owned_paths` 重叠一票否决，并自动将旧 fleet 缓存归档至 `<exp_workspace>/tmp/suhan-ai-team/fleet/`）：

```bash
bash ~/.local/bin/ask-sol --fleet <exp_workspace> \
  <exp_workspace>/exp_hub/fleet_candidates.json --max-parallel 3
```

- 读取 `.ask-sol/fleet-result.json` 与 `.ask-sol/fleet-digest.md` 汇总结果；
- 合并顺序：逐一 `--merge --dry-run` 确认零冲突后再合入对应实验分支 `exp/cand-<id>-<slug>`，最后清理冗余 worktree（`ask-sol --worktree-clean <exp_workspace>`）；
- 独立代码/日志红队复审：`ask-sol --review --effort high --ephemeral --caller suhan-paper-experiment <exp_workspace> "..."`（最多 2 轮，仅修 `【挡上线】` 缺陷）。
