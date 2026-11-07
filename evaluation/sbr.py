"""The Semantic Blast Radius metric (issue 28): SBR(F) = sum_v w(v) * D(v) * exp(-lambda * d(F, v)),
built on issue 27's real per-node damage instead of feasibility/sbr_feasibility.py's simulated
fidelity.

Fixes a bug in the proposal's own formula (docs/chaosai_proposal.md Section 9.2), caught by the
novelty review (docs/Novelty report ChaosAI.pdf Section 6): the proposal claims SBR in [0, 1]
without normalizing w(v). D(v) is already in [0, 1] and exp(-lambda * hops) is always in (0, 1],
so normalizing w(v) to sum to 1 over some fixed set guarantees the sum of weighted terms over any
subset of that set stays in [0, 1] too.

Lambda fitting against a real experiment campaign (issue 31, which does not exist yet) is out of
scope here, per the issue's own instruction to note the dependency rather than block on it. Only
a provisional lambda is used by check_sbr.py's acceptance check.

Revised per Ariyan's PR #42 review, which found two problems with the first version:
- w(v) was normalized over the *affected* node set, recomputed per run. That makes SBR a
  damage-weighted average rather than a blast radius: damage confined to one node then scores
  higher than the same damage spread across several downstream nodes, since spreading it adds
  more terms to average over. Fixed by normalizing w(v) over *all* graph nodes once, a fixed
  constant independent of which nodes happen to be affected on a given run, so adding an affected
  downstream node adds to the sum instead of diluting it, while the [0, 1] guarantee still holds
  (see the module docstring above).
- Distance was measured on the undirected graph (copied from the simulator), so nodes upstream of
  `source` could count as affected and contribute to the sum, which issue 28's own wording ("d(F,
  v)" from the fault's source) does not intend. Harmless in this PR's own checks only because the
  common-random-numbers reseeding keeps upstream damage at 0, but a real noisy run would leak
  sampling noise into the metric through exactly this path. Fixed by restricting to directed
  descendants of `source` and measuring hops on the directed graph.

Two non-blocking notes from Ariyan's re-review: `user` has no incoming edge, so it can never be an
affected node (only ever a possible fault source), which means it still counts in `_TOTAL_WEIGHT`
but can never contribute to the sum. SBR's [0, 1] bound above is therefore true but not tight for
any source other than `user` itself; the actual reachable maximum is lower. Also,
`propagation_breadth` is currently always equal to `affected_nodes` on this linear-ish topology
(both just count affected nodes); kept as two fields since issue 28 names both, in case a future
topology with branching paths gives them different values.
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
# Fixed once over every node in the graph, not recomputed per run over whichever nodes happen to
# be affected; see the module docstring for why that distinction is what keeps SBR a blast radius
# instead of a damage-weighted average.
_TOTAL_WEIGHT = sum(RAW_WEIGHT.values())


def semantic_blast_radius(
    damages: dict[str, float], source: str, lam: float, eps: float = 0.03
) -> dict:
    """damages: issue 27's node_damage(v) for every node in the graph. Only nodes with damage
    above the noise floor `eps` that are directed descendants of `source` (or `source` itself)
    count as affected; w(v) is normalized to sum to 1 over the whole graph, fixed regardless of
    which nodes turn out to be affected on this particular run."""
    reachable = set(nx.descendants(GRAPH, source)) | {source}
    contributions = {}
    for v, d_v in damages.items():
        if d_v <= eps or v not in reachable:
            continue
        hops = nx.shortest_path_length(GRAPH, source, v)
        contributions[v] = (RAW_WEIGHT.get(v, 0.0), d_v, hops)

    sbr, depths = 0.0, []
    for w, d_v, hops in contributions.values():
        w_norm = w / _TOTAL_WEIGHT
        sbr += w_norm * d_v * math.exp(-lam * hops)
        depths.append(hops)

    affected = set(contributions)
    return {
        "sbr": sbr,
        "affected_nodes": len(affected),
        "propagation_depth": max(depths) if depths else 0,
        "propagation_breadth": len(affected),
        "reached_answer": "answer" in affected,
    }
