# Paper Research Skill 开源与公开源码项目对标

## 1. 核心结论与共性规律

1. **先检索和建档，再让模型综合。** STORM 保存原始检索结果、查询对话与引用映射，AutoSurvey 用语料库支撑大纲和分节检索。对论文调研而言，最小中间产物是可追溯的候选库、唯一论文记录和主张证据表。有了这些记录，补查一条路线或纠正一条引文时，可以定位受影响的结论。 [STORM 实现](https://github.com/stanford-oval/storm/blob/main/knowledge_storm/storm_wiki/engine.py) · [AutoSurvey 论文](https://arxiv.org/abs/2406.10252)
2. **论文身份、引文归属和主张证据要分别核验。** K-Dense 脚本查 DOI 注册并取回 Crossref 元数据，AutoSurvey 另用模型评估引文与论述的关系。落地时，五项元数据负责锁定引用版本，方法段、公式和实验表负责约束主张。链接可达、引文可编号、元数据一致，分别只通过了各自的检查。 [K-Dense 核验脚本](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/literature-review/scripts/verify_citations.py) · [AutoSurvey 引文评估实现](https://github.com/AutoSurveys/AutoSurvey/blob/main/src/agents/judge.py)
3. **用多视角问题打开检索空间，用同一技术主轴组织已核验论文。** STORM 从多个立场追问，Open Deep Research 用子问题组织进一步检索，K-Dense 的综述工作流从研究中提炼主题。论文调研可据此先扩检，再按共同科学问题和机制拆成两级目录，允许少量交叉标签，也保留原文访问不足的候选。 [STORM 论文](https://aclanthology.org/2024.naacl-long.347/) · [LangChain 技术说明](https://www.langchain.com/blog/open-deep-research) · [K-Dense 综述流程](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/literature-review/references/core_workflow.md)
4. **把研究空白写成带反证和实验判据的判断。** AI Scientist 的相似工作搜索适合找反例，WenyuChiou 的文献矩阵适合记录可比性、冲突和缺项。报告应说明最近工作已经解决到哪一步、剩余问题在哪种条件下出现，以及哪项实验结果会推翻这条判断。 [AI Scientist 新颖性流程](https://github.com/SakanaAI/AI-Scientist/blob/main/ai_scientist/generate_ideas.py) · [文献矩阵 Skill](https://github.com/WenyuChiou/research-hub/blob/master/skills/literature-triage-matrix/SKILL.md) · [Gap 数据结构示例](https://github.com/WenyuChiou/ai-research-skills/blob/main/docs/example-literature-review-deliverable.gaps.yml)

核验于 2026-12-11。样本依据任务贴合度、公开实现可审阅性和代表性选取，覆盖学术综述、通用深研、自动科研与 Skill 编排。以仓库入口、源文件及配套论文或官方文档交叉核对，功能结论来自静态审阅，运行表现与跨项目准确率没有实测数据。许可证以具体样本为准。

## 2. 市面代表性 Paper Research Skill / 框架横向对比

| 名称与定位 | URL | 数据源 / 检索方式 | 分类与组织逻辑 | 防幻觉核验手段 | 输出形态及取舍 | 最值得借鉴的 1 点 |
| --- | --- | --- | --- | --- | --- | --- |
| K-Dense Scientific Agent Skills · 学术综述与文献查找 | [仓库](https://github.com/K-Dense-AI/scientific-agent-skills) | `literature-review` 按领域选库，`paper-lookup` 提供 arXiv、OpenAlex、Semantic Scholar、Crossref、PubMed 等接口路径 | 范围与纳排标准 → 筛选 → 数据提取 → 按研究问题或主题综合 | DOI 注册查询、Crossref 回填、未解决项报表，主张支持交给原文复核 | Markdown、可选 PDF 与核验报表。可审计，系统综述的筛查和 PDF 导出有额外成本 | 明确脚本的核验边界，并输出异常记录 |
| WenyuChiou AI Research Skills · Claude Code / Codex 社区研究 Skill 套件 | [仓库](https://github.com/WenyuChiou/ai-research-skills) | 从宿主可用检索、用户提供论文或 Zotero 等实际接入源取材 | 动态增量维护跨论文矩阵，按方法、数据、主张、局限和相关度对照，再接研究设计 | BibTeX 仅从已核对 Zotero、DOI/Crossref、PMID 或 arXiv 记录导出，缺字段标记，按稳定 ID 续查 | Markdown 矩阵、BibTeX，示例另有 Gap YAML。便于交接和增量更新，检索覆盖取决于宿主 | 文献矩阵直连带证据的 Gap 记录 |
| Anthropic Doc Co-Authoring · Claude 官方文档协作 Skill | [仓库目录](https://github.com/anthropics/skills/tree/main/skills/doc-coauthoring) | 用户上下文、现有文档及可用连接器 | 收集上下文 → 逐节定结构和修订 → 用无上下文读者试读 | 检查缺项、歧义和默认知识，关注读者能否仅凭成稿回答问题。学术检索和书目校验无内建实现 | 面向受众的分节文档。擅长发现论述和交接断点，论文书目需要专门流程 | 让盲读者从结论反查证据 |
| Sakana The AI Scientist v1 · 假设到实验论文 | [仓库](https://github.com/SakanaAI/AI-Scientist) | 默认 Semantic Scholar，检索函数另有 OpenAlex 分支 | 围绕模板提出想法、检查近邻、实现实验、撰写和自动评审 | 多轮相似文献查询。默认引文路径按返回候选索引取 BibTeX。模型作新颖性判断 | 论文草稿、LaTeX/PDF 和实验产物。便于串联假设与实证，综述覆盖和自动评审仍需人工判断 | 给每条 Gap 增加专门寻找最相似反例的一轮检索 |
| AutoSurvey · 自动生成学术综述 | [仓库](https://github.com/AutoSurveys/AutoSurvey) | 本地 arXiv 计算机科学摘要库，向量检索 | 主题级召回生成分节和子节，按子节描述再次检索，最后润色和合并 | 把生成的引文标题映射回库内记录。另用模型基于摘要评估引文精确率与召回率 | Markdown 与带引用映射的 JSON。适合长综述和评估，主入口的末尾书目以标题为主 | 大纲和子节分别检索，覆盖全景与细节 |
| Stanford STORM · 多视角知识策展 | [仓库](https://github.com/stanford-oval/storm) | 可更换的搜索模块，模拟不同视角的访谈与追问 | 写前汇集证据并修订大纲，按分节重新取证后写作 | 来源片段与 URL 入库，文内编号回指来源映射 | 带引文的百科式文章，大纲、查询日志和检索结果独立保存。可追查遗漏，学术元数据和实验可比性需另补 | 保留写前证据和文后引文之间的映射 |
| LangChain Open Deep Research · 可配置通用深研 | [仓库](https://github.com/langchain-ai/open_deep_research) | 可配置搜索工具和 MCP，按研究任务继续追查 | 研究简报 → 主管分派子问题 → 研究员取证、压缩笔记 → 汇总 | 压缩提示要求保留事实和引文，报告提示要求一 URL 一编号。逐句证据与书目身份校验未见硬门槛 | Markdown 报告和 Sources。主题和篇幅灵活，压缩时需额外保存证据定位 | 以简报约束范围，用检索轮数和并发预算控制追查 |
| GPT Researcher · Web / 本地资料通用深研 | [仓库](https://github.com/assafelovic/gpt-researcher) | Web、本地文档和可选 MCP，源码含 arXiv 和 Semantic Scholar 检索器 | 规划器拆问题，执行器并行取材，汇总器整合。Deep Research 模式支持递归探索 | 对检索资料做摘要和来源跟踪。Semantic Scholar 检索器当前仅保留开放且有 PDF 信息的结果 | 带引用报告，可导出 PDF/Word。阅读和分享方便，检索器的开放获取过滤可能漏掉相关论文 | 把检索器及其过滤条件纳入覆盖审计 |

### 逐项简评与核对依据

1. **K-Dense** 的旧仓库名 `claude-scientific-skills` 已重定向到 `scientific-agent-skills`。综述入口支持叙述、范围和系统综述。系统综述的 PRISMA 流程依赖实测筛选计数。核验脚本输出 DOI 注册与 Crossref 元数据状态，正文的科学判断仍要读原文。仓库为 MIT。 [仓库更名核对](https://api.github.com/repos/K-Dense-AI/claude-scientific-skills) · [论文](https://arxiv.org/abs/2609.00065) · [综述工作流与输出](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/literature-review/references/core_workflow.md) · [文献查找 Skill](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/paper-lookup/SKILL.md) · [核验脚本](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/literature-review/scripts/verify_citations.py)
2. **WenyuChiou** 的目录指向 MIT 的 `research-hub` 实现。文献矩阵提供列规范、增量规则与 BibTeX 导出约束。仓库演示报告中的论文、作者和 ID 明示为虚构占位，只用于检查产物结构。Codex 兼容性依据仓库说明和官方 Skill 格式文档。OpenAI 官方精选目录另有基于 Notion 的 `notion-research-documentation`，可作为官方的来源 ID、报告模板和矛盾标注示例。 [兼容说明](https://github.com/WenyuChiou/ai-research-skills#7-compatibility) · [实现与许可证](https://github.com/WenyuChiou/research-hub) · [矩阵 Skill](https://github.com/WenyuChiou/research-hub/blob/master/skills/literature-triage-matrix/SKILL.md) · [模拟交付物](https://github.com/WenyuChiou/ai-research-skills/blob/main/docs/example-literature-review-deliverable.md) · [OpenAI Skill 官方文档](https://learn.chatgpt.com/docs/build-skills) · [OpenAI 官方 Notion Skill](https://github.com/openai/skills/tree/main/skills/.curated/notion-research-documentation)
3. **Anthropic** 的三阶段写作流程适合检查报告是否自足。可把 Reader Testing 改成让读者根据报告找到某项结果的论文版本、实验表及适用条件。总仓库 README 说明许多示例采用 Apache 2.0。该样本目录只列出 `SKILL.md`，单项许可信息不足。 [Skill 源文件](https://github.com/anthropics/skills/blob/main/skills/doc-coauthoring/SKILL.md) · [Claude Code 官方文档](https://code.claude.com/docs/en/skills) · [仓库许可说明](https://github.com/anthropics/skills#about-this-repository) · [样本目录文件清单](https://api.github.com/repos/anthropics/skills/contents/skills/doc-coauthoring)
4. **AI Scientist v1** 的默认引文路径约束模型从返回的候选中选择，再取服务端提供的 BibTeX。检索函数的 OpenAlex 分支返回字段不同，因此该引文行为以默认 Semantic Scholar 路径为准。新颖性的布尔值来自有限轮检索与模型判断。仓库公开，当前许可证含用途限制。 [论文](https://arxiv.org/abs/2408.06292) · [项目说明](https://sakana.ai/ai-scientist/) · [检索与新颖性代码](https://github.com/SakanaAI/AI-Scientist/blob/main/ai_scientist/generate_ideas.py) · [引文与写作代码](https://github.com/SakanaAI/AI-Scientist/blob/main/ai_scientist/perform_writeup.py) · [许可证](https://github.com/SakanaAI/AI-Scientist/blob/main/LICENSE)
5. **AutoSurvey** 可在 NeurIPS 2024 论文集与 GitHub 双向定位。README 给出的下载库是 CS arXiv 摘要。实现用向量库为引文标题做近邻映射，因此要留意“生成标题有误却被配给相似真实论文”的情况。评估器的模型打分可作抽查线索。GitHub 的许可查询未提供许可证记录，代码再分发授权信息不足。 [NeurIPS 论文集](https://papers.nips.cc/paper_files/paper/2024/hash/d07a9fc7da2e2ec0574c38d5f504d105-Abstract-Conference.html) · [数据库实现](https://github.com/AutoSurveys/AutoSurvey/blob/main/src/database.py) · [写作与引文实现](https://github.com/AutoSurveys/AutoSurvey/blob/main/src/agents/writer.py) · [导出入口](https://github.com/AutoSurveys/AutoSurvey/blob/main/main.py) · [GitHub 仓库元数据](https://api.github.com/repos/AutoSurveys/AutoSurvey)
6. **STORM** 的 NAACL 论文研究的是 Wikipedia 式长文。仓库的 STORM 实现把 `conversation_log.json`、`raw_search_results.json`、大纲与 `url_to_info.json` 分阶段保存。它提供一套适合移植的取证记录，尤其适合回看某条路线最初由什么问题发现。仓库为 MIT。 [正式论文](https://aclanthology.org/2024.naacl-long.347/) · [仓库与许可证](https://github.com/stanford-oval/storm) · [产物与阶段代码](https://github.com/stanford-oval/storm/blob/main/knowledge_storm/storm_wiki/engine.py)
7. **Open Deep Research** 的主实现是主管与研究员组成的 LangGraph 流程。README 还列有旧版结构化工作流。主实现先形成研究简报，子研究结束后压缩发现，最终按提示输出 Markdown 和来源列表。压缩前保留原文定位，可以在终稿审计时辨别遗漏。仓库为 MIT。 [LangChain 技术说明](https://www.langchain.com/blog/open-deep-research) · [主图代码](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/deep_researcher.py) · [压缩与引文提示](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/prompts.py) · [检索预算配置](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/configuration.py)
8. **GPT Researcher** 的官方文档和仓库均提供通用研究报告工作流。学术检索器源码表明，Semantic Scholar 返回的 `body` 是摘要，`href` 是开放 PDF URL。即使拿到了 PDF 地址，报告仍需记录后续是否读取过正文。仓库为 Apache 2.0。 [官方文档](https://docs.gptr.dev/docs/gpt-researcher/getting-started) · [Semantic Scholar 检索器](https://github.com/assafelovic/gpt-researcher/blob/master/gpt_researcher/retrievers/semantic_scholar/semantic_scholar.py) · [arXiv 检索器](https://github.com/assafelovic/gpt-researcher/blob/master/gpt_researcher/retrievers/arxiv/arxiv.py) · [GitHub 仓库元数据](https://api.github.com/repos/assafelovic/gpt-researcher)

## 3. 关键机制深度拆解

### (a) 多源检索与元数据补全

固定研究问题、时间窗、学科语境和纳排标准。至少构造三组查询，覆盖任务及其同义词、技术机制及其前身、数据集或评测协议。先从不同学术索引并行召回，再围绕代表作查参考文献与被引文献，单独补查近作、负结果和相反证据。记录来源、查询式、筛选器、日期、命中与纳入数、分页或截断状态。源不可用时记录实际替代来源及覆盖缺口。只在该领域覆盖确实需要时加入专库，例如生物医学的 PubMed。

| 来源 | 应承担的职责 | 核查方式 |
| --- | --- | --- |
| arXiv | 发现前沿预印本，确定首发时间、版本历史与可读正文 | 保留基础 ID 和读过的版本号。出版与接收状态回到论文集或出版方核对。 [arXiv API 手册](https://info.arxiv.org/help/api/user-manual.html) |
| OpenAlex | 跨库发现、参考文献图、候选补全和版本线索 | 用 DOI 精查，查看 `authorships`、`locations` 和出版版本。以出版方回裁冲突。 [OpenAlex Works 字段](https://help.openalex.org/data/works/attributes/) |
| Semantic Scholar | 搜索相似工作、反向或前向追引、通过 `externalIds` 对齐 | 优先按 DOI/arXiv ID 查实体，记录 paper ID，明确所读为摘要还是原文。 [Academic Graph API](https://api.semanticscholar.org/api-docs/graph) |
| 正式论文集、期刊和 Crossref | 核对正式出版记录和 DOI 注册元数据 | 标准书目用对应版本的出版页面。出版社登记与论文集元数据不完整时，逐字段记录。 [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) |
| GitHub | 查论文对应代码、许可证、发布版本、配置和评估入口 | 优先跟随论文或作者项目页链接，检查回链及组织归属，记录 commit 或 release。社区复现单独标注。 [GitHub 仓库 API](https://docs.github.com/en/rest/repos/repos#get-a-repository) |
| Hugging Face Hub | 查模型权重、数据集、访问条件、模型卡和数据卡 | 用论文 ID、作者组织或双向链接确认归属，记录 revision、许可、gated 状态及公开的是权重、数据还是演示。 [Hub 搜索](https://huggingface.co/docs/huggingface_hub/en/guides/search) · [模型卡](https://huggingface.co/docs/hub/model-cards) |

**五项硬性元数据核验。** 对每条正式纳入记录，用论文集、出版方或预印本原始记录作为对应版本的主源，再用第二来源逐字段复核。OpenAlex 与 Semantic Scholar 可能共用上游，只能作为交叉检查，引用争议由对应版本的主源裁决。记录每个字段的值、证据 URL、访问日和状态（已核验、主源单证、冲突待裁、未查到、访问受阻、不适用）。正文章节和参考文献通过同一个稳定 `paper_id` 回指。

| 必检字段 | 通过条件与异常处理 |
| --- | --- |
| 1. 标题 | 以所引版本的正式标题为准，核对近似标题、缩写及改名。标题相似只生成待合并候选。 |
| 2. 作者及顺序 | 逐位核对完整作者列表、拼写和顺序。ORCID 或作者主页可辅助处理同名。同一版本的索引异体名保留冲突记录。 |
| 3. 年份与日期 | 分别记录预印本首发、当前读过的版本与正式出版日期。会议举办年和论文集出版年有差异时并列，引用年份随所引版本。 |
| 4. Venue 与出版状态 | 核对会议主会、Workshop、期刊、预印本等状态及会刊全称。仅查到 arXiv 时写「已核验预印本，正式版未查到」，撤回或更正以原始通知为准。 |
| 5. 稳定 ID / 原文 URL | DOI 落地页和元数据要与该版本吻合。没有 DOI 可用 arXiv ID 或正式论文集永久链接。ID 可解析还需验证解析到的是同一条目。 |

对同一作品先归一化 DOI，再对齐明确关联的 arXiv ID 与正式出版 ID。弱匹配用标准化标题、作者、版本关系和摘要做人工复核。一个作品可保留多个版本，共享内部 ID。仅相同标题、网站返回 200 或仓库同名的记录保持待查，期刊实质扩展版保留独立记录及关联。五项均有主源依据且无未解决的身份冲突时才正式纳入。需要双源而暂时仅有主源的条目标注「主源单证」，统计时保留该缺项。身份无法确认的条目保留于待核验附录，排除在覆盖计数、代表作和关键结论之外。

实测例子是 STORM 论文。ACL 论文集和 OpenAlex 的第二作者为 `Yucheng Jiang`，Semantic Scholar 为 `Yu-Cheng Jiang`。同一 DOI、标题和 2024 年记录足以对齐条目，正式书目采用 ACL 拼写。OpenAlex 同时把 DOI 落地页标为发表版、arXiv 入口标为投稿版。Hugging Face 论文页提供又一入口，正式状态仍引用 ACL。 [ACL 论文集](https://aclanthology.org/2024.naacl-long.347/) · [OpenAlex 记录](https://api.openalex.org/works/https://doi.org/10.18653/v1/2024.naacl-long.347) · [Semantic Scholar 记录](https://api.semanticscholar.org/graph/v1/paper/DOI:10.18653/v1/2024.naacl-long.347?fields=title,year,venue,authors,externalIds) · [Hugging Face 论文页](https://huggingface.co/papers/2402.14207)

### (b) 创新点忠实提取与防编造

- **逐篇记录问题、机制和证据。** 最小记录为 `paper_id｜版本｜原问题与限制｜继承的基线/机制｜本篇改变的输入、表示、目标或决策｜作者主张｜原文章节、公式、表或图｜访问等级｜适用范围`。关键结论引用方法和结果原文。摘要可支持作者声明和任务范围，访问等级为「仅摘要」时将实现细节、消融和实验因果标为信息不足。
- **作者表述与综述推断分别署名。** 作者称新颖，记录为作者主张，并查最相似方法确认技术差异。只有原文和近邻比较共同支持时，才写具体的新增操作。原文公式保留编号和变量定义。为了横向比较而统一记号时，标「本文形式化抽象」并回指原文。SOTA、首次、因果改进均需对应的独立核查或实验设计。
- **数值连同协议抄录。** 记录数据版本、split、指标及单位、对照、输入条件、训练或推理预算、表格行列和版本。同表同协议可以计算差值，协议不同只描述各自结果。遇到原文互相矛盾时，保留来源和条件，并明确待裁项。这样可以用同一张证据表支撑方法比较、演进边与 Gap。 [K-Dense 数据提取工作流](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/literature-review/references/core_workflow.md) · [文献矩阵 Skill](https://github.com/WenyuChiou/research-hub/blob/master/skills/literature-triage-matrix/SKILL.md)

### (c) 1–5 个大类 → 小方向的动态聚类

1. **先为论文标注可抽查的特征。** 用统一术语记录「解决的核心瓶颈、关键机制、任务/协议、数据范围」，每个机制标签附原文定位。先用瓶颈和机制分组，任务、数据集、年份、资源消耗用作正交标签。相似度排序或嵌入可提出候选簇，人工或模型按证据检视边界，保留分歧。
2. **大类使用一个主轴，数量随证据调整。** 默认按「解决哪个技术瓶颈」设 1–5 类。用户明确要比较机制路线时，可以全篇改用「关键机制」作主轴。两个分组若可用同一问题句和机制原则解释就合并。出现不同研究问题、决策接口或可检验假设，且各组有已核验论文支撑时再分。证据集中时用 1 类。候选分组超过 5 类时，抽象共同瓶颈或机制到大类，把其余差异落为小方向。五类计数与阈值是本项目的设计参数。 [主题归纳参考](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/literature-review/references/core_workflow.md) · [多视角扩检参考](https://aclanthology.org/2024.naacl-long.347/)
3. **类内按机制差异拆小方向。** 默认每个正式小方向至少 2 篇身份已核验且机制证据可读的论文，记录研究问题、共同机制、纳入边界、代表作和最近反例。单篇里程碑或新方向保留为「单篇先导」，待补查后升级。每篇只计入一个主方向，跨路线贡献以次标签和交叉链接呈现。机制证据不足的论文留在暂存区。宽主题先看代表性覆盖，窄主题允许一类直述或保留一个小方向。
4. **用增量检索检验聚类。** 对每一类补查近年工作、最早可定位先行者及边界反例，检查新命中能否按同一准则归位。出现系统性双归属、过宽组名或成批漏分时调整边界，留存这次合并或拆分的理由和论文 ID。

### (d) 技术演进树与 Research Gap

演进树用版本已核验的论文作为节点，记录 `paper_id｜年份口径｜问题｜改变的机制｜关键证据`。允许多父节点时，用有向图或边表表达交叉继承，可按大类分别展示。每条边记录「前序 → 后续｜关系｜改变｜可比协议｜后续论文证据位置」。只有作者明确引用并说明继承、替代或扩展的边画实线。综述按技术机制得出的相似、并行或可能影响画虚线，并附证据。时间先后作为节点顺序，关系无法裁决时将节点并列。主线尽量回答“此前的瓶颈是什么、哪个接口变化了、在哪些协议中观察到收益或代价”。 [多视角组织与大纲来源](https://aclanthology.org/2024.naacl-long.347/)

每条 Gap 采用「范围与对象 → 最近已解决到哪一步 → 可引用的剩余限制 → 定向反证检索 → 最小验证实验」结构。至少对照两篇最接近的工作，若仅一篇可用则列为低置信候选。优先检查同域协议中的缺测或失败、同名指标下的协议冲突、外推条件和复现缺口。反证查询包含机制同义词、相关数据集/拆分、近年追引及可能直接解决问题的对照方法，记录数据库、截止日和覆盖缺口。若找到近邻已经补齐条件，则收窄或撤回 Gap。报告可写「在所列检索范围内未查到 X 条件下的 Y 证据」并列出如何推翻这一判断。 [相似工作反证流程](https://github.com/SakanaAI/AI-Scientist/blob/main/ai_scientist/generate_ideas.py) · [Gap 结构示例](https://github.com/WenyuChiou/ai-research-skills/blob/main/docs/example-literature-review-deliverable.gaps.yml)

**Gap 记录格式**为 `gap_id｜任务与条件｜近邻论文 ID 和原文定位｜未覆盖维度｜最强反例及检索范围｜候选/获支持/被反例缩小或撤回｜最小实验（基线、数据、指标、预算、否证结果）`。复现缺口与科学空白各自举证。例如，缺少公开权重可使复现成本升高，科学空白仍需指明某项机制在特定条件下缺失何种证据。

### (e) 复现门槛

| 维度 | 每篇需要核对的证据 |
| --- | --- |
| 代码与环境 | 官方或社区实现、commit、许可证、依赖版本、可运行入口、配置、seed 和评测脚本。 |
| 数据与协议 | 下载或申请权限、许可、数据版本、split、预处理、指标定义、对照设置，以及测试数据或人工标注的获取条件。 |
| 权重与依赖 | checkpoint 和 revision、基础模型版本、访问审批、私有 API、调用价格或配额，是否有公开替代方案。 |
| 算力与时间 | 训练与推理分别记录设备、显存、设备数、时长或 API 调用量。区分论文报告值与估算，未知保留空项并注明。 |
| 外部条件与核验等级 | 仿真器、真机、专有设备或人工评审。区分「资源已定位」「入口已运行」「已复跑目标指标」，记录命令、指标容差和偏差来源。 |

分别评级「推理/评测复跑」和「从头训练」。低门槛表示公开可访问资源且预算有据，中门槛表示可见的配置重建或明显资源投入，高门槛表示需要专项设备、多机或受限资源。决定性证据缺失填「信息不足」，同时列出原因。评级随用户的硬件和时间预算调整。 [GitHub 仓库 API](https://docs.github.com/en/rest/repos/repos#get-a-repository) · [Hugging Face 模型卡](https://huggingface.co/docs/hub/model-cards)

## 4. 对本 Skill (paper-research-scout) 的直接落地建议

1. **`SKILL.md` 固化流程与停点。** 依次执行「确定范围 → 多源召回 → 版本对齐 → 原文取证 → 聚类 → 补缺与反证 → 写报告 → 复核」。首轮并行查至少两种互补的学术来源，逐类补近作和反例。针对每条关键结论检查最近工作和反例。在连续两轮补检没有新增路线或改变判断的证据，或达到约定预算后收束，并在报告说明实际停点。
2. **`SKILL.md` 硬校验五项元数据。** 每篇写入唯一 `paper_id`、所引版本以及标题、作者顺序、年份/日期、venue/状态、稳定 ID/原文 URL 的逐字段来源。身份冲突未解决则移入待核验表。候选标题相似时回看 ID 与原始记录，正式引文从已核验数据生成。
3. **`SKILL.md` 为实质性主张设原文证据。** 每条创新点、关键比较和数值必须可回溯到该版本的原文章节、公式、表或图。只有摘要就降低陈述粒度。对作者声明和综述推断分列。把证据定位保存到写作前的矩阵，供压缩或润色后回查。
4. **`SKILL.md` 用证据动态建两级目录。** 按同一主轴建立 1–5 个大类，类内以机制变体拆小方向，单篇先导保留标记。给每篇一个主归属，采用次标签表示交叉。新增结果触发分组边界检查。每组记录代表作、纳入理由、分组边界和反例。
5. **`output_template.md` 固定可追溯的报告骨架。** 顺序为「结论及紧邻证据链接 → 检索范围与筛选统计 → 两级技术路线及代表作矩阵 → 技术演进节点和边 → 研究空白与最小实验 → 复现门槛 → 参考文献、检索日志和待核验项」。正文论文 ID 与参考文献、矩阵、演进图和 Gap 表一致。资料不足的结论在邻近位置标明受影响的范围。
6. **两份文件约定演进边和 Gap 的必填列。** `SKILL.md` 执行检索反证和直接继承核验。`output_template.md` 的演进边表要求关系、改变和证据定位，Gap 表要求近邻证据、检索范围、最强反例、实验设计及否证条件。可比性不足时保留协议差异。
7. **`output_template.md` 加入复现矩阵。** 每篇逐列公开代码、数据、权重、环境预算、外部条件及运行核验等级。推理和训练分别评级，标出阻塞项。官方与社区产物、论文报告值与估算分别标记，链接尽量指向可重复定位的版本。
8. **`SKILL.md` 在交付前执行一次反查。** 从结论、矩阵、演进边和 Gap 抽取所有引用 ID，检查是否存在于正式记录、是否对应所读版本，以及关键证据链接能否指向原文。要求读者仅凭报告可以复查每条关键主张和最强反例。输出纳入篇数、待核验数、仅摘要数、来源访问失败及研究范围。 [Anthropic Reader Testing](https://github.com/anthropics/skills/blob/main/skills/doc-coauthoring/SKILL.md)
