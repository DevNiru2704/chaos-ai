"""Configuration for the single-agent semantic entropy baseline.

Reproduces Farquhar et al., "Detecting hallucinations in large language models using semantic
entropy" (Nature, 2024). Every value here can be overridden with an environment variable so the
pipeline can be pointed at a bigger model on better hardware without touching code.
"""

import os

# The model that answers questions. Small and permissively licensed by default so this runs on
# modest hardware; swap via MODEL_NAME for a larger model if available.
MODEL_NAME = os.environ.get("BASELINE_MODEL_NAME", "Qwen/Qwen2.5-1.5B-Instruct")

# The natural language inference model used for bidirectional entailment clustering, per the
# paper's method.
NLI_MODEL_NAME = os.environ.get("BASELINE_NLI_MODEL_NAME", "microsoft/deberta-large-mnli")

# Number of completions sampled per question for entropy estimation.
NUM_SAMPLES = int(os.environ.get("BASELINE_NUM_SAMPLES", "10"))

# Sampling temperature for the M completions above. The paper samples at temperature 1.0.
SAMPLE_TEMPERATURE = float(os.environ.get("BASELINE_SAMPLE_TEMPERATURE", "1.0"))

# Max new tokens per generated answer. Kept short since TriviaQA answers are brief factual
# strings, not long-form text.
MAX_NEW_TOKENS = int(os.environ.get("BASELINE_MAX_NEW_TOKENS", "32"))

# Device selection: "cuda" if available, otherwise "cpu". Resolved lazily in model_client so
# importing this module never touches torch.
DEVICE = os.environ.get("BASELINE_DEVICE", "auto")

# Dataset subset size. The base-code smoke test uses a small number; the full benchmark run
# (phase-plan issue #1) raises this considerably.
NUM_QUESTIONS = int(os.environ.get("BASELINE_NUM_QUESTIONS", "8"))

# Which closed-book QA dataset to evaluate against: "trivia_qa" or "nq_open". See
# baseline/dataset.py. Added for cross-dataset validation, phase-plan issue #5.
DATASET = os.environ.get("BASELINE_DATASET", "trivia_qa")

# Random seed for reproducibility of the question subset and sampling.
SEED = int(os.environ.get("BASELINE_SEED", "20260922"))

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
