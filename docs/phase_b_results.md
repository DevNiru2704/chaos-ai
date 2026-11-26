# Phase B Results: the Multi-Agent System Compared Against the Baseline

This is the minor project's final artifact (`PLAN.md`): a direct comparison between the
multi-agent semantic blast radius (SBR) system and the Phase A single-agent baseline in
`docs/baseline_results.md`. Addresses GitHub issue #32.

Every number in this document traces back to a specific file in `evaluation/results/` or a
specific issue's acceptance check, named next to the number. Nothing here is written from memory.

<div class="simple"><p><b>In short.</b> A three-agent pipeline (planner, researcher, verifier)
was built, and a fault injector was added that corrupts the retrieval and memory layer underneath
it (a stale search index, noisy embeddings, a worse paragraph ranking, or a half-saved memory
note) instead of corrupting the model's own prompts or outputs. SBR measures how far the damage
from one of these faults actually spreads through the pipeline. A full run of 30 questions, each
run clean and then under all 12 fault combinations 3 times (1,170 runs total), shows that SBR
rises with fault intensity, as it should, but does not track the drop in answer correctness
(section 3.2), so its validity is still the open question. The cheap, no-extra-
generation detection signal built on top of it does <b>not</b> beat the single-agent baseline's
detection scores, and is also less stable than first thought. The clearest real finding is
elsewhere: these semantic faults damaged the intermediate node outputs without a single node
error being raised, which is the project's original premise, confirmed on the error channel but
not on the latency channel. The faults did not, however, lower aggregate final-answer accuracy on
this campaign: faulted runs were correct 480/1,080 times (44.4 percent), exactly the clean rate.</p></div>

## 1. Method summary

### 1.1 The pipeline and where faults are injected

The multi-agent system answers a HotpotQA question (a question that needs two supporting facts
from two different paragraphs, not one) by passing it through three language model (LLM) agents
in sequence. A planner rewrites the question into a search query. A retriever (not an LLM, just a
vector search) finds matching paragraphs. A researcher agent reads those paragraphs plus a
memory note and drafts an answer. A verifier agent checks the draft against the same paragraphs
and gives a final answer.

The fault injector does not touch the three agents directly. It corrupts the layer that feeds
them meaning instead: the vector index, the embeddings, the paragraph ranking, and the memory
store. This is deliberate (see `docs/related_work_strands_c_d.md`): other published fault
injectors corrupt prompts, responses, or messages between agents; none of the three closest prior
systems (MAS-FIRE, AgentChaos, llmmas-otel) corrupt this retrieval and memory substrate.

```mermaid
flowchart TB
  U["User question"] --> P["Planner agent<br/>rewrites the question as a search query"]
  P --> R["Retriever<br/>vector search over paragraphs"]
  R --> RES["Researcher agent<br/>drafts an answer from retrieved paragraphs + memory"]
  M["Memory store<br/>one saved note per question"] --> RES
  RES --> V["Verifier agent<br/>checks the draft, gives the final answer"]
  V --> A["Final answer"]

  F1(["Fault: stale_vector_index<br/>older, truncated paragraph text"]) -. corrupts .-> R
  F2(["Fault: embedding_drift<br/>noise added to paragraph embeddings"]) -. corrupts .-> R
  F3(["Fault: reranker_degradation<br/>worse paragraph order"]) -. corrupts .-> R
  F4(["Fault: partial_memory_write<br/>memory note cut short"]) -. corrupts .-> M

  style F1 fill:#fde2e2,stroke:#c0392b
  style F2 fill:#fde2e2,stroke:#c0392b
  style F3 fill:#fde2e2,stroke:#c0392b
  style F4 fill:#fde2e2,stroke:#c0392b
```

Each of the four faults has three intensities: low, medium, high. For example,
`stale_vector_index` drops the last sentence of each paragraph before embedding it at low
intensity, and up to three trailing sentences (always keeping at least one) at high intensity.

### 1.2 Paired runs: how damage is actually measured

A single run tells you very little, because two runs of the same question can differ just from
normal model sampling randomness, not from the fault. Every faulted run is therefore paired with
a clean run of the exact same question, using the exact same random seed for both, so the only
difference between the pair is the fault itself (the same idea `llmmas-otel`, one of the closest
prior systems, also uses, see `docs/related_work_strands_c_d.md`).

```mermaid
flowchart LR
  Q["Same question,<br/>same random seed"] --> C["Clean pass<br/>no fault"]
  Q --> FLT["Faulted pass<br/>one fault type + intensity"]
  C --> D["Compare every node's output,<br/>clean vs faulted"]
  FLT --> D
  D --> DMG["Per-node damage score<br/>(0 = identical, 1 = fully different)"]
  DMG --> SBR["Semantic Blast Radius (SBR)<br/>weighted, decayed sum of damage<br/>over nodes downstream of the fault"]
```

### 1.3 The SBR metric, and the bug fixed in it

SBR adds up each affected node's damage, weighted by how important that node is (closer to the
final answer counts more) and discounted by how many steps (hops) that node is downstream of the
fault, so damage further away counts less. The original proposal (`docs/chaosai_proposal.md`
Section 9.2) claimed this score always stays between 0 and 1, but the novelty review
(`docs/Novelty report ChaosAI.pdf` Section 6) and this project's own review independently found
that the claim only holds if the node weights are normalized to sum to 1 over every node in the
pipeline graph, not just over the nodes that happen to be affected on a given run. `evaluation/sbr.py`
implements the fix: weights are normalized once, over the whole graph, fixed in advance, and
distance is only counted for nodes actually downstream of the fault (not upstream nodes that
could never have been affected by it).

<div class="warn"><p><b>Status: implemented and acceptance-checked, not independently
replicated.</b> The normalization fix is implemented and its own small acceptance check (issue
#28, below) passed, but it has one implementation and one test suite, both from this project.</p></div>

## 2. Setup

| Setting | Value |
|---|---|
| Agent model (planner, researcher, verifier) | Qwen2.5-1.5B-Instruct, same as the Phase A baseline |
| Embedding model | sentence-transformers/all-MiniLM-L6-v2 |
| Natural language inference (NLI) model | microsoft/deberta-large-mnli, same as Phase A |
| Samples per researcher/verifier call | 10, same as Phase A |
| Questions | 30, from HotpotQA (multi-hop question answering: each question needs facts from two different paragraphs) |
| Fault types | 4 (`stale_vector_index`, `embedding_drift`, `reranker_degradation`, `partial_memory_write`) |
| Intensities per fault | 3 (low, medium, high) |
| Repeats per question/fault/intensity combination | 3 |
| Total faulted runs | 1,080 (30 questions x 4 faults x 3 intensities x 3 repeats) |
| Total clean runs | 90 (30 questions x 3 repeats) |
| Random seed | 20260922, same as Phase A |

Source: `agents/config.py`, `evaluation/campaign.py`, and `evaluation/results/campaign_summary.json`
(`"clean_runs": 90, "faulted_runs": 1080`).

<div class="note"><p>For scale: Phase A ran 300 questions per dataset on a simpler task (answer
from memory alone, no retrieval). Phase B runs 30 questions because each run here costs three LLM
calls plus retrieval instead of one, and the question count was deliberately kept small enough to
still give every fault type several repeats per intensity (issue #31's own scoping decision).</p></div>

## 3. SBR results

### 3.1 Does SBR separate cleanly by fault intensity?

This is issue #28's own acceptance check: a higher intensity fault should produce a higher mean
SBR. It does, at both scales tested.

| Scale | Low | Medium | High | Source |
|---|---|---|---|---|
| Small check, 5 questions | 0.153 | 0.161 | 0.192 | PR #42 (`python -m evaluation.check_sbr`) |
| Full campaign, 30 questions | 0.099 | 0.125 | 0.148 | `evaluation/results/campaign_summary.json`, `mean_sbr_by_intensity` |

Every SBR value stayed inside its required [0, 1] range at both scales.

### 3.2 Fitting lambda: the decay rate

SBR has one free parameter, `lambda` (how fast damage's weight decays with distance from the
fault). The proposal's own plan (issue #28 step 5) was to fit `lambda` against a real experiment
campaign rather than guess it, once that campaign existed. It now does.

```mermaid
flowchart LR
  G["Try every lambda in a grid:<br/>0.0, 0.15, 0.35, 0.6, 1.0"] --> C["For each lambda,<br/>compute SBR for every faulted run"]
  C --> S["Spearman correlation:<br/>SBR vs. drop in answer correctness"]
  S --> B["Pick the lambda<br/>with the strongest correlation"]
```

<div class="warn"><p><b>Status: the fit is not meaningfully constrained.</b> Every single lambda
in the grid gave a correlation between -0.014 and -0.019, essentially the same number everywhere.
`lambda=0.35` is reported as "best" only because it is the least negative of five nearly
identical values, not because it fits noticeably better than the others. Worse, the sign is
negative across the whole grid: on this campaign, a <i>higher</i> SBR went with a <i>smaller</i>
drop in answer correctness, the opposite of what the metric is supposed to show. This is the open
question for SBR's own validity, not something this document resolves.</p></div>

The aggregate numbers fit this. Faulted runs answered correctly 480/1,080 times (44.4 percent),
exactly the clean runs' 40/90 (44.4 percent, both from `campaign_runs.jsonl`). On this campaign the
faults moved intermediate node outputs (which is what SBR measures) but did not degrade the final
answer on average, so there is little correctness drop for SBR to track in the first place.

Source: `evaluation/results/campaign_summary.json`, `lambda_fit.rho_by_lambda`.

## 4. Cheap signal calibration: the headline result

The project's strongest surviving novelty claim (per the novelty review) is not SBR itself, but
whether a cheap signal, something the pipeline already computes with no extra LLM calls, can
predict SBR well enough to use as a live "something is going wrong" alarm. Six cheap signals were
tried: semantic entropy, naive entropy, and a SelfCheckGPT-style consistency score, each computed
from the researcher's and the verifier's own samples.

```mermaid
flowchart LR
  RUN["A run finishes"] --> CHEAP["Compute a cheap signal<br/>(no extra LLM calls, reuses samples<br/>the pipeline already generated)"]
  CHEAP --> THR{"Cheap signal<br/>past the threshold?"}
  THR -- yes --> ABORT["Flag as likely degraded"]
  THR -- no --> OK["Treat as healthy"]
```

### 4.1 Which signal correlates best with SBR

| Scale | Best signal | Spearman rho | p-value | Source |
|---|---|---|---|---|
| Small check, 5 questions, 60 runs | `verifier_semantic_entropy` | -0.409 | 0.00116 | `evaluation/results/calibration_check.json` |
| Full campaign, 30 questions, 1,080 runs | `researcher_semantic_entropy` | +0.403 | 2.5e-43 | `evaluation/results/calibration_check_campaign.json` |

The best-correlating signal is a different signal with the opposite sign at the two scales. The
p-values above treat every run as an independent draw, but the runs really come from only 5 or 30
questions, so the p-values are more confident than the data actually supports; read the size and
sign of rho, not the p-value's magnitude.

### 4.2 Detection performance: AUROC

The area under the receiver operating characteristic curve (AUROC) measures how well the best
signal tells apart degraded runs from normal ones; 0.5 is chance, 1.0 is perfect. A threshold
("the abort threshold") was set at the median SBR over all faulted runs. Each AUROC below comes
with a 95 percent confidence interval (CI), a range that is very likely to contain the true
value.

| Compared against | Small check (5q) | Full campaign (30q) | What this label means |
|---|---|---|---|
| SBR above the threshold | 0.345 (CI 0.215-0.437) | 0.679 (CI 0.604-0.744) | Shares the same samples as the cheap signal, so not an independent check |
| Final answer wrong | 0.497 (CI 0.322-0.756) | 0.634 (CI 0.533-0.740) | Independent label, but mostly reflects baseline question difficulty |
| Fault-induced error (correct clean, wrong under the fault) | 0.580 (CI 0.236-0.982) | 0.608 (CI 0.419-0.732) | The most targeted independent label; its confidence interval includes chance (0.5) at both scales |

Each CI is resampled by question (not by run), since the runs within one question are not
independent draws. Computed with
`evaluation.calibration.cluster_bootstrap_auroc_ci`, the same bootstrap idea Phase A's own
`bootstrap_auroc_ci` uses. Source: `evaluation/results/calibration_check.json` and
`calibration_check_campaign.json`.

The small check's 0.345 AUROC against SBR is a sign flip, not weak discrimination (the
correlation there is negative), equivalent to an AUROC of 0.655 against the flipped signal. At
campaign scale the sign is positive, so 0.679 is read directly.

### 4.3 The three validation checks, at both scales

| Check | Small check (5q) | Full campaign (30q) |
|---|---|---|
| Monotonic by intensity (score should rise or fall steadily with intensity) | Holds (decreasing: 0.884, 0.797, 0.688) | Holds (increasing: 0.299, 0.302, 0.324) |
| Discrimination between fault types (`stale_vector_index` vs `reranker_degradation` at high intensity) | Not significant (Mann-Whitney p=0.142, n=5 each) | Not significant (p=0.623, n=90 each) |
| Stability (variance across repeats of the same config, vs. variance across other configs for the same question) | Stable (0.00298 vs 0.11127) | **Fails** (0.049 vs 0.030, the opposite result) |

Source: same two JSON files as section 4.2.

<div class="warn"><p><b>Status: the stability result reverses with more data, and the fix for it
is not clean either.</b> At full scale, a cheap signal run three times on the exact same question,
fault, and intensity varies more (variance 0.049) than the same signal varies across a question's
12 different fault/intensity combinations (variance 0.030). A repeat-averaged version of the
analysis was also run (averaging each config's 3 repeats before scoring): it raises the AUROC
against the SBR threshold to 0.740, but it also picks yet another "best" signal
(`researcher_selfcheckgpt_nli`, rho=+0.466) and that signal's own monotonicity check then fails
(0.167, 0.170, 0.156, dipping at high intensity). Averaging trades the instability problem for a
monotonicity problem; it is not a fix. Source: `calibration_check_campaign.json`'s
`averaged` section.</p></div>

## 5. Silent failure check

The project's original premise is that classical infrastructure monitoring (an error raised, or
response time outside its normal range) would stay quiet while a semantic fault was doing real
damage. This was checked directly on the real campaign, and corrected once during review (PR
#46): the first version of this check compared only the degraded runs' silent rate against zero,
without noticing that some clean, healthy runs also look "silent" by the same definition, simply
because the normal range itself is a percentile of those same clean runs.

| Group | Runs that look silent (no node error, every node's latency inside its normal range) | Source |
|---|---|---|
| Degraded (wrong answer, or SBR above the threshold) | 266 / 803 (33.1 percent) | `campaign_summary.json`, `silent_failure.degraded` |
| Fault-induced error only (correct clean, wrong faulted) | 32 / 77 (41.6 percent) | `silent_failure.fault_induced` |
| All faulted runs | 371 / 1,080 (34.4 percent) | `silent_failure.all_faulted` |
| Clean runs (the baseline to compare the rows above against) | 50 / 90 (55.6 percent) | `silent_failure.clean` |
| Faulted runs with any node error at all | 0 / 1,080 | `silent_failure.faulted_runs_with_node_error` |

```mermaid
pie showData
    title Clean runs - looks silent?
    "Looks silent (55.6%)" : 50
    "Flagged by latency" : 40
```

```mermaid
pie showData
    title All faulted runs - looks silent?
    "Looks silent (34.4%)" : 371
    "Flagged by error or latency" : 709
```

Read the top rows against the bottom row, not against zero: a clean, healthy run already looks
silent 55.6 percent of the time by this definition, and faulted runs look silent only slightly
more often (34.4 percent) overall, less often, in fact, than clean runs do. So the 33.1 percent
figure for degraded runs is not, by itself, evidence that monitoring is blind to degradation.

<div class="finding"><p><b>What does hold:</b> not one of the 1,080 faulted runs raised a node
error. The error channel of classical monitoring is completely silent for every one of these four
fault types, at every intensity. <b>What does not hold:</b> the latency channel is not silent.
Faulted runs fall outside their normal latency range more often than clean runs do (65.6 percent
of faulted runs, against 44.4 percent of clean runs), so "semantic faults leave response time
unchanged" is not supported by this data, at least with this definition of "normal range."</p></div>

Note also what "damage" means here. Faulted runs were correct 480/1,080 times (44.4 percent),
exactly the clean rate of 40/90, so the faults that stayed silent on the error channel were
damaging intermediate node outputs, not the average final answer.

## 6. Comparison against Phase A

This is the deliverable itself: does the multi-agent system's cheap-signal detection, calibrated
against real measured SBR, outperform Phase A's single-agent detection numbers?

| System | Detection task | AUROC | Confidence interval |
|---|---|---|---|
| Phase A, semantic entropy, TriviaQA | Detect a wrong answer | 0.810 | 0.76-0.86 |
| Phase A, semantic entropy, NQ-Open | Detect a wrong answer | 0.797 | 0.73-0.86 |
| Phase B, best cheap signal vs. SBR threshold | Detect SBR above the median | 0.679 | 0.604-0.744 |
| Phase B, best cheap signal vs. final answer | Detect a wrong answer | 0.634 | 0.533-0.740 |
| Phase B, best cheap signal vs. fault-induced error | Detect a fault-caused wrong answer | 0.608 | 0.419-0.732 |

Source: `docs/baseline_results.md` for the Phase A row; `evaluation/results/calibration_check_campaign.json`
for the Phase B rows.

<div class="warn"><p><b>The multi-agent system's cheap-signal detection does not outperform the
Phase A baseline on this data.</b> Every Phase B AUROC is lower than both Phase A numbers, and the
most independent and most targeted of the three Phase B numbers (against fault-induced error,
0.608) has a confidence interval that includes chance (0.5). This comparison has real limits that
make it suggestive rather than definitive:</p>
<ul>
<li>Different dataset: HotpotQA (multi-hop question answering, needs two supporting facts) versus
TriviaQA and NQ-Open (closed-book question answering, answer from memory alone).</li>
<li>Different task: detecting damage from a substrate-level fault injected into a multi-agent
pipeline, versus detecting whether a single model's own generated answer is correct.</li>
<li>Much smaller campaign: 30 questions here versus 300 per dataset in Phase A.</li>
<li>The strongest Phase B number (0.679, against the SBR threshold) is not independent: SBR and
the cheap signal are both computed from the researcher's and verifier's own samples, so part of
that correlation is agreement between two measurements of the same thing, not two separate
signals agreeing.</li>
</ul></div>

For context only, not as part of the detection comparison above: the Phase B pipeline's own clean-
run accuracy was 40/90 (44.4 percent, `campaign_runs.jsonl`), higher than Phase A's accuracy on
either dataset (0.393 on TriviaQA, 0.190 on NQ-Open). The tasks differ: Phase B hands the model
retrieved paragraphs and a memory note, while Phase A is closed-book, so the accuracies are not a
like-for-like measure of the detection method.

## 7. Limitations

<div class="warn"><p><b>Status: carried forward from Phase A, still open.</b></p>
<ul>
<li>Correctness is scored by loose substring match, not a full evaluation pipeline, same as Phase
A.</li>
<li>One model only (Qwen2.5-1.5B-Instruct); the same caveat Phase A's own limitations section
carries.</li>
<li>Sampling is seeded and repeatable on one machine, but not guaranteed bit-identical across
different GPUs, same as Phase A.</li>
</ul></div>

<div class="warn"><p><b>Status: new to Phase B, open.</b></p>
<ul>
<li>The fitted decay rate (lambda) is not meaningfully constrained by this data, and its sign
points the wrong way (section 3.2).</li>
<li>The best-correlating cheap signal is not the same signal at small scale, campaign scale, or
the repeat-averaged version of the campaign scale check. Whichever one is quoted as "the" result
should be read as one candidate among several similarly-ranked signals, not a settled choice.</li>
<li>Stability fails at full scale (section 4.3); the repeat-averaged version that improves AUROC
breaks monotonicity instead, so there is no single version of this analysis where every check
holds at once.</li>
<li>The silent-failure latency band (section 5) is fit on the same 90 clean runs it is then
compared against, an in-sample comparison, not a held-out one.</li>
<li>The strongest AUROC number in the whole document (0.679, against the SBR threshold) is not
independent of the signal being evaluated, as noted in section 6.</li>
<li>This campaign ran once. None of the numbers above have a second independent run to check them
against, unlike Phase A's cross-GPU reproduction.</li>
</ul></div>

## Where everything in this document comes from

| Section | Source file(s) |
|---|---|
| SBR metric and its fix | `evaluation/sbr.py` |
| Fault injector | `chaos/injector.py` |
| Pipeline | `agents/pipeline.py`, `agents/config.py` |
| Campaign runner and setup | `evaluation/campaign.py`, `evaluation/results/campaign_summary.json` |
| Issue #28 small-scale SBR check | PR #42 body (`python -m evaluation.check_sbr`) |
| Issue #30 small-scale calibration check | `evaluation/results/calibration_check.json` |
| Issue #30 campaign-scale calibration check | `evaluation/results/calibration_check_campaign.json` |
| Silent failure check, corrected | `evaluation/results/campaign_summary.json`, PR #46 |
| Phase A comparison numbers | `docs/baseline_results.md` |
| Related-work positioning | `docs/related_work_strands_c_d.md` |
