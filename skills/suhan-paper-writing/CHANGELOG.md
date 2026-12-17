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
