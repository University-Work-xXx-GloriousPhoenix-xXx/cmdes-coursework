"""Render a PNML Petri net in minimalist (textbook) notation.

Places: empty circles, tokens as black dots. Transitions: thin filled bars
(turned horizontal when a place is linked to them by a vertical two-way arc).
Delays use the course notation: d, exp(d), unif(d, s), norm(d, s), ...
Priority p is shown when non-default or when transitions linked through one
place (taking from it or reading it by an information arc) have different
priorities. Probability r is shown when non-default or in a real conflict.

Usage: python utils/pnml_render.py schema/src/cw-petri.pnml schema/out/cw-petri-min [params.json]
(writes <output_basename>.svg and <output_basename>.png; symbolic delays such as
"unif(200 + k, 35)" are read from params.json next to the PNML, see load_params)

LABEL_OFF / INFO_OFF hold hand-tuned label positions for cw-petri.pnml;
elements not listed there get default positions.
"""
import math
import sys
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, Polygon

NS = {"p": "http://www.pnml.org/version-2009/grammar/pnml"}
R = 17            # place radius
BAR_T, BAR_L = 8, 42   # transition bar thickness / length
DOT = 3.6         # token radius
HEAD_L, HEAD_W = 10, 4.2
HOLD_GAP = 6      # distance between the two chevrons of a hold arc
PAIR_OFF = 7      # half distance between the two arcs of a two-way link
SNAP = 10         # align a place with its transition if closer than this
FONT = "DejaVu Sans"

# Label placement: name -> (dx, dy, ha, va), screen coords (y down).
LABEL_OFF = {
    "Process main": (-15, -8, "right", "bottom"),
    "Process extra": (8, -8, "left", "bottom"),
    "Extra free": (0, 22, "center", "top"),
    "To storage": (0, 26, "center", "top"),
    "Transfer active": (0, 22, "center", "top"),
    "Broken": (-21, 0, "right", "center"),
    "Repaired": (21, 0, "left", "center"),
    "Break timeout": (0, 26, "center", "top"),
    "To activate": (0, 22, "center", "top"),
    "To deactivate": (0, 22, "center", "top"),
    "Reactivate main": (-8, -27, "right", "bottom"),
    "Interrupted": (0, 22, "center", "top"),
    "Extra active": (0, 22, "center", "top"),
}
# Parameter block (delay / p, r) placement.
INFO_OFF = {
    "Process main": (27, 7, "left", "top"),
    "Process extra": (27, 7, "left", "top"),
    "Repair timeout": (10, 0, "left", "center"),
    "Break timeout": (0, 41, "center", "top"),
    "To storage": (0, 41, "center", "top"),
    "Deactivate main": (10, 0, "left", "center"),
}


def txt(el, path):
    n = el.find(path, NS)
    return n.text.strip() if n is not None and n.text else None


def num(ts, tag, default):
    if ts is None:
        return default
    v = ts.findtext("p:" + tag, namespaces=NS)
    return float(v) if v else default


def arc_dict(a):
    """An arc of PNML. A hold arc (toolspecific <hold>true</hold>) is an informational
    arc whose condition must hold during the whole delay of the transition: losing the
    marker interrupts the firing. It is drawn dashed with a double open arrowhead."""
    info = a.findtext("p:toolspecific/p:informational", namespaces=NS) == "true"
    hold = a.findtext("p:toolspecific/p:hold", namespaces=NS) == "true"
    w = txt(a, "p:inscription/p:text")
    return dict(s=a.get("source"), t=a.get("target"), info=info or hold, hold=hold,
                w=int(w) if w else 1)


def parse(fn):
    root = ET.parse(fn).getroot()
    places, trans, arcs = {}, {}, []
    for pl in root.iter("{%s}place" % NS["p"]):
        pos = pl.find("p:graphics/p:position", NS)
        places[pl.get("id")] = dict(
            kind="p", name=txt(pl, "p:name/p:text"),
            x=float(pos.get("x")), y=float(pos.get("y")),
            m=int(txt(pl, "p:initialMarking/p:text") or 0))
    for tr in root.iter("{%s}transition" % NS["p"]):
        pos = tr.find("p:graphics/p:position", NS)
        ts = tr.find("p:toolspecific", NS)
        trans[tr.get("id")] = dict(
            kind="t", name=txt(tr, "p:name/p:text"),
            x=float(pos.get("x")), y=float(pos.get("y")),
            mean=num(ts, "delayMeanValue", num(ts, "timeDelay", 0.0)),
            dev=num(ts, "standardDeviation", 0.0),
            dist=ts.findtext("p:distribution", namespaces=NS) if ts is not None else None,
            prio=int(num(ts, "priority", 0)),
            prob=num(ts, "probability", 1.0),
            horiz=False)
    for a in root.iter("{%s}arc" % NS["p"]):
        arcs.append(arc_dict(a))
    return places, trans, arcs


def prepare(places, trans, arcs):
    nodes = {**places, **trans}
    pairs = {(a["s"], a["t"]) for a in arcs}
    for a in arcs:
        a["pair"] = (a["t"], a["s"]) in pairs
    # linked nodes that are nearly aligned share one coordinate (straight arcs)
    for axis in ("x", "y"):
        parent = {k: k for k in nodes}

        def find(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k
        for a in arcs:
            if abs(nodes[a["s"]][axis] - nodes[a["t"]][axis]) < SNAP:
                parent[find(a["s"])] = find(a["t"])
        groups = {}
        for k in nodes:
            groups.setdefault(find(k), []).append(k)
        for members in groups.values():
            vals = sorted(nodes[k][axis] for k in members)
            med = vals[len(vals) // 2]
            for k in members:
                nodes[k][axis] = med
    # a vertical two-way link needs a horizontal bar so both arcs hit its face
    for a in arcs:
        if a["pair"]:
            t = trans.get(a["t"]) or trans.get(a["s"])
            other = nodes[a["s"]] if a["t"] in trans else nodes[a["t"]]
            if abs(other["y"] - t["y"]) > abs(other["x"] - t["x"]):
                t["horiz"] = True
    for t in trans.values():
        t["w"], t["h"] = (BAR_L, BAR_T) if t["horiz"] else (BAR_T, BAR_L)
    # which priorities / probabilities are worth printing
    for t in trans.values():
        t["show_p"] = t["prio"] != 0 or t.get("force_p", False)
        t["show_r"] = t["prob"] != 1.0
    for users in place_users(places, arcs).values():
        group = [trans[k] for k in users]
        if len(group) > 1 and len({t["prio"] for t in group}) > 1:
            for t in group:
                t["show_p"] = True
        takers = [trans[k] for k, takes in users.items() if takes]
        if len(takers) > 1 and any(t["prob"] != 1.0 for t in takers):
            for t in takers:
                t["show_r"] = True


def place_users(places, arcs):
    """Place id -> {transition id: takes tokens (False: reads by an information arc)}.

    Readers matter for priorities: firing order still counts when one transition
    reads a place another one empties."""
    users = {}
    for a in arcs:
        if a["s"] in places:
            u = users.setdefault(a["s"], {})
            u[a["t"]] = u.get(a["t"], False) or not a["info"]
    return users


def rect_exit(t, cx, cy, ux, uy):
    """Where a ray from (cx, cy) inside bar t along u leaves the bar."""
    hw, hh = t["w"] / 2, t["h"] / 2
    ks = []
    for lo, hi, c, u in ((t["x"] - hw, t["x"] + hw, cx, ux), (t["y"] - hh, t["y"] + hh, cy, uy)):
        if u > 0:
            ks.append((hi - c) / u)
        elif u < 0:
            ks.append((lo - c) / u)
    k = min(ks)
    return cx + ux * k, cy + uy * k


def circle_exit(p, cx, cy, ux, uy):
    ox, oy = cx - p["x"], cy - p["y"]
    b = ox * ux + oy * uy
    c = ox * ox + oy * oy - R * R
    k = -b + math.sqrt(max(b * b - c, 0))
    return cx + ux * k, cy + uy * k


def exit_point(n, cx, cy, ux, uy):
    return circle_exit(n, cx, cy, ux, uy) if n["kind"] == "p" else rect_exit(n, cx, cy, ux, uy)


def fmt(v):
    return "%g" % v


def load_params(pnml_path, explicit=None):
    """Symbolic parameters the PNML cannot hold, e.g. a delay that depends on k.

    JSON file: {"transitions": {"Break timeout": {"d": "unif(200 + k, 35)"}}}.
    Default location: params.json next to the PNML file (used if it exists)."""
    import json
    import os
    path = explicit or os.path.join(os.path.dirname(os.path.abspath(pnml_path)), "params.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("transitions", {})


def apply_params(trans, params):
    for t in trans.values():
        over = params.get(t["name"], {})
        if "d" in over:
            t["d_label"] = over["d"]


def info_text(t):
    lines = []
    d = t["mean"]
    if t.get("d_label"):
        lines.append("d = " + t["d_label"])
    elif d:
        dist, s = t["dist"], t["dev"]
        if dist == "exp":
            lines.append("d = exp(%s)" % fmt(d))
        elif dist in ("unif", "norm", "lnorm", "erl") and s:
            lines.append("d = %s(%s, %s)" % (dist, fmt(d), fmt(s)))
        else:
            lines.append("d = " + fmt(d))
    pr = []
    if t["show_p"]:
        pr.append("p=%d" % t["prio"])
    if t["show_r"]:
        pr.append("r=%s" % ("%.2f" % t["prob"]).rstrip("0").rstrip(".") if t["prob"] % 1 else "r=%.1f" % t["prob"])
    if pr:
        lines.append(", ".join(pr))
    return "\n".join(lines) or None


SCALE = 1 / 90    # inches per model unit
PORT_FILL = "#c8c8c8"


def new_canvas(x0, y0, x1, y1):
    """Figure whose data coordinates are model units, y pointing down."""
    fig = plt.figure(figsize=((x1 - x0) * SCALE, (y1 - y0) * SCALE))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save(fig, out):
    plt.rcParams["svg.hashsalt"] = "pnml-render"   # stable ids -> clean git diffs
    fig.savefig(out + ".svg", metadata={"Date": None})
    fig.savefig(out + ".png", dpi=200, facecolor="white")
    plt.close(fig)


def draw(places, trans, arcs, out):
    nodes = {**places, **trans}
    xs = [n["x"] for n in nodes.values()]
    ys = [n["y"] for n in nodes.values()]
    pad = 70
    fig, ax = new_canvas(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
    draw_net(ax, places, trans, arcs)
    save(fig, out)


def draw_net(ax, places, trans, arcs, label_off=None, info_off=None, ports=()):
    """Draw a prepared net. label_off / info_off: name -> (dx, dy, ha, va).
    ports: ids of places drawn shaded (shared with other Petri objects)."""
    label_off = LABEL_OFF if label_off is None else label_off
    info_off = INFO_OFF if info_off is None else info_off
    nodes = {**places, **trans}
    for a in arcs:
        src, dst = nodes[a["s"]], nodes[a["t"]]
        dx, dy = dst["x"] - src["x"], dst["y"] - src["y"]
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        off = PAIR_OFF if a["pair"] else 0.0
        nx, ny = -uy * off, ux * off
        ax_, ay_ = exit_point(src, src["x"] + nx, src["y"] + ny, ux, uy)
        bx, by = exit_point(dst, dst["x"] + nx, dst["y"] + ny, -ux, -uy)
        hx, hy = bx - ux * HEAD_L, by - uy * HEAD_L
        px, py = -uy * HEAD_W, ux * HEAD_W
        if a.get("hold"):
            # dashed line up to the tip and two open chevrons
            ax.plot([ax_, bx], [ay_, by], color="black", lw=1.1, linestyle=(0, (4, 3)),
                    solid_capstyle="butt", zorder=1)
            for back in (0, HOLD_GAP):
                tx, ty = bx - ux * back, by - uy * back
                cx, cy = tx - ux * HEAD_L, ty - uy * HEAD_L
                ax.plot([cx + px * 1.2, tx, cx - px * 1.2], [cy + py * 1.2, ty, cy - py * 1.2],
                        color="black", lw=1.2, solid_joinstyle="miter", zorder=2)
        else:
            ax.plot([ax_, hx], [ay_, hy], color="black", lw=1.1,
                    linestyle=(0, (4, 3)) if a["info"] else "-",
                    solid_capstyle="butt", zorder=1)
            ax.add_patch(Polygon([(bx, by), (hx + px, hy + py), (hx - px, hy - py)],
                                 closed=True, color="black", lw=0, zorder=2))
        if a["w"] != 1:
            ax.text((ax_ + bx) / 2 + px * 2.5, (ay_ + by) / 2 + py * 2.5, str(a["w"]),
                    fontsize=8, ha="center", va="center", family=FONT)

    for pid, p in places.items():
        ax.add_patch(Circle((p["x"], p["y"]), R,
                            facecolor=PORT_FILL if pid in ports else "white",
                            edgecolor="black", lw=1.3, zorder=3))
        draw_tokens(ax, p["x"], p["y"], p["m"])
        dx, dy, ha, va = label_off.get(p["name"], (0, -R - 7, "center", "bottom"))
        ax.text(p["x"] + dx, p["y"] + dy, p["name"], fontsize=8.5, family=FONT,
                ha=ha, va=va, zorder=5)

    for t in trans.values():
        ax.add_patch(Rectangle((t["x"] - t["w"] / 2, t["y"] - t["h"] / 2), t["w"], t["h"],
                               facecolor="black", lw=0, zorder=3))
        dx, dy, ha, va = label_off.get(t["name"], (0, -t["h"] / 2 - 6, "center", "bottom"))
        ax.text(t["x"] + dx, t["y"] + dy, t["name"], fontsize=8.5, family=FONT,
                ha=ha, va=va, zorder=5)
        lab = info_text(t)
        if lab:
            dx, dy, ha, va = info_off.get(t["name"], (0, t["h"] / 2 + 5, "center", "top"))
            ax.text(t["x"] + dx, t["y"] + dy, lab, fontsize=8, family=FONT,
                    ha=ha, va=va, multialignment=ha if ha != "right" else "right",
                    linespacing=1.25, color="#333333", style="italic", zorder=5)


def draw_tokens(ax, x, y, m):
    if m <= 0:
        return
    layouts = {
        1: [(0, 0)],
        2: [(-5, 0), (5, 0)],
        3: [(-5, 4), (5, 4), (0, -4.5)],
        4: [(-5, -5), (5, -5), (-5, 5), (5, 5)],
        5: [(-6, -6), (6, -6), (0, 0), (-6, 6), (6, 6)],
    }
    if m in layouts:
        for dx, dy in layouts[m]:
            ax.add_patch(Circle((x + dx, y + dy), DOT, color="black", zorder=4))
    else:
        ax.text(x, y, str(m), fontsize=10, ha="center", va="center", family=FONT, zorder=4)


if __name__ == "__main__":
    pl, tr, ar = parse(sys.argv[1])
    apply_params(tr, load_params(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else None))
    prepare(pl, tr, ar)
    draw(pl, tr, ar, sys.argv[2])
