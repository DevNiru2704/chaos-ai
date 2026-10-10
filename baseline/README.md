# Single-agent baseline: semantic entropy

Reproduction of Farquhar et al., "Detecting hallucinations in large language models using
semantic entropy" (*Nature*, 2024; full notes in
`../research_papers/farquhar-2024-semantic-entropy-nature.md`). This is the single-agent
benchmark the supervisor asked for before the multi-agent blast-radius system starts (see
`../PLAN.md` and `../docs/PHASE_PLAN.md`).

## What it does

For each closed-book QA question:

1. Sample `BASELINE_NUM_SAMPLES` completions from a local language model at temperature 1.0,
   capturing each completion's sequence log-probability (`model_client.py`).
2. Cluster the completions into semantic-equivalence classes using bidirectional entailment
   under an NLI model: two answers are the same cluster if each entails the other
   (`entailment.py`).
3. Compute **discrete semantic entropy**: the entropy of the probability distribution over
   clusters, where each cluster's probability is the summed, length-normalized probability of
   its members (`semantic_entropy.py`). Also compute naive predictive entropy (no clustering) as
   the weaker baseline the paper compares against.
4. Score the most probable sampled answer against the question's reference answers, and report
   semantic entropy's AUROC as a hallucination detector, i.e. how well entropy separates correct
   answers from wrong ones (`evaluate.py`).

## Running it

```bash
source ../.venv/bin/activate   # or wherever the project venv lives
python -m baseline.evaluate
```

Configuration is entirely environment-variable driven (see `config.py`), for example:

```bash
BASELINE_NUM_QUESTIONS=100 BASELINE_NUM_SAMPLES=10 python -m baseline.evaluate
```

Default model is `Qwen/Qwen2.5-1.5B-Instruct` (small, Apache-2.0 licensed, runs on modest
hardware); default NLI model is `microsoft/deberta-large-mnli`. Both are swappable via
`BASELINE_MODEL_NAME` / `BASELINE_NLI_MODEL_NAME` without touching code.

Two closed-book QA datasets are supported, selected via `BASELINE_DATASET`: `trivia_qa`
(default) and `nq_open`. Each run writes its results to a dataset-specific file, for example:

```bash
BASELINE_DATASET=nq_open BASELINE_NUM_QUESTIONS=100 python -m baseline.evaluate
# writes results/baseline_run_nq_open.json
```

## Figures

```bash
python -m baseline.make_figures
```

Reads `results/baseline_run_<dataset>.json` for each dataset that has one and writes
`figures/fig_entropy_distributions.png` (entropy of correct vs. wrong answers) and
`figures/fig_roc_curves.png` (ROC curves for semantic entropy, naive entropy and cluster count).
Rerun it after any new `python -m baseline.evaluate` run.

## Reproducibility

Running the same `BASELINE_SEED` twice on the same machine produces identical sampled answers
and identical entropy values, since the random sampling itself is seeded (not just which
questions get picked). Exact bit-for-bit reproducibility across different GPU hardware is not
guaranteed even with a fixed seed, since floating point behavior can differ between devices;
reproducibility is only claimed for repeated runs on the same machine.

## Current scope

The 100-question run over TriviaQA (`results/baseline_run.json` from the earlier smoke test,
now superseded by `results/baseline_run_trivia_qa.json`) is documented in
`results/entropy_comparison_report.md`, addressing `docs/PHASE_PLAN.md` issues #1 and #2. The
second dataset (`nq_open`) addresses issue #5, cross-dataset validation, so the results are not
an artifact of one specific benchmark's question distribution.
