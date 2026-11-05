"""Sanity check for issue 23: retrieval returns a supporting paragraph first, most of the time.

Not a rigorous evaluation, only a check that retrieval works at all before the pipeline and
fault injector are built on top of it. Run from the repo root: python -m agents.check_retrieval
"""

from agents.dataset import load_questions
from agents.retrieval import RetrievalIndex

NUM_CHECKED = 5
MIN_HITS = 4


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    index = RetrievalIndex()

    hits = 0
    for ex in examples:
        embeddings = index.embed_paragraphs(ex.context)
        assert embeddings.shape[0] == len(ex.context)
        top = index.search(ex.question, embeddings, top_k=3)
        top_title = ex.context[top[0]][0]
        gold_titles = {title for title, _ in ex.supporting_facts}
        hit = top_title in gold_titles
        hits += hit
        print(f"{'HIT ' if hit else 'MISS'} top={top_title!r} gold={sorted(gold_titles)}")
        print(f"     Q: {ex.question}")

    print(f"{hits}/{NUM_CHECKED} questions had a supporting paragraph ranked first")
    assert hits >= MIN_HITS, f"expected at least {MIN_HITS}/{NUM_CHECKED}, got {hits}"


if __name__ == "__main__":
    main()
