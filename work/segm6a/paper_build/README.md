# 论文 Word 构建与检查

本目录包含英文 CBC 投稿稿、引文核查、质量检查、投稿包构建和公开论文数据。正式英文主稿的唯一路径是 `C:\Users\86157\Desktop\NCU作业\论文\投稿_CBC\Required_Upload\Manuscript_CBC.docx`。

- `build_english_docx.py`：根据结构化内容生成英文 CBC 投稿稿，直接写入 `Required_Upload/Manuscript_CBC.docx`。
- `build_docx_common.py`：共享引用、表格、图片和 Word 样式生成函数；显示公式由 LaTeX 经 `latex2mathml` 和 Microsoft Office `MML2OMML.XSL` 转为 Word 原生 OMML，行内 `$...$` 也转为 OMML 公式。
- `audit_citations.py`：核查全部 36 条参考文献，输出 `citation_audit.csv` 和 `C:\Users\86157\Desktop\NCU作业\论文\参考文献\引文核查报告.md`。
- `check_english_docx.py`：检查摘要长度、关键词规则、作者上标、author–year 引用、参考文献排序、附录编号、无竖线/无阴影表格、OMML 公式、图片/表格数量以及冻结结果。
- `build_cbc_submission_package.py`：生成 `C:\Users\86157\Desktop\NCU作业\论文\投稿_CBC`，将必须上传文件放入 `Required_Upload/`，可选文件放入 `Optional_Upload/`，本地检查文件放入 `Internal_Checklists/`；不会覆盖 `Required_Upload/Manuscript_CBC.docx`。
- `check_cbc_submission_package.py`：按 `格式.txt` 检查整个 CBC 投稿包及 `Required_Upload`/`Optional_Upload` 文件结构。
- `publication_data/`：保存论文图件源数据和冻结汇总结果，支撑 GitHub 数据和代码可用性声明。

## 重新生成与校验

```powershell
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\audit_citations.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_english_docx.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_english_docx.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_cbc_submission_package.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_cbc_submission_package.py
```

依赖：`torch_env` 需要 `latex2mathml` 和 `lxml`；Word OMML 转换需要 `C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL`。

目标期刊为 Computational Biology and Chemistry。`投稿_CBC/Required_Upload/Manuscript_CBC.docx` 是唯一正式主稿。
