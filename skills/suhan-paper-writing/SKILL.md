---
name: suhan-paper-writing
description: Universal SOTA top-venue academic paper writing skill (v3.1) for CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE across AI, ML, Embodied AI, Robotics, 3D, Diffusion, LLM, and Vision. Driven by a 1-Master-Macro-Template + 3-Same-Direction-Top-Venue-Micro-Exemplar DNA imitation engine, venue-calibrated full-length word/page budgets, mandatory paragraph-level exemplar_imitation_report.md traceability, vendored-repo-aware code analysis, decoupled suhan-paper-research pain-point and Related Work evidence pipelines, autonomous Method visual-math planning (with suhan-cvpr-fig Fact Sheet handoff), Experiment inventory and visualization-gap planner, mandatory Conclusion closing-sentence Limitation gate, local pdflatex visual compilation gate, full citation & anti-defensive/anti-AI-slop audit, bilingual sync, and project tmp/ archival.
---

# Suhan Paper Writing（v3.1）— 通用 SOTA 顶会 / 顶刊论文写作 Skill

版本：3.1，2026-12-28。在 v3.0 通用架构基础上，经 **DiffusionNFT (ICLR 2026 Oral)**、**FlightGPT (EMNLP 2025)** 与 **INSID3 (CVPR 2026 Oral)** 三大跨领域顶会盲测与用户评审反馈迭代升级；前代快照（v2.2 / v3.0）均无损归档于项目 `tmp/`，变更见 [CHANGELOG.md](CHANGELOG.md)。

> **核心范式：1 个整体母模板 + 3 篇同向顶会小模板（Style & Rhetoric DNA）+ 100% 源码/实测事实锚定**
> - **母模板定骨相**：[master-macro-template.md](templates/master-macro-template.md) 锁定六大逻辑板块（Title/Abstract、Introduction、Related Work、Method、Experiments、Conclusion）的推进链、证据绑定与退出门控。
> - **3 篇小模板定文风与节奏**：[exemplar-imitation-protocol.md](references/exemplar-imitation-protocol.md) 与 [micro-exemplar-schema.json](templates/micro-exemplar-schema.json) 从同方向顶会/顶刊论文（自动检索或用户指定）中提炼抽象功能序列、过渡骨架与图表/公式密度，**只学顶会叙事骨相与论证密度，严禁抄袭原文内容、句子、命名或数据**。
> - **优先级仲裁铁律**：**科学真实性与源码/实测边界 > 母模板硬门控 > 目标会刊官方规定 > 3 篇小模板共识 > 单篇小模板特色**。

---

## 一、6 阶段门控流水线（不跳步、不编造）

### Stage 0：代码与实验静态剖析（确定方向与事实底账）

先扫描用户项目代码库、配置与实验产物，生成冻结事实表 `repo_fact_sheet.json`（零第三方依赖）：

```bash
python3 scripts/repo_analyzer.py <user_repo_dir> --out <work_dir>/repo_fact_sheet.json
```

- 人工核查 `inferred_domain`（研究方向与子主题）、`vendored_dirs_detected`（自动识别并降权的第三方嵌套框架如 `LLaMA-Factory` / `open-r1` / `third_party`）、`architecture_graph`（优先保留项目自有模块类与前向流）、`losses_and_math_candidates`、`existing_experiments`（自动扫描 `datasets/*.py` 词干并净化示例/映射 JSON 误报）与 `viz_gap_signals`。
- 回读核心源码入口与配置文件，排除未启用的死分支；仅读取已有日志/评测表中的真实指标，**严禁猜数字或脑补实验**。

### Stage 1：3 篇同向顶会小模板抽取与风格 DNA 提炼

按 [三篇同向标杆仿写协议](references/exemplar-imitation-protocol.md) 与 [会刊校准表](references/venue-profiles.md) 执行：

1. **自动抽取或用户导入**：
   - **自动抽取**：基于 `repo_fact_sheet.json` 调用 `scripts/exemplar_scout.py` 从 OpenAlex / arXiv / Semantic Scholar / Crossref 召回同方向近年顶会/顶刊标杆；若为**盲测/复现评测**，**必须**传 `--exclude` 排除目标论文标题、arXiv ID 与 DOI：
     ```bash
     python3 scripts/exemplar_scout.py \
       --fact-sheet <work_dir>/repo_fact_sheet.json \
       --target-venue ICLR \
       --since 2023 --count 3 \
       [--exclude "<blind_target_title_or_id>"] \
       --out <work_dir>/exemplars
     ```
   - **用户自备小模板**：若用户直接提供 1–3 篇参考论文（本地 `.pdf`/`.tex`/`.md`/`.txt` 或 arXiv ID/URL），传入 `--user-exemplars <path_or_url>`（可重复；提供 1–2 篇时可走混合模式补齐至 3 篇）。
2. **逆向提炼 `exemplar_dna.json`**：`exemplar_scout.py` 先生成工作底稿 `exemplar_dna_skeleton.json`（绝不虚构缺失的 `year`/`url`，自动计算每节 `word_count` 与 `total_word_count`，本地笔记保留真实 `markdown`/`text` 类型并告警提示待核补）。进入 Stage 3 前，阅读 3 篇小模板完整正文，补齐正式书目字段（`year`、`url`、`main_body_pages` 及 `pdf|arxiv|tex` 来源类型）并按 [micro-exemplar-schema.json](templates/micro-exemplar-schema.json) 逐板块填满 `paragraph_count`、`word_count`、`rhetorical_moves`、抽象 `transition_patterns`（仅允许封闭 `[SLOT]` 语法，严禁原句）、四项 `density_metrics`、`special_devices` 及 `synthesized_style_contract` 共识，通过 Draft 2020-12 校验后落盘为正式 `exemplar_dna.json`。

### Stage 2：联动 `suhan-paper-research` 调研真实痛点与 Related Work 证据包

按 [调研与引文核验](references/research-and-citation-audit.md) 执行（解耦联动，不侵入对方源码）：

- 调用 `suhan-paper-research`（`paper_scout.py` + `ask-sol --research --effort high`）调研目标方向近 2–3 年顶会**真实存在的痛点与反例**（严禁凭空编造假痛点或从模块名倒推痛点），区分正式顶会/顶刊与预印本，产出经过核验的痛点证据表与 `references.bib`。
- 核对每一条待引用文献的正式录用状态、官方 URL/DOI 与原文论断；禁止从 3 篇小模板直接照搬引用串。

### Stage 3：融合生成 `writing_blueprint.json`

在动笔写正文前，将「[整体母模板](templates/master-macro-template.md) + `exemplar_dna.json` + `repo_fact_sheet.json` + `suhan-paper-research` 痛点/引文包 + [会刊校准表](references/venue-profiles.md)」合成为唯一写作蓝图 `writing_blueprint.json`：

- 明确六大板块每段的 `rhetorical_plan`、`evidence_bindings`、`math_and_figure_slots`、`citation_keys`，以及 `conclusion.closing_limitation_spec`。
- 按[会刊校准表](references/venue-profiles.md)锁定全长篇幅预算（单栏 ICLR/NeurIPS 8–9 页推荐 **4,800–6,800 词**、`<3,800` 词告警；双栏 CVPR/ICCV/ICML 8 页推荐 **4,500–6,200 词**、ACL/EMNLP 长文 8 页推荐 **4,500–6,000 词**、双栏均 `<3,600` 词告警），禁止把单栏长文压缩成单薄提纲。
- 提前完成 Method 的**四元图文联动矩阵**与 Experiments 的**证据盘点表 + 可补充可视化图表清单**。

### Stage 4：关闭样文，逐板块高拟真仿写（按需加载专项手册）

关闭 3 篇小模板正文，仅依据 `writing_blueprint.json`、抽象风格共识与本项目真实证据，按以下推荐顺序起草（先锚定技术与实证，再写首尾）：

| 板块 | 必读专项手册 | 核心硬要求 |
|---|---|---|
| **Method** | [方法：公式与图文自主规划](references/section-playbooks/method-visual-math.md) | 按 5 级决策矩阵自主决定每步放独立编号公式 / 行内符号 / 文字说明 / 总览图 / 模块图 / 伪代码；建立“源码 ↔ 公式 ↔ 图锚点 ↔ 正文”四元矩阵，并输出 `suhan-cvpr-fig` Phase 0 Fact Sheet；代码工程小瑕疵隔离至 Implementation Details / Appendix |
| **Experiments** | [实验：盘点与补图推荐](references/section-playbooks/experiments-viz-planner.md) | 严格区分“已有实测数值 / 代码支持未跑日志 / 缺失待补”，**零编造数字**；协议态按可证伪科学假设分组组织基准；按 9 类顶会高频图谱输出《可补充实验与可视化图表建议单》 |
| **Introduction & Related Work** | [引言与相关工作](references/section-playbooks/intro-related-work.md) | Intro 基于 `suhan-paper-research` 真实痛点 → 源码解决架构 → 可验证贡献；Related Work 按路线综合对比最近邻，引用紧贴论断 |
| **Title / Abstract / Conclusion** | [题摘与结论](references/section-playbooks/abstract-conclusion.md) | Abstract 走“问题 → 洞察 → 核心机制 → 关键实证”压缩链；**Conclusion 最后一个完整句子必须明确写出真实、具体、可验证的 Limitation** |
| **全文语言与去 AI 腔** | [反防御性写作与去 AI 腔](references/anti-defensive-writing.md) | 每次调用必读；执行语义级反防御性检查，清除 AI 套话与虚高修辞，保留真实取舍、负结果与必要边界 |

### Stage 5：仿写对应报告、自动化审计、本地编译渲染与无损归档交付

1. **必交《三篇小模板仿写对应报告》(`exemplar_imitation_report.md`)**：
   - 按 [exemplar-imitation-report-template.md](templates/exemplar-imitation-report-template.md) 随初稿同步交付，明确展示 3 篇参考文献 `[E1/E2/E3]` + 母模板与初稿**六大板块逐段（P01…PN）对应关系**、抽象骨架 `[SLOT]`、本项目独立源码/调研内容、全文词数/密度/`pdflatex` 实编页数对照及 6 节 × 4 项零抄袭复核。
2. **运行 v3.1 只读静态审计脚本**：
   ```bash
   python3 scripts/validate_paper_structure.py <draft.tex> \
     --scope paper --bib <references.bib> \
     --venue <cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|auto> \
     --blueprint <work_dir>/writing_blueprint.json \
     --imitation-report <work_dir>/exemplar_imitation_report.md --json
   ```
   - 自动核查六大板块、占位符、LaTeX 边界与交叉引用、BibTeX 零未定义、Method 公式与图引用覆盖、**Conclusion 末句 Limitation 硬门控**、蓝图一致性、**正文英文实词统计与单/双栏薄稿告警**、ACL/EMNLP 表题在表下检查、**仿写对应报告完整性**及 AI 腔告警。
3. **本机 `pdflatex` + `bibtex` 渲染编译与 7 维红队验收**：
   - 本机具备 TeX 工具链时，执行 `pdflatex` → `bibtex` → `pdflatex` → `pdflatex` 实编生成 PDF，核查 0 未定义引用、0 `??`、0 严重越栏并逐页检视实际页数与图文视觉平衡；
   - 按 [7 维红队 Rubric](references/quality-rubric-and-redteam.md) 自检（或通过 `ask-sol --review --effort high` 独立只读审稿）：总分 ≥85、各维达到合格且零【挡上线】项方可通过。
4. **双语同步、源码包交付与 `tmp/` 归档**：
   - 按 [交付、编译与无损归档](references/release-and-archive.md) 交付英文 `.tex`/PDF 主稿、`exemplar_imitation_report.md` 及（按需）等义中文阅读稿，对外文件统一使用 `v主.次` 命名，论文更新验收后将前代/废弃稿件与缓存无损移入该项目目录的 `tmp/suhan-paper-writing/`（**禁止永久删除，不移入系统废纸篓**）。

---

## 二、与其他独立 Skill 的解耦联动

- **联动 `suhan-ai-team` (`ask-sol v2.5.0`)**：长论文多板块/调研/小模板提炼可通过 `--fleet` 并发多个 GPT-6.3-Astra（`--effort high`）执行，最终成稿可通过 `ask-sol --review --effort high` 做独立只读红队终审；契约见 [INTERFACES.md](../../plugins/suhan-ai-team/INTERFACES.md)。
- **联动 `suhan-paper-research`**：在 Stage 2 直接复用其 `paper_scout.py` 与双路红队调研流程，为 Introduction 痛点与 Related Work 提供顶会级实证证据与经过核验的 `.bib`。
- **联动 `suhan-cvpr-fig`**：在 Stage 4 Method 阶段按 `method-visual-math.md §5` 输出标准 Phase 0 Fact Sheet，无缝交接绘制顶会级框架主图/模块图及原生可编辑 `.pptx`。

---

## 三、维护本 Skill

- 仅当用户明确要求升级/修改 Skill 或通过盲测批判定位到 Skill 根因缺陷时修改本目录；普通论文写作不自动修改 Skill。
- 更新前须将旧版快照带 SHA-256 归档至 `tmp/`，保持上游 [anti-defensive-source/](references/anti-defensive-source/) 原文与 MIT 许可证完整保留；每次修改脚本须运行 `python3 -m unittest discover -s scripts/tests -v` 全部通过。
