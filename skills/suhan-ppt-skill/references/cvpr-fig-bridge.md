# 与 `suhan-cvpr-fig` 顶会架构图技能联动规范

当汇报内容需要**顶会级高密度方法主图（Framework Overview）或核心模块图（Module Diagram）**，且原论文无清晰可用图或属于**用户自研算法、PyTorch 模型、深度学习模块、具身智能系统**时，按本规范联动本机已安装的 **`suhan-cvpr-fig`**（路径：`~/.gemini/config/skills/suhan-cvpr-fig`）。

---

## 1. 触发时机（按需联动，不画蛇添足）

- **不调用**：精读他人论文且原 PDF 已有清晰高清架构图 / 实验曲线图 → 直接高保真无损裁剪插入原图，保留原坐标、图例与原貌。
- **强烈建议调用 `suhan-cvpr-fig`**：
  - 汇报自己的课题进展、开题、中期或毕业答辩，目前只有 PyTorch 源码、LaTeX 公式或手绘草图；
  - 需要把复杂前向流（多阶段 SFT+RL / GRPO、张量维度 `C×H×W`、Cross-Attention、CoT `<think>/<answer>`、残差与梯度回传）按 CVPR / ICLR / NeurIPS 顶会视觉标准清晰呈现给导师或答辩评委；
  - 精读论文的原架构图极度模糊或信息杂乱，用户明确要求基于原文/源码重绘为**原生可编辑 PPTX 架构图**以便汇报讲解。

---

## 2. 端到端联动接口（基于 `suhan-cvpr-fig` 6 阶段闭环）

### Step 1：调度 `suhan-cvpr-fig` 生成并验收终版图 + 原生可编辑 PPTX

按 `~/.gemini/config/skills/suhan-cvpr-fig/SKILL.md` 执行完整闭环（产物建议输出至当前汇报项目 `<project_dir>/figures/`）：
1. **素材与风格锚定（Phase 0 & 0.5）**：Gemini 读取当前论文 `.tex`/`.pdf` 与 PyTorch 源码提炼真实 Fact Sheet，并主动到 `https://fig.lingyansci.com` 检索 1–3 张同领域顶会参考图（盲测或防泄漏场景严格排除目标论文自身）；
2. **高精出图与质检闭环（Phase 1–3）**：调用 `scripts/generate_figure.py` 指挥 `gpt-image-2.5-sunburst`（`spacetimeai.cc`）生成并多轮局部 `edit` 精修，经 Gemini 7 维视觉质检通过，产出高清白底终版 `<slug>_v1.xxxx.png`（汇报页宽幅推荐 `16:10` 或 `16:9`，如 `2048x1280` / `2048x1024`）；
3. **GPT-6.3-Astra 原生可编辑 PPTX 重构（Phase 4）**：调度 `ask-sol --effort high` 结合 `scripts/pptx_toolkit.py` 将终版图重构为 **100% 原生可编辑 `<slug>_v1.xxxx.pptx`**（仅少量真实摄影/3D 场景小图裁剪嵌入，其余方框、虚线容器、正交箭头、文字与真上下标全部为原生 PowerPoint 对象），并通过零依赖 `pptx_toolkit.py audit`（拦截整图贴片）与 `pptx_toolkit.py render` 视觉终检。

---

### Step 2：合入 `suhan-ppt-skill` 汇报页（双模式）

#### Mode A（首选）：100% 原生可编辑架构图同页融合
- **适用**：正式组会、开题、中期、毕业答辩，要求汇报 PPT 里的架构图**全页可点选改字、挪框、换色**（严禁把整张框架图拍扁成不可编辑位图）。
- **做法**：
  1. 直接复用 `suhan-cvpr-fig` Phase 4 产出的 `<slug>_v1.xxxx.pptx` 及其构建脚本 `build_<slug>_pptx.py`（依赖 `~/.gemini/config/skills/suhan-cvpr-fig/scripts/pptx_toolkit.py` 与 `<project_dir>/figures/crops/` 中的局部小裁图）；
  2. 将架构图画布坐标等比缩放落位至当前汇报页的内容安全区（严格避开用户自有模板或内置主题的页眉、顶部主张句与底部参考文献页脚）；
  3. 同步确保该页所有非封面英文/数字文字满足 `suhan-ppt-skill` 的字号与字体规范（或以清晰学术无衬线/衬线风格统一），最终连同整套汇报一起通过 `scripts/audit_pptx.py`、`scripts/audit_roles.py` 与 `scripts/render_previews.py` 视觉终检。

#### Mode B（快捷备选）：高清白底 PNG 等比嵌入（同时归档 `.pptx` 源文件）
- **适用**：用户明确要求快速出稿、仅需展示已终检通过的 `suhan-cvpr-fig` 高清成图。
- **做法**：
  1. 在 `deck_spec.json` 中优先选用 **`L10`**（左侧精简 3 条解读 + 右侧通栏大图）、**`L06`**（左双输入 + 中方法大图 + 右结果链）或 **`L14`**（顶部主张句 + 通栏大图），将 `<slug>_v1.xxxx.png` 填入对应 `image` 字段；
  2. **严禁二次拉伸变形**；若图中公式与模块密集，优先选用 `L14` 通栏展示，把逐模块讲解放入简洁要点或演讲者备注（`notes_slide`）；
  3. 仍同步保留 Phase 4 产出的 `<slug>_v1.xxxx.pptx` 在项目目录，方便用户答辩前随时打开微调。

---

## 3. 来源标注与 `tmp/` 归档约定

1. **来源区分**：
   - 自研方法/代码生成的架构图，标注为 `自研方法架构（基于代码实现整理）`，严禁冒用他人论文引文；
   - 基于他人论文源码/原文重绘的示意图，页脚仍按 Google Scholar 规范标注纯 `Times New Roman` 的 `Reference: Author et al. (Year). Title. Venue.`，并在图注注明为依据原文重绘。
2. **统一 `tmp/` 归档**：联动过程中 `suhan-cvpr-fig` 产生的旧版草稿、历史 Prompt 与被替换的旧 `.pptx` 自动归档至 `<project_dir>/figures/tmp/fig-iterations/`，与 `suhan-ppt-skill` 的 `<project_dir>/tmp/` 归档铁律保持一致，不污染活跃目录、不永久删除历史版本。
