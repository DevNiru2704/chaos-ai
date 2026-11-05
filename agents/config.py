"""Configuration for the Phase B multi-agent semantic blast radius system.

A separate package from baseline/, since this is a different system being measured against the
Phase A baseline, not an extension of it. Every value here can be overridden with an environment
variable, the same convention baseline/config.py uses, so later issues (the pipeline, the fault
injector, the SBR metric, the campaign runner) all read from one place instead of inventing their
own config conventions.
"""

import os

# The model that runs the planner, researcher, and verifier agents (issue 3). Same default as
# baseline/config.py's MODEL_NAME, so the single-agent and multi-agent systems are not confounded
# by comparing two different base models.
AGENT_MODEL_NAME = os.environ.get("AGENT_MODEL_NAME", "Qwen/Qwen2.5-1.5B-Instruct")

# The sentence embedding model used to build the per-question retrieval index (issue 2). A small,
# standard sentence-transformers model; nothing in baseline/ produces an embedding, so this is a
# new model, not reused from Phase A.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"
)

# Number of HotpotQA questions in a run. Small by default for smoke testing; issue 10's campaign
# raises this considerably, the same relationship baseline/config.py's NUM_QUESTIONS has to the
# full 300-question Phase A run.
NUM_QUESTIONS = int(os.environ.get("AGENT_NUM_QUESTIONS", "8"))

# Number of completions sampled per researcher/verifier call (issue 3), the same entropy-style
# multi-sampling baseline/config.py's NUM_SAMPLES does for issue 8's cheap-signal detectors. The
# planner step always samples once, since it only needs a single rewritten query.
NUM_SAMPLES = int(os.environ.get("AGENT_NUM_SAMPLES", "10"))

# Random seed, matching baseline/config.py's SEED value so Phase A and Phase B results are
# comparable under the same seed when issue 11 writes up the final comparison.
SEED = int(os.environ.get("AGENT_SEED", "20260922"))

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "evaluation", "results")
