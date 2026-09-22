# Semantic entropy vs. naive entropy: comparison report

Reproduces the core comparison from Farquhar et al. (Nature, 2024), see
`../../research_papers/farquhar-2024-semantic-entropy-nature.md` for the full paper notes.
Addresses `docs/PHASE_PLAN.md` issues #1 and #2.

## Setup

- Model: Qwen/Qwen2.5-1.5B-Instruct
- NLI model (for entailment clustering): microsoft/deberta-large-mnli
- Dataset: TriviaQA (rc.nocontext), closed-book, 100 questions, seed 20260922
- Samples per question: 10, temperature 1.0
- Full per-question output: `baseline_run.json` in this directory

## Results

| Metric | Value |
|---|---|
| Accuracy (top sampled answer matches a reference) | 0.330 |
| Semantic entropy AUROC | 0.781 |
| Naive predictive entropy AUROC | 0.270 |

## Reading these numbers

Semantic entropy's AUROC of 0.781 lands very close to the paper's own reported average of
about 0.79 across its 30 model and dataset combinations, despite this reproduction using a much
smaller model (1.5B parameters versus the paper's 7B to 70B range) and a single dataset. This
is the main result this phase set out to establish: semantic entropy separates correct answers
from wrong ones far better than chance (0.5), and that separation held up once the sample size
was large enough for the number to be meaningful, unlike the 8-question smoke test, where the
same calculation was dominated by noise.

Naive entropy's AUROC of 0.270 is below 0.5, meaning that in this run, higher naive entropy
was associated with the model being more likely correct, the opposite of what naive entropy is
supposed to indicate. This is worth reporting honestly rather than smoothing over. A plausible
explanation, not yet confirmed, is that this small model tends to phrase correct short factual
answers ("Chad", "Montgomery") in a single consistent token pattern while padding wrong answers
with extra explanatory words ("The name of the skunk in Bambi is Bullwinkle."), which changes
the length-normalized log-probability in ways that do not track correctness at all once meaning
is ignored. Confirming this would need a targeted follow-up, comparing answer length against
naive entropy directly, and is out of scope for this phase.

## Limitations

- Single model, single dataset. The paper's own strength comes from consistency across 30
  model/dataset combinations, this reproduction currently has one.
- No comparison against P(True) or the supervised embedding-regression baseline the paper also
  reports, only the naive entropy baseline.
- Correctness is scored by loose substring match against reference answers, not the paper's
  full evaluation pipeline.

A second dataset is added in `docs/PHASE_PLAN.md` issue #5 to start addressing the first
limitation.
