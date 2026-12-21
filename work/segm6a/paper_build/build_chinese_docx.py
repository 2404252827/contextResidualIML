from pathlib import Path
import argparse
import re
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--output-name", default="ContextResidualMIL_Manuscript_CN.docx")
args = parser.parse_args()

sys.path.insert(0, str(Path(r"D:\Program_projects\m6Anet\work\segm6a\paper_build")))
from build_docx_common import ARTICLE_DIR, parse_bib, build_document

entries = parse_bib(ARTICLE_DIR.parent / "参考文献" / "references.bib")
blocks = []

# Plain-text math tokens in the manuscript are normalized to $...$ LaTeX and
# rendered as native Word OMML equations by build_docx_common.add_rich_text.
MATH_MAP = {
    "b = Σ_i a_i t̃_i": r"b = \sum_i a_i \tilde{t}_i",
    "ECE = Σ_{b=1}^{10} (n_b / N) |p̄_b − f_b|": r"\mathrm{ECE} = \sum_{b=1}^{10} (n_b / N) |\bar{p}_b - f_b|",
    "x_i ∈ R^9": r"x_i \in R^9",
    "y ∈ {0,1}": r"y \in \{0,1\}",
    "R = 20": r"R = 20",
    "x_i^center": r"x_i^{\mathrm{center}}",
    "x_i^left": r"x_i^{\mathrm{left}}",
    "x_i^right": r"x_i^{\mathrm{right}}",
    "p_i^base": r"p_i^{\mathrm{base}}",
    "p̂^base": r"\hat{p}^{\mathrm{base}}",
    "p̂^(1)": r"\hat{p}^{(1)}",
    "p̂^(2)": r"\hat{p}^{(2)}",
    "z_i^base": r"z_i^{\mathrm{base}}",
    "z^base": r"z^{\mathrm{base}}",
    "z_i^seg": r"z_i^{\mathrm{seg}}",
    "z^seg": r"z^{\mathrm{seg}}",
    "z_i^ctx": r"z_i^{\mathrm{ctx}}",
    "z^ctx": r"z^{\mathrm{ctx}}",
    "z^attn": r"z^{\mathrm{attn}}",
    "h_i^base": r"h_i^{\mathrm{base}}",
    "h_{i,p}": r"h_{i,p}",
    "h_{i,q}": r"h_{i,q}",
    "x_{i,p}": r"x_{i,p}",
    "α_{i,p}": r"\alpha_{i,p}",
    "α_i": r"\alpha_i",
    "e_{k_i}": r"e_{k_i}",
    "w_pos^T": r"w_{\mathrm{pos}}^{T}",
    "W_g": r"W_g",
    "W_s": r"W_s",
    "w_a^T": r"w_a^{T}",
    "g_ctx(t̃_i)": r"g_{\mathrm{ctx}}(\tilde{t}_i)",
    "g_ctx": r"g_{\mathrm{ctx}}",
    "t̃_i": r"\tilde{t}_i",
    "u_p": r"u_p",
    "s_i": r"s_i",
    "g_i": r"g_i",
    "e_i": r"e_i",
    "e_j": r"e_j",
    "a_i": r"a_i",
    "top_k": r"\mathrm{top}_k",
    "L_view": r"\mathcal{L}_{\mathrm{view}}",
    "L_ens": r"\mathcal{L}_{\mathrm{ens}}",
    "L_seg": r"\mathcal{L}_{\mathrm{seg}}",
    "λ_seg": r"\lambda_{\mathrm{seg}}",
    "λ_cons": r"\lambda_{\mathrm{cons}}",
    "λ_reg": r"\lambda_{\mathrm{reg}}",
    "||Δ||_2^2": r"\|\Delta\|_2^2",
    "p̂": r"\hat{p}",
    "x_i": r"x_i",
    "c_i": r"c_i",
    "k_i": r"k_i",
    "t_i": r"t_i",
    "R^9": r"R^9",
    "R^8": r"R^8",
    "ψ(·)": r"\psi(\cdot)",
    "n_b": r"n_b",
    "p̄_b": r"\bar{p}_b",
    "f_b": r"f_b",
}
_MATH_KEYS = sorted(MATH_MAP, key=len, reverse=True)
_MATH_RE = re.compile("|".join(re.escape(k) for k in _MATH_KEYS))


def _replace_plain_math(segment: str) -> str:
    return _MATH_RE.sub(lambda m: "$" + MATH_MAP[m.group(0)] + "$", segment)


def normalize_math_text(text: str) -> str:
    parts = re.split(r"(\$[^$]+\$)", str(text))
    out = []
    for part in parts:
        if len(part) >= 2 and part.startswith("$") and part.endswith("$"):
            out.append(part)
        else:
            out.append(_replace_plain_math(part))
    return "".join(out)


blocks += [
    ("title", "ContextResidualMIL：面向纳米孔直接 RNA m6A 检测的 m6Anet 上下文感知残差扩展", "李响^{a}，徐德荣^{a,*}\n^{a} 南昌大学，江西省南昌市红谷滩区学府大道999号，330031，中国\n李响：ncu_lixiang@163.com；ORCID：0009-0007-5283-0857\n*通讯作者：徐德荣（电子邮箱待补充）"),
    ("h1", "摘要"),
    ("p", """纳米孔直接 RNA 测序能够在天然 RNA 上检测 N6-甲基腺苷（m6A），但现有监督方法通常先独立编码每条 read，再对 read 级得分做 noisy-OR 聚合；这一范式没有显式利用同一位点内 read 之间的上下文，也缺少对模型在域偏移和推理期扰动下行为的系统评估。本文提出 ContextResidualMIL，它是 m6Anet 多示例学习框架的上下文感知残差扩展。模型保留 m6Anet 兼容的 read 分支和 noisy-OR 锚点，并加入 9 维位置对比特征、motif 感知的三位置 soft segmentation、置换等变的 read-context Transformer、门控 attention pooling、多统计量 read 摘要以及以基础 site logit 为锚点的残差校准模块；consistency 仅作为辅助训练正则。HCT116 留出测试集（17,559 个位点；734 个阳性）上，ContextResidualMIL 的五模型 × 五 view ensemble 取得 ROC AUC 0.9390 ± 0.0010、PR AUC 0.5369 ± 0.0022，高于 m6Anet 的 0.9198 ± 0.0007 / 0.4833 ± 0.0040 和参数匹配宽 MLP 的 0.8627 ± 0.0018 / 0.3437 ± 0.0036；seed-42 配对 bootstrap 的 ΔPR 为 +0.0547（95% CI +0.0382 至 +0.0719），ΔROC 为 +0.0187（95% CI +0.0132 至 +0.0243）。单因素消融显示，移除 read-context Transformer 使 ensemble PR AUC 变化为 −0.0079（95% CI −0.0158 至 −0.0016），移除 segmentation 的变化为 −0.0064（95% CI −0.0130 至 +0.0004），移除 consistency 的变化接近零；因此主要证据支持 Transformer 与 segmentation 的方向性贡献，而不支持把 consistency 视为性能模块。在 HepG2 外部评估中，HCT116 训练模型零样本性能接近随机水平；使用五个 HepG2 训练 seed 后，ContextResidualMIL 的域内 ROC/PR 为 0.6768 / 0.3141，高于 m6Anet 的 0.5628 / 0.1967，但 HepG2 同时改变细胞系、测序 run 和标签 assay，不能视为纯跨 chemistry 验证。推理期扰动分析进一步显示，ContextResidualMIL 在 read 数降至 5、50% flank dropout 与 σ ≤ 0.20 的归一化特征噪声下均保持最高绝对性能。总体而言，ContextResidualMIL 是对 m6Anet 证据的校准更优、上下文感知的残差精化，而非替代；其外部泛化与跨 chemistry 可靠性仍需独立数据验证。"""),
    ("keywords", "关键词：纳米孔直接 RNA 测序；m6A；多示例学习；read-context Transformer；校准；域泛化与鲁棒性"),
    ("h1", "1 引言"),
    ("p", """N6-甲基腺苷（m6A）是真核生物信使 RNA 中最丰富的内部化学修饰之一。它由多亚基甲基转移酶复合物（writer）写入，由去甲基化酶（eraser）去除，并被 reader 蛋白识别，从而参与 RNA 加工、稳定性、定位和翻译调控 {c:dominissini2012topology,meyer2012comprehensive,zaccara2019reading,boulias2023biological}。单碱基分辨率图谱是理解这些功能的实验基础；基于抗体和化学辅助的图谱方法已经提供了参考甲基化组 {c:linder2015single,koh2019atlas,liu2023absolute,meyer2019dart,garcia2019deciphering}，但不同 assay 在分辨率、化学计量、试剂偏好和标签噪声上存在差异。这些差异要求计算模型不仅要在同一分布内取得高排名性能，还要在独立数据和扰动条件下接受检验。"""),
    ("p", """Oxford Nanopore 直接 RNA 测序无需逆转录或 PCR 扩增即可读取天然 RNA 分子 {c:garalde2018highly,workman2019nanopore}；RNA 修饰会改变分子通过纳米孔时的电流信号，因此修饰检测可以表述为基于信号衍生 read 特征的监督学习问题。EpiNano 利用修饰 read 与未修饰 read 在电流和碱基识别错误上的系统性差异 {c:liu2019accurate}；xPore 与 Nanocompore 通过目标样本和匹配对照的比较检测差异修饰 {c:pratanwanich2021identification,leger2021rna}；Nanom6A 进一步将纳米孔信号用于植物 m6A 定量 {c:gao2021quantitative}。更近期的工作扩展到半监督学习、长读长深度模型和零样本预测 {c:teng2024detecting,yu2024m6atm,song2025multimodal}，独立基准也表明不同工具在不同数据集和 RNA002/RNA004 化学体系上的表现差异较大 {c:maestri2024benchmarking,zou2025comparative,luo2026systematic,cruciani2026newera}。"""),
    ("p", """m6Anet 是其中影响较大的监督框架：它将每个位点视为由多条 read 组成的 bag，只使用 site 级标签训练 read 编码器和 noisy-OR 聚合 {c:hendra2022detection}。这一形式化适合实验上只在 site 级获得标签的场景，但其 read 编码器独立处理每条 read：site 得分没有显式建模同一 bag 内 read 之间的相互作用，也没有利用三个电流位置之间的 motif 相关位置对比。纯序列预测方法 {c:zhou2016sramp,zhang2018deepm6aseq} 不使用 read 级电流特征，比较式纳米孔方法 {c:pratanwanich2021identification,leger2021rna} 需要严格匹配的对照，因此都不能直接替代这一 MIL 设定。本文围绕两个问题展开：能否在保留 m6Anet 兼容 read 证据的同时，通过建模 site bag 内的 read 上下文获得稳定的增量改进；这种改进在外部域偏移和推理期扰动下是否仍然成立。"""),
    ("p", """本文提出 ContextResidualMIL，并在冻结的最终配置下进行系统评估。第一，模型层面，保留 m6Anet 兼容的 read 分支和 noisy-OR 聚合作为锚点，并加入 9 维位置对比特征、motif 感知的 soft segmentation、置换等变的 read-context Transformer、门控 attention pooling、多统计量 read 摘要和残差校准；consistency 仅作为辅助训练正则。第二，评估层面，在统一的五 seed 协议下与 m6Anet、固定窗口 MLP/CNN 和参数匹配 wide MLP 比较，并报告配对 bootstrap、单因素消融、coverage 分层、Brier/ECE 校准、机制控制和推理期鲁棒性 {c:vaswani2017attention,ilse2018attention,he2016deep,tarvainen2017mean}。第三，泛化层面，在 HepG2 外部匹配集上评估零样本行为，并用五个 HepG2 训练 seed 分析域内可学习性，同时补充 natural-prevalence 敏感性和组合域偏移边界。第四，主要发现是：ContextResidualMIL 在 HCT116 上取得稳定的 ensemble 增益，但消融证据主要支持 read-context Transformer，segmentation 的贡献是方向性且边界性的，consistency 没有可测量的 ensemble PR 收益；HepG2 零样本迁移不可靠，而域内训练显示出可学习性；模型在低 read 数和 flank 缺失下保持最高绝对性能，但在极端扰动下相对降幅并非总小于 m6Anet。"""),
]

blocks += [
    ("h1", "2 相关工作"),
    ("h2", "2.1 实验性 m6A 图谱"),
    ("p", """基于抗体的 miCLIP 及其变体使单核苷酸分辨率的 m6A 和 m6Am 图谱成为可能 {c:linder2015single}。m6ACE-seq、GLORI、DART-seq 和 MAZTER-seq 等非抗体依赖或定量方法减少了抗体相关偏差，并在部分场景中提供了化学计量估计 {c:koh2019atlas,liu2023absolute,meyer2019dart,garcia2019deciphering}。这些方法为构建参考甲基化组提供了基础，但它们属于独立的湿实验 assay，未必适用于每种细胞类型、化学体系和临床样本；不同方法在分辨率和标签噪声上的差异也会直接影响其作为计算模型 ground truth 时的解释。"""),
    ("h2", "2.2 基于纳米孔的 m6A 检测"),
    ("p", """EpiNano 利用纳米孔电流和碱基识别错误特征的系统性差异检测 m6A {c:liu2019accurate}；xPore 和 Nanocompore 采用比较策略，相对于对照样本识别差异修饰 {c:pratanwanich2021identification,leger2021rna}；Nanom6A 则在植物木质部中分析 m6A {c:gao2021quantitative}。m6Anet 提出了仅需 site 级标签的监督 MIL 形式，并成为广泛使用的 baseline {c:hendra2022detection}。更近期的方法包括半监督学习（Xron）{c:teng2024detecting}、面向长读长 m6A 分析的深度学习（m6ATM）{c:yu2024m6atm}，以及面向未见表观转录组的多模态零样本预测（ExpressRM）{c:song2025multimodal}。基准研究比较了 m6A 及多修饰工具在不同数据集和 RNA002/RNA004 化学体系上的表现 {c:maestri2024benchmarking,zou2025comparative,luo2026systematic}，近期综述也总结了纳米孔碱基识别模型在 RNA 修饰检测中的快速发展 {c:cruciani2026newera}。与 m6Anet 不同，本文显式建模同一位点 read 之间的交互，并学习残差修正，而不是将每条 read 当作独立实例；与 xPore、Nanocompore 等比较方法不同 {c:pratanwanich2021identification,leger2021rna}，ContextResidualMIL 使用 site 级标签训练，推理时不需要匹配的未修饰对照。"""),
    ("h2", "2.3 序列预测方法"),
    ("p", """SRAMP 和 DeepM6ASeq 分别使用经典机器学习和深度学习，从序列衍生特征预测 m6A 位点 {c:zhou2016sramp,zhang2018deepm6aseq}。这类方法速度快，可应用于任何有参考序列的转录本，但它们不观察 read 级电流信号，因此无法区分同一基因组位点上的修饰与未修饰分子。ContextResidualMIL 作用于 read 级信号特征，与纯序列预测方法互补。"""),
    ("h2", "2.4 多示例学习、注意力与残差学习"),
    ("p", """当标签只在 bag 级可得而实例级标签缺失时，多示例学习提供了自然的建模范式 {c:carbonneau2018multiple}。基于注意力的 MIL 可以学习可解释的实例权重，已在计算病理学及相关领域得到广泛应用 {c:ilse2018attention}。Transformer 架构 {c:vaswani2017attention} 使每条 read token 能够关注同一 site bag 内的其他 read，而残差学习 {c:he2016deep} 为本文的加性 logit 修正提供了动机。我们使用带门控的 attention pooling 层和 residual calibration head，并借鉴 consistency regularization 的思想，在两个随机 read view 之间正则化预测 {c:tarvainen2017mean}。"""),
    ("h2", "2.5 校准与域泛化"),
    ("p", """现代神经网络往往校准不佳，Brier score 和 expected calibration error（ECE）是量化可靠性的标准工具 {c:guo2017calibration}。跨细胞系和跨 assay 评估本质上是一个域泛化问题 {c:zhou2022domain}；对于 m6A 检测，细胞系、测序 run、文库制备和标签来源的差异都可能造成分布偏移。因此，我们同时评估分布内性能、外部行为和推理期扰动，而不是把单一留出集上的结果解释为泛化能力的证据。"""),
]
blocks += [
    ("h1", "3 方法"),
    ("h2", "3.1 概述"),
    ("p", """ContextResidualMIL 作用于一个包含最多 R = 20 条 read 的 site bag。每条 read 由 9 维特征向量 x_i ∈ R^9 表示（左、中、右三个电流位置，每个位置由均值、标准差和 dwell time 概括）以及一个三位置 motif 标识 k_i。我们进一步从每条 read 的三个位置计算 9 维位置对比向量 c_i（分别取 center−left、center−right 和 left−right 三个差值）；c_i 与 x_i 一同进入 Transformer token，并在 site 级以 bag 均值和标准差的形式进入 residual calibration MLP。site 标签 y ∈ {0,1} 已知，但单条 read 的修饰状态未知。模型将 m6Anet 兼容的基础分支与上下文感知 read 表示、门控 attention pooling 和 residual calibration head 结合，输出 site 级概率 p̂（图1）。表1总结了本文使用的符号。"""),
    ("figure", "Figure_1_architecture.png", "图1 ContextResidualMIL 总体结构。一个包含 20 条直接 RNA read 的 site bag（每条 read 有 9 维归一化特征，即三个位置 × 三个统计量）分别进入 m6Anet 兼容 read 分支、motif 感知的三位置 soft segmentation 分支和 9 维位置对比分支（center−left、center−right、left−right）。三个分支进入置换等变的 read-context Transformer；带门控的 attention pooling、多统计量 read 摘要、segmentation summary 以及 position-contrast 的 bag mean/std 与基础 noisy-OR site logit 一起输入 residual calibration MLP。最终 site logit 为基础 site logit 加残差 Δ；consistency 仅在训练时作为辅助正则，不进入推理路径。"),
    ("table", "表1 方法部分使用的符号说明。", ["符号", "含义"], [
        [r"$B = \{(x_i, k_i)\}_{i=1}^{R}$", "包含 R 条 read 的 site bag"],
        [r"$x_i \in R^9$", "第 i 条 read 的 9 维归一化电流特征"],
        [r"$c_i \in R^9$", "第 i 条 read 的 9 维位置对比特征"],
        [r"$k_i \in \{1,\ldots,66\}^3$", "三个位置上的 motif 标识"],
        [r"$y \in \{0,1\}$", "site 级标签"],
        [r"$z_i^{\mathrm{base}}$", "基础分支的 read logit"],
        [r"$z^{\mathrm{base}}$", "noisy-OR 聚合后的基础 site logit"],
        [r"$\alpha_{i,p}$", "第 i 条 read 在位置 p 的 soft segmentation 权重"],
        [r"$z_i^{\mathrm{seg}}$", "segmentation 分支的 read logit"],
        [r"$t_i$", "read-context token"],
        [r"$z_i^{\mathrm{ctx}}$", "context 分支的 read logit"],
        [r"$a_i$", "第 i 条 read 的门控 attention 权重"],
        [r"$\psi(\cdot)$", "read logit 向量的排序统计摘要"],
        [r"$\Delta$", "site 级残差修正"],
        [r"$\hat{p}$", "最终 site 概率"],
        [r"$\lambda_{\mathrm{seg}}, \lambda_{\mathrm{cons}}, \lambda_{\mathrm{reg}}$", "损失权重"],
    ], 8.5, [5.0, 11.5]),
    ("h2", "3.2 m6Anet 兼容的 read 分支"),
    ("p", """基础分支遵循 m6Anet 的输入和 read 编码约定 {c:hendra2022detection}。一个可学习的 motif embedding 将中心位置的 motif 标识映射为 2 维向量；该向量与 9 维 read 特征拼接，经过两层多层感知机（隐藏单元数分别为 150 和 32，第一层后接 batch normalization，激活函数为 ReLU）。得到的 base read logit z_i^base 被转换为 read 概率 p_i^base = σ(z_i^base)，并通过 noisy-OR 聚合："""),
    ("eq", r"\hat{p}^{\mathrm{base}} = 1 - \prod_{i=1}^{R}\left(1 - p_i^{\mathrm{base}}\right), \quad z^{\mathrm{base}} = \operatorname{logit}\left(\hat{p}^{\mathrm{base}}\right)"),
    ("p", """基础分支同时提供 read 级证据表示和 site 级锚点。在最终配置中，该分支从随机初始化开始端到端训练，而不是从预训练的 m6Anet checkpoint 加载；residual calibration head 初始化为零，因此初始时最终 site logit 等于 z^base。我们把基础分支视为一种 m6Anet 兼容的架构先验，而不是冻结的预训练模型。"""),
    ("h2", "3.3 Motif 感知的三位置 soft segmentation"),
    ("p", """每条 read 在三个位置（左、中、右）包含电流统计量。对于位置 p ∈ {1,2,3}，我们将对应的 3 维特征向量与中心位置 k-mer 的 motif embedding 拼接，并用共享的位置编码器编码："""),
    ("eq", r"h_{i,p} = \mathrm{MLP}_{\mathrm{pos}}\left([x_{i,p}; e_{k_i}]\right) + u_p"),
    ("p", """其中 e_{k_i} ∈ R^8，位置编码器包含两层 32 维 LayerNorm + GELU 网络，u_p 是可学习的位置 embedding。随后，位置打分经 softmax 得到三个位置上可解释的权重："""),
    ("eq", r"\alpha_{i,p} = \frac{\exp\left(w_{\mathrm{pos}}^{T} h_{i,p}\right)}{\sum_{q=1}^{3}\exp\left(w_{\mathrm{pos}}^{T} h_{i,q}\right)}, \quad s_i = \sum_{p=1}^{3}\alpha_{i,p} h_{i,p}"),
    ("p", """一个线性 head 将 s_i 映射为 segmentation read logit z_i^seg，并通过 noisy-OR 聚合为 segmentation site logit z^seg。segmentation 分支由权重 λ_seg = 0.1 的辅助 site 级二元交叉熵损失进行正则化。"""),
    ("h2", "3.4 Read-context Transformer"),
    ("p", """read-context Transformer 作用于一组 read token，并对 read 顺序保持置换等变。对于每条 read i，token 输入拼接了：归一化特征 x_i；按 bag 均值和标准差标准化后的相对特征；9 维位置对比 c_i；基础隐藏向量 h_i^base；基础 read logit z_i^base；bag 相对基础 logit；segmentation 表示 s_i、segmentation read logit z_i^seg 和位置权重 α_i（启用 segmentation 时）；以及展平的 motif embedding e_{k_i}。一个带 LayerNorm、GELU 和 dropout 的线性投影将该向量映射为 96 维 token。我们使用一层 Transformer encoder，包含四个 attention head、192 维前馈网络、GELU 激活、pre-normalisation 和 dropout 0.15 {c:vaswani2017attention}。context read logit 是基础 read logit 的残差更新："""),
    ("eq", r"z_i^{\mathrm{ctx}} = z_i^{\mathrm{base}} + s \cdot g_{\mathrm{ctx}}(\tilde{t}_i)"),
    ("p", """其中 t̃_i 是第 i 条 read 的 Transformer 输出，g_ctx 是两层 head，s 是初始化为 1 的可学习标量。context read 概率经 noisy-OR 聚合得到 z^ctx。"""),
    ("h2", "3.5 门控 attention pooling、多统计量摘要与残差校准"),
    ("p", """为了在不假设 read 顺序的情况下概括整个 bag，我们在 read token 上计算门控 attention 权重："""),
    ("eq", r"g_i = \sigma(W_g \tilde{t}_i), \quad e_i = w_a^{T}\left(\mathrm{LayerNorm}(W_s \tilde{t}_i) \odot g_i\right), \quad a_i = \frac{\exp(e_i)}{\sum_{j=1}^{R}\exp(e_j)}"),
    ("p", """attention 加权后的 bag 表示为 b = Σ_i a_i t̃_i，并使用相同的打分 head 从 b 计算 attention site logit z^attn。与此同时，每个 read logit 向量 z 由如下置换不变统计向量概括："""),
    ("eq", r"\psi(z) = \left[\mathrm{mean}, \mathrm{std}, \max, \min, q_{25}, q_{50}, q_{75}, \mathrm{top}_1, \mathrm{top}_2, \mathrm{top}_3, \mathrm{top}_5, \mathrm{top}_{10}, \mathrm{top}_R, f_{>-2}, f_{>-1}, f_{>0}, f_{>1}\right]"),
    ("p", """其中 top_k 是最大的 k 个值的均值，f>t 是 logit 大于 t 的 read 比例。我们对 base、context 和 segmentation read logit 分别计算 ψ(·)。最终 site 特征向量拼接了 b；三个摘要向量；z^base、z^ctx、z^attn、z^seg；base 和 context site 概率；基础 read logit 的均值和标准差；位置对比 c_i 的 bag 均值和标准差（各 9 维）；以及展平的 motif embedding。一个 residual multilayer perceptron（128 和 64 个隐藏单元，LayerNorm、GELU 和 dropout）将该向量映射为标量残差 Δ。最终 site logit 和概率为："""),
    ("eq", r"z = z^{\mathrm{base}} + \Delta, \quad \hat{p} = \sigma(z)"),
    ("p", """residual MLP 的最后一层线性层初始化为零，因此模型从基础分支的 site logit 出发，学习上下文相关的修正。我们还对 Δ 加入小的 L2 惩罚，以抑制不必要的残差偏移。"""),
    ("h2", "3.6 训练目标与实现"),
    ("p", """每个训练 batch 包含每个位点的两个独立采样的 20-read view。令 L_view 为所有 read view 上平均的二元交叉熵，L_ens 为平均 view 概率的 logit 的二元交叉熵。总目标为："""),
    ("eq", r"\mathcal{L} = 0.5\left(\mathcal{L}_{\mathrm{view}} + \mathcal{L}_{\mathrm{ens}}\right) + \lambda_{\mathrm{cons}}\mathrm{MSE}\left(\hat{p}^{(1)}, \hat{p}^{(2)}\right) + \lambda_{\mathrm{seg}}\mathcal{L}_{\mathrm{seg}} + \lambda_{\mathrm{reg}}\|\Delta\|_2^2"),
    ("p", """其中 p̂^(1) 和 p̂^(2) 是两个 view 的 site 概率，L_seg 是辅助 segmentation 损失，λ_cons = 0.05、λ_seg = 0.1、λ_reg = 10⁻⁴。我们使用 AdamW（学习率 10⁻³，weight decay 10⁻⁴）训练五个 epoch，batch size 为 512，采用 balanced sampling，并固定 20-read bag 大小。模型选择使用验证集 PR AUC，F1 最优阈值在验证集上于 0.05 到 0.95 的网格中选取。最终模型使用隐藏维度 96、一层四头 Transformer、dropout 0.15 和五个训练 seed（42–46）；所有分支均从随机初始化端到端训练，不加载 m6Anet 预训练权重。consistency 仅作为辅助训练正则项保留，不作为核心性能模块。附表A1总结了训练设置。"""),
]
blocks += [
    ("h1", "4 实验"),
    ("h2", "4.1 数据与预处理"),
    ("p", """主要训练和评估数据来自 SG-NEx HCT116 direct RNA 测序衍生的 HCT116 full labelled m6Anet 数据集 {c:hendra2022detection,chen2025systematic}。我们保留至少 20 条 read 的位点，并使用数据提供的 train/validation/test 划分：训练集 84,259 个位点（3,887 个阳性），验证集 21,433 个位点（969 个阳性），测试集 17,559 个位点（734 个阳性）。每个位点由最多 20 条 read 表示，并使用 9 维归一化 m6Anet 特征（3 个位置 × 均值、标准差和 dwell time），采用 m6Anet 的 normalization factors 进行归一化。我们审计了数据划分：train/validation/test 之间 transcript 与 exact site 重叠均为 0，split 内重复 site key 为 0，n_reads ≥ 20 的计数与原始 labelled 表一致。"""),
    ("p", """外部评估使用 SG-NEx HepG2 direct RNA replicate 6 run 1 数据，并用 m6Anet 进行预处理 {c:chen2025systematic}。外部标签来自 m6A-Atlas 人类基础位点表 {c:tang2021m6aatlas,liang2024m6aatlas2}。我们将 hg19 坐标 liftOver 到 hg38，并使用 hg38 GTF 映射到转录本坐标；主要标签来源为 GSE121942 Control，这是一个 HepG2 miCLIP 实验 {c:huang2019histone}。在 n_reads ≥ 20 的条件下，共得到 686 个阳性 transcript-site 对。对于每个阳性位点，我们按中心 5-mer 和 read 数区间匹配 5 个阴性位点，得到包含 4,116 个位点的匹配外部评估集（686 个阳性、3,430 个阴性）。"""),
    ("p", """为了检验在有 HepG2 标签时模型是否能够从目标域学习，我们构建了一个转录本水平严格不相交的域内 pilot，并扩展为五个训练 seed（42–46）。该 pilot 包含 2,880 个训练位点（480 个阳性）、618 个验证位点（103 个阳性）和 618 个测试位点（103 个阳性），每个阳性位点对应五个匹配阴性。ContextResidualMIL 和 m6Anet 均在 seed 42–46 上分别训练十个 epoch，每个模型在五个独立 20-read view 上推理，并在三个评估 view seed（42、123 和 2024）上汇总 5-model × 5-view ensemble。由于测试集只有 103 个阳性，且 HepG2 同时改变了细胞系、测序 run 和标签 assay，我们将结果解释为系统但仍受样本量限制的泛化分析。"""),
    ("h2", "4.2 Baselines 与评估协议"),
    ("p", """我们将 ContextResidualMIL 与四个 baseline 比较。第一个是官方 m6Anet 实现（版本 1.1.1），使用 50 epoch 复现结果中的 avg_loss checkpoint {c:hendra2022detection}。其余三个是在相同 9 维 read 特征上训练的固定窗口 MIL baseline：一个隐藏层为 64 和 32 的多层感知机、一个包含两层卷积、平均池化和最大池化、线性 head 的一维 CNN，以及一个隐藏维度为 522 的宽 MLP。宽 MLP 含 141,985 个参数，ContextResidualMIL 含 144,855 个参数，因此它用于检验增益是否仅来自参数量增加。三个固定窗口 baseline 都使用 noisy-OR 聚合 read 概率，并以与 ContextResidualMIL 相同的五个 seed、数据划分和评估 view 训练五个 epoch。"""),
    ("p", """对于五 seed 方法，我们训练 seed 42–46。每个 checkpoint 使用五个独立随机 20-read view 评估；ensemble 概率是五个 checkpoint × 五个 view 的平均。对于单模型指标，我们报告五个训练 seed 的均值 ± 标准差；对于 ensemble 指标，我们报告三个评估 view seed（42、123 和 2024）的均值 ± 标准差。m6Anet 参考模型只有一个模型和五个 view，并使用相同的三个 view seed 评估。阈值指标（precision、recall、F1、MCC）使用验证集选择的阈值。我们的主要终点是五模型五 view 的 ensemble PR AUC；同时报告单模型指标以展示训练 seed 的波动。我们报告 AUROC、average precision（PR AUC）、precision、recall、F1 和 MCC。对于主比较，我们使用 seed-42 ensemble 预测，在测试位点上进行 1,000 次配对 bootstrap 重采样，报告均值差、95% 百分位置信区间以及差值为正的重采样比例。"""),
    ("h2", "4.3 主结果"),
    ("p", """表2和图2显示，ContextResidualMIL 在 HCT116 留出测试集的主要终点上优于所有对照方法。ContextResidualMIL 的 ensemble ROC AUC 为 0.9390 ± 0.0010，PR AUC 为 0.5369 ± 0.0022；m6Anet 分别为 0.9198 ± 0.0007 和 0.4833 ± 0.0040，对应 ROC AUC 绝对提升 0.0192、PR AUC 绝对提升 0.0536（PR AUC 相对提升约 11.1%）。参数匹配宽 MLP 的 ensemble ROC/PR 为 0.8627 ± 0.0018 / 0.3437 ± 0.0036，固定窗口 MLP 和 CNN 分别为 0.8251 / 0.3032 和 0.8385 / 0.2935。由于宽 MLP 的参数量与 ContextResidualMIL 接近而性能明显更低，这一差距不能简单归因于 read encoder 容量或参数量增加。"""),
    ("p", """配对 bootstrap 用于区分均值差和单次 view 抽样的不确定性。Seed-42 ContextResidualMIL ensemble 与 m6Anet 参考之间的 ΔROC 为 +0.0187（95% CI +0.0132 至 +0.0243），ΔPR 为 +0.0547（95% CI +0.0382 至 +0.0719），两个指标中差值大于零的重采样比例均为 1.000。阈值指标进一步支持这一结论：ContextResidualMIL 的 ensemble precision、recall、F1 和 MCC 分别为 0.5763 ± 0.0235、0.5341 ± 0.0381、0.5532 ± 0.0089 和 0.5355 ± 0.0074，m6Anet 为 0.5054 ± 0.0157、0.5309 ± 0.0097、0.5177 ± 0.0054 和 0.4963 ± 0.0059（附表A2）。这些结果表明，主比较中的增益既反映在阈值无关的排名指标上，也反映在验证集阈值下的分类指标上；下一节通过单因素消融检验各新增组件的独立贡献。"""),
    ("table", "表2 HCT116 留出测试集（17,559 个位点；734 个阳性）上的主结果。表中给出单模型和五模型 ensemble 的 ROC AUC、PR AUC，以及验证集阈值下的 ensemble F1 和 MCC。数值为均值 ± 标准差。五 seed 方法的单模型列是五个训练 seed 的统计；m6Anet 单模型/ensemble 列以及所有 ensemble 列是三个评估 view seed 的统计。", ["方法", "单模型 ROC ↑", "单模型 PR ↑", "Ensemble ROC ↑", "Ensemble PR ↑", "Ensemble F1 ↑", "Ensemble MCC ↑"], [
        ["m6Anet", "0.9198 ± 0.0007", "0.4833 ± 0.0040", "0.9198 ± 0.0007", "0.4833 ± 0.0040", "0.5177 ± 0.0054", "0.4963 ± 0.0059"],
        ["固定窗口 MLP MIL", "0.8257 ± 0.0050", "0.3000 ± 0.0087", "0.8251 ± 0.0010", "0.3032 ± 0.0030", "0.3659 ± 0.0078", "0.3411 ± 0.0045"],
        ["固定窗口 CNN MIL", "0.8382 ± 0.0008", "0.2909 ± 0.0049", "0.8385 ± 0.0014", "0.2935 ± 0.0041", "0.3548 ± 0.0042", "0.3259 ± 0.0041"],
        ["宽 MLP MIL（参数匹配）", "0.8614 ± 0.0024", "0.3384 ± 0.0074", "0.8627 ± 0.0018", "0.3437 ± 0.0036", "0.3842 ± 0.0091", "0.3601 ± 0.0072"],
        ["ContextResidualMIL", "0.9322 ± 0.0011", "0.5204 ± 0.0086", "0.9390 ± 0.0010", "0.5369 ± 0.0022", "0.5532 ± 0.0089", "0.5355 ± 0.0074"],
    ], 8.0, [3.6, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5]),
    ("figure", "Figure_2_main_performance.png", "图2 HCT116 测试集上的主要性能比较。a，ROC 曲线；b，precision–recall 曲线，比较 m6Anet、固定窗口 MLP 和 CNN MIL baseline、参数匹配宽 MLP baseline 以及 ContextResidualMIL。曲线展示 evaluation-view-seed-42 ensemble；每个面板中标注 AUROC 和 average precision。c，验证集阈值下的 ensemble F1 和 MCC，数值为三个评估 view seed（42、123 和 2024）的均值 ± 标准差。b 中虚线表示正样本 prevalence（4.2%）。ContextResidualMIL 与固定窗口 baseline 使用五 seed ensemble，m6Anet 使用一模型五 view reference。"),
]
blocks += [
    ("h2", "4.4 消融实验"),
    ("p", """为检验各组成部分的独立贡献，我们每次移除一个组件，同时保持数据划分、训练预算、seed 和评估协议不变。表3和图3给出最终消融结果。移除 read-context Transformer 使 ensemble PR AUC 从 0.5369 降至 0.5291，ΔPR 为 −0.0079（95% bootstrap CI −0.0158 至 −0.0016；差值为正的重采样比例为 0.007），这是三个消融中唯一一个置信区间不跨零的组件。移除 segmentation 分支使 ensemble PR AUC 降至 0.5305，ΔPR 为 −0.0064（95% CI −0.0130 至 +0.0004；差值为正的比例为 0.030）；该点估计为负，但置信区间包含零，因此只能视为方向性、边界性的证据。移除 consistency 项使 ensemble PR AUC 降至 0.5369，ΔPR 为 −0.00003（表中四舍五入为 −0.0000；95% CI −0.0013 至 +0.0010；差值为正的比例为 0.408），没有可测量的 ensemble PR 收益。"""),
    ("p", """这组结果修正了“三个模块都稳定贡献性能”的简单叙述。当前数据支持 read-context Transformer 的稳健贡献；segmentation 的独立增益较小，可能与其位置信息部分被基础分支和 motif context 捕获有关，但在当前样本量下不能把边界性 CI 解释为确证效应；consistency 更适合被描述为训练稳定化正则，而不是性能模块。我们在最终配置中保留 consistency，是因为它对 ensemble PR AUC 的影响接近零，且不改变主结论；任何关于 consistency 性能收益的表述都超出当前证据。"""),
    ("table", "表3 HCT116 测试集上的单因素消融实验。ΔEns PR 为变体与完整模型的 ensemble PR AUC 差值（变体 − 完整模型），由未四舍五入的均值计算，因此与表中四位小数均值之差可能存在 0.0001 的舍入差异；−0.0000 表示绝对值小于 0.00005。95% CI 和差值为正的重采样比例来自 seed-42 ensemble 预测的 1,000 次配对 bootstrap 重采样。", ["变体", "单模型 ROC ↑", "单模型 PR ↑", "Ensemble ROC ↑", "Ensemble PR ↑", "ΔEns PR", "95% CI"], [
        ["ContextResidualMIL（完整）", "0.9322 ± 0.0011", "0.5204 ± 0.0086", "0.9390 ± 0.0010", "0.5369 ± 0.0022", "0.0000", "—"],
        ["w/o segmentation", "0.9314 ± 0.0035", "0.5156 ± 0.0080", "0.9390 ± 0.0004", "0.5305 ± 0.0034", "−0.0064", "[−0.0130, +0.0004]"],
        ["w/o Transformer", "0.9306 ± 0.0029", "0.5187 ± 0.0084", "0.9355 ± 0.0010", "0.5291 ± 0.0034", "−0.0079", "[−0.0158, −0.0016]"],
        ["w/o consistency", "0.9317 ± 0.0015", "0.5193 ± 0.0079", "0.9386 ± 0.0011", "0.5369 ± 0.0025", "−0.0000", "[−0.0013, +0.0010]"],
    ], 8.0, [4.0, 2.7, 2.7, 2.7, 2.7, 2.2, 3.0]),
    ("figure", "Figure_3_ablation.png", "图3 消融分析。a，三个评估 view seed 上每个消融模型与完整模型的 ensemble PR AUC 配对差值；每个点为一个 seed，竖线为均值。b，1,000 次配对 bootstrap 重采样得到的 ensemble PR AUC 均值差及 95% 置信区间。数值单位为 PR AUC 百分点（消融模型减完整模型）；虚线表示零。Transformer 的置信区间不跨零，segmentation 的置信区间跨零，consistency 接近零。"),
]

blocks += [
    ("h2", "4.5 Coverage 分层性能与校准"),
    ("p", """由于不同位点的测序深度差异很大，我们按可用 read 数将测试集分为 20–49、50–99、100–199 和 200+ 四层。附表A3和图4显示，ContextResidualMIL 在四个 coverage 层中的 PR AUC 都高于 m6Anet（依次为 0.5604 vs 0.5163、0.5245 vs 0.4589、0.5821 vs 0.5019、0.5586 vs 0.5024），ROC AUC 也均更高。最低 coverage 层（20–49 reads）的 PR AUC 提升为 +0.0441，较大 coverage 层的提升为 +0.0562 至 +0.0802。这说明改进并不局限于高 read 深度位点；但需要注意，coverage 分层依据的是站点可用 read 总数，模型输入仍为 20 reads，因此该分析不等同于“只给模型较少 reads”的降级测试；后者在 4.7 节和附录 C 中单独评估。"""),
    ("p", """我们还在 seed-42 ensemble 预测上使用 10 个等宽分箱评估概率校准。所有方法都表现出过度自信，但 ContextResidualMIL 的 Brier score 和 ECE 最低（Brier 0.0709，ECE 0.1396），m6Anet 为 0.0813 / 0.1666，固定窗口 MLP 为 0.1292 / 0.2728，固定窗口 CNN 为 0.1310 / 0.2879，参数匹配宽 MLP 为 0.1287 / 0.2795。图4c 的 reliability diagram 显示各方法在概率范围内都偏离对角线；ContextResidualMIL 相对 m6Anet 和固定窗口 baseline 改善了整体 Brier score 和 ECE，但并非完美校准。校准结果应被解释为相对改善，而不是概率可靠性的充分证明。"""),
    ("figure", "Figure_4_coverage_calibration.png", "图4 Coverage 分层性能与校准。a，ROC AUC；b，PR AUC，比较 ContextResidualMIL 和 m6Anet 在不同 read coverage 层（20–49、50–99、100–199 和 200+ reads；分别包含 7,783、5,375、2,481 和 1,920 个位点）上的表现。点为 seed-42 ensemble，右侧数字为差值（ContextResidualMIL − m6Anet）；横轴已放大到图中所示范围。c，五种方法的 reliability diagram（10 个概率分箱）；虚线对角线表示完美校准。d，各方法 seed-42 ensemble 的 Brier score 和 expected calibration error（ECE）。"),
]
blocks += [
    ("h2", "4.6 HepG2 系统泛化分析"),
    ("p", """为检验模型在 HCT116 训练分布之外的行为，我们在 HepG2 外部匹配集和 HepG2 pilot 测试集上评估了 HCT116 训练的模型（图5、附表A4）。在完整的 HepG2 外部匹配集（4,116 个位点；686 个阳性）上，两个模型都接近随机水平：ContextResidualMIL 的 ROC AUC 为 0.5418 ± 0.0009，PR AUC 为 0.1819 ± 0.0005；m6Anet 为 0.5310 ± 0.0021 和 0.1807 ± 0.0007。配对 bootstrap 的 ΔPR 为 +0.0016（95% CI −0.0042 至 +0.0072），ΔROC 为 +0.0115（95% CI −0.0014 至 +0.0249），置信区间均跨零。在正样本 prevalence 为 16.7%、PR AUC 接近 prevalence baseline 的情况下，这些结果表明 HCT116 训练的模型无法在 HepG2 上提供可靠的零样本预测。"""),
    ("p", """为区分零样本域偏移与模型在新数据上的可学习性，我们在 HepG2 五 seed 域内 pilot 上重新训练并评估两个模型。在同一测试集（618 个位点；103 个阳性）上，HCT116 训练的零样本模型仍接近随机：ContextResidualMIL 的 ROC AUC 为 0.5521 ± 0.0055、PR AUC 为 0.1890 ± 0.0044，m6Anet 为 0.5324 ± 0.0007 和 0.1799 ± 0.0009。域内训练后，ContextResidualMIL 提升到 ROC AUC 0.6768 ± 0.0023、PR AUC 0.3141 ± 0.0021，F1 为 0.3440 ± 0.0186，MCC 为 0.1796 ± 0.0224；m6Anet 为 ROC AUC 0.5628 ± 0.0046、PR AUC 0.1967 ± 0.0049，F1 为 0.2964 ± 0.0030，MCC 为 0.0724 ± 0.0107。域内 ContextResidualMIL 相对 m6Anet 的 ensemble 均值差为 ROC AUC +0.1140、PR AUC +0.1174；seed-42 配对 bootstrap 的 ΔROC 为 +0.1229（95% CI +0.0603 至 +0.1904）、ΔPR 为 +0.1184（95% CI +0.0414 至 +0.2039）；ContextResidualMIL 的域内增益（相对自身零样本 ΔROC +0.1247、ΔPR +0.1251）也大于 m6Anet（+0.0304、+0.0168），并在四个 coverage 分层中均优于 m6Anet。"""),
    ("p", """基线训练的稳定性需要单独检查。m6Anet 的五个 HepG2 域内 seed 中有两个在固定预算内未满足预设收敛筛选（验证损失 < 2.0 且验证 ROC AUC > 0.5）；即使仅保留其余三个收敛 seed（42、44、45），其 ensemble ROC/PR 仍为 0.5552 / 0.1887，明显低于 ContextResidualMIL 的 0.6768 / 0.3141，说明上述差异不能简单归因于基线欠拟合 seed。为了评估标签背景的敏感性，我们进一步在 natural-prevalence 集合上重复评估：该集合包含 36,172 个位点（103 个阳性 + 36,069 个 negative_background），阳性 prevalence 为 0.2848%；零样本条件下 ContextResidualMIL 的 ROC/PR 为 0.4931 / 0.0028，m6Anet 为 0.4663 / 0.0026；域内条件下 ContextResidualMIL 为 0.6804 / 0.0084，m6Anet 为 0.5522 / 0.0036（ΔPR +0.0052，95% CI +0.0012 至 +0.0112；ΔROC +0.1282，95% CI +0.0622 至 +0.1942）。由于 negative_background 不是实验验证的阴性，且 0.28% prevalence 下 F1/MCC 阈值不稳定，该分析仅作为标签噪声敏感性分析，不替代 matched 设计。上述结果将 HepG2 从单一负结果转化为系统泛化分析：零样本失败主要反映细胞系、测序 run 与标签 assay 的组合域偏移；在目标域内，ContextResidualMIL 从有限 HepG2 数据中学习得更充分，但 618 个测试位点和 103 个阳性仍限制了结论的广度。"""),
    ("figure", "Figure_5_external_validation.png", "图5 HepG2 系统泛化分析。a，仅在 HCT116 上训练的 ContextResidualMIL 和 m6Anet 在 HepG2 外部匹配集（4,116 个位点；686 个阳性）上的 ROC 曲线；面板内给出 AUROC 和 average precision。b，HepG2 五 seed pilot 测试集（618 个位点；103 个阳性）上零样本与域内 5-model × 5-view ensemble 的 ROC 曲线；颜色表示方法，线型表示零样本（虚线）或域内（实线）。c，ROC AUC；d，PR AUC，覆盖 HCT116 内部测试集、HepG2 外部匹配集、HepG2 pilot 零样本评估和 HepG2 pilot 五 seed 域内评估。柱状图为三个评估 view seed 的均值 ± 标准差；域内结果使用五个训练 seed × 五个 20-read view。"),
]

blocks += [
    ("h2", "4.7 机制控制与推理期鲁棒性"),
    ("p", """在性能比较之外，我们首先用机制控制检查模型是否依赖预期的输入结构。保持五个最终 checkpoint 和 seed-42 view 不变，反转 read 顺序后输出几乎完全不变（ΔROC = 0、ΔPR ≈ 0、最大绝对概率差约 3×10⁻⁷），验证了 read-context 模型的置换等变性。作为负向控制，位置块旋转使 ROC/PR 降至 0.8070 / 0.1561（ΔPR −0.3596、ΔROC −0.1206），将 k-mer ID 置零使 ROC/PR 降至 0.7886 / 0.2008（ΔPR −0.3150、ΔROC −0.1390）。这些结果说明模型并非依赖 read 顺序，而是实际使用了位置对齐与 motif 信息；它们属于机制合理性检查，不构成对噪声鲁棒性的证明。"""),
    ("p", """推理期鲁棒性在冻结的 HCT116 Test（17,559 个位点；734 个阳性）上评估，所有扰动只作用于推理输入，不重新训练或微调；指标为阈值无关 ROC/PR AUC，数值为三个评估 view seed（42、123 和 2024）的均值 ± 标准差。ContextResidualMIL 与 wide MLP 使用五 seed ensemble，m6Anet 使用一模型五 view reference；clean 条件与主表数值完全一致（差值 0）。在 read subsampling 下，ContextResidualMIL 的 PR AUC 从 20 reads 的 0.5369 降至 10 reads 的 0.5311、5 reads 的 0.4999，ROC AUC 从 0.9390 降至 0.9359、0.9236；即使只用 5 reads，其 ROC/PR（0.9236 / 0.4999）仍高于 20-read m6Anet（0.9198 / 0.4833）和 wide MLP（0.8627 / 0.3437）。在 Gaussian feature noise 下，σ = 0.05 / 0.10 / 0.20 时 ContextResidualMIL 的 PR AUC 为 0.5369 / 0.5363 / 0.5360，ROC AUC 为 0.9390 / 0.9386 / 0.9380，对测试范围内的归一化特征噪声基本不敏感。在 flank dropout 下，p = 0.10 / 0.25 / 0.50 时 PR AUC 为 0.5333 / 0.5208 / 0.4995，ROC AUC 为 0.9377 / 0.9341 / 0.9255；在 50% flank dropout 下仍高于 m6Anet（0.4501）和 wide MLP（0.3328）。所有扰动水平下 ContextResidualMIL 均保持最高绝对性能；但相对降幅并非在所有条件下都小于 m6Anet，例如 5 reads 时 ContextResidualMIL 的 ΔPR 为 −0.0370，m6Anet 为 −0.0281。因此，本文的鲁棒性结论限定为“绝对性能保持领先”，不表述为“相对降幅更小”。完整结果见附录 C、Supplementary Figure S1 和附表A5。"""),
    ("h2", "4.8 证据总结"),
    ("p", """总体而言，HCT116 分布内结果支持一个有限但稳定的结论：ContextResidualMIL 的 ensemble ROC/PR 均高于 m6Anet、固定窗口 MLP/CNN 和参数匹配宽 MLP；配对 bootstrap 的置信区间不跨零；单因素消融主要支持 read-context Transformer 的贡献，segmentation 为方向性但边界性证据，consistency 仅作为辅助正则；coverage 分层中每一层均优于 m6Anet，Brier/ECE 也相对更低但仍未达到完美校准。机制控制说明模型使用了位置结构和 motif，推理期鲁棒性说明模型在低 read 数和 flank 缺失下保持最高绝对性能，但对极端扰动并未表现出全面的相对优势。HepG2 零样本评估接近随机，域内五 seed 训练后 ContextResidualMIL 的增益明显大于 m6Anet；由于 HepG2 同时改变细胞系、测序 run 和标签 assay，这一结果只能作为组合域偏移下的系统泛化证据，不能替代受控的跨 chemistry 验证。"""),
]
blocks += [
    ("h1", "5 讨论与局限性"),
    ("p", """本文的主要发现是，site bag 内的 read-read 上下文能够为独立 read 打分提供补充信息，但这一补充是增量的、而非替代性的。ContextResidualMIL 通过基础分支保留 m6Anet 的 read 级证据，而 segmentation、Transformer 和 attention 层使模型能够重新加权 read 并修正 site logit。单因素消融支持这一解释：移除 read-context Transformer 使 ensemble PR AUC 的变化为 −0.0079，且置信区间不跨零；移除 segmentation 的变化为 −0.0064，但置信区间跨零，只能视为方向性证据；移除 consistency 的变化接近零。Coverage 分层结果显示，改进并不局限于 read 深度异常高的位点；校准分析显示，最终模型相对 m6Anet 和固定窗口 baseline 改善了整体 Brier score 和 ECE，但仍然存在过度自信。这些发现与以下认识一致：当 bag 级标签含噪且异质时，多示例模型可以从实例交互建模中获益 {c:carbonneau2018multiple,ilse2018attention}。"""),
    ("p", """效应量在绝对值上是温和的：相对 m6Anet 的 ensemble ROC AUC 增益为 0.0192，PR AUC 增益为 0.0536。m6Anet 本身已经是强 baseline，因此本文的结果应被理解为：上下文感知残差建模提供了稳定但增量的改进，而不是取代 m6Anet 式 read 证据。参数匹配宽 MLP 明显低于 ContextResidualMIL，说明增益不能仅由参数量解释；但宽 MLP 仍高于固定窗口小 MLP/CNN，也提示 read encoder 容量本身有一定作用。校准分析表明所有方法仍然过度自信，因此 Brier score 和 ECE 的改善是相对的，而不是绝对的 {c:guo2017calibration}。前瞻性实验验证、更大规模的外部队列和校准感知的训练目标都是自然的下一步。"""),
    ("p", """外部评估揭示了更根本的局限。HepG2 上的零样本性能接近随机；五 seed 域内分析虽然显示 ContextResidualMIL 能更好地适应目标域，但测试集只有 618 个位点和 103 个阳性。HepG2 评估还同时改变了多个因素：细胞系、测序 run 和标签 assay（miCLIP 衍生位点与训练所用 HCT116 标签不同）。因此，它衡量的是对组合域偏移的鲁棒性，而不是纯粹的跨化学体系效应 {c:zhou2022domain}。Natural-prevalence 分析中的 negative_background 不是实验验证的阴性，只能作为标签噪声敏感性分析。公共数据可用性是另一个限制：在我们的数据调查中，没有找到可直接兼容的 processed read-level m6Anet 特征数据来支持 RNA004、m6ACE-seq 或 miCLIP 的受控跨化学体系比较。近期基准和零样本研究也表明，跨化学体系和跨上下文评估仍是开放挑战 {c:song2025multimodal,zou2025comparative,luo2026systematic,cruciani2026newera}。"""),
    ("p", """我们总结四个局限性。第一，所有主要训练和测试结果都来自单一细胞系和单一数据划分；虽然五 seed 和 bootstrap 分析量化了训练与采样波动，但不能替代多队列验证。第二，模型作用于处理后的 9 维 m6Anet 风格特征，而不是原始电流信号或 eventalign 比对；原始信号模型可能捕捉到特征提取阶段丢失的信息。第三，训练信号是 site 级的，noisy-OR 池化假设只要至少一条 read 被修饰则该位点被修饰；标签噪声、可变剪接异构体或异质 read 群体可能违反这一假设。第四，HepG2 域内分析虽然已扩展到五个训练 seed，但测试集仍只有 618 个位点和 103 个阳性，且同时改变细胞系与标签 assay；我们也没有在大型匹配 processed 数据上进行受控跨化学体系实验。推理期鲁棒性评估同样有边界：read subsampling、Gaussian noise 和 flank dropout 是对真实测序退化的近似，不能覆盖所有潜在的信号缺失、碱基识别错误和批次效应；在 5 reads 或 50% flank dropout 下模型性能下降，且相对降幅并不总小于基线。解决这些局限需要更大的多细胞系数据集、原始信号表示以及域适应或零样本策略 {c:song2025multimodal,zhou2022domain}。"""),
    ("p", """在模型层面，我们曾尝试训练期特征噪声/侧翼增强和 40-read 训练，但在独立测试上未超过最终配置，因此没有将其纳入主模型；这并不表示推理期扰动不重要，而是说明提升需要在独立数据或原始信号层面解决。当前最终配置的价值在于：它在保留 m6Anet 兼容证据的同时，提供了一个可复现的、上下文感知的残差精化，并且所有增益、边界和失效模式都可以从同一套冻结产物中追溯。"""),
    ("h1", "6 结论"),
    ("p", """本文提出了 ContextResidualMIL，一种用于纳米孔直接 RNA m6A 检测的 m6Anet 上下文感知残差扩展。该模型保留 m6Anet 兼容的 read 分支和 noisy-OR 锚点，并加入 9 维位置对比特征、motif 感知 soft segmentation、read-context Transformer、带门控的 attention pooling 与多统计量摘要、consistency 辅助正则以及 residual calibration head。在 HCT116 测试集上，ContextResidualMIL 相对 m6Anet 将 ensemble ROC AUC 从 0.9198 提升到 0.9390，将 ensemble PR AUC 从 0.4833 提升到 0.5369，配对 bootstrap 置信区间均不包含零，并且优于固定窗口 MLP/CNN 与参数匹配宽 MLP。单因素消融主要支持 read-context Transformer，segmentation 的贡献为方向性但边界性，consistency 没有可测量的 ensemble PR 收益；coverage 分层与校准分析显示稳定的相对改善。"""),
    ("p", """在外部评估中，HepG2 零样本性能接近随机水平；五 seed 域内分析显示 ContextResidualMIL 的目标域学习增益明显大于 m6Anet，但同时改变细胞系与标签 assay 的小规模外部设定仍是主要局限。推理期扰动分析显示，ContextResidualMIL 在低 read 数、flank 缺失和 σ ≤ 0.20 的归一化特征噪声下保持最高绝对性能，但相对降幅并非在所有条件下都更小。这些结果将 ContextResidualMIL 定位为一种校准更优、上下文感知的 m6Anet 精化方法，并将跨细胞系、跨 assay 与跨 chemistry 泛化确定为下一代纳米孔 m6A 检测器的关键挑战。"""),
]

blocks += [
    ("h1", "数据与代码可用性"),
    ("p", """HCT116 与 HepG2 主要数据可从 m6Anet 项目和 SG-NEx 获取，外部标签来自 m6A-Atlas 与 NCBI GEO GSE121942 {c:hendra2022detection,chen2025systematic,tang2021m6aatlas,liang2024m6aatlas2,huang2019histone}。代码、图件生成脚本、图 2–5 与补充图 S1 的源数据以及冻结汇总结果文件已公开于 https://github.com/2404252827/contextResidualIML。衍生缓存、模型检查点和完整中间实验输出未存入第三方公共仓库，原因是[作者补充期刊 Scheme C 要求的原因]；这些材料可向通讯作者合理索取。"""),
    ("h1", "致谢"),
    ("p", """感谢 m6Anet、SG-NEx 和 m6A-Atlas 的开发者公开提供数据、代码和资源。"""),
    ("refs",),
]
blocks += [
    ("h1", "附录"),
    ("h2", "附录A 评估细节"),
    ("p", """阈值选择：对于每个方法和每个 checkpoint 配置，我们在验证集上于 0.05 到 0.95 的 91 个阈值网格中最大化 F1 来选择分类阈值，然后将该阈值不作修改地用于测试集。主表和附表A2中的 precision、recall、F1 和 MCC 均使用这一流程。"""),
    ("p", """配对 bootstrap：对于配对比较，我们使用两个方法各自的 seed-42 ensemble 概率。我们在测试位点上有放回地抽取 1,000 次 bootstrap 样本，在每个样本上计算指标差值，并报告均值差、作为 95% 置信区间的第 2.5 和第 97.5 百分位数，以及差值为正的重采样比例。ContextResidualMIL 与 m6Anet 的比较以及每个消融与完整模型的比较均使用同一流程。"""),
    ("p", """Coverage 与校准：coverage 分层按每个位点可用 read 数定义，分为 20–49、50–99、100–199 和 200+ 四层；coverage 指标由 seed-42 ensemble 概率计算。校准在相同预测上使用 10 个等宽概率分箱评估。对于第 b 个分箱（包含 n_b 个位点、平均预测概率 p̄_b、观测阳性比例 f_b），expected calibration error 为 ECE = Σ_{b=1}^{10} (n_b / N) |p̄_b − f_b|，Brier score 为预测概率与标签之间的均方误差。图4中的校准曲线和 Brier/ECE 数值描述的是 seed-42 ensemble 点估计，而不是多个训练 seed 的平均。"""),
    ("p", """外部队列与 pilot：对于 HepG2 外部验证，m6A-Atlas 人类基础位点从 hg19 liftOver 到 hg38，并使用 hg38 GTF 映射到转录本坐标。GSE121942 Control（HepG2 miCLIP）作为主要阳性标签来源 {c:huang2019histone}。每个阳性位点按中心 5-mer 和 read 数区间匹配 5 个阴性位点，得到 4,116 个匹配位点（686 个阳性、3,430 个阴性）。Pilot 使用转录本水平严格不相交的 train/validation/test 划分，包含 2,880 个训练位点、618 个验证位点和 618 个测试位点（分别有 480、103 和 103 个阳性）。ContextResidualMIL 和 m6Anet 均使用 seed 42–46 分别训练十个 epoch；ContextResidualMIL 使用最终配置，m6Anet 使用与官方实现等价的 cached m6Anet 训练流程和 ImbalanceOverSampler。五个 seed × 五个 20-read view 的 ensemble 在三个评估 view seed 上汇总。测试集仍只有 103 个阳性，且 HepG2 同时改变细胞系与标签 assay，因此解释保持谨慎。"""),
    ("p", """m6Anet 参考：官方 m6Anet 1.1.1 复现训练 50 个 epoch，并使用 avg_loss checkpoint。在本文所有方法共用的 5-view、3-view-seed 协议下，该 checkpoint 的 ROC AUC 为 0.9198 ± 0.0007，PR AUC 为 0.4833 ± 0.0040（表2）。主比较使用后者，不混用不同评估协议下的点估计。"""),
    ("p", """机制控制：使用五个最终 checkpoint 和 seed-42 单 view 进行 read 顺序反转、位置块旋转和 k-mer ID 置零；read 顺序反转属于不变性检查，位置旋转和 k-mer 置零属于负向控制。推理期鲁棒性评估使用三个 view seed（42、123、2024），ContextResidualMIL 与 wide MLP 使用五 seed ensemble，m6Anet 使用一模型五 view reference；所有扰动只作用于推理输入，不重新训练模型，指标为阈值无关 ROC/PR AUC。"""),
    ("h2", "附录B 补充表格"),
    ("table", "表A1 五 seed 方法的训练和评估设置。四种五 seed 方法使用相同的 HCT116 train/validation/test 划分、每个位点 20 条 read 以及 seed 42–46。m6Anet 参考使用官方 1.1.1 的 50 epoch avg_loss checkpoint，并在共同协议下评估。", ["方法", "优化器", "学习率", "Weight decay", "Batch size", "Epochs", "Seeds"], [
        ["ContextResidualMIL", "AdamW", "10⁻³", "10⁻⁴", "512", "5", "42–46"],
        ["固定窗口 MLP MIL", "AdamW", "10⁻³", "10⁻⁴", "256", "5", "42–46"],
        ["固定窗口 CNN MIL", "AdamW", "5×10⁻⁴", "10⁻⁴", "256", "5", "42–46"],
        ["宽 MLP MIL（参数匹配）", "AdamW", "10⁻³", "10⁻⁴", "256", "5", "42–46"],
        ["m6Anet（官方）", "官方 1.1.1 训练", "—", "—", "—", "50", "1 个模型"],
    ], 8.0, [3.5, 3.0, 2.0, 2.3, 1.8, 1.5, 2.4]),
    ("table", "表A2 HCT116 测试集上的 ensemble 阈值指标。数值为三个评估 view seed（42、123 和 2024）在验证集阈值下的均值 ± 标准差。", ["方法", "Precision ↑", "Recall ↑", "F1 ↑", "MCC ↑"], [
        ["m6Anet", "0.5054 ± 0.0157", "0.5309 ± 0.0097", "0.5177 ± 0.0054", "0.4963 ± 0.0059"],
        ["固定窗口 MLP MIL", "0.3874 ± 0.0265", "0.3497 ± 0.0341", "0.3659 ± 0.0078", "0.3411 ± 0.0045"],
        ["固定窗口 CNN MIL", "0.3439 ± 0.0034", "0.3665 ± 0.0098", "0.3548 ± 0.0042", "0.3259 ± 0.0041"],
        ["宽 MLP MIL（参数匹配）", "0.4064 ± 0.0270", "0.3669 ± 0.0314", "0.3842 ± 0.0091", "0.3601 ± 0.0072"],
        ["ContextResidualMIL", "0.5763 ± 0.0235", "0.5341 ± 0.0381", "0.5532 ± 0.0089", "0.5355 ± 0.0074"],
    ], 8.5, [4.0, 3.2, 3.2, 3.2, 3.2]),
    ("table", "表A3 HCT116 测试集上 ContextResidualMIL 与 m6Anet 的 coverage 分层性能。数值由 seed-42 ensemble 预测计算。", ["Coverage", "位点数", "阳性数", "Final ROC ↑", "Final PR ↑", "m6Anet ROC ↑", "m6Anet PR ↑"], [
        ["20–49", "7,783", "328", "0.9529", "0.5604", "0.9380", "0.5163"],
        ["50–99", "5,375", "193", "0.9361", "0.5245", "0.9117", "0.4589"],
        ["100–199", "2,481", "146", "0.9320", "0.5821", "0.9076", "0.5019"],
        ["200+", "1,920", "67", "0.8968", "0.5586", "0.8852", "0.5024"],
    ], 8.5, [2.0, 2.2, 2.0, 2.8, 2.8, 2.8, 2.8]),
    ("table", "表A4 内部与外部评估设置汇总。数值为三个评估 view seed（42、123 和 2024）的均值 ± 标准差；HepG2 域内结果为五个训练 seed × 五个 20-read view 的集成。", ["设置", "Final ROC ↑", "Final PR ↑", "m6Anet ROC ↑", "m6Anet PR ↑"], [
        ["HCT116 内部", "0.9390 ± 0.0010", "0.5369 ± 0.0022", "0.9198 ± 0.0007", "0.4833 ± 0.0040"],
        ["HepG2 外部全量，零样本", "0.5418 ± 0.0009", "0.1819 ± 0.0005", "0.5310 ± 0.0021", "0.1807 ± 0.0007"],
        ["HepG2 5-seed pilot，零样本", "0.5521 ± 0.0055", "0.1890 ± 0.0044", "0.5324 ± 0.0007", "0.1799 ± 0.0009"],
        ["HepG2 5-seed pilot，域内", "0.6768 ± 0.0023", "0.3141 ± 0.0021", "0.5628 ± 0.0046", "0.1967 ± 0.0049"],
    ], 8.5, [4.2, 3.1, 3.1, 3.1, 3.1]),
]
blocks += [
    ("table", "表A5 推理期鲁棒性的主要 PR AUC 汇总。数值为三个评估 view seed（42、123 和 2024）的均值 ± 标准差；ΔPR 为 ContextResidualMIL 相对 clean 条件的配对均值差。完整 ROC/PR 曲线数据见 Supplementary Figure S1 和 supplementary source data。", ["扰动", "ContextResidualMIL PR ↑", "m6Anet PR ↑", "Wide MLP PR ↑", "ΔPR（final − clean）"], [
        ["Clean（20 reads）", "0.5369 ± 0.0022", "0.4833 ± 0.0040", "0.3437 ± 0.0036", "—"],
        ["10 reads", "0.5311 ± 0.0024", "0.4733 ± 0.0058", "0.3318 ± 0.0010", "−0.0058"],
        ["5 reads", "0.4999 ± 0.0062", "0.4551 ± 0.0060", "0.3071 ± 0.0022", "−0.0370"],
        ["Gaussian noise σ = 0.20", "0.5360 ± 0.0031", "0.4829 ± 0.0072", "0.3391 ± 0.0039", "−0.0010"],
        ["Flank dropout p = 0.50", "0.4995 ± 0.0026", "0.4501 ± 0.0036", "0.3328 ± 0.0065", "−0.0374"],
    ], 8.0, [3.8, 3.4, 3.0, 3.0, 3.2]),
    ("h2", "附录C 推理期鲁棒性"),
    ("p", """本附录给出 4.7 节推理期鲁棒性评估的补充说明。评估在冻结的 HCT116 Test（17,559 个位点；734 个阳性）上进行，不重新训练或微调任何模型。对于 read subsampling，每个位点的 20-read 评估 view 由随机抽样生成；保留前 k 条 read（k = 15、10、5）作为嵌套 k 子集，因此 clean（20 reads）与各降级条件使用相同的原始 view。对于 Gaussian feature noise，我们在归一化后的 9 维 read 特征上加入独立同分布高斯噪声，σ 分别为 0.05、0.10 和 0.20。对于 flank dropout，每条 read 以概率 p 独立将左、右 3 维 flank 特征块置零，中心位置保持不变。所有方法在每个扰动条件下使用完全相同的输入。"""),
    ("p", """Clean 条件下三个方法的均值与表2和 paper_statistics.json 完全一致（差值 0），说明扰动实现没有改变基础评估协议。所有扰动水平下 ContextResidualMIL 均保持最高的绝对 ROC/PR AUC；read subsampling 和 flank dropout 导致逐步下降，Gaussian noise 在 σ ≤ 0.20 范围内影响很小。相对降幅并非在所有条件下都小于 m6Anet：例如 5 reads 时 ContextResidualMIL 的 ΔPR 为 −0.0370，m6Anet 为 −0.0281。因此，本文只声称绝对性能保持领先，不声称相对降幅在所有条件下更小。"""),
    ("figure", "Figure_S1_robustness.png", "Supplementary Figure S1 | ContextResidualMIL 的推理期输入扰动鲁棒性。a,d，Read subsampling：每个评估 20-read view 减少为 15、10 或 5 reads。b,e，Gaussian noise（σ = 0.05、0.10、0.20）添加到归一化九维 read 特征。c,f，独立左右 flank dropout（p = 0.10、0.25、0.50），中心位置保持不变。a–c，PR AUC；d–f，ROC AUC，均在 HCT116 测试集（17,559 个位点；734 个阳性）上计算。点和误差棒为三个评估 view seed（42、123 和 2024）的均值 ± 标准差；ContextResidualMIL 与参数匹配 wide MLP 为五 seed ensemble，m6Anet 为一模型五 view reference。所有扰动只作用于推理，不重新训练模型。ContextResidualMIL 在所有扰动水平下保持最高绝对性能；read subsampling（10 reads：PR 0.531 ± 0.002；5 reads：0.500 ± 0.006）和 flank dropout（50%：0.500 ± 0.003）呈逐步下降；即使 5 reads，仍高于 20-read m6Anet（0.920 和 0.483）。Gaussian noise 在 σ = 0.20 时影响很小（ContextResidualMIL PR 0.536 ± 0.003、ROC 0.938 ± 0.001）。这些结果说明模型在较低 read 深度、flank 缺失和测试范围内的归一化特征噪声下保持绝对优势；阈值无关 ROC/PR AUC 为所示指标。"),
]

for bi, block in enumerate(blocks):
    kind = block[0]
    if kind in {"title", "p", "keywords"}:
        blocks[bi] = (kind, normalize_math_text(block[1]), *block[2:])
    elif kind == "figure":
        blocks[bi] = (kind, block[1], normalize_math_text(block[2]))
    elif kind == "table":
        cap = normalize_math_text(block[1])
        headers = [normalize_math_text(h) for h in block[2]]
        rows = [[normalize_math_text(str(c)) for c in row] for row in block[3]]
        blocks[bi] = (kind, cap, headers, rows, *block[4:])

out_path = ARTICLE_DIR / args.output_name
cite_map, all_order = build_document(blocks, out_path, entries, lang="zh")
print("wrote", out_path)
print("cited keys", len(cite_map), "all refs", len(all_order))
