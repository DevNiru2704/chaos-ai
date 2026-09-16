# ChaosAI - proposal document toolkit

Everything needed to read, edit and regenerate the research proposal
**"ChaosAI: Semantic Blast Radius and Automated Resilience Testing for Agentic AI
Systems"**.

This repository contains the *document* and the *pre-implementation feasibility
study*. It does not yet contain the ChaosAI system itself; Section 22 of the
proposal specifies the layout that repository will take.

---

## What is here

```
chaosai/
├── docs/
│   ├── chaosai_proposal.md            # THE SOURCE. Edit this file.
│   ├── chaosai_proposal.html          # intermediate, generated
│   └── ChaosAI_Research_Proposal.pdf  # final output, generated
│
├── diagrams/                          # 10 rendered SVG diagrams (generated)
├── mermaid/                           # 10 equivalent Mermaid sources
├── figures/                           # 4 result figures from the feasibility study
│
├── feasibility/
│   ├── sbr_feasibility.py             # the Section 20 simulator study
│   ├── make_figures.py                # renders Figures 11-14
│   ├── feasibility_results.json       # generated: every number quoted in Section 20
│   └── feasibility_runs.csv           # generated: 1,896 raw experiment rows
│
├── scripts/
│   ├── svgkit.py                      # tiny declarative SVG builder
│   ├── make_diagrams.py               # renders Figures 1-10
│   └── build_pdf.py                   # Markdown -> HTML -> PDF
│
└── build.sh                           # runs the whole pipeline
```

---

## Regenerating the PDF

### One command

```bash
./build.sh
```

### Or step by step

```bash
pip install weasyprint markdown numpy scipy scikit-learn networkx matplotlib

python3 feasibility/sbr_feasibility.py    # ~90 s, writes JSON + CSV
python3 feasibility/make_figures.py       # writes figures/*.png
python3 scripts/make_diagrams.py          # writes diagrams/*.svg
python3 scripts/build_pdf.py              # writes docs/*.pdf
```

Run the feasibility script from inside `feasibility/`, and the diagram script
from inside `scripts/`; both use paths relative to their own location.

### Requirements

- Python 3.11 or later
- `weasyprint`, `markdown` for the document
- `numpy`, `scipy`, `scikit-learn`, `networkx`, `matplotlib` for the study
- No network access needed at build time
- Total build time: about two minutes

---

## Editing the document

`docs/chaosai_proposal.md` is the only file you need to touch for content
changes. It is plain Markdown plus a small set of styled HTML blocks:

| Block | Use it for |
|---|---|
| `<div class="simple">` | the "In simple terms" plain-language callout |
| `<div class="keyidea">` | a definition or a load-bearing idea |
| `<div class="warn">` | a status caveat: proposed, unvalidated, to be re-checked |
| `<div class="finding">` | a result from the feasibility study |
| `<div class="note">` | a neutral aside |
| `<div class="rq">` | a research question card |
| `<div class="contrib">` | a contribution card |
| `<div class="equation">` | a centred equation with a status note |
| `<span class="m">` | inline mathematical symbols |
| `<div class="pagebreak">` | force a page break |

Headings drive the table of contents automatically: `#` and `##` are collected,
numbered page references are resolved by WeasyPrint at print time.

House rules applied throughout, worth preserving on edit:

1. **No em dashes or en dashes.** Use a spaced hyphen. `build_pdf.py` prints a
   warning if any appear in the source.
2. **Every acronym expanded on first use**, followed by a plain-language gloss.
3. **Nothing unvalidated is stated as fact.** Anything not yet measured carries
   a "proposed", "hypothesis", "to be evaluated" or "status" label.
4. **No fabricated citations.** Every reference was opened during the August
   2026 scan. Where an author list could not be confirmed, the entry gives
   title, venue and identifier only.

---

## Diagrams

Ten diagrams are generated as SVG by `scripts/make_diagrams.py`, which uses the
small builder in `scripts/svgkit.py`. Equivalent Mermaid sources live in
`mermaid/` for readers who prefer that toolchain.

Mermaid is **not** used in the build pipeline because rendering it requires
`@mermaid-js/mermaid-cli`, which drives a headless Chromium. If you have Chrome
available you can regenerate from the Mermaid sources instead:

```bash
npm install -g @mermaid-js/mermaid-cli
npx puppeteer browsers install chrome-headless-shell
for f in mermaid/*.mmd; do mmdc -i "$f" -o "diagrams/$(basename "${f%.mmd}").svg"; done
```

The hand-built SVGs carry annotations, legends and callouts that Mermaid cannot
express, so they are the versions used in the PDF.

| File | Figure |
|---|---|
| `fig01_architecture.svg` | 1 - overall system architecture |
| `fig02_closed_loop.svg` | 2 - closed-loop research cycle |
| `fig03_injection_pipeline.svg` | 3 - semantic fault injection pipeline |
| `fig04_blast_radius.svg` | 4 - semantic blast radius over the agent graph |
| `fig05_circuit_breaker.svg` | 5 - online semantic circuit breaker |
| `fig06_evaluation_pipeline.svg` | 6 - experimental evaluation pipeline |
| `fig07_dataflow.svg` | 7 - end-to-end data flow |
| `fig08_testbed.svg` | 8 - experimental testbed topology |
| `fig09_roadmap.svg` | 9 - project roadmap |
| `fig10_positioning.svg` | 10 - research positioning map |

---

## The feasibility study

`feasibility/sbr_feasibility.py` is a **simulator**, not an experiment on a real
agentic system. It exists to check, before months of implementation, that:

- the silent-failure regime is constructible at all,
- the Semantic Blast Radius formula computes and behaves sensibly,
- the planned feature schema makes detection a well-posed learning problem,
- graph features are worth collecting,
- adaptive scheduling has room to help.

It answered the last two questions **discouragingly**, and the proposal was
changed as a result. See Section 20.7 of the PDF for the list of changes.

Deterministic under `SEED = 20260824`. Every number quoted in Section 20
reproduces exactly.

> Nothing in the study is evidence about how real LLM systems behave. Do not
> cite it as such, in the document or in conversation.

---

## Known limitations of this toolkit

- WeasyPrint renders the SVGs with its own engine. If you add SVG features
  beyond basic shapes, text and paths, check the PDF output rather than
  trusting a browser preview.
- The table of contents uses CSS `target-counter`, which browsers do not
  implement. The HTML preview will show contents entries without page numbers;
  the PDF is correct.
- Figure widths are set to fill the text column. A diagram with a very wide
  aspect ratio will render small; adjust the SVG `viewBox` rather than the CSS.
