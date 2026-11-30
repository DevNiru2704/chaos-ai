"""
Project Ananke feasibility study (pre-implementation sanity check).

PURPOSE
-------
This script does NOT evaluate a real agentic system. It runs a deliberately
simple stochastic *simulator* of a multi-agent RAG pipeline in order to check
five engineering questions BEFORE any of the real system is built:

  Q1  Can a semantic fault be made to leave infrastructure signals (latency,
      HTTP status) essentially unchanged while the final answer degrades?
      i.e. is the "silent failure" regime we want to study actually
      constructible, or does it collapse into ordinary observability?
  Q2  Is the proposed Semantic Blast Radius (SBR) metric computable from a
      per-request execution graph, and does it behave monotonically with
      final-answer degradation?
  Q3  Is "predict final-answer degradation from cheap runtime signals" a
      well-posed supervised learning problem with the feature set we plan
      to collect (i.e. do the features carry signal at all)?
  Q4  Does adding graph/topology-derived features help over flat features?
  Q5  Does adaptive (bandit) experiment selection plausibly find distinct
      failure modes with fewer experiments than random selection?

WHAT THIS PROVES AND DOES NOT PROVE
-----------------------------------
Proves: the measurement pipeline, the metric definition, the feature schema
and the evaluation protocol are implementable and internally consistent.
Does NOT prove: any empirical claim about real LLM systems. Every number
produced here is a property of the simulator, not of the world.

Deterministic under SEED.
"""

import json
import math
import random
from collections import defaultdict

import numpy as np
import networkx as nx
from scipy import stats
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 20260824
rng = np.random.default_rng(SEED)
random.seed(SEED)

# ----------------------------------------------------------------------------
# 1. Testbed topology
# ----------------------------------------------------------------------------
# A deliberately small multi-agent RAG pipeline. Nodes are components; edges
# are "semantic dependency" (the head consumes content produced by the tail).

EDGES = [
    ("user", "planner"),
    ("planner", "retriever"),
    ("planner", "tool_agent"),
    ("retriever", "vector_db"),
    ("vector_db", "reranker"),
    ("reranker", "researcher"),
    ("memory", "researcher"),
    ("tool_agent", "tool_server"),
    ("tool_server", "researcher"),
    ("researcher", "verifier"),
    ("verifier", "synthesizer"),
    ("synthesizer", "answer"),
]
G = nx.DiGraph()
G.add_edges_from(EDGES)

# Importance weight w(v): how much a corruption at v matters for the user.
# Proxy: normalised closeness to the sink, so late nodes weigh more.
_dist_to_answer = {}
for n in G.nodes:
    try:
        _dist_to_answer[n] = nx.shortest_path_length(G, n, "answer")
    except nx.NetworkXNoPath:
        _dist_to_answer[n] = 99
_maxd = max(d for d in _dist_to_answer.values() if d < 99)
WEIGHT = {n: 1.0 - 0.6 * (min(d, _maxd) / _maxd) for n, d in _dist_to_answer.items()}

# Baseline per-node fidelity retention when healthy (no fault anywhere).
RETENTION = {
    "user": 1.0, "planner": 0.995, "retriever": 0.99, "vector_db": 0.99,
    "reranker": 0.99, "memory": 0.995, "tool_agent": 0.995,
    "tool_server": 0.99, "researcher": 0.98, "verifier": 1.0,
    "synthesizer": 0.99, "answer": 1.0,
}

FAULT_TYPES = [
    "stale_retrieval", "incorrect_retrieval", "embedding_drift",
    "context_truncation", "reranker_degradation", "tool_output_corruption",
    "memory_staleness", "agent_message_corruption",
]
# Which component each fault type can be injected into.
FAULT_TARGETS = {
    "stale_retrieval": ["vector_db"],
    "incorrect_retrieval": ["vector_db", "retriever"],
    "embedding_drift": ["retriever", "vector_db"],
    "context_truncation": ["researcher", "synthesizer"],
    "reranker_degradation": ["reranker"],
    "tool_output_corruption": ["tool_server"],
    "memory_staleness": ["memory"],
    "agent_message_corruption": ["planner", "researcher"],
}
INTENSITIES = {"low": 0.15, "medium": 0.35, "high": 0.60}
LOADS = {"low": 1.0, "medium": 1.35, "high": 1.9}
TOPO_ORDER = list(nx.topological_sort(G))


def run_request(fault=None, load="low", noise=0.02):
    """Execute one simulated request. Returns per-node fidelity + telemetry.

    fault: None or dict(type=..., target=..., intensity=...)
    Semantic fidelity in [0,1]; 1.0 = faithful to ground truth.
    """
    load_mult = LOADS[load]
    fidelity, latency = {}, {}
    detected_at = None

    for node in TOPO_ORDER:
        preds = list(G.predecessors(node))
        upstream = min([fidelity[p] for p in preds], default=1.0)
        f = upstream * RETENTION[node]
        f *= 1.0 + rng.normal(0, noise)

        if fault and fault["target"] == node:
            drop = INTENSITIES[fault["intensity"]]
            # embedding_drift and memory_staleness are quieter than corruption
            damp = {"embedding_drift": 0.8, "memory_staleness": 0.75,
                    "stale_retrieval": 0.85}.get(fault["type"], 1.0)
            f *= (1.0 - drop * damp)

        # Verifier can reject a corrupted claim; probability rises with damage.
        if node == "verifier":
            damage = max(0.0, 1.0 - f)
            p_catch = 1.0 / (1.0 + math.exp(-(10.0 * damage - 4.2)))
            if rng.random() < p_catch:
                detected_at = "verifier"
                f = min(1.0, f + 0.55 * (1.0 - f))  # partial containment

        fidelity[node] = float(np.clip(f, 0.0, 1.0))
        # Latency is driven by load, not by semantic corruption. A semantic
        # fault adds only a tiny amount of retry/re-read time.
        base = {"vector_db": 40, "tool_server": 120, "researcher": 300,
                "synthesizer": 250}.get(node, 60)
        extra = 12.0 if (fault and fault["target"] == node) else 0.0
        latency[node] = float(base * load_mult * (1 + rng.normal(0, 0.10)) + extra)

    total_latency = sum(latency.values())
    # Infra error rate: semantic faults are schema-valid, so ~no HTTP errors.
    http_errors = int(rng.random() < 0.002 * load_mult)

    fq = fidelity["answer"]
    # -------- cheap runtime signals (the circuit-breaker feature set) --------
    sig = {
        # semantic proxies (noisy views of fidelity, never fidelity itself)
        "embedding_drift": float(np.clip((1 - fq) * 1.1 + rng.normal(0, 0.09), 0, 2)),
        "selfconsistency_var": float(np.clip((1 - fq) * 0.85 + rng.normal(0, 0.10), 0, 2)),
        "retrieval_score_mean": float(np.clip(0.78 * fidelity["vector_db"] + rng.normal(0, 0.05), 0, 1)),
        "retrieval_score_std": float(np.clip(0.06 + (1 - fidelity["vector_db"]) * 0.25 + rng.normal(0, 0.03), 0, 1)),
        "toolcall_graph_entropy": float(np.clip(0.9 + (1 - fidelity["tool_server"]) * 0.7 + rng.normal(0, 0.12), 0, 3)),
        "context_similarity": float(np.clip(fidelity["researcher"] * 0.95 + rng.normal(0, 0.07), 0, 1)),
        "output_uncertainty": float(np.clip((1 - fq) * 0.9 + rng.normal(0, 0.12), 0, 2)),
        # infrastructure signals
        "total_latency_ms": total_latency,
        "p_max_node_latency_ms": max(latency.values()),
        "http_error_count": http_errors,
        "token_count": float(1800 * load_mult * (1 + rng.normal(0, 0.08))),
    }
    return {"fidelity": fidelity, "signals": sig, "answer_quality": fq,
            "detected_at": detected_at, "total_latency_ms": total_latency,
            "http_error_count": http_errors}


# ----------------------------------------------------------------------------
# 2. Semantic Blast Radius (proposed metric)
# ----------------------------------------------------------------------------
UNDIRECTED = G.to_undirected()


def semantic_blast_radius(baseline_fidelity, run_fidelity, source, lam=0.35,
                          eps=0.03):
    """SBR = sum_v w(v) * D(v) * exp(-lam * d(F, v)) over degraded nodes.

    D(v) = max(0, baseline_f(v) - observed_f(v)); eps is the degradation
    threshold below which a node counts as unaffected (noise floor).
    Also returns the structural descriptors: affected set, depth, breadth.
    """
    sbr, affected, depths = 0.0, [], []
    for v in G.nodes:
        d_v = max(0.0, baseline_fidelity[v] - run_fidelity[v])
        if d_v <= eps:
            continue
        try:
            hops = nx.shortest_path_length(UNDIRECTED, source, v)
        except nx.NetworkXNoPath:
            continue
        sbr += WEIGHT[v] * d_v * math.exp(-lam * hops)
        affected.append(v)
        depths.append(hops)
    downstream = set(nx.descendants(G, source)) | {source}
    return {
        "sbr": sbr,
        "affected_nodes": len(affected),
        "propagation_depth": max(depths) if depths else 0,
        "propagation_breadth": len(set(affected) & downstream),
        "reached_answer": "answer" in affected,
    }


# ----------------------------------------------------------------------------
# 3. Experiment campaign
# ----------------------------------------------------------------------------
print("=" * 78)
print("Project Ananke feasibility study - SIMULATED pipeline, not a real agent system")
print("=" * 78)

N_BASELINE = 400
baseline_runs = [run_request(None, load=random.choice(list(LOADS))) for _ in range(N_BASELINE)]
baseline_fidelity = {n: float(np.mean([r["fidelity"][n] for r in baseline_runs]))
                     for n in G.nodes}
bq = np.array([r["answer_quality"] for r in baseline_runs])
bl = np.array([r["total_latency_ms"] for r in baseline_runs])
Q_THRESHOLD = bq.mean() - 2 * bq.std()
LAT_THRESHOLD = bl.mean() + 3 * bl.std()

print(f"\n[Baseline] n={N_BASELINE}  answer quality {bq.mean():.4f} +/- {bq.std():.4f}")
print(f"           degradation threshold (mean - 2sd) = {Q_THRESHOLD:.4f}")
print(f"           latency {bl.mean():.0f} +/- {bl.std():.0f} ms; "
      f"infra alarm threshold (mean + 3sd) = {LAT_THRESHOLD:.0f} ms")

records = []
for ftype in FAULT_TYPES:
    for target in FAULT_TARGETS[ftype]:
        for intensity in INTENSITIES:
            for load in LOADS:
                for _ in range(12):  # repeats
                    fault = {"type": ftype, "target": target, "intensity": intensity}
                    r = run_request(fault, load=load)
                    m = semantic_blast_radius(baseline_fidelity, r["fidelity"], target)
                    rec = {"fault_type": ftype, "target": target,
                           "intensity": intensity, "load": load,
                           "answer_quality": r["answer_quality"],
                           "degraded": int(r["answer_quality"] < Q_THRESHOLD),
                           "contained": int(r["detected_at"] is not None),
                           **m, **r["signals"]}
                    records.append(rec)

# add unfaulted controls so the detector sees both classes realistically
for _ in range(600):
    load = random.choice(list(LOADS))
    r = run_request(None, load=load)
    m = semantic_blast_radius(baseline_fidelity, r["fidelity"], "planner")
    records.append({"fault_type": "none", "target": "none", "intensity": "none",
                    "load": load, "answer_quality": r["answer_quality"],
                    "degraded": int(r["answer_quality"] < Q_THRESHOLD),
                    "contained": int(r["detected_at"] is not None),
                    **m, **r["signals"]})

n_total = len(records)
faulted = [r for r in records if r["fault_type"] != "none"]
degraded = [r for r in records if r["degraded"]]
print(f"\n[Campaign] {n_total} runs ({len(faulted)} faulted, {n_total - len(faulted)} control)")
print(f"           {len(degraded)} runs ({100*len(degraded)/n_total:.1f}%) "
      f"below the answer-quality threshold")

# --- Q1: are the degraded runs silent to infrastructure monitoring? ----------
silent = [r for r in degraded
          if r["http_error_count"] == 0 and r["total_latency_ms"] < LAT_THRESHOLD]
print(f"\n[Q1 silent-failure regime]")
print(f"  degraded runs invisible to infra monitoring (no 5xx, latency in band): "
      f"{len(silent)}/{len(degraded)} = {100*len(silent)/max(1,len(degraded)):.1f}%")
lat_d = np.array([r["total_latency_ms"] for r in degraded])
lat_ok = np.array([r["total_latency_ms"] for r in records if not r["degraded"]])
t, p = stats.ttest_ind(lat_d, lat_ok, equal_var=False)
cohend = (lat_d.mean() - lat_ok.mean()) / np.sqrt((lat_d.var() + lat_ok.var()) / 2)
print(f"  latency degraded vs healthy: {lat_d.mean():.0f} vs {lat_ok.mean():.0f} ms, "
      f"Cohen's d = {cohend:.3f} (p = {p:.3g})")

# --- Q2: does SBR track answer degradation? ---------------------------------
sbr_v = np.array([r["sbr"] for r in faulted])
q_drop = np.array([baseline_fidelity["answer"] - r["answer_quality"] for r in faulted])
rho, prho = stats.spearmanr(sbr_v, q_drop)
depth_rho, _ = stats.spearmanr([r["propagation_depth"] for r in faulted], q_drop)
print(f"\n[Q2 SBR metric]")
print(f"  Spearman(SBR, final-answer degradation)              rho = {rho:.3f} (p = {prho:.3g})")
print(f"  Spearman(propagation depth, final-answer degradation) rho = {depth_rho:.3f}")
print(f"  mean SBR by intensity: " + ", ".join(
    f"{k}={np.mean([r['sbr'] for r in faulted if r['intensity']==k]):.3f}"
    for k in INTENSITIES))
print(f"  containment (verifier rejected the claim) fired on "
      f"{100*np.mean([r['contained'] for r in faulted]):.1f}% of faulted runs")

# --- Q3/Q4: is degradation predictable from cheap signals? -------------------
INFRA = ["total_latency_ms", "p_max_node_latency_ms", "http_error_count", "token_count"]
SEMANTIC = ["embedding_drift", "selfconsistency_var", "retrieval_score_mean",
            "retrieval_score_std", "toolcall_graph_entropy",
            "context_similarity", "output_uncertainty"]
GRAPHF = ["affected_nodes", "propagation_depth", "propagation_breadth"]

y = np.array([r["degraded"] for r in records])


def feature_matrix(cols):
    return np.array([[r[c] for c in cols] for r in records], dtype=float)


cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
models = {
    "LogisticRegression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
    "RandomForest": RandomForestClassifier(n_estimators=300, random_state=SEED),
    "GradientBoosting": GradientBoostingClassifier(random_state=SEED),
}
featuresets = {
    "infra only": INFRA,
    "semantic proxies only": SEMANTIC,
    "infra + semantic": INFRA + SEMANTIC,
    "infra + semantic + graph": INFRA + SEMANTIC + GRAPHF,
}
print(f"\n[Q3/Q4 online detectability]  5-fold CV ROC-AUC, n = {len(y)}, "
      f"positive rate {y.mean():.3f}")
print(f"  {'feature set':<28}" + "".join(f"{m:>21}" for m in models))
auc_table = {}
for fname, cols in featuresets.items():
    X = feature_matrix(cols)
    row = []
    for mname, model in models.items():
        s = cross_val_score(model, X, y, cv=cv, scoring="roc_auc")
        row.append(f"{s.mean():.3f} +/- {s.std():.3f}")
        auc_table[(fname, mname)] = (float(s.mean()), float(s.std()))
    print(f"  {fname:<28}" + "".join(f"{v:>21}" for v in row))

# --- Q5: adaptive vs random experiment selection -----------------------------
ARMS = [(ft, tg, it) for ft in FAULT_TYPES for tg in FAULT_TARGETS[ft]
        for it in INTENSITIES]


def failure_mode_signature(rec):
    """A 'distinct failure mode' = a qualitatively different bad outcome."""
    if not rec["degraded"]:
        return None
    depth_band = "shallow" if rec["propagation_depth"] <= 2 else "deep"
    reach = "reached_output" if rec["reached_answer"] else "contained_upstream"
    return (rec["target"], depth_band, reach)


def campaign(policy, budget=120, seed=0):
    r_local = random.Random(seed)
    counts = defaultdict(int)
    rewards = defaultdict(float)
    found, curve = set(), []
    for t in range(1, budget + 1):
        if policy == "random":
            arm = r_local.choice(ARMS)
        elif policy == "ucb1":
            untried = [a for a in ARMS if counts[a] == 0]
            if untried:
                arm = r_local.choice(untried)
            else:
                arm = max(ARMS, key=lambda a: rewards[a] / counts[a]
                          + math.sqrt(2 * math.log(t) / counts[a]))
        ft, tg, it = arm
        rec_run = run_request({"type": ft, "target": tg, "intensity": it},
                              load=r_local.choice(list(LOADS)))
        m = semantic_blast_radius(baseline_fidelity, rec_run["fidelity"], tg)
        rec = {"target": tg, "degraded": int(rec_run["answer_quality"] < Q_THRESHOLD), **m}
        sig = failure_mode_signature(rec)
        novel = sig is not None and sig not in found
        if sig:
            found.add(sig)
        counts[arm] += 1
        rewards[arm] += 1.0 if novel else 0.0   # novelty-only reward
        curve.append(len(found))
    return curve


BUDGET, N_SEEDS = 120, 30
curves = {p: np.array([campaign(p, BUDGET, s) for s in range(N_SEEDS)])
          for p in ("random", "ucb1")}
print(f"\n[Q5 adaptive experiment selection]  budget = {BUDGET} experiments, "
      f"{N_SEEDS} seeds")
for cp in (30, 60, 120):
    r_m, u_m = curves["random"][:, cp-1], curves["ucb1"][:, cp-1]
    print(f"  after {cp:>3} experiments: random {r_m.mean():5.2f} +/- {r_m.std():.2f} | "
          f"UCB1 {u_m.mean():5.2f} +/- {u_m.std():.2f} modes")
u, pu = stats.mannwhitneyu(curves["ucb1"][:, BUDGET-1], curves["random"][:, BUDGET-1],
                          alternative="greater")
print(f"  Mann-Whitney U (UCB1 > random at budget {BUDGET}): p = {pu:.4f}")


def budget_to_reach(curve_set, k):
    out = []
    for c in curve_set:
        idx = np.argmax(c >= k) if (c >= k).any() else BUDGET
        out.append(idx + 1 if (c >= k).any() else BUDGET)
    return float(np.mean(out))


target_k = int(np.percentile(curves["random"][:, BUDGET-1], 50))
print(f"  experiments needed to reach {target_k} distinct modes: "
      f"random {budget_to_reach(curves['random'], target_k):.1f} | "
      f"UCB1 {budget_to_reach(curves['ucb1'], target_k):.1f}")

# ----------------------------------------------------------------------------
# 4. Persist results
# ----------------------------------------------------------------------------
summary = {
    "note": "All numbers are properties of a stochastic simulator, not of any "
            "real LLM system. They test implementability of the measurement "
            "pipeline only.",
    "seed": SEED,
    "n_runs": n_total,
    "n_faulted": len(faulted),
    "baseline_quality_mean": float(bq.mean()),
    "baseline_quality_sd": float(bq.std()),
    "degradation_threshold": float(Q_THRESHOLD),
    "degraded_fraction": float(len(degraded) / n_total),
    "silent_failure_fraction": float(len(silent) / max(1, len(degraded))),
    "latency_cohens_d": float(cohend),
    "spearman_sbr_vs_quality_drop": float(rho),
    "spearman_depth_vs_quality_drop": float(depth_rho),
    "containment_rate": float(np.mean([r["contained"] for r in faulted])),
    "auc": {f"{k[0]} | {k[1]}": v for k, v in auc_table.items()},
    "scheduler": {
        "budget": BUDGET, "seeds": N_SEEDS,
        "random_modes_at_budget": float(curves["random"][:, BUDGET-1].mean()),
        "ucb1_modes_at_budget": float(curves["ucb1"][:, BUDGET-1].mean()),
        "mannwhitney_p": float(pu),
        "curve_random": curves["random"].mean(axis=0).round(3).tolist(),
        "curve_ucb1": curves["ucb1"].mean(axis=0).round(3).tolist(),
    },
}
with open("feasibility_results.json", "w") as fh:
    json.dump(summary, fh, indent=2)

import csv
with open("feasibility_runs.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
    w.writeheader()
    w.writerows(records)

print("\nWrote feasibility_results.json and feasibility_runs.csv")
print("=" * 78)
