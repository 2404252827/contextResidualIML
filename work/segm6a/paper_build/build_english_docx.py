from __future__ import annotations
import re
import sys
from pathlib import Path

BUILD_DIR = Path(r"D:\Program_projects\m6Anet\work\segm6a\paper_build")
sys.path.insert(0, str(BUILD_DIR))

# keep common import simple
from build_docx_common import ARTICLE_DIR, parse_bib, build_document

MAIN = (ARTICLE_DIR / "main.tex").read_text(encoding="utf-8")
APP = (ARTICLE_DIR / "appendix.tex").read_text(encoding="utf-8")

EQ_MAIN = [
    "p̂^base = 1 − ∏_{i=1}^{R} (1 − p_i^base),    z^base = logit(p̂^base)",
    "h_{i,p} = MLP_pos([x_{i,p}; e_{k_i}]) + u_p",
    "α_{i,p} = exp(w_pos^T h_{i,p}) / Σ_{q=1}^{3} exp(w_pos^T h_{i,q}),    s_i = Σ_{p=1}^{3} α_{i,p} h_{i,p}",
    "z_i^ctx = z_i^base + s · g_ctx(t̃_i)",
    "g_i = σ(W_g t̃_i),    e_i = w_a^T (LayerNorm(W_s t̃_i) ⊙ g_i),    a_i = exp(e_i) / Σ_{j=1}^{R} exp(e_j)",
    "ψ(z) = [mean, std, max, min, q25, q50, q75, top1, top2, top3, top5, top10, topR, f>−2, f>−1, f>0, f>1]",
    "z = z^base + Δ,    p̂ = σ(z)",
    "L = 0.5 (L_view + L_ens) + λ_cons MSE(p̂^(1), p̂^(2)) + λ_seg L_seg + λ_reg ||Δ||_2^2",
]
EQ_APP = ["ECE = Σ_{b=1}^{10} (n_b / N) |p̄_b − f_b|"]


def match_brace(s: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(s)):
        if s[i] == "{" and (i == 0 or s[i - 1] != "\\"):
            depth += 1
        elif s[i] == "}" and (i == 0 or s[i - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return i
    return -1


def extract_arg(s: str, command: str) -> str | None:
    idx = s.find(command)
    if idx < 0:
        return None
    brace = s.find("{", idx + len(command))
    if brace < 0:
        return None
    end = match_brace(s, brace)
    return s[brace + 1:end] if end >= 0 else None


def build_label_map(main_text: str, app_text: str) -> dict[str, str]:
    label_map: dict[str, str] = {}
    # figures
    fig_n = 0
    for block in re.findall(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", main_text, re.S):
        m = re.search(r"\\label\{([^}]+)\}", block)
        if m:
            fig_n += 1
            label_map[m.group(1)] = f"Figure {fig_n}"
    # main tables
    tab_n = 0
    for block in re.findall(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", main_text, re.S):
        m = re.search(r"\\label\{([^}]+)\}", block)
        if m:
            tab_n += 1
            label_map[m.group(1)] = f"Table {tab_n}"
    # appendix tables
    tab_n = 0
    for block in re.findall(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", app_text, re.S):
        m = re.search(r"\\label\{([^}]+)\}", block)
        if m:
            tab_n += 1
            label_map[m.group(1)] = f"Table A{tab_n}"
    return label_map


def latex_to_text(s: str, label_map: dict[str, str]) -> str:
    # citations and cross-references first
    s = re.sub(r"\\cite\w*\{([^}]+)\}", lambda m: "{c:" + m.group(1) + "}", s)
    s = re.sub(r"\\(?:ref|cref|Cref|autoref|eqref|pageref)\{([^}]+)\}",
               lambda m: label_map.get(m.group(1).strip(), m.group(1).strip()), s)
    s = re.sub(r"\\label\{[^}]+\}", "", s)
    # remove spacing commands before fallback
    s = s.replace("\\noindent", " ")
    # named accent / special commands
    s = s.replace("\\hat{p}", "p̂").replace("\\tilde{\\mathbf{x}}", "x̃").replace("\\tilde{\\mathbf{t}}", "t̃")
    s = s.replace("\\bar{\\mathbf{x}}", "x̄").replace("\\bar{x}", "x̄")
    # simple wrapper commands, iterated for nesting
    for _ in range(5):
        s = re.sub(r"\\(?:textbf|textit|texttt|emph|mathrm|mathbf|mathcal|mathbb|operatorname|text)\{([^{}]*)\}", r"\1", s)
    # math symbols
    for k, v in [("\\pm", "±"), ("\\times", "×"), ("\\le", "≤"), ("\\ge", "≥"), ("\\in", "∈"),
                 ("\\cdot", "·"), ("\\odot", "⊙"), ("\\top", "ᵀ"), ("\\prod", "∏"), ("\\sum", "∑"),
                 ("\\Delta", "Δ"), ("\\alpha", "α"), ("\\lambda", "λ"), ("\\sigma", "σ"), ("\\psi", "ψ"),
                 ("\\dots", "…"), ("\\ldots", "…"), ("\\quad", " "), ("\\qquad", " "), ("\\,", " "),
                 ("\\!", " "), ("\\;", " "), ("\\left", ""), ("\\right", ""), ("\\big", ""), ("\\Big", ""),
                 ("\\{", "{"), ("\\}", "}"), ("\\%", "%"), ("\\_", "_"), ("~", " ")]:
        s = s.replace(k, v)
    s = s.replace("$", "")
    s = s.replace("N^6", "N⁶").replace("m^6A", "m⁶A").replace("m^6Am", "m⁶Am")
    s = s.replace("10^{-3}", "10⁻³").replace("10^{-4}", "10⁻⁴").replace("10^-3", "10⁻³").replace("10^-4", "10⁻⁴")
    s = s.replace("\\\\", " ")
    # fallback remove remaining commands
    s = re.sub(r"\\[a-zA-Z@]+\*?", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_float_block(block: str, label_map: dict[str, str], is_appendix: bool = False):
    if block.lstrip().startswith("\\begin{figure"):
        m = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", block)
        img = Path(m.group(1)).name.replace(".pdf", ".png") if m else ""
        caption = extract_arg(block, "\\caption") or ""
        label = None
        lm = re.search(r"\\label\{([^}]+)\}", block)
        if lm:
            label = lm.group(1)
        prefix = label_map.get(label, "Figure") if label else "Figure"
        return ("figure", img, f"{prefix}. {latex_to_text(caption, label_map)}")
    if block.lstrip().startswith("\\begin{table"):
        caption = extract_arg(block, "\\caption") or ""
        label = None
        lm = re.search(r"\\label\{([^}]+)\}", block)
        if lm:
            label = lm.group(1)
        prefix = label_map.get(label, "Table") if label else "Table"
        tab_start = block.find("\\begin{tabular}")
        tabular = ""
        if tab_start >= 0:
            brace = block.find("{", tab_start)
            brace_end = match_brace(block, brace)
            tab_start = brace_end + 1 if brace_end >= 0 else tab_start
            tab_end = block.find("\\end{tabular}", tab_start)
            if tab_end >= 0:
                tabular = block[tab_start:tab_end]
        tabular = re.sub(r"\\(?:toprule|midrule|bottomrule|hline)", "", tabular)
        tabular = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", "", tabular)
        rows = []
        for raw in re.split(r"\\\\", tabular):
            raw = raw.strip()
            if not raw:
                continue
            cells = [latex_to_text(c, label_map) for c in raw.split("&")]
            if any(c.strip() for c in cells):
                rows.append(cells)
        headers = rows[0] if rows else []
        data = rows[1:] if len(rows) > 1 else []
        ncol = len(headers)
        data = [r + [""] * (ncol - len(r)) if len(r) < ncol else r[:ncol] for r in data]
        return ("table", f"{prefix}. {latex_to_text(caption, label_map)}", headers, data, 8.0)
    raise ValueError("not a float block")


def parse_tex(text: str, label_map: dict[str, str], eq_list: list[str],
              start_marker: str | None = None, in_appendix: bool = False):
    if start_marker:
        pos = text.find(start_marker)
        if pos >= 0:
            text = text[pos + len(start_marker):]
    lines = text.splitlines()
    blocks = []
    buf: list[str] = []
    section_num = 0
    subsec_num = 0
    appendix_num = 0
    eq_idx = 0

    def flush():
        nonlocal buf
        if buf:
            cleaned = latex_to_text(" ".join(x.strip() for x in buf), label_map)
            if cleaned:
                blocks.append(("p", cleaned))
            buf = []

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("\\bibliographystyle") or line.startswith("\\bibliography{"):
            flush()
            break
        if line.startswith("\\end{document}"):
            flush()
            break
        if not line:
            flush()
            i += 1
            continue
        if line.startswith("%"):
            i += 1
            continue
        if line.startswith("\\begin{figure}") or line.startswith("\\begin{table}") or line.startswith("\\begin{equation}"):
            flush()
            if line.startswith("\\begin{figure}"):
                env = "figure"
            elif line.startswith("\\begin{table}"):
                env = "table"
            else:
                env = "equation"
            j = i
            while j < len(lines) and f"\\end{{{env}}}" not in lines[j]:
                j += 1
            block = "\n".join(lines[i:j + 1])
            if env == "equation":
                if eq_idx >= len(eq_list):
                    raise RuntimeError("equation list exhausted")
                blocks.append(("eq", eq_list[eq_idx]))
                eq_idx += 1
            else:
                blocks.append(parse_float_block(block, label_map, in_appendix))
            i = j + 1
            continue
        if line.startswith("\\begin{abstract}"):
            flush()
            j = i
            while j < len(lines) and "\\end{abstract}" not in lines[j]:
                j += 1
            body = "\n".join(lines[i + 1:j])
            blocks.append(("h1", "Abstract"))
            blocks.append(("p", latex_to_text(body, label_map)))
            i = j + 1
            continue
        if line.startswith("\\noindent\\textbf{Keywords:}"):
            flush()
            blocks.append(("keywords", latex_to_text(line, label_map)))
            i += 1
            continue
        m = re.match(r"\\section(\*?)\{(.*)$", line)
        if m:
            flush()
            starred = bool(m.group(1))
            title = extract_arg(line, "\\section") or ""
            if in_appendix:
                appendix_num += 1
                blocks.append(("h1", f"Appendix {chr(64 + appendix_num)} {latex_to_text(title, label_map)}"))
            else:
                if starred:
                    blocks.append(("h1", latex_to_text(title, label_map)))
                else:
                    section_num += 1
                    subsec_num = 0
                    blocks.append(("h1", f"{section_num} {latex_to_text(title, label_map)}"))
            i += 1
            continue
        m = re.match(r"\\subsection\{(.*)$", line)
        if m:
            flush()
            title = extract_arg(line, "\\subsection") or ""
            subsec_num += 1
            blocks.append(("h2", f"{section_num}.{subsec_num} {latex_to_text(title, label_map)}"))
            i += 1
            continue
        m = re.match(r"\\paragraph\{(.*)$", line)
        if m:
            flush()
            title = extract_arg(line, "\\paragraph") or ""
            blocks.append(("h3", latex_to_text(title, label_map)))
            i += 1
            continue
        if line.startswith(("\\maketitle", "\\title{", "\\author{", "\\date{", "\\appendix", "\\input{", "\\begin{document}")):
            i += 1
            continue
        buf.append(line)
        i += 1
    flush()
    return blocks


entries = parse_bib(ARTICLE_DIR / "references.bib")
label_map = build_label_map(MAIN, APP)
main_blocks = parse_tex(MAIN, label_map, EQ_MAIN, start_marker="\\begin{document}")
app_blocks = parse_tex(APP, label_map, EQ_APP, in_appendix=True)

blocks = [("title", "ContextResidualMIL: a context-aware residual multiple-instance learning framework for nanopore direct RNA m6A detection", "Manuscript draft")]
blocks += main_blocks
blocks += [("refs",)]
blocks += app_blocks

out_path = ARTICLE_DIR / "论文初稿_英文.docx"
cite_map, all_order = build_document(blocks, out_path, entries, lang="en")
print("wrote", out_path)
print("blocks", len(blocks), "cited", len(cite_map), "all refs", len(all_order))
