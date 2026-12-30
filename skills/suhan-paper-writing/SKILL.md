---
name: suhan-paper-writing
description: >-
  Universal SOTA top-venue academic paper writing skill (v3.4) for CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/ACL/EMNLP/IEEE across AI, ML, Embodied AI, Robotics, 3D, Diffusion, LLM, and Vision. Delivers 4 core outputs (main.tex, locally compiled main.pdf, section-by-section 3-exemplars-vs-ours exemplar_section_comparison.md, and complete Chinese review pack containing main_zh.md, same-venue 2-column XeLaTeX/xeCJK Chinese PDF, and editable Word .docx) with >= 30 Google-Scholar-sourced verified citations hard gate (target 35-55, Cite->BibTeX + publisher cross-check + REFERENCE-AUDIT.md), neutral Related Work survey, parallel We-verb contributions, Method 2-sentence preamble & module_registry, LaTeX font purity (0 CM/texttt/textsc/eq-shrink), pure booktabs uniform-size tables & 6 red-team table rules, atomic table-above-figure 2-column float governance, clean-unpack source.zip recompile verification, true sentence/paragraph-level stylistic imitation, 10-gram anti-plagiarism, 0-question & 1-eq-per-line gates, light inline math, and project tmp/ archival.
---

# Suhan Paper Writing（v3.4）— 通用 SOTA 顶会 / 顶刊论文写作 Skill

版本：3.4，2026-12-30。在 v3.3 基础上，结合 DualBridge 与 CREST-Net 两场端到端 IEEE/顶会实战复盘及导师审阅反馈完成工业级出版排版与红队升级：固化 **Related Work 100% 客观中性综述**、**全局 LaTeX 字体纯净门控（禁 `\texttt`/`\textsc`/公式缩字号/`pdffonts` 零 CM 泄漏）**、**纯 `booktabs` 统一字号与防“自拆台”六条实验表格红队铁律**、**原子化「表上图下」双栏浮动体统筹**、**中文三态审阅包（`main_zh.md` + 同模板双栏 `XeLaTeX/xeCJK` 中文 PDF + 可批注 `.docx`）**、**`source.zip` 干净临时目录解压复编硬门控**及全套自动化脚本校验；前代快照（v2.2 / v3.0 / v3.1 / v3.2 / v3.3）均无损归档于项目 `tmp/`，变更见 [CHANGELOG.md](CHANGELOG.md)。

> **核心范式：1 个整体母模板 + 3 篇同向顶会小模板（真实逐段逐句句法节奏仿写）+ 100% 源码/实测事实锚定**
> - **核心四件套与三态中文审阅包**：每次成稿交付 ① `main.tex`（≥ 30 篇真实核验引文）、② 本机 `pdflatex` 实编 `main.pdf`、③ 私有并排对比文件 `exemplar_section_comparison.md`（按六大板块依次完整陈列 `[E1]`→`[E2]`→`[E3]`→`[Ours]` 原文及逐段逐句仿写对应表，严禁随投稿包外发）、④ **三态中文审阅包**——必交完整等义中文 Markdown 翻译稿 `main_zh.md`（非提纲/摘要，完整保留六大板块、全部编号公式 `$$...$$`、Markdown 表格、图注、算法步骤、引文标识、全文 0 问句与 Conclusion 末句具体 Limitation），并可通过 `scripts/build_venue_zh_pdf.py`（`XeLaTeX + xeCJK`）与 `scripts/export_zh_docx.py` 一键导出同模板双栏中文 PDF 与易批注 `.docx`（均自动排除出英文投稿 `source.zip`）。
> - **全链路自动化门控 + 谷歌学术引文溯源硬规**：自动化静态审计（`validate_paper_structure.py v3.4`）硬拦截 **全文 0 问句（`?` / `？`）**、**公式一式一行一序号且严禁局部缩字号**、**正文轻行内公式（禁用重型行内赋值/复合式，默认 `< 2.2` 个/百词）**、**10-gram 零原文抄袭**、**全文去重实引文献 ≥ 30 篇（`--min-citations 30`）**、**`main_zh.md` 完整性/0 问句/末句 Limitation（`--zh-translation`）**、**`module_registry` 禁用别名**，并自动审计 Related Work 中性综述（`--method-name`）、`\texttt`/`\textsc`/`snake_case` 代码腔、`\noindent\textbf` 堆砌、贡献列表去黑体与 `We <verb>` 并行、摘要五红线、表格 `\resizebox`/竖线/小数位/最优次优排名，以及 `--pdf` 零 CM 字体与 References 页零漂移浮动体；Stage 2 与 Gemini 终审逐条执行 **Google Scholar（谷歌学术）`Cite → BibTeX` 定位溯源 + 官方出版页交叉纠错 + `REFERENCE-AUDIT.md` 留档**（自动脚本只核实引文键数，不替代谷歌学术人工/调研核验；遇验证码/反爬绝不绕过、绝不伪称通过）。
> - **母模板定骨相**：[master-macro-template.md](templates/master-macro-template.md) 锁定六大逻辑板块的推进链、文献深度配额、`module_registry`、证据绑定与退出门控。
> - **3 篇小模板定文风与逐句节奏**：[exemplar-imitation-protocol.md](references/exemplar-imitation-protocol.md) 与 [micro-exemplar-schema.json](templates/micro-exemplar-schema.json) 从同方向顶会/顶刊论文提取 `exemplar_dna.json` 与本机私有六板块原文 `exemplar_sections.json`，**逐段逐句仿写顶会叙事节奏与句法结构，严禁抄袭原文内容、句子、命名或数据**。
> - **优先级仲裁铁律**：**科学真实性与源码/实测边界 > 母模板与全链路自动化硬门控 > 目标会刊官方规定 > 3 篇小模板共识 > 单篇小模板特色**。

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
| **Method** | [方法：公式与图文自主规划](references/section-playbooks/method-visual-math.md) | **导语极简二句范式**（`§III` 到 `§III-A` 上限 2 句 / 55–80 词）；**一式一行一序号且严禁局部缩字号**；**正文轻行内公式**；锁定 `module_registry` 唯一命名并清除 `snake_case` 代码标识符；建立“源码 ↔ 公式 ↔ 图锚点 ↔ 正文”四元矩阵与「1 总览 + K 模块图」三向同步，输出 `suhan-cvpr-fig` Fact Sheet |
| **Experiments** | [实验：盘点与补图推荐](references/section-playbooks/experiments-viz-planner.md) | 严格区分三类证据状态，**零编造数字**；落实**防“自拆台”六条实验表格红队铁律**（Table I 按发表年份升序分领域汇总 + Table II 展开、禁复现/预印本双列、主表 `>=6` 基线、压力表禁混入中间子模块、消融零 `--` 改左右双面板、删冗余 `1st Count`/尾巴小表）与纯 `booktabs` 统一原生字号、小数位/排名零错标 |
| **Introduction & Related Work** | [引言与相关工作](references/section-playbooks/intro-related-work.md) | Intro 基于 `suhan-paper-research` 真实痛点 → 源码解决架构 → 贡献列表（引用 **8–15 篇**，**0 问句**，**禁 `\item \textbf{...}` 段首黑体，强制 `We <active verb>` 句式并行**）；**Related Work 强制 100% 客观中性综述**（跨 3–4 条主线对比 **20–35 篇**，每组以客观 open gap 收束，**禁提本文方法名与自夸对比**），全篇唯一实引 **≥ 30 篇（推荐 35–55 篇）** |
| **Title / Abstract / Conclusion** | [题摘与结论](references/section-playbooks/abstract-conclusion.md) | 标题默认 `MethodName: Concise Subtitle`；Abstract 严守五红线（180–250 词、仅 2–3 组核心指标及相对 SOTA 增幅、禁 `\textbf`、禁 `First/Second/Third`、0 问句）；**Conclusion 最后一个完整句子必须明确写出真实、具体、可验证的 Limitation** |
| **全文语言、排印与去 AI 腔** | [反防御性写作与去 AI 腔](references/anti-defensive-writing.md) | 每次调用必读；正文/标题/表格/图注禁用 `\texttt`、`\textsc` 与 `snake_case` 代码词；严禁连续自然段堆砌 `\noindent\textbf{...}`；执行语义级反防御性检查与 0 问句 / 轻行内公式检查 |

### Stage 5：核心四件套交付、自动化硬审计、本地编译渲染与 Gemini 严审

1. **必交核心四件套 + 三态中文审阅包（`main.tex` + `main.pdf` + `exemplar_section_comparison.md` + `main_zh.md` / 同模板双栏中文 PDF / `.docx`）**：
   - 按 [exemplar-imitation-report-template.md](templates/exemplar-imitation-report-template.md) 产出 `exemplar_section_comparison.md`（六大板块完整陈列 `[E1]`→`[E2]`→`[E3]`→`[Ours]` 原文及逐段逐句仿写对应表，本机私用）。
   - 依据定稿后的 `main.tex` 生成完整等义中文译稿 `main_zh.md`（0 问句、0 占位符、Conclusion 末句具体 Limitation），并按需调用 `scripts/build_venue_zh_pdf.py`（`XeLaTeX + xeCJK`，IEEE/双栏同版式）与 `scripts/export_zh_docx.py` 产出同模板双栏中文 PDF 与易批注 `.docx` 供导师审阅。
2. **运行 v3.4 只读静态硬审计脚本**：
   ```bash
   python3 scripts/validate_paper_structure.py <draft.tex> \
     --scope paper --bib <references.bib> \
     --venue <cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|auto> \
     --method-name "<MethodName>" \
     --blueprint <work_dir>/writing_blueprint.json \
     --comparison-report <work_dir>/exemplar_section_comparison.md \
     --exemplar-sections <work_dir>/exemplars/exemplar_sections.json \
     --min-citations 30 \
     --zh-translation <work_dir>/main_zh.md \
     --pdf <work_dir>/main.pdf --json
   ```
   - 自动硬拦截：**全文唯一实引文献 `< 30` 篇**、**`main_zh.md` 缺失/节选过短/占位符/缺板块/含问句/末句 Limitation 缺口**、**任何问句（`question_mark_count == 0`）**、**公式违规或局部缩字号（`display_equation_violations == 0`、`display_math_shrink_violations == 0`）**、**重型行内公式 > 3 或密度 > 3.5/百词**、**10-gram 抄袭重合**、**`module_registry` 禁用别名泄漏**；并自动审计 Related Work 自提、`\texttt`/`\textsc`/`snake_case` 代码词、`\noindent\textbf` 堆砌、贡献列表句式并行、摘要五红线、表格 `\resizebox`/竖线/小数位/最优次优排名以及 `--pdf` 零 CM 字体与 References 页零漂移浮动体。
3. **本机 `pdflatex` + `bibtex` 渲染编译、原子化浮动体核查与 Gemini 终审**：
   - 执行 `pdflatex` → `bibtex` → `pdflatex` → `pdflatex` 实编生成 `main.pdf`（IEEE/Times 模板启用 `newtxtext` + `newtxmath`，经 `pdffonts` 验证零 CM 字体泄漏），核查 0 未定义引用、0 `??`、0 越栏，并逐页确认方法图逐页页顶 `[t]`、同页关联表图原子化「表上图下」零夹字、References 页零浮动体漂移与末页等高平衡；
   - **Overleaf vs 本地编译分工**：少量微调可线上改 Overleaf；凡全篇重构、多图重排与全套自动质检，优先本地闭环编改验收，交付经干净临时目录解压复编通过的 Overleaf-ready `source.zip`。
   - 按 [7 维红队 Rubric](references/quality-rubric-and-redteam.md) 由 Gemini 严格终审（收到二手审阅总结且有原视频/批注 PDF 时须回查原画面核准图号与页码）：总分 ≥85、全维合格且零【挡上线】项方可放行。
4. **干净解压复编验证、源码包隔离与 `tmp/` 无损归档**：
   - 按 [交付、编译与无损归档](references/release-and-archive.md) 打包对外投稿 `source.zip`（自动剔除 `exemplar_section_comparison.md`、`exemplar_sections.json`、`main_zh.md`、`*_zh*`、`*_中文版*`、`*.docx`、`REFERENCE-AUDIT*.md` 与 `tmp/`），**打包后必须解压至干净临时目录独立完整跑通 `pdflatex -> bibtex -> pdflatex × 2` 验证零缺失依赖**；论文更新验收后将前代/废弃稿件与缓存无损移入该项目目录的 `tmp/suhan-paper-writing/`（**禁止永久删除，不移入系统废纸篓**）。

---

## 二、与其他独立 Skill 的解耦联动

- **联动 `suhan-ai-team` (`ask-sol v2.5.0`)**：长论文多板块/调研/小模板提炼可通过 `--fleet` 并发多个 GPT-6.3-Astra（`--effort high`）执行，最终成稿可通过 `ask-sol --review --effort high` 做独立只读红队终审；契约见 [INTERFACES.md](../../plugins/suhan-ai-team/INTERFACES.md)。
- **联动 `suhan-paper-research`**：在 Stage 2 直接复用其 `paper_scout.py` 与双路红队调研流程，为 Introduction 痛点与 Related Work 提供顶会级实证证据与经过核验的 `.bib`。
- **联动 `suhan-paper-experiment`（论文三部曲中游）**：当项目已由 `suhan-paper-experiment` 完成骨干复现、创新模块兼容性验证与多轮审稿人委员会 `PASS` 终裁时，Stage 0/3/4 可直接承接其 `exp_hub/writing_handoff/` 交付包（`experiment_handoff.json` 三态证据底账、`module_registry.json`、通过六条表格红队铁律的 `table_blueprints.json`/`tables/*.tex`、`figure_blueprints.json`/`csv/*.csv`、`cvpr_fig_fact_sheet.md` 与 `EXPERIMENT-AUDIT.md`），零幻觉直写 Method 与 Experiments。
- **联动 `suhan-cvpr-fig`**：在 Stage 4 Method 阶段按 `method-visual-math.md §5` 输出标准 Phase 0 Fact Sheet，无缝交接绘制顶会级框架主图/模块图及原生可编辑 `.pptx`。

---

## 三、维护本 Skill

- 仅当用户明确要求升级/修改 Skill 或通过盲测批判定位到 Skill 根因缺陷时修改本目录；普通论文写作不自动修改 Skill。
- 更新前须将旧版快照带 SHA-256 归档至 `tmp/`，保持上游 [anti-defensive-source/](references/anti-defensive-source/) 原文与 MIT 许可证完整保留；每次修改脚本须运行 `python3 -m unittest discover -s scripts/tests -v` 全部通过。
