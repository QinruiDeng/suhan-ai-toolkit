# 三篇同向标杆的学习与零抄袭仿写协议 · v3.1

目标是复用抽象句法关系、段落功能、信息密度和证据出现的时机。内容、项目术语与自有数据须 100% 独立取自本研究的可核验证据。只把结构带入写作阶段。原文仅在拆解和最终比对时打开，盲测目标在这两个阶段也不得打开。

## ① 读取事实表并锁定方向

1. 读取 `repo_fact_sheet.json`，核对 `schema_version` 为 `"3.0"` 或 `"3.1"`，用 `repo_root` 和 `project_name` 确认对象。核查 `vendored_dirs_detected`，旧表缺项时回查目录与调用入口，排除第三方子仓的示例、测试与结果噪声。读 `inferred_domain` 的 `primary_area`、`subtopics`、`keywords`、`confidence`、`evidence_files`，以实际文件核实推断。
2. 从 `architecture_graph` 的 `model_classes`、`pipeline_stages` 和 `losses_and_math_candidates[]` 提炼机制，从 `existing_experiments` 提取数据、指标、运行环境和对照。结合 `suhan-paper-research` 归纳“任务及输入输出、核心瓶颈、解决机制、评估条件”。推断不稳时回查入口和配置，事实相互矛盾时先报告冲突。不能只按相同模型名或领域标签选文。
3. 确认 `target_venue` 和稿型。允许用户直接指定三篇 PDF、arXiv 链接或 TeX 源码，也可混合提供。先取标识与出处，经过步骤②排除后再读正文。三篇全部指定用 `user_provided`，全部检索用 `auto_scouted`，指定一或两篇并补齐用 `hybrid`。区分文献来源与选取方式，`source_type` 分别记录 `pdf`、`arxiv` 或 `tex`。

**通过条件**　能说清要找的任务与至少一条机制或评估匹配依据，且已取得盲测排除标识或明确本次无盲测。

## ② 调用 scout，先排除再选三篇

**盲测硬门控**　先将已给出的目标标题、别名、DOI、arXiv 编号和 URL 归一化。标题做 Unicode NFKC、大小写折叠、空白和标点统一，DOI 去解析器前缀，arXiv 合并版本后缀及摘要页与 PDF 地址。用已知元数据把会议版、预印本、修订版和同一工作的镜像归到同一身份。将用于排除的标识去重写入 `excluded_blind_targets[]`，无盲测才允许 `[]`。不得为找别名去读盲测正文。

在 Skill 根目录先执行 `python3 scripts/exemplar_scout.py --help`。检索与混合模式须实际调用脚本。按帮助构造方向、候选来源和输出所需实参，盲测时必须传 `--exclude` 覆盖全部排除标识。下列 Bash 函数中，位置参数为已按脚本帮助组装的实参，环境变量 `BLIND` 取 `1` 或 `0`。该函数只检查调用前提，调用后仍需逐条复核结果。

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

## ③ 逐篇逆向拆解，生成 exemplar_dna.json

`scripts/exemplar_scout.py` 输出的 `exemplar_dna_skeleton.json` 为**工作底稿**：对缺失的 `year`、`url` 保留 `null`（绝不虚构默认年份或假链接），对本地 `.md`/`.txt` 用户输入如实标为 `markdown`/`text` 并在 `stderr` 告警。进入步骤④前，须经人工或检索补全 3 篇完整书目信息并产出严格通过 [JSON Schema](../templates/micro-exemplar-schema.json) 校验的正式 `exemplar_dna.json`。

按 [JSON Schema](../templates/micro-exemplar-schema.json) 填写版本、选择方式、排除集、会刊和三项 `exemplars`。每项写 `id`、`title`、`venue`、`year`、`url`、`source_type`、`why_direction_matched` 和 `section_dna`。优先用规范 DOI 或稳定论文编号作唯一标识。本地文件可用绝对 `file:///` URI，公开稿不得带入本地路径。仅书目身份字段保留必要原名。

**统一计数**　以正式正文为准，复原跨栏与跨页的连续段落，英文实词不计标题、页眉、脚注、公式、浮动体（含题注）、附录和参考文献。列表中每个完整论述项按一段。合并章节按主导功能逐段唯一归节。若确无相应功能，词数、段数和四项密度为零，三个列表为空。无法读取与确实缺节须分开，前者退回选文。

**篇幅记录**　新建 DNA 时 `schema_version` 默认写 `"3.1"`。每篇在 `exemplars[]` 对象内写 `total_word_count`（六节实词之和，非负整数）和 `main_body_pages`（按原版 PDF 核定的正文页数，非负数，可含小数）。保留正文截止页和末页占比依据，剔除另计部分。仅有 TeX 时用对应模板编译核页。上述两项与节内 `word_count` 在 Schema 中可选以兼容 v3.0，v3.1 出报告前须据原文补齐，缺测不得填零或留作“未提供”。

| `section_dna` 键 | 逐篇观察并抽象的关系 | 写作时用本项目证据重建 |
|---|---|---|
| `abstract` | 任务与缺口何时出现，何处从方法转向结果 | 独立拟标题，摘要压缩成问题、操作、同口径结果与边界 |
| `introduction` | 对照、证据、假设、设计与贡献间的转折 | 用调研事实推出设计需求，再落到真实架构 |
| `related_work` | 分组依据、对比粒度与引用落点 | 从原始调研重建路线及差异，逐条核对引用 |
| `method` | 总览、定义、局部操作、公式和图的先后 | 从实现或证明独立定义符号、生成图式并验证接口 |
| `experiments` | 提问、协议、比较、分析、失败案例的顺序 | 用实验盘点规划主表与补图，按可比条件解释结果 |
| `conclusion` | 回答问题、限定范围与收束的节奏 | 从已证实发现引向具体限制，末句保留该限制 |

对每一篇的每一节填写以下六项，共检查 18 组。

1. `paragraph_count` 记录实际段数。
2. `rhetorical_moves[]` 仅按顺序写 Schema 的功能标签，可重复。不得摘抄主题句。
3. `transition_patterns[]` 只保留两至四个“功能标签 + 字面量 `[SLOT]`”节点，以 ` -> ` 相连，按首次出现去重。例如 `GAP[SLOT] -> ACTION[SLOT] -> EVIDENCE[SLOT]` 表示先陈述缺口再给操作和支撑。禁止原文、翻译、同义改写、专名、数值以及在原句上挖空。所有节点均须命中 Schema 白名单。
4. `density_metrics` 以正文句数除以段数得 `sentences_per_paragraph`。分别将同处引用组数、独立陈列公式块数、正文图表指称次数乘十后除以正文句数，依次填入 `citation_groups_per_10_sentences`、`display_equations_per_10_sentences`、`figure_table_refs_per_10_sentences`。一处多篇引用算一组，公式块归其引入节，缩写与小数点不切句。保留两位小数，分母为零先复核切分。
5. `special_devices[]` 只选实际出现的手法标签，按首次出现去重，禁止存例句、故事或图表内容。
6. `word_count` 记录本节正文英文实词数（非负整数），逐节加总与该篇 `total_word_count` 对账。

**合成共识**　填 `synthesized_style_contract.section_consensus` 的同名六节。每一数值取三篇中位数，确实缺节的零值参与计算。功能和手法每篇至多一票，保留至少两票者。重复动作按第几次出现分别投票。按支持论文中的相对位置中位数排序，顺序冲突时依母模板。无共识的列表留空。将 `anti_plagiarism_guardrails` 的 `abstract_patterns_only`、`independent_terminology`、`independent_evidence`、`overlap_review_required` 全部设为 `true`，表示必须执行的约束。

**通过条件**　用 Draft 2020-12 校验器对 Schema 与实例分别校验。另核对三个 `id` 与论文身份均唯一、排除集无交集、18 组原始记录可回查、共识可重算。Schema 不能判定两种书目记录是否同一工作，也不能替代文本比对。

## ④ 融合母模板，生成 writing_blueprint.json

依据[整体母模板](../templates/master-macro-template.md)顺序创建蓝图。先按[会刊校准表](venue-profiles.md)核对年份、稿型、版式、页限与必需声明，在合规篇幅内执行以下优先级。

**科学真实性与硬件边界 > 母模板硬门控 > 三篇小模板共识 > 单篇小模板特色。**

1. 写入 `schema_version`、`master_template_version`（均支持 `"3.0"` 或 `"3.1"`，新版默认写 `"3.1"`）、`target_venue`、`repo_fact_sheet_path`、`exemplar_dna_path`、`research_evidence_path` 和 `sections`。核对路径可读，目标与 DNA 一致。
2. 在 `sections` 的六个同名板块内先做 `evidence_bindings[]` 与 `citation_keys[]`，再把强制动作排入 `rhetorical_plan[]`，据本研究需要写 `math_and_figure_slots[]`。结论另填 `closing_limitation_spec`。用段号交叉定位，审计说明放入已有计划或绑定项，不增设顶级键。
3. 用共识微调衔接方式、引图位置和平均句长节奏。单篇特色仅在有明确论证用途且符合更高优先级时采用。两篇都省略限制也必须保留结论末句。三篇都报告实机测试而本项目只有仿真时，仅写仿真边界。
4. 每一段都要能说明“要证明什么、用哪份证据、允许推出多强的结论”。逐节执行母模板门控，有冲突退回对应证据源，不能用样文填补。

**按证据体量弹性缩放段落数（Elastic Evidence-Proportional Scaling）**　保留 `exemplar_dna.json` 中的实际段数和共识中位数。仅证据完备度相当的成稿可参考该中位数。只调整蓝图中的段落安排，不回改样文统计。

- 先按[实验盘点](section-playbooks/experiments-viz-planner.md)核对主对照、消融与边界证据。精简实验必须按能独立回答的问题压缩段落，合并共享同一证据的分析。
- 仅有源码或协议、无可核实测时，建议将 Experiments 压缩为 5–8 个高密度段落，配协议表或对照设计表。每段至少回答一个实质实验问题，证据更少可再合并。即使三篇成稿中位数为 18 段，也严禁将实现细节拆成 2–3 句的碎片短段凑数。
- 弹性缩放须服从目标会刊全长篇幅底线。压缩实验后复算整稿预算，单栏 `<3,800` 词、双栏 `<3,600` 词告警。按母模板补足有依据的设计对比、推导、反例与证伪协议，禁止把整篇缩成短文或编造结果补篇幅。

## ⑤ 逐节仿写与零抄袭四项自检

关闭样文正文，只看蓝图、抽象共识和独立证据。先写方法与实验，再核对相关工作和引言，最后完成结论、标题与摘要。每节按步骤③表格右栏重建论证，先写事实句，再按功能节点组织从句、转折与证据落点。对照共识检查动作顺序与密度，按步骤④核对每段的独立问题和证据。不得将 `[SLOT]`、功能标签或内部路径写入成稿。

| 必查项 | 执行方法 | 退回条件与修复 |
|---|---|---|
| 1. 句法骨架与措辞 | 将新稿和三篇原文分节统一大小写、空白、标点后逐句比对，检查连续相同片段、罕见搭配、逐句翻译和换词改写，覆盖标题与图注 | 有可识别的原句或一一对应改写，关闭原文，按证据重组整段 |
| 2. 内容与论证 | 按段核对假设、例子、图形构图、推导和因果链是否独立产生，检查是否照搬单篇独有叙事顺序 | 仅能在样文找到的思想须回查原始出处并恰当引用，撤销冒充自有贡献的表述 |
| 3. 术语与符号 | 建立正文名称到本项目代码、数学定义或公认术语出处的对应关系，核对缩写、算法名、变量和图例 | 移除借来的独创命名与无出处符号。保留必要标准术语及准确归因，禁止为降低重合率篡改标准名 |
| 4. 数据与引用 | 逐数回查日志、配置、图表源数据并复算差值，逐引文回查原始文献及对应论断，独立核对他人报告值 | 拒绝移植样文数字、表格、引用组合或硬件声明。无证据则删除或收窄主张 |

每节四项均须给出通过依据，六节共 24 项。记录核对位置与修订结果，不保存命中原句。修订后复核受影响的摘要、图表、交叉引用与结论。任何未消解的命中、缺少全文比对或盲测污染均不得宣告通过。低相似率本身不能证明原创。

## ⑥ 产出可追溯仿写对应报告 `exemplar_imitation_report.md`

按[三篇小模板仿写与篇幅对照报告](../templates/exemplar-imitation-report-template.md)独立交付。将 [E1/E2/E3] 绑定到三个唯一 `id`，列出 18 组统计。按蓝图段号串联母模板 Move、样文段落位置与取舍、抽象骨架、初稿段落及本项目证据。合节、拆段或新增动作均写明理由，逐段核对无遗漏。

补齐词数、四项密度与实编正文页数对照、24 项原创复核和七维自审。按 [Stage 5](release-and-archive.md) 执行 `validate_paper_structure.py`，传入 `--imitation-report exemplar_imitation_report.md` 核验报告，回填实际输出与逐页验收结论。结构检查不能替代原文比对。
