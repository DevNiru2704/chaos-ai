# Progress Report: Project Ananke Phase 1 (Single-Agent Baseline)

Written as a plain-language explainer of what has been built so far, what the metrics mean, and
what the plan is through the supervisor's mid-October checkpoint. See `PLAN.md` for the full
execution roadmap and `PHASE_PLAN.md` for the issue-level breakdown this report walks through.

## What's been done so far

**Documentation phase.** The full research proposal (`chaosai_proposal.md`) and an independent
novelty/prior-art review were read in full. Every citation across both was compiled into
`references.md`, and all 57 papers, tools, and standards in that list were individually
deep-read into `research_papers/`.

**Planning phase.** `CONTEXT.md` captures who is on the team and what the supervisor actually
asked for, verified against the real meeting transcript. `PLAN.md` reconciles that mandate
against the proposal's own roadmap. `PHASE_PLAN.md` breaks the work through mid-October into 8
concrete issues split between the two collaborators.

**Implementation phase.** `baseline/` is a working reproduction of Semantic Entropy (Farquhar et
al., *Nature*, 2024), the single-agent hallucination-detection method chosen as the benchmark,
plus a SelfCheckGPT-style NLI consistency score (Manakul et al., EMNLP 2023) added as a second
comparison method. `requirements.txt` pins every dependency. The baseline has been run end to
end on both datasets at full scale (300 questions each, 10 samples per question), with results,
figures, and a results section all regenerated from that run. Issues #1 through #7 are closed;
issue #8, the mid-October deliverable itself, is in progress and tracked in the table below.

## The metrics, explained

**Semantic entropy (the main metric).** The model is asked the same question several times at a
temperature that lets it vary its answer. Some of those answers might be worded differently but
mean the same thing, for example "Paris", "It's Paris", and "The capital is Paris". Answers are
grouped by meaning rather than wording, using a separate model trained to check whether one
sentence logically implies another. Then entropy measures how spread out the model's confidence
is across those meaning groups. If most answers land in one meaning group, entropy is low and
the model is confident. If the answers split across many different meaning groups, entropy is
high and the model does not actually know, which is likely to be a hallucination. This is the
core idea of the method: a model can hallucinate confidently in different words each time, and
naive checks miss that because they only look at exact text.

**Naive predictive entropy (the comparison baseline).** The same entropy calculation without the
meaning-grouping step. It treats "Paris" and "It's Paris" as two completely different answers.
The paper reports this as the weaker method, and it is computed here specifically to show that
difference, not because it is expected to win.

**AUROC (Area Under the ROC Curve).** This is the number that tells you whether a metric is
actually useful as a detector. Sort every question by semantic entropy from lowest to highest,
and check whether the wrong answers cluster near the high-entropy end. AUROC measures that
separation as a single number from 0 to 1. A value of 0.5 means the entropy score is no better
than flipping a coin at telling correct answers from wrong ones. A value of 1.0 means perfect
separation, every wrong answer has higher entropy than every right answer. The original paper
reports about 0.79 averaged across its models and datasets, which is the bar this reproduction
is measured against.

**Accuracy.** The plain fraction of questions the model answered correctly. This is not itself a
novel metric, it is the ground truth. AUROC needs to know which questions were correct and which
were wrong before it can check whether entropy separates them; accuracy is what defines that
split.

**Cluster count.** A diagnostic number shown in the run logs, for example `clusters=5`. It states
how many distinct meaning groups the sampled answers fell into for that question. Useful for
sanity-checking the pipeline: if every question always produces exactly one cluster, something is
likely wrong with the clustering step rather than the model.

**SelfCheckGPT NLI score.** A fourth detector, borrowed from a different published
hallucination-detection paper (Manakul et al., EMNLP 2023) rather than computed fresh. It checks
whether the model's other sampled answers tend to contradict its single most likely answer,
using the same entailment-checking model already loaded for clustering, so it costs almost
nothing extra to compute. A high score means the model's own resampled answers disagree with its
top answer, another sign of a likely hallucination.

The real finding, once the run was scaled from 100 to 300 questions per dataset: all four
detectors (semantic entropy, naive entropy, cluster count, and the SelfCheckGPT score) land in
the same narrow AUROC band, 0.79 to 0.81, with overlapping confidence intervals. A second run on
different GPU hardware (by Ariyan) reproduced every AUROC within those intervals, which is
reassuring, but it also showed that which detector ranks highest or lowest on a given dataset
can flip between machines, so none of them can be shown to beat the others at this model size
and this question count, and no single detector should be read as "the best one" from either
run alone. See `baseline_results.md` and `baseline/results/entropy_comparison_report.md` for the
full numbers.

## What Phase 1 is trying to achieve

Nothing novel yet, on purpose. The supervisor's instruction, captured in `CONTEXT.md`, was
explicit: implement an existing, published method exactly as described, and report its real
performance, before touching the multi-agent system. This becomes the fixed "before" state.
Without it, any claim that the multi-agent blast-radius system improves on the baseline has
nothing to be compared against. Phase 1's entire job is to produce a credible, reproducible
number that the November comparison can be built on.

## All phases through mid-October

| # | What | Who | Status |
|---|---|---|---|
| 1 | Scale the run to 100+ questions so AUROC is meaningful | Nirmalya | Done, then scaled again to 300 |
| 2 | Naive vs. semantic entropy comparison report | Nirmalya | Done |
| 3 | Read the Semantic Entropy and SelfCheckGPT papers, write a comparison note | Ariyan | Done |
| 4 | Set up his own environment, verify the baseline runs | Ariyan | Done |
| 5 | Add a second QA dataset for cross-dataset validation | Nirmalya | Done |
| 6 | Results visualization (entropy distributions, ROC plots) | Ariyan | Done |
| 7 | Draft the baseline results section for the report | Nirmalya, Ariyan reviews | Done |
| 8 | Full benchmark run, finalize the mid-October deliverable | Both | In progress: 300-question re-run on both datasets done, SelfCheckGPT score added, deliverable package being assembled |
