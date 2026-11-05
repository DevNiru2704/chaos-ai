"""Sanity check for issue 24: the three-agent pipeline runs end to end and produces a reasonable
answer, at least some of the time. Not a rigorous evaluation, only a check that the pipeline
works at all before fault injection and scoring are built on top of it. Run from the repo root:
python -m agents.check_pipeline
"""

from agents import config
from agents.dataset import HotpotExample, load_questions
from agents.pipeline import MemoryStore, run_pipeline
from agents.retrieval import RetrievalIndex
from baseline.dataset import is_correct
from baseline.model_client import ModelClient

NUM_CHECKED = 5
MIN_HITS = 1


def first_supporting_sentence(example: HotpotExample) -> str:
    title, sent_id = example.supporting_facts[0]
    for ctx_title, sentences in example.context:
        if ctx_title == title and sent_id < len(sentences):
            return sentences[sent_id]
    return ""


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    retrieval_index = RetrievalIndex()
    memory = MemoryStore()

    hits = 0
    for example in examples:
        memory.write(example.id, first_supporting_sentence(example))
        run = run_pipeline(client, example, retrieval_index, memory)
        hit = is_correct(run.final_answer, [example.answer])
        hits += hit
        print(f"{'HIT ' if hit else 'MISS'} final={run.final_answer!r} ref={example.answer!r}")
        print(f"     Q: {example.question}")

    print(f"{hits}/{NUM_CHECKED} final answers were a correct or near correct match")
    assert hits >= MIN_HITS, f"expected at least {MIN_HITS}/{NUM_CHECKED}, got {hits}"


if __name__ == "__main__":
    main()
