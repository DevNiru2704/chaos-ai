# References

Every research paper, standard, or tool referenced across this repository's documents,
compiled into one deduplicated list. Sources: `docs/chaosai_proposal.md` (References section,
44 entries) and `docs/Novelty report ChaosAI.pdf` (Section 8 verified references, and Section 9
items the report itself flags as encountered only second-hand and not yet independently
verified). Entries appearing in both source documents are marked accordingly rather than
listed twice.

## Chaos engineering foundations

- A. Basiri, N. Behnam, R. de Rooij, L. Hochstein, L. Kosewski, J. Reynolds, C. Rosenthal.
  "Chaos Engineering." *IEEE Software*, 33(3):35-41, 2016. DOI: 10.1109/MS.2016.60. Preprint:
  arXiv:1702.05843. *(proposal + novelty report)*
- A. Basiri, A. Blohowiak, L. Hochstein, N. Jones, C. Rosenthal. *Chaos Engineering: Building
  Confidence in System Behavior Through Experiments.* O'Reilly Media, 2017. *(proposal)*
- A. Basiri, L. Hochstein, N. Jones, H. Tucker. "Automating Chaos Experiments in Production."
  ICSE-SEIP 2019, pp. 31-40. DOI: 10.1109/ICSE-SEIP.2019.00012. *(novelty report)*
- A. Blohowiak, A. Basiri, L. Hochstein, C. Rosenthal. "A Platform for Automating Chaos
  Experiments." ISSREW 2016, pp. 5-8. *(proposal + novelty report)*
- P. Alvaro, J. Rosen, J. M. Hellerstein. "Lineage-driven Fault Injection." ACM SIGMOD 2015,
  pp. 331-346. DOI: 10.1145/2723372.2723711. *(proposal)*
- P. Alvaro, K. Andrus, C. Sanden, C. Rosenthal, A. Basiri, L. Hochstein. "Automating Failure
  Testing Research at Internet Scale." ACM SoCC 2016, pp. 17-28. *(proposal)*
- H. Ikeuchi, A. Watanabe, Y. Takahashi. "Coverage Based Failure Injection Toward Efficient
  Chaos Engineering." ICC 2023, pp. 4571-4577. DOI: 10.1109/ICC45041.2023.10279387.
  *(proposal)*
- E. Esen, A. Akbulut, C. Catal. "Chaos Experiments in Microservice Architectures." *Computer
  Standards & Interfaces*, 97, 104116, 2026. DOI: 10.1016/j.csi.2025.104116. *(novelty report)*
- S. Fossati, D. A. Tamburri, M. Di Penta, M. Tonnarelli. "'Let It Be Chaos in the Plumbing!'
  Usage and Efficacy of Chaos Engineering in DevOps Pipelines." ICSME 2025, pp. 282-294. DOI:
  10.1109/ICSME64153.2025.00034. *(novelty report)*
- J. Owotogbe, I. Kumara, W.-J. van den Heuvel, D. A. Tamburri. "Chaos Engineering: A
  Multi-Vocal Literature Review." *ACM Computing Surveys*, 58(7):1-44, 2025. DOI:
  10.1145/3777375. Covers 96 academic/grey sources, Jan 2016 - Apr 2024; the canonical survey
  of the field. *(novelty report; also cited in proposal as arXiv:2412.01416)*
- "Chaos Engineering in the Wild: Findings from GitHub." arXiv:2505.13654, 2025. *(proposal)*
- H. Chen, P. Chen, G. Yu, X. Li, Z. He, H. Zhang. "MicroFI: Non-Intrusive and Prioritized
  Request-Level Fault Injection for Microservice Applications." *IEEE Transactions on
  Dependable and Secure Computing*, 2024. DOI: 10.1109/TDSC.2024.3363902. *(proposal)*

## Chaos engineering performed by LLMs (adjacent, not competing)

- D. Kikuta, H. Ikeuchi, K. Tajiri. "ChaosEater: Fully Automating Chaos Engineering with Large
  Language Models." arXiv:2501.11107, 2025. Project page:
  https://ntt-dkiku.github.io/chaos-eater *(proposal + novelty report)*
- D. Kikuta, H. Ikeuchi, K. Tajiri. "LLM-Powered Fully Automated Chaos Engineering: Towards
  Enabling Anyone to Build Resilient Software Systems at Low Cost." ASE 2025, New Ideas and
  Emerging Results track. arXiv:2511.07865, 2025. *(proposal + novelty report)*

## Fault injection for agentic and multi-agent LLM systems (directly competing prior art)

- J. Jia, Z. Deng, Z. Chen, Y. Wang, Z. Zheng. "MAS-FIRE: Fault Injection and Reliability
  Evaluation for LLM-Based Multi-Agent Systems." arXiv:2602.19843, 2026. Closest prior work to
  the proposed fault-injection contribution; taxonomy of 15 fault types injected via prompt
  modification, response rewriting, and message-routing manipulation. *(proposal + novelty
  report)*
- G. Tan, Z. Sun, J. Shi, T. Zhang, Z. He, Q. Wu, S. Liang, W. Sun, J. He, P. Chen, C. Zhang,
  L. K. Shar, D. Lo. "AgentChaos: Chaos Engineering for Agent Systems via Programmatic Fault
  Injection." ASE 2026. arXiv:2608.06790. DOI: 10.1145/3832783.3837437. Injects crash, omission,
  and value faults at the LLM API layer across 65 configurations. *(proposal + novelty report)*
- J. Owotogbe. "Assessing and Enhancing the Robustness of LLM-Based Multi-Agent Systems Through
  Chaos Engineering." CAIN 2025 (doctoral symposium), pp. 250-252. DOI:
  10.1109/CAIN66642.2025.00039. Preprint: arXiv:2505.03096. *(proposal)*
- Z. Seyedghorban, E. Klimov, A. van Deursen, A. Panichella, B. Kulahcioglu Ozkan.
  "Observability and Fault Injection for LLM-Based Multi-Agent Systems in Software
  Engineering" (llmmas-otel). ICST 2026. DOI: 10.1109/ICST69053.2026.00037. Combines
  OpenTelemetry tracing with fault injection at workflow, agent, inter-agent, tool-call, and
  LLM-invocation boundaries. *(novelty report)*
- C. Zhang, Y. Li, Y. Tian, M. Bachras, H.-A. Jacobsen. "When Agentic Executions Fail:
  Detecting and Localizing Runtime Faults from Telemetry" (AgentChaosBench). arXiv:2608.14680,
  2026. *(proposal)*
- "A Survey on Failure Analysis and Fault Injection in AI Systems." arXiv:2407.00125, 2024.
  *(proposal)*

## Failure taxonomies and semantic error propagation in multi-agent/RAG systems

- M. Cemri, M. Z. Pan, S. Yang, L. A. Agrawal, B. Chopra, R. Tiwari, K. Keutzer, A.
  Parameswaran, D. Klein, K. Ramchandran, M. Zaharia, J. E. Gonzalez, I. Stoica. "Why Do
  Multi-Agent LLM Systems Fail?" (MAST). NeurIPS 2025, Datasets and Benchmarks Track. arXiv:2503.13657.
  Empirically grounded taxonomy of 14 failure modes across 1,600+ annotated traces from 7
  frameworks; inter-annotator agreement kappa = 0.88. *(proposal + novelty report)*
- S. Barnett, S. Kurniawan, S. Thudumu, Z. Brannelly, M. Abdelrazek. "Seven Failure Points When
  Engineering a Retrieval Augmented Generation System." CAIN 2024, pp. 194-199. DOI:
  10.1145/3644815.3644945. Preprint: arXiv:2401.05856. *(proposal)*
- S. Jamshidi, A. Moradi Dakhel, K. W. Nafi, F. Khomh. "Hallucination Cascade: Analyzing Error
  Propagation in Multi-Agent LLM Systems." arXiv:2606.07937, 2026. Tracks claim-level factual
  inconsistency across 500 cascade experiments in 10 domains; found net *attenuation* of
  hallucination score across a three-agent chain (0.422 to 0.272) alongside a decline in
  factual accuracy (0.789 to 0.769) - a counter-intuitive finding worth addressing directly in
  any related-work discussion. *(novelty report)*
- Y. Xie, C. Zhu, X. Zhang, T. Zhu, D. Ye, M. Qi, H. Chen, W. Zhou. "From Spark to Fire:
  Modeling and Mitigating Error Cascades in LLM-Based Multi-Agent Collaboration."
  arXiv:2603.04474, 2026. Models error cascades via informational-cascade and epidemic-process
  theory. *(novelty report)*
- P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Kuttler, M. Lewis, W.
  Yih, T. Rocktaschel, S. Riedel, D. Kiela. "Retrieval-Augmented Generation for
  Knowledge-Intensive NLP Tasks." NeurIPS 2020. *(proposal)*

## Semantic evaluation, uncertainty, and hallucination detection

- S. Farquhar, J. Kossen, L. Kuhn, Y. Gal. "Detecting Hallucinations in Large Language Models
  Using Semantic Entropy." *Nature*, 630(8017):625-630, 2024. DOI:
  10.1038/s41586-024-07421-0. Introduces semantic entropy: meaning-level uncertainty via
  clustering of semantically equivalent samples, without ground-truth labels. *(proposal +
  novelty report)*
- L. Kuhn, Y. Gal, S. Farquhar. "Semantic Uncertainty: Linguistic Invariances for Uncertainty
  Estimation in Natural Language Generation." ICLR 2023. arXiv:2302.09664. *(proposal)*
- J. Kossen, J. Han, M. Razzak, L. Schut, S. Malik, Y. Gal. "Semantic Entropy Probes: Robust
  and Cheap Hallucination Detection in LLMs." arXiv:2406.15927, 2024. Approximates semantic
  entropy from hidden states rather than by sampling multiple generations, targeting the cost
  problem. *(proposal + novelty report)*
- P. Manakul, A. Liusie, M. J. F. Gales. "SelfCheckGPT: Zero-Resource Black-Box Hallucination
  Detection for Generative Large Language Models." EMNLP 2023, pp. 9004-9017. *(proposal)*
- S. Es, J. James, L. Espinosa-Anke, S. Schockaert. "RAGAs: Automated Evaluation of Retrieval
  Augmented Generation." EACL 2024, System Demonstrations, pp. 150-158. DOI:
  10.18653/v1/2024.eacl-demo.16. Preprint: arXiv:2309.15217. *(proposal + novelty report)*
- J. Saad-Falcon, O. Khattab, C. Potts, M. Zaharia. "ARES: An Automated Evaluation Framework
  for Retrieval-Augmented Generation Systems." NAACL 2024, pp. 338-354. DOI:
  10.18653/v1/2024.naacl-long.20. *(proposal)*
- Z. Yang, P. Qi, S. Zhang, Y. Bengio, W. W. Cohen, R. Salakhutdinov, C. D. Manning.
  "HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering." EMNLP 2018.
  Proposed as the primary benchmark task for the testbed. *(proposal)*

## Graph learning and causal analysis for system failure

- T. N. Kipf, M. Welling. "Semi-Supervised Classification with Graph Convolutional Networks."
  ICLR 2017. *(proposal)*
- W. L. Hamilton, R. Ying, J. Leskovec. "Inductive Representation Learning on Large Graphs."
  NeurIPS 2017. *(proposal)*
- P. Velickovic, G. Cucurull, A. Casanova, A. Romero, P. Lio, Y. Bengio. "Graph Attention
  Networks." ICLR 2018. *(proposal)*
- "Hierarchical Graph Neural Networks for Causal Discovery and Root Cause Localization."
  arXiv:2302.01987, 2023. *(proposal)*
- "Root Cause Analysis of Failures in Microservices through Causal Discovery" (RCD). NeurIPS
  2022. *(proposal)*
- "Root Cause Analysis in Microservice Using Neural Granger Causal Discovery" (RUN). AAAI 2024,
  38(1). DOI: 10.1609/aaai.v38i1.27772. *(proposal)*
- "Failure Diagnosis in Microservice Systems: A Comprehensive Survey and Analysis."
  arXiv:2407.01710, 2024. *(proposal)*
- "A Comprehensive Survey on Root Cause Analysis in (Micro) Services: Methodologies,
  Challenges, and Trends." arXiv:2408.00803, 2024. *(proposal)*
- P. Spirtes, C. Glymour. "An Algorithm for Fast Recovery of Sparse Causal Graphs." *Social
  Science Computer Review*, 9(1):62-72, 1991. The PC algorithm. *(proposal)*
- S. Shimizu, P. O. Hoyer, A. Hyvarinen, A. Kerminen. "A Linear Non-Gaussian Acyclic Model for
  Causal Discovery." *Journal of Machine Learning Research*, 7:2003-2030, 2006. LiNGAM.
  *(proposal)*
- X. Zheng, B. Aragam, P. Ravikumar, E. P. Xing. "DAGs with NO TEARS: Continuous Optimization
  for Structure Learning." NeurIPS 2018. *(proposal)*
- A. Sharma, E. Kiciman. "DoWhy: An End-to-End Library for Causal Inference."
  arXiv:2011.04216, 2020. *(proposal)*

## Adaptive experimentation

- P. Auer, N. Cesa-Bianchi, P. Fischer. "Finite-time Analysis of the Multiarmed Bandit
  Problem." *Machine Learning*, 47(2-3):235-256, 2002. UCB1. *(proposal)*

## Standards and tooling

- OpenTelemetry Authors. "Semantic Conventions for Generative AI Systems."
  open-telemetry/semantic-conventions-genai repository. Development status as of mid-2026;
  extracted from the main semantic-conventions repo in v1.42.0, June 2026. *(proposal)*
- Chaos Mesh. Cloud-native chaos engineering platform for Kubernetes.
  https://chaos-mesh.org *(proposal)*
- LitmusChaos. Open-source chaos engineering for Kubernetes. https://litmuschaos.io
  *(proposal)*
- Jaeger. Open-source distributed tracing platform. https://www.jaegertracing.io *(proposal)*
- Prometheus. Open-source monitoring and time-series database. https://prometheus.io
  *(proposal)*

## Unverified - flagged for follow-up before citing

The novelty report encountered these only through other papers' bibliographies; their full
author lists and publication details were not independently confirmed against a primary
source, so they are listed separately rather than folded into the sections above. Verify each
before citing in any submitted document.

- "PropGuard: Safeguarding LLM-MAS via Propagation-Aware Exploration and Remediation."
  arXiv:2605.16346, 2026. Directly relevant to the semantic circuit-breaker contribution (C4) -
  verify first.
- "Collective Hallucination in Multi-Agent LLMs: Modeling and Defense." arXiv:2606.07941,
  2026.
- "Contagion Networks: Evaluator Bias Propagation in Multi-Agent LLM Systems."
  arXiv:2606.20493, 2026.
- "On the Resilience of LLM-Based Multi-Agent Collaboration with Faulty Agents."
  arXiv:2408.00989, 2024.
- M. Zhang, O. Press, W. Merrill, A. Liu, N. A. Smith. "How Language Model Hallucinations Can
  Snowball." ICML 2024. arXiv:2305.13534.
- Filibuster / Service-level Fault Injection Testing (Meiklejohn et al., 2021). Closest
  classical analogue to intelligent fault-space reduction; relevant to the adaptive scheduler
  contribution (C5/C6).
- "AI-Driven Fault Injection Testing with Reinforcement Learning." *Asian Journal of Research
  in Computer Science*, 2025. Main prior art against the adaptive scheduler contribution; cite
  with care, low-tier venue, reported gains not independently replicated.
