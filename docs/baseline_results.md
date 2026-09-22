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
predictive entropy is also computed as a weaker comparison point: the same entropy calculation
without the meaning based clustering step, so wording differences alone can inflate the score.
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

| Dataset | Accuracy | Semantic entropy AUROC | Naive entropy AUROC |
|---|---|---|---|
| TriviaQA | 0.330 | 0.781 | 0.270 |
| NQ-Open | 0.230 | 0.766 | 0.321 |

Full per-question output is in `baseline/results/baseline_run_trivia_qa.json` and
`baseline/results/baseline_run_nq_open.json`. A narrative comparison for TriviaQA alone is in
`baseline/results/entropy_comparison_report.md`.

## Discussion

Semantic entropy's AUROC of 0.781 on TriviaQA and 0.766 on NQ-Open both sit close to the value
of approximately 0.79 the original paper reports, averaged across its own thirty model and
dataset combinations, which used models ranging from 7 billion to 70 billion parameters. This
reproduction uses a single 1.5 billion parameter model, considerably smaller than any model in
the original study, and the result still holds within a similar range on both datasets tested.
This is read as evidence that the method reproduces as described and that the result is not an
artifact of one particular dataset's question distribution.

Naive entropy's AUROC falls below 0.5 on both datasets (0.270 on TriviaQA, 0.321 on NQ-Open),
meaning that in this setup, higher naive entropy was associated with the model being more
likely correct rather than less, the opposite of its intended direction. A plausible but
unconfirmed explanation is that this small model tends to state short, correct factual answers
in a single consistent pattern, while padding incorrect answers with additional explanatory
wording, which changes the length normalized log probability in ways unrelated to correctness
once meaning is ignored. Confirming this would require a targeted follow-up comparing answer
length against naive entropy directly, which is out of scope for this phase.

## Limitations

<div class="warn"><p><b>Status: to be extended.</b> The following gaps are open items, not yet
addressed in this phase.</p></div>

- One model only. The original paper's central claim rests on consistency across many model
  families and sizes; this reproduction has tested one 1.5 billion parameter model.
- No comparison against the paper's other baselines, P(True) or the supervised embedding
  regression method, only naive entropy.
- Correctness is scored by loose substring match rather than the paper's full evaluation
  pipeline.
- Accuracy itself is low on both datasets (0.330 and 0.230), consistent with using a small
  model with no retrieval or supporting context, and should be read as a property of the model
  chosen for this reproduction, not of the semantic entropy method.

## Relation to the multi-agent phase

These numbers are the fixed comparison point for the proposed multi-agent semantic blast
radius system, per the supervisor's instruction captured in `CONTEXT.md`: implement and
benchmark the existing single-agent method first, then build the proposed system and compare
results directly, rather than asserting an improvement without a baseline to measure it
against.
