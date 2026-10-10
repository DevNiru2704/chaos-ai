# Single-Agent Baseline Results

This section reports the results of reproducing an existing, published hallucination detection
method, as instructed by the supervisor before work begins on the proposed multi-agent system.
The method reproduced is semantic entropy (Farquhar et al., published in Nature in 2024; full
notes in `research_papers/farquhar-2024-semantic-entropy-nature.md`). Implementation is in
`baseline/`, addressing `PHASE_PLAN.md` issues #1, #2 and #5.

## Method summary

For each question, the system samples ten candidate answers from a language model at a
non-zero sampling temperature, so the answers can vary in wording. Answers are then grouped
into clusters by meaning rather than exact wording, using bidirectional entailment: two
answers are placed in the same cluster if each one, read as a claim, logically implies the
other, as judged by a separate natural language inference (NLI) model. Semantic entropy is the
entropy of the resulting probability distribution over clusters, where each cluster's
probability is the summed, length normalized probability of its member answers. A naive
predictive entropy is also computed as a comparison point: the mean negative per token
log-likelihood of the ten sampled answers, which does not group answers by meaning, so wording
differences alone can inflate the score. The number of meaning clusters alone is reported as an
additional simple reference score. A SelfCheckGPT-style NLI consistency score (Manakul,
Liusie and Gales, EMNLP 2023) is reported as a fourth score: the mean probability that the
other sampled answers contradict the model's top answer, reusing the same NLI model with no
extra generation (full method comparison in
`semantic_entropy_vs_selfcheckgpt.md`).
Semantic entropy is evaluated as a hallucination detector by measuring how well it separates
questions the model answered correctly from questions it answered incorrectly, using the area
under the receiver operating characteristic curve (AUROC).

<div class="warn"><p><b>Status: reproduction, not original contribution.</b> This section
reports a reproduction of a published method on a small open weight model. It establishes the
benchmark the proposed multi-agent semantic blast radius system will be compared against; it is
not itself a new result.</p></div>

## Setup

| Setting | Value |
|---|---|
| Model | Qwen2.5-1.5B-Instruct |
| Natural language inference model | microsoft/deberta-large-mnli |
| Samples per question | 10 |
| Sampling temperature | 1.0 |
| Questions per dataset | 300 |
| Random seed | 20260922 |

Two closed book question answering datasets were used, both with no supporting document
supplied to the model, which forces it to answer from parametric knowledge alone and gives it
room to produce unsupported answers: TriviaQA (the rc.nocontext configuration) and Natural
Questions Open (NQ-Open). Correctness is scored by a loose substring match between the model's
top sampled answer and the dataset's reference answers.

## Results

| Dataset | Accuracy | Semantic entropy AUROC | Naive entropy AUROC | Cluster count AUROC | SelfCheckGPT NLI AUROC |
|---|---|---|---|---|---|
| TriviaQA | 0.393 | 0.810 (0.76 to 0.86) | 0.797 (0.74 to 0.84) | 0.805 (0.76 to 0.85) | 0.799 (0.75 to 0.85) |
| NQ-Open | 0.190 | 0.797 (0.73 to 0.86) | 0.800 (0.74 to 0.86) | 0.793 (0.73 to 0.86) | 0.826 (0.76 to 0.88) |

Values in parentheses are 95 percent bootstrap confidence intervals over questions. Each
dataset has 118 and 57 correctly answered questions respectively.

Full per-question output is in `baseline/results/baseline_run_trivia_qa.json` and
`baseline/results/baseline_run_nq_open.json`. A narrative comparison is in
`baseline/results/entropy_comparison_report.md`.

<div class="warn"><p><b>Status: corrected and scaled up.</b> An earlier version of this section
reported naive entropy AUROC values of 0.270 and 0.321, from a faulty naive entropy
implementation (see issue #15), and a 100-question run per dataset. The values above are from a
single re-run with the corrected metric at 300 questions per dataset (issue #8), and add the
SelfCheckGPT NLI score, itself corrected during PR review to match the paper's two-class
normalization rather than an earlier three-class softmax (see
`semantic_entropy_vs_selfcheckgpt.md`).</p></div>

## Discussion

Semantic entropy's AUROC of 0.810 on TriviaQA and 0.797 on NQ-Open sit close to the value of
approximately 0.79 the original paper reports, averaged across its own thirty model and dataset
combinations, which used models ranging from 7 billion to 70 billion parameters. This
reproduction uses a single 1.5 billion parameter model, considerably smaller than any model in
the original study.

The paper's comparison between semantic entropy and naive entropy is still not reproduced at
this larger scale. The paper reports naive entropy at about 0.69, roughly 0.10 below semantic
entropy. Here naive entropy is within 0.02 of semantic entropy on both datasets. Tripling the
question count from 100 to 300 narrowed the 95 percent intervals from roughly 0.2 wide to
roughly 0.1 wide, but they still overlap almost completely across every score in the table, so
this data neither confirms nor refutes the paper's gap. Counting meaning clusters alone
continues to score as well as semantic entropy (0.805 and 0.793). The SelfCheckGPT NLI score,
which reuses the same sampled answers and NLI model with no extra generation, scored 0.799 on
TriviaQA and 0.826 on NQ-Open on this run, the highest of the four detectors on that dataset
here. An independent re-run of the same 300-question set and seed on different GPU hardware
(RTX 4060 versus this run's RTX 5050) reproduced every AUROC within the intervals reported, but
not this ranking: SelfCheckGPT NLI was the lowest of the four detectors on NQ-Open on that
hardware (0.777). With only two runs this is consistent with noise rather than a confirmed
cause, but at minimum it should not be read as an advantage for SelfCheckGPT NLI; see
`baseline/results/entropy_comparison_report.md` for the full cross-GPU comparison. All four
detectors remain, in practice, statistically indistinguishable from each other at this scale and
with this model, on both GPUs tested. Two explanations are plausible but untested: the short
factual answers here leave little wording variation for meaning based clustering to correct, and
the probability weighting used
here pushes semantic entropy toward the entropy of cluster frequencies, which the cluster count
and the SelfCheckGPT score already capture in different forms. Testing either would require a
targeted follow-up.

## Limitations

<div class="warn"><p><b>Status: to be extended.</b> The following gaps are open items, not yet
addressed in this phase.</p></div>

- One model only. The original paper's central claim rests on consistency across many model
  families and sizes; this reproduction has tested one 1.5 billion parameter model.
- No comparison against the paper's other baselines, P(True) or the supervised embedding
  regression method.
- Correctness is scored by loose substring match rather than the paper's full evaluation
  pipeline.
- Accuracy itself is low on both datasets (0.393 and 0.190), consistent with using a small
  model with no retrieval or supporting context, and should be read as a property of the model
  chosen for this reproduction, not of the semantic entropy method.
- AUROC differences smaller than about 0.05 should not be treated as real, even at 300
  questions per dataset.
- The SelfCheckGPT NLI score checks the top sampled answer against the other nine samples for
  the same question, not against a separately generated main response and twenty samples as in
  the original paper (see `semantic_entropy_vs_selfcheckgpt.md`).
- Sampling is seeded, so runs repeat on the same machine, but bit identical results across
  different GPUs are not guaranteed.

## Relation to the multi-agent phase

These numbers are the fixed comparison point for the proposed multi-agent semantic blast
radius system, per the supervisor's instruction captured in `CONTEXT.md`: implement and
benchmark the existing single-agent method first, then build the proposed system and compare
results directly, rather than asserting an improvement without a baseline to measure it
against.

**What this baseline shows.** Semantic entropy separates wrong answers from correct ones well
above chance, with an AUROC of 0.810 on TriviaQA and 0.797 on NQ-Open (95 percent intervals
about 0.1 wide), close to the paper's reported average of about 0.79. These are the numbers the
multi-agent system is compared against in November.

**What this baseline does not show.** That semantic entropy beats simpler scores. Naive
predictive entropy (0.797 and 0.800), the number of meaning clusters alone (0.805 and 0.793),
and the adapted SelfCheckGPT NLI score (0.799 and 0.826) all land in the same band with
overlapping intervals, so the paper's gap between semantic and naive entropy is not reproduced
at this model size. An independent re-run on different GPU hardware reproduced every AUROC
within its interval but not the NQ-Open ranking of the methods, which is consistent with noise.

**Limitations carried into the multi-agent phase:**

- One model and two datasets; the paper's claim rests on 30 model and dataset combinations.
- Correctness is a loose substring match, not the paper's full evaluation.
- No comparison against P(True) or the supervised embedding-regression baseline.
- The SelfCheckGPT score checks the top sampled answer against nine other samples, not a
  separate main response against twenty, so it is an adaptation and not the original method.
- The task is short-answer question answering, so the baseline says nothing yet about longer
  messages passed between agents, where sentence-level scoring (SelfCheckGPT's design) may
  matter.
- Sampling is repeatable on one machine but diverges across GPUs, so any later comparison
  against this baseline should be run on the same machine the baseline numbers above came from.
