from pathlib import Path
import argparse
import sys
parser = argparse.ArgumentParser()
parser.add_argument("--output-name", default="论文初稿_中文.docx")
args = parser.parse_args()

sys.path.insert(0, str(Path(r"D:\Program_projects\m6Anet\work\segm6a\paper_build")))
from build_docx_common import ARTICLE_DIR, parse_bib, build_document

entries = parse_bib(ARTICLE_DIR.parent / "参考文献" / "references.bib")
blocks = []
blocks += [
    ("title", "ContextResidualMIL：一种用于纳米孔直接 RNA m6A 检测的上下文感知残差多示例学习框架", "初稿（作者与单位待补充）"),
    ("h1", "摘要"),
    ("p", """纳米孔直接 RNA 测序能够在转录组范围内检测 N6-甲基腺苷（m6A），但现有计算方法通常独立分类每条 read，再对 read 级得分进行聚合，没有显式建模同一位点 read 之间的相互作用。我们提出 ContextResidualMIL，它是多示例学习框架 m6Anet 的上下文感知残差扩展。ContextResidualMIL 保留与 m6Anet 兼容的 read 分支和 noisy-OR 聚合，并加入 motif 感知的 soft segmentation 分支、置换等变的 read-context Transformer、带门控的 attention pooling 与多统计量 read 摘要，以及一个在基础 site logit 之上预测残差修正的 calibration 模块。在 HCT116 测试集（17,559 个位点；734 个阳性）上，ContextResidualMIL 的 ensemble ROC AUC 为 0.9379、PR AUC 为 0.5306，而 m6Anet 分别为 0.9198 和 0.4833；配对 bootstrap 的 PR AUC 差值为 +0.0492（95% CI +0.0309 至 +0.0674；表2、图2）。去除 segmentation、read-context Transformer 或 consistency 项都会降低 ensemble PR AUC，且增益在不同 read coverage 分层中持续存在，校准指标也有所改善（表3、图3、图4）。在 HepG2 外部评估中，零样本性能接近随机水平，而小规模域内 pilot 使两个模型均有提升，说明跨细胞系泛化仍是关键挑战（图5）。这些结果将 ContextResidualMIL 定位为一种校准更优、上下文感知的 m6Anet 精化方法，而不是对 m6Anet 式 read 证据的替代。"""),
    ("keywords", "关键词：纳米孔直接 RNA 测序；m6A；多示例学习；read-context Transformer；校准；域泛化"),
    ("h1", "1 引言"),
    ("p", """N6-甲基腺苷（m6A）是真核生物信使 RNA 中最丰富的内部化学修饰之一，也是表观转录组的核心组成部分。m6A 由多亚基甲基转移酶复合物（writer）写入，由去甲基化酶（eraser）去除，并被 reader 蛋白识别，从而影响 RNA 加工、稳定性、定位和翻译 {c:dominissini2012topology,meyer2012comprehensive,zaccara2019reading,boulias2023biological}。因此，在单碱基分辨率上绘制 m6A 图谱，对于理解正常 RNA 生物学以及疾病相关调控程序都具有重要意义。基于抗体和化学辅助的图谱方法已经提供了参考甲基化组 {c:linder2015single,koh2019atlas,liu2023absolute,meyer2019dart,garcia2019deciphering}，但不同方法在分辨率、化学计量和试剂偏好方面各有局限。这些取舍促使研究者发展正交的计算方法，直接从天然 RNA 测序 read 中提取修饰信息。"""),
    ("p", """Oxford Nanopore 直接 RNA 测序提供了一条无需逆转录或 PCR 扩增即可读取天然 RNA 分子的途径 {c:garalde2018highly,workman2019nanopore}。由于 RNA 修饰会改变分子穿过纳米孔时记录的电流信号，修饰检测可以被建模为基于信号衍生 read 特征的监督学习问题。EpiNano 等早期方法利用了修饰 read 与未修饰 read 之间系统性的电流和碱基识别错误差异 {c:liu2019accurate}。xPore 和 Nanocompore 等比较方法将目标样本与匹配的对照或未修饰参考进行比较，无需位点级训练集即可检测差异修饰 {c:pratanwanich2021identification,leger2021rna}。Nanom6A 及相关工具进一步将这些思想扩展到 m6A 定量分析 {c:gao2021quantitative}。更近期的工作探索了深度学习、半监督学习、多修饰迁移和零样本预测 {c:teng2024detecting,yu2024m6atm,song2025multimodal}；独立基准测试也表明，不同工具在不同化学体系和数据集上的表现差异很大 {c:maestri2024benchmarking,zou2025comparative,luo2026systematic,cruciani2026newera}。"""),
    ("p", """m6Anet 是其中影响较大的一个形式化框架：它将每个位点看作由多条 read 组成的 bag，并使用多示例学习（multiple-instance learning, MIL）框架、read 级神经编码器和 noisy-OR 聚合进行训练 {c:hendra2022detection}。这种设计的吸引力在于，实验标签通常只在 site 级可得，而单条 read 是否被修饰是未知的。然而，m6Anet 在编码每条 read 后独立聚合 read 预测：最终 site 得分没有显式建模同一 bag 内 read 之间的相互作用，也没有对异常 read 降权，或利用三个电流位置上的 motif 相关位置证据。另一个开放问题是鲁棒性：大多数模型在单一细胞系上训练，并在同一分布内留出的位点上评估，而这些模型在细胞系、测序 run 和标签 assay 变化下的行为仍缺乏系统刻画。正交图谱方法提供了有价值的参考标签 {c:linder2015single,koh2019atlas,liu2023absolute,meyer2019dart,garcia2019deciphering}，但它们来自不同实验，也会引入自身噪声。SRAMP 和 DeepM6ASeq 等纯序列预测方法 {c:zhou2016sramp,zhang2018deepm6aseq} 无法利用 read 级电流特征，而比较式纳米孔方法需要严格匹配的对照 {c:pratanwanich2021identification,leger2021rna}。这些问题构成了本文的核心问题：能否在保留 m6Anet 兼容 read 证据的同时，通过建模 site bag 内的 read-read 上下文来改进 m6Anet；这种模型在外部域偏移下又表现如何？"""),
    ("p", """我们提出 ContextResidualMIL，它是 m6Anet MIL 框架的上下文感知残差扩展。该模型保留 m6Anet 兼容的 read 分支和 noisy-OR 聚合作为锚点，并从 motif 感知的 soft segmentation 分支和置换等变的 read-context Transformer 中学习 site 级残差修正。带门控的 attention pooling、多统计量 read 摘要和零初始化的 residual calibration head 使模型能够在不丢弃基础证据的前提下精化预测。本文的贡献有四方面。第一，我们提出一种上下文感知残差 MIL 架构，在引入 read-read 交互建模的同时保留 m6Anet 兼容的 read 证据（图1）。第二，我们整合 motif 感知的三位置 soft segmentation、read-context Transformer、带门控的 attention pooling 与多统计量摘要，以及随机 read view 之间的 consistency 正则 {c:vaswani2017attention,ilse2018attention,he2016deep,tarvainen2017mean}。第三，我们在五 seed 协议下与固定窗口 MLP/CNN MIL baseline 进行系统比较，并开展配对 bootstrap、单因素消融、coverage 分层分析和 Brier/ECE 校准分析（表2、表3，图2至图4）。第四，我们使用正交 miCLIP 衍生标签在 HepG2 上进行了明确的外部评估：零样本性能接近随机水平，而小规模域内 pilot 使两个模型均有提升，从而将域偏移识别为关键开放问题（图5）。"""),
]
blocks += [
    ("h1", "2 相关工作"),
    ("h2", "2.1 实验性 m6A 图谱"),
    ("p", """基于抗体的 miCLIP 及其变体使单核苷酸分辨率的 m6A 和 m6Am 图谱成为可能 {c:linder2015single}。m6ACE-seq、GLORI、DART-seq 和 MAZTER-seq 等非抗体依赖或定量方法减少了抗体相关偏差，并在部分场景中提供了化学计量估计 {c:koh2019atlas,liu2023absolute,meyer2019dart,garcia2019deciphering}。这些方法对于构建参考甲基化组至关重要，但它们是独立的湿实验 assay，未必适用于每种细胞类型、化学体系或临床样本。它们的标签在分辨率和噪声方面也存在差异，这直接影响其作为计算模型 ground truth 时的解释。"""),
    ("h2", "2.2 基于纳米孔的 m6A 检测"),
    ("p", """EpiNano 利用纳米孔电流和碱基识别错误特征的系统性差异检测 m6A {c:liu2019accurate}。xPore 和 Nanocompore 采用比较策略，相对于对照样本识别差异修饰 {c:pratanwanich2021identification,leger2021rna}；Nanom6A 则在植物木质部中分析 m6A {c:gao2021quantitative}。m6Anet 提出了仅需 site 级标签的监督 MIL 形式，并成为广泛使用的 baseline {c:hendra2022detection}。更近期的方法包括半监督学习（Xron）{c:teng2024detecting}、面向长读长 m6A 分析的深度学习（m6ATM）{c:yu2024m6atm}，以及面向未见表观转录组的多模态零样本预测（ExpressRM）{c:song2025multimodal}。基准研究比较了 m6A 及多修饰工具在不同数据集和 RNA002/RNA004 化学体系上的表现 {c:maestri2024benchmarking,zou2025comparative,luo2026systematic}，近期综述也总结了纳米孔碱基识别模型在 RNA 修饰检测中的快速发展 {c:cruciani2026newera}。与 m6Anet 不同，本文显式建模同一位点 read 之间的交互，并学习残差修正，而不是将每条 read 当作独立实例。与 xPore、Nanocompore 等比较方法不同 {c:pratanwanich2021identification,leger2021rna}，ContextResidualMIL 使用 site 级标签训练，推理时不需要匹配的未修饰对照。"""),
    ("h2", "2.3 序列预测方法"),
    ("p", """SRAMP 和 DeepM6ASeq 分别使用经典机器学习和深度学习，从序列衍生特征预测 m6A 位点 {c:zhou2016sramp,zhang2018deepm6aseq}。这类方法速度快，可应用于任何有参考序列的转录本，但它们不观察 read 级电流信号，因此无法区分同一基因组位点上的修饰与未修饰分子。ContextResidualMIL 作用于 read 级信号特征，与纯序列预测方法互补。"""),
    ("h2", "2.4 多示例学习、注意力与残差学习"),
    ("p", """当标签只在 bag 级可得而实例级标签缺失时，多示例学习提供了自然的建模范式 {c:carbonneau2018multiple}。基于注意力的 MIL 可以学习可解释的实例权重，已在计算病理学及相关领域得到广泛应用 {c:ilse2018attention}。Transformer 架构 {c:vaswani2017attention} 使每条 read token 能够关注同一 site bag 内的其他 read，而残差学习 {c:he2016deep} 为本文的加性 logit 修正提供了动机。我们使用带门控的 attention pooling 层和 residual calibration head，并借鉴 consistency regularization 的思想，在两个随机 read view 之间正则化预测 {c:tarvainen2017mean}。"""),
    ("h2", "2.5 校准与域泛化"),
    ("p", """现代神经网络往往校准不佳，Brier score 和 expected calibration error（ECE）是量化可靠性的标准工具 {c:guo2017calibration}。跨细胞系和跨 assay 评估本质上是一个域泛化问题 {c:zhou2022domain}；对于 m6A 检测，细胞系、测序 run、文库制备和标签来源的差异都可能造成分布偏移。因此，我们同时评估分布内性能和外部行为，而不是把单一留出集上的结果解释为泛化能力的证据。"""),
    ("h1", "3 方法"),
    ("h2", "3.1 概述"),
    ("p", """ContextResidualMIL 作用于一个包含最多 R = 20 条 read 的 site bag。每条 read 由 9 维特征向量 x_i ∈ R^9 表示（左、中、右三个电流位置，每个位置由均值、标准差和 dwell time 概括）以及一个三位置 motif 标识 k_i。site 标签 y ∈ {0,1} 已知，但单条 read 的修饰状态未知。模型通过将 m6Anet 兼容的基础分支与上下文感知的 read 表示、门控 attention pooling 和 residual calibration head 结合，输出 site 级概率 p̂（图1）。表1总结了本文使用的符号。"""),
    ("figure", "Figure_1_architecture.png", "图1 ContextResidualMIL 总体结构。一个包含 20 条直接 RNA read 的 site bag（每条 read 有 9 维归一化特征）分别进入 m6Anet 兼容的 read 分支和 motif 感知的三位置 soft segmentation 分支。两种表示进入置换等变的 read-context Transformer；带门控的 attention pooling 和多统计量 read 摘要与基础 site logit 一起输入 residual calibration MLP。最终 site logit 为基础 noisy-OR logit 加上残差 Δ。"),
    ("table", "表1 方法部分使用的符号说明。", ["符号", "含义"], [
        ["B = {(x_i, k_i)}_{i=1}^{R}", "包含 R 条 read 的 site bag"],
        ["x_i ∈ R^9", "第 i 条 read 的 9 维归一化电流特征"],
        ["k_i ∈ {1,...,66}^3", "三个位置上的 motif 标识"],
        ["y ∈ {0,1}", "site 级标签"],
        ["z_i^base", "基础分支的 read logit"],
        ["z^base", "noisy-OR 聚合后的基础 site logit"],
        ["α_{i,p}", "第 i 条 read 在位置 p 的 soft segmentation 权重"],
        ["z_i^seg", "segmentation 分支的 read logit"],
        ["t_i", "read-context token"],
        ["z_i^ctx", "context 分支的 read logit"],
        ["a_i", "第 i 条 read 的门控 attention 权重"],
        ["ψ(·)", "read logit 向量的排序统计摘要"],
        ["Δ", "site 级残差修正"],
        ["p̂", "最终 site 概率"],
        ["λ_seg, λ_cons, λ_reg", "损失权重"],
    ], 8.5, [5.0, 11.5]),
    ("h2", "3.2 m6Anet 兼容的 read 分支"),
    ("p", """基础分支遵循 m6Anet 的输入和 read 编码约定 {c:hendra2022detection}。一个可学习的 motif embedding 将中心位置的 motif 标识映射为 2 维向量；该向量与 9 维 read 特征拼接，经过两层多层感知机（隐藏单元数分别为 150 和 32，第一层后接 batch normalization，激活函数为 ReLU）。得到的 base read logit z_i^base 被转换为 read 概率 p_i^base = σ(z_i^base)，并通过 noisy-OR 聚合："""),
    ("eq", "p̂^base = 1 − ∏_{i=1}^{R} (1 − p_i^base),    z^base = logit(p̂^base)"),
    ("p", """基础分支同时提供 read 级证据表示和 site 级锚点。在最终配置中，该分支从随机初始化开始端到端训练，而不是从预训练的 m6Anet checkpoint 加载；residual calibration head 初始化为零，因此初始时最终 site logit 等于 z^base。我们把基础分支视为一种 m6Anet 兼容的架构先验，而不是冻结的预训练模型。"""),
    ("h2", "3.3 Motif 感知的三位置 soft segmentation"),
    ("p", """每条 read 在三个位置（左、中、右）包含电流统计量。对于位置 p ∈ {1,2,3}，我们将对应的 3 维特征向量与中心位置 k-mer 的 motif embedding 拼接，并用共享的位置编码器编码："""),
    ("eq", "h_{i,p} = MLP_pos([x_{i,p}; e_{k_i}]) + u_p"),
    ("p", """其中 e_{k_i} ∈ R^8，位置编码器包含两层 32 维 LayerNorm + GELU 网络，u_p 是可学习的位置 embedding。随后，位置打分经 softmax 得到三个位置上可解释的权重："""),
    ("eq", "α_{i,p} = exp(w_pos^T h_{i,p}) / Σ_{q=1}^{3} exp(w_pos^T h_{i,q}),    s_i = Σ_{p=1}^{3} α_{i,p} h_{i,p}"),
    ("p", """一个线性 head 将 s_i 映射为 segmentation read logit z_i^seg，并通过 noisy-OR 聚合为 segmentation site logit z^seg。segmentation 分支由权重 λ_seg = 0.1 的辅助 site 级二元交叉熵损失进行正则化。"""),
]
blocks += [
    ("h2", "3.4 Read-context Transformer"),
    ("p", """read-context Transformer 作用于一组 read token，并对 read 顺序保持置换等变。对于每条 read i，token 输入拼接了：归一化特征 x_i；bag 相对特征 x̃_i = (x_i − x̄) / σ_x；基础隐藏向量 h_i^base；基础 read logit z_i^base；bag 相对基础 logit；segmentation 表示 s_i、segmentation read logit z_i^seg 和位置权重 α_i（启用 segmentation 时）；以及展平的 motif embedding e_{k_i}。一个带 LayerNorm、GELU 和 dropout 的线性投影将该向量映射为 96 维 token。我们使用一层 Transformer encoder，包含四个 attention head、192 维前馈网络、GELU 激活、pre-normalisation 和 dropout 0.15 {c:vaswani2017attention}。context read logit 是基础 read logit 的残差更新："""),
    ("eq", "z_i^ctx = z_i^base + s · g_ctx(t̃_i)"),
    ("p", """其中 t̃_i 是第 i 条 read 的 Transformer 输出，g_ctx 是两层 head，s 是初始化为 1 的可学习标量。context read 概率经 noisy-OR 聚合得到 z^ctx。"""),
    ("h2", "3.5 门控 attention pooling、多统计量摘要与残差校准"),
    ("p", """为了在不假设 read 顺序的情况下概括整个 bag，我们在 read token 上计算门控 attention 权重："""),
    ("eq", "g_i = σ(W_g t̃_i),    e_i = w_a^T (LayerNorm(W_s t̃_i) ⊙ g_i),    a_i = exp(e_i) / Σ_{j=1}^{R} exp(e_j)"),
    ("p", """attention 加权后的 bag 表示为 b = Σ_i a_i t̃_i，并使用相同的打分 head 从 b 计算 attention site logit z^attn。与此同时，每个 read logit 向量 z 由如下置换不变统计向量概括："""),
    ("eq", "ψ(z) = [mean, std, max, min, q25, q50, q75, top1, top2, top3, top5, top10, topR, f>−2, f>−1, f>0, f>1]"),
    ("p", """其中 top_k 是最大的 k 个值的均值，f>t 是 logit 大于 t 的 read 比例。我们对 base、context 和 segmentation read logit 分别计算 ψ(·)。最终 site 特征向量拼接了 b；三个摘要向量；z^base、z^ctx、z^attn、z^seg；base 和 context site 概率；基础 read logit 的均值和标准差；以及展平的 motif embedding。一个 residual multilayer perceptron（128 和 64 个隐藏单元，LayerNorm、GELU 和 dropout）将该向量映射为标量残差 Δ。最终 site logit 和概率为："""),
    ("eq", "z = z^base + Δ,    p̂ = σ(z)"),
    ("p", """residual MLP 的最后一层线性层初始化为零，因此模型从基础分支的 site logit 出发，学习上下文相关的修正。我们还对 Δ 加入小的 L2 惩罚，以抑制不必要的残差偏移。"""),
    ("h2", "3.6 训练目标与实现"),
    ("p", """每个训练 batch 包含每个位点的两个独立采样的 20-read view。令 L_view 为所有 read view 上平均的二元交叉熵，L_ens 为平均 view 概率的 logit 的二元交叉熵。总目标为："""),
    ("eq", "L = 0.5 (L_view + L_ens) + λ_cons MSE(p̂^(1), p̂^(2)) + λ_seg L_seg + λ_reg ||Δ||_2^2"),
    ("p", """其中 p̂^(1) 和 p̂^(2) 是两个 view 的 site 概率，L_seg 是辅助 segmentation 损失，λ_cons = 0.05、λ_seg = 0.1、λ_reg = 10⁻⁴。我们使用 AdamW（学习率 10⁻³，weight decay 10⁻⁴）训练五个 epoch，batch size 为 512，采用 balanced sampling，并固定 20-read bag 大小。模型选择使用验证集 PR AUC，F1 最优阈值在验证集上于 0.05 到 0.95 的网格中选取。最终模型使用隐藏维度 96、一层四头 Transformer、dropout 0.15 和五个训练 seed（42–46）。附表A1总结了训练设置。"""),
]
blocks += [
    ("h1", "4 实验"),
    ("h2", "4.1 数据与预处理"),
    ("p", """主要训练和评估数据来自 SG-NEx HCT116 direct RNA 测序衍生的 HCT116 full labelled m6Anet 数据集 {c:hendra2022detection,chen2025systematic}。我们保留至少 20 条 read 的位点，并使用数据提供的 train/validation/test 划分：训练集 84,259 个位点（3,887 个阳性），验证集 21,433 个位点（969 个阳性），测试集 17,559 个位点（734 个阳性）。每个位点由最多 20 条 read 表示，并使用 9 维归一化 m6Anet 特征（3 个位置 × 均值、标准差和 dwell time），采用 m6Anet 的 normalization factors 进行归一化。"""),
    ("p", """外部评估使用 SG-NEx HepG2 direct RNA replicate 6 run 1 数据，并用 m6Anet 进行预处理 {c:chen2025systematic}。外部标签来自 m6A-Atlas 人类基础位点表 {c:tang2021m6aatlas,liang2024m6aatlas2}。我们将 hg19 坐标 liftOver 到 hg38，并使用 hg38 GTF 映射到转录本坐标；主要标签来源为 GSE121942 Control，这是一个 HepG2 miCLIP 实验 {c:huang2019histone}。在 n_reads ≥ 20 的条件下，共得到 686 个阳性 transcript-site 对。对于每个阳性位点，我们按中心 5-mer 和 read 数区间匹配 5 个阴性位点，得到包含 4,116 个位点的匹配外部评估集（686 个阳性、3,430 个阴性）。"""),
    ("p", """为了检验在有 HepG2 标签时模型是否能够从目标域学习，我们构建了一个转录本水平严格不相交的域内 pilot，并扩展为五个训练 seed（42–46）。该 pilot 包含 2,880 个训练位点（480 个阳性）、618 个验证位点（103 个阳性）和 618 个测试位点（103 个阳性），每个阳性位点对应五个匹配阴性。ContextResidualMIL 和 m6Anet 均在 seed 42–46 上分别训练十个 epoch，每个模型在五个独立 20-read view 上推理，并在三个评估 view seed（42、123 和 2024）上汇总 5-model × 5-view ensemble。由于测试集只有 103 个阳性，且 HepG2 同时改变了细胞系、测序 run 和标签 assay，我们将结果解释为系统但仍受样本量限制的泛化分析。"""),
    ("h2", "4.2 Baselines 与评估协议"),
    ("p", """我们将 ContextResidualMIL 与三个 baseline 比较。第一个是官方 m6Anet 实现（版本 1.1.1），使用 50 epoch 复现结果中的 avg_loss checkpoint {c:hendra2022detection}。第二和第三个是在相同 9 维 read 特征上训练的固定窗口 MIL baseline：一个隐藏层为 64 和 32 的多层感知机，以及一个包含两层卷积、平均池化和最大池化、线性 head 的一维 CNN。两个 baseline 都使用 noisy-OR 聚合 read 概率，并以与 ContextResidualMIL 相同的五个 seed、数据划分和评估 view 训练五个 epoch。它们用于将上下文感知建模的收益与更大或不同 read encoder 的收益区分开。"""),
    ("p", """对于五 seed 方法，我们训练 seed 42–46。每个 checkpoint 使用五个独立随机 20-read view 评估；ensemble 概率是五个 checkpoint × 五个 view 的平均。对于单模型指标，我们报告五个训练 seed 的均值 ± 标准差；对于 ensemble 指标，我们报告三个评估 view seed（42、123 和 2024）的均值 ± 标准差。m6Anet 参考模型只有一个模型和五个 view，并使用相同的三个 view seed 评估。阈值指标（precision、recall、F1、MCC）使用验证集选择的阈值。我们的主要终点是五模型五 view 的 ensemble PR AUC；同时报告单模型指标以展示训练 seed 的波动。我们报告 AUROC、average precision（PR AUC）、precision、recall、F1 和 MCC。对于主比较，我们使用 seed-42 ensemble 预测，在测试位点上进行 1,000 次配对 bootstrap 重采样，报告均值差、95% 百分位置信区间以及差值为正的重采样比例。"""),
    ("h2", "4.3 主结果"),
    ("p", """表2和图2给出了主要比较结果。ContextResidualMIL 在所有指标上都取得了最佳的 ensemble 性能。其 ensemble ROC AUC 为 0.9379 ± 0.0008，PR AUC 为 0.5306 ± 0.0022；m6Anet 分别为 0.9198 ± 0.0007 和 0.4833 ± 0.0040，对应 ROC AUC 绝对提升 0.0181、PR AUC 绝对提升 0.0473（PR AUC 相对提升约 9.8%）。Seed-42 ContextResidualMIL ensemble 与 m6Anet 参考之间的配对 bootstrap 差值：ROC AUC 为 +0.0178（95% CI +0.0129 至 +0.0237），PR AUC 为 +0.0492（95% CI +0.0309 至 +0.0674），且所有 bootstrap 重采样都支持 ContextResidualMIL（两个指标的 P 均为 1.000）。ContextResidualMIL 的 ensemble F1 和 MCC 分别为 0.5504 和 0.5315，m6Anet 为 0.5177 和 0.4963。固定窗口 MLP 和 CNN baseline 明显较弱（ensemble ROC AUC 0.8251 和 0.8385；ensemble PR AUC 0.3032 和 0.2935），说明这些增益不能简单归因于用任意神经网络替换 m6Anet 的 read encoder。附表A2给出了 precision 和 recall。作为参考，同一个 m6Anet avg_loss checkpoint 在原始单模型评估流程下取得 ROC AUC 0.9067 和 PR AUC 0.4701；表2中的 0.9198/0.4833 使用的是本文所有方法共用的 5-view、3-view-seed 协议。"""),
    ("table", "表2 HCT116 留出测试集（17,559 个位点；734 个阳性）上的主结果。表中给出单模型和五模型 ensemble 的 ROC AUC、PR AUC，以及验证集阈值下的 ensemble F1 和 MCC。数值为均值 ± 标准差。五 seed 方法的单模型列是五个训练 seed 的统计；m6Anet 单模型/ensemble 列以及所有 ensemble 列是三个评估 view seed 的统计。", ["方法", "单模型 ROC ↑", "单模型 PR ↑", "Ensemble ROC ↑", "Ensemble PR ↑", "Ensemble F1 ↑", "Ensemble MCC ↑"], [
        ["m6Anet", "0.9198 ± 0.0007", "0.4833 ± 0.0040", "0.9198 ± 0.0007", "0.4833 ± 0.0040", "0.5177 ± 0.0054", "0.4963 ± 0.0059"],
        ["固定窗口 MLP MIL", "0.8257 ± 0.0050", "0.3000 ± 0.0087", "0.8251 ± 0.0010", "0.3032 ± 0.0030", "0.3659 ± 0.0078", "0.3411 ± 0.0045"],
        ["固定窗口 CNN MIL", "0.8382 ± 0.0008", "0.2909 ± 0.0049", "0.8385 ± 0.0014", "0.2935 ± 0.0041", "0.3548 ± 0.0042", "0.3259 ± 0.0041"],
        ["ContextResidualMIL", "0.9300 ± 0.0022", "0.5123 ± 0.0061", "0.9379 ± 0.0008", "0.5306 ± 0.0022", "0.5504 ± 0.0127", "0.5315 ± 0.0124"],
    ], 8.0, [3.6, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5]),
    ("figure", "Figure_2_main_performance.png", "图2 HCT116 测试集上的主要性能比较。a，ROC 曲线；b，precision–recall 曲线，比较 m6Anet、固定窗口 MLP 和 CNN MIL baseline 以及 ContextResidualMIL。曲线展示 seed-42 ensemble；每个面板中标注 AUROC 和 average precision。c，验证集阈值下的 ensemble F1 和 MCC，数值为三个评估 view seed（42、123 和 2024）的均值 ± 标准差。b 中虚线表示正样本 prevalence（4.2%）。"),
]
blocks += [
    ("h2", "4.4 消融实验"),
    ("p", """为检验各组成部分对性能的贡献，我们每次移除一个组件，同时保持数据划分、训练预算、seed 和评估协议不变。表3和图3总结了结果。移除 segmentation 分支使 ensemble PR AUC 从 0.5306 降至 0.5240（Δ = −0.0066，95% bootstrap CI −0.0132 至 −0.0015，P = 0.008）。移除 read-context Transformer 使 ensemble PR AUC 降至 0.5237（Δ = −0.0069，95% CI −0.0163 至 −0.0012，P = 0.010）；移除 consistency 项使其降至 0.5283（Δ = −0.0023，95% CI −0.0042 至 −0.0011，P < 0.001）。三个置信区间均低于零，图3a 中三个评估 view seed 的配对差异也均为负。所有变体的最佳 checkpoint 都出现在 epoch ≤ 5（平均最佳 epoch 为 3.4）。这些结果表明，segmentation 和 read-context 建模是新增组件中贡献最大的两项，而 consistency 项提供了较小但稳定的正则化收益。"""),
    ("table", "表3 HCT116 测试集上的单因素消融实验。ΔEns PR 为变体与完整模型的 ensemble PR AUC 差值（变体 − 完整模型）。置信区间和 P(Δ>0) 来自 seed-42 ensemble 预测的 1,000 次配对 bootstrap 重采样。", ["变体", "单模型 ROC ↑", "单模型 PR ↑", "Ensemble ROC ↑", "Ensemble PR ↑", "ΔEns PR", "95% CI"], [
        ["ContextResidualMIL（完整）", "0.9300 ± 0.0022", "0.5123 ± 0.0061", "0.9379 ± 0.0008", "0.5306 ± 0.0022", "0.0000", "—"],
        ["w/o segmentation", "0.9291 ± 0.0027", "0.5083 ± 0.0073", "0.9362 ± 0.0008", "0.5240 ± 0.0042", "−0.0066", "[−0.0132, −0.0015]"],
        ["w/o Transformer", "0.9289 ± 0.0030", "0.5138 ± 0.0134", "0.9349 ± 0.0010", "0.5237 ± 0.0047", "−0.0069", "[−0.0163, −0.0012]"],
        ["w/o consistency", "0.9292 ± 0.0024", "0.5093 ± 0.0062", "0.9375 ± 0.0008", "0.5283 ± 0.0027", "−0.0023", "[−0.0042, −0.0011]"],
    ], 8.0, [4.0, 2.7, 2.7, 2.7, 2.7, 2.2, 3.0]),
    ("figure", "Figure_3_ablation.png", "图3 消融分析。a，三个评估 view seed 上每个消融模型与完整模型的 ensemble PR AUC 配对差值；每个点为一个 seed，竖线为均值。b，1,000 次配对 bootstrap 重采样得到的 ensemble PR AUC 均值差及 95% 置信区间。数值单位为 PR AUC 百分点（消融模型减完整模型）；虚线表示零。"),
    ("h2", "4.5 Coverage 分层性能与校准"),
    ("p", """由于不同位点的测序深度差异很大，我们按可用 read 数将测试集分为 20–49、50–99、100–199 和 200+ 四层。附表A3和图4显示，ContextResidualMIL 在每个 strain 中的 PR AUC 都高于 m6Anet（分别为 0.5594 vs 0.5163、0.5211 vs 0.4589、0.5553 vs 0.5019、0.5681 vs 0.5024），且在每个层中的 ROC AUC 也更高。因此，这些增益并不依赖于单一 coverage 区间；从仅有 20–49 条 read 的低覆盖位点到 200+ 条 read 的高覆盖位点都能观察到改进。"""),
    ("p", """我们还在 seed-42 ensemble 预测上使用 10 个等宽分箱评估概率校准。所有方法都存在过度自信，但 ContextResidualMIL 的 Brier score 和 ECE 最低（Brier 0.0717，ECE 0.1450），m6Anet 为 0.0813 / 0.1666，固定窗口 MLP 为 0.1292 / 0.2728，固定窗口 CNN 为 0.1310 / 0.2879。图4c 的 reliability diagram 显示两个模型在概率范围内都明显过度自信；ContextResidualMIL 相比 m6Anet 改善了整体 Brier score 和 ECE，但改善并非在所有分箱中都一致。校准结果应被解释为相对改善，而不是完美概率校准的证据。"""),
    ("figure", "Figure_4_coverage_calibration.png", "图4 Coverage 分层性能与校准。a，ROC AUC；b，PR AUC，比较 ContextResidualMIL 和 m6Anet 在不同 read coverage 层（20–49、50–99、100–199 和 200+ reads；分别包含 7,783、5,375、2,481 和 1,920 个位点）上的表现。点为 seed-42 ensemble，右侧数字为差值（ContextResidualMIL − m6Anet）；横轴已放大到图中所示范围。c，四种方法的 reliability diagram（10 个概率分箱）；虚线对角线表示完美校准。d，各方法 seed-42 ensemble 的 Brier score 和 expected calibration error（ECE）。"),
    ("h2", "4.6 HepG2 系统泛化分析"),
    ("p", """为检验模型在 HCT116 训练分布之外的行为，我们在 HepG2 外部匹配集和 HepG2 pilot 测试集上评估了 HCT116 训练的模型（图5、附表A4）。在完整的 HepG2 外部匹配集（4,116 个位点；686 个阳性）上，两个模型都接近随机水平：ContextResidualMIL 的 ROC AUC 为 0.5374 ± 0.0012，PR AUC 为 0.1808 ± 0.0009；m6Anet 为 0.5310 ± 0.0021 和 0.1807 ± 0.0007。配对 bootstrap 的 PR AUC 差值基本为零（95% CI −0.0050 至 +0.0064），ROC AUC 的小幅差值（+0.0064）也没有伴随 PR AUC 提升。在正样本 prevalence 为 16.7%、PR AUC 接近 prevalence baseline 的情况下，这些结果表明 HCT116 训练的模型无法在 HepG2 上提供可靠的零样本预测。"""),
    ("p", """为区分零样本域偏移与模型在新数据上的可学习性，我们在 HepG2 五 seed 域内 pilot 上重新训练并评估两个模型。在同一测试集（618 个位点；103 个阳性）上，HCT116 训练的零样本模型仍接近随机：ContextResidualMIL 的 ROC AUC 为 0.5540 ± 0.0091、PR AUC 为 0.1887 ± 0.0052，m6Anet 为 0.5324 ± 0.0007 和 0.1799 ± 0.0009。域内训练后，ContextResidualMIL 提升到 ROC AUC 0.6750 ± 0.0014、PR AUC 0.2910 ± 0.0062，F1 为 0.3737 ± 0.0060，MCC 为 0.2158 ± 0.0109；m6Anet 为 ROC AUC 0.5628 ± 0.0046、PR AUC 0.1967 ± 0.0049，F1 为 0.2964 ± 0.0030，MCC 为 0.0724 ± 0.0107。域内 ContextResidualMIL 相对 m6Anet 的 ensemble 增益为 ROC AUC +0.1122、PR AUC +0.0943；配对 bootstrap（首个 view seed，1,000 次）的 ΔPR 为 +0.1021（95% CI +0.0334 至 +0.1719），ΔROC 为 +0.1193（95% CI +0.0616 至 +0.1813）。ContextResidualMIL 的域内增益（相对自身零样本 ΔROC +0.1210、ΔPR +0.1023）也大于 m6Anet（+0.0304、+0.0168），并在四个 coverage 分层中均优于 m6Anet。m6Anet 的五个 seed 中有两个在固定预算内出现优化不稳定；即使仅保留验证集上收敛的三个 seed，其集成 ROC/PR 仍为 0.5552 / 0.1887，说明上述差异不能简单归因于基线训练失败。上述结果将 HepG2 从单一负结果转化为系统泛化分析：零样本失败主要反映细胞系、测序 run 与标签 assay 的组合域偏移；在目标域内，ContextResidualMIL 从有限 HepG2 数据中学习得更充分，但 618 个测试位点和 103 个阳性仍限制了结论的广度。"""),
    ("figure", "Figure_5_external_validation.png", "图5 HepG2 系统泛化分析。a，仅在 HCT116 上训练的 ContextResidualMIL 和 m6Anet 在 HepG2 外部匹配集（4,116 个位点；686 个阳性）上的 ROC 曲线；插图给出 AUROC 和 average precision。b，HepG2 五 seed pilot 测试集（618 个位点；103 个阳性）上零样本与域内 5-model × 5-view ensemble 的 ROC 曲线；颜色表示方法，线型表示零样本（虚线）或域内（实线）。c，ROC AUC；d，PR AUC，覆盖 HCT116 内部测试集、HepG2 外部匹配集、HepG2 pilot 零样本评估和 HepG2 pilot 五 seed 域内评估。柱状图为三个评估 view seed 的均值 ± 标准差；域内结果使用五个训练 seed × 五个 20-read view。"),
    ("h2", "4.7 证据总结"),
    ("p", """总体而言，分布内结果显示出稳定的收益：ContextResidualMIL 的 ROC AUC 和 PR AUC 均优于 m6Anet、固定窗口 MLP 和 CNN MIL baseline，且该改进在单因素消融、coverage 分层和配对 bootstrap 分析中均保持（表2、表3，图2至图4）。与此同时，HepG2 系统泛化分析表明，这种分布内优势不会自动迁移到零样本场景；但在目标域内经过五 seed 训练后，ContextResidualMIL 的增益明显大于 m6Anet。我们将这种组合视为本文的核心实证信息：上下文感知残差建模是在训练分布上对 m6Anet 的有益精化，但稳健的外部泛化仍需要额外数据、适应方法或验证。"""),
]
blocks += [
    ("h1", "5 讨论与局限性"),
    ("p", """本文的主要发现是，site bag 内的 read-read 上下文包含独立 read 打分无法捕捉的信息。ContextResidualMIL 通过基础分支保留 m6Anet 的 read 级证据，而 segmentation、Transformer 和 attention 层使模型能够重新加权 read 并修正 site logit。单因素消融支持这一解释：移除 segmentation 或 read-context Transformer 导致最大的 ensemble PR AUC 下降，而移除 consistency 项导致较小但稳定的下降。Coverage 分层结果显示，改进并不局限于 read 深度异常高的位点；校准分析显示，最终模型相对 m6Anet 改善了整体 Brier score 和 ECE，但仍然存在过度自信。这些发现与以下更广泛的认识一致：当 bag 级标签含噪且异质时，多示例模型可以从实例交互建模中获益 {c:carbonneau2018multiple,ilse2018attention}。"""),
    ("p", """同时，效应量在绝对值上较为温和：相对 m6Anet 的 ensemble ROC AUC 增益为 0.0181，PR AUC 增益为 0.0473。m6Anet 本身已经是强 baseline，因此本文的结果应被理解为：上下文感知残差建模提供了稳定但增量的改进，而不是取代 m6Anet 式 read 证据。校准分析也表明所有方法仍然过度自信，因此 Brier score 和 ECE 的改善是相对的，而不是绝对的 {c:guo2017calibration}。前瞻性实验验证、更大规模的外部队列和校准感知的训练目标都是自然的下一步。"""),
    ("p", """外部评估揭示了更根本的局限。HepG2 上的零样本性能接近随机；五 seed 域内分析虽然显示 ContextResidualMIL 能更好地适应目标域，但测试集只有 618 个位点和 103 个阳性。HepG2 评估还同时改变了多个因素：细胞系、测序 run 和标签 assay（miCLIP 衍生位点与训练所用 HCT116 标签不同）。因此，它衡量的是对组合域偏移的鲁棒性，而不是纯粹的跨化学体系效应 {c:zhou2022domain}。公共数据可用性是另一个限制：在我们的数据调查中，没有找到可直接兼容的 processed read-level m6Anet 特征数据来支持 RNA004、m6ACE-seq 或 miCLIP 的受控跨化学体系比较。近期基准和零样本研究也表明，跨化学体系和跨上下文评估仍是开放挑战 {c:song2025multimodal,zou2025comparative,luo2026systematic,cruciani2026newera}。"""),
    ("p", """我们总结四个局限性。第一，所有主要训练和测试结果都来自单一细胞系和单一数据划分；虽然五 seed 和 bootstrap 分析量化了训练与采样波动，但不能替代多队列验证。第二，模型作用于处理后的 9 维 m6Anet 风格特征，而不是原始电流信号或 eventalign 比对；原始信号模型可能捕捉到特征提取阶段丢失的信息。第三，训练信号是 site 级的，noisy-OR 池化假设只要至少一条 read 被修饰则该位点被修饰；标签噪声、可变剪接异构体或异质 read 群体可能违反这一假设。第四，HepG2 域内分析虽然已扩展到五个训练 seed，但测试集仍只有 618 个位点和 103 个阳性，且同时改变细胞系与标签 assay；我们也没有在大型匹配 processed 数据上进行受控跨化学体系实验。解决这些局限需要更大的多细胞系数据集、原始信号表示以及域适应或零样本策略 {c:song2025multimodal,zhou2022domain}。"""),
    ("h1", "6 结论"),
    ("p", """本文提出了 ContextResidualMIL，一种用于纳米孔直接 RNA m6A 检测的 m6Anet 上下文感知残差扩展。该模型保留 m6Anet 兼容的 read 分支和 noisy-OR 锚点，并加入 motif 感知 soft segmentation、read-context Transformer、带门控的 attention pooling 与多统计量摘要、consistency 正则以及 residual calibration head。在 HCT116 测试集上，ContextResidualMIL 相对 m6Anet 将 ensemble ROC AUC 从 0.9198 提升到 0.9379，将 ensemble PR AUC 从 0.4833 提升到 0.5306，配对 bootstrap 置信区间均不包含零，并且优于固定窗口 MLP 和 CNN MIL baseline。单因素消融将主要增益归因于 segmentation 和 read-context 建模，coverage 与校准分析显示在 read 深度分层中均有稳定改善。相比之下，HepG2 零样本评估接近随机水平；五 seed 域内分析显示 ContextResidualMIL 的目标域学习增益明显大于 m6Anet，但同时改变细胞系与标签 assay 的小规模外部设定仍是主要局限。这些结果将 ContextResidualMIL 定位为一种校准更优、上下文感知的 m6Anet 精化方法，并将跨细胞系和跨 assay 泛化确定为下一代纳米孔 m6A 检测器的关键挑战。"""),
    ("h1", "数据与代码可用性"),
    ("p", """HCT116 labelled 数据和 m6Anet 模型可从 m6Anet 项目和 SG-NEx 获取 {c:hendra2022detection,chen2025systematic}。HepG2 processed 数据来自 SG-NEx，外部标签来自 m6A-Atlas 和 GSE121942 {c:tang2021m6aatlas,liang2024m6aatlas2,huang2019histone}。分析代码、绘图脚本、源数据表和评估输出随本文提供。"""),
    ("h1", "致谢"),
    ("p", """感谢 m6Anet、SG-NEx 和 m6A-Atlas 的开发者公开提供数据、代码和资源。"""),
    ("refs",),
    ("h1", "附录"),
    ("h2", "附录A 评估细节"),
    ("p", """阈值选择：对于每个方法和每个 checkpoint 配置，我们在验证集上于 0.05 到 0.95 的 91 个阈值网格中最大化 F1 来选择分类阈值，然后将该阈值不作修改地用于测试集。主表和附表A2中的 precision、recall、F1 和 MCC 均使用这一流程。"""),
    ("p", """配对 bootstrap：对于配对比较，我们使用两个方法各自的 seed-42 ensemble 概率。我们在测试位点上有放回地抽取 1,000 次 bootstrap 样本，在每个样本上计算指标差值，并报告均值差、作为 95% 置信区间的第 2.5 和第 97.5 百分位数，以及差值为正的重采样比例。ContextResidualMIL 与 m6Anet 的比较以及每个消融与完整模型的比较均使用同一流程。"""),
    ("p", """Coverage 与校准：coverage 分层按每个位点可用 read 数定义，分为 20–49、50–99、100–199 和 200+ 四层；coverage 指标由 seed-42 ensemble 概率计算。校准在相同预测上使用 10 个等宽概率分箱评估。对于第 b 个分箱（包含 n_b 个位点、平均预测概率 p̄_b、观测阳性比例 f_b），expected calibration error 为 ECE = Σ_{b=1}^{10} (n_b / N) |p̄_b − f_b|，Brier score 为预测概率与标签之间的均方误差。图4中的校准曲线和 Brier/ECE 数值描述的是 seed-42 ensemble 点估计，而不是多个训练 seed 的平均。"""),
    ("p", """外部队列与 pilot：对于 HepG2 外部验证，m6A-Atlas 人类基础位点从 hg19 liftOver 到 hg38，并使用 hg38 GTF 映射到转录本坐标。GSE121942 Control（HepG2 miCLIP）作为主要阳性标签来源 {c:huang2019histone}。每个阳性位点按中心 5-mer 和 read 数区间匹配 5 个阴性位点，得到 4,116 个匹配位点（686 个阳性、3,430 个阴性）。Pilot 使用转录本水平严格不相交的 train/validation/test 划分，包含 2,880 个训练位点、618 个验证位点和 618 个测试位点（分别有 480、103 和 103 个阳性）。ContextResidualMIL 和 m6Anet 均使用 seed 42–46 分别训练十个 epoch；ContextResidualMIL 使用最终配置，m6Anet 使用与官方实现等价的 cached m6Anet 训练流程和 ImbalanceOverSampler。五个 seed × 五个 20-read view 的 ensemble 在三个评估 view seed 上汇总。测试集仍只有 103 个阳性，且 HepG2 同时改变细胞系与标签 assay，因此解释保持谨慎。"""),
    ("p", """m6Anet 参考：官方 m6Anet 1.1.1 复现训练 50 个 epoch，并使用 avg_loss checkpoint。在原始单模型评估协议下，其 ROC AUC 为 0.9067，PR AUC 为 0.4701。在本文所有方法共用的 5-view、3-view-seed 协议下，同一 checkpoint 的 ROC AUC 为 0.9198 ± 0.0007，PR AUC 为 0.4833 ± 0.0040（表2）。主比较使用后者。"""),
    ("h2", "附录B 补充表格"),
    ("table", "表A1 五 seed 方法的训练和评估设置。三种方法使用相同的 HCT116 train/validation/test 划分、每个位点 20 条 read 以及 seed 42–46。m6Anet 参考使用官方 1.1.1 的 50 epoch avg_loss checkpoint，并在共同协议下评估。", ["方法", "优化器", "学习率", "Weight decay", "Batch size", "Epochs", "Seeds"], [
        ["ContextResidualMIL", "AdamW", "10⁻³", "10⁻⁴", "512", "5", "42–46"],
        ["固定窗口 MLP MIL", "AdamW", "10⁻³", "10⁻⁴", "256", "5", "42–46"],
        ["固定窗口 CNN MIL", "AdamW", "5×10⁻⁴", "10⁻⁴", "256", "5", "42–46"],
        ["m6Anet（官方）", "官方 1.1.1 训练", "—", "—", "—", "50", "1 个模型"],
    ], 8.0, [3.5, 3.0, 2.0, 2.3, 1.8, 1.5, 2.4]),
    ("table", "表A2 HCT116 测试集上的 ensemble 阈值指标。数值为三个评估 view seed（42、123 和 2024）在验证集阈值下的均值 ± 标准差。", ["方法", "Precision ↑", "Recall ↑", "F1 ↑", "MCC ↑"], [
        ["m6Anet", "0.5054 ± 0.0157", "0.5309 ± 0.0097", "0.5177 ± 0.0054", "0.4963 ± 0.0059"],
        ["固定窗口 MLP MIL", "0.3874 ± 0.0265", "0.3497 ± 0.0341", "0.3659 ± 0.0078", "0.3411 ± 0.0045"],
        ["固定窗口 CNN MIL", "0.3439 ± 0.0034", "0.3665 ± 0.0098", "0.3548 ± 0.0042", "0.3259 ± 0.0041"],
        ["ContextResidualMIL", "0.5584 ± 0.0116", "0.5441 ± 0.0366", "0.5504 ± 0.0127", "0.5315 ± 0.0124"],
    ], 8.5, [4.0, 3.2, 3.2, 3.2, 3.2]),
    ("table", "表A3 HCT116 测试集上 ContextResidualMIL 与 m6Anet 的 coverage 分层性能。数值由 seed-42 ensemble 预测计算。", ["Coverage", "位点数", "阳性数", "Final ROC ↑", "Final PR ↑", "m6Anet ROC ↑", "m6Anet PR ↑"], [
        ["20–49", "7,783", "328", "0.9523", "0.5594", "0.9380", "0.5163"],
        ["50–99", "5,375", "193", "0.9346", "0.5211", "0.9117", "0.4589"],
        ["100–199", "2,481", "146", "0.9297", "0.5553", "0.9076", "0.5019"],
        ["200+", "1,920", "67", "0.9023", "0.5681", "0.8852", "0.5024"],
    ], 8.5, [2.0, 2.2, 2.0, 2.8, 2.8, 2.8, 2.8]),
    ("table", "表A4 内部与外部评估设置汇总。数值为三个评估 view seed（42、123 和 2024）的均值 ± 标准差；HepG2 域内结果为五个训练 seed × 五个 20-read view 的集成。", ["设置", "Final ROC ↑", "Final PR ↑", "m6Anet ROC ↑", "m6Anet PR ↑"], [
        ["HCT116 内部", "0.9379 ± 0.0008", "0.5306 ± 0.0022", "0.9198 ± 0.0007", "0.4833 ± 0.0040"],
        ["HepG2 外部全量，零样本", "0.5374 ± 0.0012", "0.1808 ± 0.0009", "0.5310 ± 0.0021", "0.1807 ± 0.0007"],
        ["HepG2 5-seed pilot，零样本", "0.5540 ± 0.0091", "0.1887 ± 0.0052", "0.5324 ± 0.0007", "0.1799 ± 0.0009"],
        ["HepG2 5-seed pilot，域内", "0.6750 ± 0.0014", "0.2910 ± 0.0062", "0.5628 ± 0.0046", "0.1967 ± 0.0049"],
    ], 8.5, [4.2, 3.1, 3.1, 3.1, 3.1]),
]

out_path = ARTICLE_DIR / args.output_name
cite_map, all_order = build_document(blocks, out_path, entries, lang="zh")
print("wrote", out_path)
print("cited keys", len(cite_map), "all refs", len(all_order))
