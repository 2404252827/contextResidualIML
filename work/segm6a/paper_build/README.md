# Paper Word builders

This directory contains the source-of-truth builders for the Chinese Word manuscript and the citation/quality checks used for the 2026-12-20 revision.

- `build_chinese_docx.py` builds the Chinese Word draft from structured blocks. It reads references from `C:\Users\86157\Desktop\NCU作业\论文\参考文献\references.bib` and figures from `C:\Users\86157\Desktop\NCU作业\论文\图片\png`.
- `build_docx_common.py` contains shared citation, table, figure and Word styling helpers. Display equations are converted from LaTeX via `latex2mathml` and Microsoft Office `MML2OMML.XSL` into native Word OMML; inline `$...$` expressions are converted to inline OMML equations.
- `audit_citations.py` verifies all 36 bibliography entries against live Europe PMC, arXiv, Semantic Scholar and Bing/ScienceDirect records; it writes `citation_audit.csv` here and `C:\Users\86157\Desktop\NCU作业\论文\参考文献\引文核查报告.md`.
- `check_chinese_docx.py` validates the generated Chinese Word: figure/table/reference counts, key numbers against the frozen JSON artifacts, stale-number absence, and banned phrasing.
- `build_english_docx.py` is the historical LaTeX-to-Word converter. Its original `main.tex` and `appendix.tex` inputs were removed at the user's request, so the English Word draft is not regenerated in this revision.

## Rebuild and validate

```powershell
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\audit_citations.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_chinese_docx.py --output-name '论文初稿_中文_系统泛化更新.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_chinese_docx.py --docx 'C:\Users\86157\Desktop\NCU作业\论文\文章\论文初稿_中文_系统泛化更新.docx'
```

Dependencies: the `torch_env` environment must have `latex2mathml` and `lxml`; Word OMML conversion requires `C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL`.

The English Word file is intentionally not modified by these commands.
