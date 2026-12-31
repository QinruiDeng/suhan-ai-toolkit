# 独立顶会痛点审稿人委员会协议（v1.7）

终审必须当面回答 **“调研出的 3–4 个核心痛点是否足以支撑发一篇目标顶会或顶刊论文？适合什么档次？为什么？”** 先给结论，再指出决定结论的证据、最强反例和下一步。放行只说明选题值得进入实验，不能承诺录用。

## 1. 两阶段独立盲审

**阶段一，四人分别审。** [双路红队](redteam_audit_protocol.md)完成取证后，由总指挥冻结同一版本的材料。只给候选痛点、目标会刊与评测条件、论文正式版本和定位、分区检索记录、源码核验记录、本地原始日志与硬件预算。隐去方案提出者、偏好、旧分数、红队推荐及其他审稿意见，保留核验论文必需的出处。取证者不兼任终审人。四位审稿人独立并行、只读、各用全新上下文，不互看初评。

| 机读角色 | 专职审稿人 | 逐条必须回答的问题 |
| --- | --- | --- |
| `R1_2026_freshness` | 2026 真实性与存活审查官 | 哪两篇正式论文在哪个条件下证明失败？最强新结果还剩什么没解决？ |
| `R2_top_venue_significance` | 顶会分量与故事天花板审查官 | 谁受影响，损失多大？排除工程错误后，能提出什么共性科学问题，够投哪一档？ |
| `R3_novelty_anti_scoop` | 新颖性边界与防撞车审查官 | 最接近的正式工作与预印本做到了哪一步？固定基础模型、数据和预算后，还剩哪项新机制？ |
| `R4_feasibility_falsifiability` | 可证伪性与算力落地审查官 | 哪段开源代码能用？哪项等成本对照可以推翻假设？单卡能否跑完，何时停？ |

每人按“判断 → 论文原文或日志位置 → 最强反例 → 未解风险”逐项交卷。`specialists` 恰收四份，角色各一次。每份写 `summary_plain`（至少 10 字）、`key_findings`（至少一条）和 `blocking_concerns`（无阻碍时填空数组）。

**阶段二，领域主席（AC）仲裁。** 收齐四份后才揭示分歧。主席独立回查有争议的原文、版本、代码和日志，逐条裁去留，再审保留项能否构成一篇论文。分歧写清采信哪条证据及原因，证据不足就退回补查，不以多数票或平均分消除否决。主席负责第五维、最终五维定分、六项红线、总评和两份同版报告，不加入四人数组。更改主张或补证后用新版本重新盲审，保留原裁决。

## 2. 3–4 个 2026 核心痛点的五条硬准入标准

0. **数量与主线聚焦（3–4 个核心痛点硬门槛）。** 最终保留的核心痛点（`KEEP_CORE`）默认必须控制在 **3–4 个**（`--min-core-painpoints 3 --max-core-painpoints 4`），恰好对应一篇顶会论文引言中 3–4 个层层递进的问题支柱。少于 3 个说明调研深度或问题拆解不足，门控路由为“需补强”并要求继续深挖 2026 论文补齐；超过 4 个说明痛点过于零碎，容易导致论文故事散架，须合并同类项或将次要痛点降级至 3–4 个。
1. **正式论文正文确有实证。** 每条默认 ≥ 2 篇不同的、经官方核验的 2026 正式顶会/顶刊论文。逐篇核对官方录用名录、论文集或出版商页面，记录题名、正式年份、会刊及档次、官方链接、正文表号或局限与失败分析段落、任务条件、指标和数据。按工作去重，同一稿不同版本只算一次。仅摘要、二手转述、非目标层级和本地复现均不能凑数。有本地日志时逐样本交叉核对，区分协议限制与真实错误。
   - 极小众细分方向须显式开启 `niche_subfield_exemption.enabled`，在 `justification` 中用至少 10 字写明检索范围、命中情况和稀缺依据，并在 `applicable_painpoint_ids` 中逐条点名适用该豁免的痛点编号（严禁一条举证让其他痛点搭便车）。经主席复核后，仅被点名的核心痛点可放宽至 ≥ 1 篇 2026 正式 + ≥ 1 篇 2025 正式（且两篇均须为顶会/顶刊档次，不含 `Other` 或 Workshop/在审稿），后者放入 `supporting_prior_formal_papers`。未举证或未被点名不放宽，其他年份不能顶替。**0 篇 2026 正式论文或未达适用篇数一律触发 `VETO_NO_2026_FORMAL_SUPPORT` 一票否决**，不得跨痛点平摊。
2. **2026 存活反证查新。** 主动找能推翻选题的结果。记录截止日、检索源、检索词、最接近的 2026 正式工作及最新预印本。对齐任务、数据划分、观测、预算和指标，逐项说明已解范围、剩余失败与证据。只在不同条件下有效就收窄主张，重查证据。完全解决或同一贡献已被抢先就淘汰。查不到原文或仅未搜到对手，不能断言仍然存在。
3. **能用论文级通俗语言写进顶会 Introduction（引言）。** 既不堆砌晦涩黑话，也不写轻佻口水话，而是采用 CVPR/ICLR/NeurIPS 优秀论文引言那样“外行听得懂、内行找不出毛病”的学术通俗叙述：每条痛点须在 `paper_style_explanation`（≥30 字）中连贯交代“具体出错画面 → 2026 现有方法做到了哪一步、为何仍受限 → 造成的可测损失”，并附中英立意锚点句及最小推翻实验，排除代码错误、评测定义和纯换基础模型。3–4 条核心痛点须在 `paper_intro_motivation_zh`（≥40 字）中串成一段连贯可读的论文引言通俗动机段，讲明各自是成因、症状还是后果。
4. **2026 预印本硬隔离。** 作者自述、在审稿、未获官方证实的上传版本仅进撞车预警区。不得进入两组正式论文数组、正式篇数或正式开源入选表。它们可以推翻新颖性，不能补足正面证据。转为正式发表后须核对正式版本的实际表格再计数。

### 逐条形成可复核裁决

在 `painpoint_verdicts` 中逐条保留编号、题名、8–35 字人话摘要和出错画面对应的证据。`supporting_2026_formal_papers` 只收当年合格论文，按 `paper_id` 回查论文库，用 `evidence_location` 定位数据。零证据的淘汰项如实留空数组，不能借此放行。`anti_solved_summary` 与 `rationale_plain` 各至少 10 字，`intro_hook_en` 至少 15 字符，人读版同步给中文句。单项分量 `significance_rating` 按 1–10 分评，不能替代整篇评分。

- `KEEP_CORE` 要求四条全过，`still_alive_in_2026` 与 `publishable_in_top_venue` 均为真，且能服务同一主张。
- `DOWNGRADE_OR_MERGE` 用于证据待补、分量不足以独立成题或与其他项重复，写明并入哪一条、还缺什么。不得算成额外核心贡献。
- `DROP` 用于无当年正式支撑、已解、被抢先或实为工程错误等情况。记录反证与剔除理由。无合格核心项不得放行。

## 3. 五维百分制量表

每维 1–10 分。1–6 分表示存在足以影响判断的缺口，7 分须满足下表底线，8–10 分须说明进一步排除了哪些替代解释。每次扣分都要指出材料位置和应补的验证。

| 维度 | 权重 | 7 分至少要看到什么 |
| --- | ---: | --- |
| `freshness_2026_evidence` | 0.25 | 正式正文逐条达标，最新反例比对后仍有可定位的失败 |
| `top_venue_significance_story` | 0.30 | 量化重要后果，能把核心问题写成一条可检验的引言主张 |
| `novelty_anti_scoop_boundary` | 0.20 | 与最近工作逐项比较，固定基础模型后仍有可辨别的新贡献 |
| `falsifiability_oss_feasibility` | 0.15 | 源码可查，给出能负担的对照、推翻条件和单卡预算 |
| `narrative_evidence_completeness` | 0.10 | 每个论断能回到原文或日志，主张、反例与实验一一对应 |

按表序取 `dimension_scores` 中的分数，`aggregate_score = round(10 * sum(w * s), 2)`。只在最后四舍五入到两位小数，逐维以原分判线。含义是先算加权平均，再换成百分制。

## 4. 六项一票否决硬红线

先判红线再看分数。`hard_vetoes_triggered` 逐种记录，不重复。主席须把触发项对应到具体痛点或整篇主张，说明证据和解除条件。被否决的主张不得靠其他高分项抵消，剔除或改写后须重新审查剩余主线。

| 唯一否决码 | 触发事实及人话解释 |
| --- | --- |
| `VETO_NO_2026_FORMAL_SUPPORT` | 核心痛点缺少合格的 2026 正式论文支撑。零篇直接否决，未达适用篇数也不得保留为核心 |
| `VETO_SOLVED_OR_SCOOPED_IN_2026` | 同等条件下已有解法，或关键贡献已被 2026 工作抢先 |
| `VETO_INSUFFICIENT_TOP_VENUE_SIGNIFICANCE` | 只有局部工程瑕疵或无关紧要的指标波动，撑不起目标论文 |
| `VETO_DISCONNECTED_PAINPOINTS` | 痛点各说各话，没有共同问题、机制或可检验的主线 |
| `VETO_DERIVATIVE_OR_BACKBONE_SWAP` | 只换基础模型、拼接现成模块，同一基础模型下没有独立贡献 |
| `VETO_NO_FEASIBLE_OSS_OR_COMPUTE` | 缺少可用开源底座，或最低成本的关键验证也超出设备预算 |

## 5. 三档裁决与放行

主席在 `top_venue_sufficiency` 中同时填写判断、推荐档次、直白结论、故事线建议和至少一项下一步动作。`plain_language_verdict` 与 `storyline_advice` 各至少 15 字。会刊目标与实际推荐分开写，顶刊目标使用 `Top_Journal`，推荐档次只用下表已有标识。

| 裁决 | 必须满足的条件 | 后续处理 |
| --- | --- | --- |
| `READY_FOR_TOP_VENUE` | 保留核心痛点数达 **3–4 个**（`3 <= len(KEEP_CORE) <= 4`）且构成统一主线，**0 项否决 + 总分 ≥ 80 + 五个单维均 ≥ 7.0 + `sufficient_for_top_venue == true`**。CCF-A 推荐 ≥ 85，启用 `--strict-ccf-a` 时 ≥ 85 为硬门槛 | 根据证据推荐 `CCF_A_TOP_VENUE` 或 `CCF_B_OR_DOMAIN_TOP`，门控核验通过后进入实验 |
| `NEEDS_REFRAMING_OR_EVIDENCE` | 尚有可检验的剩余问题，但证据、分数、故事线或可行性仍需补强，充分性为假 | 暂不放行，写清补哪篇、合并哪条、什么结果可复审 |
| `INSUFFICIENT_FOR_TOP_VENUE` | 触发任意一项硬红线（含核心痛点未达适用 2026 正式论文篇数）、重算总分 `< 65.0`、核心立意被推翻、无合格核心痛点，或主席已明确裁定不足以发顶会（确定性门控不会将已声明的 `INSUFFICIENT_FOR_TOP_VENUE` 降格为需补强），充分性为假 | 暂不放行，指出应放弃的假设和可重查的切口 |

后两档当前均为 `NOT_READY_FOR_TOP_VENUE`。红线未解除一律不得放行。门控确定性路由口径：触发任意硬红线、重算总分 `< 65.0` 或主席声明 `INSUFFICIENT_FOR_TOP_VENUE` 时一律路由为 `INSUFFICIENT_FOR_TOP_VENUE`；无硬红线且总分 `>= 65.0` 但未达放行线（总分 `< 80` / `--strict-ccf-a` `< 85`、存在单维 `< 7.0`、或对齐/非放行标记未满足）时路由为 `NEEDS_REFRAMING_OR_EVIDENCE`。任何布尔值、分数、档次和正文结论冲突，先回查证据并纠正裁决，禁止只改文字凑通过。

## 6. 跨模型只读派审与标准核验命令

总指挥可用不同于调研者的模型，在隔离的只读材料目录执行下列命令。每个角色单独调用一次，替换尖括号内容。主席只在四份独立意见收齐后综合。

```bash
bash ~/.local/bin/ask-sol --review --effort high --ephemeral \
  --caller suhan-paper-research --json "<盲审材料目录>" \
  "你是<本轮专职角色>。只读核对<候选清单>与<证据索引>，不得改文件。逐条给出判断、原文定位、最强反例、阻碍和去留理由。独立回答够不够发目标顶会、适合什么档次。"
```

主席按 [机读契约](../templates/painpoint-review-verdict.schema.json)生成 `painpoint_review_verdict_v1.xxxx.json`，按 [通俗报告模板](../templates/painpoint-review-report-template.md)生成 `painpoint_review_report_v1.xxxx.md`，同步到[调研报告与决策手册](output_template.md)首页和终审专节。版本、审查时间、课题、目标会刊与论文库对应同一次冻结。

在技能目录执行，填入同版文件路径。第一条验裁决，冲刺 CCF-A 时追加 `--strict-ccf-a`。第二条对主报告和独立手册分别执行，第三条检查独立审稿报告。保留实际退出码和失败原因，未经核验不得宣称通过。结构合法不能代替官方来源核对、有效篇数复核和主席的科学判断。

```bash
python3 scripts/research_gate.py evaluate-review \
  --verdict "<painpoint_review_verdict_v1.xxxx.json>" \
  --papers-json "<papers_v1.xxxx.json>" \
  --anchor-year 2026 --min-2026-formal 2 \
  --min-core-painpoints 3 --max-core-painpoints 4 --json

python3 scripts/research_gate.py check-report \
  --report "<survey_report_or_brief_v1.xxxx.md>" \
  --verdict "<painpoint_review_verdict_v1.xxxx.json>" \
  --papers-json "<papers_v1.xxxx.json>" \
  --anchor-year 2026 --json

python3 scripts/research_gate.py check-report --report-type review \
  --report "<painpoint_review_report_v1.xxxx.md>" \
  --verdict "<painpoint_review_verdict_v1.xxxx.json>" \
  --papers-json "<papers_v1.xxxx.json>" \
  --anchor-year 2026 --json
```

## 7. 内部字段 → 面向用户人话翻译对照表

正文只写右栏意思，结合具体任务、证据和后果落笔。四位角色按第 1 节职责说清“谁查了什么”，六项红线按第 4 节右栏逐项解释。

| 内部字段或值 | 研究者看到的说法 |
| --- | --- |
| `READY_FOR_TOP_VENUE` | 足以支撑发顶会，建议进入实验阶段 |
| `NEEDS_REFRAMING_OR_EVIDENCE` | 方向有潜力，但需要补证据或重写主线再定题 |
| `INSUFFICIENT_FOR_TOP_VENUE` | 当前痛点不足以支撑发顶会，建议重新找问题或换切口 |
| `CCF_A_TOP_VENUE` / `CCF_B_OR_DOMAIN_TOP` / `NOT_READY_FOR_TOP_VENUE` | 够冲中国计算机学会推荐的 A 类会议或顶刊 / 更适合 B 类或领域顶会 / 暂未达到顶会门槛 |
| `KEEP_CORE` / `DOWNGRADE_OR_MERGE` / `DROP` | 保留为主问题 / 作为次要问题或合并 / 淘汰并说明原因 |
| `painpoint_verdicts` / `one_sentence_plain_summary` / `paper_style_explanation` | 逐条用论文引言般通俗易懂的语言说清哪里会出错、2026 方法为何仍失效、为什么留或删 |
| `paper_intro_motivation_zh` | 把 3–4 个核心痛点连贯串成一段可直接改写进顶会引言的通俗中文动机段 |
| `supporting_2026_formal_papers` / `supporting_prior_formal_papers` | 2026 年正式论文证明了什么，往年证据另列 |
| `still_alive_in_2026` / `anti_solved_summary` | 最新工作已经解决哪部分，什么情况下还会失败 |
| `publishable_in_top_venue` / `significance_rating` | 单看这条够不够重要，分量打几分 |
| `intro_hook_en` / `intro_hook_zh` | 能写进论文开头的一句话，附中英两版 |
| `dimension_scores` / `aggregate_score` | 五方面各打几分，合起来多少分，哪里拖了后腿 |
| `hard_vetoes_triggered` / `blocking_concerns` | 哪些问题会直接挡住立项，哪些疑问还需要核查 |
| `sufficient_for_top_venue` / `recommended_tier` | 整体够不够发顶会，适合投哪一档 |
| `storyline_advice` / `next_actions` | 怎么把问题串成一篇论文，接下来先验证什么 |
