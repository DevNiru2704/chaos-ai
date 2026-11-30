# Executive Summary

Chaos engineering is the practice of deliberately breaking a running system in a controlled way, in order to find weaknesses before real users do. It was invented for distributed systems whose failures are loud: a server returns an error code, a request times out, a queue backs up, a machine runs out of memory. Every safety mechanism in the discipline, from the steady-state hypothesis to the automatic abort, assumes that when something goes wrong, some number on a dashboard moves.

<div class="simple"><p><b>In simple terms:</b> chaos engineering means intentionally causing small, controlled failures in a live system to see how it copes, in the same way a fire drill tests a building. A <i>distributed system</i> is a program split across many separate machines that talk to each other over a network. A <i>dashboard</i> here means the screens engineers watch that show whether the system is healthy.</p></div>

Systems built out of large language models do not fail that way. Consider a research assistant built from several cooperating AI agents. A planner agent breaks the user's question into steps, a research agent looks up supporting documents in a vector database, a tool agent calls an external service, a verifier agent checks the draft, and a synthesizer writes the final answer. Now suppose the vector database returns a document that is correctly formatted, arrives quickly, and is about roughly the right topic, but is two years out of date. Every service returns HTTP 200. Latency is normal. No exception is thrown. No container restarts. Nothing anywhere in the monitoring stack changes. And the answer the user receives is wrong.

<div class="simple"><p><b>In simple terms:</b> a <i>large language model</i> (LLM) is an AI system trained to produce text, such as ChatGPT or Claude. An <i>agent</i> is an LLM given a job, a set of tools, and the ability to decide what to do next. A <i>vector database</i> stores documents in a numerical form so that the system can find text with a similar meaning rather than matching exact words. <i>HTTP 200</i> is the code a web service returns to say "your request succeeded". <i>Latency</i> is how long a request takes.</p></div>

This document proposes **Project Ananke**, a research programme that treats this class of failure as a first-class object of study. The programme has one organising idea:

<div class="keyidea"><p><b>Semantic Blast Radius.</b> When a piece of corrupted meaning is injected into one component of an agentic AI system, how far does that corruption travel through the rest of the system before something rejects it, corrects it, or lets it reach the user? Can that distance be defined precisely, measured reproducibly, predicted in advance, and cut short automatically?</p></div>

The word *semantic* is doing real work here. Classical blast radius counts affected services. Semantic blast radius counts affected *claims*: how many downstream agents accepted, elaborated on, and passed along a corrupted statement, weighted by how badly the final output drifted from the truth.

The programme is organised as a closed loop:

> **inject → observe → measure → explain → predict → contain → learn → inject again**

Six components implement that loop. A semantic fault injector that corrupts meaning below the LLM API, at the retrieval, memory, and tool layers, without modifying the application's source code. An observability layer that records what happened. A ground-truth evaluator that scores the final answer against a benchmark. A graph learning model that predicts how far a fault will travel. A lightweight online detector, the semantic circuit breaker, that tries to catch dangerous degradation cheaply enough to run on every request. And an adaptive scheduler that decides which experiment to run next.

**What this document is.** An early technical proposal and research design. Nothing in it has been validated against a real agentic system yet. Every claim about what the system will achieve is marked as a hypothesis or as an item to be evaluated. The one exception is Section 20, which reports a small pre-implementation feasibility study run against a *simulator*, undertaken specifically to check that the measurement pipeline and the metric definition are implementable and internally consistent before any of the real system is built. Those numbers describe the simulator, not the world, and the section says so repeatedly.

**What is honestly novel, and what is not.** LLM-driven chaos experiment planning has been done (ChaosEater). Fault injection at the LLM API boundary has been done (AgentChaos). Fault injection into multi-agent coordination has been done (MAS-FIRE). Observational taxonomies of multi-agent failure exist (MAST). Section 3 maps this territory carefully and argues that what remains unoccupied is a narrower but defensible strip: faults in the *semantic substrate below the model API*, scored by a *propagation metric* rather than by task pass or fail, coupled to an *online cheap-signal abort mechanism*. That strip is where this proposal lives. It is also a fast-moving area, so the first hard gate of the project is a prior-art scan, and the research questions are expected to narrow after it.

<div class="pagebreak"></div>

# 1. Problem Statement

## 1.1 The assumption that chaos engineering is built on

Chaos engineering as formalised by Basiri and colleagues rests on two pillars. First, a **steady-state hypothesis**: a measurable property of the system that holds under normal operation, such as "video starts per second stays within its usual band". Second, an **automatic abort**: if the injected fault pushes that property outside the band, the experiment stops itself before users are harmed.

<div class="simple"><p><b>In simple terms:</b> before breaking anything, engineers pick one number that tells them the system is healthy, and they agree in advance to stop the experiment the moment that number looks wrong. Both pillars depend on the failure being <i>visible in a number</i>.</p></div>

Both pillars therefore assume observability. If the damage does not show up in a metric, there is no hypothesis to violate and nothing to trigger the abort.

## 1.2 Why agentic AI systems break the assumption

An agentic AI system is a pipeline of components that exchange *natural language and structured meaning*, not just bytes. A typical path looks like this:

```
user  →  planner agent  →  retriever  →  vector database
      →  research agent  →  tool server  →  verifier agent
      →  synthesizer  →  final answer
```

A fault can enter this pipeline in a form that is perfectly well-formed at every level a monitoring system inspects:

- The vector database returns five documents. The count is right, the schema is right, the response time is normal. One document is from an obsolete version of the policy being asked about.
- A tool returns `{"status": "ok", "balance": 41200, "currency": "INR"}`. The JSON validates. The number is from the wrong account.
- A memory store returns the agent's notes from a previous conversation turn. The read succeeds. The notes describe a decision the user has since reversed.
- The embedding model used at query time is one minor version ahead of the one used when the documents were indexed. Every lookup still returns something. The rankings are quietly worse.

<div class="simple"><p><b>In simple terms:</b> <i>JSON</i> is a common text format for exchanging structured data between programs. A <i>schema</i> is the agreed shape of that data, for example "there must be a field called balance and it must be a number". <i>Embeddings</i> are the lists of numbers that represent a piece of text's meaning; if two systems compute them differently, they stop agreeing on which documents are similar.</p></div>

In every one of these cases the infrastructure is healthy by every definition the infrastructure knows. The failure lives one level up, in what the payload *means*.

## 1.3 The consequence

There are two distinct problems, and it is worth separating them.

**The measurement problem.** There is currently no accepted way to say how bad a semantic fault was. "The answer was wrong" is binary and hides everything interesting: whether three agents caught the problem and one let it through, whether the corruption grew or shrank as it travelled, whether the verifier was doing anything useful at all.

**The containment problem.** The standard defence against a bad answer is to ask a strong model to judge it. That is far too slow and too expensive to run on every production request. So in practice, most deployed agentic systems have no automatic abort for semantic failure at all. They have retries and timeouts, which are defences against a category of failure that is not the dominant one.

<div class="note"><p><b>The problem in one sentence:</b> the safety apparatus of chaos engineering is blind to the dominant failure mode of the systems the industry is now shipping fastest, and there is no agreed metric for how far such a failure spreads.</p></div>

<div class="pagebreak"></div>

# 2. Motivation

## 2.1 Why now

Three things have converged.

**Agentic architectures are being deployed, not just demonstrated.** Systems that chain several LLM calls with retrieval and tool use are moving into customer support, internal search, financial summarisation, and code review. Each additional hop is another place where meaning can be corrupted and another opportunity for the corruption to be amplified rather than caught.

**Empirical evidence says these systems fail often and structurally.** The MAST study analysed more than 1,600 annotated execution traces across seven popular multi-agent frameworks and reported failure rates between roughly 41% and 87% depending on the framework, with fourteen distinct failure modes falling into three families: system design issues, inter-agent misalignment, and task verification failures. The authors argue explicitly that better base models alone will not close the gap, because many of the failures are architectural.

**Reliability engineering has not caught up.** Observability tooling for LLM systems is still stabilising. The OpenTelemetry generative-AI semantic conventions, the emerging vendor-neutral standard for describing an LLM or agent call in telemetry, remain in development status as of mid-2026 and were moved into their own repository in June 2026. Fault injection tooling for these systems is younger still.

<div class="simple"><p><b>In simple terms:</b> <i>OpenTelemetry</i> is an open standard for recording what a software system did: which components were called, in what order, and how long each took. A <i>semantic convention</i> is the agreed vocabulary for those records, so that two different tools mean the same thing by "model name" or "token count". <i>Telemetry</i> is the recorded data itself. <i>Development status</i> means the standard is not finalised and the names may still change.</p></div>

## 2.2 Why this is a good research problem rather than an engineering chore

A problem is worth a research programme when it has a measurable object, a non-obvious question, and a way to be wrong. This one has all three.

**A measurable object.** Propagation through a graph is measurable. Semantic degradation against a benchmark answer is measurable. The combination is a metric that can be defined, computed, and argued about.

**A non-obvious question.** The central empirical question is whether cheap runtime signals carry enough information about semantic correctness to serve as an automatic abort trigger. Nobody can answer that from first principles. It requires a dataset that does not exist yet.

**A way to be wrong.** The proposal makes falsifiable predictions. If the cheap signals turn out to have no predictive power beyond chance, the circuit breaker contribution fails and the finding is itself worth reporting. If a graph model does no better than a flat model, the graph contribution fails. The feasibility study in Section 20 already produced one such negative result, reported honestly there.

## 2.3 Why the resulting artefacts are useful even if some hypotheses fail

A labelled dataset of semantic fault-propagation experiments on a reproducible testbed has standalone value. A fault taxonomy that engineers can use as a checklist has standalone value. A framework-agnostic injector that other researchers can point at their own systems has standalone value. These do not depend on the machine learning components succeeding.

<div class="pagebreak"></div>

# 3. Research Gap

This section is deliberately conservative. The area is crowded and moving quickly, and the fastest way to damage this project would be to claim novelty that a reviewer can refute with a paper from last month.

## 3.1 What has already been published

<figure>
<img src="../diagrams/fig10_positioning.svg" alt="Research positioning map">
<figcaption><b>Figure 10.</b> Positioning map. The horizontal axis is where the fault enters the system; the vertical axis is what the study measures about the consequence. Existing work clusters in the lower and middle regions. The proposal targets the upper right: faults in the semantic substrate, scored by propagation structure. Placement is the author's reading of each paper's scope and is intended as an argument to be checked, not as a settled classification.</figcaption>
</figure>

**Chaos engineering foundations.** Basiri and colleagues named the discipline and set out the steady-state and abort principles. Production tooling followed: Chaos Monkey, Chaos Mesh, LitmusChaos, Gremlin, AWS Fault Injection Simulator. All of it operates on infrastructure: kill a pod, add packet loss, saturate a CPU.

**Making chaos experiments smarter.** Lineage-driven fault injection used the structure of successful executions to choose which faults to try, rather than trying them at random. Coverage-based failure injection pursued the same efficiency goal. These are the intellectual ancestors of the adaptive scheduler proposed in Section 12.

**LLMs planning chaos experiments.** ChaosEater automates the full chaos engineering cycle for Kubernetes systems using LLM agents: it formulates the hypothesis, writes the experiment, runs it, analyses the result, and proposes a fix, at a reported cost of roughly 0.2 to 0.8 US dollars and 11 to 25 minutes per cycle. This is *LLM as the experimenter*, and it is done.

**Fault injection into agent systems at the model API.** AgentChaos, accepted at ASE 2026, intercepts the HTTP interface between an agent system and its LLM provider and injects crash, omission, and value faults into content and tool-call fields. Across 65 fault configurations it reports that every system tested degraded, with pass@1 dropping by up to 50 percentage points, and that existing fault-diagnosis methods identified the fault type with under 53% accuracy. This is *fault injection at the model boundary*, and it is done.

**Fault injection into multi-agent coordination.** MAS-FIRE defines a taxonomy of fifteen fault types spanning intra-agent cognitive errors and inter-agent coordination failures, injected non-invasively through prompt modification, response rewriting and message-routing manipulation, with the explicit motivation that multi-agent systems suffer semantic failures that propagate silently without raising runtime exceptions. Applied to three multi-agent architectures, it reports that stronger foundation models do not uniformly improve robustness and that architectural topology is equally decisive, with iterative closed-loop designs neutralising over 40% of the faults that cause catastrophic collapse in linear workflows.

This is the closest prior work to the present proposal and must be positioned against carefully. Two points of separation are claimed. First, MAS-FIRE injects at the prompt, response and routing layers, that is, into the *conversation* between agents; the substrate that supplies meaning to those agents (index, embeddings, reranker, memory, tool semantics) is not its target. Second, and more importantly, its topology finding is exactly the kind of claim that a propagation *metric* would let one state quantitatively rather than as a percentage of catastrophic collapses avoided. MAS-FIRE therefore strengthens the motivation for Gap 2 rather than closing it.

**Diagnosing agent failures from telemetry.** AgentChaosBench runs five heterogeneous agentic applications coordinating over an agent-to-agent protocol and calling tools through the Model Context Protocol, injects ten types of operational fault at the tool, model, guardrail and inter-agent boundaries, and releases 275 sanitised traces (250 faulty, 25 controls) with each faulty trace aligned to the no-fault execution of the same input. Its zero-shot baselines reach only 13.6% to 19.2% top-1 fault-type accuracy for local detectors and 24.8% for a frontier model, with joint type-and-location identification topping out at 22%.

Two features of that design are worth borrowing outright: the paired faulty and no-fault execution on identical input, which this proposal adopts in Section 17.2, and the practice of holding out fault labels from the diagnosis input. Its low baseline accuracies are also a useful calibration on expectations, since they indicate that diagnosis from a single trace is genuinely hard.

**Observational failure taxonomies.** MAST derives fourteen failure modes from real traces without injecting anything. Barnett and colleagues catalogued seven failure points in retrieval-augmented generation systems from three industrial case studies.

**Chaos engineering for LLM multi-agent systems as a research direction.** A CAIN 2025 doctoral symposium contribution proposes exactly this framing, covering hallucinations, agent failures, and communication failures.

<div class="simple"><p><b>In simple terms:</b> <i>Kubernetes</i> is the standard software for running many small services across a cluster of machines. <i>pass@1</i> means the fraction of tasks the system got right on its first attempt. <i>Model Context Protocol</i> (MCP) is a standard way for an AI agent to call external tools. A <i>doctoral symposium</i> paper is a short early-stage description of a PhD plan, not a finished result.</p></div>

## 3.2 What that leaves

Reading the above honestly, three things are *not* covered by the work listed, and together they define the gap this proposal claims.

**Gap 1: the substrate below the model API.** AgentChaos owns the HTTP boundary between the agent and the LLM. MAS-FIRE owns prompts and responses. Neither injects into the infrastructure that *supplies meaning* to the model: a stale vector index, an embedding-model version skew between the time documents were indexed and the time they are queried, a silently truncated context window, a degraded reranker, a memory store that persisted only half a write, an MCP tool that returns a schema-valid but semantically wrong result. Corrupting those is a different operation with different mechanics, and it is where a large share of real production incidents in retrieval systems originate.

**Gap 2: propagation as the unit of measurement.** The studies above measure *outcome*: did the task succeed, can we localise the fault. None defines a metric for *how far* a corrupted claim travelled and how much it decayed on the way. That is a graph-structured quantity with an obvious visualisation and a clean formulation, and it is the headline contribution proposed here.

**Gap 3: online containment.** Every framework above is an offline evaluation harness. None asks whether a corrupted claim can be caught *at runtime, cheaply enough to run on every request*, and used to trigger an abort in the way classical chaos engineering's steady-state monitor does. That question is empirical, it is the strongest of the three, and it is the one most likely to interest a reliability engineering venue.

<div class="warn"><p><b>Status: to be re-checked.</b> This gap statement reflects a literature scan performed in August 2026. The area has produced several directly relevant papers within the last twelve months, including two within the last six. Phase 0 of the roadmap allocates two weeks to a systematic prior-art scan, and the research questions below should be treated as provisional until that scan is complete. If a paper appears that closes Gap 2 or Gap 3, the honest response is to narrow the contribution rather than to argue around it.</p></div>

## 3.3 Relationship to the closest prior work

| Prior work | Where it injects | What it measures | What Project Ananke adds |
|---|---|---|---|
| Chaos Mesh, LitmusChaos, ChAP | Pods, network, CPU | Availability, latency, error rate | A fault class those tools cannot express |
| ChaosEater | Infrastructure, via LLM-written experiments | Whether the steady state held | Faults the steady state cannot see |
| AgentChaos | LLM API responses | Task pass rate, diagnosis accuracy | Injection below the API; propagation metric |
| MAS-FIRE | Prompts, responses, coordination | Reliability and recovery per fault type | Retrieval and memory substrate; a graph metric; online abort |
| AgentChaosBench | Tools, agent-to-agent messages | Fault detection and localisation from traces | Prediction before injection; containment during execution |
| MAST | Nothing, observational only | Prevalence of failure modes | Controlled causation instead of correlation |

<div class="pagebreak"></div>

# 4. Research Questions

Five questions, ordered so that each depends on the ones above it.

<div class="rq">
<p class="rq-id">RQ1 &nbsp;&nbsp; Semantic fault propagation</p>
<p>How do semantic faults injected into retrieval, tool outputs, memory, embeddings, and inter-agent messages propagate through a multi-agent system, and under what conditions does a downstream agent detect, correct, absorb, or amplify the corruption?</p>
<p class="rq-why"><b>Why it comes first:</b> until propagation behaviour is characterised empirically, there is nothing to define a metric over.</p>
</div>

<div class="rq">
<p class="rq-id">RQ2 &nbsp;&nbsp; Semantic blast radius</p>
<p>Can semantic blast radius be defined formally as a function of graph structure and observed answer-quality degradation, in a way that is reproducible across runs, sensitive to fault intensity, and more informative than a binary task-success label?</p>
<p class="rq-why"><b>Why it matters:</b> this is the headline conceptual contribution. A metric that fails to discriminate is a negative result worth reporting.</p>
</div>

<div class="rq">
<p class="rq-id">RQ3 &nbsp;&nbsp; Detection from cheap signals</p>
<p>Can inexpensive runtime signals, computable without an additional LLM call, predict expensive ground-truth answer degradation accurately enough to be useful as an online safety mechanism, and at what cost in latency and false positives?</p>
<p class="rq-why"><b>Why it is the strongest question:</b> it is genuinely open, cheaply falsifiable, and directly useful to practitioners.</p>
</div>

<div class="rq">
<p class="rq-id">RQ4 &nbsp;&nbsp; Circuit breaking</p>
<p>Can a semantic circuit breaker built on those signals reduce the fraction of corrupted claims that reach the user, and what is the trade-off curve between reduction in harmful output, false-abort rate, and added latency?</p>
<p class="rq-why"><b>Why it is separate from RQ3:</b> a predictor with good AUC can still be useless as a control mechanism if the operating point that catches real failures also aborts too many good answers.</p>
</div>

<div class="rq">
<p class="rq-id">RQ5 &nbsp;&nbsp; Experiment selection</p>
<p>Can adaptive experiment selection discover distinct semantic failure modes using fewer experiments, and less token expenditure, than random or rule-based selection?</p>
<p class="rq-why"><b>Why it matters practically:</b> every chaos experiment on an LLM system costs real money in tokens, so experiment efficiency is a first-class concern rather than an optimisation afterthought.</p>
</div>

## 4.1 Sub-questions worth separating

- **RQ2a.** Is the decay of semantic damage with graph distance better described by an exponential, a linear, or a threshold function? The choice should be fitted, not assumed.
- **RQ3a.** Which individual signal contributes most, and does combining signals beat the best single signal by enough to justify the extra computation?
- **RQ4a.** Does placing the breaker at an intermediate agent rather than at the final output improve containment, and by how much?
- **RQ5a.** Does a cost-aware objective that prices tokens change which experiments the scheduler picks, compared with a pure novelty objective?

<div class="pagebreak"></div>

# 5. Hypotheses

Each hypothesis below is a statement the project intends to **test**, not a finding. Each is paired with the observation that would falsify it, because a hypothesis that cannot be refuted is not doing any work.

<table class="hyp">
<thead><tr><th style="width:7%">ID</th><th style="width:48%">Hypothesis (to be tested)</th><th style="width:45%">What would falsify it</th></tr></thead>
<tbody>
<tr><td><b>H1</b></td>
<td>Semantic faults propagate across multiple agents while infrastructure-level observability remains within its normal operating band.</td>
<td>Injected semantic faults produce a detectable shift in latency, error rate, or resource metrics large enough for a conventional alerting threshold to fire.</td></tr>
<tr><td><b>H2</b></td>
<td>Blast radius is predicted more accurately from runtime telemetry combined with topology than from either alone.</td>
<td>A model using only runtime features, or only topology, matches or beats the combined model within confidence intervals.</td></tr>
<tr><td><b>H3</b></td>
<td>Embedding drift, retrieval-score distribution shift, self-consistency variance, and tool-call behaviour are usable predictors of semantic degradation.</td>
<td>All candidate signals have cross-validated ROC-AUC statistically indistinguishable from 0.5 on real traces.</td></tr>
<tr><td><b>H4</b></td>
<td>A semantic circuit breaker can cut the fraction of corrupted claims reaching the output at an acceptable false-abort rate and added latency.</td>
<td>No threshold exists at which recall is materially above the trivial baseline without an operationally unacceptable false-positive rate.</td></tr>
<tr><td><b>H5</b></td>
<td>Adaptive experiment selection finds a given number of distinct failure modes with fewer experiments than random selection.</td>
<td>Discovery curves for adaptive and random selection overlap within confidence intervals across seeds.</td></tr>
<tr><td><b>H6</b></td>
<td>An intermediate verifier agent contains only part of the damage: it reduces but does not eliminate the residue reaching the output.</td>
<td>Verification is either near-perfect (residue indistinguishable from zero) or has no measurable effect.</td></tr>
</tbody>
</table>

<div class="warn"><p><b>Reading note.</b> None of H1 to H6 has been tested on a real agentic system. Section 20 reports simulator evidence that H1, H3 and H6 are at least *constructible*, meaning a system with those properties can exist and can be measured; that is a very different and much weaker claim than showing that real systems have them.</p></div>

<div class="pagebreak"></div>

# 6. Proposed System

## 6.1 What the reader should picture

Imagine a laboratory bench. On the bench sits a small but complete AI research assistant built from six cooperating agents, a document store, a tool server, and a memory service. Around it sits the apparatus: a device that can corrupt any message passing between the parts, a set of instruments that record everything that happened, a reference answer key, and a controller that decides which corruption to try next and writes down what happened each time.

<div class="simple"><p><b>In simple terms:</b> the project builds a small AI system on purpose so it can be broken on purpose, and then builds the instruments to measure exactly what breaking it does.</p></div>

## 6.2 The seven parts

| # | Component | What it does | Why it exists |
|---|---|---|---|
| 1 | **Agentic testbed** | A multi-agent retrieval-augmented application with genuine dependencies | Gives faults somewhere to travel |
| 2 | **Semantic fault injector** | Rewrites the *meaning* of payloads in flight, at the proxy layer | Creates the failures nobody else can create |
| 3 | **Observability layer** | Records spans, metrics, and the full execution graph per request | Turns each run into data |
| 4 | **Semantic evaluator** | Scores the final answer against a benchmark key | Provides ground truth that is not an LLM opinion |
| 5 | **Analysis layer** | Graph model, causal discovery, LLM explanation | Turns data into prediction and understanding |
| 6 | **Semantic circuit breaker** | Computes a cheap risk score online and can abort | Turns prediction into protection |
| 7 | **Adaptive scheduler** | Chooses the next experiment | Turns a combinatorial space into a feasible campaign |

## 6.3 Design commitments

**Framework-agnostic by construction.** The injector is a proxy, not a plugin. It intercepts traffic on the wire rather than hooking into a specific agent framework's internals. If the project's results only hold for one framework, they are worth much less.

<div class="simple"><p><b>In simple terms:</b> a <i>proxy</i> is a piece of software that sits in the middle of a conversation between two programs and can read or change what passes through, like a translator standing between two people. Using a proxy means the AI application itself does not have to be modified at all.</p></div>

**Ground truth never comes from an LLM.** Semantic scores used as labels come from benchmark answer keys and deterministic metrics. LLM judgement may be used to *explain* a result in prose, never to establish that the result is true. This is the single most important methodological rule in the project.

**The LLM is not the contribution.** An LLM appears in the analysis layer to turn traces into readable failure hypotheses. That is a convenience. If it were removed, the research would still stand.

**Safety by default.** Every experiment runs in an isolated namespace with resource limits and an automatic abort. Section 25 covers this in detail.

<div class="pagebreak"></div>

# 7. Architecture

## 7.1 The whole system

<figure>
<img src="../diagrams/fig01_architecture.svg" alt="Project Ananke system architecture">
<figcaption><b>Figure 1.</b> Project Ananke architecture. Blue elements are the control and analysis plane, rust elements perform fault injection and containment, green elements perform measurement against ground truth. The fault injector sits as a transparent interception layer between the agents and the services that supply them with meaning, so no application code changes. Every request produces one row in the experiment dataset, which in turn trains the analysis layer, which in turn steers the next experiment.</figcaption>
</figure>

Reading the figure from the top: a user request enters the agent orchestrator, which dispatches work to the planner, research, and verifier agents. Those agents call the retriever, tool server, and memory store, and those in turn call the vector database, external APIs, and state store. The **semantic fault injector** sits on the wires between the agents and their services. To the agents it looks like the service; to the service it looks like the agent. It can pass a payload through untouched, or it can rewrite it according to a fault specification.

On the right, the **OpenTelemetry collector** receives spans from every component and forwards them to Prometheus for metrics and Jaeger for traces. Separately, a **semantic evaluator** scores the final answer against the benchmark key. Those two streams meet in the analysis layer.

<div class="simple"><p><b>In simple terms:</b> a <i>span</i> is one recorded step of work, such as "the retriever spent 40 milliseconds fetching 5 documents". A <i>trace</i> is the whole tree of spans for one user request. <i>Prometheus</i> stores numeric measurements over time; <i>Jaeger</i> stores and displays traces. Together they answer "what happened, in what order, and how long did it take".</p></div>

At the bottom, the **adaptive scheduler** reads the fault catalogue, picks the next experiment, and instructs the injector. Every completed run is written into the experiment dataset, which feeds the analysis layer, which updates the risk model, which informs both the circuit breaker and the scheduler. The loop closes.

## 7.2 The research loop

<figure>
<img src="../diagrams/fig02_closed_loop.svg" alt="Closed-loop research cycle">
<figcaption><b>Figure 2.</b> The closed-loop research cycle. The three highlighted stages are where the machine learning contributions sit. Each full turn of the loop produces one labelled experiment record; a campaign is thousands of turns.</figcaption>
</figure>

This loop is what distinguishes a research programme from a tool. A tool injects faults. A research programme injects a fault, measures the consequence, updates a model of the system, and uses that model to choose a better next fault. The feedback is the contribution.

## 7.3 How a single fault is injected

<figure>
<img src="../diagrams/fig03_injection_pipeline.svg" alt="Semantic fault injection pipeline">
<figcaption><b>Figure 3.</b> The path of one corrupted signal. Note what does not change: the status code, the response time, the schema, the absence of exceptions. Only the meaning changes. Ground truth for the final answer comes from a benchmark key, never from a model's opinion.</figcaption>
</figure>

## 7.4 End-to-end data flow

<figure>
<img src="../diagrams/fig07_dataflow.svg" alt="End-to-end data flow">
<figcaption><b>Figure 7.</b> Data flow from fault catalogue to circuit breaker. The two dashed return paths are the closed-loop elements: the risk model updates the scheduler's policy, and the scheduler configures the next injection. Solid arrows carry data; dashed arrows carry control.</figcaption>
</figure>

<div class="pagebreak"></div>

# 8. Semantic Fault Taxonomy

A taxonomy is not a list of bugs. It is a claim that the space of faults has structure, and that the structure predicts something. The taxonomy below is organised by *where meaning is corrupted*, because the working hypothesis is that the injection layer determines how far the damage travels.

Each entry gives the fault, a concrete example, and what makes it hard to see.

## 8.1 Retrieval-layer faults

| Fault | Concrete example | Why monitoring misses it |
|---|---|---|
| **Stale retrieval** | The index still holds last year's refund policy; the current one was never re-indexed | The document is returned quickly and correctly; only its date is wrong |
| **Incorrect retrieval** | A document about a similarly named product ranks first | Relevance looks plausible to every automated check short of reading it |
| **Embedding drift** | Documents were indexed with embedding model v1, queries use v1.1 | Every query still returns k results; the results are just quietly worse |
| **Reranker degradation** | The reranker mis-orders results, pushing the correct passage to position 9 | The correct answer is technically retrieved, just not read |
| **Context truncation** | The retrieved passage is cut at the token limit, removing the qualifying clause | The truncation is silent and the remaining text reads as complete |

<div class="simple"><p><b>In simple terms:</b> a <i>reranker</i> is a second, more careful model that reorders search results after a fast first pass. <i>Indexing</i> means processing documents in advance so they can be searched. A <i>token</i> is roughly a word-piece; models can only read a fixed number of them at once, so long text gets cut.</p></div>

## 8.2 Tool-layer faults

| Fault | Concrete example | Why monitoring misses it |
|---|---|---|
| **Tool output corruption** | A currency conversion tool returns a correct-looking number computed at yesterday's rate | Schema valid, HTTP 200, plausible magnitude |
| **Tool partial failure** | A response omits an optional field the agent silently treats as absent-means-zero | Optional fields are optional; nothing is technically wrong |
| **MCP semantic fault** | An MCP tool returns a valid record for the wrong entity | Contract satisfied at every level except meaning |
| **Delayed semantic response** | The correct result arrives after the agent has already committed to a plan | Neither slow enough to time out nor fast enough to matter |

## 8.3 Memory and state faults

| Fault | Concrete example | Why monitoring misses it |
|---|---|---|
| **Memory corruption** | Stored conversation state records a decision the user reversed | A successful read of wrong data looks exactly like a successful read |
| **Memory staleness** | The agent recalls a fact that was true at turn 3 and false by turn 9 | Reads succeed; the data is simply old |
| **Partial write** | A multi-field state update is persisted halfway | Each field individually validates |

## 8.4 Inter-agent faults

| Fault | Concrete example | Why monitoring misses it |
|---|---|---|
| **Agent message corruption** | A handoff message drops the constraint "only for accounts opened after 2024" | The message is well-formed and shorter, which looks like a summary |
| **Prompt context mutation** | A system instruction is dropped when the context is assembled | Nothing errors; the agent simply behaves as if the rule did not exist |
| **Hallucinated intermediate result** | An agent asserts an unsupported fact that downstream agents treat as given | Confidently stated text is indistinguishable from grounded text at the transport layer |

## 8.5 How the taxonomy will be used

Three ways. As the **action space** for the scheduler in Section 12. As the **stratification variable** in the experiment matrix in Section 17, so that results can be reported per fault family rather than pooled. And as a **checklist artefact** in its own right: a practitioner can read the tables above and ask "does my system defend against this one", which is useful independently of every research claim in this document.

<div class="warn"><p><b>Status: proposed and incomplete.</b> Fifteen fault types are listed. This is certainly not exhaustive, and the taxonomy should be revised after the Phase 4 dataset campaign reveals which types actually produce distinguishable propagation behaviour. A taxonomy whose categories do not separate empirically is a bad taxonomy, however tidy it looks.</p></div>

<div class="pagebreak"></div>

# 9. Semantic Blast Radius

## 9.1 The intuition first

Classical blast radius answers: *how many services went down*. Semantic blast radius answers: *how many agents believed the lie, and how much did it matter by the time it reached the user*.

<div class="simple"><p><b>In simple terms:</b> imagine a rumour passed along a chain of people. Blast radius asks how many people repeated it, how distorted it became at each retelling, whether anyone in the chain said "wait, that does not sound right", and how wrong the version that reached the last person was.</p></div>

## 9.2 Formal definition

<figure>
<img src="../diagrams/fig04_blast_radius.svg" alt="Semantic blast radius over an agent graph">
<figcaption><b>Figure 4.</b> One request, one injected fault. The fault enters at the vector database (d = 0). Damage D is observed at each downstream node. The verifier at d = 3 rejects part of the claim, which is why damage falls sharply there, but the residue still shapes the final answer. This partial-containment behaviour is what hypothesis H6 predicts and what the metric must be able to express.</figcaption>
</figure>

Represent one execution of the agentic system as a directed graph <span class="m">G = (V, E)</span>, where <span class="m">V</span> is the set of components that handled the request and an edge <span class="m">(u, v)</span> means that <span class="m">v</span> consumed content produced by <span class="m">u</span>. Let:

<div class="deflist">
<p><span class="m">F</span> &nbsp; the injected fault, located at source node <span class="m">s(F) &isin; V</span></p>
<p><span class="m">D(v) &isin; [0, 1]</span> &nbsp; observed semantic damage at node <span class="m">v</span>, defined as the drop in a semantic fidelity score at <span class="m">v</span> relative to the fault-free baseline for the same input</p>
<p><span class="m">w(v) &isin; [0, 1]</span> &nbsp; importance weight of node <span class="m">v</span>, reflecting how much a corruption at <span class="m">v</span> can affect the user</p>
<p><span class="m">d(F, v)</span> &nbsp; graph distance in hops from <span class="m">s(F)</span> to <span class="m">v</span></p>
<p><span class="m">&lambda; &gt; 0</span> &nbsp; a decay rate, fitted from data rather than assumed</p>
</div>

The proposed metric is:

<div class="equation">
<p class="eq">SBR(F) &nbsp;=&nbsp; &Sigma;<sub>v &isin; V</sub> &nbsp; w(v) &middot; D(v) &middot; e<sup>&minus;&lambda; &middot; d(F, v)</sup></p>
<p class="eqnote">Proposed metric. The functional form is a starting point, not a result. RQ2a asks whether exponential decay is the right shape.</p>
</div>

Alongside the scalar, the following structural descriptors are recorded for every experiment, because a single number hides too much:

- **Affected-node count**: the number of nodes with <span class="m">D(v)</span> above a noise floor
- **Propagation depth**: the maximum hop distance at which damage is still observed
- **Propagation breadth**: the number of distinct downstream branches reached
- **Final-answer degradation**: the drop in benchmark answer quality
- **Time to detection**: elapsed time from injection to the first component whose behaviour indicates the corruption was noticed
- **Time to containment**: elapsed time from injection to the point where damage stops increasing

## 9.3 Why each term is there

**Why weight by importance.** Corrupting the synthesizer, one hop from the user, is not equivalent to corrupting a reranker five hops upstream that the verifier will probably catch. Without <span class="m">w(v)</span> the metric would treat them the same.

**Why decay with distance.** A metric that simply summed damage would reward faults that touch many nodes lightly over faults that destroy one critical node. The decay term encodes the intuition that damage observed far from the source is partly attributable to intermediate components rather than to the original fault.

**Why measure damage rather than just counting nodes.** A node that received a corrupted input and correctly rejected it should not count the same as a node that swallowed it whole.

## 9.4 An important honest caveat about the decay term

The feasibility study in Section 20 produced a result that bears directly on this definition and is worth flagging here rather than burying later.

<div class="finding"><p><b>Simulator finding, Section 20.</b> Propagation depth <i>on its own</i> showed essentially no correlation with final-answer degradation (Spearman rho = &minus;0.02), while the weighted SBR metric correlated strongly (rho = 0.73). The reason is structural: a fault injected one hop from the output has small depth and large impact, whereas a fault five hops upstream has large depth and is often contained. Distance alone is therefore not a proxy for severity, and any formulation that leans too heavily on the decay term risks inverting the ordering it is meant to capture. The weight and damage terms are doing most of the work; <span class="m">&lambda;</span> must be fitted, and fitting it to a value near zero would be a legitimate outcome.</p></div>

## 9.5 How the metric will be validated

A metric cannot be proved correct. It can only be shown to be useful. Four checks are proposed:

1. **Monotonicity in intensity.** Higher-intensity injections of the same fault at the same target should yield higher SBR. If they do not, the metric is not measuring what it claims.
2. **Discrimination.** SBR should separate fault families that a human expert judges to be qualitatively different in severity.
3. **Stability.** Repeated runs of an identical experiment configuration should produce SBR values whose variance is small relative to the between-configuration variance.
4. **Predictive value.** SBR computed at an intermediate point in the execution should carry information about the final answer quality that is not already available from infrastructure metrics.

<div class="pagebreak"></div>
# 10. GNN-Based Prediction

## 10.1 What a graph neural network is and why one is appropriate

<div class="simple"><p><b>In simple terms:</b> a <i>graph</i> is a set of things (here, components of the AI system) connected by relationships (here, "this component sends its output to that one"). A <i>graph neural network</i> (GNN) is a machine learning model designed to learn from that shape. Rather than treating each component in isolation, it lets each component's representation be influenced by its neighbours, repeatedly, so that the model can learn patterns like "when this kind of component is upstream of that kind of component, damage tends to spread".</p></div>

Graph learning is well established for failure analysis in conventional microservice systems. Published work has used graph convolutional networks for root-cause localisation, hierarchical graph neural networks to model causal propagation across interdependent layers, and diffusion-convolutional recurrent architectures to forecast metrics and fault propagation. The proposal here is to apply the same family of methods to a different quantity: not "which service caused the outage" after the fact, but "how far will a semantic corruption injected here travel" before it is injected.

<div class="simple"><p><b>In simple terms:</b> a <i>microservice</i> architecture splits an application into many small independent services. <i>Root-cause localisation</i> means working out which service is to blame after something breaks. This project turns that question around and asks it in advance.</p></div>

## 10.2 Problem formulation

**Input.** A graph <span class="m">G = (V, E)</span> representing the system topology, node and edge feature vectors extracted from runtime telemetry, and the fault specification.

**Node features** (candidate set, to be pruned empirically):

| Category | Features |
|---|---|
| Traffic | request rate, concurrent requests, queue depth |
| Timing | mean and tail latency, time in queue |
| Errors | error rate, retry count |
| LLM-specific | prompt and completion token counts, finish reason distribution |
| Retrieval-specific | retrieval score mean and standard deviation, number of documents returned, rank of the top scoring document |
| Semantic proxies | output embedding drift from a rolling baseline, self-consistency variance across sampled generations |
| Structural | component type, in-degree, out-degree, betweenness centrality |

**Edge features.** Call frequency, mean latency on that edge, historical error-propagation rate along that edge, and payload size.

**Output.** Three prediction heads: a regression head for SBR, a node-level classification head for which components will be affected, and a ranking head for the most likely critical propagation path.

## 10.3 The comparison that actually answers RQ2

Building a GNN is not a research contribution. Determining whether the graph structure carries information that flat features do not is. Four arms:

| Arm | Inputs | Question it answers |
|---|---|---|
| A. Topology-only GNN | Graph structure, component types, no runtime data | Does static architecture alone predict propagation? |
| B. Runtime-only flat model | Aggregated telemetry, no graph | Does the graph add anything at all? |
| C. Topology + runtime GNN | Both | The full proposed model |
| D. Non-graph baselines | Same features as C, flattened | Is the graph inductive bias worth its complexity? |

Baselines for arm D: logistic regression, random forest, gradient boosting, and a multilayer perceptron over concatenated features, plus a heuristic rule ("damage reaches everything downstream of the injection point"), which is a surprisingly strong baseline and must be included.

<div class="simple"><p><b>In simple terms:</b> a <i>baseline</i> is a deliberately simple method used as a yardstick. If a complicated model cannot beat a simple one, the complexity is not earning its place. Including a dumb-but-plausible rule as a baseline is a discipline that stops researchers from overselling their models.</p></div>

## 10.4 Evaluation protocol

Split by **experiment configuration**, not by individual run, so that repeated runs of the same configuration cannot leak between training and test sets. Report mean absolute error, root mean squared error, and coefficient of determination for the regression head; accuracy, macro F1, and ROC-AUC for the classification head; and mean reciprocal rank for the path-ranking head. Report all with confidence intervals over repeated splits.

<div class="warn"><p><b>Status: no results claimed.</b> The relative performance of arms A to D is unknown. The feasibility study in Section 20 found that graph-derived features added only a small and partly non-significant improvement over flat semantic features in the simulator. That is a warning that H2 may not survive contact with real data, and it should temper expectations rather than be argued away.</p></div>

<div class="pagebreak"></div>

# 11. Causal Discovery

## 11.1 The question

Correlation between two metrics during a failure does not tell you which one drove the other. Causal discovery algorithms attempt to recover the direction of influence from data.

<div class="simple"><p><b>In simple terms:</b> if retrieval scores drop and answer quality drops at the same time, that alone does not tell you whether bad retrieval caused the bad answer, whether both were caused by something else, or whether it was coincidence. <i>Causal discovery</i> is a family of statistical methods that try to work out the direction of the arrows.</p></div>

## 11.2 Methods to be applied

Three families, all with mature open implementations:

- **Constraint-based (PC algorithm).** Uses conditional independence tests to eliminate impossible edges. Well understood, but does not use the temporal ordering of the data.
- **Score-based continuous optimisation (NOTEARS).** Recasts the search for a directed acyclic graph as a continuous optimisation problem, which scales better than combinatorial search.
- **Functional causal models (LiNGAM).** Exploits non-Gaussian noise to identify edge direction where independence tests alone cannot.

Published root-cause work in microservices has used exactly these tools, and has also noted their limitations: the PC algorithm in particular ignores temporal order, which matters when a CPU spike precedes a latency rise rather than co-occurring with it. Neural Granger causal discovery has been proposed to address that.

## 11.3 The unusual advantage this project has

Most causal discovery on system telemetry is observational: the analyst has logs and must infer structure. This project **injects the causes**. That means the true causal edge is known by construction for every experiment, which turns causal discovery from an unverifiable inference into a benchmarkable task.

<div class="keyidea"><p><b>Methodological point.</b> Because the fault is injected with known type, location, intensity, and timestamp, the discovered causal graph can be scored against ground truth using standard structure-recovery metrics: structural Hamming distance, precision and recall on edges, and correct orientation rate. Very few causal discovery studies on real systems can do this. It is a genuine methodological asset of the fault-injection design and should be foregrounded in any paper.</p></div>

Example of a hypothesised propagation chain the analysis should recover:

```
injected retrieval fault
   → retrieval score distribution shifts
   → context quality at the research agent drops
   → the agent selects a different tool
   → the tool returns an irrelevant result
   → final answer degrades
```

## 11.4 Honest limitations

- Observational data does not establish causality on its own; the injected ground truth is what makes this tractable, and only for the injected edges.
- Hidden confounders remain possible for edges that were not injected.
- Temporal resolution matters. If telemetry is sampled more coarsely than the propagation delay, orientation will be unrecoverable.
- LLM non-determinism means the same input can produce different outputs, which inflates apparent noise and may cause spurious independence.
- Causal discovery outputs a graph, not a certainty. Any claim in the paper should be stated as "the recovered structure is consistent with", never "we proved that".

<div class="pagebreak"></div>

# 12. Adaptive Chaos Exploration

## 12.1 Why the experiment space cannot be enumerated

Section 17 lays out the experiment matrix. Multiplying fault types by targets by intensities by loads by durations, and then multiplying by the repeats needed for statistical power, yields a space that is too large to execute exhaustively when every run costs tokens and wall-clock time. Something has to choose.

<div class="simple"><p><b>In simple terms:</b> there are far too many possible experiments to run them all, and each one costs real money because it makes AI model calls. So the system needs a strategy for picking which experiment to run next, in the same way a doctor orders the most informative test rather than every test in the catalogue.</p></div>

## 12.2 Formulation

**State.** Current topology, recent fault history, blast radii observed so far, current telemetry, the set of distinct failure modes already discovered, and the remaining budget.

**Action.** A tuple: `(target component, fault type, intensity, duration, load level)`.

**Reward.** A weighted combination:

<div class="equation">
<p class="eq">R &nbsp;=&nbsp; &alpha;&middot;novelty &nbsp;+&nbsp; &beta;&middot;information gain &nbsp;+&nbsp; &gamma;&middot;failure discovery &nbsp;&minus;&nbsp; &delta;&middot;token cost &nbsp;&minus;&nbsp; &epsilon;&middot;risk</p>
<p class="eqnote">Proposed reward. The coefficients are hyperparameters to be tuned, and the ablation in Phase 11 should test whether each term earns its place.</p>
</div>

**Methods to compare, in increasing order of complexity:**

1. **Random selection.** The honest baseline. Chaos engineering in practice is often random.
2. **Rule-based selection.** Human heuristics, for example "prioritise components with high betweenness centrality".
3. **Multi-armed bandit (UCB1, Thompson sampling).** Treats each experiment configuration as an arm; balances exploring untried configurations against exploiting productive ones.
4. **Reinforcement learning.** A policy conditioned on the full system state.

<div class="simple"><p><b>In simple terms:</b> a <i>multi-armed bandit</i> is the classic problem of a gambler facing several slot machines with unknown payouts, who must decide when to try a new machine and when to keep pulling the one that has been paying. <i>UCB1</i> is a specific rule for making that trade-off. <i>Reinforcement learning</i> is the more general setting where the agent's choices also change the state of the world.</p></div>

<div class="warn"><p><b>Status: no claim that RL is needed.</b> Reinforcement learning is listed last deliberately. The bar for including it in the final paper is that it must beat a well-tuned bandit by a margin larger than the confidence interval. If a bandit is sufficient, the honest result is "a bandit is sufficient", and that is a more useful finding for practitioners than an unnecessary RL system.</p></div>

## 12.3 The cost dimension

Cost-aware experiment selection is where this differs most from classical chaos scheduling. Killing a pod is free; corrupting a retrieval and re-running a five-agent pipeline is not. Framing the campaign as a **budgeted** discovery problem, maximising distinct failure modes found per unit of token spend, is both practically motivated and a cleaner optimisation problem than unbounded exploration.

## 12.4 Evaluation

- Distinct failure modes discovered as a function of experiments executed, averaged over seeds with confidence bands
- Experiments required to reach a fixed discovery target
- Token cost per distinct mode discovered
- Coverage of the fault taxonomy achieved within budget
- Robustness: does the learned policy transfer to a modified topology, or has it memorised one graph?

<div class="pagebreak"></div>

# 13. Semantic Circuit Breaker

This is the component most likely to matter to somebody outside academia, and the one that carries the strongest empirical question.

## 13.1 The situation it addresses

At the moment a corrupted claim is passing through the system, an operator's dashboard reads:

```
HTTP status  = 200
Latency      = normal
CPU          = normal
Memory       = normal
Error rate   = 0
```

And the answer being assembled is wrong. A classical circuit breaker trips when error rates rise. There is nothing for it to trip on.

<div class="simple"><p><b>In simple terms:</b> a <i>circuit breaker</i> in software is a safety switch that stops sending requests to a component that is failing, so that one broken part does not drag down everything else. It is named after the electrical device and works the same way. The problem here is that the existing switch only responds to visible errors, and this failure produces none.</p></div>

## 13.2 Design

<figure>
<img src="../diagrams/fig05_circuit_breaker.svg" alt="Online semantic circuit breaker">
<figcaption><b>Figure 5.</b> The online semantic circuit breaker. Six cheap signals are combined into a calibrated risk score. Above a threshold, the request is aborted, degraded to a fallback, or escalated to a human. The research question is not how to build this, which is straightforward, but whether the cheap signals carry enough information to make the threshold useful.</figcaption>
</figure>

The six candidate signals, all computable without an additional LLM call:

| Signal | What it measures | Grounding in prior work |
|---|---|---|
| **Output embedding drift** | Distance between the response embedding and a rolling baseline for similar queries | Embedding-based uncertainty estimation |
| **Self-consistency variance** | Disagreement across a few sampled generations for the same input | SelfCheckGPT samples multiple responses and measures mutual consistency |
| **Retrieval score distribution shift** | Change in the shape of the similarity-score distribution versus the healthy baseline | Retrieval quality is a documented RAG failure point |
| **Tool-call graph anomaly** | Unusual tool-call sequences, repetitions, or omissions relative to normal executions | Trace-based fault localisation in agentic systems |
| **Output uncertainty** | Meaning-level uncertainty over sampled answers | Semantic entropy clusters samples by meaning and computes entropy over clusters; semantic entropy probes aim to make this cheap |
| **Context similarity** | Similarity of the assembled context to known-good executions for the same query type | Baseline-deviation detection |

<div class="simple"><p><b>In simple terms:</b> <i>self-consistency</i> means asking the model the same thing several times and seeing whether it says the same thing each time; wide disagreement is a warning sign. <i>Entropy</i> is a measure of disorder or unpredictability; high entropy over the <i>meanings</i> of several answers suggests the model does not really know.</p></div>

## 13.3 The actual research question

<div class="keyidea"><p><b>RQ3 restated precisely.</b> Let <span class="m">y</span> be an expensive ground-truth faithfulness score, obtained from a benchmark key or a strong judge run offline. Let <span class="m">x</span> be the vector of cheap signals above, computable in single-digit milliseconds. How well can <span class="m">y</span> be predicted from <span class="m">x</span>, and where on the resulting ROC curve does an operationally usable threshold sit?</p></div>

This is a correlation and calibration study, not a systems demonstration. The deliverable is a curve and a cost table, not a working switch. The switch is the easy part.

## 13.4 Evaluation

**Detection quality:** precision, recall, F1, ROC-AUC, precision-recall AUC (which matters more than ROC-AUC when degraded answers are rare), and calibration error.

**Operational cost:** added latency per request at the 50th, 95th and 99th percentiles; additional tokens consumed by signals that require sampling; and monetary cost per detected failure.

**Trade-off analysis:** the false-abort rate at the threshold needed to catch a given fraction of real failures. This is the number that decides whether the mechanism is deployable, and it should be reported prominently rather than buried.

**Placement ablation:** the same breaker evaluated at the final output versus at an intermediate agent, testing RQ4a.

<div class="pagebreak"></div>

# 14. Technology Stack

Every choice below is justified by what it does for the research, not by popularity. The rule applied throughout: prefer boring, well-instrumented, open components, and avoid anything that would make the results specific to one vendor.

## 14.1 Infrastructure

**Kubernetes**, run locally through **Kind** or **Minikube**, with **Docker** containers.

<div class="simple"><p><b>In simple terms:</b> <i>Docker</i> packages an application together with everything it needs to run, so it behaves identically on any machine. A <i>container</i> is one such package while it is running. <i>Kubernetes</i> is the system that runs many containers across a cluster, restarts them when they fail, and connects them together. <i>Kind</i> and <i>Minikube</i> run a small Kubernetes cluster on a single laptop, which is what makes this project feasible without cloud budget.</p></div>

**Why:** the project needs namespace isolation, resource limits, and the ability to inject infrastructure faults for the comparison baseline in Section 19. Kubernetes provides all three, and running it locally keeps costs at zero and reproducibility high.

## 14.2 Chaos engineering

**Chaos Mesh** or **LitmusChaos** for infrastructure-level faults; **tc/netem** for network-level manipulation; a **custom semantic fault injector** built as an **Envoy** filter or **mitmproxy** add-on.

<div class="simple"><p><b>In simple terms:</b> <i>Chaos Mesh</i> and <i>LitmusChaos</i> are existing open-source tools that break Kubernetes systems in controlled ways. <i>tc/netem</i> is a Linux facility for simulating bad network conditions such as delay and packet loss. <i>Envoy</i> is a proxy widely used to sit between services; <i>mitmproxy</i> is a tool that lets you inspect and modify traffic passing through it. The custom injector is the new part: existing tools can break the plumbing, but none of them can change what a message <i>means</i>.</p></div>

**Why:** using established chaos tooling for the infrastructure baseline means the comparison in Section 19 is credible rather than a straw man. Building the semantic injector as a proxy filter is what keeps it framework-agnostic.

## 14.3 Agent framework

**Python** with **FastAPI** for the services, and **LangGraph** or a small custom orchestration layer for the agent graph.

<div class="simple"><p><b>In simple terms:</b> <i>FastAPI</i> is a Python library for building web services quickly. <i>LangGraph</i> is a library for describing an agent workflow as a graph of steps. Using a thin, replaceable orchestration layer matters because if the findings only apply to one framework, they are much less interesting.</p></div>

**Why:** the architecture must not depend on one framework's internals. The orchestration layer is deliberately thin and swappable, and one deliverable of Phase 1 is demonstrating the injector works against at least two different orchestration choices.

## 14.4 Language models

Pluggable by design, with three tiers: a **local open-weight model** for cost-free bulk experimentation, an **API-based model** for capability checks, and a **small evaluation model** where a judge is needed for explanation rather than ground truth.

**Why:** LLM behaviour is non-stationary; providers update models without notice. Any result tied to one model version has a short shelf life. Running the same campaign across at least two model families is a threat-to-validity mitigation, not a nice-to-have.

## 14.5 Retrieval

**Qdrant** or **Weaviate** as the vector database, **sentence-transformers** for embeddings, and a configurable reranker.

<div class="simple"><p><b>In simple terms:</b> a <i>vector database</i> stores the numerical meaning-representations of documents and finds the closest matches to a query. <i>sentence-transformers</i> is a widely used library for producing those representations. Both chosen databases are open source and can be run locally, which matters because the project needs to be able to <i>deliberately corrupt the index</i>, something a managed cloud service will not let you do.</p></div>

## 14.6 Observability

**OpenTelemetry** for instrumentation, **Jaeger** for traces, **Prometheus** for metrics, **Grafana** for dashboards.

**Why:** OpenTelemetry is the vendor-neutral standard and the generative-AI conventions define agent, tool, and model spans. Two practical cautions apply. Those conventions are still in development status and moved to a separate repository in June 2026, so attribute names should be isolated behind a thin mapping layer rather than hard-coded. And the pipeline must be configured not to record prompt and completion content in traces by default, since those attributes can be large and can carry sensitive text.

## 14.7 Machine learning and analysis

**PyTorch** and **PyTorch Geometric** for the GNN; **scikit-learn** and **XGBoost** for baselines; **DoWhy** and **causal-learn** for causal discovery; **pandas**, **NumPy** and **Parquet** for data handling; **PostgreSQL** plus object storage for experiment records; **NetworkX** for graph metrics; **Plotly** and **Grafana** for visualisation; **MLflow**, **Git** and, if dataset versions multiply, **DVC** for experiment tracking.

<div class="simple"><p><b>In simple terms:</b> <i>PyTorch</i> is the standard library for building neural networks; <i>PyTorch Geometric</i> extends it to graphs. <i>scikit-learn</i> and <i>XGBoost</i> provide the simpler comparison models. <i>Parquet</i> is an efficient file format for tables. <i>MLflow</i> records which model was trained with which settings and what it scored, so results can be reproduced months later. <i>DVC</i> does the same for datasets.</p></div>

<div class="pagebreak"></div>

# 15. Experimental Testbed

## 15.1 Requirements

A testbed for this study must satisfy four constraints simultaneously, and they pull against each other.

1. **Deep enough that a fault has somewhere to travel.** A two-component pipeline cannot exhibit propagation.
2. **Small enough to run thousands of times.** Every experiment costs tokens and wall-clock time.
3. **Ground truth must exist.** Answer quality has to be scoreable without human labelling on every run.
4. **Reproducible by a reviewer.** Fixed corpus, pinned model versions, containerised, seeded.

## 15.2 Proposed topology

<figure>
<img src="../diagrams/fig08_testbed.svg" alt="Experimental testbed topology">
<figcaption><b>Figure 8.</b> The proposed testbed: six agents with four supporting services, giving a longest semantic path of seven hops and several branch points where propagation can fork or be contained. Highlighted agents are the two most interesting injection targets, the planner (early, high leverage) and the verifier (the system's own defence).</figcaption>
</figure>

The verifier agent is included deliberately. Without it, every injected fault reaches the output and the propagation study degenerates. With it, the system has a defence that can be measured, defeated, and ablated, which is what makes hypothesis H6 testable.

## 15.3 Task and ground truth

Multi-hop question answering is proposed as the primary task, because it requires the system to combine evidence from more than one document, which forces genuine use of the retrieval path, and because established benchmarks with answer keys exist. HotpotQA is the natural candidate: it provides questions requiring reasoning over multiple supporting documents, along with the supporting facts.

A secondary tool-use task should be added so that tool-layer faults have somewhere meaningful to act.

<div class="simple"><p><b>In simple terms:</b> <i>multi-hop question answering</i> means questions that cannot be answered from a single document, for example "which university did the director of this film attend", which requires finding the director first and then the university. A <i>benchmark</i> is a standard set of questions with known correct answers, used so that different systems can be compared fairly.</p></div>

## 15.4 Scoring

Three layers of scoring, in decreasing order of trustworthiness:

1. **Exact and token-level match against the benchmark key.** Deterministic, cheap, the primary label.
2. **Supporting-fact overlap.** Did the system's cited evidence include the documents the benchmark marks as necessary? This catches "right answer for the wrong reason", which matters here because a corrupted retrieval can still produce a correct answer by luck.
3. **Reference-free RAG metrics** such as faithfulness and context relevance, as implemented in frameworks like RAGAS and ARES, used as *secondary* measures and never as the sole label.

<div class="warn"><p><b>Methodological rule.</b> Layer 3 uses an LLM as a judge and is therefore subject to judge bias and non-determinism. It is reported alongside layers 1 and 2, never in place of them. Any conclusion that holds only under layer-3 scoring is reported as such.</p></div>

<div class="pagebreak"></div>

# 16. Dataset

## 16.1 Why the dataset is a contribution in its own right

There is no public dataset of controlled semantic fault-injection experiments on agentic systems with paired traces, semantic scores, and propagation labels. Building one is a deliverable that survives even if every model in this proposal underperforms.

## 16.2 Record schema

One JSON record per experiment run:

```json
{
  "experiment_id": "uuid",
  "campaign_id": "uuid",
  "timestamp": "ISO-8601",
  "git_commit": "sha",
  "seed": 20260824,

  "fault": {
    "type": "stale_retrieval",
    "target": "vector_db",
    "intensity": "medium",
    "duration_ms": 0,
    "injected_at_span": "span-id",
    "payload_diff": "hash-or-inline-diff"
  },

  "system": {
    "topology_hash": "sha",
    "load_level": "medium",
    "model_id": "provider/model@version",
    "embedding_model_id": "model@version",
    "component_versions": {}
  },

  "trace": {
    "trace_id": "otel-trace-id",
    "span_count": 42,
    "execution_graph": "adjacency-list"
  },

  "infrastructure": {
    "total_latency_ms": 1712.4,
    "per_component_latency_ms": {},
    "http_error_count": 0,
    "cpu_pct": {},
    "memory_mb": {},
    "token_counts": {}
  },

  "semantic": {
    "retrieval_scores": [],
    "embedding_drift": 0.31,
    "selfconsistency_variance": 0.22,
    "context_similarity": 0.78,
    "answer_score_before": 0.91,
    "answer_score_after": 0.42,
    "supporting_fact_recall": 0.5,
    "faithfulness": 0.61
  },

  "propagation": {
    "affected_components": [],
    "per_node_damage": {},
    "semantic_blast_radius": 0.58,
    "propagation_depth": 4,
    "propagation_breadth": 2,
    "reached_output": true,
    "detection_time_ms": 640,
    "containment_time_ms": 910,
    "contained_by": "verifier"
  },

  "labels": {
    "degraded": true,
    "failure_mode_signature": "vector_db|deep|reached_output"
  }
}
```

## 16.3 Composition

The dataset must contain, in roughly these proportions:

| Stratum | Purpose | Indicative share |
|---|---|---|
| Fault-free control runs | Establish the baseline and its variance | 25% |
| Single-fault runs across the full taxonomy | The main body of evidence | 55% |
| Repeated identical configurations | Quantify run-to-run variance under LLM non-determinism | 10% |
| Infrastructure-only faults | The comparison baseline for Section 19 | 5% |
| Multi-fault runs | Interaction effects, exploratory | 5% |

## 16.4 Practical requirements

- **Versioned.** Model versions pinned and recorded; a model update invalidates comparability and must be treated as a new dataset version.
- **Reproducible.** Seeds recorded; the container digest recorded; the corpus snapshot hashed.
- **Documented.** A datasheet describing collection procedure, known biases, and intended use.
- **Releasable.** No personal data, a public benchmark corpus, an open licence.

<div class="pagebreak"></div>

# 17. Experimental Design

## 17.1 The matrix

| Dimension | Levels | Count |
|---|---|---|
| Fault type | stale retrieval, incorrect retrieval, embedding drift, context truncation, reranker degradation, tool output corruption, tool partial failure, memory corruption, memory staleness, partial write, agent message corruption, prompt context mutation, MCP semantic fault, hallucinated intermediate, delayed semantic response | 15 |
| Target component | planner, research agent, verifier, retriever, reranker, vector DB, tool server, memory store | 8 (constrained by compatibility) |
| Intensity | low, medium, high | 3 |
| Load | low, medium, high | 3 |
| Duration | short, medium, long | 3 |
| Repeats | for statistical power under LLM non-determinism | 10 or more |

Not every fault type applies to every target, which prunes the space considerably. Even so, the compatible combinations multiplied by repeats produce a campaign in the tens of thousands of runs if executed exhaustively.

<div class="keyidea"><p><b>This is the justification for Section 12.</b> The adaptive scheduler is not an optional flourish. It exists because the matrix cannot be executed exhaustively within a student project's budget, and because <i>how to choose</i> is itself a research question.</p></div>

## 17.2 Statistical design

**Paired comparison.** For every faulted run, execute the identical input under identical conditions with no fault. This controls for input difficulty, which is the largest source of variance in question answering.

**Blocking on load.** Load is a nuisance variable that affects latency strongly and semantics weakly. Blocking on it prevents load differences from masquerading as semantic effects.

**Power.** Effect sizes are unknown before the pilot. Phase 2 must include a pilot run to estimate variance and then a power calculation to set the number of repeats, rather than picking a round number.

**Multiple comparisons.** With fifteen fault types and several metrics, uncorrected testing will produce spurious significance. Corrections must be applied and stated.

<div class="simple"><p><b>In simple terms:</b> if you run enough statistical tests, some will look significant by pure chance. A <i>multiple comparison correction</i> raises the bar for significance in proportion to how many tests were run. <i>Statistical power</i> is the probability of detecting a real effect if one exists; too few repeats and a real effect is missed.</p></div>

<div class="pagebreak"></div>

# 18. Evaluation Metrics

<figure>
<img src="../diagrams/fig06_evaluation_pipeline.svg" alt="Experimental evaluation pipeline">
<figcaption><b>Figure 6.</b> The evaluation pipeline. Every faulted run is paired with a fault-free run on the same input. Results are reported with effect sizes and confidence intervals over repeated trials, never as a bare mean.</figcaption>
</figure>

## 18.1 Semantic metrics

| Metric | Definition | Source of truth |
|---|---|---|
| Answer correctness | Match against the benchmark key | Benchmark |
| Supporting-fact recall | Fraction of required evidence documents actually used | Benchmark |
| Faithfulness | Fraction of claims in the answer supported by the retrieved context | Reference-free, secondary |
| Context relevance | Whether retrieved passages are focused on the question | Reference-free, secondary |
| Retrieval relevance | Rank-aware relevance of retrieved documents | Benchmark where available |
| Hallucination rate | Fraction of answers containing unsupported assertions | Benchmark plus manual audit of a sample |

## 18.2 System metrics

Latency (mean, p95, p99), throughput, error rate, CPU and memory utilisation, network utilisation, and token consumption. These matter both as a control (H1 predicts they will barely move) and as a cost measure.

## 18.3 Blast-radius metrics

Affected-node count, propagation depth, propagation breadth, semantic degradation at each node, SBR, time to detection, time to containment, and containment rate.

## 18.4 Machine learning metrics

| Component | Metrics |
|---|---|
| GNN regression head | MAE, RMSE, R-squared, all with confidence intervals |
| GNN classification head | Accuracy, macro F1, ROC-AUC |
| Path ranking | Mean reciprocal rank, top-k accuracy |
| Circuit breaker | Precision, recall, F1, ROC-AUC, PR-AUC, false-positive rate, calibration error, detection latency, cost per detected failure |
| Causal discovery | Structural Hamming distance to the injected ground truth, edge precision and recall, correct orientation rate |
| Adaptive scheduler | Failure modes discovered per experiment, experiments to a fixed target, token cost per mode, taxonomy coverage |

## 18.5 Reporting standard

<div class="keyidea"><p>Every number in the final paper is reported with a measure of uncertainty. Point estimates without confidence intervals are not acceptable, because LLM non-determinism makes single-run numbers close to meaningless. Where a comparison is made, the effect size is reported alongside the p-value, because with thousands of runs even trivial differences become statistically significant.</p></div>

<div class="pagebreak"></div>

# 19. Baselines

A contribution is only as strong as what it is compared against. Seven baselines, chosen so that each isolates a specific claim.

| # | Baseline | Claim it tests | Why it is hard to beat |
|---|---|---|---|
| **B1** | **Random chaos.** Uniformly random target and fault type. | That intelligent selection is worth anything. | With enough budget, random search covers the space; the adaptive scheduler must win on *efficiency*, not eventual coverage. |
| **B2** | **Rule-based chaos.** Human heuristics over centrality and dependency depth. | That learning beats expert intuition. | Domain heuristics are often very good and cost nothing. |
| **B3** | **Static analysis.** An LLM reads the source code and predicts weaknesses, without running anything. | That runtime experimentation adds information beyond code reading. | This is the "just ask a model" objection, and it must be answered with evidence, not assertion. |
| **B4** | **Infrastructure-only chaos.** Pod kills, latency injection, packet loss, using Chaos Mesh, with no semantic faults. | H1: that semantic faults find failures infrastructure faults do not. | Infrastructure chaos is mature and genuinely effective at what it does. |
| **B5** | **Non-graph ML.** Random forest, XGBoost, MLP on flattened features. | H2: that graph structure carries extra information. | Gradient boosting on good tabular features is a notoriously strong baseline. |
| **B6** | **Single-signal detectors.** Each circuit-breaker signal used alone. | That combining signals is worth the complexity. | If one signal does almost as well, the combination is not a contribution. |
| **B7** | **LLM-judge oracle.** A strong model judging every response. | The upper bound on detection quality, and the cost the cheap breaker is trying to avoid. | This defines the accuracy ceiling; the cheap breaker's job is to approach it at a fraction of the cost. |

<div class="warn"><p><b>Status: no comparative claim is made.</b> The proposal does not assert that Project Ananke will beat any of B1 to B7. The purpose of listing them is to fix in advance what would count as evidence, so that the comparisons cannot be chosen after the fact to flatter the result.</p></div>

## 19.1 On baseline B3, which deserves a paragraph

The most common objection to any project combining LLMs with systems engineering is: why not just ask a model to read the code and list the weaknesses? The answer is that a model reading source code cannot observe that under 400 concurrent users and 180 ms of added database latency the retry logic produces a thundering herd; cannot learn from sixty injection experiments that faults at component A always cascade to C but never to D; and cannot know what the answer-quality distribution looks like on this corpus with this embedding model. Those facts are properties of the running system, not of the text of the program. B3 exists to demonstrate that difference rather than to assume it.

<div class="pagebreak"></div>
# 20. Pre-Implementation Feasibility Study

## 20.1 Why this section exists, and what it is not

Before committing several months to building a Kubernetes testbed, a proxy-based injector, and a telemetry pipeline, it is worth spending a day checking that the *measurement design* is coherent. Five things could be wrong in ways that would only be discovered late and expensively:

1. The silent-failure regime might not be constructible. If any realistic semantic corruption also perturbs timing enough to trip an ordinary alert, then the premise of the whole project collapses into conventional observability.
2. The SBR formula might not compute, or might behave perversely.
3. The detection problem might be ill-posed with the feature schema planned.
4. Graph features might be redundant.
5. Adaptive scheduling might have no room to help.

<div class="warn"><p><b>Read this before reading any number below.</b> This study was run against a <b>stochastic simulator of an agentic pipeline</b>, written specifically for this check. It contains no language model, no retrieval, and no real text. Every number in this section is therefore a property of that simulator and of the code that measures it. Nothing here is evidence about how real agentic systems behave, and none of it constitutes a result for RQ1 to RQ5. What it does establish is that the metric, the feature schema, the labelling procedure, and the evaluation protocol are implementable and internally consistent, and it has already produced two findings that changed the design.</p></div>

## 20.2 Method

A nine-node directed graph modelling the testbed of Section 15 was implemented in Python with NetworkX. Each node carries a *semantic fidelity* value in the interval from 0 to 1, initialised at 1 and multiplied by a retention factor as content flows along the topological order. A fault injected at node <span class="m">t</span> multiplies fidelity at <span class="m">t</span> by a factor determined by the fault intensity. The verifier node applies a logistic detection function of the accumulated damage and, when it fires, partially restores fidelity, modelling containment rather than correction. Latency is driven by load, with only a small constant added at the injection site.

Eight fault types across eight compatible targets, three intensities, three load levels and twelve repeats produced 1,296 faulted runs, plus 600 fault-free controls and 400 baseline runs used to fix thresholds. Total: 1,896 runs. Cheap runtime signals were generated as noisy, non-invertible functions of internal fidelity, so that no feature is a direct copy of the label. Detector performance was measured by five-fold stratified cross-validation. The scheduler comparison used 30 independent seeds at a budget of 120 experiments. Everything is deterministic under seed 20260824.

## 20.3 Result 1: the silent-failure regime is constructible

<figure>
<img src="../figures/fig_silent_failures.png" alt="Latency distributions for correct and degraded answers">
<figcaption><b>Figure 11.</b> Simulator. Latency distributions for runs with correct and with degraded answers are almost completely overlapping. A conventional infrastructure alarm placed three standard deviations above the healthy mean fires on almost nothing, while 56% of runs in this campaign produced a degraded answer.</figcaption>
</figure>

Of the 1,068 runs whose final answer fell below the degradation threshold, **99.5% produced no HTTP error and a latency inside the normal operating band**. The standardised difference in latency between degraded and healthy runs was Cohen's d = 0.09, which is negligible by any conventional interpretation.

<div class="finding"><p><b>Interpretation.</b> A system can be built in which semantic damage and infrastructure health are close to statistically independent. That is the regime hypothesis H1 describes. It does <i>not</i> show that real systems occupy this regime; it shows that the regime is not self-contradictory and that the experimental design can detect it if it exists.</p></div>

## 20.4 Result 2: SBR behaves, but propagation depth alone does not

<figure>
<img src="../figures/fig_sbr_correlation.png" alt="SBR versus final answer degradation, and depth versus degradation">
<figcaption><b>Figure 12.</b> Simulator. Left: the weighted SBR metric tracks final-answer degradation (Spearman rho = 0.73) and separates cleanly by injected intensity. Right: propagation depth taken on its own carries almost no information about severity (rho = &minus;0.02), because faults injected close to the output have small depth and large impact.</figcaption>
</figure>

Mean SBR rose monotonically with injected intensity: 0.26 at low, 0.58 at medium, 0.91 at high. The verifier contained damage on 39% of faulted runs, and in no case did containment reduce residual damage to zero, which is the behaviour hypothesis H6 anticipates.

<div class="finding"><p><b>Design change caused by this result.</b> The naive intuition, that "further travelled means worse", is wrong, and a metric leaning on distance would invert the ordering it is meant to capture. Section 9.4 now carries this caveat explicitly, RQ2a was added to ask what functional form the decay should take, and the plan now treats <span class="m">&lambda; &asymp; 0</span> as a legitimate fitted outcome rather than a failure. Finding this in a simulator in one afternoon is considerably cheaper than finding it in month seven.</p></div>

## 20.5 Result 3: the detection problem is well posed, and infrastructure features are useless for it

<figure>
<img src="../figures/fig_detector_auc.png" alt="Detector ROC-AUC by feature set">
<figcaption><b>Figure 13.</b> Simulator. Five-fold cross-validated ROC-AUC for predicting final-answer degradation. Infrastructure features alone are at or near chance across all three model families. Semantic proxy signals carry almost all of the information. Error bars are one standard deviation across folds.</figcaption>
</figure>

| Feature set | Logistic regression | Random forest | Gradient boosting |
|---|---|---|---|
| Infrastructure only | 0.529 &plusmn; 0.028 | 0.530 &plusmn; 0.016 | 0.559 &plusmn; 0.025 |
| Semantic proxies only | 0.967 &plusmn; 0.008 | 0.960 &plusmn; 0.010 | 0.961 &plusmn; 0.012 |
| Infrastructure + semantic | 0.966 &plusmn; 0.008 | 0.960 &plusmn; 0.010 | 0.961 &plusmn; 0.011 |
| Infrastructure + semantic + graph | 0.969 &plusmn; 0.009 | 0.969 &plusmn; 0.008 | 0.968 &plusmn; 0.009 |

Two things are worth saying plainly about this table.

First, the high absolute AUC values are **not** encouraging evidence for H3. They are close to a restatement of how the simulator was written: the proxy signals were generated as noisy functions of internal fidelity, so of course they predict it. The informative comparison is the *contrast* between rows, not the absolute values. What the table establishes is that the pipeline correctly recovers signal where signal was placed and correctly reports chance where none was placed, which is a sanity check on the harness, not a scientific finding.

Second, and more usefully, the **graph features added between 0.002 and 0.009 AUC**, which is inside or barely outside one standard deviation.

<div class="finding"><p><b>Implication for H2.</b> Even in a simulator built on an explicit propagation graph, graph-derived features added little once good node-level signals were available. This is a warning that the GNN contribution may be the weakest arm of the project. The plan is adjusted accordingly: arm B of Section 10.3 (runtime-only flat model) is promoted from a baseline to the primary comparison, and the GNN is expected to justify itself on the <i>path-ranking</i> and <i>affected-set</i> tasks, where structure is intrinsically required, rather than on scalar SBR regression, where it may not be needed at all.</p></div>

## 20.6 Result 4: adaptive selection helps with budget, not with ceiling

<figure>
<img src="../figures/fig_scheduler.png" alt="Failure mode discovery curves for random and UCB1 selection">
<figcaption><b>Figure 14.</b> Simulator. Distinct failure modes discovered against experiments executed, averaged over 30 seeds. UCB1 reaches saturation faster, but random selection catches up within the budget.</figcaption>
</figure>

At a budget of 120 experiments, random selection found 8.93 &plusmn; 0.25 distinct modes and UCB1 found 9.00 &plusmn; 0.00. The difference at full budget is **not statistically significant** (Mann-Whitney U, p = 0.080). However, the number of experiments needed to reach all nine modes differed substantially: **36 for UCB1 versus 56 for random**, a reduction of about 36%.

<div class="finding"><p><b>Implication for H5 and for how it is evaluated.</b> Measuring "modes found at a fixed budget" is the wrong endpoint when the mode space is small, because both policies saturate. The correct endpoint is "experiments required to reach a coverage target", and Section 18.4 now specifies that. The simulator's mode space (nine signatures) is also far too small to be interesting; the real campaign must define failure-mode signatures at a finer granularity or the scheduler question becomes trivial.</p></div>

## 20.7 What changed in the proposal because of this study

| Finding | Change made |
|---|---|
| Depth alone anti-correlates with severity | Caveat added to Section 9.4; RQ2a added; <span class="m">&lambda;</span> fitted rather than assumed |
| Graph features added little | GNN repositioned onto structural tasks; flat runtime model promoted to primary comparison |
| Both schedulers saturate at fixed budget | Primary scheduler endpoint changed to budget-to-target |
| Mode space too coarse | Requirement added for fine-grained failure-mode signatures |
| Harness recovers signal correctly | Feature schema and record schema in Section 16 confirmed as sufficient |

## 20.8 Reproducing it

```
chaosai/feasibility/sbr_feasibility.py     # runs the campaign, writes JSON and CSV
chaosai/feasibility/make_figures.py        # renders Figures 11 to 14
```

Requires Python 3.11 or later with numpy, scipy, scikit-learn, networkx and matplotlib. Runtime is under two minutes on a laptop. Seed 20260824 reproduces every number quoted above exactly.

<div class="pagebreak"></div>

# 21. Roadmap

<figure>
<img src="../diagrams/fig09_roadmap.svg" alt="Project roadmap">
<figcaption><b>Figure 9.</b> Roadmap across roughly 32 elapsed weeks. Bars overlap where a dependency permits. The three dashed markers are the natural checkpoints: a self-contained minor-project deliverable at week 14, a major-project deliverable at week 25, and a submission-ready manuscript at week 32.</figcaption>
</figure>

## Phase 0 - Literature review and prior-art scan (2 weeks)

**This phase is a gate, not a formality.** Section 3 shows the area produced several directly relevant papers within the last year.

**Tasks.** Systematic search on semantic failures in agentic systems, chaos engineering for LLM systems, RAG failure modes, semantic evaluation, causal failure propagation, graph-based failure prediction, and adaptive experimentation. Close reading of ChaosEater, AgentChaos, MAS-FIRE, AgentChaosBench, MAST and the CAIN 2025 contribution. Forward citation tracking on each.

**Deliverable.** A literature matrix with one row per paper and columns for injection layer, measurement target, evaluation venue, and overlap with each proposed contribution; a written gap statement; and a revised, narrowed set of research questions.

**Exit criterion.** Every proposed contribution is either defensible against everything found, or explicitly withdrawn.

## Phase 1 - Build the agentic testbed (3 weeks)

**Tasks.** Kubernetes cluster via Kind. Six-agent application per Section 15. Qdrant or Weaviate populated with a fixed HotpotQA corpus snapshot. Tool server and memory service. OpenTelemetry instrumentation with a mapping layer isolating the still-unstable generative-AI attribute names. Prometheus, Jaeger, Grafana.

**Deliverable.** A reproducible healthy system, containerised, that answers benchmark questions end to end and emits a complete trace per request.

**Exit criterion.** A reviewer can clone the repository and reproduce a healthy run.

## Phase 2 - Baseline measurement (1 week)

**Tasks.** Run the fault-free system across the benchmark at three load levels. Establish distributions rather than point values for latency, throughput, answer quality, retrieval scores, tool-call patterns and trace shapes. Run a pilot to estimate variance, then perform a power calculation to fix the number of repeats for the main campaign.

**Deliverable.** A baseline dataset with documented variance, and a justified repeat count.

## Phase 3 - Semantic fault injector (3 weeks)

**Tasks.** Implement the injection API. Implement the taxonomy of Section 8 as concrete transformations. Implement injection verification, following AgentChaos, so that runs where a configured fault never actually triggered are filtered out rather than silently diluting the measured effect.

```
POST /faults
{ "target": "...", "fault_type": "...", "intensity": "...",
  "duration_ms": 0, "scope": "request|session|global" }
```

**Deliverable.** A framework-agnostic injector, demonstrated against two different orchestration layers.

**Exit criterion.** Every fault type is reproducible, verifiable, and reversible.

## Phase 4 - Dataset generation (4 weeks)

**Tasks.** Automate campaign execution. Sweep target, fault type, intensity, load and duration. Record every field of the Section 16 schema. Run controls and repeats in the specified proportions.

**Deliverable.** The research dataset, versioned, with a datasheet.

**Exit criterion.** The dataset supports the paired comparisons of Section 17 with adequate power.

## Phase 5 - Semantic blast radius (2 weeks)

**Tasks.** Implement SBR and all structural descriptors. Fit <span class="m">&lambda;</span> and the weighting function rather than assuming them. Run the four validation checks of Section 9.5. Build propagation-graph visualisations.

**Deliverable.** A formalised metric with empirical validation, or an honest report that the formulation failed its checks and a revised one.

## Phase 6 - GNN blast-radius prediction (4 weeks)

**Tasks.** Construct graph representations from traces. Train arms A, B, C and D of Section 10.3. Split by configuration, not by run. Evaluate regression, node classification and path ranking.

**Deliverable.** A comparison table with confidence intervals, and a clear statement of whether topology added value.

## Phase 7 - Causal propagation analysis (3 weeks)

**Tasks.** Apply PC, NOTEARS and LiNGAM to the metric time series. Score recovered graphs against injected ground truth using structural Hamming distance and orientation accuracy. Compare against correlation-based ranking.

**Deliverable.** A causal propagation analysis with a benchmarked accuracy, which is unusual in this literature and worth emphasising.

## Phase 8 - Semantic circuit breaker (3 weeks)

**Tasks.** Implement all six signals. Train and calibrate the risk model. Produce ROC and precision-recall curves, the cost table, and the false-abort trade-off curve. Run the placement ablation for RQ4a. Compare against the LLM-judge oracle B7 and the single-signal detectors B6.

**Deliverable.** A working online detector plus, more importantly, the trade-off curves that say whether it is deployable.

## Phase 9 - Adaptive chaos scheduler (4 weeks)

**Tasks.** Implement random, rule-based, bandit and RL selection. Define fine-grained failure-mode signatures per the Section 20.6 finding. Evaluate on budget-to-target, cost per mode discovered, and taxonomy coverage. Test transfer to a modified topology.

**Deliverable.** An adaptive scheduler and an honest statement of whether the added complexity earned its place.

## Phase 10 - Full closed loop (2 weeks)

**Tasks.** Connect prediction, selection, injection, execution, telemetry, evaluation, causal analysis, explanation, containment and model update into a continuously running system.

**Deliverable.** The complete Project Ananke prototype, running unattended.

## Phase 11 - Ablation studies (2 weeks)

**This phase carries more weight for credibility than any single positive result.** Remove one component at a time and re-measure: without the GNN, without runtime features, without semantic metrics, without causal analysis, without adaptive scheduling, without the circuit breaker, without the verifier agent in the testbed.

**Deliverable.** A component-contribution table showing which parts of the system actually do work.

## Phase 12 - Statistical evaluation (1 week)

**Tasks.** Confidence intervals throughout. Significance testing with multiple-comparison correction. Effect sizes. Variance decomposition separating LLM non-determinism from fault effects. Sensitivity analysis on every threshold.

**Deliverable.** A statistically defensible results section.

## Phase 13 - Manuscript (3 weeks)

Target venues in decreasing order of ambition: DSN, ISSRE, SoCC, CAIN, and the software-engineering-for-AI tracks at ICSE or ASE. Structure: abstract, introduction, motivation, background, related work, problem definition, semantic blast radius, system architecture, fault taxonomy, graph prediction, adaptive chaos, circuit breaker, experimental setup, results, ablation, threats to validity, limitations, future work, conclusion.

## Milestone table

| Milestone | Output | Phase | Status |
|---|---|---|---|
| Literature review | Defensible research gap | P0 | not started |
| Testbed | Working multi-agent system | P1 | not started |
| Telemetry | Traces and metrics per request | P1 | not started |
| Baseline | Distributions and power calculation | P2 | not started |
| Fault injector | Semantic chaos framework | P3 | not started |
| Dataset | Versioned experiment dataset | P4 | not started |
| SBR | Validated blast-radius metric | P5 | not started |
| GNN | Prediction model and comparison | P6 | not started |
| Causal model | Benchmarked propagation graph | P7 | not started |
| Circuit breaker | Online detection and trade-off curves | P8 | not started |
| Adaptive scheduler | Experiment selection policy | P9 | not started |
| Full loop | Integrated prototype | P10 | not started |
| Ablation | Component contribution table | P11 | not started |
| Statistics | Defensible results section | P12 | not started |
| Paper | Research manuscript | P13 | not started |
| Feasibility study | Simulator sanity check | pre-P0 | **complete** |

<div class="pagebreak"></div>

# 22. Repository Structure

```
chaosai/
|
+-- agents/                  # the system under test
|   +-- planner/
|   +-- researcher/
|   +-- verifier/
|   +-- synthesizer/
|   +-- orchestrator/
|
+-- chaos/
|   +-- semantic/            # the contribution: meaning-level fault injection
|   |   +-- retrieval/
|   |   +-- tool/
|   |   +-- memory/
|   |   +-- message/
|   +-- infrastructure/      # Chaos Mesh wrappers, for baseline B4
|   +-- verification/        # did the configured fault actually trigger?
|   +-- scheduler/           # random, rule-based, bandit, RL
|
+-- telemetry/
|   +-- otel/                # instrumentation and the attribute mapping layer
|   +-- prometheus/
|   +-- jaeger/
|
+-- evaluation/
|   +-- semantic/            # benchmark scoring, faithfulness, groundedness
|   +-- blast_radius/        # SBR and structural descriptors
|   +-- benchmarks/          # corpus snapshots and answer keys
|
+-- models/
|   +-- gnn/
|   +-- causal/
|   +-- risk/                # circuit-breaker predictor
|   +-- baselines/           # RF, XGBoost, MLP, heuristics
|
+-- experiments/
|   +-- configs/
|   +-- runners/
|   +-- results/
|
+-- dataset/                 # versioned records + datasheet
+-- feasibility/             # the Section 20 simulator study
+-- infrastructure/
|   +-- kubernetes/
|   +-- chaos-mesh/
|   +-- monitoring/
+-- visualization/
+-- notebooks/
+-- docs/
+-- README.md
```

Two structural decisions are worth noting. `chaos/verification/` exists as a first-class module because AgentChaos found that unverified injections dilute measured effects. `models/baselines/` sits alongside `models/gnn/` rather than beneath it, because the baselines are part of the contribution rather than an afterthought.

<div class="pagebreak"></div>

# 23. Expected Contributions

Each contribution below is stated as a *potential* contribution, conditional on the corresponding experiments succeeding. The final paper should claim only what the results support.

<div class="contrib">
<p class="c-id">C1 &nbsp; A semantic fault injection framework for agentic AI systems</p>
<p>Framework-agnostic, proxy-based, targeting the retrieval, memory, tool and message substrate below the model API. <b>Conditional on:</b> the injector working against more than one orchestration layer, and faults being verifiable and reversible.</p>
<p class="c-risk"><b>Risk:</b> low. This is engineering with a clear specification.</p>
</div>

<div class="contrib">
<p class="c-id">C2 &nbsp; A formal definition and measurement methodology for Semantic Blast Radius</p>
<p>The headline conceptual contribution: a graph-structured metric for how far corrupted meaning travels. <b>Conditional on:</b> passing the four validation checks of Section 9.5.</p>
<p class="c-risk"><b>Risk:</b> medium. The feasibility study already showed one naive formulation would have been wrong.</p>
</div>

<div class="contrib">
<p class="c-id">C3 &nbsp; A public dataset of semantic fault-propagation experiments</p>
<p>Paired faulted and control runs with traces, semantic scores, propagation labels and fault ground truth. <b>Conditional on:</b> nothing except execution. This contribution does not depend on any hypothesis holding.</p>
<p class="c-risk"><b>Risk:</b> low, and it is the safest deliverable in the project.</p>
</div>

<div class="contrib">
<p class="c-id">C4 &nbsp; A graph-based approach to predicting semantic failure propagation</p>
<p><b>Conditional on:</b> the topology-plus-runtime model beating flat baselines by more than the confidence interval.</p>
<p class="c-risk"><b>Risk:</b> high. Section 20.5 gives an early warning that graph structure may add little. If it fails, the honest report is "graph structure did not help here, and here is why", which is still publishable as a negative result alongside C3.</p>
</div>

<div class="contrib">
<p class="c-id">C5 &nbsp; A lightweight semantic circuit breaker with a measured cost-accuracy trade-off</p>
<p>Cheap online signals, calibrated thresholds, and the trade-off curves that determine deployability. <b>Conditional on:</b> some operating point existing with useful recall at a tolerable false-abort rate.</p>
<p class="c-risk"><b>Risk:</b> medium, and this is the contribution most likely to interest practitioners.</p>
</div>

<div class="contrib">
<p class="c-id">C6 &nbsp; A cost-aware adaptive experiment-selection strategy</p>
<p><b>Conditional on:</b> beating random and rule-based selection on budget-to-target, not merely on eventual coverage.</p>
<p class="c-risk"><b>Risk:</b> medium to high, and the honest fallback is "a bandit suffices; reinforcement learning did not earn its place".</p>
</div>

<div class="keyidea"><p><b>Minor and major project split.</b> A natural division for a two-part academic project: the <b>minor</b> deliverable is C1 plus C3 plus the offline part of C2, which stands alone and demonstrates working software. The <b>major</b> deliverable is the completed C2 plus C5, with C4 and C6 as stretch contributions. This ordering front-loads the low-risk work.</p></div>

<div class="pagebreak"></div>

# 24. Threats to Validity

A limitations section that reads as a formality is worse than none. The threats below are real, several are serious, and each is paired with the mitigation actually planned.

## 24.1 Construct validity

| Threat | Why it matters | Mitigation |
|---|---|---|
| **Semantic metrics are imperfect proxies for truth** | Faithfulness and similarity scores do not measure correctness | Primary labels come from benchmark keys; reference-free metrics reported as secondary only |
| **The SBR formula is a design choice** | A different weighting could reorder results | Report sensitivity to <span class="m">&lambda;</span> and to the weight function; publish the alternatives tried |
| **Evaluator bias** | An LLM judge inherits the biases of its model family | Judge used for explanation only; a stratified sample manually audited |
| **Injected faults may not resemble real faults** | The taxonomy is derived from literature and reasoning, not incident data | Cross-check against published RAG failure points and multi-agent failure taxonomies; state clearly that the taxonomy is synthetic |

## 24.2 Internal validity

| Threat | Why it matters | Mitigation |
|---|---|---|
| **LLM non-determinism** | The same input yields different outputs, inflating variance | Paired design, many repeats, variance decomposition, fixed sampling temperature where possible |
| **Faults that never trigger** | A configured fault that does not fire dilutes the measured effect toward zero | Explicit injection verification as a first-class module |
| **Confounding by load** | Load affects latency strongly and semantics weakly | Block on load; report per-stratum |
| **Ordering effects** | Memory and state carry across runs | Reset state between experiments; record and randomise order |

## 24.3 External validity

| Threat | Why it matters | Mitigation |
|---|---|---|
| **One testbed** | Results may be an artefact of one topology | Vary the topology in Phase 9; report transfer explicitly |
| **Model specificity** | Behaviour may not generalise across model families | Run the campaign on at least two families |
| **Model non-stationarity** | Providers update models silently, so results have a shelf life | Pin versions, record them, prefer open-weight models for the bulk campaign |
| **Scale** | A six-agent testbed is not a production system | Do not claim production generalisation; state the limit plainly |
| **Benchmark bias** | HotpotQA is not representative of all agentic workloads | Add a second, tool-use-oriented task; report per-task |

## 24.4 Conclusion validity

| Threat | Mitigation |
|---|---|
| **Multiple comparisons across many fault types and metrics** | Pre-register the primary endpoints; apply corrections; separate confirmatory from exploratory analysis |
| **Large n makes trivial effects significant** | Always report effect sizes alongside p-values |
| **Causal claims from observational structure** | Only the injected edges have ground truth; everything else is stated as consistency, not proof |
| **Overfitting to the dataset** | Split by configuration; hold out entire fault families; report the held-out result |

## 24.5 The threat that is hardest to mitigate

The area is moving faster than a student project cycle. Between the drafting of this proposal and its completion, work may appear that overlaps C2 or C5 directly. The only real defences are to move quickly on the highest-value contribution, to keep the dataset contribution (C3) as an independent anchor that no competing paper invalidates, and to treat being scooped as a reason to sharpen the framing rather than to abandon the work.

<div class="pagebreak"></div>

# 25. Safety

This project deliberately breaks things. Safety design is therefore part of the method, not a compliance appendix.

## 25.1 Principles

**Isolation by default.** All experiments run in a dedicated Kubernetes namespace with network policies preventing egress to anything outside the testbed. No fault is ever injected into a production or shared system.

<div class="simple"><p><b>In simple terms:</b> a <i>namespace</i> is a walled-off section of a Kubernetes cluster. A <i>network policy</i> is a rule about which components may talk to which. Together they mean the experiment cannot reach anything it is not supposed to touch, even if something goes badly wrong.</p></div>

**Explicit authorisation.** Every experiment carries a signed configuration naming the target, the fault, the intensity and the maximum duration. The injector refuses any request not matching an authorised configuration.

**Automatic abort.** Every experiment has a hard timeout and a set of abort conditions. If resource use, error rate or cost exceeds a bound, the injector reverts to pass-through immediately. This is the classical chaos engineering abort principle, retained.

**Reversibility.** Every fault is a transformation with a defined inverse or a defined reset. Corrupted index entries are written to a copy, never to the canonical corpus. Memory state is restored between runs.

**Blast-radius containment in the literal sense.** Resource quotas cap CPU, memory and storage per namespace. Rate limits cap requests per second. Token budgets cap monetary spend per campaign, with a hard stop.

## 25.2 Specific controls

| Risk | Control |
|---|---|
| Fault escapes the testbed | Namespace isolation, network policies, no shared credentials |
| Corrupted data persists | Copy-on-write corpus; canonical index never modified; state reset per run |
| Runaway token spend | Per-campaign budget with a hard stop; cost recorded per experiment |
| Resource exhaustion on the host | Kubernetes resource quotas and limit ranges |
| External API abuse during tool faults | Tool servers are local mocks by default; real external calls disabled unless explicitly enabled |
| Sensitive text captured in traces | Prompt and completion content recording disabled by default in the OpenTelemetry pipeline |
| Unattended loop misbehaving | Watchdog process with an independent kill switch outside the loop |

## 25.3 Research ethics

The corpus is a public benchmark containing no personal data. No human subjects are involved. The dataset released will contain no content beyond the public corpus and the system's own outputs. The framework is a reliability tool; it is designed for systems the operator owns, and the documentation will state that using it against systems one does not control is out of scope.

<div class="pagebreak"></div>

# 26. Future Work

Directions that are out of scope for this project but follow naturally from it.

**Multi-fault interaction.** This proposal studies single injected faults. Real incidents are usually combinations. Whether semantic blast radii compose additively, sub-additively, or with interaction effects is an open and tractable question once the single-fault dataset exists.

**Adversarial semantic faults.** The faults here are accidental in character. A natural extension is an adversary choosing corruptions to maximise blast radius while minimising detectability, which connects this work to indirect prompt injection research.

**Automatic remediation.** The circuit breaker aborts. A stronger system would repair: re-retrieve with a different strategy, re-run with a different tool, or route to a more capable model. Framing remediation selection as a decision problem over the same risk score is a clean follow-on.

**Self-healing topologies.** If blast radius can be predicted, the system could be rearranged to reduce it, for example by inserting verification at the point the model identifies as highest leverage. This turns the metric from diagnostic into prescriptive.

**Production telemetry validation.** The strongest possible follow-up is to take the circuit-breaker signals to a real production agentic system and measure whether the thresholds calibrated in the testbed transfer.

**Standardisation.** If the metric proves useful, proposing blast-radius-relevant attributes to the OpenTelemetry generative-AI conventions would give the work durable practical reach.

**Domain transfer.** The same framework applied to agentic systems in a regulated domain, where a silently wrong answer carries a defined cost, would let blast radius be denominated in something more meaningful than a similarity score.

<div class="pagebreak"></div>

# 27. Conclusion

Chaos engineering gave distributed systems a discipline for finding weaknesses before users do. That discipline rests on the assumption that failures are visible: something errors, something slows, something crashes. The systems the industry is now building fastest violate that assumption. An agentic AI system can return a confidently wrong answer while every span is green, every status code is 200, and every dashboard is calm.

This proposal argues that the right response is not another evaluation harness but a **measurement framework**: define how far corrupted meaning travels, build the apparatus to observe it, generate the dataset that does not yet exist, learn to predict propagation before injecting, and try to catch it cheaply enough to act at runtime.

The organising concept is **Semantic Blast Radius**, and the organising method is a closed loop:

> **inject → observe → measure → explain → predict → contain → learn → inject again**

Three things about this document are worth restating, because they are what distinguish a research programme from a project plan.

**It is positioned honestly.** Section 3 names six pieces of prior work that overlap this space, two of them from the last six months, and narrows the claim to what survives. The first phase of the roadmap is a gate that may narrow it further.

**It is falsifiable.** Six hypotheses, each paired with the observation that would refute it. Seven baselines fixed in advance. An ablation phase whose purpose is to find out which components do nothing.

**It has already been tested against itself.** A one-day feasibility study on a simulator, reported in Section 20 with its limitations stated plainly, produced two findings that changed the design before implementation began: propagation depth alone anti-correlates with severity, and graph features may add less than expected. Both are inconvenient. Both are in the document.

The most valuable outcome would be a validated metric and a deployable circuit breaker. The most likely outcome is a reusable framework, a public dataset, a metric that works with caveats, and a mixed verdict on the learning components. That is a good outcome, and it is worth stating as the expectation rather than promising more.

<div class="pagebreak"></div>
# References

<div class="note"><p><b>Verification note.</b> Every entry below was located and checked against a primary or publisher source during the August 2026 literature scan. Where an author list could not be confirmed in full from the source consulted, the entry gives the title, venue and identifier rather than a reconstructed author list. No reference in this document was generated from memory, and none should be cited onward without opening it. Phase 0 of the roadmap re-verifies all of them and adds the forward citations that will have appeared by then.</p></div>

## Chaos engineering foundations

<div class="refs">

<p>[1] A. Basiri, N. Behnam, R. de Rooij, L. Hochstein, L. Kosewski, J. Reynolds, and C. Rosenthal. "Chaos Engineering." <i>IEEE Software</i>, 33(3):35-41, 2016. DOI: 10.1109/MS.2016.60. Preprint: arXiv:1702.05843.</p>

<p>[2] A. Basiri, A. Blohowiak, L. Hochstein, N. Jones, and C. Rosenthal. <i>Chaos Engineering: Building Confidence in System Behavior Through Experiments.</i> O'Reilly Media, 2017.</p>

<p>[3] A. Blohowiak, A. Basiri, L. Hochstein, and C. Rosenthal. "A platform for automating chaos experiments." <i>2016 IEEE International Symposium on Software Reliability Engineering Workshops (ISSREW)</i>, pp. 5-8, 2016.</p>

<p>[4] P. Alvaro, J. Rosen, and J. M. Hellerstein. "Lineage-driven Fault Injection." <i>ACM SIGMOD International Conference on Management of Data</i>, pp. 331-346, 2015. DOI: 10.1145/2723372.2723711.</p>

<p>[5] P. Alvaro, K. Andrus, C. Sanden, C. Rosenthal, A. Basiri, and L. Hochstein. "Automating Failure Testing Research at Internet Scale." <i>ACM Symposium on Cloud Computing (SoCC)</i>, pp. 17-28, 2016.</p>

<p>[6] H. Ikeuchi, A. Watanabe, and Y. Takahashi. "Coverage based failure injection toward efficient chaos engineering." <i>ICC 2023 - IEEE International Conference on Communications</i>, pp. 4571-4577, 2023. DOI: 10.1109/ICC45041.2023.10279387.</p>

<p>[7] "Chaos Engineering: A Multi-Vocal Literature Review." arXiv:2412.01416, 2024.</p>

<p>[8] "Chaos Engineering in the Wild: Findings from GitHub." arXiv:2505.13654, 2025.</p>

<p>[9] H. Chen, P. Chen, G. Yu, X. Li, Z. He, and H. Zhang. "MicroFI: Non-Intrusive and Prioritized Request-Level Fault Injection for Microservice Applications." <i>IEEE Transactions on Dependable and Secure Computing</i>, 2024. DOI: 10.1109/TDSC.2024.3363902.</p>

</div>

## Chaos engineering and fault injection for LLM and agentic systems

<div class="refs">

<p>[10] D. Kikuta, H. Ikeuchi, and K. Tajiri. "ChaosEater: Fully Automating Chaos Engineering with Large Language Models." arXiv:2501.11107, 2025. Project page: https://ntt-dkiku.github.io/chaos-eater</p>

<p>[11] D. Kikuta, H. Ikeuchi, and K. Tajiri. "LLM-Powered Fully Automated Chaos Engineering: Towards Enabling Anyone to Build Resilient Software Systems at Low Cost." <i>ASE 2025, New Ideas and Emerging Results track.</i> arXiv:2511.07865, 2025.</p>

<p>[12] G. Tan, Z. Sun, J. Shi, T. Zhang, Z. He, Q. Wu, S. Liang, W. Sun, J. He, P. Chen, C. Zhang, L. K. Shar, and D. Lo. "AgentChaos: Chaos Engineering for Agent Systems via Programmatic Fault Injection." <i>41st IEEE/ACM International Conference on Automated Software Engineering (ASE 2026).</i> arXiv:2608.06790. DOI: 10.1145/3832783.3837437.</p>

<p>[13] J. Owotogbe. "Assessing and Enhancing the Robustness of LLM-Based Multi-Agent Systems Through Chaos Engineering." <i>2025 IEEE/ACM 4th International Conference on AI Engineering - Software Engineering for AI (CAIN)</i>, pp. 250-252, 2025. DOI: 10.1109/CAIN66642.2025.00039. Preprint: arXiv:2505.03096.</p>

<p>[14] J. Jia, Z. Deng, Z. Chen, Y. Wang, and Z. Zheng. "MAS-FIRE: Fault Injection and Reliability Evaluation for LLM-Based Multi-Agent Systems." arXiv:2602.19843, 2026.</p>

<p>[15] C. Zhang, Y. Li, Y. Tian, M. Bachras, and H.-A. Jacobsen. "When Agentic Executions Fail: Detecting and Localizing Runtime Faults from Telemetry" (AgentChaosBench). arXiv:2608.14680, 2026.</p>

<p>[16] "A Survey on Failure Analysis and Fault Injection in AI Systems." arXiv:2407.00125, 2024.</p>

</div>

## Failure modes of LLM, RAG and multi-agent systems

<div class="refs">

<p>[17] M. Cemri, M. Z. Pan, S. Yang, L. A. Agrawal, B. Chopra, R. Tiwari, K. Keutzer, A. Parameswaran, D. Klein, K. Ramchandran, M. Zaharia, J. E. Gonzalez, and I. Stoica. "Why Do Multi-Agent LLM Systems Fail?" <i>NeurIPS 2025, Datasets and Benchmarks Track.</i> arXiv:2503.13657.</p>

<p>[18] S. Barnett, S. Kurniawan, S. Thudumu, Z. Brannelly, and M. Abdelrazek. "Seven Failure Points When Engineering a Retrieval Augmented Generation System." <i>IEEE/ACM 3rd International Conference on AI Engineering - Software Engineering for AI (CAIN 2024)</i>, pp. 194-199. DOI: 10.1145/3644815.3644945. Preprint: arXiv:2401.05856.</p>

<p>[19] P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Kuttler, M. Lewis, W. Yih, T. Rocktaschel, S. Riedel, and D. Kiela. "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks." <i>Advances in Neural Information Processing Systems 33 (NeurIPS 2020)</i>.</p>

</div>

## Semantic evaluation, uncertainty and hallucination detection

<div class="refs">

<p>[20] S. Farquhar, J. Kossen, L. Kuhn, and Y. Gal. "Detecting hallucinations in large language models using semantic entropy." <i>Nature</i>, 630(8017):625-630, 2024. DOI: 10.1038/s41586-024-07421-0.</p>

<p>[21] L. Kuhn, Y. Gal, and S. Farquhar. "Semantic Uncertainty: Linguistic Invariances for Uncertainty Estimation in Natural Language Generation." <i>International Conference on Learning Representations (ICLR)</i>, 2023. arXiv:2302.09664.</p>

<p>[22] J. Kossen, J. Han, M. Razzak, L. Schut, S. Malik, and Y. Gal. "Semantic Entropy Probes: Robust and Cheap Hallucination Detection in LLMs." arXiv:2406.15927, 2024.</p>

<p>[23] P. Manakul, A. Liusie, and M. J. F. Gales. "SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models." <i>Conference on Empirical Methods in Natural Language Processing (EMNLP)</i>, pp. 9004-9017, 2023.</p>

<p>[24] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert. "RAGAs: Automated Evaluation of Retrieval Augmented Generation." <i>18th Conference of the European Chapter of the Association for Computational Linguistics: System Demonstrations (EACL 2024)</i>, pp. 150-158. DOI: 10.18653/v1/2024.eacl-demo.16. Preprint: arXiv:2309.15217.</p>

<p>[25] J. Saad-Falcon, O. Khattab, C. Potts, and M. Zaharia. "ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems." <i>2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL 2024)</i>, pp. 338-354. DOI: 10.18653/v1/2024.naacl-long.20.</p>

<p>[26] Z. Yang, P. Qi, S. Zhang, Y. Bengio, W. W. Cohen, R. Salakhutdinov, and C. D. Manning. "HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering." <i>Conference on Empirical Methods in Natural Language Processing (EMNLP)</i>, 2018.</p>

</div>

## Graph learning and causal analysis for system failure

<div class="refs">

<p>[27] T. N. Kipf and M. Welling. "Semi-Supervised Classification with Graph Convolutional Networks." <i>International Conference on Learning Representations (ICLR)</i>, 2017.</p>

<p>[28] W. L. Hamilton, R. Ying, and J. Leskovec. "Inductive Representation Learning on Large Graphs." <i>Advances in Neural Information Processing Systems 30 (NeurIPS 2017)</i>.</p>

<p>[29] P. Velickovic, G. Cucurull, A. Casanova, A. Romero, P. Lio, and Y. Bengio. "Graph Attention Networks." <i>International Conference on Learning Representations (ICLR)</i>, 2018.</p>

<p>[30] "Hierarchical Graph Neural Networks for Causal Discovery and Root Cause Localization." arXiv:2302.01987, 2023.</p>

<p>[31] "Root Cause Analysis of Failures in Microservices through Causal Discovery" (RCD). <i>Advances in Neural Information Processing Systems 35 (NeurIPS 2022)</i>.</p>

<p>[32] "Root Cause Analysis in Microservice Using Neural Granger Causal Discovery" (RUN). <i>Proceedings of the AAAI Conference on Artificial Intelligence</i>, 38(1), 2024. DOI: 10.1609/aaai.v38i1.27772.</p>

<p>[33] "Failure Diagnosis in Microservice Systems: A Comprehensive Survey and Analysis." arXiv:2407.01710, 2024.</p>

<p>[34] "A Comprehensive Survey on Root Cause Analysis in (Micro) Services: Methodologies, Challenges, and Trends." arXiv:2408.00803, 2024.</p>

<p>[35] P. Spirtes and C. Glymour. "An Algorithm for Fast Recovery of Sparse Causal Graphs." <i>Social Science Computer Review</i>, 9(1):62-72, 1991.</p>

<p>[36] S. Shimizu, P. O. Hoyer, A. Hyvarinen, and A. Kerminen. "A Linear Non-Gaussian Acyclic Model for Causal Discovery." <i>Journal of Machine Learning Research</i>, 7:2003-2030, 2006.</p>

<p>[37] X. Zheng, B. Aragam, P. Ravikumar, and E. P. Xing. "DAGs with NO TEARS: Continuous Optimization for Structure Learning." <i>Advances in Neural Information Processing Systems 31 (NeurIPS 2018)</i>.</p>

<p>[38] A. Sharma and E. Kiciman. "DoWhy: An End-to-End Library for Causal Inference." arXiv:2011.04216, 2020.</p>

</div>

## Adaptive experimentation

<div class="refs">

<p>[39] P. Auer, N. Cesa-Bianchi, and P. Fischer. "Finite-time Analysis of the Multiarmed Bandit Problem." <i>Machine Learning</i>, 47(2-3):235-256, 2002.</p>

</div>

## Standards and tooling

<div class="refs">

<p>[40] OpenTelemetry Authors. "Semantic Conventions for Generative AI Systems." open-telemetry/semantic-conventions-genai repository. Status: Development as of mid-2026; extracted from the main semantic-conventions repository in release v1.42.0, June 2026.</p>

<p>[41] Chaos Mesh. A cloud-native chaos engineering platform for Kubernetes. https://chaos-mesh.org</p>

<p>[42] LitmusChaos. Open-source chaos engineering for Kubernetes. https://litmuschaos.io</p>

<p>[43] Jaeger. Open-source distributed tracing platform. https://www.jaegertracing.io</p>

<p>[44] Prometheus. Open-source monitoring and time-series database. https://prometheus.io</p>

</div>

<div class="pagebreak"></div>

# Glossary

<div class="glossary">

<p><b>Agent</b> - a large language model given a role, a set of tools, and the ability to decide its own next step, rather than simply answering one question.</p>

<p><b>Agentic system</b> - an application built from several agents that pass work between each other, together with the services they depend on.</p>

<p><b>Ablation study</b> - an experiment in which one component of a system is removed to find out how much it was contributing. It is how researchers check that complexity is earning its place.</p>

<p><b>API - Application Programming Interface</b> - a defined way for one piece of software to ask another for something. Think of it as a service counter with a fixed list of things you may request and a fixed format for the answers.</p>

<p><b>Baseline</b> - a deliberately simple method used as a yardstick. If an elaborate method cannot beat a simple one, the elaboration is not justified.</p>

<p><b>Blast radius</b> - the extent of a failure's impact across dependent components. Classically counted in services; here, in corrupted claims.</p>

<p><b>Causal discovery</b> - statistical methods that attempt to work out which variable influenced which, rather than merely which variables moved together.</p>

<p><b>Chaos engineering</b> - the practice of deliberately injecting controlled failures into a running system to discover weaknesses before real users encounter them.</p>

<p><b>Circuit breaker</b> - a safety switch in software that stops sending work to a failing component, so one broken part does not bring down the rest.</p>

<p><b>Confidence interval</b> - a range that expresses how uncertain a measurement is. Reporting a number without one hides how much it might have differed by chance.</p>

<p><b>Container</b> - a running package containing an application together with everything it needs, so that it behaves the same on any machine.</p>

<p><b>Docker</b> - the most widely used tool for building and running containers.</p>

<p><b>Effect size</b> - how large a difference is, as opposed to how confident we are that it is not zero. With enough data, tiny and unimportant differences become statistically significant, so effect size is the more honest number.</p>

<p><b>Embedding</b> - a list of numbers representing the meaning of a piece of text, such that texts with similar meanings have similar numbers.</p>

<p><b>Embedding drift</b> - the situation where the numerical meaning-representations used by a system shift over time or between components, so that two parts of the system quietly stop agreeing on what is similar to what.</p>

<p><b>Falsifiable</b> - a claim is falsifiable if there is some observation that would show it to be wrong. Claims that cannot be wrong cannot be tested.</p>

<p><b>Fault injection</b> - deliberately introducing a specific failure into a system in order to observe the consequence.</p>

<p><b>GNN - Graph Neural Network</b> - a machine learning model designed to learn from data shaped like a network of connected things, by letting each thing's representation be influenced by its neighbours.</p>

<p><b>Ground truth</b> - the known-correct answer used to judge whether a system's output was right. In this project, ground truth comes from benchmark answer keys, never from another AI model's opinion.</p>

<p><b>Hallucination</b> - text produced by a language model that is fluent, confident and not supported by the evidence available to it.</p>

<p><b>HTTP 200</b> - the status code a web service returns to indicate that a request succeeded.</p>

<p><b>Hypothesis</b> - a statement proposed for testing. In this document, everything labelled as a hypothesis is untested.</p>

<p><b>JSON</b> - a common plain-text format for exchanging structured data between programs.</p>

<p><b>Kubernetes</b> - the standard system for running many containers across a cluster of machines, restarting them when they fail, and connecting them together.</p>

<p><b>Latency</b> - how long an operation takes, usually measured in milliseconds.</p>

<p><b>LLM - Large Language Model</b> - an AI system trained on very large quantities of text to produce and reason over language.</p>

<p><b>Load</b> - how much traffic a system is handling at once.</p>

<p><b>MCP - Model Context Protocol</b> - a standard way for an AI agent to discover and call external tools.</p>

<p><b>Multi-hop question answering</b> - questions that cannot be answered from a single document and require combining evidence from several.</p>

<p><b>Namespace</b> - a walled-off section of a Kubernetes cluster, used here to keep experiments from affecting anything else.</p>

<p><b>Non-determinism</b> - the property that the same input can produce different outputs on different runs. Language models are non-deterministic, which is why single-run measurements are unreliable.</p>

<p><b>Observability</b> - the ability to work out what a system is doing internally from the signals it emits.</p>

<p><b>OpenTelemetry (OTel)</b> - an open, vendor-neutral standard for collecting traces, metrics and logs from software systems.</p>

<p><b>Proxy</b> - software that sits between two communicating programs and can observe or modify what passes through, without either program being modified.</p>

<p><b>RAG - Retrieval-Augmented Generation</b> - an approach in which a language model first retrieves relevant documents and then uses them to compose its answer, rather than relying only on what it memorised during training.</p>

<p><b>Reranker</b> - a second, more careful model that reorders search results after a fast first pass.</p>

<p><b>RL - Reinforcement Learning</b> - a family of machine learning methods in which an agent learns which actions to take by receiving rewards for good outcomes.</p>

<p><b>ROC-AUC</b> - a single number summarising how well a detector separates two classes across all possible thresholds. 0.5 is no better than guessing; 1.0 is perfect.</p>

<p><b>Semantic</b> - relating to meaning, as opposed to form. A semantically wrong response can be perfectly well formed.</p>

<p><b>Semantic Blast Radius (SBR)</b> - the central concept of this proposal: a measure of how far a corrupted meaning travels through an agentic system, weighted by how much damage it does and how important the affected components are.</p>

<p><b>Span</b> - one recorded unit of work inside a traced request, for example a single database query.</p>

<p><b>Steady-state hypothesis</b> - in chaos engineering, the measurable property that is expected to hold while an experiment runs, and whose violation triggers the abort.</p>

<p><b>Telemetry</b> - the data a system emits about its own behaviour.</p>

<p><b>Token</b> - roughly a word-piece; the unit in which language models read and write text, and the unit in which their use is billed.</p>

<p><b>Trace</b> - the complete tree of spans describing everything that happened while handling one request.</p>

<p><b>Vector database</b> - a database that stores embeddings and can rapidly find the stored items most similar in meaning to a query.</p>

</div>
