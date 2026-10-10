# Semantic entropy vs. naive entropy: comparison report

Reproduces the core comparison from Farquhar et al. (Nature, 2024), see
`../../research_papers/farquhar-2024-semantic-entropy-nature.md` for the full paper notes.
Addresses `docs/PHASE_PLAN.md` issues #1 and #2, and corrects the earlier version of this report
(issue #15).

<div class="warn"><p><b>Status: corrected.</b> An earlier version of this report gave naive
entropy an area under the receiver operating characteristic curve (AUROC) of 0.270, below
chance. That number came from a faulty implementation: the score was the entropy of a softmax
over the ten samples, which sits near ln(10) = 2.303 whatever the samples say (range 2.20 to
2.30 on every question). Naive entropy is now the mean negative per-token log-likelihood of the
samples, as in the paper's baseline. All numbers below are from re-runs with the corrected
metric and seeded sampling.</p></div>

## Setup

- Model: Qwen/Qwen2.5-1.5B-Instruct
- Natural language inference (NLI) model for entailment clustering: microsoft/deberta-large-mnli
- Datasets: TriviaQA (rc.nocontext) and Natural Questions Open (NQ-Open), closed-book, 100
  questions each, seed 20260922
- Samples per question: 10, temperature 1.0
- Full per-question output: `baseline_run_trivia_qa.json` and `baseline_run_nq_open.json` in
  this directory
- Confidence intervals: 95 percent percentile bootstrap over questions, 1000 resamples

## Results

| Metric | TriviaQA | NQ-Open |
|---|---|---|
| Accuracy (top sampled answer matches a reference) | 0.320 (32 of 100) | 0.230 (23 of 100) |
| Semantic entropy AUROC | 0.800 (0.68 to 0.89) | 0.772 (0.64 to 0.88) |
| Naive entropy AUROC (length-normalized) | 0.804 (0.70 to 0.89) | 0.750 (0.61 to 0.86) |
| Naive entropy AUROC (unnormalized) | 0.796 (0.68 to 0.89) | 0.733 (0.60 to 0.85) |
| Cluster count only AUROC | 0.813 (0.70 to 0.90) | 0.764 (0.64 to 0.87) |

Mean scores confirm the direction on both datasets: wrong answers have higher naive entropy
(TriviaQA 0.54 vs 0.26, NQ-Open 0.62 vs 0.31) and higher semantic entropy (1.18 vs 0.44 and
1.62 vs 0.80) than correct ones.

## Reading these numbers

Semantic entropy separates correct from wrong answers well above chance (0.5) on both datasets,
and its AUROC of 0.80 and 0.77 is close to the paper's reported average of about 0.79 across 30
model and dataset combinations. This reproduction uses a much smaller model (1.5 billion
parameters versus the paper's 7 to 70 billion).

The paper's headline comparison is not reproduced at this scale. The paper reports naive
entropy at 0.691 on average, about 0.10 below semantic entropy. Here, naive entropy is within
0.02 of semantic entropy on both datasets, and it is slightly higher on TriviaQA. The 95 percent
intervals are about 0.2 wide and overlap almost completely, so this data cannot rank the
methods in either direction. It neither confirms nor refutes the paper's gap.

Simply counting the meaning clusters scores as well as semantic entropy on both datasets
(0.813 and 0.764). At this sample size, the probability weighting in the entropy calculation
adds no measurable value over how many different meanings the model produced.

Two explanations are plausible but not tested. First, closed-book answers here are short
phrases, so the model has few ways to reword the same answer, which leaves little for the
meaning-based clustering to correct. Second, this implementation renormalizes sample
probabilities across the ten samples before summing them by cluster, which pushes semantic
entropy toward the entropy of the cluster frequencies, the same information the cluster count
already carries. Testing either would need a targeted follow-up.

## Limitations

- One model and two datasets. The paper's strength comes from consistency across 30
  model and dataset combinations.
- Only 23 to 32 correct answers per dataset, so AUROC intervals are wide (about plus or minus
  0.1). Differences below that size should not be read as real.
- No comparison against P(True) or the supervised embedding-regression baseline the paper also
  reports.
- Correctness is scored by loose substring match against reference answers, not the paper's
  full evaluation pipeline.
- Results are reproducible on the same machine (sampling is seeded) but not guaranteed to be
  bit-identical across different GPUs.
