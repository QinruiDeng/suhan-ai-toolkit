# 三篇同向标杆的学习与零抄袭仿写协议 · v3.4

在本机对照三篇已通过盲测排除的真实原文，逐段逐句仿写句法骨架、论证节奏和衔接方式。实质内容、术语与数据 100% 取自本项目独立源码、调研、推导和实测证据。全程禁读盲测目标正文，严禁移植样文原句、内容、数据、术语或问句修辞。

## ① 读取事实表并锁定方向

1. 读取 `repo_fact_sheet.json`，核对 `schema_version` 为 `"3.0"`、`"3.1"` 或 `"3.2"`，用 `repo_root` 和 `project_name` 确认对象。核查 `vendored_dirs_detected`，旧表缺项时回查目录与调用入口，排除第三方子仓的示例、测试与结果噪声。读 `inferred_domain` 的 `primary_area`、`subtopics`、`keywords`、`confidence`、`evidence_files`，以实际文件核实推断。
2. 从 `architecture_graph` 的 `model_classes`、`pipeline_stages` 和 `losses_and_math_candidates[]` 提炼机制，从 `existing_experiments` 提取数据、指标、运行环境和对照。结合 `suhan-paper-research` 归纳“任务及输入输出、核心瓶颈、解决机制、评估条件”。推断不稳时回查入口和配置，事实相互矛盾时先报告冲突。不能只按相同模型名或领域标签选文。
3. 确认 `target_venue` 和稿型。允许用户直接指定三篇 PDF、arXiv 链接或 TeX 源码，也可混合提供。先取标识与出处，经过步骤②排除后再读正文。三篇全部指定用 `user_provided`，全部检索用 `auto_scouted`，指定一或两篇并补齐用 `hybrid`。区分文献来源与选取方式，`source_type` 分别记录 `pdf`、`arxiv` 或 `tex`。

**通过条件**　能说清要找的任务与至少一条机制或评估匹配依据，且已取得盲测排除标识或明确本次无盲测。

## ② 调用 scout，先排除再选三篇

**盲测硬门控**　先将已给出的目标标题、别名、DOI、arXiv 编号和 URL 归一化。标题做 Unicode NFKC、大小写折叠、空白和标点统一，DOI 去解析器前缀，arXiv 合并版本后缀及摘要页与 PDF 地址。用已知元数据把会议版、预印本、修订版和同一工作的镜像归到同一身份。将用于排除的标识去重写入 `excluded_blind_targets[]`，无盲测才允许 `[]`。不得为找别名去读盲测正文。

在 Skill 根目录先执行 `python3 scripts/exemplar_scout.py --help`。三种模式均通过脚本生成本机对照材料，指定稿无需自动补选。按帮助构造方向、候选来源和输出所需实参，盲测时必须传 `--exclude` 覆盖全部排除标识。下列 Bash 函数中，位置参数为已按脚本帮助组装的实参，环境变量 `BLIND` 取 `1` 或 `0`。该函数只检查调用前提，调用后仍需逐条复核结果。

```bash
run_exemplar_scout() {
    local arg found=0 pending=0
    case "${BLIND:-}" in
        0) ;;
        1)
            for arg in "$@"; do
                if [ "$pending" -eq 1 ]; then
                    [[ "$arg" != -* && "$arg" =~ [^[:space:]] ]] || return 2
                    found=1
                    pending=0
                    continue
                fi
                case "$arg" in
                    --exclude) pending=1 ;;
                    --exclude=*)
                        [[ "${arg#--exclude=}" =~ [^[:space:]] ]] || return 2
                        found=1 ;;
                esac
            done
            if [ "$found" -ne 1 ] || [ "$pending" -eq 1 ]; then
                printf '%s\n' '盲测缺少 --exclude，停止检索' >&2
                return 2
            fi ;;
        *) printf '%s\n' '须先确认是否盲测' >&2; return 2 ;;
    esac
    python3 scripts/exemplar_scout.py "$@"
}
```

- 检索前核实排除值非空且完整，确认脚本在取全文前过滤。脚本缺失、无法应用完整排除集、调用失败或盲测目标不明时停止依赖该次检索的步骤。禁止改为无排除检索再事后删除。
- 用户指定三篇时直接走元数据筛查，无需自动补选。对用户指定项、缓存与脚本返回项一律再做身份去重和排除集比对。命中或疑似同源且无法消歧时隔离，不读全文，不用于风格、事实、引用或相似性比较。指定稿不可用时报告原因，由用户更换或授权混合补齐。
- 从会议论文集、期刊页面或正式录用记录核验标题、会刊与年份。arXiv 仅作可读来源，不能单凭上传记录认定录用。筛选同任务且机制或评估条件相符的顶会或顶刊论文，优先两者都匹配、同目标会刊和同稿型的论文。对每篇用自己的话在 `why_direction_matched` 说明匹配点与关键差异。
- 恰好保留三篇独立工作，必须能读到完整正文。自动检索不足时扩展任务同义词和相邻会刊，保留方向与盲测门控。仍不足时报告缺额，不得用摘要、重复版本或虚构出处凑数。若发现已读材料中混入盲测目标，停用受影响的记录和草稿，报告污染并从干净输入重做。

## ③ 过滤后提取 exemplar_sections.json 并生成 exemplar_dna.json

盲测先用 `--exclude` 排除目标及同源版本，再取全文、分节和导出，禁止先提取再清洗。核对 `scripts/exemplar_scout.py` 的三份输出：`exemplar_candidates.json`、`exemplar_dna_skeleton.json`（`schema_version: "3.4"`）与 `exemplar_sections.json`。最后一份在本机 `exemplars/` 下保存 [E1]、[E2]、[E3] 的六板块分段原文，供写作对照与 10-gram 查重。按唯一 id 对齐三份输出和原件，逐节复原跨栏、断页与合节的段序，核实无遗漏、错配或盲测泄漏后再使用。

`scripts/exemplar_scout.py` 输出的 `exemplar_dna_skeleton.json` 为**工作底稿**：对缺失的 `year`、`url` 保留 `null`（绝不虚构默认年份或假链接），对本地 `.md`/`.txt` 用户输入如实标为 `markdown`/`text` 并在 `stderr` 告警。进入步骤④前，须经人工或检索补全 3 篇完整书目信息并产出严格通过 [JSON Schema](../templates/micro-exemplar-schema.json) 校验的正式 `exemplar_dna.json`。

按 [JSON Schema](../templates/micro-exemplar-schema.json) 填写版本、选择方式、排除集、会刊和三项 `exemplars`。每项写 `id`、`title`、`venue`、`year`、`url`、`source_type`、`why_direction_matched` 和 `section_dna`。优先用规范 DOI 或稳定论文编号作唯一标识。本地文件可用绝对 `file:///` URI，公开稿不得带入本地路径。仅书目身份字段保留必要原名。

**统一计数**　以正式正文为准，复原跨栏与跨页的连续段落，英文实词不计标题、页眉、脚注、公式、浮动体（含题注）、附录和参考文献。列表中每个完整论述项按一段。合并章节按主导功能逐段唯一归节。若确无相应功能，词数、段数和四项密度为零，三个列表为空。无法读取与确实缺节须分开，前者退回选文。

**篇幅记录**　新建 DNA 时 `schema_version` 默认写 `"3.4"`。每篇在 `exemplars[]` 对象内写 `total_word_count`（六节实词之和，非负整数）和 `main_body_pages`（按原版 PDF 核定的正文页数，非负数，可含小数）。保留正文截止页和末页占比依据，剔除另计部分。仅有 TeX 时用对应模板编译核页。上述两项与节内 `word_count` 在 Schema 中可选以兼容 v3.0，v3.4 出报告前须据原文补齐，缺测不得填零或留作“未提供”。

| `section_dna` 键 | 逐篇观察并抽象的关系 | 写作时用本项目证据重建 |
|---|---|---|
| `abstract` | 任务与缺口的引入时机、方法到结果的转折位置 | 独立拟标题，摘要压缩成问题、操作、同口径结果与边界 |
| `introduction` | 对照、证据、假设、设计与贡献间的转折 | 用调研事实推出设计需求，再落到真实架构 |
| `related_work` | 分组依据、对比粒度与引用落点 | 从原始调研重建路线及差异，逐条核对引用 |
| `method` | 总览、定义、局部操作、公式和图的先后 | 从实现或证明独立定义符号、生成图式并验证接口 |
| `experiments` | 检验目标、协议、比较、分析、失败案例的顺序 | 用实验盘点规划主表与补图，按可比条件解释结果 |
| `conclusion` | 回答问题、限定范围与收束的节奏 | 从已证实发现引向具体限制，末句保留该限制 |

对每一篇的每一节填写以下六项，共检查 18 组。

1. `paragraph_count` 记录实际段数。
2. `rhetorical_moves[]` 仅按顺序写 Schema 的功能标签，可重复。不得摘抄主题句。
3. `transition_patterns[]` 只保留两至四个“功能标签 + 字面量 `[SLOT]`”节点，以 ` -> ` 相连，按首次出现去重。例如 `GAP[SLOT] -> ACTION[SLOT] -> EVIDENCE[SLOT]` 表示先陈述缺口再给操作和支撑。禁止原文、翻译、同义改写、专名、数值以及在原句上挖空。所有节点均须命中 Schema 白名单。
4. `density_metrics` 以正文句数除以段数得 `sentences_per_paragraph`。分别将同处引用组数、独立陈列公式块数、正文图表指称次数乘十后除以正文句数，依次填入 `citation_groups_per_10_sentences`、`display_equations_per_10_sentences`、`figure_table_refs_per_10_sentences`。一处多篇引用算一组，公式块归其引入节，缩写与小数点不切句。保留两位小数，分母为零先复核切分。
5. `special_devices[]` 只选实际出现的手法标签，按首次出现去重，禁止存例句、故事或图表内容。
6. `word_count` 记录本节正文英文实词数（非负整数），逐节加总与该篇 `total_word_count` 对账。

**合成共识**　填 `synthesized_style_contract.section_consensus` 的同名六节。每一数值取三篇中位数，确实缺节的零值参与计算。功能和手法每篇至多一票，保留至少两票者。重复动作按第几次出现分别投票。按支持论文中的相对位置中位数排序，顺序冲突时依母模板。无共识的列表留空。将 `anti_plagiarism_guardrails` 的 `abstract_patterns_only`、`independent_terminology`、`independent_evidence`、`overlap_review_required` 全部设为 `true`，其中 `abstract_patterns_only` 约束 DNA 的抽象存储，真实句法在本机对照原文分析。`QUESTION` 和 `question` 仅描述来源，写作时改用陈述，不继承问句。

**通过条件**　用 Draft 2020-12 校验器对 Schema 与实例分别校验。另核对三个 `id` 与论文身份均唯一、排除集无交集、18 组原始记录可回查、共识可重算。Schema 不能判定两种书目记录是否同一工作，也不能替代文本比对。

## ④ 逐段逐句比对三篇原文，生成 writing_blueprint.json

依据[整体母模板](../templates/master-macro-template.md)顺序创建蓝图。先按[会刊校准表](venue-profiles.md)核对年份、稿型、版式、页限与必需声明，在合规篇幅内执行以下优先级。

**科学真实性与硬件边界 > 母模板硬门控 > 三篇小模板共识 > 单篇小模板特色。**

1. 写入 `schema_version`、`master_template_version`（均支持 `"3.0"`、`"3.1"`、`"3.2"`、`"3.3"` 或 `"3.4"`，新版默认写 `"3.4"`）、`target_venue`、`repo_fact_sheet_path`、`exemplar_dna_path`、`research_evidence_path`、可选 `module_registry` 和 `sections`。核对路径可读，目标与 DNA 一致。
2. 在 `sections` 的六个同名板块内先做 `evidence_bindings[]` 与 `citation_keys[]`，再把强制动作排入 `rhetorical_plan[]`，据本研究需要写 `math_and_figure_slots[]`。结论另填 `closing_limitation_spec`。用段号交叉定位，审计说明放入已有计划或绑定项，不增设顶级键。
3. 按节并读 [E1]、[E2]、[E3] 全文，标出段号 P、句序 S。逐段对比起句、论据落点、转折与段尾过渡，逐句拆出主从结构、信息次序、长短句节奏和连接方式。以蓝图段号为索引，在本机对照表逐篇列出拟参照的精确段句与取舍。单篇特色仅在有明确论证用途且符合更高优先级时采用。两篇都省略限制也必须保留结论末句。三篇都报告实机测试而本项目只有仿真时，仅写仿真边界。
4. 逐段标明待证命题、证据定位和结论强度。逐节执行母模板门控，有冲突退回对应证据源，不能用样文填补。

**按证据体量弹性缩放段落数（Elastic Evidence-Proportional Scaling）**　保留 `exemplar_dna.json` 中的实际段数和共识中位数。仅证据完备度相当的成稿可参考该中位数。只调整蓝图中的段落安排，不回改样文统计。

- 先按[实验盘点](section-playbooks/experiments-viz-planner.md)核对主对照、消融与边界证据。精简实验必须按能独立回答的问题压缩段落，合并共享同一证据的分析。
- 仅有源码或协议、无可核实测时，建议将 Experiments 压缩为 5–8 个高密度段落，配协议表或对照设计表。每段至少回答一个实质实验问题，证据更少可再合并。即使三篇成稿中位数为 18 段，也严禁将实现细节拆成 2–3 句的碎片短段凑数。
- 弹性缩放须服从目标会刊全长篇幅底线。压缩实验后复算整稿预算，单栏 `<3,800` 词、双栏 `<3,600` 词告警。按母模板补足有依据的设计对比、推导、反例与证伪协议，禁止把整篇缩成短文或编造结果补篇幅。

## ⑤ 逐段逐句风格仿写与 10-gram 零抄袭硬校验

先写方法与实验，再核对相关工作和引言，最后完成结论、标题与摘要。每段对照三篇原文的推进方式，每句依步骤④选定的句法关系组织独立事实，回读相邻句和上下段，核查论据与过渡。记录 [Ours] 每句对应的三篇段句、采用与舍弃的特征及本项目证据。合并、拆分或新增均解释依据。禁止套原句换词、翻译仿写或把 `[SLOT]`、功能标签和内部路径写入成稿。

**全文 0 问句**　正文、题名、各级标题（含 `\subsection`、`\paragraph`、`\textbf{...}`）、图表题注、表头和单元格禁用 `?` 与 `？`。内部引导、Research Question 和消融设问全部改为客观陈述句或名词短语，禁止只删问号。`question_mark_count` 必须为 0。

按[数学手册](section-playbooks/method-visual-math.md)执行一式一行一序号和正文轻行内公式。严禁同行多式、多式合号及无编号陈列式。正文只留原子符号和简单超参标量，每百词建议 `<2.2` 个，禁止 `>3.5` 个。

**全稿查重**　将主稿与三篇样文分别规范大小写、空白和标点，按连续 10 词、步长 1 词滑动比对，跨板块查重，不能只比同名节。`max_exemplar_overlap_words` 必须小于 10，任一命中即退回，定位双方段句并从独立证据重写后重跑全文。逐节追加以下人工复核。

| 必查项 | 执行方法 | 退回条件与修复 |
|---|---|---|
| 1. 句法骨架与措辞 | 将新稿和三篇原文分节统一大小写、空白、标点后逐句比对，检查连续相同片段、罕见搭配、逐句翻译和换词改写，覆盖标题与图注 | 有原句、翻译或仅替换词语的近似改写，按独立证据重组整段 |
| 2. 内容与论证 | 按段核对假设、例子、图形构图、推导和因果链是否独立产生，检查是否照搬单篇独有叙事顺序 | 仅能在样文找到的思想须回查原始出处并恰当引用，撤销冒充自有贡献的表述 |
| 3. 术语与符号 | 建立正文名称到本项目代码、数学定义或公认术语出处的对应关系，核对缩写、算法名、变量和图例 | 移除借来的独创命名与无出处符号。保留必要标准术语及准确归因，禁止为降低重合率篡改标准名 |
| 4. 数据与引用 | 逐数回查日志、配置、图表源数据并复算差值，逐引文回查原始文献及对应论断，独立核对他人报告值 | 拒绝移植样文数字、表格、引用组合或硬件声明。无证据则删除或收窄主张 |

每节四项均须给出通过依据，六节共 24 项。记录核对位置与修订结果，仅用段句号标注命中，不向私有对照件之外复制原句。修订后复核受影响的摘要、图表、交叉引用与结论。任何未消解的命中、缺少全文比对或盲测污染均不得宣告通过。低相似率本身不能证明原创。

## ⑥ Stage 5 同版核心四件套交付

核心四件套为英文主稿 `main.tex`、本机 `pdflatex` 实编的 `main.pdf`、六板块三篇原文并排对照件 [`exemplar_section_comparison.md`](../templates/exemplar-imitation-report-template.md) 和与主稿逐节逐段等义同步的完整中文 Markdown 翻译稿 `main_zh.md`。对照件与 `exemplars/exemplar_sections.json` 仅限本机私用，严禁上传或外发。投稿 `source.zip` 仅含英文源稿及编译依赖，自动排除任意层级的 `exemplar_section_comparison.md`、`exemplar_sections.json` 和 `main_zh.md`。中文稿可在投稿包外随交付目录单独提供。

按模板依次展开 Abstract、Introduction、Related Work、Method、Experiments、Conclusion。每节严格按 [E1] 原文 → [E2] 原文 → [E3] 原文 → [Ours] 本文初稿全文 → 逐段逐句仿写对应表排列。所有原文均完整保留，禁止用摘要、统计或外链替代。若确实缺少对应功能，DNA 如实记零，不能以空表通过，须按步骤②补齐合格来源。

按 [Stage 5](release-and-archive.md) 设置 `validator` 和 `VENUE`，在论文项目根目录执行。全文实引文献按独立工作去重核验 ≥ 30 篇，禁止移植样文引用串。逐段核对 `main_zh.md` 的标题与六板块、全部带编号的 `$$...$$` 公式、Markdown 表格、图注、算法步骤、引文、数字与表述强度。问句、占位符均为 0，结论末句保留同一具体局限。英文修订后同步复核译稿。

```bash
python3 "$validator" main.tex --scope paper --bib references.bib \
  --venue "$VENUE" --blueprint writing_blueprint.json \
  --comparison-report exemplar_section_comparison.md --exemplar-sections exemplars/exemplar_sections.json \
  --min-citations 30 --zh-translation main_zh.md --json
```

核齐 18 组样文统计、6 组初稿统计、篇幅与密度、实编页数、24 项原创复核、Gemini 六大硬门控与七维自审。回填实际输出、逐页验收与复验结果。两份私有材料仅在本机同版归档，禁止进入盲评目录、共享项目或外部评审请求。
