"""Loads a local causal language model and samples answers with per-sequence log-probabilities.

The semantic entropy method needs, for each question, several sampled answers plus each
answer's own sequence probability under the model (to weight entailment clusters). This module
is the only place that touches the generation model directly.
"""

from dataclasses import dataclass

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from baseline import config


@dataclass
class Sample:
    text: str
    log_prob: float  # sum of per-token log-probs, unnormalized
    num_tokens: int

    @property
    def length_normalized_log_prob(self) -> float:
        return self.log_prob / max(self.num_tokens, 1)


def resolve_device() -> str:
    if config.DEVICE != "auto":
        return config.DEVICE
    return "cuda" if torch.cuda.is_available() else "cpu"


class ModelClient:
    def __init__(self, model_name: str = config.MODEL_NAME):
        # Seeds the sampling itself, not just which questions get picked (dataset.py already
        # seeds that part). Without this, do_sample=True in sample_answers() draws from an
        # unseeded global generator, so two runs of the same questions produce different
        # answers and different entropy values every time. This makes the full run
        # reproducible on a given machine; exact bit-for-bit reproducibility across different
        # GPU hardware is not guaranteed even with a fixed seed, since kernel-level floating
        # point behavior can differ between devices.
        torch.manual_seed(config.SEED)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(config.SEED)

        self.device = resolve_device()
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(model_name, dtype=dtype)
        self.model.to(self.device)
        self.model.eval()
        if self.tokenizer.pad_token_id is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

    def _build_prompt(self, question: str) -> str:
        messages = [
            {
                "role": "system",
                "content": (
                    "Answer the question as briefly and factually as possible. Give only the "
                    "answer, with no explanation."
                ),
            },
            {"role": "user", "content": question},
        ]
        return self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )

    @torch.no_grad()
    def sample_answers(self, question: str, num_samples: int = config.NUM_SAMPLES) -> list[Sample]:
        """Draws `num_samples` completions for `question`, each with its log-probability."""
        prompt = self._build_prompt(question)
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        prompt_len = inputs["input_ids"].shape[1]

        samples = []
        for _ in range(num_samples):
            output = self.model.generate(
                **inputs,
                do_sample=True,
                temperature=config.SAMPLE_TEMPERATURE,
                max_new_tokens=config.MAX_NEW_TOKENS,
                return_dict_in_generate=True,
                output_scores=True,
                pad_token_id=self.tokenizer.pad_token_id,
            )
            generated_ids = output.sequences[0][prompt_len:]
            text = self.tokenizer.decode(generated_ids, skip_special_tokens=True).strip()

            log_prob = 0.0
            for step, score in enumerate(output.scores):
                token_id = generated_ids[step].item()
                log_probs = torch.log_softmax(score[0], dim=-1)
                log_prob += log_probs[token_id].item()

            samples.append(
                Sample(text=text, log_prob=log_prob, num_tokens=len(generated_ids))
            )
        return samples
