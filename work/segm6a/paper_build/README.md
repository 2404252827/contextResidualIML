# Paper Word builders

This directory contains the source-of-truth builders for the Chinese Word manuscript, the English CBC submission manuscript, the citation audit, the quality checks, and the CBC submission package.

- `build_chinese_docx.py` builds the Chinese Word draft from structured blocks.
- `build_english_docx.py` builds the English CBC submission manuscript from structured blocks, including the updated results, tables, figures, declarations, and appendices.
- `build_docx_common.py` contains shared citation, table, figure, and Word styling helpers. Display equations are converted from LaTeX through `latex2mathml` and Microsoft Office `MML2OMML.XSL` into native Word OMML; inline `$...$` expressions are converted to inline OMML equations.
- `audit_citations.py` verifies all 36 bibliography entries against live Europe PMC, arXiv, Semantic Scholar, Crossref, and Bing/ScienceDirect records; it writes `citation_audit.csv` here and `C:\Users\86157\Desktop\NCU作业\论文\参考文献\引文核查报告.md`.
- `check_chinese_docx.py` validates the generated Chinese Word: figure/table/reference counts, key numbers against the frozen JSON artifacts, stale-number absence, banned phrasing, and OMML rendering.
- `check_english_docx.py` validates the generated English CBC manuscript: abstract length, keyword rules, superscript affiliation, author–year citations, alphabetical references, appendix numbering, horizontal-rule tables with no shading, native OMML equations, figure/table counts, and frozen numerical results.
- `build_cbc_submission_package.py` builds the `C:\Users\86157\Desktop\NCU作业\论文\投稿_CBC` folder with the manuscript, title page, cover letter, highlights, declarations, standardized figure files, Graphical Abstract, figure captions, supplementary materials, source data, and submission checklists.
- `check_cbc_submission_package.py` validates the complete CBC package against the formatting requirements in `格式.txt`.
- `publication_data/` contains the tracked figure source data and frozen summary-result files used to support the manuscript data-availability statement.

## Rebuild and validate

```powershell
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\audit_citations.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_chinese_docx.py --output-name 'ContextResidualMIL_Manuscript_CN.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_chinese_docx.py --docx 'C:\Users\86157\Desktop\NCU作业\论文\文章\ContextResidualMIL_Manuscript_CN.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_english_docx.py --output-name 'ContextResidualMIL_Manuscript_CBC.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_english_docx.py --docx 'C:\Users\86157\Desktop\NCU作业\论文\文章\ContextResidualMIL_Manuscript_CBC.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_cbc_submission_package.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_cbc_submission_package.py
```

Dependencies: the `torch_env` environment must have `latex2mathml` and `lxml`; Word OMML conversion requires `C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL`.

The target journal is Computational Biology and Chemistry. The original `论文初稿_英文.docx` is kept unchanged; the new submission manuscript is `ContextResidualMIL_Manuscript_CBC.docx`.