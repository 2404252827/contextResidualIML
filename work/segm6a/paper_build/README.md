# Paper Word builders

This directory contains scripts that previously generated the Chinese and English Word drafts.

- `build_chinese_docx.py` builds the Chinese Word draft from the structured blocks in the script.
  It reads references from `C:\Users\86157\Desktop\NCU作业\论文\参考文献\references.bib` and
  figures from `C:\Users\86157\Desktop\NCU作业\论文\图片\png`.
  Use `--output-name` to avoid overwriting a Word file that is currently open.
- `build_docx_common.py` contains shared citation, table, figure and Word styling helpers.
- `build_english_docx.py` is the historical LaTeX-to-Word converter. Its original
  `main.tex` and `appendix.tex` inputs were removed at the user's request, so the current
  English Word draft is updated directly rather than regenerated from LaTeX.

Example:

```powershell
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -u work\segm6a\paper_build\build_chinese_docx.py --output-name '论文初稿_中文_系统泛化更新.docx'
```
