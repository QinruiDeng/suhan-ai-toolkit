# VLN 前沿文献库

## 结论

本库收录 **21 篇论文，7 个聚类各 3 篇**。18 篇发表于 2024–2026 年，另选 3 篇里程碑覆盖双尺度拓扑、远程目标指称和户外真机导航。若从硕士阶段选题，已有图学习或强化学习基础可先做图记忆与航点决策。侧重语言推理且算力有限，可从免训练的提示规划切入。具备 RGB-D、标定与机器人系统基础，可从几何记忆或分层控制切入。具备多卡和轨迹数据预算，再考虑视频动作模型或预测式世界模型。

- **图记忆到连续控制。** DUET 将历史压缩为可回访的视点图。ETPNav 在连续空间在线生成候选并交给控制器执行，提供了分开测量指令理解、航点选择与航点到达误差的入口。 [DUET · CVF](https://openaccess.thecvf.com/content/CVPR2022/html/Chen_Think_Global_Act_Local_Dual-Scale_Graph_Transformer_for_Vision-and-Language_Navigation_CVPR_2022_paper.html) · [ETPNav · IEEE DOI](https://doi.org/10.1109/TPAMI.2024.3386695)
- **提示推理到视觉动作模型。** NavGPT 可用于分析文本化感知与推理链，NaVid 和 StreamVLN 则把动作生成直接接到视觉上下文上，可分别研究早期观测压缩和缓存可复用性。 [NavGPT · AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/28597) · [NaVid · RSS](https://www.roboticsproceedings.org/rss20/p079.html) · [StreamVLN · arXiv](https://arxiv.org/abs/2507.05240)
- **空间表示与预测。** HOV-SG 提供楼层、房间、对象索引，HSGM 结合语义地图和细粒度几何，NavForesee 预测未来视觉并建模动作。三者分别支持开放词汇检索、通行性约束和预测误差研究。 [HOV-SG · RSS](https://www.roboticsproceedings.org/rss20/p077.html) · [HSGM · CVF](https://openaccess.thecvf.com/content/CVPR2026/html/Li_Bridging_the_2D-3D_Gap_A_Hierarchical_Semantic-Geometric_Map_for_Vision_CVPR_2026_paper.html) · [NavForesee · CVF](https://openaccess.thecvf.com/content/CVPR2026/html/Liu_NavForesee_A_Unified_Vision-Language_World_Model_for_Hierarchical_Planning_and_CVPR_2026_paper.html)
- **外部有效性依赖协议。** REVERIE 同时评测到达与对象定位，LHPR-VLN 还计入子任务顺序，CityNavAgent 和 LookasideVLN 在不同无人机平台与基准上评测。LM-Nav 提供户外地面机器人实走证据。 [REVERIE · CVF](https://openaccess.thecvf.com/content_CVPR_2020/html/Qi_REVERIE_Remote_Embodied_Visual_Referring_Expression_in_Real_Indoor_Environments_CVPR_2020_paper.html) · [LHPR-VLN · CVF](https://openaccess.thecvf.com/content/CVPR2025/html/Song_Towards_Long-Horizon_Vision-Language_Navigation_Platform_Benchmark_and_Method_CVPR_2025_paper.html) · [CityNavAgent · ACL](https://aclanthology.org/2025.acl-long.1511/) · [LookasideVLN · CVF](https://openaccess.thecvf.com/content/CVPR2026/html/Ning_LookasideVLN_Direction-Aware_Aerial_Vision-and-Language_Navigation_CVPR_2026_paper.html) · [LM-Nav · PMLR](https://proceedings.mlr.press/v205/shah23b.html)

**阅读约定。** 发表年份按正式记录。LM-Nav 同时列明 CoRL 举办年和论文集出版年。每篇的公式均为**形式化抽象自原论文方法描述**，统一记号并保留输入、输出和关键操作。指标缩写通常为 SR（成功率）、SPL（路径长度加权成功率）、OSR（oracle 停止成功率）、NE（终点误差）、TL（轨迹长度）、nDTW（归一化动态时间规整）与 SDTW（成功加权 nDTW）。引用结果时须保留划分、智能体动作接口、传感器条件和基准的成功阈值。研究切入建议为本报告判断，算力按实验类型定性估计。

## `topo_memory`：1. 离散拓扑图与历史记忆建模 (Discrete Topological VLN & History Memory)

**核心科学问题与数学抽象。** 在离散视点图上，$\mathcal S$ 含当前位置和未见场景结构，$o_t\in\mathcal O$ 只揭示局部全景与邻接候选。在线记忆 $\mathcal G_t=(\mathcal V_t,\mathcal E_t)$ 负责把历史证据聚合到空间节点。$\pi_\theta(a_t\mid I,o_t,\mathcal G_t)$ 决定探索哪个节点、沿何路径回溯、何时停止。难点是历史压缩后保留重定位和指令对齐所需的证据。

**研究生切入。** 图学习、序列建模和模仿学习基础即可。先用冻结特征、已有权重与单卡评估节点合并、图距离偏置或回溯策略。训练大模型视觉桥接需要更大显存。

### Think Global, Act Local: Dual-scale Graph Transformer for Vision-and-Language Navigation — CVPR 2022

**作者与发表。** Shizhe Chen、Pierre-Louis Guhur、Makarand Tapaswi、Cordelia Schmid、Ivan Laptev。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2022/html/Chen_Think_Global_Act_Local_Dual-Scale_Graph_Transformer_for_Vision-and-Language_Navigation_CVPR_2022_paper.html) · [arXiv](https://arxiv.org/abs/2202.11742)

**核心数据集与指标。** Matterport3D 上的 R2R 和 REVERIE。R2R 使用 TL、NE、OSR、SR、SPL，REVERIE 另测 RGS 和 RGSPL（联合目标定位及路径长度加权版）。R2R val unseen 的 DUET 为 SR 72%、SPL 60%。 [原文 §4、R2R 对照表](https://openaccess.thecvf.com/content/CVPR2022/html/Chen_Think_Global_Act_Local_Dual-Scale_Graph_Transformer_for_Vision-and-Language_Navigation_CVPR_2022_paper.html)

**方法与模块数学解析。**

1. **在线拓扑建图。** 输入全景视图和对象嵌入 $[R_t;O_t]\in\mathbb R^{(n+m)\times d}$ 与可达邻居，输出图及节点矩阵 $X_t\in\mathbb R^{|\mathcal V_t|\times d}$。访问节点池化全景，未访问节点跨观察位置聚合对应视角向量 $x_v=\operatorname{mean}\{r_{u\to v}\}$。节点时间和相对位置嵌入保留访问历史，当前全景仍可用于细粒度定位。
2. **图感知注意力。** 输入节点与词序列，输出全图候选 logits。以图最短路距离矩阵 $D$ 调整节点自注意力，使图邻近关系进入打分。
   $$
   H=\operatorname{softmax}\!\left(QK^\top/\sqrt d+wD+b\right)V,\qquad s_v^g=f_g(H_v).
   $$
3. **双尺度动态融合。** 当前全景与词序列产生局部候选分数和对象分数。把局部 logits 映射到全图候选后，按停止 token 预测的门控 $\lambda_t$ 合成 $s_v=\lambda_t s_v^g+(1-\lambda_t)\tilde s_v^\ell$。远端节点可通过已知边回溯，停止前的对象判别仍可使用细粒度区域特征。

### MapGPT: Map-Guided Prompting with Adaptive Path Planning for Vision-and-Language Navigation — ACL 2024

**作者与发表。** Jiaqi Chen、Bingqian Lin、Ran Xu、Zhenhua Chai、Xiaodan Liang、Kwan-Yee K. Wong。 [ACL Anthology](https://aclanthology.org/2024.acl-long.529/) · [arXiv](https://arxiv.org/abs/2401.07314) · [作者项目](https://chen-judge.github.io/MapGPT/)

**核心数据集与指标。** R2R 和 REVERIE，报告 NE、OSR、SR、SPL。原文表 1 的 R2R 72 场景采样协议下，GPT-4V 版 SR 47.7%、SPL 38.1%。REVERIE 实验以位置导航为评测任务。 [原文 §4、表 1–3](https://aclanthology.org/2024.acl-long.529/)

**方法与模块数学解析。**

1. **拓扑地图提示。** 输入离散视点 ID、连边、轨迹、图像或图像描述，输出含已探索节点、当前可达候选及其他待探索节点的结构化文本 $M_t=f_{\rm serialize}(\mathcal V_t,\mathcal E_t,\tau_{\le t},o_t)$。相邻关系在提示中直接可读，过往分叉及观测有稳定的引用对象。
2. **自适应多步计划。** LLM 接收指令、地图、观测和上一步的路径草案，联合生成修订后的节点序列 $P_t$ 与合法的当前动作 $a_t$。
   $$
   (a_t,P_t)=f_{\rm LLM}(I,o_t,M_t,P_{t-1}),\qquad a_t\in\mathcal A_t .
   $$
   反馈回路让后续观测可以推翻先前计划，并通过地图恢复尚未探索的分支。

### NavGPT-2: Unleashing Navigational Reasoning Capability for Large Vision-Language Models — ECCV 2024

**作者与发表。** Gengze Zhou、Yicong Hong、Zun Wang、Xin Eric Wang、Qi Wu。 [Springer 论文集](https://link.springer.com/chapter/10.1007/978-3-031-72667-5_15) · [arXiv](https://arxiv.org/abs/2407.12366)

**核心数据集与指标。** 主评测为离散 R2R（TL、NE、OSR、SR、SPL），另以 REVERIE 测跨数据集泛化及对象相关指标。R2R val unseen 的 FlanT5-XXL + PREVALENT 版 SR 74%、SPL 61%。 [原文 §4.2、§4.5、表 1 和表 3](https://arxiv.org/abs/2407.12366)

**方法与模块数学解析。**

1. **指令条件视觉语言潜变量。** 视觉编码器输出候选视图 patch 特征 $V_{t,i}$，Q-Former 以可学习查询和导航指令提取视觉词元，再由冻结 VLM 编码，得到 $z_{t,i}=f_{\rm VLM}(\operatorname{QFormer}(q,V_{t,i},I),I)$。潜变量把指令相关的视觉证据交给策略，保持图像细节的连续表征。
2. **图策略。** 输入上述潜变量、当前位置与可学习的图节点记忆，沿 DUET 的全局分支进行图感知跨模态编码，输出节点和停止分数 $\pi_\theta(v\mid \mathcal G_t,I)=\operatorname{softmax}_{v\in\mathcal A_t}f_\theta(h_v)$。策略可利用全图做远端选择与回溯。
3. **分阶段学习。** 先使用导航推理文本监督视觉语言接口，再训练图动作策略。两阶段的主要监督可写成 $\mathcal L_{\rm reason}=-\sum_j\log p(y_j\mid y_{<j},o,I)$ 与 $\mathcal L_{\rm act}=-\log \pi_\theta(a_t^\star\mid \mathcal G_t,I)$。这样可分别评估推理生成和候选动作排序。

## `continuous_ce`：2. 连续环境导航与低层控制 (Continuous VLN-CE & Waypoint/Control)

**核心科学问题与数学抽象。** 状态 $\mathcal S$ 包括位姿、障碍与目标，在 $o_t\in\mathcal O$ 只有局部 RGB 或 RGB-D 时，语言对齐仍要落到物理动作 $\mathcal A$。分层策略先生成局部航点或全局子目标 $g_t$，再经 $\pi_{\rm low}(a_t\mid o_t,g_t)$ 执行。不可达航点、碰撞和多步控制偏差会改变后续观测分布。

**研究生切入。** 适合强化学习、Habitat 或机器人控制基础。航点与控制器替换可从一张 GPU 和小规模仿真开始。在线强化学习还需要并行环境及足够的 rollout 预算。

### ETPNav: Evolving Topological Planning for Vision-Language Navigation in Continuous Environments — IEEE TPAMI 2024

**作者与发表。** Dong An、Hanqing Wang、Wenguan Wang、Zun Wang、Yan Huang、Keji He、Liang Wang。2023 年公开预印本，正式期刊记录为 2024 年。 [IEEE DOI](https://doi.org/10.1109/TPAMI.2024.3386695) · [arXiv](https://arxiv.org/abs/2304.03047) · [作者实现](https://github.com/MarSaKi/ETPNav)

**核心数据集与指标。** R2R-CE 报告 TL、NE、OSR、SR、SPL，RxR-CE 用 NE、SR、SPL、nDTW、SDTW 等。原文 Table II 的 R2R-CE val unseen 为 SR 57%、SPL 49%。 [原文 §4、Table II 与 RxR-CE 对照表](https://arxiv.org/abs/2304.03047)

**方法与模块数学解析。**

1. **航点预测与演化拓扑。** 全景视觉输入得到方向–距离网格分数 $h_t\in\mathbb R^{K_\theta\times K_r}$，筛选局部峰值并在连续位姿坐标系中投影、融合。输出 $\mathcal G_t$ 含访问节点和由多次局部观测支持的 ghost 节点。空间聚合让同一未到达区域共享历史证据。
2. **跨模态子目标规划。** 以节点特征和指令 token 为输入，输出停止或全图 ghost 节点 $\hat g_t=\arg\max_{v\in\mathcal V_t^{\rm ghost}\cup\{\mathrm{stop}\}}s_\theta(v\mid I,\mathcal G_t)$。经访问节点做路径搜索，再去往未来节点，可跨越当步视野范围。
3. **Rotate-and-Forward 与 Tryout。** 控制器输入当前位姿、局部目标和执行反馈，输出旋转及前进动作。以 $\|p_{t+1}-p_t\|$ 衡量前进执行反馈，检测到近零位移时切入试探绕障，再恢复朝向局部目标的控制。该反馈使子目标被障碍遮挡时仍有局部恢复路径。

### GA-VLN: Geometry-Aware BEV Representation for Efficient Vision-Language Navigation — CVPR 2026

**作者与发表。** Jiahao Yang、Zihan Wang、Xiangyang Li、Xing Zhu、Yujun Shen、Yinghao Xu、Shuqiang Jiang。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Yang_GA-VLN_Geometry-Aware_BEV_Representation_for_Efficient_Vision-Language_Navigation_CVPR_2026_paper.html) · [arXiv](https://arxiv.org/abs/2605.22036)

**核心数据集与指标。** R2R-CE、RxR-CE、NavRAG-CE 的 Habitat val unseen 协议，指标为 NE、OSR、SR、SPL。表 1 的 R2R-CE 为 SR 61.0%、SPL 55.2%。另有真机实验。 [原文 §4.1–4.5、表 1](https://openaccess.thecvf.com/content/CVPR2026/html/Yang_GA-VLN_Geometry-Aware_BEV_Representation_for_Efficient_Vision-Language_Navigation_CVPR_2026_paper.html)

**方法与模块数学解析。**

1. **显式反投影与 3D 先验。** 输入历史 RGB-D、内参 $K$、位姿 $T_t$、视觉 patch 与几何模型特征。像素中心映射到世界点 $\tilde p=T_t[D_t(u,v)K^{-1}(u,v,1)^\top;1]$，同时保留 3D 基础模型提供的几何特征。输出为带特征的三维样本，便于消解跨时刻视角差异。
2. **自中心 BEV 池化与动作解码。** 历史点变换到当前位姿坐标系，投影分桶。非空格子 $B_{ij}$ 输出 token $\operatorname{mean}_{v\in B_{ij}}v+e_{ij}$；BEV tokens、当前图像及指令共同条件化自回归动作序列 $p_\theta(a_{1:k}\mid B_t,o_t,I)=\prod_jp_\theta(a_j\mid a_{<j},B_t,o_t,I)$。格子聚合压缩重复观测并保留平面通行结构。

### Revisiting Topological Graphs for Macro Action based Closed-loop Reinforcement Learning of Vision Language Navigation in Continuous Environment — IROS 2026

**作者与发表。** Shuhao Ye、Sitong Mao、Yuxiang Cui、Yufei Wei、Xuan Yu、Shichao Zhai、Wen Chen、Shunbo Zhou、Rong Xiong、Yue Wang。 [IEEE 论文 DOI](https://doi.org/10.1109/IROS61738.2026.11776448) · [Crossref](https://api.crossref.org/works/10.1109/IROS61738.2026.11776448) · [arXiv](https://arxiv.org/abs/2609.03906)

**核心数据集与指标。** R2R-CE 与 RxR-CE，Table I 报告 NE、OSR、SR、SPL。R2R-CE 的 Ours-RFT 行为 SR 68.1%、SPL 57.3%。终端训练奖励中的成功项有单独距离阈值，横向比较时应保留各自协议。 [原文实验与 Table I](https://arxiv.org/abs/2609.03906)

**方法与模块数学解析。**

1. **图上宏动作 MDP。** 输入指令 $I$、RGB-D 更新得到的图历史 $H_t$，输出宏动作 $a_t\in\mathcal V_t^{\rm frontier}\cup\{\mathrm{stop}\}$。控制器展开为微动作并在到达时读取观测、更新图，形成 $P(s^H_{t+1}\mid s_t^H,a_t)$。把前沿探索和电机步分开，缩短 RL 决策序列。
2. **图感知 actor 和动作感知 critic。** 以节点最短图距离和相对朝向的正余弦构成注意力偏置 $b_{ij}=f_{\rm MLP}(d_{ij},\sin\Delta\theta_{ij},\cos\Delta\theta_{ij})$。融合文本后的节点特征输出动作概率与候选价值，聚合成 $V^\pi(s)=\sum_{a\in\mathcal A_t}\pi(a\mid s)Q_\psi(s,a)$。价值估计因而能感知眼下候选集合的质量。
3. **闭环 PPO。** 仿真 rollout 提供终端奖励 $R_T=\mathrm{Success}+\mathrm{SPL}+\mathrm{nDTW}$，GAE 将影响分配至各宏步，最大化 $\mathbb E[\min(\rho_t\hat A_t,\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t)]$。其中 $\rho_t$ 为新旧策略在实际动作上的概率比，在线数据覆盖策略自己的偏离轨迹。

## `llm_vlm_zeroshot`：3. 大模型/VLM 驱动的零样本与推理导航 (LLM/VLM-Driven Zero-Shot & Reasoning VLN)

**核心科学问题与数学抽象。** 预训练模型的语言语义要转成可执行的空间决策。给定观测 $o_t\in\mathcal O$、记忆 $m_t$、指令 $I$，推理层产生子目标、进度或计划 $z_t$，下游从 $\mathcal A_t$ 选可行动作。可把策略写作 $\pi(a_t\mid o_t,I,m_t)=\sum_z p(a_t\mid z,o_t,m_t)p(z\mid I,o_t,m_t)$。关键变量包括视觉信息丢失、候选约束与测试期可获得的经验。

**研究生切入。** 熟悉提示、检索和评测即可先用固定模型与小规模基准。控制调用成本，记录模型版本、提示、步数和记忆初始化。快慢系统的训练式变体还需要现成策略或单卡以上微调资源。

### NavGPT: Explicit Reasoning in Vision-and-Language Navigation with Large Language Models — AAAI 2024

**作者与发表。** Gengze Zhou、Yicong Hong、Qi Wu。arXiv 首发 2023 年。 [AAAI 论文集](https://ojs.aaai.org/index.php/AAAI/article/view/28597) · [arXiv](https://arxiv.org/abs/2305.16986)

**核心数据集与指标。** R2R val unseen，TL、NE、OSR、SR、SPL。论文表 1 给出 NavGPT 的 SR 34%、SPL 29%。 [原文 §4.2、表 1](https://arxiv.org/abs/2305.16986)

**方法与模块数学解析。**

1. **视觉感知文本化。** 视觉工具读全景视图及方向、候选距离与对象信息，输出结构化观察 $c_t=f_{\rm perceive}(\{(r_{t,i},\theta_i)\},\mathcal A_t)\in\Sigma^\ast$。把空间标识附在描述上，为语言模型提供可引用的候选。
2. **推理–动作交替与提示管理。** 输入指令、观察和历史摘要 $m_t$，生成思考文本 $z_t$ 与有效视点 ID 或停止，$p(z_t,a_t\mid I,c_t,m_t)=p(z_t\mid I,c_t,m_t)p(a_t\mid z_t,I,c_t,m_t)$。已执行轨迹及思考摘要写入后续提示，使动作、观察、进度在闭环中对齐。

### History to Future: Evolving Agent with Experience and Thought for Zero-shot Vision-and-Language Navigation — CVPR 2026

**作者与发表。** Guangzhao Dai、Shuo Wang、Zihan Wang、Guo-Sen Xie、Yang Yang、Jinshan Pan、Qianru Sun、Xiangbo Shu。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Dai_History_to_Future_Evolving_Agent_with_Experience_and_Thought_for_CVPR_2026_paper.html) · [CVPR 会议信息](https://cvpr.thecvf.com/virtual/2026/poster/39872) · [OpenAlex](https://api.openalex.org/works/W7202010569)

**核心数据集与指标。** R2R-CE、NavRAG-CE 与自建室内真机评测，原文报告 NE、OSR、SR、SPL、nDTW、TL 等。R2R-CE 表 1 的 EvoNav-Gemini-2.5-pro 为 SR 43%、SPL 37.77%。评估协议按 episode 更新经验库。 [原文 §4.3、§5、表 1–3](https://openaccess.thecvf.com/content/CVPR2026/papers/Dai_History_to_Future_Evolving_Agent_with_Experience_and_Thought_for_CVPR_2026_paper.pdf)

**方法与模块数学解析。**

1. **Future Chain-of-Thought。** 输入指令、已执行轨迹和当前观察，按指令拆分、未来动作预测、进度估计、未来地标预测输出 $(\hat a_{\rm future},\hat z_{\rm done},\hat\ell_{\rm future})$。未来地标作为下一步候选的语义查询，给模糊的方向语句提供检索线索。
2. **双经验库。** 文本库存储完成轨迹的反思及指令地标，视觉库存储历史图像与描述。文本经验按指令地标检索，图像可按未来地标做文本–描述或文本–视觉相似度检索，例如 $E_t=\operatorname{TopK}_{e\in M}\cos(f_T(\hat\ell_{\rm future}),f_V(e))$。检索结果进入当前动作提示，已完成轨迹产生的经验可在后续 episode 复用。

### Towards Open Environments and Instructions: General Vision-Language Navigation via Fast-Slow Interactive Reasoning — CVPR 2026

**作者与发表。** Yang Li、Aming Wu、Zihao Zhang、Yahong Han。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Li_Towards_Open_Environments_and_Instructions_General_Vision-Language_Navigation_via_Fast-Slow_CVPR_2026_paper.html) · [arXiv](https://arxiv.org/abs/2601.09111)

**核心数据集与指标。** GSA-R2R 的 ID/OOD 场景与 Basic、User、Scene 指令等设定，报告 TL、NE、SR、SPL、nDTW。基本指令 OOD 设定，表 1 给出 SR 58.4%、SPL 52.9%（均值）。这是带学习策略的推理式方法。 [原文 §2–3、表 1–3](https://openaccess.thecvf.com/content/CVPR2026/html/Li_Towards_Open_Environments_and_Instructions_General_Vision-Language_Navigation_via_Fast-Slow_CVPR_2026_paper.html)

**方法与模块数学解析。**

1. **快速拓扑策略与慢速反思。** 快系统用局部图与指令生成动作和轨迹日志 $\tau$。慢系统从日志生成可存储经验 $e=f_{\rm LLM}(\mathrm{prompt}(\tau,I))$，经验含场景、空间上下文或导航策略。反思复用为经验库，降低类似上下文中重复运行慢推理的需求。
2. **经验检索与注意力融合。** 以当前空间上下文作为查询选经验，编码为 $F_e\in\mathbb R^{M\times d}$，视觉序列 $F_v\in\mathbb R^{L\times d}$ 作查询，读出 $H=\operatorname{Attn}(F_vW_q,F_eW_k,F_eW_v)$ 进入快速策略。这样把慢系统的文本知识转成可以影响动作 logits 的特征。
3. **指令风格转换。** LLM 将 User 或 Scene 风格文本映射到 Basic 形式并估计可信度 $c$，输出 $\tilde I=I_{\rm rewritten}$ 当 $c\ge\tau$，否则保留 $I$。门控降低低置信重写带来的指令偏移。
## `vla_foundation`：4. 视觉-语言-动作端到端大模型导航 (VLA & Embodied Foundation Models for VLN)

**核心科学问题与数学抽象。** 视觉语言模型须把长视频历史 $o_{\le t}\in\mathcal O^{t+1}$ 和指令映射到可执行动作，$\pi_\theta(a_{t:t+k}\mid I,o_{\le t})$ 要同时处理实时性、异步观测和视觉预训练到控制的分布差异。动作可以是符号命令、低级动作块或关节控制，选择的接口决定监督与部署方式。

**研究生切入。** 适合熟悉多模态微调、序列缓存或学习控制的学生。公开模型的推理、动作解析、历史压缩可从单张大显存 GPU 开始，完整复训及 DAgger 跑数通常要求多卡和仿真算力。腿足迁移另需机器人或物理仿真环境。

### NaVid: Video-based VLM Plans the Next Step for Vision-and-Language Navigation — RSS 2024

**作者与发表。** Jiazhao Zhang、Kunyu Wang、Rongtao Xu、Gengze Zhou、Yicong Hong、Xiaomeng Fang、Qi Wu、Zhizheng Zhang、He Wang。 [RSS 论文集](https://www.roboticsproceedings.org/rss20/p079.html) · [arXiv](https://arxiv.org/abs/2402.15852)

**核心数据集与指标。** Habitat R2R-CE val unseen、跨数据集 RxR-CE val unseen 和室内真机实验。仿真指标含 TL、NE、OSR、SR、SPL。R2R-CE 的 SR 为 37.4%，SPL 为 35.9%。 [RSS 正文 `V、Table I–II](https://www.roboticsproceedings.org/rss20/p079.pdf)

**方法与模块数学解析。**

1. **历史与当前帧差异化编码。** 输入单目视频和指令，每帧输出指令查询 token 与不依赖指令的空间 tokens。令 $Z_i=[q_i(I,V_i);\operatorname{Pool}_{k_i}(V_i)]$，当前帧的 $k_t$ 大于历史帧，编码用历史和当前观察分隔符。保留眼前转向与停车线索，同时压缩重复帧。
2. **语言动作解码与混合训练。** VLM 生成带方向及距离或角度的动作字符串 $y$，解析成 $a=(\text{type},\text{magnitude})$。用 $-\sum_j\log p_\theta(y_j\mid y_{<j},I,Z_{0:t})$ 概括其生成式监督。专家与非专家轨迹训练覆盖偏离后恢复，视频轨迹到指令的辅助任务补足指令对齐监督。

### NaVILA: Legged Robot Vision-Language-Action Model for Navigation — RSS 2025

**作者与发表。** An-Chieh Cheng、Yandong Ji、Zhaojing Yang、Zaitian Gongye、Xueyan Zou、Jan Kautz、Erdem Bıyık、Hongxu Yin、Sifei Liu、Xiaolong Wang。arXiv 首发 2024 年。 [RSS 论文集](https://www.roboticsproceedings.org/rss21/p018.html) · [arXiv](https://arxiv.org/abs/2412.04453)

**核心数据集与指标。** R2R-CE、RxR-CE、VLN-CE-Isaac 和腿足真机，另以 ScanQA 测场景理解。导航报告 NE、OSR、SR、SPL，RxR-CE 另含 nDTW。Table I 的 R2R-CE val unseen 主结果为 SR 54.0%、SPL 49.0%。 [原文 `III、Table I–V](https://arxiv.org/abs/2412.04453)

**方法与模块数学解析。**

1. **高层视觉语言动作模型。** 历史图像、当前帧与指令条件化生成带幅度的语言动作 $m=(\text{type},u)$，如前进距离或转角。专家视觉动作对以自回归负对数似然训练，动作串解码后转成目标线速度、角速度与执行时间 $(v^\star,\omega^\star,\Delta t)$。该接口允许将视觉语言能力部署到不同底层控制器。
2. **视觉腿足控制。** 输入速度指令、机器人本体感知及 LiDAR 构造的 2.5D 高程图，输出关节目标 $q^{\rm des}\in\mathbb R^{12}$（Go2）。可写成 $q^{\rm des}=\pi_\phi(o^{\rm proprio},H^{\rm height},v^\star,\omega^\star)$，训练用 Isaac Lab PPO。高程观测及速度跟踪反馈将语言中间命令落实为适配地形的关节动作。

### StreamVLN: Streaming Vision-and-Language Navigation via SlowFast Context Modeling — ICRA 2026

**作者与发表。** Meng Wei、Chenyang Wan、Xiqian Yu、Tai Wang、Yuqiang Yang、Xiaohan Mao、Chenming Zhu、Wenzhe Cai、Hanqing Wang、Yilun Chen、Xihui Liu、Jiangmiao Pang。arXiv 首发 2025 年。 [IEEE DOI](https://doi.org/10.1109/ICRA57385.2026.11696190) · [arXiv](https://arxiv.org/abs/2507.05240) · [OpenAlex 出版记录](https://api.openalex.org/works/https://doi.org/10.1109/icra57385.2026.11696190)

**核心数据集与指标。** R2R-CE、RxR-CE val unseen，指标含 NE、OSR、SR、SPL 或 nDTW，另有 ScanQA 和真机评估。Table I 的 StreamVLN†（额外 VLN 数据）在 R2R-CE 获 SR 56.4%、SPL 50.2%。 [原文 `IV、Table I–III](https://arxiv.org/abs/2507.05240)

**方法与模块数学解析。**

1. **Fast-Streaming Dialogue Context。** 固定窗口内交替追加新图像和生成的动作 token，复用窗口历史的键值缓存 $C_{<t}=\{(K_j,V_j)\}_{j<t}$。模型输出短动作块 $a_{t:t+k}\sim p_\theta(\cdot\mid o_t,C_{<t},M,I)$，逐步追加的方式降低重复视频编码。
2. **Slow-Updating Memory Context。** 以固定数量的历史帧采样形成跨窗口记忆 $M=\operatorname{VideoEnc}(\operatorname{Sample}(o_{<t}))$。可选推理期体素剪枝将 patch 反投影到 3D，把同一体素的冗余 token 剪除。短窗口控制缓存增长，慢记忆弥补对早期地标的遗忘。

## `scene_graph_world`：5. 3D 场景图、语义地图与世界模型预测 (3D Scene Graphs, Semantic Maps & World Models)

**核心科学问题与数学抽象。** 把部分观测积累为可查询、可规划的状态 $\hat s_t=f_\phi(o_{\le t},\mathrm{pose}_{\le t})$。显式模型存储几何、语义及连通关系 $\mathcal G_t$，预测式模型学习 $p_\phi(o_{t+h}\mid I,o_{\le t},\mathrm{pose}_{\le t})$ 或其特征形式，将未来可能观察到的结构用于决策。核心难点是跨视角对齐、开放词汇查询与预测误差的动作传播。

**研究生切入。** 有三维视觉、标定或 SLAM 基础可用公开 RGB-D 和冻结特征做地图融合、检索与路径有效性。训练多时域世界模型需稠密视觉监督、存储带宽和多卡，局部头或推理消融可以用较少资源。

### Hierarchical Open-Vocabulary 3D Scene Graphs for Language-Grounded Robot Navigation — RSS 2024

**作者与发表。** Abdelrhman Werby、Chenguang Huang、Martin Büchner、Abhinav Valada、Wolfram Burgard。 [RSS 论文集](https://www.roboticsproceedings.org/rss20/p077.html) · [arXiv](https://arxiv.org/abs/2403.17846) · [作者项目](https://hovsg.github.io/)

**核心数据集与指标。** ScanNet 与 Replica 用于开放词汇 3D 分割（mIoU 等），HM3DSem 用于分层场景图查询（精确率、召回率、top-$k$ 准确率曲线 AUC 等）。Habitat 仿真和 Spot 真机验证语言目标导航，真机表分别统计图查询和目标导航成功率。 [原文 `IV、Table I–VI](https://arxiv.org/abs/2403.17846)

**方法与模块数学解析。**

1. **开放词汇三维片段融合。** 输入 RGB-D、里程计及 SAM 掩码，反投影生成局部点集 $S_i\subset\mathbb R^3$ 并附 CLIP 向量。按 $R(i,j)=\max(\operatorname{overlap}(S_i,S_j),\operatorname{overlap}(S_j,S_i))$ 合并跨帧片段。非对称重叠取最大值容许局部视角只见同一实例一部分。
2. **楼层–房间–对象图。** 用高度分布分割楼层，依据平面空间连通和分割获得房间，并将对象片段按俯视重叠分配给房间。对查询分解出的楼层、房间及对象约束，在缩小后的候选集中按 $\hat v=\arg\max_{v\in\mathcal V_{\rm feasible}}\cos(e_v,e_{\rm text})$ 定位实例。层级约束消解跨楼层或跨房间同名实例。
3. **可执行 Voronoi 导航图。** 以通行空间导出楼层内图并连接跨楼层通路，输入位姿与检索结果，输出 $\arg\min_{P:s\leadsto g}\sum_{e\in P}c(e)$。将语义检索的目标位置接到可走路径上。

### Bridging the 2D-3D Gap: A Hierarchical Semantic-Geometric Map for Vision Language Navigation — CVPR 2026

**作者与发表。** Kailing Li、Tianwen Qian、Lijin Yang、Yuqian Fu、Jingyu Gong、Xiaoling Wang、Liang He。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Li_Bridging_the_2D-3D_Gap_A_Hierarchical_Semantic-Geometric_Map_for_Vision_CVPR_2026_paper.html) · [arXiv](https://arxiv.org/abs/2606.00095) · [作者实现](https://github.com/Teacher-Tom/HSGM_public)

**核心数据集与指标。** R2R-CE 和 RxR-CE，使用 SR、SPL、NE、OSR。表 1 的 HSGM 行依次对应两套数据的结果，R2R-CE 上 SR 47.9%、SPL 32.8%。 [原文 §4、表 1](https://openaccess.thecvf.com/content/CVPR2026/html/Li_Bridging_the_2D-3D_Gap_A_Hierarchical_Semantic-Geometric_Map_for_Vision_CVPR_2026_paper.html)

**方法与模块数学解析。**

1. **三层语义几何地图。** 根据 RGB-D 反投影积累点云，维护几何可通行集合、语义实例地图及全局导航图。候选节点需满足 $P_{\rm obs}\cap\operatorname{Cyl}(p,r,h)=\varnothing$，边还检查距离、高差与沿线占用。将智能体的体积及台阶等几何约束落实到候选和图边。
2. **BEV 栅格与子任务管理。** 将可行区域、障碍、对象、轨迹和完成位置栅格化，给视图及 BEV 上的局部航点共同编号。输入子任务 $I_j$ 与图像–地图对，VLM 输出候选号或 STOP，处理顺序由待执行、进行中、已完成三态控制。
3. **解耦执行。** 对选中的航点 $g_t$ 在全局图用 A* 求低层路径 $P_t^\star=\arg\min_{P:p_t\leadsto g_t}\sum_{(u,v)\in P} c(u,v)$。可行性在地图上先筛，VLM 可集中判断候选与当前子指令的对应，子任务超时后可从已知位置回溯。

### NavForesee: A Unified Vision-Language World Model for Hierarchical Planning and Dual-Horizon Navigation Prediction — CVPR 2026

**作者与发表。** Fei Liu、Shichao Xie、Minghua Luo、Zedong Chu、Junjun Hu、Xiaolong Wu、Mu Xu。arXiv 首发 2025 年。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Liu_NavForesee_A_Unified_Vision-Language_World_Model_for_Hierarchical_Planning_and_CVPR_2026_paper.html) · [arXiv](https://arxiv.org/abs/2512.01550)

**核心数据集与指标。** R2R-CE、RxR-CE val unseen，主表含 NE、OSR、SR，R2R-CE 还报告 SPL。论文报告 R2R-CE SR 66.2%、SPL 59.7%。 [原文实验、Table I](https://arxiv.org/abs/2512.01550)

**方法与模块数学解析。**

1. **分层语言规划。** 由轨迹、指令和视觉帧生成分层监督，包括关键里程碑、局部子指令及阶段进度。令 $y_{\rm plan}$ 为结构化文本，用 $\mathcal L_{\rm plan}=-\sum_j\log p_\theta(y_j\mid y_{<j},I,o_{\le t})$ 概括其自回归学习，使远程预测有明确的阶段目标。
2. **双时域世界模型。** 历史视觉、位姿与指令为 $H_t$，短期与长期 dream queries 得到 $E_S=f(H_t,Q_S)$ 和 $E_L=f(H_t,Q_S,Q_L)$。解码两时域的深度及语义特征，短期固定步数，长期指向下一里程碑。结构化注意力让长期读短期信息、区隔深度和语义通道，并给动作查询开放两个时域的证据。
3. **预测条件的逆动力学。** 从过去表示、$E_S$、$E_L$ 和动作查询预测短动作序列 $\hat a_{t:t+k}=M_{\rm inv}(E_a,E_S,E_L)$。联合拟合深度、语义及动作，$\mathcal L=\alpha\mathcal L_{\rm SiLog}+\beta\|\hat c-c^\star\|_2^2+\|\hat a-a^\star\|_2^2$。预测先验提供当前帧之外的可通行结构与目标语义。
## `object_dialog_long`：6. 目标导向、长程多指令与对话式导航 (Object-Goal, Remote Embodied & Dialog VLN)

**核心科学问题与数学抽象。** 任务成功除了到达，还可能要求选中对象、按序完成子目标或结合澄清性对话。令状态含物理位姿、任务进度 $k_t$ 与目标变量 $g$，其信念可记为 $b_t(g,k_t)=p(g,k_t\mid o_{\le t},a_{<t},d_{\le t})$。$d_{\le t}$ 是历史对话，$\mathcal A$ 可包括移动、停止和对象选择。关键是用新观测修正目标和进度，并将停止指向有证据的成功条件。

**研究生切入。** 适合语言 grounding、多步规划或交互评测基础。可用公开任务轨迹或检测特征先做目标定位、指令对齐和记忆消融。大规模长程场景采样、VLM 对话调用与闭环评测会增加预算。

### REVERIE: Remote Embodied Visual Referring Expression in Real Indoor Environments — CVPR 2020

**作者与发表。** Yuankai Qi、Qi Wu、Peter Anderson、Xin Wang、William Yang Wang、Chunhua Shen、Anton van den Hengel。arXiv 首发 2019 年。 [CVF 论文集](https://openaccess.thecvf.com/content_CVPR_2020/html/Qi_REVERIE_Remote_Embodied_Visual_Referring_Expression_in_Real_Indoor_Environments_CVPR_2020_paper.html) · [arXiv](https://arxiv.org/abs/1904.10151)

**核心数据集与指标。** REVERIE 使用 Matterport3D 室内场景，要求到达能够观察目标的位置并选中目标框。实验报告导航 Succ.、OSucc.、SPL、路径长度及 RGS。原文表 3 的 val unseen 上，Interactive Navigator–Pointer 的导航 Succ. 14.40%、RGS 7.84%。 [原文 §3.2、§5、表 3](https://openaccess.thecvf.com/content_CVPR_2020/html/Qi_REVERIE_Remote_Embodied_Visual_Referring_Expression_in_Real_Indoor_Environments_CVPR_2020_paper.html)

**方法与模块数学解析。**

1. **Pointer / MAttNet。** 输入指令及候选框的外观、位置和关系特征，按指令对各模块加权，得到分数 $s_i=\sum_m w_m(I)s_m(r_i,I)$。输出目标框排序，可利用诸如物体位置与邻近参照物的证据消解类别相同的实例。
2. **Interaction 接口。** 以 Pointer 排出的少数高分对象构造导航辅助观测，输出增强候选特征 $\tilde x_{t,v}=[x_{t,v};f(\operatorname{TopK}_{i\in O_v}s_i)]$。导航器可据目标的视觉证据选择方向及停止位置。
3. **Navigator / FAST-short。** 输入指令、历史及增强视点候选，产生路径扩展分数。队列以累计 logits $\sum_\tau s_\tau$ 选择下一扩展，另记录结束候选。回溯式搜索让放弃早期误选方向与回到较有希望的位置成为可用操作。

### Towards Long-Horizon Vision-Language Navigation: Platform, Benchmark and Method — CVPR 2025

**作者与发表。** Xinshuai Song、Weixing Chen、Yang Liu、Weikai Chen、Guanbin Li、Liang Lin。arXiv 首发 2024 年。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2025/html/Song_Towards_Long-Horizon_Vision-Language_Navigation_Platform_Benchmark_and_Method_CVPR_2025_paper.html) · [arXiv](https://arxiv.org/abs/2412.09082) · [作者项目](https://hcplab-sysu.github.io/LH-VLN/)

**核心数据集与指标。** NavGen 构建的 LHPR-VLN 基准包含多阶段任务与逐步指令任务。除了 SR、OSR、SPL、NE，还给出独立子任务成功率 ISR、条件成功率 CSR 和按真值任务加权的 CGT。原文按任务顺序评估全程成功，表 2 的全程 SR 为 0，部分设定仍观察到子任务完成。 [原文 §3、§5、表 1–4](https://openaccess.thecvf.com/content/CVPR2025/html/Song_Towards_Long-Horizon_Vision-Language_Navigation_Platform_Benchmark_and_Method_CVPR_2025_paper.html)

**方法与模块数学解析。**

1. **NavGen 任务合成。** 前向合成从场景对象抽样有顺序约束的子任务及路径，反向合成从轨迹滑窗提取动作段，将动作与视觉标注输入语言模型生成对齐文本。产出形如 $\{(I_j,\tau_j,g_j)\}_{j=1}^K$ 的序列监督，为长程评测提供子任务级参照。
2. **MGDM 自适应短期记忆。** 输入历史视觉 tokens 和记忆置信向量。对各候选邻段做平均池化并把所得置信向量归一化为 $p^{(i)}$，取 $i^\star=\arg\min_i[-\sum_jp^{(i)}_j\log p^{(i)}_j]$，相同位置压缩视觉条目后写入新观测。该步骤在固定记忆容量内保留较有辨识力的历史。
3. **CoT 反馈与长期检索。** 在子任务开始及执行过程中，用指令、当前观测与历史生成阶段推理。以目标筛选观测–动作记忆，再按 $\operatorname{TopK}_{j}\cos(e(o_t),e(o_j))$ 检索，由相似度加权影响动作决策。近期关键帧和既有样例分别提供当前进度与可用动作先验。

### Parse, Search, and Confirmation: Training-Free Aerial Vision-and-Dialog Navigation with Chain-of-Thought Reasoning and Structured Spatial Memory — CVPR 2026

**作者与发表。** Yu Qi、Hongyu Li、Shaofei Huang、Tianrui Hui、Yaxiong Wang、Lechao Cheng、Zhun Zhong、Si Liu、Meng Wang。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Qi_Parse_Search_and_Confirmation_Training-Free_Aerial_Vision-and-Dialog_Navigation_with_Chain-of-Thought_CVPR_2026_paper.html) · [arXiv](https://arxiv.org/abs/2607.11529) · [作者实现](https://github.com/QY6616/PSC-AVDN)

**核心数据集与指标。** ANDH 的对话子轨迹与 ANDH-Full 的完整轨迹，报告 SR、SPL、GP（到目标的距离改善）。表 1 的 ANDH val unseen 上 PSC-AVDN 为 SR 22.6%、SPL 17.8%。 [原文 §4、表 1](https://openaccess.thecvf.com/content/CVPR2026/html/Qi_Parse_Search_and_Confirmation_Training-Free_Aerial_Vision-and-Dialog_Navigation_with_Chain-of-Thought_CVPR_2026_paper.html)

**方法与模块数学解析。**

1. **Parse–Search–Confirmation 推理。** 依次由对话 $d_{\le t}$ 抽取目标、位置关系及语言线索，由当前多尺度影像和记忆提出候选目标区 $\hat B_t$，再以视觉与历史一致性确认候选并更新行动。可表示为 $\hat B_t=f_{\rm search}(f_{\rm parse}(d_{\le t}),o_t,M_t)$，随后由确认器对候选进行再判断，减少只凭单轮指令或单一视野造成的错配。
2. **结构化空间记忆。** 视觉记忆拼接历史图像裁剪、当前视野、轨迹和朝向，几何记忆把参考视图离散为语义网格 $R_t\in\mathcal C^{N\times N}$。每步用新观察刷新格子语义，供搜索和确认共用，降低长序列中的空间引用漂移。

## `outdoor_aerial_sim2real`：7. 室外、空中无人机与真机迁移 VLN (Outdoor, Aerial UAV & Sim2Real VLN)

**核心科学问题与数学抽象。** 大尺度地标在不同高度、视角和光照下会改变外观。$\mathcal S$ 含位姿及环境几何，观测空间 $\mathcal O$ 取决于视场、深度与传感噪声。高层将文本地标落到世界坐标的候选集合，规划 $\pi(a_t\mid o_t,I,\mathcal G_t)$；底层执行还须满足平台可达性和动力学。模拟与真机的观测及转移差异会改变闭环错误分布。

**研究生切入。** 具备地图、姿态计算或控制基础，可先做无人机仿真中的地标匹配和时序泛化。地面或空中真机验证需要采图、标定、里程计与平台控制。封闭园区等可控实景适合测光照、遮挡与尺度变化。

### LM-Nav: Robotic Navigation with Large Pre-Trained Models of Language, Vision, and Action — CoRL 2022（PMLR 论文集 2023）

**作者与发表。** Dhruv Shah、Blazej Osinski、Brian Ichter、Sergey Levine。会议在 2022 年举办，PMLR 引文年份为 2023。 [PMLR 论文集](https://proceedings.mlr.press/v205/shah23b.html) · [arXiv](https://arxiv.org/abs/2207.04429)

**核心数据集与指标。** 论文采用户外真机路线 EnvSmall-10、EnvLarge-10，报告 Net Success、行走效率、人工接管次数、规划成功率。表 1 两组 Net Success 均为 0.8，路线规划成功率分别为 0.9 和 0.8。已预先采集用于建图的场景图像。 [原文 §5、表 1–3](https://proceedings.mlr.press/v205/shah23b.html)

**方法与模块数学解析。**

1. **语言解析及地标 grounding。** GPT-3 把自由文本解析为按通过顺序排列的地标 $(\ell_1,\ldots,\ell_n)$。CLIP 将每个地标与图像节点比较，得到 $p(v\mid\ell_i)=\operatorname{softmax}_{v\in\mathcal V}\operatorname{CLIP}(v,\ell_i)$，保留多个可匹配节点供全局规划。
2. **视觉导航模型构图与执行。** 预采图像成为节点，视觉动作模型根据成对图像估计衔接代价 $D(v,w)$ 并提供局部导航动作。输出连接候选边与跟踪动作，使图边反映相机观测下的可执行性。
3. **带顺序约束的动态规划。** 以地标进度和图节点作状态，最大化 $\sum_{i=1}^n \operatorname{CLIP}(v_{t_i},\ell_i)-\alpha\sum_jD(v_j,v_{j+1})$，其中 $t_1<\cdots<t_n$。逐层松弛兼顾地标识别概率和路线代价，再按图运行局部策略。

### CityNavAgent: Aerial Vision-and-Language Navigation with Hierarchical Semantic Planning and Global Memory — ACL 2025

**作者与发表。** Weichen Zhang、Chen Gao、Shiquan Yu、Ruiying Peng、Baining Zhao、Qian Zhang、Jinqiang Cui、Xinlei Chen、Yong Li。 [ACL Anthology](https://aclanthology.org/2025.acl-long.1511/) · [arXiv](https://arxiv.org/abs/2505.05622)

**核心数据集与指标。** 以 AirVLN-S 和 AirVLN-E 评估 SR、SPL、OSR、SDTW、NE 中各表提供的指标。AirVLN-S val unseen 的表 1 报告 SR 11.7%、SPL 9.9%。该评测使用城市空中仿真，导航成功距离阈值为 20 m。 [原文 §5、表 1–2](https://aclanthology.org/2025.acl-long.1511/)

**方法与模块数学解析。**

1. **开放词汇感知与语义点云。** 输入全景图和深度，生成文本描述、开放词汇检测框与视觉特征。对每个语义区域用 $p_w=T_{wc}\,[D(u,v)K^{-1}(u,v,1)^\top;1]$ 形成带语义的点，便于在世界坐标下比对多视角观测。
2. **地标–对象–运动分层规划。** 指令先变成地标序列。给定下一个地标和当前观测，语言模型排序对象区域，输出优先区域再结合点云得到航点或动作。可写作 $g_t=f_{\rm motion}(f_{\rm object}(I,\ell_{k_t},o_t),P_t)$。远处地标不直接可达时，中间对象引导局部接近。
3. **全局记忆图。** 从历史任务轨迹合并节点、边、坐标与全景观测，形成可检索的 $\mathcal G_M=\bigcup_i\mathcal G_i$（带相近节点合并）。靠近已有图时，利用匹配地标的节点和连通关系辅助运动规划，缩小复访场景时的搜索范围。

### LookasideVLN: Direction-Aware Aerial Vision-and-Language Navigation — CVPR 2026

**作者与发表。** Yuwei Ning、Ganlong Zhao、Yipeng Qin、Si Liu、Yang Liu、Liang Lin、Guanbin Li。 [CVF 论文集](https://openaccess.thecvf.com/content/CVPR2026/html/Ning_LookasideVLN_Direction-Aware_Aerial_Vision-and-Language_Navigation_CVPR_2026_paper.html) · [arXiv](https://arxiv.org/abs/2604.17190)

**核心数据集与指标。** AerialVLN 与紧凑版本 AerialVLN-S，采用 SR、OSR、SDTW、NE，SR 用 20 m 阈值。AerialVLN val unseen 表 1 的 SR 为 6.4%、OSR 为 21.3%。其免训练协议为未见场景预渲染图像以建立地标知识库。 [原文 §4、表 1–2](https://openaccess.thecvf.com/content/CVPR2026/html/Ning_LookasideVLN_Direction-Aware_Aerial_Vision-and-Language_Navigation_CVPR_2026_paper.html)

**方法与模块数学解析。**

1. **Spatial Landmark Knowledge Base。** 输入场景图像与观测位置，用 VLM 识别地标并建立地标到候选位置的索引 $\ell\mapsto P(\ell)\subset\mathbb R^3$。同一名字对应多个候选，使后续能联合判别地标及方向歧义。
2. **Egocentric Lookaside Graph。** 依未访问地标顺序逐层构图，层节点为其候选位置。对连续候选 $p_{i-1},p_i,p_{i+1}$，按 $\operatorname{wrap}(\operatorname{az}(p_{i+1}-p_i)-\operatorname{az}(p_i-p_{i-1}))$ 建模到达中间点后的相对方向，并将候选图路径转成方向描述。这样可用多段相对转向筛掉同名但空间布局不符的路径。
3. **指令对齐与动作推理。** 将未完成指令片段、图路径描述与当前观察交给 VLM，先选路径 $\hat P_t=f_{
m VLM}(I_{
m remaining},\mathcal P_t,o_t)$，再以 $\hat P_t$ 和当前观察条件化选择六种离散动作之一。执行后重新总结进度，缓解固定路线在新观测出现时无法纠正的问题。

## 核验说明

- 核验日期为 **2026-12-11**。以正式论文集或 DOI 注册元数据核对发表状态，以 arXiv、作者项目和原文核对标题、作者、方法与实验。IEEE 条目可由 DOI 追溯，个别 IEEE 页面访问受限时采用 Crossref 或 OpenAlex 的出版记录并对读作者版。 [ETPNav · Crossref](https://api.crossref.org/works/10.1109/TPAMI.2024.3386695) · [宏动作闭环 RL · Crossref](https://api.crossref.org/works/10.1109/IROS61738.2026.11776448) · [StreamVLN · OpenAlex](https://api.openalex.org/works/https://doi.org/10.1109/icra57385.2026.11696190)
- 本报告选入的 21 篇均找到了正式发表依据。Google Scholar 检索遇到访问限制，未完成 Scholar 逐条核验。 [Google Scholar 检索入口](https://scholar.google.com/)
- 指标取自原文所列实验和划分。方法分析阅读原文的架构、方法及相关实验段落，数学符号使用报告的统一写法。复现实验时可由每条的原文链接回溯对应表格与实验条件。
