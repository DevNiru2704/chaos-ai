"""Paired fault injection campaign (issue 31): the real sample size the earlier checks lacked.

For each question and repeat, one clean pass plus one faulted pass per fault type x intensity,
every faulted run paired with the clean run of the same question under the same seed (common
random numbers, as in check_damage.py). Repeat r reseeds with SEED + crc32(question id) + r, so
repeats differ in sampling noise only; embedding_drift's noise (chaos/injector.py) is fixed per
question and does not change between repeats.

Every run is appended to a JSONL file as soon as it finishes, so a crash or Ctrl-C costs one run,
not the campaign; rerunning the same command skips what is already there. Per-node damages are
stored rather than only sbr, so lambda can be refit without rerunning anything.

Run from the repo root:
    python -m evaluation.campaign --questions 30 --repeats 3
    python -m evaluation.campaign --analyze-only      # lambda fit + silent-failure check
"""

import argparse
import json
import logging
import os
import statistics
import zlib

from scipy.stats import spearmanr

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.dataset import is_correct
from baseline.entailment import EntailmentModel
from baseline.model_client import ModelClient
from chaos.injector import FAULT_TARGETS, INTENSITIES, FaultSpec
from evaluation.check_calibration import SCORE_NAMES
from evaluation.calibration import spearman_correlations
from evaluation.check_damage import _FAULT_NODE, _reseed
from evaluation.check_sbr import PROVISIONAL_LAM
from evaluation.cheap_signal import score_run
from evaluation.damage import node_damage
from evaluation.sbr import semantic_blast_radius
from telemetry.trace import NODES, run_traced

log = logging.getLogger(__name__)

RUNS_PATH = os.path.join(config.RESULTS_DIR, "campaign_runs.jsonl")
SUMMARY_PATH = os.path.join(config.RESULTS_DIR, "campaign_summary.json")
LAMBDA_GRID = (0.0, 0.15, 0.35, 0.6, 1.0)
# A node's latency counts as "normal" if it falls inside the clean runs' 5th-95th percentile.
LATENCY_BAND = (0.05, 0.95)


def _load_runs(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    runs = []
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            try:
                runs.append(json.loads(line))
            except json.JSONDecodeError:
                log.warning("skipping unparseable line in %s (likely a truncated write "
                            "from a crash mid-append)", path)
    return runs


def _append(path: str, record: dict) -> None:
    with open(path, "a") as f:
        f.write(json.dumps(record, default=float) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _infra(trace) -> dict:
    return {
        "latency_ms": {n: trace.nodes[n].latency_ms for n in NODES if n in trace.nodes},
        "had_error": {n: trace.nodes[n].had_error for n in NODES if n in trace.nodes},
    }


def run_campaign(num_questions: int, repeats: int, path: str = RUNS_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    existing = _load_runs(path)
    done_clean = {(r["question_id"], r["repeat"]) for r in existing if r["kind"] == "clean"}
    done_faulted = {
        (r["question_id"], r["repeat"], r["fault_type"], r["intensity"])
        for r in existing
        if r["kind"] == "faulted"
    }

    examples = load_questions(num_questions=num_questions)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    index = RetrievalIndex()
    memory = MemoryStore()
    entailment_model = EntailmentModel()

    # Untimed warm-up so first-call costs do not land on the first question's latencies.
    memory.write(examples[0].id, first_supporting_sentence(examples[0]))
    run_traced(client, examples[0], index, memory, None)

    combos = [(ft, lvl) for ft in FAULT_TARGETS for lvl in INTENSITIES]
    total = len(examples) * repeats * (1 + len(combos))
    finished = len(existing)
    for ex in examples:
        memory.write(ex.id, first_supporting_sentence(ex))
        for rep in range(repeats):
            missing = [c for c in combos if (ex.id, rep, *c) not in done_faulted]
            if not missing and (ex.id, rep) in done_clean:
                continue
            seed = config.SEED + zlib.crc32(ex.id.encode()) + rep

            _reseed(seed)
            try:
                clean_run, clean_trace = run_traced(client, ex, index, memory, None)
            except Exception:
                log.exception("clean run failed: %s repeat %d", ex.id, rep)
                continue  # no clean run to pair against, so skip this question/repeat
            clean_correct = is_correct(clean_run.final_answer, [ex.answer])
            if (ex.id, rep) not in done_clean:
                _append(path, {
                    "kind": "clean", "question_id": ex.id, "repeat": rep,
                    "correct": clean_correct, "final_answer": clean_run.final_answer,
                    **_infra(clean_trace),
                })
                finished += 1

            for fault_type, intensity in missing:
                spec = FaultSpec(fault_type, FAULT_TARGETS[fault_type], intensity)
                _reseed(seed)
                try:
                    run, trace = run_traced(client, ex, index, memory, spec)
                    damages = {
                        n: node_damage(
                            n, clean_trace.nodes[n].output, trace.nodes[n].output,
                            entailment_model,
                        )
                        for n in NODES
                    }
                    scores = score_run(run, entailment_model)
                except Exception:
                    log.exception("faulted run failed: %s %s %s", ex.id, fault_type, intensity)
                    continue
                correct = is_correct(run.final_answer, [ex.answer])
                _append(path, {
                    "kind": "faulted", "question_id": ex.id, "repeat": rep,
                    "fault_type": fault_type, "intensity": intensity,
                    "damages": damages,
                    **{f"{node}_{m}": v for node, s in scores.items() for m, v in s.items()},
                    "correct": correct, "clean_correct": clean_correct,
                    "final_answer": run.final_answer, **_infra(trace),
                })
                finished += 1
                print(f"[{finished}/{total}] {ex.id} rep{rep} {fault_type} {intensity}", flush=True)


def _sbr(record: dict, lam: float) -> float:
    return semantic_blast_radius(record["damages"], _FAULT_NODE[record["fault_type"]], lam)["sbr"]


def fit_lambda(faulted: list[dict]) -> dict:
    """Grid search: the lambda whose sbr best rank-correlates with the correctness drop (clean
    correct minus faulted correct), per issue 28 step 5."""
    drop = [int(r["clean_correct"]) - int(r["correct"]) for r in faulted]
    rhos = {}
    for lam in LAMBDA_GRID:
        rho, _ = spearmanr([_sbr(r, lam) for r in faulted], drop)
        rhos[lam] = float(rho)
    valid = {lam: rho for lam, rho in rhos.items() if rho == rho}  # drop nan (constant input)
    best = max(valid, key=valid.get) if valid else None
    return {"best_lambda": best, "rho_by_lambda": rhos}


def silent_failure(runs: list[dict], faulted: list[dict], sbr_threshold: float, lam: float) -> dict:
    """What a classical monitor (any node error, or any node's latency outside the clean runs'
    band) would miss. Reported next to the clean runs' own rate, because the band is a percentile
    of the clean runs, so some clean runs fall outside it by construction: a degraded run only
    counts as evidence of invisibility if it is silent MORE often than a clean one (or than faulted
    runs in general). `fault_induced` (correct on the clean run, wrong under the fault) is the
    group where the fault itself caused the damage; `degraded` also counts runs the model got
    wrong with or without the fault."""
    clean = [r for r in runs if r["kind"] == "clean"]
    band = {}
    for n in NODES:
        vals = sorted(r["latency_ms"][n] for r in clean if n in r["latency_ms"])
        lo, hi = int(LATENCY_BAND[0] * (len(vals) - 1)), int(LATENCY_BAND[1] * (len(vals) - 1))
        band[n] = (vals[lo], vals[hi])

    def silent(r):
        return not any(r["had_error"].values()) and all(
            band[n][0] <= ms <= band[n][1] for n, ms in r["latency_ms"].items()
        )

    def group(rs):
        quiet = sum(silent(r) for r in rs)
        return {"runs": len(rs), "silent_runs": quiet,
                "silent_fraction": quiet / len(rs) if rs else float("nan")}

    return {
        "degraded": group([r for r in faulted if not r["correct"] or _sbr(r, lam) > sbr_threshold]),
        "fault_induced": group([r for r in faulted if r["clean_correct"] and not r["correct"]]),
        "all_faulted": group(faulted),
        "clean": group(clean),
        "faulted_runs_with_node_error": sum(any(r["had_error"].values()) for r in faulted),
        "latency_band_ms": band,
    }


def analyze(path: str = RUNS_PATH) -> dict:
    runs = _load_runs(path)
    faulted = [r for r in runs if r["kind"] == "faulted"]
    n_clean = sum(r["kind"] == "clean" for r in runs)
    print(f"{n_clean} clean runs, {len(faulted)} faulted runs")

    fit = fit_lambda(faulted)
    lam = fit["best_lambda"]
    print("Spearman(sbr, correctness drop) by lambda: "
          + ", ".join(f"{k}={v:+.3f}" for k, v in fit["rho_by_lambda"].items()))
    if lam is None:
        lam = PROVISIONAL_LAM
        print(f"WARNING: correctness drop is constant, lambda not fit; using {lam}")
    else:
        print(f"best lambda: {lam}")
        valid_rhos = [v for v in fit["rho_by_lambda"].values() if v == v]
        if valid_rhos and max(valid_rhos) - min(valid_rhos) < 0.01:
            print("WARNING: rho is nearly flat across the whole lambda grid, this 'best' "
                  "lambda is likely not a real optimum, just the least-negative of "
                  "near-identical values; correctness drop may be too noisy a target here")
    if n_clean < 20:
        print("WARNING: under 20 clean runs, the latency band (and silent-failure check) is "
              "not meaningful")

    for r in faulted:
        r["sbr"] = _sbr(r, lam)
    threshold = statistics.median(r["sbr"] for r in faulted)
    by_intensity = {
        lvl: statistics.mean(r["sbr"] for r in faulted if r["intensity"] == lvl)
        for lvl in INTENSITIES
    }
    print("mean sbr by intensity: " + ", ".join(f"{k}={v:.3f}" for k, v in by_intensity.items()))

    correlations = spearman_correlations(faulted, SCORE_NAMES)
    print("Spearman(cheap signal, sbr): "
          + ", ".join(f"{k}={rho:+.3f}" for k, (rho, _) in correlations.items()))

    silent = silent_failure(runs, faulted, threshold, lam)
    print(f"faulted runs with a node error: {silent['faulted_runs_with_node_error']}/{len(faulted)}")
    for name in ("degraded", "fault_induced", "all_faulted", "clean"):
        g = silent[name]
        print(f"looks silent to a latency+error monitor, {name:13}: "
              f"{g['silent_runs']}/{g['runs']} ({g['silent_fraction']:.1%})")
    print("read the degraded and fault_induced rows against the clean row, not against 0%: "
          "the clean row is the monitor's own miss rate on healthy runs")

    summary = {
        "clean_runs": n_clean, "faulted_runs": len(faulted), "lambda_fit": fit,
        "mean_sbr_by_intensity": by_intensity, "sbr_threshold": threshold,
        "cheap_signal_correlations": {k: list(v) for k, v in correlations.items()},
        "silent_failure": silent,
    }
    with open(SUMMARY_PATH, "w") as f:
        json.dump(summary, f, indent=2, default=float)
    print(f"wrote {SUMMARY_PATH}")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=int, default=30)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if not args.analyze_only:
        run_campaign(args.questions, args.repeats)
    analyze()


if __name__ == "__main__":
    main()
