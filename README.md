# Project Ananke: Fault Injection and Cheap-Signal Detection of Semantic Failures in Multi-Agent LLM Pipelines

Project Ananke is a B.Tech minor project at Amity University Kolkata. It studies a failure mode of applications built from several large language model (LLM) agents: a fault in the retrieval and memory layer underneath the agents corrupts the *meaning* of what they pass to each other, while the usual infrastructure signals (error codes, response time) can stay normal. The project builds a testbed for this failure, measures how far the damage spreads, and tests whether a cheap signal that the pipeline already computes can detect it.

The work was done in two phases, in the order set by the project supervisor. Phase A reproduced a published single-agent hallucination detector as a benchmark. Phase B built the multi-agent system, ran a fault injection campaign of 1,170 runs, and compared its detection results against the Phase A benchmark.

The project's working name during the proposal stage was ChaosAI. Some file names, the GitHub repository name and the independent novelty review still use it.

| Part | Status | Where |
|---|---|---|
| Research proposal and feasibility simulator | Complete | `docs/chaosai_proposal.md`, `feasibility/` |
| Phase A: single-agent baseline | Complete, 300 questions on each of two datasets | `baseline/`, `docs/baseline_results.md` |
| Phase B: multi-agent system and campaign | Complete, 90 clean and 1,080 faulted runs | `agents/`, `chaos/`, `telemetry/`, `evaluation/`, `docs/phase_b_results.md` |
| Minor project report (LaTeX) | Complete: team thesis and one individual thesis per student | `thesis/` |

---

## Contents

1. [Project details](#project-details)
2. [Research questions](#research-questions)
3. [System overview](#system-overview)
4. [Method](#method)
5. [Results](#results)
6. [Findings and limitations](#findings-and-limitations)
7. [Repository layout](#repository-layout)
8. [Reproducing the results](#reproducing-the-results)
9. [Development history](#development-history)
10. [Documents](#documents)
11. [The proposal toolkit](#the-proposal-toolkit)
12. [Acknowledgements](#acknowledgements)

---

## Project details

| | |
|---|---|
| Institution | Amity University Kolkata |
| Department | Department of Computer Science and Engineering |
| Programme | Bachelor of Technology (B.Tech), Computer Science and Engineering, Non-Teaching Credit Course (NTCC) minor project |
| Supervisor | Mr. Tamoghna Mukherjee, Assistant Professor, Department of Computer Science and Engineering |
| Head of Department | Dr. Pronaya Bhattacharya, Associate Professor and Head of the Department of Computer Science and Engineering |
| Submission | December 2026 |

| Team member | GitHub | Main areas of work |
|---|---|---|
| Nirmalya Mandal | [@DevNiru2704](https://github.com/DevNiru2704) | Repository owner. Phase A baseline and its scaling to 300 questions, SelfCheckGPT detector, Phase B package layout and pipeline, damage scoring, SBR metric, calibration, Phase B results write-up; report Chapters 1, 3, 4 and 6 and the appendices |
| MD Ariyan Mondal | [@ariyan-cmd](https://github.com/ariyan-cmd) | Method comparison note, naive entropy fix, baseline figures and setup; HotpotQA loader and retrieval index, fault injector, telemetry, cheap-signal detectors, campaign runner, silent failure check, related-work positioning; report skeleton, bibliography, Chapters 2, 5 and 7, abstract and figures |

Every change was made on a branch tied to a GitHub issue and merged through a pull request reviewed by the other team member (see [Development history](#development-history)).

---

## Research questions

Classical monitoring watches latency, request status and error rate. These signals report whether a component *ran*, not whether its output was *right*. In a pipeline of agents built on retrieval-augmented generation (RAG), a stale index or a degraded reranker can leave all three signals normal while the content passed between agents is wrong. The project calls the extent of that spread the **semantic blast radius (SBR)** of a fault, and asks three questions:

| Question | What is measured | Answer from this campaign |
|---|---|---|
| **Propagation.** How far does damage to meaning spread from a fault, and does it grow with the strength of the fault? | SBR of each faulted run against a paired clean run | SBR rises with intensity (0.099, 0.125, 0.148), but does not track loss of answer correctness |
| **Cheap detection.** Can a signal that needs no extra model call detect the damage? | Six cheap signals calibrated against SBR and correctness | Moderate correlation (best Spearman rho = +0.403); detection below the Phase A benchmark |
| **Silence.** Do error and latency monitoring actually stay quiet? | Node error flags and per-node latency against the clean runs | Error channel fully silent (0 of 1,080 faulted runs); latency channel not silent |

### Scope of the claim

An independent novelty review of the original proposal (`docs/Novelty report ChaosAI.pdf`) found that recent work already injects faults into multi-agent LLM systems (MAS-FIRE, AgentChaos, llmmas-otel) and already measures how errors propagate between agents (MAST and others). This project therefore makes a narrower claim, set out in `docs/related_work_strands_c_d.md` and Chapter 2 of the report:

- The existing frameworks inject faults at the prompt, message and model interface layers and judge the result by end-of-run task success. None of them injects into the **retrieval and memory substrate**: the vector index, the embeddings, the reranker and the memory store.
- Project Ananke injects at that layer, measures the effect as a continuous quantity against a paired clean run, and tests whether a **cheap signal** can be calibrated against that expensive ground truth. The cheap-signal calibration is the main question; SBR is the instrument that makes it measurable.

---

## System overview

The Phase B pipeline answers HotpotQA multi-hop questions with three agents. Each agent is a separate call to the same model, `Qwen2.5-1.5B-Instruct`, which is also the Phase A model, so the two phases are not confounded by different base models.

```mermaid
flowchart LR
    Q([Question]) --> P[Planner<br/>rewrites the question<br/>as a search query]
    P --> R[(Retriever<br/>top 3 paragraphs by<br/>cosine similarity)]
    R --> RS[Researcher<br/>10 sampled answers from<br/>paragraphs and memory note]
    M[(Memory store<br/>one note per question)] --> RS
    RS --> V[Verifier<br/>10 sampled answers<br/>checked against paragraphs]
    V --> A([Final answer])

    F1{{stale vector index}} -.-> R
    F2{{embedding drift}} -.-> R
    F3{{reranker degradation}} -.-> R
    F4{{partial memory write}} -.-> M

    classDef agent fill:#e8f0fa,stroke:#1f5f8b,color:#14202e
    classDef store fill:#f1f3f5,stroke:#5b6b7d,color:#14202e
    classDef fault fill:#fde2e2,stroke:#b4531f,color:#14202e
    class P,RS,V agent
    class R,M store
    class F1,F2,F3,F4 fault
```

*Solid arrows are data flow. Dashed arrows are the four injected faults: three act on the retriever, one on the memory store. Source: `agents/pipeline.py`, `chaos/injector.py`.*

### Fault injector

Each fault has three intensities. A fault returns a corrupted copy of its input and never changes the input itself, so the clean and faulted runs of the same question can be compared side by side.

| Fault | Target | Low | Medium | High |
|---|---|---|---|---|
| Stale vector index | Vector index | Embed each paragraph with its last sentence dropped | Last 2 dropped | Last 3 dropped (at least one sentence always kept) |
| Embedding drift | Vector index | Gaussian noise of norm 0.5 times the embedding norm | 1.0 times | 2.0 times |
| Reranker degradation | Reranker | Swap the top two paragraphs | Move the top paragraph to last | Reverse the order |
| Partial memory write | Memory store | Keep the first 50% of the note | Keep the first 25% | Keep nothing |

Every node call is wrapped by a tracer (`telemetry/trace.py`) that records the node's output, its wall-clock latency and an error flag. The error flag stands in for an infrastructure failure signal such as an HTTP error code.

### Models and settings

| Setting | Value |
|---|---|
| Agent model | `Qwen/Qwen2.5-1.5B-Instruct` |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| Natural language inference (NLI) model | `microsoft/deberta-large-mnli` |
| Samples per researcher and verifier call | 10, temperature 1.0, at most 32 new tokens |
| Random seed | 20260922, shared by both phases |

---

## Method

### Paired runs

A single run says little, because two runs of the same question differ through sampling alone. Every faulted run is therefore paired with a clean run of the same question under the same seed, so the only difference between the two is the fault.

```mermaid
flowchart LR
    S([Same question,<br/>same seed]) --> C[Clean run<br/>no fault]
    S --> F[Faulted run<br/>one fault type,<br/>one intensity]
    C --> D[Compare the output<br/>of every node]
    F --> D
    D --> DM[Per-node damage<br/>D of v, from 0 to 1]
    DM --> SB[Semantic blast radius]
    F --> CS[Six cheap signals<br/>from the samples the<br/>run already drew]
    SB --> CAL[Calibration:<br/>does the cheap signal<br/>track the damage?]
    CS --> CAL
```

### Semantic blast radius

SBR adds up the damage at every node the fault can reach, weighted by how close the node is to the answer and discounted by its distance from the fault:

$$
\mathrm{SBR}(F) = \sum_{v \in A(F)} \tilde{w}(v)\, D(v)\, e^{-\lambda\, d(F,v)},
\qquad
\tilde{w}(v) = \frac{w(v)}{\sum_{u \in G} w(u)},
\qquad
w(v) = 1 - 0.6\,\frac{h(v)}{h_{\max}}
$$

where `D(v)` is the damage at node `v`, `A(F)` is the set of directed descendants of the fault's source with damage above a noise floor of 0.03, `d(F, v)` is the hop count from the source, `h(v)` is the hop count from `v` to the answer node, and `lambda` is a decay rate.

| Node | answer | verifier | researcher | retriever | memory | planner | user |
|---|---|---|---|---|---|---|---|
| Raw weight `w(v)` | 1.00 | 0.88 | 0.76 | 0.64 | 0.64 | 0.52 | 0.40 |

**The normalisation fix.** The original proposal stated that SBR lies in [0, 1], but with raw weights it does not. The novelty review identified the defect. The implementation (`evaluation/sbr.py`) normalises the weights once over *all* nodes of the graph, which keeps SBR in [0, 1] and makes every additional affected node add to the sum, and it counts only directed descendants of the fault's source. Both details were settled during review of pull request #42. Because only the source, researcher, verifier and answer can be reached from the retriever or the memory node, the highest reachable SBR is about 0.68 at `lambda = 0` and about 0.41 at `lambda = 0.35`.

### Per-node damage

| Node | Output | Damage rule (`evaluation/damage.py`) |
|---|---|---|
| Planner, answer | One text | NLI contradiction probability of the faulted text against the clean text, with the model's own clean-against-clean score subtracted and rescaled to [0, 1] |
| Researcher, verifier | Ten sampled answers | Mean of the same score, each faulted sample against the clean run's best sample |
| Retriever | Ranked paragraph indices | Rank-aware displacement of the clean top 3, normalised to [0, 1] |
| Memory | Note text | Fraction of the clean note's length that was lost |

### Cheap signals and calibration

The researcher and verifier already draw ten samples each, so the three Phase A detectors can be applied to them with NLI calls only and no extra generation. This gives six cheap signals per run:

| Detector | Computed at | What a high value means |
|---|---|---|
| Discrete semantic entropy (Farquhar et al., *Nature* 2024) | researcher, verifier | Samples spread over several meanings |
| Naive predictive entropy | researcher, verifier | Low average sample likelihood |
| SelfCheckGPT NLI score (Manakul et al., EMNLP 2023) | researcher, verifier | Other samples contradict the best sample |

Calibration (`evaluation/calibration.py`, `evaluation/check_calibration.py`):

```mermaid
flowchart TD
    A[1,080 faulted runs] --> B[Spearman correlation of each<br/>signal with SBR]
    B --> C[Best signal by absolute rho]
    C --> D1[AUROC against SBR above its median<br/>shares samples with the signal]
    C --> D2[AUROC against a wrong final answer<br/>independent label]
    C --> D3[AUROC against a fault-induced error<br/>clean correct, faulted wrong]
    D1 & D2 & D3 --> E[95% confidence intervals by<br/>cluster bootstrap over questions]
    C --> V1[Check: monotonic with intensity]
    C --> V2[Check: separates fault types]
    C --> V3[Check: stable across repeats]
```

The area under the receiver operating characteristic curve (AUROC) is the probability that a randomly chosen positive run gets a higher signal than a randomly chosen negative one: 0.5 is chance and 1.0 is perfect. Confidence intervals resample whole questions, because runs of the same question are not independent.

---

## Results

All numbers below come from the files named under each table. They are also written up in `docs/baseline_results.md`, `docs/phase_b_results.md` and Chapters 4 and 6 of the report.

### Phase A: single-agent benchmark

Semantic entropy was reproduced on two closed-book question answering datasets, 300 questions each.

| Dataset | Accuracy | Semantic entropy | Naive entropy | Cluster count | SelfCheckGPT NLI |
|---|---|---|---|---|---|
| TriviaQA | 0.393 | **0.810** (0.76 to 0.86) | 0.797 (0.74 to 0.84) | 0.805 (0.76 to 0.85) | 0.799 (0.75 to 0.85) |
| NQ-Open | 0.190 | **0.797** (0.73 to 0.86) | 0.800 (0.74 to 0.86) | 0.793 (0.73 to 0.86) | 0.826 (0.76 to 0.88) |

*AUROC for detecting a wrong answer, with 95% bootstrap confidence intervals. Source: `baseline/results/baseline_run_trivia_qa.json`, `baseline/results/baseline_run_nq_open.json`.*

![ROC curves of the four Phase A detectors on TriviaQA and NQ-Open](thesis/overall_team_thesis/figures/fig_roc_curves.png)

The semantic entropy values are close to the average of about 0.79 reported in the original paper. The paper's second result, that semantic entropy clearly beats naive entropy, is not reproduced: all four scores fall in the same band with overlapping intervals. Three problems were found and fixed during review before these numbers were produced: a naive entropy formula that was nearly constant (issue #15, pull request #16), a SelfCheckGPT score that used a three-class instead of a two-class softmax (pull request #19), and a cross-GPU re-run that reproduced every AUROC within its interval but not the ranking of the detectors.

### Phase B: SBR by fault intensity

| Scale | Low | Medium | High |
|---|---|---|---|
| Small check, 5 questions | 0.153 | 0.161 | 0.192 |
| Full campaign, 30 questions | 0.099 | 0.125 | 0.148 |

*Mean SBR. Source: pull request #42; `evaluation/results/campaign_summary.json`.*

![Mean SBR by fault intensity for each fault type](thesis/overall_team_thesis/figures/phase_b_sbr_by_intensity.png)

Mean SBR rises with intensity overall, though not for every fault type: reranker degradation is lower at high than at medium intensity. The decay rate `lambda` was fitted over the grid {0, 0.15, 0.35, 0.6, 1.0} by correlation with the drop in correctness. Every value gave a correlation between -0.014 and -0.019, so the fit does not constrain `lambda`, and the sign is the opposite of what the metric is meant to show. Faulted runs were correct 480 times out of 1,080 (44.4%), exactly the clean rate of 40 out of 90, so the faults changed intermediate outputs but not average final-answer accuracy.

### Phase B: cheap-signal calibration

| Node | Semantic entropy | Naive entropy | SelfCheckGPT NLI |
|---|---|---|---|
| Researcher | **0.403** | 0.281 | 0.374 |
| Verifier | 0.374 | 0.327 | 0.346 |

*Spearman correlation with SBR over 1,080 faulted runs. Source: `evaluation/results/calibration_check_campaign.json`.*

![Researcher semantic entropy against SBR for the 1,080 faulted runs](thesis/overall_team_thesis/figures/phase_b_cheap_signal_vs_sbr.png)

| Check | Small check (5 questions) | Full campaign (30 questions) |
|---|---|---|
| Monotonic with intensity | Holds (decreasing) | Holds (increasing) |
| Separates stale index from reranker faults | Not significant (p = 0.142) | Not significant (p = 0.623) |
| Stable across repeats | Stable | Fails (indicative only: the check compares single-run variance with the variance of three-repeat means, which biases it towards failing) |

### Phase B: silent failure check

| Group | Runs that look silent to an error and latency monitor |
|---|---|
| Degraded faulted runs (wrong answer, or SBR above the median) | 266 / 803 (33.1%) |
| Fault-induced errors (correct clean, wrong faulted) | 32 / 77 (41.6%) |
| All faulted runs | 371 / 1,080 (34.4%) |
| Clean runs (reference) | 50 / 90 (55.6%) |
| Faulted runs with any node error | **0 / 1,080** |

*A run looks silent if no node raised an error and every node's latency is inside the 5th to 95th percentile of the clean runs. Source: `evaluation/results/campaign_summary.json`.*

![Share of runs that look silent, by group](thesis/overall_team_thesis/figures/phase_b_silent_failures.png)

The rows have to be read against the clean runs, not against zero, because the latency band is a percentile of the clean runs themselves. No faulted run raised an error, so the error channel was blind to every fault. The latency channel was not: faulted runs fell outside the normal band more often than clean runs (65.6% against 44.4%).

### Comparison against Phase A

| System | Detection task | AUROC | 95% CI |
|---|---|---|---|
| Phase A, semantic entropy, TriviaQA | Wrong answer | 0.810 | 0.76 to 0.86 |
| Phase A, semantic entropy, NQ-Open | Wrong answer | 0.797 | 0.73 to 0.86 |
| Phase B, best cheap signal | SBR above the median | 0.679 | 0.604 to 0.744 |
| Phase B, best cheap signal | Wrong answer | 0.634 | 0.533 to 0.740 |
| Phase B, best cheap signal | Fault-induced wrong answer | 0.608 | 0.419 to 0.732 |

![AUROC of the best detector in each phase, with confidence intervals](thesis/overall_team_thesis/figures/phase_b_auroc.png)

The multi-agent system's cheap-signal detection does not outperform the Phase A benchmark on this data. The comparison is limited: the datasets differ (multi-hop questions with retrieved paragraphs against closed-book questions), the tasks differ (detecting fault damage against detecting a wrong answer), the campaign is smaller (30 questions against 300), and the 0.679 figure is partly circular because SBR and the signal use the same samples.

---

## Findings and limitations

**What the campaign supports**

- Faults in the retrieval and memory layer raised no errors at all: 0 of 1,080 faulted runs.
- SBR, with the normalisation fix, rises with fault intensity and stays within its range.
- All six cheap signals correlate positively with SBR at campaign scale.

**What it does not support**

- SBR did not track loss of answer correctness, and the faults left average accuracy unchanged.
- The cheap signals did not reach the Phase A detection level, and against the most targeted label the confidence interval includes chance.
- Latency was not silent under the faults, so a combined error and latency monitor would have flagged many faulted runs.

**Limitations.** One model (`Qwen2.5-1.5B-Instruct`), one campaign of 30 questions with no independent re-run, correctness scored by a loose substring match, the best signal chosen on the same runs it is scored on, and a latency band fitted on the runs it is compared against. Future work for the major project is listed in Chapter 7 of the report.

---

## Repository layout

```
chaosai/
├── agents/                 Phase B: config, HotpotQA loader, retrieval index, three-agent pipeline
├── chaos/                  Phase B: retrieval and memory fault injector
├── telemetry/              Phase B: per-run traces (output, latency, error flag per node)
├── evaluation/             Phase B: damage, SBR, cheap signals, calibration, campaign runner
│   └── results/            campaign runs (JSONL), summary and calibration results (JSON)
├── baseline/               Phase A: model client, datasets, clustering, semantic entropy,
│   │                       SelfCheckGPT, evaluation and figures
│   ├── results/            per-question results for TriviaQA and NQ-Open
│   └── figures/            entropy distributions and ROC curves
├── thesis/                 LaTeX source of the minor project report
│   ├── overall_team_thesis/   team report: chapters/, figures/, references.bib,
│   │                          make_report_figures.py
│   ├── nirmalya_thesis/       individual thesis of Nirmalya Mandal
│   ├── ariyan_thesis/         individual thesis of MD Ariyan Mondal
│   └── template/              Amity report template the theses follow
├── docs/                   proposal, results write-ups, related-work notes, references, novelty review
├── feasibility/            pre-implementation simulator of the SBR metric (synthetic, no LLM)
├── scripts/                proposal build: SVG diagram builder and Markdown to PDF
├── diagrams/, mermaid/     proposal figures (SVG) and their Mermaid sources
├── figures/                feasibility study result figures
├── requirements.txt        pinned Python dependencies
└── build.sh                rebuilds the proposal PDF
```

---

## Reproducing the results

### Environment

The code was run with Python 3.13 and 3.14 on NVIDIA laptop GPUs (RTX 5050 and RTX 4060). From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# torch is CUDA-build specific; install a build matching your driver first, for example:
pip install torch==2.14.0 --index-url https://download.pytorch.org/whl/cu130

pip install -r requirements.txt
```

The first run downloads the language, embedding and NLI models from Hugging Face. CPU-only torch works, but the campaign becomes very slow.

### Phase A

```bash
BASELINE_NUM_QUESTIONS=300 python -m baseline.evaluate                          # TriviaQA
BASELINE_DATASET=nq_open BASELINE_NUM_QUESTIONS=300 python -m baseline.evaluate # NQ-Open
python -m baseline.make_figures
```

### Phase B

```bash
python -m evaluation.campaign --questions 30 --repeats 3   # 90 clean + 1,080 faulted runs; resumes if interrupted
python -m evaluation.campaign --analyze-only               # lambda fit and silent failure check
python -m evaluation.check_calibration --campaign          # correlations, AUROC, validation checks
```

Sampling is seeded, so a run repeats exactly on the same machine. On different GPU hardware the results agree within the reported confidence intervals but are not bit-identical.

### Report

```bash
python thesis/overall_team_thesis/make_report_figures.py   # regenerates the data figures from the result files
cd thesis/overall_team_thesis      # or thesis/nirmalya_thesis, thesis/ariyan_thesis
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

The report needs a TeX distribution with `tikz`, `tocloft`, `xpatch`, `cite` and the Times font package (`mathptmx`). On Arch Linux: `texlive-basic texlive-latex texlive-latexrecommended texlive-latexextra texlive-fontsrecommended texlive-pictures`. Each thesis folder is self-contained and can also be compiled on Overleaf by uploading that folder as a project.

The individual theses have the same chapters, appendices and references as the team thesis. Only the title page, declaration, certificate and acknowledgement differ, naming one student. A change to the body text has to be made in all three folders; the data figures are regenerated into the team folder and copied to the other two.

### Proposal PDF

```bash
./build.sh
```

This reruns the feasibility simulator, its figures, the ten SVG diagrams and the proposal PDF (about two minutes, no network access needed). See [The proposal toolkit](#the-proposal-toolkit).

---

## Development history

The supervisor set two deadlines: the single-agent benchmark by mid-October, and the multi-agent comparison in November. The repository history follows them.

```mermaid
gantt
    title Project Ananke timeline (from the commit and pull request history)
    dateFormat YYYY-MM-DD
    axisFormat %d %b

    section Proposal
    Repository, proposal, diagrams, feasibility simulator :done, p1, 2026-09-16, 3d

    section Phase A
    Semantic entropy baseline, fixes, 300 questions (PR 9 to 21) :done, a1, 2026-10-07, 5d
    Mid-October deadline :milestone, m1, 2026-10-15, 0d

    section Phase B
    Pipeline, injector, telemetry, damage, SBR, calibration (PR 35 to 44) :done, b1, 2026-11-05, 4d
    Campaign analysis, silent failure, related work (PR 45 to 47) :done, b2, 2026-11-10, 1d
    Results and comparison write-up (PR 48) :done, b3, 2026-11-26, 1d

    section Report
    Skeleton, bibliography, chapters, figures, appendices (PR 61 to 73) :active, r1, 2026-11-26, 5d
```

Work was organised through GitHub issues, one per task, each assigned to one team member:

```mermaid
flowchart LR
    I[GitHub issue<br/>scoped task, one owner] --> B[Branch<br/>issue-N-short-name]
    B --> PR[Pull request<br/>Closes #N]
    PR --> R{Review by the<br/>other team member}
    R -- changes requested --> B
    R -- approved --> M[Merge to main]
    M --> T[Tracking issue<br/>checklist updated]
```

At the time of writing (30 November 2026) the history holds 114 commits on `main`, 38 merged pull requests and 32 closed issues. Tracking issues #8 (Phase A), #34 (Phase B) and #60 (report) collected the checklists for each phase. The full pull request log, with merge dates and authors, is Appendix B of the report.

| Phase | Issues | Pull requests | Key review outcomes |
|---|---|---|---|
| Phase A | #1 to #8, #15 | #9 to #21 | Naive entropy formula corrected; SelfCheckGPT switched to the paper's two-class score; scaled from 100 to 300 questions; cross-GPU re-run |
| Phase B | #22 to #34 | #35 to #48 | SBR normalised over all nodes and restricted to descendants; rank-aware retrieval damage; circularity of the SBR label made explicit; cluster bootstrap over questions; silent failure measured against the clean baseline |
| Report | #49 to #60 | #61 to #73 | Every chapter cross-checked against the result files by the other author |

---

## Documents

| Document | Contents |
|---|---|
| `thesis/overall_team_thesis/` (build with the commands above) | The minor project report: seven chapters, appendices and references |
| `thesis/nirmalya_thesis/`, `thesis/ariyan_thesis/` | Individual theses: the same report with a single-student title page, declaration, certificate and acknowledgement |
| `docs/phase_b_results.md` | Phase B results and the comparison against Phase A, with the source of every number |
| `docs/baseline_results.md` | Phase A results, discussion and limitations |
| `docs/related_work_strands_c_d.md` | Positioning against MAS-FIRE, AgentChaos, llmmas-otel and error-propagation studies |
| `docs/semantic_entropy_vs_selfcheckgpt.md` | Comparison of the two single-agent detectors |
| `docs/chaosai_proposal.md`, `docs/ChaosAI_Research_Proposal.pdf` | The original research proposal (the full long-term design, wider than the minor project) |
| `docs/Novelty report ChaosAI.pdf` | Independent prior-art review that narrowed the novelty claim |
| `docs/references.md` | Every reference used across the repository, deduplicated and checked |
| `docs/PHASE_PLAN.md`, `docs/PROGRESS_REPORT.md` | Phase A planning and progress notes |
| `baseline/README.md` | Setup and usage of the Phase A baseline |

---

## The proposal toolkit

The proposal PDF is generated from `docs/chaosai_proposal.md`, which is plain Markdown plus a small set of styled HTML blocks:

| Block | Use |
|---|---|
| `<div class="simple">` | Plain-language summary |
| `<div class="keyidea">` | Definition or central idea |
| `<div class="warn">` | Status caveat: proposed, unvalidated, to be re-checked |
| `<div class="finding">` | Result from the feasibility study |
| `<div class="note">` | Neutral aside |
| `<div class="rq">`, `<div class="contrib">` | Research question card, contribution card |
| `<div class="equation">`, `<span class="m">` | Centred equation, inline symbols |
| `<div class="pagebreak">` | Page break |

The ten proposal diagrams in `diagrams/` are built as SVG by `scripts/make_diagrams.py` (with `scripts/svgkit.py`); equivalent Mermaid sources are in `mermaid/`. The feasibility study in `feasibility/sbr_feasibility.py` is a simulator, deterministic under seed 20260824, that checked the SBR formula and the detection set-up before implementation. It is not evidence about real LLM systems and should not be cited as such.

### House style

These rules apply to the proposal, the results documents and the report:

1. No em dashes or en dashes; use a spaced hyphen.
2. Every acronym expanded on first use.
3. Nothing unvalidated stated as fact: anything not measured is labelled proposed, hypothesis or status.
4. No unverified citations: every reference was opened and checked; where an author list could not be confirmed, the entry gives title, venue and identifier only.

---

## Acknowledgements

The authors thank their supervisor, **Mr. Tamoghna Mukherjee**, Assistant Professor, Department of Computer Science and Engineering, for his guidance throughout the project and for the benchmark-first structure that shaped it, and **Dr. Pronaya Bhattacharya**, Associate Professor and Head of the Department of Computer Science and Engineering, Amity University Kolkata, for the department's support.

To refer to this work:

```
N. Mandal and M. A. Mondal, "Project Ananke: Fault Injection and Cheap-Signal Detection of Semantic Failures in Multi-Agent LLM Pipelines,"
B.Tech minor project report, Department of Computer Science and Engineering,
Amity University Kolkata, December 2026.
```
