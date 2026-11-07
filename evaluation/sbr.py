"""The Semantic Blast Radius metric (issue 28): SBR(F) = sum_v w(v) * D(v) * exp(-lambda * d(F, v)),
built on issue 27's real per-node damage instead of feasibility/sbr_feasibility.py's simulated
fidelity.

Fixes a bug in the proposal's own formula (docs/chaosai_proposal.md Section 9.2), caught by the
novelty review (docs/Novelty report ChaosAI.pdf Section 6): the proposal claims SBR in [0, 1]
without normalizing w(v) to sum to 1 over the affected node set. w(v) itself is unbounded above
(the simulator's own proxy is bounded, but the proposal does not require that in general), so an
unnormalized sum is not guaranteed to stay in [0, 1]. Normalizing here, before summing, is what
actually guarantees it, since D(v) is already in [0, 1] and exp(-lambda * hops) is always in
(0, 1].

Lambda fitting against a real experiment campaign (issue 10, which does not exist yet) is out of
scope here, per the issue's own instruction to note the dependency rather than block on it. Only
a provisional lambda is used by check_sbr.py's acceptance check.
"""

import math

import networkx as nx

# Pipeline topology, matching issue 28's own spec and telemetry/trace.py's NODES.
EDGES = [
    ("user", "planner"),
    ("planner", "retriever"),
    ("retriever", "researcher"),
    ("memory", "researcher"),
    ("researcher", "verifier"),
    ("verifier", "answer"),
]
GRAPH = nx.DiGraph(EDGES)
UNDIRECTED = GRAPH.to_undirected()

# Raw importance weight w(v): normalized closeness to the answer node, copied directly from
# feasibility/sbr_feasibility.py's WEIGHT computation, the proposal's own proxy.
_dist_to_answer = {}
for _n in GRAPH.nodes:
    try:
        _dist_to_answer[_n] = nx.shortest_path_length(GRAPH, _n, "answer")
    except nx.NetworkXNoPath:
        _dist_to_answer[_n] = None
_MAX_DIST = max(d for d in _dist_to_answer.values() if d is not None)
RAW_WEIGHT = {
    n: (1.0 - 0.6 * (d / _MAX_DIST)) if d is not None else 0.0
    for n, d in _dist_to_answer.items()
}


def semantic_blast_radius(
    damages: dict[str, float], source: str, lam: float, eps: float = 0.03
) -> dict:
    """damages: issue 27's node_damage(v) for every node reachable from `source`. Only nodes with
    damage above the noise floor `eps` and a path from `source` count as affected; w(v) is
    normalized to sum to 1 over exactly that affected set before the weighted sum."""
    contributions = {}
    for v, d_v in damages.items():
        if d_v <= eps:
            continue
        try:
            hops = nx.shortest_path_length(UNDIRECTED, source, v)
        except nx.NetworkXNoPath:
            continue
        contributions[v] = (RAW_WEIGHT.get(v, 0.0), d_v, hops)

    weight_sum = sum(w for w, _, _ in contributions.values())
    sbr, depths = 0.0, []
    for w, d_v, hops in contributions.values():
        w_norm = w / weight_sum if weight_sum > 0 else 0.0
        sbr += w_norm * d_v * math.exp(-lam * hops)
        depths.append(hops)

    downstream = set(nx.descendants(GRAPH, source)) | {source}
    affected = set(contributions)
    return {
        "sbr": sbr,
        "affected_nodes": len(affected),
        "propagation_depth": max(depths) if depths else 0,
        "propagation_breadth": len(affected & downstream),
        "reached_answer": "answer" in affected,
    }
