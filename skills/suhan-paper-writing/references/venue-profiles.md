# 六大会刊体系的写作与版式校准 · v3.4

**以当年官方 Author Kit 为准。** 下表按列明的主会研究论文或期刊常规稿校准。先核对 `target_venue` 的年份、赛道、稿型和提交阶段，再打开该行官方指南、模板样例与提交表。工作坊、短文、数据集专轨、综述及特刊不得直接沿用主会长文预算。若当届规则有变，更新本次写作计划，并记录所依据的官方条款位置。

## 版式和计页

表中“图下、表上”表示图注在图下方，表题在表上方。图表与图表题注均占正文版面，计算英文实词时剔除公式、浮动体、参考文献与附录。样式名用于识别模板，审稿与终稿选项、类文件、参考文献样式从该届示例继承，IEEE/Times 字体按下述门控核验。图表位置未被官方单独规定时，按表内写作惯例排版并与实际样例核对。

| 体系与官方入口 | 初投页数及例外 | 终稿或其他阶段 | 栏数与 LaTeX 类 / 宏包 | 题注位置 | 正文推荐实词预算 | 全长稿实引文献（篇） |
|---|---|---|---|---|---|---|
| 1 · [CVPR 2026](https://cvpr.thecvf.com/Conferences/2026/AuthorGuidelines) | 正文最多 8 页，额外页仅放引用文献 | 按 8 页规划，终稿核对出版通知 | 双栏，`article` + `cvpr.sty` | 图下、表上 | 4,500–6,200 | 35–55，≥ 30 |
| 1 · [ICCV 2025](https://iccv.thecvf.com/Conferences/2025/AuthorGuidelines) | 正文最多 8 页，额外页仅放引用文献 | 按 8 页规划，另查当届终稿通知 | 双栏，`article` + ICCV Author Kit 的 `iccv.sty` | 图下、表上 | 4,500–6,200 | 35–55，≥ 30 |
| 1 · [ECCV 2026](https://eccv.ecva.net/Conferences/2026/SubmissionPolicies) | 正文最多 14 页，额外页仅放引用文献，初投主文件不含附录 | 按 14 页规划，终稿核对 Springer 要求 | 单栏，LNCS 的 `llncs.cls` + [`eccv.sty`](https://github.com/paolo-favaro/paper-template) | 图下、表上 | 5,200–7,500 | 35–55，≥ 30 |
| 2 · [NeurIPS 2026 主赛道](https://neurips.cc/Conferences/2026/MainTrackHandbook) | 正文最多 9 页，参考文献、技术附录、强制清单另计 | 终稿正文最多 10 页 | 单栏，`article` + `neurips_2026.sty` | 图下、表上 | 4,800–6,800 | 35–55，≥ 30 |
| 3 · [ICLR 2026](https://iclr.cc/Conferences/2026/AuthorGuide) | 正文最多 9 页，参考文献、文后附录及符合要求的可选声明另计 | 讨论修订及终稿正文最多 10 页 | 单栏，`article` + `iclr2026_conference.sty` | 图下、表上 | 4,800–6,800 | 35–55，≥ 30 |
| 4 · [ICML 2026 主赛道](https://icml.cc/Conferences/2026/AuthorInstructions) | 正文最多 8 页，影响声明、参考文献及附录另计 | 终稿正文最多 9 页 | 正文双栏，`article` + `icml2026.sty` | 图下、表上 | 4,500–6,200 | 35–55，≥ 30 |
| 5 · [ACL / EMNLP 经 ARR](https://aclrollingreview.org/cfp) | 长文最多 8 页，短文最多 4 页。合规的 Limitations、伦理讨论、参考文献及附录另计 | 常规终稿长文 9 页、短文 5 页，按目标会议确认 | 双栏，`article` + `acl.sty` | **图下、表下**，见 [ACLPUB](https://acl-org.github.io/ACLPUB/formatting.html) | 长文 4,500–6,000 | 35–55，≥ 30 |
| 6 · [IEEE TPAMI / Transactions](https://www.computer.org/publications/author-resources/calls-for-papers) | 常规稿先按 12 个双栏页做内部预算，预留参考文献与作者简介。初投硬上限须查具体刊名及稿型 | 单独核对最终排版页数及超页计费线，不能从预算推断初投上限 | 常见双栏，`IEEEtran.cls` 期刊模式，按 [IEEE Template Selector](https://template-selector.ieee.org/) 选择具体刊物 | 图下、表上 | TPAMI 6,000–8,500 | TPAMI 45–70，≥ 30 |

**引文预算**　表中篇数为本流程的推荐范围和硬底线，按常规全长稿全文实际引用并去重核验的独立工作计数，不代表会刊官方配额。低于 30 篇退回 [Stage 2](research-and-citation-audit.md) 扩检，禁止凑数。

**单栏薄稿陷阱**　推荐词数用于全长稿规划，页限以当届模板为准。单栏 ICLR / NeurIPS 按 8–9 页规划，约 2,600 词即使被大图和留白撑满也须回查推导、对照与证伪条件。单栏（含 ECCV）`<3,800` 词、双栏 `<3,600` 词告警。核对实编正文页数，记录有意偏离及依据，禁止以虚构结果补量。

**ACL / EMNLP 表题检查**　逐表核对 `\caption` 位于表体之后，在 PDF 中确认普通表和跨栏表的表题均在表下。`--scope paper` 配合 `--venue acl` 或 `--venue emnlp` 复查表上题注告警，修正后重编。

**期刊检查**　在上表 IEEE Computer Society 征稿入口查找 TPAMI，进入该刊 Information and Submission Guidelines，核对页面刊名和实际稿型。分别确认初投上限、返修上限、参考文献及简介是否计页和最终排版计费线。未核实初投上限时不宣告页数合规。其他 Transactions 逐刊查证。

## Checklist、Limitation 与 Reproducibility

“必需”对应所列版本的官方要求。“建议”用于指导写作。未列作必需的栏目还要核对投稿系统与当届补充通知。**所有目标均执行母模板的结论末句限制要求**，另有独立声明时在正文之外按官方位置展开，沿用蓝图六节结构。

| 体系 | Checklist 与提交动作 | Limitation 与其他声明 | Reproducibility 与材料安排 |
|---|---|---|---|
| CVPR / ICCV / ECCV | CVPR 2026 补充材料阶段必交 [Compute Reporting Form](https://cvpr.thecvf.com/Conferences/2026/ComputeReportingClarification)，第 1、5 节必填，第 2 至 4 节可选。ICCV 2025 逐项核对 [Submission Checklist](https://iccv.thecvf.com/Conferences/2025/SubmissionCheckList)。ECCV 2026 另选主要贡献类型 | 建议在实验或讨论中展示具体失败情形，结论限定场景、传感条件或数据覆盖 | 正文给关键实现与评估设置，匿名补充材料可放详细配置、视频和更多样本。ECCV 2026 的补充材料与初投主文分开 |
| NeurIPS | **必交 Paper Checklist**，按模板逐题作答并指明依据，随正文、参考文献和附录置于同一 PDF，建议置末 | 对照清单讨论假设、限制和潜在影响，可设独立限制章节。不得把实质讨论仅放在清单答案中 | 让回答能定位到实验设置、误差、算力和数据条件。匿名代码、数据另作补充，无法提供时说明原因 |
| ICLR | 投稿时须确认伦理规范。按指南核查影响研究构思或写作的重大 LLM 使用及单独披露要求 | 建议在讨论段明确外推范围。可选 Ethics Statement 放在参考文献前，最多 1 页且另计 | 强烈推荐参考文献前设一段 Reproducibility Statement，不计正文页数，指向正文、附录、证明或匿名代码的具体位置 |
| ICML | 主赛道须提交 Impact Statement，放在正文之后、参考文献之前。2026 终稿如有应披露的财务利益冲突，须在引言末段单独披露 | 社会影响与方法局限分别处理。正文说明假设失效条件，影响声明说明可能后果 | 正文保留判断贡献所必需的证据。参考文献与附录同一 PDF，初投建议另附匿名代码、环境说明和运行步骤，终稿改用存档链接 |
| ACL / EMNLP | ARR 投稿表必填 Responsible NLP Research Checklist，按题核对伦理、数据来源与写作辅助披露 | 长短文均须独立 **Limitations**，在结论后、参考文献前，不另起页，不加新方法、图表、实验或分析。可另列伦理讨论 | 写明数据授权、语言与群体覆盖、划分、模型版本、提示、采样与人工标注协议，匿名软件和数据按 ARR 要求分开提供 |
| IEEE TPAMI / Transactions | 按刊物核对投稿表、出版伦理、利益冲突和扩展稿声明。逐刊确认是否有专门清单 | 建议在 Discussion 展开局限、适用域和失败模式，结论收束。会议扩展稿应明确前作与新增证据 | 给出完整算法、运行环境、数据与代码可用性、版本及访问限制，按该刊要求安排独立补充材料 |

## 将版式落到六节计划

| 体系 | 篇幅紧张时优先保留的论证 | 可移至允许的补充材料 |
|---|---|---|
| CVPR / ICCV / ECCV | 总览图、可比主表、关键消融与失败样本，切换单栏时重排子图和公式 | 更多视角、案例与实现细节 |
| NeurIPS | 贡献类型对应的假设、对照、统计可信度及清单所指证据 | 长证明、超参数搜索细节、扩展分组 |
| ICLR | 可检验的机制假设、关键推导、证伪实验与复现路径 | 完整证明、补充诊断和运行说明 |
| ICML | 明确定义、主命题与条件、关键算法和验证，双栏长式仅续写同一关系，不引入新左端变量 | 非核心引理、更多数据划分与重复试验 |
| ACL / EMNLP | 任务设定、相关工作、语言覆盖与评价有效性，保留独立限制章节 | 完整提示、标注手册、逐类别错误分析 |
| TPAMI / Transactions | 相对前作的实质增量、完整技术链、系统验证及部署边界 | 扩展表格、视频和不影响主结论的推导 |

## 字体与双栏浮动体

**IEEE/Times 字体纯净门控**　英文模板强制加载 `newtxtext` + `newtxmath`，禁用旧式 `times` + `amssymb` 组合。实编后用 `pdffonts main.pdf` 和 `scripts/validate_paper_structure.py` 的 `--pdf main.pdf` 双查，含插图在内不得嵌入 Computer Modern 的 `CMR`、`CMMI`、`CMSY`、`CMEX` 字体。遇到子集前缀仍要检查字体名。查到泄漏时分别回查正文字体、数学宏包与外部图件，修复后全量重编。

1. 所有方法图（`Fig. 1–K`，此处 K 指末张方法图的编号）按阅读顺序提前锚定，统一用页顶 `[t]`，每页至多 1 张方法图。逐页核对[总览与模块图](section-playbooks/method-visual-math.md)和正文指称。
2. 实验区设置 `\setcounter{bottomnumber}{0}`、`\setcounter{dbltopnumber}{2}`，单栏与跨栏浮动体均用 `[t]` 随正文顺序推进。宽表按[实验手册](section-playbooks/experiments-viz-planner.md)重排，不压缩字号。
3. 同页关联表图必须合并为同一 `table*[t]` 原子容器。用 `\begin{table*}[t]` 依次放表格及其表题、图片和 `\captionof{figure}` 图注，再以 `\end{table*}` 收束。确保模板提供或兼容该命令，表上图下、零夹字，不嵌套独立浮动体。表题位置仍遵循上表会规。
4. 严禁任何图表漂入 Conclusion 或 References 所在页。回调锚点、重组面板并复编，逐页确认。末页用 IEEE 的 `\IEEEtriggeratref{N}`（N 取实编参考文献序号）或模板兼容的 `\balance` 平衡双栏。

## Stage 5 全文验证与交付

按[交付流程](release-and-archive.md)在同版实编后运行完整命令，用 `--pdf main.pdf` 复查字体和 References 页，具名方法同时传 `--method-name <Name>`。复核结论页及末页双栏。英文源稿、PDF 和本机私有对照件配套三态中文审阅包，含 `main_zh.md`、同模板双栏中文 PDF 和移动端/Word 批注 `.docx`。中文导出、字体配置、私有文件隔离与 `source.zip` 干净解压复编按同一流程执行。

**Stage 5 全文门控**　`question_mark_count` 必须为 0，核查正文、各级标题、图表题注与表格单元格。`display_equation_violations` 必须无违规，按[数学手册](section-playbooks/method-visual-math.md)复查一式一行一序号、唯一标签与轻行内公式。`heavy_inline_math_count` >3 或 `inline_math_per_100_words` >3.5 自动报错，人工清除所有重型行内公式，密度建议 <2.2 个/百词。`max_exemplar_overlap_words` 必须 <10，逐句核实三篇原文与初稿的风格对应和独立证据。缺六板块对照、任一报错、未实编或版面有缺陷均不得放行。

**提交前检查**　以目标模板渲染的 PDF 逐页核对正文截止处、题注、匿名信息、补充材料归属和声明位置。检查清单中的每项回答均须能回指正文或可用材料。超页优先删重复叙述，禁止压缩页边距、字号或行距，禁止把判断贡献所需的证据藏入附录。
