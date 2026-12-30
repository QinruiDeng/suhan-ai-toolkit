# v3.4 — 2026-12-30

基于 DualBridge 与 CREST-Net 两场端到端 IEEE/顶会实战复盘及导师审阅返工清单，完成写作规范、双栏工业级排版、表格红队防线、三态中文审阅包与自动化校验全链路升级；旧版 v3.3 完整快照（含 SHA-256 校验）已无损归档至项目 `tmp/suhan-paper-writing-v3.3-backup/`。

- **叙事与章节级规范升级（PW-01 / PW-07 / PW-08 / PW-09 / PW-10）**：
  - **Related Work 默认 100% 客观中性综述**：删除旧版鼓励段尾自夸对比条文，要求仅聚类前人路线并在每组末尾点出客观 open gap，禁止出现本文方法名、`our method`、`we propose` 等自推表述（`validate_paper_structure.py --method-name` 自动审计）。
  - **Introduction 贡献列表并行规范**：严禁在 `\item` 段首添加 `\textbf{...}`/`\emph{...}` 粗体小标题，强制统一以 `We <active verb> ...` 平行起句（中文统一「我们……」）。
  - **Method 极简二句导语、多图联动与命名锁定**：`§III` 至 `§III-A` 导语上限 1 短段 2 句（55–80 词）；`writing_blueprint.json` 支持 `module_registry` 锁定唯一模块全称/缩写及禁用别名（脚本硬报错拦截）；新增「1 总览图 + K 模块解剖图」`figure_symbol_registry` 与图/英/中三向一致性联动协议。
  - **标题与摘要克制红线**：标题默认 `MethodName: Concise Technical Subtitle`（10–16 词）；摘要严格控制 180–250 词（`<= 260`）、仅展 2–3 组顶层核心指标及相对 SOTA 增幅、禁用 `\textbf`、禁用机械 `First/Second/Third`、零代码标识符。
- **全局排印纯净、纯 `booktabs` 表格与防“自拆台”六条红队铁律（PW-02 / PW-03 / PW-04 / PW-06）**：
  - 正文/标题/表格/图注禁用 `\texttt`、`\textsc`（方法名用常规大小写）、`snake_case` 代码标识符（如 `w_future`/`wo_future`）与连续自然段段首 `\noindent\textbf{...}` 堆砌；严禁对独立公式局部缩字号（`\small`/`\footnotesize`/`\scriptsize`/`\resizebox` 报 ERROR）；IEEE/Times 模板强制 `newtxtext` + `newtxmath` 并经 `pdffonts`（`--pdf`）核查零 Computer Modern 字体泄漏。
  - 固化实验表格六条红队铁律（Table I 按发表年份升序分领域汇总 + Table II 展开、禁复现/预印本双列、主表 `>= 6` 基线、压力/鲁棒表禁混入中间消融子模块防反超自毁、消融表零 `--` 拆左右双面板、删冗余 `1st Count` 与尾部小表）、4–5 行渐进叠加/留一法主消融结构（`-Ctrl` 下沉正文或附录）、统一原生字号与纯 `booktabs`（禁竖线 `|` 与 `\resizebox` 失真）、小数位统一与最优 `\textbf`/次优 `\underline` 排名自动核验。
  - 固化双栏顶会浮动体统筹：方法图每页至多 1 张页顶 `[t]`、实验区 `\setcounter{bottomnumber}{0}` 全页顶推进、同页关联表图合并为原子化「表上图下」`table*[t]` 容器（`\captionof{figure}` 零夹字）、References 页零漂移浮动体（`--pdf` 自动核查）与末页双栏等高平衡。
- **三态中文审阅包与干净解压复编门控（PW-05 / XF-01 / XF-02 / OPS-01）**：
  - 在必交 `main_zh.md` 基础上新增通用脚本 `scripts/build_venue_zh_pdf.py`（`XeLaTeX + xeCJK` 同会刊双栏中文 PDF，含 macOS TinyTeX 清华 TUNA 镜像与 `Songti SC`/`Heiti SC` 实测字体配置）与 `scripts/export_zh_docx.py`（无裸 LaTeX 符号的可批注 Word `.docx`），并将 `*_zh*`、`*_中文版*`、`*.docx` 纳入 `source.zip` 自动排除。
  - 确立 `source.zip` 交付前必须在干净临时目录解压并独立跑通完整 `pdflatex -> bibtex -> pdflatex × 2` 的硬门控；明确 Overleaf 线上微调 vs 本地闭环编译分工，并在红队手册加入二手审阅文档与原视频/批注 PDF 交叉核准铁律。
- **Schema 与测试全面加固**：
  - `templates/micro-exemplar-schema.json`、`scripts/exemplar_scout.py`、`scripts/validate_paper_structure.py` 同步升至 `schema_version: "3.4"`（向下兼容 `3.0–3.4`）；纯标准库 `unittest` 由 119 项扩至 **183 项**全部通过（含独立只读终审全部边界修复）。

# v3.3 — 2026-12-28

依据用户对文献调研深度与中文交付物的两项硬要求，完成引文深度硬门控与核心四件套升级；旧版 v3.2 完整快照（含 SHA-256 校验）已无损归档至项目 `tmp/suhan-paper-writing-v3.2-backup/`。

- **顶会文献调研深度硬门控（全篇 ≥ 30 篇去重核验实引，推荐 35–55 篇）**：
  - 在 `SKILL.md`、`templates/master-macro-template.md`、`references/venue-profiles.md`、`references/research-and-citation-audit.md` 与 `references/section-playbooks/intro-related-work.md` 中固化顶会级引文预算：Stage 2 使用 `paper_scout.py --top 80`（或多子查询叠加召回 60–100 篇候选池）构建 **35–60 篇核验候选题录**；成稿分节配额要求 Introduction **8–15 篇**、Related Work 跨 3–4 条主线 **20–35 篇**、Method & Experiments **5–12 篇**，全篇去重实引 **≥ 30 篇（推荐 35–55 篇，IEEE TPAMI 45–70 篇）**，严禁编造 BibTeX、无关堆砌或 `\nocite{*}` 凑数。
  - `scripts/validate_paper_structure.py` 新增 `--min-citations <int>`（默认 `30`，`0` 显式关闭），统计 `unique_citations_count`（排除 `\nocite`）、`intro_citation_count`、`related_work_citation_count` 与 `min_citations`；全长论文低于阈值硬报错，Introduction `< 5` 或 Related Work `< 15` 自动告警。
- **全量 Google Scholar（谷歌学术）引文溯源与 `REFERENCE-AUDIT.md` 硬规**：
  - 恢复并升级全量谷歌学术引用规范至 `SKILL.md`、`references/research-and-citation-audit.md`（新增 §2.1）、`templates/master-macro-template.md`、`references/section-playbooks/intro-related-work.md`、`references/quality-rubric-and-redteam.md` 与 `references/release-and-archive.md`：要求所有实际引用的学术文献均须经 **Google Scholar (`scholar.google.com`) 定位与 `Cite → BibTeX` 导出**（含 `All versions` 核查），并以官方出版社/会议论文集页面交叉纠错（记为“Scholar 定位，官方纠正”），随交付目录提供论文外 `REFERENCE-AUDIT.md`（自动排除出英文投稿 `source.zip`）；明确遇验证码/反爬校验时**严禁绕过、严禁伪称已通过谷歌学术核验**。
- **核心四件套交付：新增完整中文 Markdown 翻译稿 (`main_zh.md`)**：
  - 将 Skill 每次成稿必交物由三件套升级为**核心四件套**：`main.tex`、`main.pdf`、`exemplar_section_comparison.md` 与 **`main_zh.md`**（完整等义中文翻译稿，严禁缩写成提纲/摘要，须完整保留六大板块、全部编号公式 `$$...$$`、Markdown 表格、图注、算法步骤、引文标识、0 问句与 Conclusion 末句具体 Limitation；英文对外投稿源码包自动排除 `main_zh.md` 与私有对照件）。
  - `scripts/validate_paper_structure.py` 新增 `--zh-translation <path>`，自动审计 `main_zh.md` 非空、0 占位符、六板块齐全、0 中英文问句（`?`/`？`）、Conclusion 末句通过中英双语 `concrete_limitation()` 强语义检查、汉字字数对等度（`zh_char_count >= int(word_count * 0.7)`）及公式/表格同步告警，输出 `zh_translation_checked` 与 `zh_char_count`。
- **Schema、脚本版本与 Gemini 六大独立否决门控同步升级**：
  - `templates/micro-exemplar-schema.json`、`scripts/exemplar_scout.py` 与 `scripts/validate_paper_structure.py` 同步升级至 `schema_version: "3.3"`（Schema 向下兼容 `["3.0", "3.1", "3.2", "3.3"]`）；`references/quality-rubric-and-redteam.md` 将 Gemini 独立否决门控由 4 项扩展至 **6 项**（新增引文深度 `< 30` 否决与 `main_zh.md` 缺失/节选/失真否决）。
  - 纯标准库 `unittest` 扩展至 **119 项**全部通过（覆盖 `--min-citations` 无条件整稿硬门控、`\iffalse`/`\iff`/YAML frontmatter/Markdown 链接与 LaTeX 引号隔离、分节引文告警、`--zh-translation` 完整性/问句/中英文占位符/空板块/中文否定与空泛局限拦截、向上取整精确整数汉字字数下限、多行公式/长表同步告警与多版本 Schema 校验）。

# v3.2 — 2026-12-28

依据用户对多场顶会盲测初稿的深度批注，完成四项核心硬门控升级与核心三件套交付重构；旧版 v3.1 完整快照（含 SHA-256 校验）已无损归档至项目 `tmp/suhan-paper-writing-v3.1-backup/`。

- **核心三件套交付 + 六板块三篇原文并排逐段对比文件 (`exemplar_section_comparison.md`)**：
  - 明确 Skill 每次成稿核心交付 **`main.tex`、`main.pdf` 与本机私有对照件 `exemplar_section_comparison.md`**（投稿源码包自动排除私有对照文件）。
  - 重构 `templates/exemplar-imitation-report-template.md` 为六板块（Abstract → Introduction → Related Work → Method → Experiments → Conclusion）逐板块并排格式：每个板块依次完整呈现 **`[E1]` 原文 → `[E2]` 原文 → `[E3]` 原文 → `[Ours]` 本文全文 → 逐段逐句仿写对应核对表**。
  - 升级 `scripts/exemplar_scout.py` 在 `--exclude` 盲测过滤后自动导出干净分段原文 `exemplar_sections.json`（`schema_version: "3.2"`），升级 `templates/micro-exemplar-schema.json` 兼容 `["3.0", "3.1", "3.2"]`。
- **全文 0 问句硬门控 (`audit_questions`)**：
  - 全链路模板、手册与红队量表统一禁止在正文、章节/段落标题、图注与表格中使用问句（`?` / `？`），Research Question 与消融设问一律改写为客观学术陈述句或名词短语标题。
  - `scripts/validate_paper_structure.py` 自动扫描主文可见文本并硬报错拦截任何问句（输出 `question_mark_count`），同时豁免 URL、引文、注释与代码块。
- **公式一式一行一序号 + 正文轻行内公式硬门控 (`audit_equations` & `audit_inline_math`)**：
  - 彻底清除旧版“背景可用无编号方程”冲突条文，确立**每条独立陈列公式占一行且有唯一编号**（禁止同行多式并排、禁止 `aligned`/`gathered` 多式合号、禁止无编号陈列式）及**正文以自然英语叙述为主、禁用重型行内赋值/复合公式**。
  - `scripts/validate_paper_structure.py` 自动检测并硬拦截同行多式、多式共用单号、无编号陈列式（`display_equation_violations`），并自动审计重型行内公式与行内公式密度（`heavy_inline_math_count`、`inline_math_per_100_words`，`> 3` 重型或 `> 3.5`/百词报 ERROR）。
- **逐句真仿写 + 10-gram 零抄袭审计 & Gemini 四大否决门控**：
  - `validate_paper_structure.py` 新增 `--comparison-report`（`--imitation-report` 等价别名）与 `--exemplar-sections <path>`，自动校验六板块 `[E1]/[E2]/[E3]/[Ours]` 实质并排正文并对主稿执行 10 词滑动窗口连续重合查重（`max_exemplar_overlap_words >= 10` 报错）。
  - 在 `references/quality-rubric-and-redteam.md` 中将上述四项升级为 Gemini 评判独立否决（【挡上线】）硬门控；纯标准库 `unittest` 扩至 **95 项**全部通过（覆盖官方模板填满自验、多文件 `\input` 展开、同/跨行公式、`file://`/绝对路径/同 DOI 别名盲测过滤及隐私安全 10-gram 查重）。

# v3.1 — 2026-12-28

基于 **FlightGPT (EMNLP 2025, UAV VLN)**、**INSID3 (CVPR 2026 Oral, 免训练语义分割)** 与 **DiffusionNFT (ICLR 2026 Oral, 扩散强化学习)** 三场跨领域顶会盲测及用户评审反馈完成精准增强。旧版 v3.0 完整快照（含 SHA-256 校验）已无损归档至项目 `tmp/suhan-paper-writing-v3.0-backup/`。

- **解决单栏/双栏篇幅过薄问题（会刊校准全长预算 + 自动薄稿告警）**：
  - 在 `templates/master-macro-template.md` 与 `references/venue-profiles.md` 中确立六大会刊正文英文实词预算（单栏 ICLR/NeurIPS 8–9 页推荐 **4,800–6,800 词**、`<3,800` 词告警；单栏 ECCV 14 页推荐 **5,200–7,500 词**；双栏 CVPR/ICCV/ICML 8 页推荐 **4,500–6,200 词**、ACL/EMNLP 长文 8 页推荐 **4,500–6,000 词**、双栏 `<3,600` 词告警；IEEE TPAMI 12 页推荐 **6,000–8,500 词**），明确如何在零数字编造下通过形式推导、反例边界与假设驱动对照达成饱满顶会体量。
  - 升级 `scripts/validate_paper_structure.py` 新增严格正文词数统计 `count_prose_words()`、JSON 输出字段（`word_count`、`section_word_counts`、`venue_word_budget`、`imitation_report_checked`）、10 种 `--venue` 取值（新增 `iccv`/`eccv`/`emnlp`）、单/双栏薄稿告警与 ACL/EMNLP 表题在表下检查。
- **强制交付可追溯《三篇小模板仿写对应报告》(`exemplar_imitation_report.md`)**：
  - 新增标准模板 `templates/exemplar-imitation-report-template.md`，升级 `templates/micro-exemplar-schema.json` 至 v3.1（兼容 `"3.0"`/`"3.1"`，新增每节可选 `word_count` 与每篇可选 `main_body_pages` / `total_word_count`），升级 `scripts/exemplar_scout.py` 自动计算每节正文词数与全文词数并在共识中取中位数。
  - 在 `references/exemplar-imitation-protocol.md`（新增步骤⑥）、`references/quality-rubric-and-redteam.md` 与 `scripts/validate_paper_structure.py --imitation-report` 中将 `exemplar_imitation_report.md` 固化为 Stage 5 必检件（自动校验 `[E1/E2/E3]`、六大板块、逐段映射表、篇幅对比与原创复核）。
- **修复多框架嵌套仓与多数据集仓的 Stage-0 静态剖析缺陷 (`scripts/repo_analyzer.py`)**：
  - 新增第三方/嵌套框架子仓检测 `detect_vendored_dirs()`（输出 `vendored_dirs_detected`，自动识别 `LLaMA-Factory`、`open-r1*`、`third_party`、`vendor` 等），实施“项目自有文件优先遍历 + 第三方预算封顶 + `0.15×` 权重降权”，彻底解决 FlightGPT 被嵌套框架淹没导致领域误判为通用 RL 的问题。
  - 净化 `existing_experiments.result_files`（剔除第三方及 `data_examples/`、`evaluation/*/mapping.json`、`example.json` 等非结果文件）；自动扫描非第三方 `datasets/*.py` 词干补全 `datasets_detected`（成功检出 INSID3 全部 9 个跨域分割数据集）并过滤绝对路径杂项。
- **写作规范精细化与本机 `pdflatex` 渲染验收门控**：
  - 在 `references/section-playbooks/method-visual-math.md` 与 `references/anti-defensive-writing.md` 新增“工程瑕疵与边缘实现隔离原则”（代码小缺陷下沉至 Implementation Details / Appendix，保持 Method 主叙事聚焦范式与数学）；在 `experiments-viz-planner.md` 新增协议态“可证伪科学假设分组”指引。
  - 在 `SKILL.md` 与 `references/release-and-archive.md` 固化本机 `pdflatex` + `bibtex` 双遍编译与 PDF 逐页视觉核查门控。
- **跨三方向全量回归验收**：纯标准库 `unittest` 扩展至 **68 项**全部通过；在 FlightGPT（9 页双栏 PDF，4,903 词，盲测综合 **89.5/100**）、INSID3 CVPR 2026 Oral（8 页双栏 PDF，4,899 词，盲测综合 **92/100**）与 DiffusionNFT Round 2 三套真实代码仓/初稿上完成端到端回归验证。

# v3.0 — 2026-12-28

彻底重构 `suhan-paper-writing`：由单一 IEEE 视觉检测/分割项目规范升级为**全领域通用的 SOTA 顶会 / 顶刊论文写作 Skill**（支持 CVPR/ICCV/ECCV、NeurIPS、ICLR、ICML、ACL/EMNLP、IEEE TPAMI/Transactions）。旧版 v2.2 完整快照（含 SHA-256 校验）已无损归档至项目 `tmp/suhan-paper-writing-v2.2-backup/`。

- **核心范式升级（1 母模板 + 3 同向顶会小模板 DNA 引擎）**：
  - 新增 `templates/master-macro-template.md`（六大板块推进骨架、证据绑定与硬退出门控）与 `templates/micro-exemplar-schema.json`（Draft 2020-12 强校验 Schema，封闭 `[SLOT]` 语法杜绝原文抄袭）。
  - 新增 `references/exemplar-imitation-protocol.md`（代码定方向 → 自动抽取或用户导入 3 篇同向标杆含盲测 `--exclude` 防泄漏 → 逆向提炼 `exemplar_dna.json` → 融合生成 `writing_blueprint.json` → 逐板块零抄袭四项自检）与 `references/venue-profiles.md`（六大会刊体系校准表）。
- **四大板块深度手册重构 (`references/section-playbooks/`)**：
  - `intro-related-work.md`：显式联动 `suhan-paper-research` 调研真实领域痛点与可核验文献，再锚定用户源码架构与贡献。
  - `method-visual-math.md`：内置 5 级自主公式/图/伪代码决策矩阵、四元图文联动矩阵（代码 ↔ 公式 ↔ 图锚点 ↔ 正文）与 `suhan-cvpr-fig` Phase 0 Fact Sheet 无缝交接。
  - `experiments-viz-planner.md`：严格区分三类证据状态（零编造数字），内置 9 类顶会高价值实验可视化图表推荐引擎与《可补充实验与可视化图表建议单》模板。
  - `abstract-conclusion.md`：确立题摘四步压缩链与 **Conclusion 最后一个完整句子必须写明具体可验证 Limitation** 的硬性规范。
- **全流程质量与零依赖自动化工具集 (`scripts/`)**：
  - 新增 `scripts/repo_analyzer.py`（AST 静态剖析模型架构、核心路径加权领域识别、Python 配置与真实数据集目录检测、训练循环内联数学/Loss 候选提取、7 类标准可视化缺口信号与归档目录排除，输出 `repo_fact_sheet.json`）。
  - 新增 `scripts/exemplar_scout.py`（四源检索 + 用户 PDF/TeX/MD/TXT/arXiv 导入 + 读正文前置盲测 `--exclude` 与通用 URL 别名硬过滤 + 离线 DNA Schema 白名单校验 + 中英文准确分句与引用簇密度统计 + 零虚构书目输出 `exemplar_dna_skeleton.json`）。
  - 重构 `scripts/validate_paper_structure.py`（多顶会六板块检查、Method 公式与图引用覆盖审计、**Conclusion 末句 Limitation 强语义硬门控（拦截否定句/泛化套话/纯展望句）**、蓝图 `math_and_figure_slots` 核对、源码泄漏/贡献结构/微段碎片与去 AI 腔告警及 `--json` 输出），配套 **46 项**纯标准库 `unittest` 单元测试全部通过。
  - 升级 `references/anti-defensive-writing.md`（保留 `anti-defensive-source/` 上游原文与 MIT 许可）、`references/research-and-citation-audit.md`、`references/quality-rubric-and-redteam.md`（7 维 100 分制 Rubric + 2026 顶会原文盲测协议）与 `references/release-and-archive.md`。
- **多轮真实 2026 顶会盲测闭环验收**：以 ICLR 2026 Oral 开源项目 `NVlabs/DiffusionNFT` 为盲测对象完成 2 轮“盲写初稿 → 对照原文红队批判 → 返修 Skill 根因 → 复测”，七维总分由 Round 1 的 **80/100** 提升至 Round 2 的 **94/100**（全 7 维达标，英文 `.tex` 与同步中文阅读稿均 0 errors / 0 warnings）。
- **剥离旧单项目私有内容**：移除绑定 YOLO-DSF 番茄检测的 `project-profile.md` 等 8 份旧版视觉专属文档（已归档于 `tmp/`）。

# v2.2 — 2026-12-17

- 按用户要求统一更新迭代的旧版归档位置：每次论文更新并验证交付后，将确认废弃、老旧及前代版本的旧PDF、中文稿、源码ZIP、重复解压目录与构建缓存统一移入**该项目目录下的 `tmp/` 文件夹**（例如 `<project>/tmp/suhan-paper-writing/YYYYMMDD-before-vX.Y/`，保留相对路径与哈希记录），不再移入操作系统废纸篓或项目外目录，禁止直接永久删除。
- 同步更新 `SKILL.md`、`references/release-workflow.md`、`references/review-checklist.md` 与 `agents/openai.yaml`。

# v2.1 — 2026-12-02

- 按用户要求，每次论文检查/更新逐条核验全文实际引用的Google Scholar来源、引用元数据与正式出版状态，不限新增条目或预印本。
- 明确Scholar引用导出、所有版本检查、出版社交叉纠错、未匹配/受阻与非论文来源的记录方式，禁止伪称全量通过。
- 每次论文更新完成并验证交付后，清理已废弃旧稿、ZIP、重复解压目录与排版缓存；保留唯一来源、其他有效期刊稿及实验依据，使用可恢复废纸篓和哈希清单。
- 用户确认仅更新后清理，不创建定时任务；调和旧规则中一概不删历史PDF的表述。
- 同步入口、UI、研究流程、交付流程及审查清单；v2.0逐文件校验备份在项目.agents/skill-history，保留外部原文和许可证。
- 本次仅升级skill，不表示当前论文已按新规则完成全量引文核验，也不修改论文/训练/Overleaf。

# v2.0 — 2026-11-15

以YOLO-DSF当前论文及用户逐轮修改要求进行结构重写，不再按旧版本追加重复条款。

- 全面更新题目、摘要/关键词、Introduction、Related Work、Method、Experiments、Conclusion与引用规范；摘要明确行内三点，贡献三条均We开头。
- 用研究问题—机制协同—证据组织全文，落实简洁单行编号公式、图文具体联动、文献多篇综合与必要来源归因。
- 统一当前单列设置表、合并精度/开销对比表和五组组合消融表；独立说明排名、年份引用、两位参数量、数值/双语同步及非单调结果。
- 新增项目基准与版本交付指南；对外论文文件必须使用v主版本.次版本，论文版本与skill版本独立，保留main.tex稳定入口。
- 更新四图提示词规则与Python字体、裁剪、自然浮动及Overleaf全文回读/编译/下载验收。
- 重整每次必读的反防御性规则与检查清单，保留原始外部skill和MIT许可证。
- 修复结构脚本漏识别LaTeX abstract的问题，补充片段模式、文档/引用/公式环境检查，并说明自动检查限度。
- 移除旧的分割专用泛化、必须八组消融/历史分组、贡献Experiments开头、空泛段末局限等冲突模板。
- 保留并逐文件SHA-256验证v1.15归档；名称、目录、UI元数据与入口版本一致。本次不修改论文科学内容、不改训练代码、不本地编译、不操作Overleaf。

以下保留历史变更作为记录，不作为当前版本指令。

# v1.15 — 2026-11-14

Added the user’s whole-paper figure–text integration requirement. Method explanations identify a verified panel, region or branch and connect its computation to the named research problem. Experiment analysis starts from actual table rows and plotted observations, quotes matching values/differences, and distinguishes metric and cost implications. Require substantive discussion for every figure/table and synchronized bilingual captions, references and numeric prose. Reconciled superseded project guidance with the current approved unified protocol and five displayed component configurations while retaining source evidence and negative results. Archived v1.14 outside the active skills directory, byte-verified all 14 files, and recorded ZIP/file SHA-256 values before the version update.

# v1.14 — 2026-11-14

Added the user's research-problem-centered narrative requirement for both languages: titles, abstracts, Introduction and Method explain the representation problem, central design and coordinated mechanisms, rather than framing the contribution as adding three modules. Revised abstract, contribution and architecture templates to match. Experiments/Implementation Details retain accurate implementation sources, versions/configurations, inherited behavior, modifications and baseline/control relationships with citations; reproducibility information is not defensive writing. Updated entrypoint, section playbook, review checklist and anti-defensive guidance. Preserved existing Method organization and verified-result constraints. Archived v1.13 outside the active skills directory, verified every file byte-for-byte and recorded the archive SHA-256 before updating. No manuscript or experiment files changed.

# v1.13 — 2026-11-06

Added the user’s explicit prohibition on forced page breaks, including indirect column-mode switching and forced float flushing. Updated layout guidance to use native floats and natural text flow. Added explicit whitespace requirements: remove artificial paragraph gaps, empty columns and unnecessary section/table page breaks; check both sides of forced breaks. Retain Method top-figure sequence and conditional experiment figure-above-table placement. Do not fabricate content or distort images to fill pages. Archived v1.12 and verified all file SHA-256 values before updating.

# v1.12 — 2026-11-06

Added the user-requested page layout: Method architecture/module figures one per page at the top from the Method opening page; Experiments preferably one available figure plus one table per page, with figure above table. Do not reintroduce excluded figures or create missing experiments to meet layout. Require visual verification of the Overleaf PDF and retain the single-column compact settings table. Archived v1.11 and verified every archived file byte-for-byte; archive SHA-256 recorded.

# v1.11 — 2026-11-03

Added experiment-writing rules distilled from the supplied CrackTriFuse-Net and SDRV-Net papers: protocol-first organization, question--evidence--analysis paragraphs, self-contained grouped tables, controlled handling of stronger historical records, explicit non-monotonic ablation reporting, and table-backed efficiency figures. Added a rule to omit experiment subsections whose evidence is absent. v1.10 was archived and SHA-256 recorded before this update.

# v1.10 — 2026-11-02

Keep Method paragraphs predominantly verbal. Replace dense inline assignment chains, nested operators and routine basis/normalization formulas with prose; retain short symbols and necessary simple values. Do not evade the small core-equation budget by moving equations inline. Preserve reproducibility in notes/supporting material and check printed readability, figures and bilingual text. v1.9 archived and byte-verified before this update.

# v1.9 — 2026-11-02

Clarified user scope: remove source references from current-module explanations in Introduction/Method, retain cited literature review and provenance, without adding originality claims. This is a project preference, not a universal academic rule.

# v1.8 — 2026-11-02

Use module-centered narration; remove repeated source-name/old-alias clauses in current-method descriptions, retain necessary citations and evidence-based attribution. No unsupported independent-invention claims.

# v1.7 — 2026-11-02

Added problem → mechanism → core equations → interpretation ordering for every Method subsection; a few core equations, each one printed line with its own number; immediate figure/text/equation/bilingual consistency review. Preserve attribution and code mapping when renaming modules. v1.6 verified archive retained in .agents/skill-history/.

# Version history

## 1.6 — 2026-11-02
- Require an unheaded Method preamble before the first subsection: framework/figure, upright inline module roles, then data flow.
- Preserve Introduction-to-module order and avoid duplicating contributions in the preamble.
- Place this manuscript’s inherited training objectives and inference details in Experiments/Implementation Details; retain original objective contributions in Methodology where applicable.
- Add code-grounded scientific-figure prompting, exact topology/label checks, print-size readability, and raster/vector distinction.
- Record the verified organizational patterns from the two supplied reference papers.
- Archive and byte-verify v1.5; synchronize the active directory, skill name and UI metadata.


## 1.5 — 2026-11-02
- Add anti-defensive checks for every section on every invocation, including sentence-level audits.
- Preserve evidence integrity, necessary uncertainty, negative results and Conclusion limitations.
- Record source commit and preserve original bilingual skill and MIT license.
- Archive and byte-verify v1.4; synchronize active name, version and UI metadata.


## 1.4 — 2026-11-01
- Require upright Introduction problem names and one-to-one linkage to the three Methodology modules.
- Related Work: at most two paragraphs per subsection, at least two relevant papers per paragraph, one to three sentences per paper, with synthesis and no current-model descriptions.
- Synchronize entrypoint, playbook, research workflow, checklist and example boundaries.
- Archive and SHA-256 verify v1.3 before updating the active folder.


## 1.3 — 2026-11-01

User-requested revision based on the supplied CrackTriFuse-Net and SDRV-Net drafts.

- Introduction: require exactly three named representation mismatches at the end of the paragraph immediately before the method introduction. Each point explains cause and consequence; the next paragraph maps the method to the problems.
- Related Work: restrict prose to prior literature and field-level limitations. Remove old instructions to close paragraphs by explaining the current method, configuration, or experimental plans.
- Update the entrypoint, section templates, research-scouting workflow, review checklist, and reference-use caveats consistently.
- Record the user’s future update trigger “同步在skill上修改注明”; increment the version and document agreed changes on explicit skill-update requests.
- Preserve v1.2 in ../../skill-history/internal-paper-writing-v1-2-before-1-3.zip, verified byte-for-byte before renaming the active directory.

## 1.2 — previous installed version

Original project-local version; installation date not reconstructed here.
