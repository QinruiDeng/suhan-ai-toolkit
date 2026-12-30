# Title、Abstract 与 Conclusion · v3.4

**全文 0 问句**　正文、题名、各级标题（含 `\subsection`、`\paragraph`、`\textbf{...}`）、图表题注、表头和单元格禁用 `?` 与 `？`。内部引导、Research Question 和消融设问全部改为客观陈述句或名词短语，禁止只删问号。`question_mark_count` 必须为 0。

**轻行内公式**　正文以自然学术英语为主，行内只留原子符号、简单超参标量，每百词建议 `<2.2` 个，禁止 `>3.5` 个。完整赋值、复合式及超过 35 字符的式子改用文字或按[一式一行一序号](method-visual-math.md)独立陈列。摘要与结论分别按[交付流程](../release-and-archive.md)在本机 `exemplar_section_comparison.md` 中逐段逐句对照 [E1]、[E2]、[E3] 的句法、节奏与衔接，实质内容全部来自本项目证据，10-gram 命中须为 0。

在方法、证据与引文定稿后写首尾。对照 `writing_blueprint.json` 与目标会议当届规定，再读 `exemplar_dna.json` 对应的三篇小模板。为每篇记录题名中心词、摘要字数及每句功能、首次出现方法名的位置、结果口径、结论篇幅和局限写法。目标会规优先，仅在证据完备度相当的成稿中参考篇幅中位数。模板没有具体末句局限时，仍执行本手册的硬要求。

## 共用一条压缩链

**问题 → 洞察 → 核心机制 → 关键证据**。回看引言用陈述句给出的研究问题（Research Question）与 2–3 条有依据的具名结构瓶颈。摘要只选最关键的瓶颈，说明为何改变原路径、由此解除什么依赖。将每句映射到正文段、公式、表行或定理，不为凑数补造瓶颈。

明确写出已由源码和架构核实的结构性优势。例如，若更新仅依赖当前状态且全程无需回读历史，可写“更新无需保存完整轨迹”。实际峰值内存和精度仍须实测。数据文件精确行数、哨兵值、精度转换和辅助采样器内部实现一律放入简短的 Implementation Details 或 Appendix，严禁进入 Abstract、Introduction 和 Method 主叙事。成稿移除内部定位记录。

| 位置 | 压缩动作 | 扣回证据 |
|---|---|---|
| Title | 以任务和最有辨识度的机制为中心，可保留决定适用范围的约束。已确定独立方法名时默认置首，采用 `MethodName: Concise Technical Subtitle`（全题 10–16 词）。未定名时直接写任务与机制 | 读题名能预测研究对象。删去无法证实的首创、普适、最优和缩写堆叠 |
| Abstract 起句 | 简述条件、失效和洞察 | 不把局部观察说成领域共识 |
| Abstract 中段 | 写清输入、核心操作和预期作用，必要时给方法名及缩写 | 机制必须出现在实际方法中。避免用组件列表替代解释 |
| Abstract 收束 | 给同协议下最有辨识力的比较，包含评测对象、基线、指标方向和必要代价 | 逐字核对表格与单位。无可核数值则删除量化结论。仅有协议时，草稿只说明拟检验的问题与对照，不声称效果。理论稿用假设与已证结论 |

## 摘要五条硬红线

1. 英文摘要按 180–250 词写，硬上限 260 词（`<= 260`），会刊限额更严时取更严者。按会规复核引用与匿名要求。
2. 实证稿只展示 2–3 组最有辨识度的顶层核心指标及相对同协议最强 SOTA 的提升幅度，禁用密集数字和次要消融流水账。逐组核对指标方向与分母，比例之差用百分点，分母为零不报相对增幅。未胜出如实报告，不足时回查证据，禁止凑数。
3. 禁用 `\textbf{...}` 等粗体块。
4. 禁用 `First, ... Second, ... Third,` 等机械清单腔，用问题、机制与证据的因果或逻辑关系衔接。
5. 复杂公式和代码标识符均为零，必要概念用自然语言表达。

若正文仅在单一预算下观察到改进，保留该预算边界。缺少支撑主结论的实证时，回到[实验盘点](experiments-viz-planner.md)，不得用“广泛实验表明”补位。

## Conclusion 的硬性顺序

1. 用任务和机制概括解决了哪部分问题，避免复述章节目录。
2. 总结核心已验证贡献及其影响。将每个结果反查至正文，交代收益成立的条件与代价。禁止新增正文未出现的数字、比较对象、因果解释或未经验证的外推。未来工作若必要，放在局限句之前。
3. **最后一个完整句子必须明确写出本研究真实、具体、可验证的 Limitation（局限性）。** 包含受限对象、触发条件或未覆盖范围、因此无法作出的判断。依据来自真实数据覆盖、假设、计算条件或已观测的失败。单列 Limitations 章节也不能替代这句话。其后不得再跟愿景、宣传、感谢或“未来将解决”。

## 末句范式与反例

以下是有条件的写法示范。只有右列材料确实成立时才可采用。未评估只能推出未知，实测失败才可写性能退化。

| 方向 | 不合格末句 | 合格的英文末句 | 核验位置 |
|---|---|---|---|
| 语言与检索 | Future work will cover more languages. | A limitation of this study is that all queries were in English, leaving cross-language retrieval untested. | 查询语言清单与评测划分 |
| 理论优化 | Our assumptions could be relaxed. | A limitation of our guarantee is that it requires convexity and therefore does not cover nonconvex objectives. | 定理假设与证明依赖 |
| 系统 | Our method has some overhead. | One limitation is that the index must fit in device memory, so our measurements do not establish latency under disk paging. | 索引加载实现、设备配置及计时协议 |
| 时间序列 | We expect the model to generalize well. | A limitation of our evaluation is that all test windows precede the policy change, leaving post-change forecast error unknown. | 切分日期与事件记录 |
| 感知 | Difficult cases remain. | A limitation of the method is its lower recall than the baseline on the heavily occluded subset. | 同协议遮挡分桶与基线结果 |

中文阅读稿同样以具体局限收束。例如“本研究的局限性在于所有查询均为英文，现有评测无法判断跨语言检索效果。”不得把未知改成失效，或把已观察到的退化弱化为尚待探索。

## 与结构门控对应

- **人工先验收**　定位 Conclusion 到下一个同级标题前的可见正文，排除注释、标签、浮动体和参考文献。读最后一个完整句子，核对局限对象、条件、后果和正文出处。仅有 “limitation” 一词、泛称仍有不足、单独的小节标题或倒数第二句写了局限，一律退回。
- **v3.4 自动门控要求**　按[交付流程](../release-and-archive.md)调用 `scripts/validate_paper_structure.py` 执行完整的 `--scope paper` 检查，据 `--json` 报告复核摘要字数、数值密度、粗体、清单腔及中英文结论末句。缺结论、缺明确末句局限或该检查未执行时，不得标记此项通过。章节模式只作起草自检。
- **核对实际覆盖**　先看本地 `--help` 和检查实现。只有标题检查的版本无法判定末句，须记录“自动末句门控未覆盖”并另附人工核对结果。不要猜测匹配词、报告字段或错误码。即使脚本通过，仍要回查科学真实性并检查编译后末句是否可见。
