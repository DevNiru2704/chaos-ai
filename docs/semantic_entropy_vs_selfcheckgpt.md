# Semantic Entropy vs. SelfCheckGPT: comparison note

Addresses `docs/PHASE_PLAN.md` item 3 (GitHub issue #3). Compares the two hallucination
detection methods the baseline phase draws on: semantic entropy (Farquhar et al., *Nature*,
2024) and SelfCheckGPT (Manakul, Liusie and Gales, EMNLP, 2023). Both are named in the novelty
review as the state of the art for cheap-signal hallucination detection.

## What each method measures

Both methods are zero-resource and need no external source of facts: they sample the same
model several times and treat disagreement between the samples as a warning sign. They differ
in what "disagreement" means and what unit gets a score.

**Semantic entropy** targets *confabulations*: fluent answers that are wrong and arbitrary, so
that the answer changes with irrelevant details such as the random seed. For a question, it
samples several answers (ten in the paper and in our baseline), groups them into clusters by
meaning using bidirectional entailment (two answers share a cluster if a natural language
inference, NLI, model judges that each one implies the other), and computes the entropy of the
probability mass over those clusters. This fixes the weakness of naive entropy, which treats
"Paris" and "It's Paris" as different outcomes and so confuses uncertainty about wording with
uncertainty about meaning. High semantic entropy means the answers scatter across different
meanings. The output is one number per question. For paragraph-length text, the paper first
splits the passage into factual claims, generates a question for each, and scores each question.
A discrete variant needs only the sampled text, not token probabilities.

**SelfCheckGPT** scores each sentence of a long generated passage. It draws a main response plus
extra samples (20 in the main experiments) and checks how well each sentence of the main
response is supported by the samples. Its five variants are BERTScore similarity, question
answering (a question generated from the sentence is answered from the response and from each
sample, and the answers compared), n-gram overlap, NLI (the probability that a sample
contradicts the sentence), and prompting a language model to judge support. Sentences that the
samples fail to support get a high hallucination score. The output is one number per sentence,
which can be aggregated to a passage score.

| | Semantic entropy | SelfCheckGPT |
|---|---|---|
| Unit scored | Question, or claim-level questions for long text | Sentence in a long passage |
| Agreement test | Bidirectional entailment, then entropy over meaning clusters | Per-sentence support from samples (BERTScore, question answering, n-gram, NLI, prompting) |
| Token probabilities | Used to weight clusters; the discrete variant needs none | None (fully black-box) |
| Evaluated on | TriviaQA, SQuAD, BioASQ, NQ-Open, SVAMP with 5 open models; FactualBio paragraphs from GPT-4 | 238 GPT-3 Wikipedia-style passages (1,908 sentences) |
| Headline result | Average AUROC 0.790 over 30 task and model pairs (naive entropy 0.691, P(True) 0.698, embedding regression 0.687) | Prompt variant 93.42 AUC-PR (non-factual sentences), NLI variant 92.50 |

AUROC (area under the receiver operating characteristic curve) and AUC-PR (area under the
precision-recall curve) are different metrics on different data, so the two result rows cannot
be compared with each other.

## Why the baseline uses semantic entropy

The supervisor's mandate (see `CONTEXT.md`) was to reproduce an existing single-agent method as
published and report its results as a benchmark, but did not name the method. Semantic entropy
was therefore a team choice, and the reasons below are the ones supported by the paper notes and
by how the baseline is set up.

- **Fit with the evaluation.** The baseline runs short-answer closed-book question answering
  (TriviaQA, and NQ-Open from issue #5) with a correct or incorrect label per question.
  Semantic entropy gives one score per question, so AUROC is well defined. SelfCheckGPT's
  sentence-level scores would need sentence-level factuality labels, which these datasets lack.
- **A concrete target to reproduce.** The paper reports about 0.79 average AUROC, which gives the
  reproduction a number to check against. Our seeded 300 question runs (0.810 on TriviaQA, 0.797 on
  NQ-Open) land close to it, with 118 and 57 correct answers respectively, giving 95 percent
  bootstrap intervals of 0.76 to 0.86 and 0.73 to 0.86.
- **Meaning-level uncertainty.** It scores disagreement in meaning rather than wording, which is
  the closest published analogue to the semantic blast radius idea the multi-agent phase builds
  on.

## What is worth borrowing from SelfCheckGPT

1. **A second detector for comparison, at almost no cost. Implemented (issue #8).** The NLI
   variant needs only sampled answers and an NLI model. `baseline/selfcheckgpt.py` scores the
   most probable sampled answer against the other nine, by mean NLI contradiction probability,
   reusing the entailment model the baseline already loads for clustering, so no new generation
   was needed. The contradiction probability follows the paper's formula exactly: softmax over
   only the entailment and contradiction logits, with neutral dropped, not the full three-class
   softmax an earlier version of this implementation used (caught in review on PR #19). On a
   300-question re-run of both datasets, it scores 0.799 AUROC on TriviaQA, in the middle of the
   other three main detectors (semantic entropy 0.810, naive entropy 0.797, cluster count
   0.805), and 0.826 on NQ-Open, the highest of the four there (semantic entropy 0.797, naive
   entropy 0.800, cluster count 0.793) on that run. An independent re-run of the same question
   set and seed on different GPU hardware reproduced every AUROC within interval but not this
   ranking: SelfCheckGPT NLI came out lowest of the four on NQ-Open on that hardware (0.777), so
   which detector ranks highest on NQ-Open looks like GPU-dependent noise rather than a real
   effect; see `../baseline/results/entropy_comparison_report.md` for the full cross-GPU
   comparison. Two differences
   from the paper remain: the paper uses a DeBERTa-v3-large model fine-tuned on MNLI, while the
   baseline uses `microsoft/deberta-large-mnli`, and the paper checks a separately generated main
   response against 20 samples, while this implementation checks one sample (the most probable
   one) against the other 9 for the same question.
2. **A plain agreement score.** SelfCheckGPT's consistency scores are unweighted agreement. In
   the seeded 300 question runs (after the naive entropy fix in issue #15), counting clusters
   alone gives an AUROC of 0.805 on TriviaQA and 0.793 on NQ-Open, against 0.810 and 0.797 for
   semantic entropy, with overlapping 95 percent bootstrap intervals (TriviaQA 0.76 to 0.85 vs
   0.76 to 0.86; NQ-Open 0.73 to 0.86 vs 0.73 to 0.86). These come from the `summary` fields of
   `baseline_run_trivia_qa.json` and `baseline_run_nq_open.json`. The paper also reports that its
   own frequency-only discrete variant performs similarly to the probability-weighted one. A
   frequency-only score is a fair benchmark to run alongside.
3. **Sentence-level localization.** Messages passed between agents in Phase B will be longer
   than the short answers used here. SelfCheckGPT points at which sentence is unreliable.
   Semantic entropy can do the same through claim decomposition, but our baseline does not
   implement that step.
4. **Cheap variants.** The n-gram and BERTScore variants need no NLI model, which matters if a
   detector has to run on every inter-agent message. This ties to the novelty review's emphasis
   on a cheap signal computed online without an extra language model call.

## Caveats

- The two methods were evaluated on different tasks, data and metrics, so a like for like
  comparison requires running both on our datasets.
- Neither method addresses consistent, confident errors. The semantic entropy paper states this
  limit explicitly: it detects confabulation, not errors the model repeats every time.
- Both need multiple samples per input, which multiplies inference cost.
