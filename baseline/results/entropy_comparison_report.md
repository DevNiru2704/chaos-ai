# Semantic entropy vs. naive entropy: comparison report

Reproduces the core comparison from Farquhar et al. (Nature, 2024), see
`../../research_papers/farquhar-2024-semantic-entropy-nature.md` for the full paper notes.
Addresses `docs/PHASE_PLAN.md` issues #1 and #2, corrects the earlier version of this report
(issue #15), and is the mid-October deliverable re-run at full scale (issue #8).

<div class="warn"><p><b>Status: corrected and scaled up.</b> An earlier version of this report
gave naive entropy an area under the receiver operating characteristic curve (AUROC) of 0.270,
below chance. That number came from a faulty implementation: the score was the entropy of a
softmax over the ten samples, which sits near ln(10) = 2.303 whatever the samples say (range
2.20 to 2.30 on every question). Naive entropy is now the mean negative per-token
log-likelihood of the samples, as in the paper's baseline. This version also triples the
question count, from 100 to 300 per dataset, to narrow the confidence intervals (issue #8), and
adds a SelfCheckGPT-style NLI consistency score as a fourth detector, alongside the
already-reported unnormalized naive entropy variant (see
`../../docs/semantic_entropy_vs_selfcheckgpt.md`). The SelfCheckGPT score itself was corrected
during review on PR #19: it now renormalizes the NLI model's contradiction probability over
only the entailment and contradiction logits, dropping neutral, matching the paper's formula
exactly instead of an earlier three-class softmax. All numbers below are from a single re-run
with the corrected naive-entropy metric, the corrected SelfCheckGPT formula, seeded sampling,
and the full question count; they are not directly comparable question-by-question to the
earlier 100-question report, since the question subset drawn for a given seed changes with the
requested count.</p></div>

## Setup

- Model: Qwen/Qwen2.5-1.5B-Instruct
- Natural language inference (NLI) model for entailment clustering and the SelfCheckGPT score:
  microsoft/deberta-large-mnli
- Datasets: TriviaQA (rc.nocontext) and Natural Questions Open (NQ-Open), closed-book, 300
  questions each, seed 20260922
- Samples per question: 10, temperature 1.0
- Full per-question output: `baseline_run_trivia_qa.json` and `baseline_run_nq_open.json` in
  this directory
- Confidence intervals: 95 percent percentile bootstrap over questions, 1000 resamples
- Environment this run used: Python 3.13.8, torch 2.14.0+cu130, NVIDIA GeForce RTX 5050 Laptop
  GPU (driver 590.48.01). Reproducibility across different GPU hardware is not guaranteed; see
  `../README.md`.
- Cross-GPU check: independently re-run by Ariyan Mondal on Windows 11, Python 3.14.6, torch
  2.14.0+cu130, RTX 4060 Laptop GPU, same seed and question set. See "Reading these numbers"
  below for what matched and what did not.

## Results

| Metric | TriviaQA | NQ-Open |
|---|---|---|
| Accuracy (top sampled answer matches a reference) | 0.393 (118 of 300) | 0.190 (57 of 300) |
| Semantic entropy AUROC | 0.810 (0.76 to 0.86) | 0.797 (0.73 to 0.86) |
| Naive entropy AUROC (length-normalized) | 0.797 (0.74 to 0.84) | 0.800 (0.74 to 0.86) |
| Naive entropy AUROC (unnormalized) | 0.776 (0.72 to 0.83) | 0.760 (0.68 to 0.83) |
| Cluster count only AUROC | 0.805 (0.76 to 0.85) | 0.793 (0.73 to 0.86) |
| SelfCheckGPT NLI AUROC | 0.799 (0.75 to 0.85) | 0.826 (0.76 to 0.88) |

Mean scores confirm the direction on both datasets: wrong answers have higher naive entropy
(TriviaQA 0.56 vs 0.24, NQ-Open 0.63 vs 0.27), higher semantic entropy (1.22 vs 0.43 and 1.60 vs
0.74), and a higher SelfCheckGPT NLI score (0.58 vs 0.20 and 0.66 vs 0.25) than correct ones.

## Reading these numbers

Semantic entropy separates correct from wrong answers well above chance (0.5) on both datasets,
and its AUROC of 0.81 and 0.80 is close to the paper's reported average of about 0.79 across 30
model and dataset combinations. This reproduction uses a much smaller model (1.5 billion
parameters versus the paper's 7 to 70 billion).

The paper's headline comparison is still not reproduced at this larger scale. The paper reports
naive entropy at 0.691 on average, about 0.10 below semantic entropy. Here, naive entropy is
within 0.02 of semantic entropy on both datasets. Tripling the question count did narrow the 95
percent intervals, from roughly 0.2 wide to roughly 0.1 wide, but they still overlap almost
completely across every method in the table, so this data still neither confirms nor refutes
the paper's gap.

Simply counting the meaning clusters continues to score as well as semantic entropy on both
datasets (0.805 and 0.793). The newly added SelfCheckGPT NLI score, computed from the same
sampled answers and NLI model with no new generation, lands in the same band on this run: 0.799
on TriviaQA and 0.826 on NQ-Open, the highest of the four main detectors on that dataset here.

An independent re-run of this same 300-question set and seed, on different GPU hardware (RTX
4060 versus this run's RTX 5050, run by Ariyan Mondal), reproduced every AUROC in this table
within the 95 percent intervals above, which supports the overall conclusion. It did not
reproduce the NQ-Open ranking: on that hardware SelfCheckGPT NLI was the lowest of the four main
detectors on NQ-Open (0.777), not the highest. With only two runs this is consistent with noise
rather than a confirmed cause, but at minimum it means which detector ranks highest on NQ-Open
should not be read as any detector having a real edge over the others. All four main detectors
remain, in practice, statistically indistinguishable from each other at this scale and with this
model, on
both GPUs tested.

The cross-GPU check also showed that individual sampled answers diverge far more than AUROC
stability suggests: only 50 of 300 TriviaQA questions and 22 of 300 NQ-Open questions produced
identical sampled answers on the two machines, though the top answer matched on 246 and 157
questions and the correctness label matched on 291 and 288. The seeding fix (issue #14)
guarantees repeatability on the same machine, not across different GPUs; see the updated note in
`../README.md`.

Two explanations for why semantic entropy's advantage does not show up here are plausible but
not tested. First, closed-book answers here are short phrases, so the model has few ways to
reword the same answer, which leaves little for the meaning-based clustering to correct. Second,
this implementation renormalizes sample probabilities across the ten samples before summing
them by cluster, which pushes semantic entropy toward the entropy of the cluster frequencies,
the same information the cluster count and the SelfCheckGPT score already carry in different
forms. Testing either would need a targeted follow-up.

## Limitations

- One model and two datasets. The paper's strength comes from consistency across 30
  model and dataset combinations.
- 57 to 118 correct answers per dataset at this scale; AUROC differences smaller than about 0.05
  should still not be read as real.
- No comparison against P(True) or the supervised embedding-regression baseline the paper also
  reports.
- Correctness is scored by loose substring match against reference answers, not the paper's
  full evaluation pipeline.
- The SelfCheckGPT NLI score here checks the top sampled answer against the other nine samples
  for the same question, not against a separately generated main response and twenty samples as
  in the original paper; see `../../docs/semantic_entropy_vs_selfcheckgpt.md` for the full
  comparison and the differences this introduces.
- Results are reproducible on the same machine (sampling is seeded) but not guaranteed to be
  bit-identical across different GPUs.
