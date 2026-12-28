---
name: suhan-paper-writing
description: Universal SOTA top-venue academic paper writing skill (v3.3) for CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE across AI, ML, Embodied AI, Robotics, 3D, Diffusion, LLM, and Vision. Delivers 4 core outputs (main.tex, locally compiled main.pdf, section-by-section 3-exemplars-vs-ours exemplar_section_comparison.md, and complete semantically aligned Chinese Markdown translation main_zh.md) with >= 30 Google-Scholar-sourced verified citations hard gate (target 35-55, Cite->BibTeX + publisher cross-check + REFERENCE-AUDIT.md), true sentence/paragraph-level stylistic imitation, automated 10-gram anti-plagiarism check, strict 0-question-marks gate, 1-equation-per-line-1-number + light-inline-math format gates, venue-calibrated full-length word/page budgets, vendored-repo-aware code analysis, decoupled suhan-paper-research pain points, suhan-cvpr-fig Fact Sheet handoff, mandatory Conclusion closing-sentence Limitation gate, and project tmp/ archival.
---

# Suhan Paper Writing（v3.3）— 通用 SOTA 顶会 / 顶刊论文写作 Skill

版本：3.3，2026-12-28。在 v3.2 基础上，依据用户针对文献深度与中文交付的两项硬要求完成关键升级：固化 **全篇 ≥ 30 篇去重核验文献硬门控**（推荐 **35–55 篇**，Introduction 8–15 篇、Related Work 20–35 篇、Method/Experiments 5–12 篇，IEEE TPAMI 45–70 篇，严禁虚构文献或堆砌凑数），并将每次成稿必交物升级为 **核心四件套**（`main.tex`、`main.pdf`、六板块三篇原文并排对照文件 `exemplar_section_comparison.md` 与**完整等义中文 Markdown 翻译稿 `main_zh.md`**）；前代快照（v2.2 / v3.0 / v3.1 / v3.2）均无损归档于项目 `tmp/`，变更见 [CHANGELOG.md](CHANGELOG.md)。

> **核心范式：1 个整体母模板 + 3 篇同向顶会小模板（真实逐段逐句句法节奏仿写）+ 100% 源码/实测事实锚定**
> - **核心四件套交付**：每次成稿交付 ① `main.tex`（≥ 30 篇真实核验引文）、② 本机 `pdflatex` 实编 `main.pdf`、③ 私有并排对比文件 `exemplar_section_comparison.md`（按六大板块依次完整陈列 `[E1]`→`[E2]`→`[E3]`→`[Ours]` 原文及逐段逐句仿写对应表，严禁随投稿包外发）、④ **完整中文 Markdown 翻译稿 `main_zh.md`**（非提纲/摘要，完整等义保留六大板块、全部编号公式 `$$...$$`、Markdown 表格、图注、算法步骤、引文标识、全文 0 问句与 Conclusion 末句具体 Limitation；严禁随英文投稿源码包外发）。
> - **六大自动化门控 + 谷歌学术引文溯源硬规**：自动化静态审计（`validate_paper_structure.py`）硬拦截 **全文 0 问句（`?` / `？`）**、**公式一式一行一序号**、**正文轻行内公式（禁用重型行内赋值/复合式，默认 `< 2.2` 个/百词）**、**10-gram 零原文抄袭**、**全文去重实引文献 ≥ 30 篇（`--min-citations 30`）**与 **`main_zh.md` 完整性/0 问句/末句 Limitation（`--zh-translation`）**；在此基础上，Stage 2 与 Gemini 终审逐条执行 **Google Scholar（谷歌学术）`Cite → BibTeX` 定位溯源 + 官方出版页交叉纠错 + `REFERENCE-AUDIT.md` 留档**（自动脚本只核实引文键数，不替代谷歌学术人工/调研核验；遇验证码/反爬绝不绕过、绝不伪称通过）。
> - **母模板定骨相**：[master-macro-template.md](templates/master-macro-template.md) 锁定六大逻辑板块的推进链、文献深度配额、证据绑定与退出门控。
> - **3 篇小模板定文风与逐句节奏**：[exemplar-imitation-protocol.md](references/exemplar-imitation-protocol.md) 与 [micro-exemplar-schema.json](templates/micro-exemplar-schema.json) 从同方向顶会/顶刊论文提取 `exemplar_dna.json` 与本机私有六板块原文 `exemplar_sections.json`，**逐段逐句仿写顶会叙事节奏与句法结构，严禁抄袭原文内容、句子、命名或数据**。
> - **优先级仲裁铁律**：**科学真实性与源码/实测边界 > 母模板与六大自动化硬门控 > 目标会刊官方规定 > 3 篇小模板共识 > 单篇小模板特色**。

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
2. **逆向提炼 `exemplar_dna.json` 与本机六板块原文 `exemplar_sections.json`**：`exemplar_scout.py` 在严格执行 `--exclude` 盲测过滤后，同步导出工作底稿 `exemplar_dna_skeleton.json`（含每节 `word_count` 与 `total_word_count`）及本机私有分段原文 `exemplar_sections.json`（六大板块干净段落列表，专供后续逐段逐句仿写对照与 10-gram 查重，严禁随投稿包外发）。进入 Stage 3 前，阅读 3 篇小模板完整正文，补齐正式书目字段（`year`、`url`、`main_body_pages` 及 `pdf|arxiv|tex` 来源类型）并按 [micro-exemplar-schema.json](templates/micro-exemplar-schema.json) 产出正式 `exemplar_dna.json`。

### Stage 2：联动 `suhan-paper-research` 调研真实痛点与 Related Work 证据包

按 [调研与引文核验](references/research-and-citation-audit.md) 执行（解耦联动，不侵入对方源码）：

- 调用 `suhan-paper-research`（`paper_scout.py --top 80` 或按子方向多查询合计召回 60–100 篇候选池 + `ask-sol --research --effort high`）调研目标方向近 2–3 年顶会**真实存在的痛点与反例**（严禁凭空编造假痛点或从模块名倒推痛点），区分正式顶会/顶刊与预印本，构建包含 **35–60 篇核验候选题录**的痛点证据表与 `references.bib`（支撑最终成稿 **≥ 30 篇、推荐 35–55 篇**唯一实引文献）。
- **Google Scholar（谷歌学术）全量引文硬规**：论文实际引用的**每一条学术文献均必须来源于 Google Scholar（`scholar.google.com`）定位与官方 `Cite → BibTeX` 导出**（同时检查 `All versions / 所有版本`），再以出版社/会议论文集/官方 DOI 落地页交叉纠正 Scholar 偶发的漏作者、旧预印本年或错误页码（记为 `Scholar 定位，官方纠正`），并在论文外留档 `REFERENCE-AUDIT.md`。禁止从 3 篇小模板直接照搬引用串、为凑引用数堆砌无关文献或使用 `\nocite{*}`；若自动化访问谷歌学术触发验证码/反爬校验，**严禁绕过验证码，亦严禁伪称已通过谷歌学术导出**，须在 `REFERENCE-AUDIT.md` 如实标明“受阻待人工/可见浏览器核验”。

### Stage 3：融合生成 `writing_blueprint.json`

在动笔写正文前，将「[整体母模板](templates/master-macro-template.md) + `exemplar_dna.json` + `repo_fact_sheet.json` + `suhan-paper-research` 痛点/引文包 + [会刊校准表](references/venue-profiles.md)」合成为唯一写作蓝图 `writing_blueprint.json`：

- 明确六大板块每段的 `rhetorical_plan`、`evidence_bindings`、`math_and_figure_slots`、`citation_keys`，以及 `conclusion.closing_limitation_spec`。
- 按[会刊校准表](references/venue-profiles.md)锁定全长篇幅预算（单栏 ICLR/NeurIPS 8–9 页推荐 **4,800–6,800 词**、`<3,800` 词告警；双栏 CVPR/ICCV/ICML 8 页推荐 **4,500–6,200 词**、ACL/EMNLP 长文 8 页推荐 **4,500–6,000 词**、双栏均 `<3,600` 词告警），禁止把单栏长文压缩成单薄提纲。
- 提前完成 Method 的**四元图文联动矩阵**与 Experiments 的**证据盘点表 + 可补充可视化图表清单**。

### Stage 4：逐板块逐段逐句高拟真仿写（按需加载专项手册）

依据 `writing_blueprint.json`、`exemplar_dna.json` 与 `exemplar_sections.json` 中的三篇参考文献真实句法节奏、段落推进与衔接方式，**逐板块逐段逐句仿写**，同时 100% 替换为本项目真实源码与调研证据（严禁复制原文内容、句段或数据，绝不继承任何问句修辞！），按以下推荐顺序起草：

| 板块 | 必读专项手册 | 核心硬要求 |
|---|---|---|
| **Method** | [方法：公式与图文自主规划](references/section-playbooks/method-visual-math.md) | **一式一行一序号**（严禁同行多式、严禁 `aligned` 多式合号、严禁无编号陈列式）；**正文轻行内公式**（禁用重型行内公式，以流畅自然英语为主）；建立“源码 ↔ 公式 ↔ 图锚点 ↔ 正文”四元矩阵并输出 `suhan-cvpr-fig` Fact Sheet；工程小瑕疵隔离至 Implementation Details / Appendix |
| **Experiments** | [实验：盘点与补图推荐](references/section-playbooks/experiments-viz-planner.md) | 严格区分“已有实测数值 / 代码支持未跑日志 / 缺失待补”，**零编造数字**；协议态按可证伪科学假设分组组织基准（禁用问句小标题或问句表项）；按 9 类顶会高频图谱输出补图建议单 |
| **Introduction & Related Work** | [引言与相关工作](references/section-playbooks/intro-related-work.md) | Intro 基于 `suhan-paper-research` 真实痛点 → 源码解决架构 → 可验证贡献（引用 **8–15 篇**，Research Question 与小标题一律用陈述句，**0 问句**）；Related Work 按 3–4 条技术主线综合对比 **20–35 篇**最近邻与基石文献，确保全篇唯一实引 **≥ 30 篇（推荐 35–55 篇）**且引用紧贴论断 |
| **Title / Abstract / Conclusion** | [题摘与结论](references/section-playbooks/abstract-conclusion.md) | Abstract 走“问题 → 洞察 → 核心机制 → 关键实证”压缩链（0 问句）；**Conclusion 最后一个完整句子必须明确写出真实、具体、可验证的 Limitation** |
| **全文语言与去 AI 腔** | [反防御性写作与去 AI 腔](references/anti-defensive-writing.md) | 每次调用必读；执行语义级反防御性检查与 0 问句 / 轻行内公式检查，清除 AI 套话与虚高修辞 |

### Stage 5：核心四件套交付、自动化硬审计、本地编译渲染与 Gemini 严审

1. **必交核心四件套（`main.tex` + `main.pdf` + `exemplar_section_comparison.md` + `main_zh.md`）**：
   - 按 [exemplar-imitation-report-template.md](templates/exemplar-imitation-report-template.md) 产出 `exemplar_section_comparison.md`：严格按六大板块（Abstract → Introduction → Related Work → Method → Experiments → Conclusion）依次完整陈列 **`[E1]` 原文 → `[E2]` 原文 → `[E3]` 原文 → `[Ours]` 本文全文 → 逐段逐句仿写对应核对表**（本机私有对照文件，投稿源码包自动排除）。
   - 依据定稿后的 `main.tex` 生成**完整中文 Markdown 翻译稿 `main_zh.md`**：逐板块、逐段、逐句完整等义翻译（**严禁写成大纲、缩写或删节版**），完整保留六大板块标题、全部独立编号公式（`$$...$$` + 原编号）、全部 Markdown 表格与图注、算法步骤与引文键/编号，同样满足全文 **0 问句（`?` / `？`）**、0 占位符且 Conclusion 最后一句明确写出具体可验证 Limitation（本机阅读件，英文投稿源码包自动排除）。
2. **运行 v3.3 只读静态硬审计脚本**：
   ```bash
   python3 scripts/validate_paper_structure.py <draft.tex> \
     --scope paper --bib <references.bib> \
     --venue <cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|auto> \
     --blueprint <work_dir>/writing_blueprint.json \
     --comparison-report <work_dir>/exemplar_section_comparison.md \
     --exemplar-sections <work_dir>/exemplars/exemplar_sections.json \
     --min-citations 30 \
     --zh-translation <work_dir>/main_zh.md --json
   ```
   - 自动硬拦截：**全文唯一实引文献 `< 30` 篇（`unique_citations_count < 30`，排除 `\nocite`）**、**`main_zh.md` 缺失/节选过短/占位符/缺板块/含问句/末句 Limitation 缺口**、**任何正文/标题/图注/表格问句（`question_mark_count == 0`）**、**同行多式 / `aligned` 多式合号 / 无编号陈列式（`display_equation_violations == 0`）**、**重型行内公式 > 3 或行内公式密度 > 3.5/百词**、**10-gram 连续抄袭重合（`max_exemplar_overlap_words < 10`）**、**并排对照报告六板块缺失/未填占位符**、Conclusion 末句 Limitation 缺口、BibTeX 未定义与单/双栏薄稿告警（Introduction `< 5` 篇或 Related Work `< 15` 篇亦自动告警）。
3. **本机 `pdflatex` + `bibtex` 渲染编译与 Gemini 六大硬否决终审**：
   - 执行 `pdflatex` → `bibtex` → `pdflatex` → `pdflatex` 实编生成 `main.pdf`，核查 0 未定义引用、0 `??`、0 严重越栏并逐页视觉检查公式单行排版、30+ 条参考文献渲染与行文清爽度；
   - 按 [7 维红队 Rubric](references/quality-rubric-and-redteam.md) 由 Gemini 逐板块对照 `[E1/E2/E3]` 原文严格审核逐段逐句仿写一致度、文献引用深度（≥ 30 篇真实核验）、`main_zh.md` 完整忠实翻译、0 问句、公式与行内数学格式及 PDF 版面（必要时追加 `ask-sol --review --effort high` 只读复审）：总分 ≥85、全维合格且零【挡上线】项方可放行。
4. **源码包隔离与 `tmp/` 无损归档**：
   - 按 [交付、编译与无损归档](references/release-and-archive.md) 交付对外投稿包（自动剔除 `exemplar_section_comparison.md`、`exemplar_sections.json`、`main_zh.md` 与 `REFERENCE-AUDIT.md`），论文更新验收后将前代/废弃稿件与缓存无损移入该项目目录的 `tmp/suhan-paper-writing/`（**禁止永久删除，不移入系统废纸篓**）。

---

## 二、与其他独立 Skill 的解耦联动

- **联动 `suhan-ai-team` (`ask-sol v2.5.0`)**：长论文多板块/调研/小模板提炼可通过 `--fleet` 并发多个 GPT-6.3-Astra（`--effort high`）执行，最终成稿可通过 `ask-sol --review --effort high` 做独立只读红队终审；契约见 [INTERFACES.md](../../plugins/suhan-ai-team/INTERFACES.md)。
- **联动 `suhan-paper-research`**：在 Stage 2 直接复用其 `paper_scout.py` 与双路红队调研流程，为 Introduction 痛点与 Related Work 提供顶会级实证证据与经过核验的 `.bib`。
- **联动 `suhan-cvpr-fig`**：在 Stage 4 Method 阶段按 `method-visual-math.md §5` 输出标准 Phase 0 Fact Sheet，无缝交接绘制顶会级框架主图/模块图及原生可编辑 `.pptx`。

---

## 三、维护本 Skill

- 仅当用户明确要求升级/修改 Skill 或通过盲测批判定位到 Skill 根因缺陷时修改本目录；普通论文写作不自动修改 Skill。
- 更新前须将旧版快照带 SHA-256 归档至 `tmp/`，保持上游 [anti-defensive-source/](references/anti-defensive-source/) 原文与 MIT 许可证完整保留；每次修改脚本须运行 `python3 -m unittest discover -s scripts/tests -v` 全部通过。
