---
name: suhan-paper-writing
description: Draft, revise, research, and audit IEEE-style detection and segmentation papers using problem–mechanism–evidence reasoning. Includes full-bibliography Google Scholar verification, bilingual manuscript synchronization, versioned Overleaf delivery, and archiving obsolete/previous-generation files into the project's tmp/ folder after validated manuscript updates. Use for academic vision-paper writing and review, not generic translation or training execution.
---

# Suhan Paper Writing (IEEE Vision Paper Writing v2.2)

版本：2.2，2026-12-17。由 YOLO-DSF 论文及用户逐轮修改意见重构；变更见 [CHANGELOG.md](CHANGELOG.md)。

## 每次调用先做

1. 确定本次范围：提纲、撰写、局部修改、文献调研、逐句审查、图表或排版交付。沿用已确定的语言、工具、数据和授权，不重新询问已经明确的偏好。
2. 阅读 [反防御性写作](references/anti-defensive-writing.md)，对本次实际处理的内容执行语义检查。全文审查才报告全文已查；关键词匹配和结构脚本不能代替审稿。
3. 修改本项目时阅读 [YOLO-DSF 项目基准](references/project-profile.md)。这是截至本版的基准，不覆盖用户后来确认的数据、图或正文。换论文时迁移写作方法，不搬用番茄数值、模块或实验配置。
4. 读取下表与任务有关的规则。先建立“问题—机制—证据—主张”的对应关系，再写文字。
5. 每次论文检查或论文更新交付，核对全文全部实际参考文献的Google Scholar来源、引用元数据与出版状态，读取[调研与证据](references/research-scouting.md)。只更新skill、讨论规则或整理文件不触发论文核验。
6. 每次论文更新完成并验证新版本后，按[版本与同步](references/release-workflow.md)将已确认废弃、老旧和前代版本的论文PDF、中文稿、ZIP和构建缓存统一移入该项目目录下的 `tmp/` 文件夹（如 `<project>/tmp/suhan-paper-writing/`），不直接永久删除、不移入系统废纸篓；保留唯一原稿与实验依据。仅在更新迭代后执行，不创建定时清理任务。

## 核心写作约定

- 全文以研究问题、表征改变和机制协同为主线。贡献不是“在基线上加入三个模块”；名称和模块数用于组织内容，不代替研究贡献。
- 题目、摘要、引言、方法、实验、结论使用一致的问题名称、模型名称和主张范围。当前项目三个问题、三个模块按同一顺序联动。
- 摘要用紧凑正体行内 `(1)…(2)…(3)…` 说明机制及作用；Introduction 的三点贡献均以 **We + 明确动词** 开头，第三点写实证发现。
- Related Work 只综述前人研究；每小节最多两段，每段综合至少两篇实质相关文献，每篇通常1–3句，并说明路线或机制关系。
- Method 首小节之前必须有无标题前言。每个小节按“任务/表征问题 → 方法机制 → 图中对应路径 → 少量核心公式 → 功能解释”展开。每个展示公式仅占一条排版行、各有独立编号；正文以文字为主，不堆行内公式或无助于理解的通道数。
- 图文联动必须具体：方法解释图中哪条路径解决什么问题；实验依据表中行、图中点或面板说明观察和数值差异。换图后立即复查相关正文、公式、图注、提示词及中文稿。
- 数据以当前用户确认的来源/表格为准，旧记录不得自动覆盖。一次改动同步所有数值陈述、图、表、摘要、结论及中文稿。内部来源标签（例如 Paper 3）不进入论文。
- 只写已经有证据的实验。缺扫描不写敏感性、缺多seed不写稳定性，不由总AP推算逐类AP。结果允许非单调、负增益和精度—成本取舍。
- 去掉自我辩护和重复免责声明，保留准确归因、必要协议及事实。不得为获得黑体或“SOTA”而筛掉高分模型；最优和次优按实际展示的可比数据计算。
- 本项目的模块讲解围绕现名称与机制，来源集中于文献综述、实验实现说明和作者记录；这不是“Method禁止引用”的通用学术规范，也不构成独立发明声明。
- 本项目英文全文放 `main.tex`，中文为对应阅读稿。使用 IEEE 模板、Overleaf 编译并下载其PDF，不自行改为本地编译。不得用强制换页修排版。
- 对外交付文件必须含 **`v主版本.次版本`**，例如 `YOLO-DSF-v1.2.pdf`。论文与skill版本独立；工作入口 `main.tex` 等保持稳定。详见发布规则。

## 按任务加载

| 任务 | 必读参考 |
|---|---|
| 题目、摘要、各章撰写/修改 | [章节写作](references/section-playbook.md)中的对应章节 |
| 每次论文检查/更新的全量引文核验；文献检索、补引文、数据来源核对 | [调研与证据](references/research-scouting.md) |
| 参考论文与当前论文的组织迁移 | [案例与迁移边界](references/case-study-patterns.md) |
| 架构图/模块图提示词、Python实验图 | [科研图表](references/scientific-figure-prompts.md) |
| IEEE分页、裁图、表格版式 | [排版与Overleaf](references/page-layout.md) |
| 更新后旧版归档至 `tmp/`、交付、文件名、版本/源码备份 | [版本与同步](references/release-workflow.md) |
| 全文/逐句审查 | [验收清单](references/review-checklist.md) |

## 工作流程与证据边界

对照本次修改范围先检查真实文件、图和用户确认记录。若用户指定一个MD为唯一科学内容来源，不引入额外实验主张；其参考文献仍逐条核对Google Scholar与正式出版记录。若用户后来指定定稿表为基准，不再追溯旧MD强行改回。只有遇到影响本次结果的新冲突才提出聚焦问题，普通措辞选择自行完成。

正文中的事实、解释和推断要区分。结果段写“观察—差值—意义”，不把合理机制解释当作已经完成因果验证。缺失项保存在作者清单；不得自动启动训练或向论文塞入空小节。

交付前执行反防御性检查、双语/数字/图文一致性检查；涉及排版时检查真正编译PDF。需要时运行只读辅助脚本：

```bash
python3 scripts/validate_paper_structure.py /path/to/main.tex --bib /path/to/references.bib
```

路径相对本skill目录；支持 `--scope section` 检查片段。输出是源代码结构线索，不证明实验真实、引文准确、图文机制正确或PDF版面合格。

## 维护本skill

用户明确要求“写入skill/同步规范”时更新；普通论文修改不自动改skill。先在项目 `.agents/skill-history/` 中备份并逐文件校验旧版，再同步入口、参考、UI名称、目录名和CHANGELOG。小改升次版本（2.0→2.1）；重大结构变化或用户指定时升主版本。只保留一个活动版本，旧版放活动skills目录之外。保留外部反防御性skill的来源、原文和许可证。不要把本次论文偶然设置升级为所有论文的硬规则。
