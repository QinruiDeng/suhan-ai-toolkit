# 论文交付、编译与无损归档 · v3.4

每次成稿交付同版英文主稿 `main.tex`、本机 `pdflatex` 实编的 `main.pdf`、本机私有的六板块三篇原文[并排对照件](../templates/exemplar-imitation-report-template.md) `exemplar_section_comparison.md` 和三态中文审阅包。投稿用 Overleaf-ready `source.zip` 只含英文源稿及编译依赖。对照件、`exemplars/exemplar_sections.json` 及论文外引文清册 `REFERENCE-AUDIT*.md` 仅限本机私用，禁止上传或外发。

按“冻结同版输入 → 核稿 → 编译验收 → 验证新交付 → 归档旧版 → 复查可恢复性”执行。项目根目录指用户论文项目。版本更新失败时保留当前可用版与全部原始材料。

## 1. 版本与目录

- 对外交付统一用 `v主.次`，主次号均为非负整数，按数值分段比较。沿用项目序列，首次正式交付可从 `v1.0` 开始。改变研究主线或主结果协议升主号并重置次号，同一主线内修文、补图和勘误升次号。论文版本独立于 Skill、调研与制图工具版本。
- 工作入口保持 `main.tex`，英文主稿为主版本，文献库及图件使用稳定相对路径。版本化副本不替代同版交付物。以项目短名 `Study` 为例，可对外提供 `Study-v1.2-en.tex`、`Study-v1.2-en.pdf` 和 `Study-v1.2-source.zip`。源码包保留可直接选作主文件的 `main.tex` 与完整依赖，说明独立导出的英文源稿所需资源。
- 三态中文审阅包须在投稿包外单独提供。记录主稿、译稿、图表及源码包的版本对应关系，不得沿用旧译稿代替本版。
- 冻结时记录本次变更、输入版本、主文件、图表来源、编译环境、核验状态和产物校验值。可复用项目现有交付记录，无需改动共享 JSON 结构。

## 2. Stage 5 核稿与门控

逐节对照 `repo_fact_sheet.json`、`exemplar_dna.json` 与 `writing_blueprint.json`。核对题目、作者与匿名状态、术语、贡献强度、公式符号、图表编号与面板、单位、有效数字、引用键、负结果及最后一句局限。

### 三态中文审阅包

**① 必交 `main_zh.md`**　以同版 `main.tex` 为准，写出中文标题，逐节逐段翻译摘要、引言、相关工作、方法、实验、结论及其余全文（含附录与声明）。`main_zh.md` 用清晰的 Markdown 标题标出六板块。英文修订后同步更新译稿，允许自然语序，禁止缩写成摘要或提纲。

- 全部编号陈列公式逐式用 `$$...$$` 排版，以 `\tag{原编号}` 对齐英文式号。逐表转为 Markdown，保留表头、单位、单元格和脚注。逐一核对图注、算法步骤、引文及交叉引用。
- 数字、正负方向、条件、证据强度均须一致。`observed` 译作“观察到”，不得写成“证明”。`unmeasured` 译作“未测量”，不得写成“无效”。禁止编造数字。两稿结论末句均写明同一具体局限和受限结论。

**② 同模板双栏中文 PDF**　用 `scripts/build_venue_zh_pdf.py` 构建，沿用目标双栏模板，以 XeLaTeX + `xeCJK` 独立编译。macOS TinyTeX 补包时给 `tlmgr` 指定清华 TUNA 镜像 `--repository https://mirrors.tuna.tsinghua.edu.cn/CTAN/systems/texlive/tlnet`，此选项不传给 Python 脚本。先实测本机字体能否按字体族名加载，中文正文用 `Songti SC`、黑体标题用 `Heiti SC`，西文用 `Times New Roman`。核对字重、标点、中西文混排和缺字日志，避免把系统字体名当作字体文件路径。缺字体或静默回退时先解决再验收。逐页核对双栏换行、式号、图表与题注。

**③ 移动端阅读与 Word 批注稿**　用 `scripts/export_zh_docx.py` 导出 `.docx`，在移动端检查可读性，在 Word 中核对段落、表格、公式与批注定位。两种导出均以同版译稿为准，英文、图版或公式变更后重新同步并核对三态。导出参数以对应脚本的实际帮助为准。

### 同版全文审计

先从工具仓库根目录取得验证器绝对路径并查看帮助。按第 3 节实编后，在论文项目根目录对同版 `main.tex` 与 `main.pdf` 执行全文审计。

```bash
validator="$PWD/skills/suhan-paper-writing/scripts/validate_paper_structure.py"
python3 "$validator" --help
```

六节各自按 [E1] → [E2] → [E3] → [Ours] → 逐段逐句仿写对应表核齐四份全文、精确段句、独立依据、篇幅密度、24 项原创复核和自审记录。`--imitation-report` 是 `--comparison-report` 的等价别名。`VENUE` 由项目提供，取 `cvpr|iccv|eccv|neurips|iclr|icml|acl|emnlp|ieee|auto`，已知会刊时显式指定。以下示例适用于具名方法，`METHOD_NAME` 取实际正式方法名。无独立名称时仅省去 `--method-name "$METHOD_NAME"`，仍检查自指短语。

```bash
python3 "$validator" main.tex --scope paper --bib references.bib \
  --venue "$VENUE" --blueprint writing_blueprint.json \
  --comparison-report exemplar_section_comparison.md --exemplar-sections exemplars/exemplar_sections.json \
  --min-citations 30 --zh-translation main_zh.md \
  --method-name "$METHOD_NAME" --pdf main.pdf --json
```

**v3.4 自动审计与人工复核**　检查 Related Work 自指、引言贡献段首强调及 `We <active verb>` 平行句式、摘要字数与数值密度、粗体和清单腔。按蓝图 `module_registry` 复核禁用别名。逐项处理 `\texttt`、`\textsc`、公式缩字号、`snake_case`、`\noindent\textbf` 堆砌，以及表格 `\resizebox`、竖线、小数位和最优次优错标。自动扫描后仍须按[红队清单](quality-rubric-and-redteam.md)检查语义、排名方向和渲染结果。

**引文门控**　`--scope paper` 下 `--min-citations 30`（默认 30）对应 `min_citations`。`unique_citations_count` < 30 触发 ERROR。常规全长稿 `intro_citation_count` < 5 或 `related_work_citation_count` < 15 触发 WARNING，须复查覆盖。逐键回查 `verified_references.bib`、原文与所支持的分句，合并同文异键和不同版本。全文实引且去重核验 ≥ 30 篇，任何未核验或虚构引用均否决。

**中文稿门控**　`--zh-translation main_zh.md` 必须执行，检查 `zh_translation_checked` 为 `true` 且无错误。文件可读、非空，六板块均有正文，问句（含 `?`、`？`）和未填占位符均为 0，`zh_char_count` ≥ 英文正文词数 × 0.7，结论末句通过具体 Limitation 检查。字数只用于识别缩水，须另行逐段核对完整性和等义性。

**Stage 5 全文门控**　`question_mark_count` 必须为 0，核查正文、各级标题、图表题注与表格单元格。`display_equation_violations` 必须无违规，按[数学手册](section-playbooks/method-visual-math.md)复查一式一行一序号、唯一标签与轻行内公式。`heavy_inline_math_count` >3 或 `inline_math_per_100_words` >3.5 自动报错，人工清除所有重型行内公式，密度建议 <2.2 个/百词。`max_exemplar_overlap_words` 必须 <10，逐句核实三篇原文与初稿的风格对应和独立证据。缺六板块对照、任一报错、未实编或版面有缺陷均不得放行。

核对输出、退出状态与多文件工程实际覆盖范围，逐项处置错误与告警。按[会刊预算](venue-profiles.md)复核严格正文英文实词数，单栏 `<3,800`、双栏 `<3,600` 词回查深度。ACL / EMNLP 表题在表上须移至表下并重编。旧版缺参或仅查 `--scope section` 时记录缺口，不能签署全文通过。另做[引文核验](research-and-citation-audit.md)、[末句核查](section-playbooks/abstract-conclusion.md)和[红队验收](quality-rubric-and-redteam.md)。

## 3. 本地编译、Overleaf 与独立复编

**XF-02 / OPS-01 环境切换**　已有授权、线上版本同步且编译稳定时，可在 Overleaf 微调少量措辞、题注或断行，改后同步回本地。涉及多文件、图表重排、字体或依赖调整、中文导出，或线上超时、配额受限、编译不稳定时，切回本地完成修改、全量编译、审计与逐页检查。冻结同版输入，交付经独立复编的 Overleaf-ready `source.zip`。线上成功不能替代本地验收，未经授权不上传或覆盖。未在线实测时明确标注。

### 本地英文主稿

在论文项目根目录用目标模板实编，保留本轮日志。

```bash
pdflatex -interaction=nonstopmode -halt-on-error main.tex && \
  bibtex main && \
  pdflatex -interaction=nonstopmode -halt-on-error main.tex && \
  pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

每步须成功。复查 `main.blg` 与最后一遍 `main.log`，若仍提示重跑，处理原因并编至引用收敛。会刊另需其他引擎或文献后端时追加相应验收并记录实际命令，不能替代本机 `pdflatex` 硬门控。

**字体与浮动体**　按[会刊版式](venue-profiles.md)检查 IEEE/Times 的 `newtxtext` + `newtxmath`，禁用 `times` + `amssymb`。逐份执行 `pdffonts main.pdf`，并用第 2 节 `--pdf main.pdf` 检查同版成品，要求 `CMR` / `CMMI` / `CMSY` / `CMEX` 零嵌入、References 页零漂移浮动体。确认 `pdffonts` 和 `pdftotext` 可用，跳过检查不得判通过。双栏稿逐页复核方法图页顶 `[t]` 每页至多一张、实验区 `\setcounter{bottomnumber}{0}` 和 `\setcounter{dbltopnumber}{2}`、同页关联表图合入 `table*[t]`（表上图下，`\captionof{figure}`，零夹字）。Conclusion 和 References 页均不得出现图表。复查末页 `\IEEEtriggeratref{N}` 或 `\balance` 的双栏平衡效果。

**放行门槛**　打开本轮渲染的 PDF 逐页检查，要求 **0 未定义引用**（含引文和交叉引用）、**0 `??`、0 越栏**。逐处对照溢出警告，核查公式、图表及题注无截断或重叠，ACL / EMNLP 表题均在表下。记录正文截止处、实编正文页数与 PDF 总页数，核对页限、图文比例、留白及末页视觉平衡。把页码、问题与复验结论写回本机对照件末尾的 Gemini 门控摘要，更新顶部总表实编页数并在原项目重跑全文审计。未实编或未逐页检查不得放行。

### XF-01 · `source.zip` 干净解压与独立全量复编硬门控

只从已核准的英文依赖清单新建压缩包，禁止增量更新旧包。包根直接包含 `main.tex`，收齐子文件、图片、`.bib`、项目所需的 `.cls`、`.sty`、`.bst` 和自定义宏文件。使用 `zip` 时在打包命令末尾追加以下排除参数，根目录和任意子目录均适用。

```bash
-x '*_zh*' '*_中文版*' '*.docx' \
   'exemplar_section_comparison.md' '*/exemplar_section_comparison.md' \
   'exemplar_sections.json' '*/exemplar_sections.json' \
   'REFERENCE-AUDIT*.md' '*/REFERENCE-AUDIT*.md' 'tmp/*' '*/tmp/*'
```

用 `unzip -Z1 source.zip` 逐项复核全路径。出现排除项、其他译稿副本、私有材料、构建缓存、绝对路径或越界依赖即退回重建。禁止把私有对照、译稿或核验文件同步到 Overleaf、盲评目录或共享归档。

每次打包后在项目之外创建全新空目录。仅解压待交付的包，禁止从工作树补文件、复用辅助文件或通过本机搜索路径加载项目私有依赖。独立运行 `pdflatex → bibtex → pdflatex × 2`。

```bash
check_dir="$(mktemp -d)" && \
  unzip -q source.zip -d "$check_dir" && (
    cd "$check_dir" &&
    pdflatex -interaction=nonstopmode -halt-on-error main.tex &&
    bibtex main &&
    pdflatex -interaction=nonstopmode -halt-on-error main.tex &&
    pdflatex -interaction=nonstopmode -halt-on-error main.tex &&
    pdffonts main.pdf
  )
```

所有步骤退出成功且生成可读 PDF。核对 `main.blg`、最终 `main.log` 和成品，必须 **0 Error、0 Undefined、0 Missing File**。对复编 PDF 重做字体、浮动体与逐页检查，在原项目运行第 2 节命令时把 `--pdf main.pdf` 换为 `--pdf "$check_dir/main.pdf"`，私有审计输入留在包外。若缺类文件、宏、图件或引用，修复依赖清单、重建包并换新空目录从头复验。记录包校验值、复编日志与验收结果。

| 环节 | 动作 | 验收 |
|---|---|---|
| 准备源码包 | 从实际引用收集子文件、图片、文献库、获准分发的类与样式文件及必要生成物。核对文件名大小写、路径和字体 | 无本机绝对路径、越出项目的依赖、私有链接、无关日志或归档目录。匿名包检查文件名、批注和 PDF 元数据 |
| 选择环境 | 按目标模板指定主文件、引擎、TeX 发行版与文献后端。中文独立编译时记录所需字体与引擎 | 两端对同一语言稿使用兼容设置，避免依赖本机专有字体或未申明的外部步骤 |
| 本地验证 | 执行上述编译与逐页验收，定位缺字、缺图、重复标签和越栏 | 日志与 PDF 同版，修订后重新编译并复验 |
| Overleaf 验证 | 在获准使用的项目中选择相同主文件和对应编译设置，从头编译，保留日志及生成的 PDF | 无权限或环境不可用时标注该端未验证，不能以另一端结果代签。未经授权不上传或覆盖项目 |
| 成品复读 | 对照两端 PDF 的页数、关键数值、公式编号、图中文字、表格、参考文献和结论末句 | 逐页检查截断、换页、栏宽、可读性和目标会规。版本差异造成版面变化时记录原因并复核，禁止强制换页掩盖溢出 |

只将实际通过约定检查的版本标为定稿。对每个环境分别记录已验证、未验证或失败及原因。新包须能独立解包并解析依赖，确认交付清单、文件大小、校验值和打开结果后才切换版本。

## 4. 无损归档与恢复

1. 所有私有材料仅在本机按版本归档，与外发包隔离。更新前先保全旧版可恢复快照，尤其是将被覆盖的稳定入口、图件和文献库。列出前代版本、旧草稿、废弃图表、过期压缩包和临时构建产物。查清所有活动引用、共享资产和保留要求，不能把仍在使用的依赖移走。
2. 新版验收后，将前代与废弃文件统一移入项目根目录 `tmp/suhan-paper-writing/`。按旧版本、归档批次、原相对路径分层，例如 `tmp/suhan-paper-writing/v1.1/batch-01/figures/overview.pdf`。无版本废稿可按日期分批。遇重名新建批次，不覆盖、不永久删除。
3. 记录原路径、归档路径、所属版本、原因、时间、字节数及 SHA-256。移动前后核对件数、大小与校验值，跨文件系统先复制核验再完成迁移。失败立即暂停，保留两侧副本及映射，按原路径回退，禁止清空目录。
4. 排除 `tmp/` 后重新验证当前包依赖与编译，抽取前一版到独立目录按映射恢复，检查主文件和关键图表。若发现误移，先恢复依赖再复验。最终报告当前版本、英文稿、对照件、三态中文审阅包及源码包路径、核验范围、未决项、归档位置和恢复结果。
