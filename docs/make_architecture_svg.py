"""Writes docs/architecture.svg: the system drawn the way neural networks usually are.
Run: python3 docs/make_architecture_svg.py"""
import os

GRAY = dict(fill="#F1EFE8", stroke="#5F5E5A", text="#444441")
PURPLE = dict(fill="#EEEDFE", stroke="#534AB7", text="#3C3489")
CORAL = dict(fill="#FAECE7", stroke="#993C1D", text="#712B13")
INK, MUTED, LINE, KEPT = "#2C2C2A", "#5F5E5A", "#888780", "#D85A30"
FONT = "font-family=\"Helvetica, Arial, sans-serif\""
out = []
add = out.append


def text(x, y, s, size=12, color=MUTED, weight=400, anchor="middle"):
    add(f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}" '
        f'dy="0.35em">{s}</text>')


def circle(x, y, label, c, r=17, sw=0.8, opacity=1.0):
    add(f'<g opacity="{opacity}"><circle cx="{x}" cy="{y}" r="{r}" fill="{c["fill"]}" stroke="{c["stroke"]}" stroke-width="{sw}"/>')
    text(x, y, label, 12, c["text"])
    add("</g>")


def box(x, y, w, h, title, sub=None, c=None):
    fill, stroke, ink, sink = (c["fill"], c["stroke"], c["text"], c["stroke"]) if c else ("#FFFFFF", "#B4B2A9", INK, MUTED)
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="0.8"/>')
    if sub:
        text(x + w / 2, y + 19, title, 14, ink, 600)
        text(x + w / 2, y + 37, sub, 12, sink)
    else:
        text(x + w / 2, y + h / 2, title, 14, ink, 600)


def lines(segs, color, width, opacity=1.0):
    d = "".join(f"M{a} {b}L{c} {e}" for a, b, c, e in segs)
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" opacity="{opacity}"/>')


def arrow(d):
    add(f'<path d="{d}" fill="none" stroke="{MUTED}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" marker-end="url(#arrow)"/>')


add('<svg xmlns="http://www.w3.org/2000/svg" width="680" height="630" viewBox="0 0 680 630" role="img">')
add("<title>The system drawn as a layered network</title>")
add("<desc>Five layers from left to right: the state and target lists, the language's own operations plus mined library "
    "operations, read-outs that measure and compare, an ensemble of decision trees, and the next step chosen from 24 moves. "
    "Thin grey lines are candidate wiring, coral lines are the wiring kept. An interpreter runs the chosen step and returns "
    "a new state. Below, a three-stage loop: search, keep solutions, relearn the coral parts.</desc>")
add(f'<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
    f'<path d="M2 1L8 5L2 9" fill="none" stroke="{MUTED}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
add('<rect x="0" y="0" width="680" height="630" rx="12" fill="#FFFFFF"/>')

for x, title, sub in ((92, "What it sees", "state and target"), (220, "Own operations", "24 + mined library"), (346, "Read-outs", "measure, compare"),
                      (472, "Tree ensemble", "votes, not weights"), (596, "Next step", "one of 24")):
    text(x, 34, title, 14, INK, 600)
    text(x, 52, sub)

YB = [100, 148, 196, 244, 292, 340]
YD = [110, 165, 220, 275, 330]
YE = [100, 160, 220, 280, 340]
lines([(130, ya, 203, y) for ya in (130, 310) for y in YB], LINE, 0.5, 0.5)
lines([(237, a, 329, b) for a in YB for b in YB], LINE, 0.5, 0.45)
KEEP = [(0, 0), (0, 5), (1, 4), (2, 4), (2, 3), (3, 1), (4, 2), (5, 0), (5, 5)]
lines([(237, YB[i], 329, YB[j]) for i, j in KEEP], KEPT, 1.4)
FEED = {0: (0, 4), 1: (1, 3, 5), 2: (0, 2, 4), 3: (3, 5), 4: (1, 4, 5)}
lines([(363, YB[j], 453, YD[k]) for k, js in FEED.items() for j in js], KEPT, 0.7, 0.8)
lines([(491, a, 579, b) for a in YD for b in YE], LINE, 0.5, 0.45)
lines([(491, a, 579, 160) for a in YD], KEPT, 1.4)

for y, label in ((112, "Target"), (292, "State")):
    add(f'<rect x="54" y="{y}" width="76" height="36" rx="6" fill="{GRAY["fill"]}" stroke="{GRAY["stroke"]}" stroke-width="0.8"/>')
    text(92, y + 18, label, 14, GRAY["text"], 600)
for y, label, c in zip(YB, ("id", "rev", "sort", "…", "lib", "lib"), (PURPLE,) * 4 + (CORAL,) * 2):
    circle(220, y, label, c)
for y, label in zip(YB, ("len", "sum", "min", "max", "=", "⊆")):
    circle(346, y, label, GRAY)
for y in YD:
    lines([(469.7, y - 7.1, 462.3, y + 5.1), (474.3, y - 7.1, 481.7, y + 5.1)], KEPT, 0.8)
    for cx, cy in ((472, y - 11), (460, y + 9), (484, y + 9)):
        add(f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="{CORAL["fill"]}" stroke="{CORAL["stroke"]}" stroke-width="0.8"/>')
for y, label in zip(YE, ("rev", "sort", "+1", "neg", "…")):
    win = label == "sort"
    circle(596, y, label, PURPLE, sw=2 if win else 0.8, opacity=1.0 if win else 0.5)

arrow("M596 366L596 412L445 412")
arrow("M245 412L92 412L92 338")
box(245, 384, 190, 56, "Interpreter", "runs the step, new state")

for x, c, label in ((80, GRAY, "Given"), (155, PURPLE, "The language's own operations"), (386, CORAL, "Learned from its own solutions")):
    add(f'<rect x="{x}" y="466" width="12" height="12" rx="2" fill="{c["fill"]}" stroke="{c["stroke"]}" stroke-width="0.8"/>')
    text(x + 18, 472, label, anchor="start")

box(40, 520, 160, 56, "Search", "300 tries per task")
box(260, 520, 160, 56, "Keep solutions", "no answers shown")
box(480, 520, 160, 56, "Relearn", "the coral parts", CORAL)
arrow("M204 548L250 548")
arrow("M424 548L470 548")
arrow("M560 576L560 606L120 606L120 586")
add("</svg>")

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "architecture.svg")
open(path, "w").write("\n".join(out) + "\n")
print("wrote", path)
