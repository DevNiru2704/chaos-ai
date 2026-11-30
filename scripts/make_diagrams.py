"""Generate every diagram in the Project Ananke proposal as a self-contained SVG."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from svgkit import (Svg, INK, MUTED, LINE, ACCENT, ACCENT_BG, FAULT, FAULT_BG,
                    GOOD, GOOD_BG, NEUTRAL_BG, PANEL, MONO)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "diagrams")
os.makedirs(OUT, exist_ok=True)


def p(name):
    return os.path.join(OUT, name)


def mid_h(x1, x2):
    return (x1 + x2) / 2


# ============================================================ Figure 1
def fig1():
    s = Svg(1120, 772)

    # ---------------- system under test ----------------
    s.cluster(48, 78, 612, 330, "SYSTEM UNDER TEST  -  agentic RAG application",
              stroke=LINE)
    s.node(40, 20, 220, 42, "User / Client request", fill=NEUTRAL_BG)
    s.node(234, 96, 240, 42, "Agent Orchestrator", fill=ACCENT_BG, stroke=ACCENT)
    s.line(150, 62, 300, 94, marker=True)

    agents = [("Planner Agent", 78), ("Research Agent", 254), ("Verifier Agent", 430)]
    for label, x in agents:
        s.node(x, 168, 150, 42, label, fill=PANEL)
        s.line(354, 138, x + 75, 166)

    # fault injector band sitting on the wires
    s.rect(70, 224, 566, 30, fill=FAULT_BG, stroke=FAULT, rx=8, sw=1.4, dash="6 3")
    s.text(353, 243, "SEMANTIC FAULT INJECTOR   (transparent proxy / interceptor)",
           size=11, fill=FAULT, weight="700", ls="0.4")
    for _, x in agents:
        s.line(x + 75, 210, x + 75, 222, stroke=FAULT)

    svcs = [("Retriever", 78), ("Tool Server", 254), ("Memory Store", 430)]
    for label, x in svcs:
        s.node(x, 268, 150, 42, label, fill=PANEL)
        s.line(x + 75, 254, x + 75, 266, stroke=FAULT)

    backs = [("Vector DB", 78), ("External APIs", 254), ("State Store", 430)]
    for label, x in backs:
        s.node(x, 344, 150, 40, label, fill=NEUTRAL_BG, size=12)
        s.line(x + 75, 310, x + 75, 342)

    # ---------------- observability + analysis ----------------
    s.node(700, 96, 372, 42, "OpenTelemetry Collector", ["traces, metrics, logs"],
           fill=ACCENT_BG, stroke=ACCENT)
    s.node(700, 162, 178, 38, "Prometheus", fill=PANEL, size=12)
    s.node(894, 162, 178, 38, "Jaeger", fill=PANEL, size=12)
    s.node(700, 220, 372, 40, "Semantic Evaluator", ["ground-truth answer scoring"],
           fill=GOOD_BG, stroke=GOOD, size=12)

    s.cluster(688, 292, 396, 158, "ANALYSIS LAYER (offline)")
    s.node(700, 312, 178, 52, "GNN predictor",
           ["blast-radius +", "critical paths"], fill=PANEL, size=12)
    s.node(894, 312, 178, 52, "Causal discovery",
           ["propagation", "structure"], fill=PANEL, size=12)
    s.node(700, 382, 372, 44, "LLM runtime reasoner  (explanation only, not ground truth)",
           fill=NEUTRAL_BG, size=11.5)

    s.node(700, 486, 372, 42, "Semantic Risk Model", fill=ACCENT_BG, stroke=ACCENT)
    s.node(700, 548, 372, 46, "SEMANTIC CIRCUIT BREAKER",
           ["online: abort / fall back / escalate"], fill=FAULT_BG, stroke=FAULT,
           tcol=FAULT, size=12.5)

    for y0, y1 in ((138, 160), (200, 218), (260, 290), (426, 484), (528, 546)):
        s.line(886, y0, 886, y1)

    # instrumentation arrows from SUT to collector
    s.path("M 660 190 C 682 190, 678 117, 698 117", stroke=ACCENT, mid="arrowA")
    s.path("M 660 289 C 686 289, 676 240, 698 240", stroke=GOOD, mid="arrowG")
    s.edge_label(676, 148, "spans", size=9, fill=ACCENT)

    # ---------------- experiment loop ----------------
    s.node(60, 470, 236, 46, "Fault catalogue + campaign",
           ["taxonomy, targets, intensity"], fill=NEUTRAL_BG, size=12)
    s.node(60, 556, 500, 48, "ADAPTIVE EXPERIMENT SCHEDULER",
           ["chooses the next (target, fault, intensity, load, duration)"],
           fill=ACCENT_BG, stroke=ACCENT, size=12.5)
    s.line(178, 516, 178, 554)

    # circuit breaker + risk model feed the scheduler
    s.path("M 700 571 C 640 571, 620 580, 562 580", stroke=FAULT, mid="arrowF")
    s.edge_label(618, 597, "observed containment", size=9, fill=FAULT)
    # scheduler drives the injector
    s.path("M 130 554 C 130 470, 40 400, 40 239 L 68 239", stroke=FAULT,
           mid="arrowF", dash="6 3")
    s.edge_label(72, 430, "inject", size=9.5, fill=FAULT)

    s.node(60, 646, 500, 44, "Experiment record  ->  research dataset",
           ["fault metadata + traces + metrics + semantic scores + SBR"],
           fill=GOOD_BG, stroke=GOOD, size=12)
    s.line(310, 604, 310, 644)
    s.path("M 560 668 C 640 668, 660 440, 698 424", stroke=GOOD, mid="arrowG")
    s.edge_label(648, 560, "training data", size=9, fill=GOOD)

    s.legend(60, 722, [(ACCENT, "control and analysis plane"),
                       (FAULT, "fault injection and containment"),
                       (GOOD, "measurement and ground truth")])
    s.save(p("fig01_architecture.svg"))


# ============================================================ Figure 2
def fig2():
    s = Svg(940, 640)
    stages = ["System topology", "Risk prediction", "Experiment selection",
              "Fault injection", "Runtime execution", "Telemetry collection",
              "Semantic evaluation", "Causal analysis", "Model update"]
    cx, cy, rx, ry = 470, 318, 330, 232
    n = len(stages)
    pos = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        pos.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))

    for i in range(n):
        x1, y1 = pos[i]
        x2, y2 = pos[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        s.line(x1 + ux * 74, y1 + uy * 30, x2 - ux * 78, y2 - uy * 32,
               stroke=ACCENT, sw=1.6, mid="arrowA")

    for i, (x, y) in enumerate(pos):
        fill = ACCENT_BG if i in (1, 2, 8) else PANEL
        stroke = ACCENT if i in (1, 2, 8) else LINE
        s.node(x - 72, y - 21, 144, 42, "", fill=fill, stroke=stroke)
        s.text(x, y + 4.5, stages[i], size=11.5, fill=INK, weight="600")
        s.circle(x - 72, y - 21, 9, fill=INK)
        s.text(x - 72, y - 17.5, str(i + 1), size=9.5, fill="#ffffff", weight="700")

    s.node(cx - 148, cy - 62, 296, 124, "", fill=NEUTRAL_BG, stroke=LINE, rx=12)
    s.text(cx, cy - 30, "INJECT  ->  OBSERVE  ->  MEASURE", size=13,
           fill=INK, weight="700")
    s.text(cx, cy - 8, "EXPLAIN  ->  PREDICT  ->  CONTAIN", size=13,
           fill=INK, weight="700")
    s.text(cx, cy + 14, "LEARN  ->  INJECT AGAIN", size=13, fill=FAULT,
           weight="700")
    s.text(cx, cy + 40, "each turn of the loop adds one labelled",
           size=10, fill=MUTED)
    s.text(cx, cy + 53, "row to the experiment dataset", size=10, fill=MUTED)
    s.save(p("fig02_closed_loop.svg"))


# ============================================================ Figure 3
def fig3():
    s = Svg(1130, 300)
    steps = [("Original request", NEUTRAL_BG, LINE),
             ("Agent issues call", PANEL, LINE),
             ("Retrieval / tool /\nmemory response", PANEL, LINE),
             ("FAULT INJECTOR\nrewrites payload", FAULT_BG, FAULT),
             ("Corrupted but\nschema-valid signal", FAULT_BG, FAULT),
             ("Downstream agents", PANEL, LINE),
             ("Final answer", PANEL, LINE)]
    x, y, w, h, gap = 24, 96, 138, 62, 16
    for i, (label, fill, stroke) in enumerate(steps):
        xx = x + i * (w + gap)
        lines = label.split("\n")
        s.rect(xx, y, w, h, fill=fill, stroke=stroke, rx=7,
               sw=1.5 if stroke == FAULT else 1.2)
        col = FAULT if stroke == FAULT else INK
        if len(lines) == 1:
            s.text(xx + w / 2, y + h / 2 + 4, lines[0], size=11.5, fill=col, weight="600")
        else:
            s.text(xx + w / 2, y + h / 2 - 4, lines[0], size=11.5, fill=col, weight="600")
            s.text(xx + w / 2, y + h / 2 + 11, lines[1], size=11.5, fill=col, weight="600")
        if i:
            s.line(xx - gap - 2, y + h / 2, xx - 3, y + h / 2,
                   stroke=FAULT if i in (4, 5) else LINE,
                   mid="arrowF" if i in (4, 5) else "arrow")

    xx = x + 6 * (w + gap)
    s.node(xx - 68, 208, 218, 46, "Ground-truth evaluation",
           ["benchmark answer, not an LLM guess"], fill=GOOD_BG, stroke=GOOD, size=11.5)
    s.line(xx + w / 2, y + h + 2, xx + 41, 206, stroke=GOOD, mid="arrowG")

    s.rect(24, 24, 1082, 48, fill=NEUTRAL_BG, stroke=LINE, rx=8, dash="5 4")
    s.text(565, 44, "Every hop still returns HTTP 200, normal latency, valid JSON, "
                    "no exception, no restart.", size=12, fill=INK, weight="600")
    s.text(565, 61, "Only the MEANING of the payload has changed. This is the regime "
                    "classical chaos engineering cannot see.", size=11, fill=MUTED)

    s.node(24, 208, 300, 46, "Injection point is a proxy, not a code change",
           ["so the framework stays framework-agnostic"], fill=PANEL, size=11)
    s.line(174, 206, 224, 162, stroke=FAULT, mid="arrowF", dash="4 3")
    s.save(p("fig03_injection_pipeline.svg"))


# ============================================================ Figure 4
def fig4():
    s = Svg(1000, 540)
    nodes = {
        "vector_db": (70, 250, "Vector DB", 40),
        "reranker": (240, 250, "Reranker", 40),
        "researcher": (410, 250, "Research Agent", 40),
        "tool": (322, 112, "Tool Agent", 36),
        "memory": (500, 112, "Memory Agent", 36),
        "verifier": (590, 250, "Verifier Agent", 40),
        "synth": (760, 250, "Synthesizer", 40),
        "answer": (910, 250, "Answer", 40),
    }
    corrupted = {"vector_db", "reranker", "researcher", "verifier", "synth", "answer"}
    edges = [("vector_db", "reranker"), ("reranker", "researcher"),
             ("tool", "researcher"), ("memory", "researcher"),
             ("researcher", "verifier"), ("verifier", "synth"), ("synth", "answer")]

    for a, b in edges:
        x1, y1, _, r1 = nodes[a]
        x2, y2, _, r2 = nodes[b]
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        hot = a in corrupted and b in corrupted
        s.line(x1 + ux * (r1 + 3), y1 + uy * (r1 + 3), x2 - ux * (r2 + 9),
               y2 - uy * (r2 + 9), stroke=FAULT if hot else LINE,
               sw=2.4 if hot else 1.3, mid="arrowF" if hot else "arrow")

    hops = {"vector_db": 0, "reranker": 1, "researcher": 2, "verifier": 3,
            "synth": 4, "answer": 5}
    dmg = {"vector_db": 0.60, "reranker": 0.54, "researcher": 0.47,
           "verifier": 0.21, "synth": 0.19, "answer": 0.18}
    for k, (x, y, label, r) in nodes.items():
        hot = k in corrupted
        s.circle(x, y, r, fill=FAULT_BG if hot else PANEL,
                 stroke=FAULT if hot else LINE, sw=2.0 if hot else 1.2)
        parts = label.split(" ")
        if len(parts) > 1:
            s.text(x, y - 2, parts[0], size=10.5, fill=INK, weight="600")
            s.text(x, y + 11, " ".join(parts[1:]), size=10.5, fill=INK, weight="600")
        else:
            s.text(x, y + 4, label, size=11, fill=INK, weight="600")
        if hot:
            s.text(x, y - r - 14, f"D = {dmg[k]:.2f}", size=10.5, fill=FAULT,
                   weight="700")
            s.text(x, y + r + 22, f"d = {hops[k]}", size=10, fill=MUTED)
    s.text(70, 250 - 40 - 30, "INJECTED HERE", size=9.5, fill=FAULT, weight="700")

    s.rect(620, 402, 356, 74, fill=GOOD_BG, stroke=GOOD, rx=8)
    s.text(798, 424, "Verifier rejects part of the claim", size=11, fill=GOOD,
           weight="700")
    s.text(798, 441, "damage drops sharply at d = 3 but never reaches zero:", size=10,
           fill=MUTED)
    s.text(798, 456, "the residue still shapes the final answer (containment,", size=10,
           fill=MUTED)
    s.text(798, 470, "not correction)", size=10, fill=MUTED)
    s.path("M 700 402 C 680 360, 660 306, 626 280", stroke=GOOD, marker=False,
           dash="4 3")

    s.rect(24, 402, 560, 96, fill=NEUTRAL_BG, stroke=LINE, rx=8)
    s.text(44, 424, "PROPOSED METRIC  (to be refined experimentally)", size=9.5,
           fill=MUTED, anchor="start", weight="700", ls="0.8")
    s.text(44, 452, "SBR(F) = sum over v of  w(v) . D(v) . exp(-lambda . d(F,v))",
           size=13, fill=INK, anchor="start", weight="600", family=MONO)
    s.text(44, 472, "w(v) = importance of component v      D(v) = semantic damage "
                    "observed at v", size=10, fill=MUTED, anchor="start")
    s.text(44, 487, "d(F,v) = hops from the injection point      lambda = decay rate, "
                    "fitted from data", size=10, fill=MUTED, anchor="start")

    s.legend(760, 40, [(FAULT, "on the corrupted path"),
                       (LINE, "not measurably affected")])
    s.text(24, 44, "One request, one injected fault, traced through the agent graph",
           size=12.5, fill=INK, anchor="start", weight="700")
    s.save(p("fig04_blast_radius.svg"))


# ============================================================ Figure 5
def fig5():
    s = Svg(1020, 560)
    sigs = ["Output embedding drift", "Self-consistency variance",
            "Retrieval score distribution shift", "Tool-call graph anomaly",
            "Output uncertainty", "Context similarity vs known-good"]
    for i, sg in enumerate(sigs):
        col, row = i % 2, i // 2
        x = 40 + col * 250
        y = 68 + row * 52
        s.node(x, y, 232, 40, sg, fill=PANEL, size=10.5)
        s.line(x + 232, y + 20, 548, 190 + (i - 2.5) * 6, sw=1.1)
    s.text(40, 46, "CHEAP RUNTIME SIGNALS  (no extra LLM call)", size=10.5,
           fill=MUTED, weight="700", ls="0.4", anchor="start")

    s.node(548, 160, 220, 62, "Semantic risk score",
           ["calibrated, 0 to 1"], fill=ACCENT_BG, stroke=ACCENT)
    s.line(658, 222, 658, 254)

    # decision diamond
    s.path("M 658 258 L 748 316 L 658 374 L 568 316 Z", fill=NEUTRAL_BG,
           stroke=INK, sw=1.3, marker=False)
    s.text(658, 312, "risk > tau ?", size=12, fill=INK, weight="700")
    s.text(658, 330, "(calibrated threshold)", size=9, fill=MUTED)

    s.line(568, 316, 452, 316, stroke=GOOD, mid="arrowG")
    s.edge_label(510, 306, "NO", size=10, fill=GOOD)
    s.node(230, 294, 216, 44, "Continue normally", fill=GOOD_BG, stroke=GOOD, size=12)

    s.line(748, 316, 838, 316, stroke=FAULT, mid="arrowF")
    s.edge_label(793, 306, "YES", size=10, fill=FAULT)
    s.node(838, 294, 158, 44, "Abort / degrade", fill=FAULT_BG, stroke=FAULT,
           tcol=FAULT, size=12)
    s.line(917, 338, 917, 372, stroke=FAULT, mid="arrowF")
    s.node(838, 372, 158, 44, "Fallback answer", fill=PANEL, size=12)
    s.line(917, 416, 917, 450, stroke=FAULT, mid="arrowF")
    s.node(838, 450, 158, 44, "Human review", fill=PANEL, size=12)

    s.rect(40, 396, 480, 104, fill=NEUTRAL_BG, stroke=LINE, rx=8, dash="5 4")
    s.text(60, 418, "WHAT MAKES THIS A RESEARCH QUESTION", size=9.5, fill=MUTED,
           anchor="start", weight="700", ls="0.6")
    s.text(60, 440, "An LLM judge on every request is too slow and too expensive.",
           size=11, fill=INK, anchor="start")
    s.text(60, 458, "So: can these cheap signals approximate an expensive",
           size=11, fill=INK, anchor="start")
    s.text(60, 476, "faithfulness score well enough to act as an automatic abort?",
           size=11, fill=INK, anchor="start")
    s.text(60, 493, "To be evaluated: ROC-AUC, false-positive rate, added latency, "
                    "cost per detected failure.", size=9.5, fill=FAULT, anchor="start",
           style="italic")
    s.save(p("fig05_circuit_breaker.svg"))


# ============================================================ Figure 6
def fig6():
    s = Svg(1060, 340)
    top = [("Baseline runs", "no fault injected", GOOD_BG, GOOD),
           ("Faulted runs", "one controlled fault", FAULT_BG, FAULT)]
    for i, (t, sub, fill, stroke) in enumerate(top):
        s.node(60 + i * 250, 40, 210, 52, t, [sub], fill=fill, stroke=stroke, size=12)
        s.line(165 + i * 250, 92, 165 + i * 250, 126)

    chain = [("Collect traces", 60), ("Compute metrics", 290), ("Paired comparison", 520),
             ("Statistical analysis", 750)]
    for t, x in chain[:2]:
        s.node(x, 128, 210, 46, t, fill=PANEL, size=12)
    s.line(270, 151, 288, 151)
    s.line(500, 151, 518, 151)
    s.node(520, 128, 210, 46, "Paired comparison", fill=PANEL, size=12)
    s.line(730, 151, 748, 151)
    s.node(750, 122, 250, 58, "Statistical analysis",
           ["effect size + CI + repeated trials"], fill=ACCENT_BG, stroke=ACCENT, size=12)

    s.node(750, 216, 250, 50, "Reported result",
           ["with uncertainty, never a bare mean"], fill=NEUTRAL_BG, size=12)
    s.line(875, 180, 875, 214)

    s.rect(60, 216, 640, 88, fill=NEUTRAL_BG, stroke=LINE, rx=8, dash="5 4")
    s.text(80, 238, "MEASURED PER EXPERIMENT", size=9.5, fill=MUTED, anchor="start",
           weight="700", ls="0.6")
    cols = [["answer correctness", "faithfulness", "retrieval relevance"],
            ["affected-node count", "propagation depth", "propagation breadth"],
            ["time to detection", "time to containment", "token and rupee cost"]]
    for ci, col in enumerate(cols):
        for ri, item in enumerate(col):
            s.text(90 + ci * 208, 260 + ri * 15, "- " + item, size=10, fill=INK,
                   anchor="start")
    s.save(p("fig06_evaluation_pipeline.svg"))


# ============================================================ Figure 7
def fig7():
    s = Svg(1000, 720)
    def blk(x, y, w, h, t, sub=None, fill=PANEL, stroke=LINE, size=12):
        s.node(x, y, w, h, t, sub, fill=fill, stroke=stroke, size=size)

    blk(370, 20, 260, 44, "Fault catalogue", fill=NEUTRAL_BG)
    s.line(500, 64, 500, 92)
    blk(370, 94, 260, 44, "Experiment scheduler", fill=ACCENT_BG, stroke=ACCENT)
    s.line(500, 138, 500, 166)
    blk(370, 168, 260, 44, "Fault injector", fill=FAULT_BG, stroke=FAULT)
    s.line(500, 212, 500, 240)
    blk(340, 242, 320, 48, "Running agentic system", ["under controlled load"],
        fill=PANEL)

    s.path("M 440 290 C 440 316, 300 312, 300 340", mid="arrow")
    s.path("M 560 290 C 560 316, 700 312, 700 340", stroke=GOOD, mid="arrowG")
    blk(180, 342, 240, 46, "OpenTelemetry", ["spans, metrics"], fill=ACCENT_BG,
        stroke=ACCENT, size=11.5)
    blk(580, 342, 240, 46, "Semantic evaluator", ["ground-truth scoring"],
        fill=GOOD_BG, stroke=GOOD, size=11.5)

    s.path("M 300 388 C 300 412, 440 408, 440 434", mid="arrow")
    s.path("M 700 388 C 700 412, 560 408, 560 434", stroke=GOOD, mid="arrowG")
    blk(340, 436, 320, 44, "Feature extraction", fill=NEUTRAL_BG)

    for i, (t, x) in enumerate([("GNN prediction", 100), ("Causal analysis", 380),
                                ("LLM reasoning", 660)]):
        s.path(f"M 500 480 C 500 504, {x+120} 500, {x+120} 524", mid="arrow")
        blk(x, 526, 240, 44, t, fill=PANEL, size=11.5)
        s.path(f"M {x+120} 570 C {x+120} 592, 500 590, 500 612", mid="arrow")

    blk(340, 614, 320, 44, "Semantic risk model", fill=ACCENT_BG, stroke=ACCENT)
    s.path("M 660 636 C 760 636, 900 500, 900 118 L 634 118", stroke=FAULT,
           mid="arrowF", dash="6 4")
    s.edge_label(900, 380, "policy update", size=9.5, fill=FAULT)
    s.path("M 340 636 C 240 636, 60 500, 60 190 L 368 190", stroke=FAULT,
           mid="arrowF", dash="6 4")
    s.edge_label(60, 380, "next experiment", size=9.5, fill=FAULT)
    s.node(340, 672, 320, 40, "Circuit breaker (deployed online)",
           fill=FAULT_BG, stroke=FAULT, tcol=FAULT, size=11.5)
    s.line(500, 658, 500, 670, stroke=FAULT, mid="arrowF")
    s.save(p("fig07_dataflow.svg"))


# ============================================================ Figure 8
def fig8():
    s = Svg(1020, 300)
    chain = ["User Agent", "Planner Agent", "Research Agent", "Tool Agent",
             "Verifier Agent", "Synthesizer"]
    x, y, w, h, gap = 24, 60, 152, 52, 16
    for i, t in enumerate(chain):
        xx = x + i * (w + gap)
        s.node(xx, y, w, h, t, fill=ACCENT_BG if i in (1, 4) else PANEL,
               stroke=ACCENT if i in (1, 4) else LINE, size=11.5)
        if i:
            s.line(xx - gap - 2, y + h / 2, xx - 3, y + h / 2)
    s.node(24, 200, 152, 44, "Vector database", fill=NEUTRAL_BG, size=11)
    s.node(360, 200, 152, 44, "Retriever + reranker", fill=NEUTRAL_BG, size=11)
    s.node(528, 200, 152, 44, "Tool server / MCP", fill=NEUTRAL_BG, size=11)
    s.node(696, 200, 152, 44, "Memory store", fill=NEUTRAL_BG, size=11)
    s.line(436, 200, 436, 116)
    s.line(604, 200, 604, 116)
    s.line(772, 200, 772, 116)
    s.line(100, 200, 100, 116)
    s.path("M 100 222 L 358 222", marker=True)
    s.node(864, 60, 132, 52, "Final answer", fill=GOOD_BG, stroke=GOOD, size=11.5)
    s.line(848, 86, 862, 86, stroke=GOOD, mid="arrowG")
    s.text(510, 32, "Small enough to run on a laptop cluster, deep enough that a "
                    "fault has somewhere to travel", size=11, fill=MUTED)
    s.text(510, 276, "6 agents, 4 dependencies, longest semantic path = 7 hops",
           size=10.5, fill=MUTED, weight="600")
    s.save(p("fig08_testbed.svg"))


# ============================================================ Figure 9
def fig9():
    s = Svg(1170, 700)
    phases = [
        ("P0", "Literature review and prior-art scan", 0, 2, ACCENT),
        ("P1", "Build the agentic testbed", 2, 5, ACCENT),
        ("P2", "Baseline measurement", 5, 6, ACCENT),
        ("P3", "Semantic fault injector", 6, 9, FAULT),
        ("P4", "Dataset generation campaign", 9, 13, FAULT),
        ("P5", "Semantic blast radius metric", 12, 14, FAULT),
        ("P6", "GNN blast-radius prediction", 14, 18, GOOD),
        ("P7", "Causal propagation analysis", 17, 20, GOOD),
        ("P8", "Semantic circuit breaker", 19, 22, GOOD),
        ("P9", "Adaptive chaos scheduler", 21, 25, GOOD),
        ("P10", "Full closed loop", 25, 27, INK),
        ("P11", "Ablation studies", 26, 28, INK),
        ("P12", "Statistical evaluation", 28, 29, INK),
        ("P13", "Manuscript", 29, 32, INK),
    ]
    x0, w_week, y0, rowh = 300, 23.5, 88, 36
    for wk in range(0, 33, 4):
        gx = x0 + wk * w_week
        s.line(gx, 66, gx, y0 + len(phases) * rowh + 6, stroke="#e6ebf1", sw=1,
               marker=False)
        s.text(gx, 58, f"wk {wk}", size=9.5, fill=MUTED)

    for i, (code, name, a, b, col) in enumerate(phases):
        y = y0 + i * rowh
        s.text(24, y + 22, code, size=10.5, fill=MUTED, anchor="start", weight="700")
        s.text(60, y + 22, name, size=11.5, fill=INK, anchor="start")
        bx = x0 + a * w_week
        bw = (b - a) * w_week
        s.rect(bx, y + 8, bw, 19, fill=col, stroke="none", rx=5)
        s.text(bx + bw + 8, y + 22, f"{b-a} wk", size=9.5, fill=MUTED, anchor="start")

    ms = [("minor project deliverable", 14), ("major project deliverable", 25),
          ("submission-ready draft", 32)]
    for mi, (label, wk) in enumerate(ms):
        gx = x0 + wk * w_week
        s.line(gx, 70, gx, y0 + len(phases) * rowh + 2, stroke=FAULT, sw=1.4,
               dash="4 4", marker=False)
        s.text(min(gx, 1112), y0 + len(phases) * rowh + 22 + (mi % 2) * 16, label,
               size=9.5, fill=FAULT, weight="600",
               anchor="end" if gx > 1000 else "middle")
    s.text(24, 34, "Elapsed weeks are effort estimates for one student working "
                   "part-time; phases overlap where a dependency allows it.",
           size=10.5, fill=MUTED, anchor="start")
    for i, (col, lab) in enumerate([(ACCENT, "foundation"), (FAULT, "measurement"),
                                    (GOOD, "modelling"), (INK, "integration and writing")]):
        lx = 24 + i * 220
        s.rect(lx, 641, 11, 11, fill=col, stroke="none", rx=2.5)
        s.text(lx + 17, 650, lab, size=10, fill=MUTED, anchor="start")
    s.save(p("fig09_roadmap.svg"))


# ============================================================ Figure 10
def fig10():
    s = Svg(960, 586)
    ox, oy, w, h = 130, 70, 760, 400
    s.rect(ox, oy, w, h, fill="#fbfcfd", stroke=LINE, rx=8)
    for i in range(1, 3):
        s.line(ox + w * i / 3, oy, ox + w * i / 3, oy + h, stroke="#e6ebf1", sw=1,
               marker=False)
    s.line(ox, oy + h / 2, ox + w, oy + h / 2, stroke="#e6ebf1", sw=1, marker=False)

    s.text(ox + w / 2, oy + h + 62, "WHERE THE FAULT IS INJECTED", size=10.5,
           fill=MUTED, weight="700", ls="0.6")
    for lab, i in [("infrastructure\n(pods, network, CPU)", 0),
                   ("LLM API boundary\n(HTTP response fields)", 1),
                   ("semantic substrate\n(index, embeddings, memory, tools)", 2)]:
        cx = ox + w * (i + .5) / 3
        for j, ln in enumerate(lab.split("\n")):
            s.text(cx, oy + h + 12 + j * 13, ln, size=9.5, fill=MUTED)
    s.raw(f'<text x="42" y="{oy + h/2}" font-family="DejaVu Sans" font-size="10.5" '
          f'fill="{MUTED}" font-weight="700" text-anchor="middle" '
          f'transform="rotate(-90 42 {oy + h/2})" letter-spacing="0.6">'
          f'WHAT IS MEASURED</text>')
    s.text(96, oy + h - 40, "task", size=9.5, fill=MUTED, anchor="end")
    s.text(96, oy + h - 28, "success", size=9.5, fill=MUTED, anchor="end")
    s.text(96, oy + 34, "propagation", size=9.5, fill=MUTED, anchor="end")
    s.text(96, oy + 46, "structure", size=9.5, fill=MUTED, anchor="end")

    works = [
        ("Chaos Mesh,\nLitmusChaos, ChAP", 0.16, 0.80, PANEL, LINE),
        ("ChaosEater\n(LLM plans the experiment)", 0.17, 0.55, PANEL, LINE),
        ("AgentChaos\n(crash / omission / value)", 0.52, 0.78, PANEL, LINE),
        ("MAS-FIRE\n(15 MAS fault types)", 0.55, 0.62, PANEL, LINE),
        ("AgentChaosBench\n(fault localisation)", 0.60, 0.36, PANEL, LINE),
        ("MAST\n(observational taxonomy,\nno injection)", 0.30, 0.22, PANEL, LINE),
        ("Project Ananke\n(this proposal)", 0.86, 0.17, FAULT_BG, FAULT),
    ]
    for label, fx, fy, fill, stroke in works:
        cx = ox + w * fx
        cy = oy + h * fy
        lines = label.split("\n")
        bw = max(len(l) for l in lines) * 5.6 + 22
        bh = 20 + len(lines) * 13
        s.rect(cx - bw / 2, cy - bh / 2, bw, bh, fill=fill, stroke=stroke, rx=6,
               sw=1.8 if stroke == FAULT else 1.1)
        col = FAULT if stroke == FAULT else INK
        for j, ln in enumerate(lines):
            s.text(cx, cy - bh / 2 + 16 + j * 13, ln, size=9.8, fill=col,
                   weight="700" if j == 0 else "normal")

    s.text(480, 32, "Positioning: the proposal targets the upper-right quadrant",
           size=12.5, fill=INK, weight="700")
    s.text(480, 50, "faults below the LLM API, scored by how far the corruption "
                    "travels rather than by pass or fail", size=10.5, fill=MUTED)
    s.text(ox + w - 12, oy + h - 12, "sparsely occupied", size=9.5, fill=FAULT,
           anchor="end", style="italic")
    s.save(p("fig10_positioning.svg"))


for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7, fig8, fig9, fig10):
    f()
print("wrote", len(os.listdir(OUT)), "diagrams to", OUT)
