# Related work: positioning Project Ananke against Strands C and D

Addresses GitHub issue #33. "Strand" is the novelty review's term (`docs/Novelty report ChaosAI.pdf`, Section 3): Strand C is fault injection for agentic systems, Strand D is semantic error propagation and cascade measurement. The review's Section 10 asks for this page, and says that if the claim survives it, the novelty claim is sound. Every claim about a paper below was checked against the full-text summary in `research_papers/`, and the one statement about AgentChaos that the summaries did not contain was checked against the paper itself (see "What was checked").

## The positioned claim

Existing agentic fault-injection frameworks work at the prompt, message and large language model (LLM) application programming interface (API) layers, and judge impact through end-of-run task success. MAS-FIRE (Jia et al., 2026) injects into prompts, responses and message routing. AgentChaos (Tan et al., 2026) injects into the HTTP responses between an agent and its LLM provider. llmmas-otel (Seyedghorban et al., 2026) injects at agent-to-agent messages, tool calls and LLM calls, and records the effect as OpenTelemetry traces. None of the three injects into the retrieval and memory substrate that supplies meaning to the model: the vector index, the embeddings, the reranker and the memory store. Project Ananke injects there, and measures the effect as a continuous propagation quantity, Semantic Blast Radius (SBR), instead of a pass or fail label. This is a narrower claim than "no existing framework addresses this space", and it is the one the novelty review recommends.

## Strand C: fault injection for agentic systems

| Work | Where it injects | What it judges | What separates Project Ananke |
|---|---|---|---|
| MAS-FIRE | Prompts, responses, message routing (15 fault types) | Robustness score per fault type, as a share of catastrophic collapses avoided | Injects below the conversation, into index, embeddings, reranker and memory; scores propagation continuously |
| AgentChaos | HTTP responses from the LLM provider (crash, omission and value faults, 65 configurations) | Task pass rate, silent-failure share, diagnosis accuracy | Injects below the API boundary; AgentChaos itself says semantic faults originate in the model, so it classifies them but does not inject them |
| llmmas-otel | Agent messages, tool calls, LLM calls | Aligned faulty and clean traces, inspected by hand | Its own stated limits exclude memory-related faults, and it has no analysis layer such as paired-run differencing |

Two things from this strand are adopted rather than contested. llmmas-otel pairs a faulty run with a clean baseline run of the same input, and Project Ananke's campaign does the same (`evaluation/campaign.py`). AgentChaos measures the silent-failure phenomenon on real agent systems, for example silent failures in up to 65.71 percent of failed cases for AutoGen, which is better evidence for the project's premise than its own simulator.

## Strand D: semantic error propagation and cascade measurement

Jamshidi et al. (2026) score claim-level hallucination at each position of a three-agent chain and report an amplification factor. Xie et al. (2026) model error cascades as spread over a directed dependency graph of agents, with an amplification condition based on the spectral radius of the adjacency matrix, and propose a mitigation. Cemri et al. (2025) contribute MAST (Multi-Agent System Failure Taxonomy), fourteen failure modes derived from 150 real traces with inter-annotator agreement of 0.88 (Cohen's kappa, a chance-corrected agreement score), without injecting anything. So the phenomenon of semantic propagation is already measured, and Project Ananke cannot claim to have discovered it. What these works do not provide is a single normalised, structurally weighted scalar over a general agent graph that is computed against a clean paired run and meant to be used operationally. The scalar SBR does that, but whether it is useful operationally is a question the Phase B data does not yet answer (next sections).

## The Jamshidi finding is an argument for this design

Jamshidi et al. found net attenuation, not amplification, of a normalised hallucination score along a three-agent chain: it fell from 0.422 at the first agent to 0.272 at the last, an amplification factor of about 0.64. Over the same chain, factual accuracy still declined, from 0.789 to 0.769. We read this as direct evidence that a hallucination-rate metric alone can miss real degradation: the quantity that looked like it was healing was not the quantity that mattered. That is why SBR is built from `D(v)`, per-node damage between a clean and a faulted run of the same question, and not from a hallucination rate, so that it responds to a change in the answer and in the evidence feeding it, whether or not the change looks like a hallucination. This is the project's own design argument, made here before anyone raises the finding against it.

**Status: this is a design argument, not yet a demonstrated result.** See the next section.

## What Phase B has and has not shown

Status labels follow the repository's house style. All numbers are from the 1,080-run campaign (30 questions, 3 repeats, 12 fault configurations; `evaluation/results/campaign_summary.json`).

- **Shown.** SBR rises with injected intensity (mean 0.099 low, 0.125 medium, 0.148 high). The cheap signals correlate positively with SBR (best Spearman rho +0.40, `researcher_semantic_entropy`). No faulted run raised a node error, so the error channel of classical monitoring is silent for these faults.
- **Not shown.** SBR does not track the drop in answer correctness: the correlation is between -0.014 and -0.019 at every decay value tested, so the fitted decay value is effectively arbitrary and the sign is the opposite of the intended one. This is the open question for the "SBR responds to answer quality damage" argument above. The cheap signal's discrimination of fault-induced errors is not distinguishable from chance (AUROC 0.608, 95 percent confidence interval 0.419 to 0.732).
- **Not what it first looked like.** The latency channel is not silent: faulted runs fall outside the clean runs' latency band more often than clean runs do (66 percent against 44 percent), so "semantic faults leave latency unchanged" is not supported with this band. An earlier reading of 33 percent "silent" failures was a baseline error and is corrected in the repository.

The positioned claim above rests on where Project Ananke injects and on what it measures, both of which are real. The operational half of the novelty claim, using the signal as an abort criterion, is open until SBR is shown to track answer damage.

## What was checked

- The full-text summaries in `research_papers/` for MAS-FIRE, AgentChaos, llmmas-otel, Jamshidi, Xie and MAST were used for every claim about those papers, and all but the next two points are stated there.
- The statement that AgentChaos classifies semantic faults but does not inject them, because they originate in the model rather than the API layer, is in AgentChaos Section 3 ("Value faults"), checked against the paper's HTML.
- The 65.71 percent silent-failure share for AutoGen comes from the AgentChaos summary in `research_papers/` (Claude-Sonnet-4.5 backbone) and was not re-checked against the paper's table here.
- The novelty review gives the amplification factor as 0.644 and the Jamshidi summary gives 0.645. The ratio of the two reported scores is 0.6445, so this page says "about 0.64".
- No new references were added to `docs/references.md`: every work cited here is already listed there.

## References

- Cemri, M., Pan, M. Z., Yang, S., Agrawal, L. A., Chopra, B., Tiwari, R., Keutzer, K., Parameswaran, A., Klein, D., Ramchandran, K., Zaharia, M., Gonzalez, J. E., & Stoica, I. (2025). Why do multi-agent LLM systems fail? arXiv:2503.13657.
- Jamshidi, S., Moradi Dakhel, A., Nafi, K. W., & Khomh, F. (2026). Hallucination cascade: Analyzing error propagation in multi-agent LLM systems. arXiv:2606.07937.
- Jia, J., Deng, Z., Chen, Z., Wang, Y., & Zheng, Z. (2026). MAS-FIRE: Fault injection and reliability evaluation for LLM-based multi-agent systems. arXiv:2602.19843.
- Seyedghorban, Z., Klimov, E., van Deursen, A., Panichella, A., & Kulahcioglu Ozkan, B. (2026). Observability and fault injection for LLM-based multi-agent systems in software engineering. In 2026 IEEE Conference on Software Testing, Verification and Validation (ICST). https://doi.org/10.1109/ICST69053.2026.00037
- Tan, G., Sun, Z., Shi, J., Zhang, T., He, Z., Wu, Q., Liang, S., Sun, W., He, J., Chen, P., Zhang, C., Shar, L. K., & Lo, D. (2026). AgentChaos: Chaos engineering for agent systems via programmatic fault injection. In Proceedings of the 41st IEEE/ACM International Conference on Automated Software Engineering (ASE '26). https://doi.org/10.1145/3832783.3837437
- Xie, Y., Zhu, C., Zhang, X., Zhu, T., Ye, D., Qi, M., Chen, H., & Zhou, W. (2026). From spark to fire: Modeling and mitigating error cascades in LLM-based multi-agent collaboration. arXiv:2603.04474.
