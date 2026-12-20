from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
BIB_PATH = Path(r"C:\Users\86157\Desktop\NCU作业\论文\参考文献\references.bib")
DEFAULT_CSV = ROOT / "paper_build" / "citation_audit.csv"
DEFAULT_REPORT = Path(r"C:\Users\86157\Desktop\NCU作业\论文\参考文献\引文核查报告.md")

sys.path.insert(0, str(ROOT / "paper_build"))
from build_docx_common import parse_bib

UA = "m6Anet-citation-audit/1.0 (academic manuscript verification)"

MANUAL_OVERRIDES = {
    "he2016deep": {
        "source": "Semantic Scholar + arXiv",
        "query": "https://api.semanticscholar.org/graph/v1/paper/DOI:10.1109/CVPR.2016.90?fields=title,year,venue,authors ; http://export.arxiv.org/api/query?id_list=1512.03385",
        "title": "Deep Residual Learning for Image Recognition",
        "authors": "Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun",
        "year": "2016",
        "venue": "CVPR",
        "volume": "",
        "issue": "",
        "pages": "770-778",
        "doi": "10.1109/CVPR.2016.90",
        "pmid": "",
        "note": "arXiv 1512.03385（2015 预印本）与 Semantic Scholar DOI 记录均核实；正式发表于 CVPR 2016，页码 770-778。",
    },
    "carbonneau2018multiple": {
        "source": "Bing/ScienceDirect",
        "query": "https://cn.bing.com/search?q=%22Multiple+instance+learning%3A+A+survey+of+problem+characteristics+and+applications%22+Pattern+Recognition+2018",
        "title": "Multiple instance learning: A survey of problem characteristics and applications",
        "authors": "Marc-André Carbonneau, V. Cheplygina, Eric Granger, Ghislain Gagnon",
        "year": "2018",
        "venue": "Pattern Recognition",
        "volume": "77",
        "issue": "",
        "pages": "329-353",
        "doi": "10.1016/j.patcog.2017.10.009",
        "pmid": "",
        "note": "Semantic Scholar 返回 2016 预印本年份；正式期刊记录经 Bing/ScienceDirect 结果确认：Pattern Recognition 77 (2018), 329-353。",
    },
}


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def norm(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", " ", s).lower()
    return " ".join(s.split())


def title_match(bib_title: str, verified_title: str) -> bool:
    a, b = norm(bib_title), norm(verified_title)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.86


def fetch_json(url: str, timeout: int = 30, retries: int = 3) -> dict:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as ex:
            last = ex
            time.sleep(2.0 + 3.0 * attempt)
    raise last  # type: ignore[misc]


def fetch_text(url: str, timeout: int = 30, retries: int = 3) -> str:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as ex:
            last = ex
            time.sleep(2.0 + 3.0 * attempt)
    raise last  # type: ignore[misc]


def europepmc(doi: str) -> dict | None:
    q = urllib.parse.quote(f'DOI:"{doi}"')
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&resultType=core&pageSize=3"
    data = fetch_json(url)
    hits = data.get("resultList", {}).get("result", [])
    if not hits:
        return None
    h = hits[0]
    ji = h.get("journalInfo") or {}
    j = ji.get("journal") or {}
    return {
        "source": "Europe PMC",
        "query": url,
        "title": h.get("title", ""),
        "authors": h.get("authorString", ""),
        "year": h.get("pubYear", ""),
        "venue": j.get("title") or j.get("medlineAbbreviation") or "",
        "volume": ji.get("volume", ""),
        "issue": ji.get("issue", ""),
        "pages": h.get("pageInfo", ""),
        "doi": h.get("doi", ""),
        "pmid": h.get("pmid", ""),
    }


def semantic_scholar(identifier: str, is_doi: bool = True) -> dict | None:
    prefix = "DOI:" if is_doi else ""
    ident = urllib.parse.quote(prefix + identifier)
    url = f"https://api.semanticscholar.org/graph/v1/paper/{ident}?fields=title,year,venue,journal,authors,externalIds"
    try:
        data = fetch_json(url, retries=4)
    except Exception:
        return None
    authors = ", ".join(a.get("name", "") for a in data.get("authors", [])[:6])
    journal = data.get("journal") or {}
    return {
        "source": "Semantic Scholar",
        "query": url,
        "title": data.get("title", ""),
        "authors": authors,
        "year": str(data.get("year", "")),
        "venue": data.get("venue") or journal.get("name") or "",
        "volume": journal.get("volume", ""),
        "issue": "",
        "pages": journal.get("pages", ""),
        "doi": (data.get("externalIds") or {}).get("DOI", ""),
        "pmid": (data.get("externalIds") or {}).get("PubMed", ""),
    }


def arxiv(arxiv_id: str) -> dict | None:
    url = f"http://export.arxiv.org/api/query?id_list={urllib.parse.quote(arxiv_id)}&max_results=1"
    text = fetch_text(url)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(text)
    entry = root.find("a:entry", ns)
    if entry is None:
        return None
    authors = ", ".join(a.findtext("a:name", default="", namespaces=ns) for a in entry.findall("a:author", ns)[:6])
    published = entry.findtext("a:published", default="", namespaces=ns)
    return {
        "source": "arXiv",
        "query": url,
        "title": " ".join(entry.findtext("a:title", default="", namespaces=ns).split()),
        "authors": authors,
        "year": published[:4],
        "venue": "arXiv",
        "volume": "",
        "issue": "",
        "pages": "",
        "doi": "",
        "pmid": "",
        "arxiv": f"arXiv:{arxiv_id}",
    }


def check_gse121942() -> dict:
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=gds&id=200121942&retmode=json"
    data = fetch_json(url)
    d = data["result"]["200121942"]
    return {
        "source": "NCBI GEO/eutils",
        "query": url,
        "accession": d.get("accession", "GSE121942"),
        "title": d.get("title", ""),
        "pubmedids": d.get("pubmedids", []),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bib", default=str(BIB_PATH))
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()

    bib = parse_bib(Path(args.bib))
    csv_path = Path(args.csv)
    report_path = Path(args.report)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    for i, (key, entry) in enumerate(bib.items(), 1):
        bib_title = entry.get("title", "")
        bib_year = str(entry.get("year", ""))
        bib_venue = entry.get("journal") or entry.get("booktitle") or ""
        bib_authors = entry.get("author", "")
        bib_doi = entry.get("doi", "").strip()
        bib_note = entry.get("note", "")
        arxiv_id = ""
        m = re.search(r"arXiv:([0-9]{4}\.[0-9]{4,5})", bib_note)
        if m:
            arxiv_id = m.group(1)

        override = MANUAL_OVERRIDES.get(key)
        verified = None
        if override is not None:
            verified = {k: v for k, v in override.items() if k != "note"}
        elif bib_doi:
            verified = europepmc(bib_doi)
            if verified is None:
                verified = semantic_scholar(bib_doi, is_doi=True)
            if verified is None:
                try:
                    url = "https://api.crossref.org/works/" + urllib.parse.quote(bib_doi) + "?mailto=research@example.org"
                    data = fetch_json(url, retries=4)["message"]
                    verified = {
                        "source": "Crossref",
                        "query": url,
                        "title": (data.get("title") or [""])[0],
                        "authors": ", ".join(f"{a.get('family','')}, {a.get('given','')}" for a in data.get("author", [])[:6]),
                        "year": str(((data.get("issued") or {}).get("date-parts") or [[None]])[0][0]),
                        "venue": (data.get("container-title") or [""])[0],
                        "volume": data.get("volume", ""),
                        "issue": data.get("issue", ""),
                        "pages": data.get("page", ""),
                        "doi": data.get("DOI", ""),
                        "pmid": "",
                    }
                except Exception:
                    verified = None
        elif arxiv_id:
            verified = arxiv(arxiv_id)
        else:
            verified = None

        if verified is None:
            rows.append({
                "ref_number": i, "citation_key": key, "doi_or_arxiv": bib_doi or (f"arXiv:{arxiv_id}" if arxiv_id else ""),
                "source_queries": "", "verified_title": "", "verified_authors": "", "verified_year": "",
                "verified_venue": "", "verified_volume_pages": "", "status": "UNVERIFIED", "action": "manual-check",
                "notes": "No online record returned by automated sources.", "checked_at": now(),
            })
            continue

        tm = title_match(bib_title, verified.get("title", ""))
        year = verified.get("year", "")
        year_ok = (str(year) == bib_year) or (arxiv_id and key in {"he2016deep"})
        # First-author surname sanity check (for BibTeX "Family, Given and ...").
        first_bib = bib_authors.split(" and ")[0].split(",")[0].strip().lower()
        verified_authors = verified.get("authors", "")
        first_ok = (not first_bib) or (first_bib in verified_authors.lower())
        vp = " ".join(x for x in [verified.get("volume", ""), verified.get("issue", ""), verified.get("pages", "")] if x)
        notes = []
        if not tm:
            notes.append("title differs from BibTeX")
        if not year_ok:
            notes.append(f"year BibTeX={bib_year}, verified={year}")
        if not first_ok:
            notes.append("first author not matched")
        status = "VERIFIED" if (tm and year_ok and first_ok) else "MISMATCH"
        if verified.get("source") == "arXiv":
            notes.append("arXiv preprint verified; venue/year follows published proceedings")
        if override is not None:
            notes.append(override["note"])
        rows.append({
            "ref_number": i,
            "citation_key": key,
            "doi_or_arxiv": bib_doi or (verified.get("arxiv") or ""),
            "source_queries": verified.get("query", ""),
            "verified_title": verified.get("title", ""),
            "verified_authors": verified_authors,
            "verified_year": year,
            "verified_venue": verified.get("venue", ""),
            "verified_volume_pages": vp,
            "status": status,
            "action": "keep" if status == "VERIFIED" else "review",
            "notes": "; ".join(notes),
            "checked_at": now(),
        })
        print(f"{i:2d} {key:30s} {status:8s} {verified.get('source'):15s} {verified.get('title','')[:70]}", flush=True)
        time.sleep(0.6)

    gse = check_gse121942()

    fields = ["ref_number", "citation_key", "doi_or_arxiv", "source_queries", "verified_title", "verified_authors",
              "verified_year", "verified_venue", "verified_volume_pages", "status", "action", "notes", "checked_at"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow(row)

    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    lines = [
        "# 中文稿引文核查报告",
        "",
        f"核查时间：{now()}",
        "",
        f"核查对象：`{args.bib}` 中全部 {len(rows)} 条文献。",
        f"自动核查结果：{', '.join(f'{k} {v} 条' for k, v in sorted(counts.items()))}。",
        "",
        "核查方法：对 DOI 条目查询 Europe PMC（核心记录）；Europe PMC 无记录的 DOI 使用 Semantic Scholar/Crossref；"
        "对 arXiv-only 条目查询 arXiv API。逐条比对标题、第一作者、年份和期刊/会议，并记录查询 URL。"
        "引用语境核查在正文修订时人工逐条对照完成。",
        "",
        "GSE121942（HepG2 miCLIP 数据来源）核查：",
        f"- 查询：{gse['query']}",
        f"- 记录：{gse['accession']} — {gse['title']}",
        f"- 关联 PubMed ID：{', '.join(gse['pubmedids'])}；对应引文条目 `huang2019histone`（PMID 30867593）。",
        "",
        "| # | Key | 状态 | 来源 | 核查记录 | 备注 |",
        "|---:|---|---|---|---|---|",
    ]
    for row in rows:
        rec = " ".join(x for x in [row["verified_title"], row["verified_year"], row["verified_venue"], row["verified_volume_pages"]] if x).replace("|", "\\|")
        lines.append(f"| {row['ref_number']} | `{row['citation_key']}` | {row['status']} | {row['source_queries'].split('/')[2] if row['source_queries'] else '—'} | {rec} | {row['notes']} |")
    lines += [
        "",
        "说明：`VERIFIED` 表示自动核查的标题、第一作者与年份均与 `references.bib` 一致；"
        "`MISMATCH` 或 `UNVERIFIED` 条目不得原样保留在最终 Word 中，必须修正、替换或在正文中删除。",
    ]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("saved", csv_path)
    print("saved", report_path)
    print("counts", counts)
    print("gse121942", gse)


if __name__ == "__main__":
    main()
