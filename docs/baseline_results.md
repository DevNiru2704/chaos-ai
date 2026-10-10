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
additional simple reference score.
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
| Questions per dataset | 100 |
| Random seed | 20260922 |

Two closed book question answering datasets were used, both with no supporting document
supplied to the model, which forces it to answer from parametric knowledge alone and gives it
room to produce unsupported answers: TriviaQA (the rc.nocontext configuration) and Natural
Questions Open (NQ-Open). Correctness is scored by a loose substring match between the model's
top sampled answer and the dataset's reference answers.

## Results

| Dataset | Accuracy | Semantic entropy AUROC | Naive entropy AUROC | Cluster count AUROC |
|---|---|---|---|---|
| TriviaQA | 0.320 | 0.800 (0.68 to 0.89) | 0.804 (0.70 to 0.89) | 0.813 (0.70 to 0.90) |
| NQ-Open | 0.230 | 0.772 (0.64 to 0.88) | 0.750 (0.61 to 0.86) | 0.764 (0.64 to 0.87) |

Values in parentheses are 95 percent bootstrap confidence intervals over questions. Each
dataset has only 32 and 23 correctly answered questions respectively, which is why the
intervals are wide.

Full per-question output is in `baseline/results/baseline_run_trivia_qa.json` and
`baseline/results/baseline_run_nq_open.json`. A narrative comparison is in
`baseline/results/entropy_comparison_report.md`.

<div class="warn"><p><b>Status: corrected.</b> An earlier version of this section reported
naive entropy AUROC values of 0.270 and 0.321. Those came from a faulty naive entropy
implementation (see issue #15) and are superseded by the values above.</p></div>

## Discussion

Semantic entropy's AUROC of 0.800 on TriviaQA and 0.772 on NQ-Open sit close to the value of
approximately 0.79 the original paper reports, averaged across its own thirty model and dataset
combinations, which used models ranging from 7 billion to 70 billion parameters. This
reproduction uses a single 1.5 billion parameter model, considerably smaller than any model in
the original study. The result is consistent with the method detecting wrong answers on both
datasets, but with intervals of roughly plus or minus 0.1 it cannot show that the AUROC matches
the paper's value, or that it is the same on the two datasets.

The paper's comparison between semantic entropy and naive entropy is not reproduced at this
scale. The paper reports naive entropy at about 0.69, roughly 0.10 below semantic entropy. Here
naive entropy is within 0.02 of semantic entropy on both datasets and slightly higher on
TriviaQA, with intervals that overlap almost completely, so this data neither confirms nor
refutes the paper's gap. Counting meaning clusters alone scores as well as semantic entropy
(0.813 and 0.764). Two explanations are plausible but untested: the short factual answers here
leave little wording variation for meaning based clustering to correct, and the probability
weighting used here pushes semantic entropy toward the entropy of cluster frequencies, which the
cluster count already captures. Testing either would require a targeted follow-up.

## Limitations

<div class="warn"><p><b>Status: to be extended.</b> The following gaps are open items, not yet
addressed in this phase.</p></div>

- One model only. The original paper's central claim rests on consistency across many model
  families and sizes; this reproduction has tested one 1.5 billion parameter model.
- No comparison against the paper's other baselines, P(True) or the supervised embedding
  regression method, only naive entropy.
- Correctness is scored by loose substring match rather than the paper's full evaluation
  pipeline.
- Accuracy itself is low on both datasets (0.320 and 0.230), consistent with using a small
  model with no retrieval or supporting context, and should be read as a property of the model
  chosen for this reproduction, not of the semantic entropy method.
- Small number of correct answers per dataset (32 and 23), so AUROC differences smaller than
  about 0.1 should not be treated as real.
- Sampling is seeded, so runs repeat on the same machine, but bit identical results across
  different GPUs are not guaranteed.

## Relation to the multi-agent phase

These numbers are the fixed comparison point for the proposed multi-agent semantic blast
radius system, per the supervisor's instruction captured in `CONTEXT.md`: implement and
benchmark the existing single-agent method first, then build the proposed system and compare
results directly, rather than asserting an improvement without a baseline to measure it
against.
