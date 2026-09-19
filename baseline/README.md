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

## Current scope

This first version runs a small smoke test (`BASELINE_NUM_QUESTIONS` defaults to 8) to prove
the pipeline works end to end and produces `results/baseline_run.json`. AUROC is not meaningful
at that scale. The full benchmark run, on a much larger question subset, is
`docs/PHASE_PLAN.md`'s issue #1, not part of this initial push.
