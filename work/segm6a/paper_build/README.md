# Paper Word builders

This directory contains the scripts that generate the Chinese and English Word drafts:

- `build_chinese_docx.py` — builds `C:\Users\86157\Desktop\NCU作业\论文\文章\论文初稿_中文.docx`
- `build_english_docx.py` — parses `main.tex` / `appendix.tex` and builds `论文初稿_英文.docx`
- `build_docx_common.py` — shared BibTeX parsing, citation numbering, reference formatting, tables, figures and Word styling

Run from the project root with the `torch_env` Python environment:

```powershell
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -u work\segm6a\paper_build\build_chinese_docx.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -u work\segm6a\paper_build\build_english_docx.py
```

The Word files embed the PNG previews from `C:\Users\86157\Desktop\NCU作业\论文\文章\figures`.
