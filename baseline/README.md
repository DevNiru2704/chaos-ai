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
   the weaker baseline the paper compares against, the raw cluster count as a simple reference
   score, and a SelfCheckGPT-style NLI consistency score (`selfcheckgpt.py`) as a fourth
   comparison point from a different published method.
4. Score the most probable sampled answer against the question's reference answers, and report
   each detector's AUROC as a hallucination detector, i.e. how well it separates correct answers
   from wrong ones (`evaluate.py`).

## Setup

Tested with Python 3.14 on Windows 11 with an RTX 4060 (8 GB). From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows (cmd or PowerShell)
```

`torch` is CUDA-build specific. If you have an NVIDIA GPU, install a build matching your driver
first (see the comment in `requirements.txt`), for example
`pip install torch==2.14.0 --index-url https://download.pytorch.org/whl/cu130`. CPU-only torch
also works, just slower. Then:

```bash
pip install -r requirements.txt
```

**First run downloads.** The first `python -m baseline.evaluate` downloads the language model
(about 2.9 GB) and the NLI model (about 1.6 GB) from Hugging Face, plus the dataset (62 MB for
TriviaQA, 5 MB for NQ-Open). They are cached in `~/.cache/huggingface`, so later runs start
immediately. Allow roughly 5 GB of free disk space.

**Windows notes.**

- Hugging Face prints a warning that symlinks need Developer Mode. It is harmless; the cache just
  uses more disk space.
- If output is redirected to a file and a question contains a non-ASCII character, the progress
  print can crash with a `UnicodeEncodeError`. Set `PYTHONUTF8=1` (PowerShell:
  `$env:PYTHONUTF8 = "1"`) before running.

## Running it

```bash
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
questions get picked). Reproducibility is only claimed for repeated runs on the same machine.

Across different GPU hardware, exact bit-for-bit reproducibility is not guaranteed, and in
practice the divergence is substantial, not just occasional rounding noise: a same-seed,
same-question-set 300-question run compared across an RTX 5050 and an RTX 4060 produced
identical sampled answers on only 50 of 300 TriviaQA questions and 22 of 300 NQ-Open questions.
The top (most probable) answer still matched more often (246 and 157 questions), and the
correctness label matched on 291 and 288. Despite that sample-level divergence, every AUROC in
`results/entropy_comparison_report.md` reproduced within its reported 95 percent interval across
the two machines, so the run's conclusions hold even though individual answers do not match
question-by-question across different GPUs.

## Current scope

The 300-question run over TriviaQA and NQ-Open (`results/baseline_run_trivia_qa.json` and
`results/baseline_run_nq_open.json`) is documented in `results/entropy_comparison_report.md`,
addressing `docs/PHASE_PLAN.md` issues #1, #2 and #5 and the full-scale re-run from issue #8.
AUROC is reported per dataset rather than on a single benchmark. A SelfCheckGPT-style NLI
consistency score (`selfcheckgpt.py`) is computed alongside semantic entropy, naive entropy and
cluster count as a fourth comparison score, reusing the same sampled answers and NLI model with
no extra generation; see `docs/semantic_entropy_vs_selfcheckgpt.md` for the method comparison.
