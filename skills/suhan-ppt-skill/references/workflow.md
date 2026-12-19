# 制作、审计与验收工作流

本文件是端到端执行门控、CLI 调用、返工上限与视觉验收的唯一权威出处。

## 1. 五步门控流程

### Phase 1 · 读材料与确认决策
1. 读取用户提供的论文 PDF / Markdown / 代码 / 实验图与当次要求。
2. 明确本轮未指定的阻塞决策（非整体委托时先询问，不擅自拍板）：
   - **模板来源（用户模板优先）**：先检查用户是否已提供自有 `.pptx` 模板或历史汇报文件；若已提供，直接基于用户模板修改与扩展，严禁覆盖为默认成电蓝；仅当用户未提供模板时，列出内置备选风格（`uestc-blue` / `uestc-ginkgo` / `academic-red`）由用户择一；
   - **备注策略**：凡页面出现评测指标或双口径对比，自动在对应页演讲者备注（`notes_slide`）写入指标定义；全文口述逐字稿默认关闭，按需开启；
   - 若用户要求“对我的启发”，确认停留在 `L1 思路 / L2 设计 / L3 验证` 哪一层级（见 [content-quality.md](content-quality.md)）。
3. 产出逐页证据规划表（草稿期严禁提前输出最终 `.pptx`），包含：`页码 | 章节 | 布局 Lxx | 核心主张句 | 原图/表证据 | 是否需拆页`。

### Phase 2 · 认可标杆对照（若存在）
检查 [assets/catalog.json](../assets/catalog.json) 中的 `success_cases`：
- 若已有用户拍板归档的认可成品，开工前**必须实际打开**其 `overview.png` 与对应内容类型单页（方法页、实验页、不足页、启发页）理解质量基准；
- 严格遵守 `content_reuse: false` 与 `sets_task_defaults: false`，绝不将历史案例的主题、页数、时长、数字带入新任务。

### Phase 3 · 基于用户模板修改或构建原生 PPTX
- **顶会架构图/模块图按需联动 `suhan-cvpr-fig`**：若当前汇报涉及自研方法、PyTorch 代码或缺少清晰方法主图/模块图，先按 [cvpr-fig-bridge.md](cvpr-fig-bridge.md) 调用 `suhan-cvpr-fig` 产出终版 PNG 与 GPT-6.3-Astra 重构的 100% 原生可编辑 `.pptx`，优先以 Mode A 原生融合落位至当前汇报页内容区（快捷场景可用 Mode B 等比插入 `L10`/`L06`/`L14`）。
- **基于用户自有模板修改与扩展（首选）**：以用户当次提供的最新 `.pptx` 为唯一视觉母版（严禁覆盖原文件，严禁擅自重置为内置默认风格）：
  - 若为纯文字替换或保留页精选，写 `edits.json` 后运行：
    ```bash
    python3 <SKILL_ROOT>/scripts/edit_template.py \
      <user_template.pptx> <work>/edits.json -o <work>/<deck_name>_edited.pptx
    ```
  - 若需重构多页内容、插入原图/GIF、绘制纯黑 CVPR 三线表或 100% 原生可编辑流程图，直接基于 `<user_template.pptx>` 加载并复用其母版、配色、封面与页眉页脚骨架完成编辑，另存为版本化成品 `.pptx` 并同步输出 `role-contract.json`（`theme` 写 `"user-template"` 并显式填模板主强调色 `claim_color`）。
- **无用户模板时从内置备选风格新建**：依据 [deck-spec-schema.md](deck-spec-schema.md) 写出 `deck_spec.json`（显式指定用户选定的 `theme`），运行：
  ```bash
  python3 <SKILL_ROOT>/scripts/build_deck.py \
    <work>/deck_spec.json \
    -o <work>/<deck_name>.pptx \
    --role-contract <work>/role-contract.json
  ```
  `build_deck.py` 会自动按字符拆 run 设置中英字体、显式加粗主张句、等比缩放插图、并同步生成用于硬审计的 `role-contract.json`。

### Phase 4 · 零依赖 OOXML 机器硬审计
渲染和交付前必须执行以下两条审计命令：
```bash
python3 <SKILL_ROOT>/scripts/audit_pptx.py \
  <work>/<deck_name>.pptx \
  --output <work>/audit.json \
  --expected-source "<完整论文名>"

python3 <SKILL_ROOT>/scripts/audit_roles.py \
  <work>/<deck_name>.pptx \
  <work>/role-contract.json \
  --output <work>/role-audit.json
```
- `audit_pptx.py` 检查：非封面所有英文/数字 run 是否显式 `Times New Roman`、中文 run 是否显式设置允许的微软系列东亚字体（默认 `Microsoft YaHei`，允许 `DengXian` / `SimHei` / `KaiTi` / `SimSun` / `FangSong`）、主题继承未解析字体（`+mn-lt` / `+mj-ea`）、参考文献页脚格式（推荐纯 `Times New Roman` 的 `Reference: Author et al. (Year). Title. Venue.`，并向后兼容旧版 `来源：完整论文名`）、占位符残留（审计内置空模板本身时加 `--allow-template-placeholders`，正式成品汇报严禁开启）、省略号截断嫌疑（`...` / `…`）以及粗略容量超限提示。
- `audit_roles.py` 检查：所有 `body_slides` 是否恰好存在 1 条 `claim` 主张句且每个 run 显式设置 `b="1"` 与当前模板/主题主色（内置风格按 `theme` 查表；用户自有模板在契约中填 `"theme": "user-template"` 与 `"claim_color": "RRGGBB"`）。
- **硬原则**：继承未知 ≠ 通过；禁止为了通过审计从 `role-contract.json` 中删掉失败页面。

### Phase 5 · 预览渲染与视觉终检
```bash
python3 <SKILL_ROOT>/scripts/render_previews.py \
  <work>/<deck_name>.pptx \
  <work>/preview \
  --spec <work>/deck_spec.json
```
- **渲染器优先级**：自动检测本机 `soffice` (LibreOffice) → PDF → `pdftoppm`；若本机未装 LibreOffice，自动使用内置 OOXML 解析 + Headless Chrome 导出与 PPTX 同坐标系（16:9 `1600×900`）的逐页 PNG 与 3 列 `overview.png`，并在 `render_meta.json` 中如实标注渲染后端与字体回退情况（绝不把非 Office 渲染谎称为 PowerPoint 实机渲染）。
- **视觉终检**：实际打开 `overview.png` 及关键单页，核对主张句字重层级、图文比例、是否侵入底部来源安全区、原图坐标图例是否可读、是否出现视觉拥挤或空白失衡。
- **返工上限**：发现问题按 [visual-style.md](visual-style.md) 的修正阶梯修改 `deck_spec.json` 并全链重跑，**最多返工 2 轮**；2 轮后仍不达标须标为“阻塞”并如实列出未解决项，绝不伪报完成。

## 2. 归档新的 Golden Success Case（沉淀个人标杆）

当用户明确表示某份成品“达到预期，以后按这个标准来”时：
1. 将最终 `.pptx`、逐页 PNG 与 `overview.png`、`role-contract.json`（及可选 `notes.md`）复制到 `assets/success-cases/<case-id>/`；
2. 在 `assets/catalog.json` 的 `success_cases` 中追加登记条目，强制设置 `"content_reuse": false, "sets_task_defaults": false`。

## 3. 版本迭代归档规范（项目内 `tmp/` 隔离）

每次使用本 Skill 对同一项目目录中的 PPT 进行版本更新迭代（如 `v1 → v2 → v5`）时，**必须执行以下清理归档**：
1. 在当前 PPT 项目目录下创建 `tmp/` 子目录（如 `<project_dir>/tmp/`）；
2. 将所有已被最新成品替代的废弃老旧文件——包括旧版 `.pptx`、旧版 `deck_spec*.json`、旧版 `audit*.json` / `role-audit*.json` / `role-contract*.json`、旧版 `preview*/` 目录、旧版 `task_*_spec.md`、不再使用的构建脚本及旧版废弃配图——**统一移动归档至 `<project_dir>/tmp/`**；
3. 移动前务必校验当前最新版构建脚本与 `.pptx` 的外部图片依赖（如仍在使用的图文件须保留在活跃目录），确保移动后最新构建脚本仍可独立重跑、最新 `.pptx` 完整可读；
4. 严禁让多个废弃版本的 `.pptx` 和过程产物长期散落在项目根目录，也不要直接 `rm -rf` 永久销毁可能需回看的历史版本。
