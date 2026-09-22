# Phase Plan

Phase-wise breakdown of work from now through the supervisor's mid-October deadline for the
single-agent baseline, and the role split between Nirmalya Mandal and Ariyan Mondal. This is a
proposal for the two of you to confirm or adjust; nothing here has been turned into a GitHub
issue yet. See `PLAN.md` for the wider execution roadmap this fits into, and `CONTEXT.md` for
the supervisor mandate this is built against.

## Role split

**September (light load for Ariyan).** Ariyan does not yet have Claude Code, so his September
work is deliberately scoped to tasks that do not require it: reading and environment setup, not
implementation. Nirmalya builds the Phase A pipeline itself.

- **Nirmalya**: environment and dependency setup, the model client, sampling, entailment
  clustering, and the semantic entropy computation itself - the base code in `baseline/`.
- **Ariyan**: read the Semantic Entropy and SelfCheckGPT papers (already summarized in
  `research_papers/farquhar-2024-semantic-entropy-nature.md` and
  `research_papers/manakul-2023-selfcheckgpt.md`) and write a short comparison note; set up and
  verify his own local Python environment so he can start contributing code in October.

**From October (ramping up).** Once Ariyan has Claude Code, his workload increases to real
implementation and analysis work: extending the dataset coverage, building result
visualizations, and starting the Phase B (multi-agent) scaffold alongside Nirmalya.

## Issue list (proposed, not yet created)

| # | Task | Assignee | Target date |
|---|---|---|---|
| 1 | Reproduce semantic entropy on a larger TriviaQA subset (~100+ questions) | Nirmalya | ~Sep 26 |
| 2 | Add naive predictive-entropy baseline + AUROC comparison report | Nirmalya | ~Sep 29 |
| 3 | Read Semantic Entropy + SelfCheckGPT papers, write a 1-page comparison note | Ariyan | ~Sep 27 |
| 4 | Set up local environment, verify the baseline runs end to end | Ariyan | ~Sep 30 |
| 5 | Add a second QA dataset (SQuAD or NQ-Open) for cross-dataset validation | Nirmalya | ~Oct 4 |
| 6 | Results visualization (entropy distributions, AUROC plots, extending `feasibility/make_figures.py`'s pattern) | Ariyan | ~Oct 7 |
| 7 | Draft the baseline results section for the minor-project report | Nirmalya drafts, Ariyan reviews | ~Oct 10 |
| 8 | Full benchmark run and finalize the mid-October deliverable | Both | ~Oct 14 |

Dates target the supervisor's mid-October checkpoint for the single-agent baseline
(`PLAN.md`'s Phase A). They are planning targets, not commitments carved in stone - adjust as
real progress dictates.

## What "base code" means right now

Before this issue list starts, a first working version of the pipeline is pushed to `main`:
the `baseline/` module (model client, entailment clustering, semantic entropy computation,
dataset loading, and an evaluation script), `requirements.txt`, and this phase plan. That first
push is a small smoke test proving the pipeline runs end to end on a handful of questions, not
the full benchmark - the full run is issue #1 above.

## After September

Phase B (the multi-agent semantic blast radius system) does not start until the single-agent
baseline in this phase plan is complete and benchmarked, per the supervisor's mandate captured
in `CONTEXT.md`. `PLAN.md` already scopes what Phase B covers once this phase is done.
