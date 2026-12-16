# YOLO-DSF 项目基准（截至2026-11-15）

这是本次skill升级的案例依据，**不是结果数据库**。后续用户确认的新表、新图和新数据优先。不要把此文件里的固定数值当成跨版本自动纠错源；本轮不重审或改动论文实验数据。

## 当前文件与角色

相对于项目根目录：

- `paper/main.tex`：英文全部正文的唯一活动入口；`sections/`旧拆分不参与本稿写作。
- `paper/references.bib`：参考文献；实际引用数量以编译PDF为准。
- `paper/Chinese-reading-draft.md`：中文阅读稿，不另行排中文PDF。
- `paper/figures/Image2-prompts.md`：四幅方法图提示词与视觉来源；最终实际图片优先于旧提示词。
- `paper/research/related-work-20261115/`：最近一次文献核验及组织总结。
- `paper/build/YOLO-DSF-v1.1.pdf`：此次命名规范化后的现有Overleaf编译PDF副本，不是重新编译。

论文v1.1与skill v2.0独立计数。未来发布按 [release-workflow.md](release-workflow.md)维护。

## 问题—机制—图的联动

| 顺序 | 表征问题 | 论文名称 | 作者内部代码/来源映射 | 机制与图文检查 |
|---|---|---|---|---|
| 1 | local-detail attenuation | Local-Detail Gated Enhancement (LDGE) | GBC / SCSegamba | 细尺度局部瓶颈、乘法门控与残差；Fig.2串行/并行分支，瓶颈展开是解释框。 |
| 2 | spatial–frequency evidence imbalance | Spatial–Frequency Residual Enhancement (SFRE) | EBlock / DarkIR | 中尺度先空间处理再幅度调制，原相位复用；Fig.3左空间、右频率及底部外部残差。 |
| 3 | channel-descriptor compression | Multi-Statistic Frequency Channel Attention (MSFCA) | MultiFrequencyChannelAttention / MADGNet | 粗尺度16频率响应，三类统计各跨频率平均后共享映射；Fig.4统计顺序与共享参数。 |

总体图Fig.1表示融合块之后的增强，增强后的细/中尺度输出继续进入后续融合，不画成仅供预测的独立旁路。LDGE细尺度输入/输出为256×80×80；不能与骨干B3的512通道混为一谈。SFRE的512×40×40实数输入对应频谱512×40×21。通道数主要用于图/代码核验，不在Method反复罗列。若图或实现改动，这些案例值也需复核。

统一残差是 `X + α[T(X)−X]`，强度0.75/0.50/1.00。LDGE内部已经含输入残差，不能再写成 `X + αT(X)`。这些为本稿事实，不是未来论文默认配置。

## 当前章节与展示范围

- Abstract：任务与困难 → We propose → 三点行内机制 → 协同 → 主要结果。
- Introduction：三个具名问题正体行内编号；三条贡献全部We开头。
- Related Work：4小节、每节2段、每段多篇文献，当前已引用33条；不以引用数量作为质量门槛。
- Method：无标题前言 + 总体架构 + LDGE + SFRE + MSFCA，四图。
- Experiments：数据统一协议、指标/测速、定量对比、组合消融、精度—开销；实际定性图在对应分析中讨论，不新增不存在的实验。
- Conclusion：已支持的发现及具体讨论/未来工作。

Table I为单列合并设置。Table II当前显示8个检测器：YOLOv5-L、YOLOv7、YOLOv8-M、RT-DETR-L、YOLOv12-L、YOLOv13-L、YOLO26-L、YOLO-DSF；YOLO11与fine-tuned别名不在当前表中。Table III显示baseline、LDGE+SFRE、LDGE+MSFCA、SFRE+MSFCA、完整模型5组。保留原始全量记录，不把展示五组说成完整八组。

本次参考稿按用户确认统一训练与测速协议叙述。不要恢复早期“历史横向分组”“100轮新实验计划”或旧MD数据。当前设置为640输入、训练batch12、seed42、FP32、最多300轮、patience40；测速为RTX4090、batch1、100次预热、3×1000次前向。这些是参考稿状态，不授权启动或修改训练。

作为复查示例，主表中Ours的mAP50/mAP50:95为87.83/74.88，相对baseline85.68/73.74的差值为+2.15/+1.14个百分点；消融中LDGE+MSFCA的mAP50:95为75.00，高于完整模型74.88，完整模型并非每列最佳。该例教会“以列核对主张”，不永久固定未来结果。

## 图表与排版基准

四张方法图之外，当前实验有定性图、双面板精度—延迟图、四面板组件成本图。Python实验图使用Times New Roman；不把未安装字体的静默回退当作完成。方法图沿用批准配色和字体，不因实验图字体要求擅自重绘。

上一轮已确认PDF为10页：Fig.1–4在第3–6页顶部，Fig.5与Table II第7页，Fig.6与Table III第8页，Fig.7第9页。这是一次核验结果，不是强制页码模板；新文字使分页变化时应重新检查，禁止用强制换页维持数字。

## 继承范围

将本稿的表达方法用于后续论文：研究问题中心、简洁摘要分点、贡献平行句、多论文综合、问题先行的方法叙述、图表证据驱动、版本化交付。不要继承其具体数据、实验数量、固定模块和“恰好三点”的技术假设；不同论文的结构按实际机制与用户偏好调整。
