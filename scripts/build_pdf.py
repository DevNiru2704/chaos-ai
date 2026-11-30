#!/usr/bin/env python3
"""Build the Project Ananke proposal PDF.

Pipeline:  Markdown source  ->  HTML (styled template)  ->  PDF (WeasyPrint)
Diagrams are pre-rendered SVGs (scripts/make_diagrams.py) and figures are
pre-rendered PNGs (feasibility/make_figures.py).

Usage:  python3 scripts/build_pdf.py
"""
import os
import re
import sys
import datetime

import markdown
from weasyprint import HTML

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.path.join(ROOT, "docs", "chaosai_proposal.md")
OUT_HTML = os.path.join(ROOT, "docs", "chaosai_proposal.html")
OUT_PDF = os.path.join(ROOT, "docs", "ChaosAI_Research_Proposal.pdf")

CSS = r"""
@page {
  size: A4;
  margin: 20mm 18mm 18mm 18mm;
  @bottom-center {
    content: counter(page);
    font-family: "Source Sans 3", "DejaVu Sans", sans-serif;
    font-size: 8.5pt; color: #8494a5;
  }
  @bottom-right {
    content: "Project Ananke  -  Research Proposal";
    font-family: "Source Sans 3", "DejaVu Sans", sans-serif;
    font-size: 7.5pt; color: #aab6c2; letter-spacing: .4px;
  }
}
@page :first { margin: 0; @bottom-center { content: ""; } @bottom-right { content: ""; } }
@page cover  { margin: 0; @bottom-center { content: ""; } @bottom-right { content: ""; } }

:root {
  --ink:#14202e; --muted:#5b6b7d; --line:#d7dee6; --soft:#f4f6f9;
  --accent:#1f5f8b; --accent-bg:#eaf1f6; --fault:#b4531f; --fault-bg:#fbeee6;
  --good:#2b7a5e; --good-bg:#e8f2ee;
}

html { font-family:"Source Sans 3","DejaVu Sans",sans-serif; font-size:9.6pt;
       line-height:1.52; color:var(--ink); }
body { margin:0; hyphens:none; }

/* ---------------- cover ---------------- */
.cover { page:cover; height:297mm; width:210mm; position:relative;
         background:#0f1b28; color:#fff; box-sizing:border-box;
         padding:34mm 22mm 20mm 22mm; page-break-after:always; }
.cover .rule { width:52mm; height:3px; background:var(--fault); margin-bottom:11mm; }
.cover .kicker { font-size:8.5pt; letter-spacing:2.4px; text-transform:uppercase;
                 color:#7fa8c4; margin-bottom:7mm; }
.cover h1 { font-size:46pt; line-height:1.0; margin:0 0 5mm 0; font-weight:700;
            letter-spacing:-1px; color:#fff; }
.cover h2 { font-size:16pt; line-height:1.34; margin:0 0 13mm 0; font-weight:400;
            color:#c9d8e4; max-width:150mm; }
.cover .tag { display:inline-block; border:1px solid #3d5f7d; border-radius:3px;
              padding:2.5mm 4mm; font-size:8.5pt; color:#9dc3d9; margin-right:3mm;
              letter-spacing:.6px; }
.cover .loop { margin-top:14mm; padding:6mm 7mm; border-left:3px solid var(--fault);
               background:#16273a; font-size:11pt; color:#dce7ef; line-height:1.7; }
.cover .loop b { color:#fff; }
.cover .meta { position:absolute; bottom:20mm; left:22mm; right:22mm;
               border-top:1px solid #2b415a; padding-top:6mm; font-size:9pt;
               color:#8fa8bd; }
.cover .meta table { width:100%; border:0; }
.cover .meta td { border:0; padding:1.1mm 0; color:#8fa8bd; font-size:8.8pt; }
.cover .meta td.k { color:#5d7d99; width:34mm; letter-spacing:.5px;
                    text-transform:uppercase; font-size:7.6pt; }

/* ---------------- table of contents ---------------- */
.toc { page-break-after:always; }
.toc h2 { font-size:16pt; border:0; margin:0 0 7mm 0; padding:0; letter-spacing:-.3px; }
.toc ul { list-style:none; padding:0; margin:0; column-count:2; column-gap:9mm; }
.toc li { margin:0; padding:1.1mm 0; border-bottom:1px dotted #e6ebf0; font-size:8.4pt;
         break-inside:avoid; }
.toc li.l1 { font-weight:600; }
.toc li.l2 { padding-left:4mm; color:var(--muted); font-weight:400; font-size:7.8pt; }
.toc a { color:var(--ink); text-decoration:none; }
.toc li.l2 a { color:var(--muted); }
.toc a::after { content: target-counter(attr(href), page); float:right;
                color:#9aa8b6; font-size:7.6pt; }

/* ---------------- headings ---------------- */
h1 { font-size:19pt; font-weight:700; letter-spacing:-.4px; margin:0 0 5mm 0;
     padding-bottom:2.5mm; border-bottom:2px solid var(--ink);
     page-break-after:avoid; }
h2 { font-size:12.4pt; font-weight:700; margin:7mm 0 2.5mm 0; color:var(--ink);
     page-break-after:avoid; }
h3 { font-size:10.4pt; font-weight:700; margin:5mm 0 1.8mm 0; color:var(--accent);
     page-break-after:avoid; }
p { margin:0 0 2.6mm 0; text-align:justify; }
ul, ol { margin:0 0 3mm 0; padding-left:5.5mm; }
li { margin-bottom:1.1mm; }
b, strong { font-weight:700; }
a { color:var(--accent); text-decoration:none; word-break:break-all; }

/* ---------------- callouts ---------------- */
.simple, .note, .warn, .keyidea, .finding {
  padding:3.2mm 4mm; margin:3.4mm 0; border-radius:2px; font-size:9pt;
  page-break-inside:avoid; }
.simple p, .note p, .warn p, .keyidea p, .finding p { margin:0 0 1.6mm 0; }
.simple p:last-child, .note p:last-child, .warn p:last-child,
.keyidea p:last-child, .finding p:last-child { margin-bottom:0; }
.simple  { background:var(--soft); border-left:2.5px solid #9aafc2; color:#3b4c5e; }
.note    { background:#fff; border:1px solid var(--line); border-left:2.5px solid var(--muted); }
.warn    { background:var(--fault-bg); border-left:2.5px solid var(--fault); color:#6b3312; }
.keyidea { background:var(--accent-bg); border-left:2.5px solid var(--accent); }
.finding { background:var(--good-bg); border-left:2.5px solid var(--good); color:#1f5443; }

blockquote { margin:3.5mm 0; padding:3mm 5mm; background:#0f1b28; color:#fff;
             border-radius:2px; font-size:10.5pt; text-align:center;
             font-weight:600; letter-spacing:.3px; }
blockquote p { margin:0; text-align:center; }

/* ---------------- research questions and contributions ---------------- */
.rq, .contrib { border:1px solid var(--line); border-left:3px solid var(--accent);
                padding:3.2mm 4mm; margin:3.4mm 0; page-break-inside:avoid;
                background:#fdfefe; }
.rq-id, .c-id { font-weight:700; color:var(--accent); font-size:10.2pt;
                margin:0 0 1.6mm 0 !important; letter-spacing:.2px; }
.rq p, .contrib p { margin:0 0 1.6mm 0; font-size:9.2pt; }
.rq p:last-child, .contrib p:last-child { margin-bottom:0; }
.rq-why { color:var(--muted); font-size:8.6pt !important; }
.c-risk { color:var(--fault); font-size:8.6pt !important; }

/* ---------------- tables ---------------- */
table { width:100%; border-collapse:collapse; margin:3.4mm 0; font-size:8.5pt;
        page-break-inside:avoid; }
th { background:var(--soft); text-align:left; font-weight:700; font-size:8.2pt;
     padding:2mm 2.4mm; border-bottom:1.4px solid var(--ink); color:var(--ink);
     letter-spacing:.2px; }
td { padding:1.9mm 2.4mm; border-bottom:1px solid #e8edf2; vertical-align:top; }
tr:last-child td { border-bottom:1px solid var(--line); }
table.hyp td { font-size:8.4pt; }

/* ---------------- figures ---------------- */
figure { margin:5mm 0; page-break-inside:avoid; text-align:center; }
figure img { width:100%; height:auto; }
figcaption { font-size:8.2pt; color:var(--muted); text-align:left; margin-top:2.4mm;
             padding-top:1.8mm; border-top:1px solid var(--line); line-height:1.45; }
figcaption b { color:var(--ink); }

/* ---------------- code ---------------- */
pre { background:#f7f9fb; border:1px solid var(--line); border-left:2.5px solid #9aafc2;
      padding:3mm 3.6mm; font-family:"DejaVu Sans Mono",monospace; font-size:7.9pt;
      line-height:1.42; overflow-wrap:break-word; white-space:pre-wrap; margin:3.2mm 0;
      page-break-inside:avoid; color:#233343; }
code { font-family:"DejaVu Sans Mono",monospace; font-size:8.4pt;
       background:#eef2f6; padding:.3mm 1mm; border-radius:2px; }
pre code { background:none; padding:0; font-size:7.9pt; }

/* ---------------- math and definitions ---------------- */
.m { font-family:"DejaVu Serif",serif; font-style:italic; font-size:9.4pt; }
.equation { background:var(--soft); border:1px solid var(--line); border-radius:2px;
            padding:4mm; margin:4mm 0; text-align:center; page-break-inside:avoid; }
.eq { font-family:"DejaVu Serif",serif; font-size:12.5pt; margin:0 0 2mm 0 !important;
      text-align:center !important; color:var(--ink); }
.eqnote { font-size:8pt; color:var(--fault); font-style:italic;
          margin:0 !important; text-align:center !important; }
.deflist { margin:3mm 0 3mm 4mm; }
.deflist p { margin:0 0 1.4mm 0; font-size:9pt; text-align:left; }

/* ---------------- references and glossary ---------------- */
.refs p { font-size:8.6pt; margin:0 0 2.2mm 0; padding-left:8mm; text-indent:-8mm;
          text-align:left; line-height:1.42; }
.glossary p { font-size:8.8pt; margin:0 0 2mm 0; padding-left:6mm; text-indent:-6mm;
              text-align:left; line-height:1.45; }
.glossary b { color:var(--ink); }

.pagebreak { page-break-after:always; }
"""

COVER = """
<div class="cover">
  <div class="rule"></div>
  <div class="kicker">Research proposal and technical design &nbsp;&middot;&nbsp; v0.1</div>
  <h1>Project Ananke</h1>
  <h2>Fault Injection and Cheap-Signal Detection of Semantic Failures in Multi-Agent LLM Pipelines</h2>
  <div>
    <span class="tag">chaos engineering</span>
    <span class="tag">agentic AI reliability</span>
    <span class="tag">graph learning</span>
    <span class="tag">runtime observability</span>
  </div>
  <div class="loop">
    <b>inject</b> &rarr; <b>observe</b> &rarr; <b>measure</b> &rarr; <b>explain</b><br>
    &rarr; <b>predict</b> &rarr; <b>contain</b> &rarr; <b>learn</b> &rarr; inject again
  </div>
  <div class="meta">
    <table>
      <tr><td class="k">Author</td><td>Nirmalya</td></tr>
      <tr><td class="k">Programme</td>
          <td>B.Tech, Computer Science and Engineering, Amity University Kolkata</td></tr>
      <tr><td class="k">Document</td>
          <td>Early technical proposal. Contains no validated experimental
              results; see Section 20 for the scope of the simulator study.</td></tr>
      <tr><td class="k">Date</td><td>__DATE__</td></tr>
    </table>
  </div>
</div>
"""


def slugify(text):
    s = re.sub(r"<[^>]+>", "", text)
    s = re.sub(r"[^\w\s-]", "", s).strip().lower()
    return re.sub(r"[\s]+", "-", s)


def build():
    md_text = open(SRC, encoding="utf-8").read()

    if "\u2014" in md_text or "\u2013" in md_text:
        sys.stderr.write("WARNING: source contains en/em dashes\n")

    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "attr_list", "md_in_html", "sane_lists"],
    )

    # ---- add ids to headings and collect the table of contents ----
    toc = []
    seen = {}

    def anchor(m):
        level, text = m.group(1), m.group(2)
        base = slugify(text)
        seen[base] = seen.get(base, 0) + 1
        sid = base if seen[base] == 1 else f"{base}-{seen[base]}"
        if level in ("1", "2"):
            toc.append((level, re.sub(r"<[^>]+>", "", text), sid))
        return f'<h{level} id="{sid}">{text}</h{level}>'

    html_body = re.sub(r"<h([12])>(.*?)</h\1>", anchor, html_body, flags=re.S)

    toc_items = "".join(
        f'<li class="l{lv}"><a href="#{sid}">{txt}</a></li>' for lv, txt, sid in toc
    )
    toc_html = (
        '<div class="toc"><h2>Contents</h2><ul>' + toc_items + "</ul></div>"
    )

    cover = COVER.replace("__DATE__", datetime.date.today().strftime("%d %B %Y"))
    doc = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<title>Project Ananke: Fault Injection and Cheap-Signal Detection of Semantic Failures in Multi-Agent LLM Pipelines</title>"
        f"<style>{CSS}</style></head><body>"
        + cover + toc_html + html_body + "</body></html>"
    )

    with open(OUT_HTML, "w", encoding="utf-8") as fh:
        fh.write(doc)

    HTML(string=doc, base_url=os.path.join(ROOT, "docs") + os.sep).write_pdf(OUT_PDF)
    print("HTML :", OUT_HTML)
    print("PDF  :", OUT_PDF)
    return OUT_PDF


if __name__ == "__main__":
    build()
