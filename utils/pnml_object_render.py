"""Render a Petri-object PNML model (PetriObjModel) in the course-manual style.

Output, for a model file NAME.pnml written into OUT_DIR:
  type-<Type>.svg/.png   the Petri net of every object type; places shared with
                         other objects (ports) are shaded
  links.svg/.png         objects as cards (name, ports) with the place fusions
                         between them:  pName ◗——◖ pName
  chain.svg/.png         the compact chain of objects, e.g.
                         Generator — Main channel / Extra channel — Breaks&Repair

Objects whose nets are identical (same element names, parameters and arcs) are
treated as instances of one type: the net is drawn once and the type is named
by the words the instance names share ("Main channel", "Extra channel" ->
"Channel").

Symbolic delays (e.g. depending on k) come from params.json next to the PNML.

Usage: python utils/pnml_object_render.py schema/src/cw-petri-object.pnml schema/out/cw-petri-object [params.json]
"""
import math
import os
import sys
import xml.etree.ElementTree as ET

from matplotlib.patches import Circle, FancyBboxPatch, Wedge

import pnml_render as pr

NS = pr.NS
P = "{%s}" % NS["p"]
FONT = pr.FONT
NAME_PT, INFO_PT = 8.5, 8
CHAR_W, LINE_H = 0.58, 1.3   # glyph width / line height in font sizes
PT = 1 / (72 * pr.SCALE)      # model units per typographic point


# ---------------------------------------------------------------- parsing
def parse(fn):
    root = ET.parse(fn).getroot()
    objects = []
    for page in root.iter(P + "page"):
        po = page.find("p:toolspecific/p:petriObject", NS)
        if po is None:
            continue
        places, trans, arcs, refs = {}, {}, [], {}
        for el in page:
            if el.tag in (P + "place", P + "referencePlace"):
                pos = el.find("p:graphics/p:position", NS)
                places[el.get("id")] = dict(
                    kind="p", name=pr.txt(el, "p:name/p:text"),
                    x=float(pos.get("x")), y=float(pos.get("y")),
                    m=int(pr.txt(el, "p:initialMarking/p:text") or 0))
                if el.tag == P + "referencePlace":
                    refs[el.get("id")] = el.get("ref")
                    fused = el.findtext("p:toolspecific/p:fusedInitialMarking", namespaces=NS)
                    places[el.get("id")]["m"] = int(fused or 0)
            elif el.tag == P + "transition":
                pos = el.find("p:graphics/p:position", NS)
                ts = el.find("p:toolspecific", NS)
                trans[el.get("id")] = dict(
                    kind="t", name=pr.txt(el, "p:name/p:text"),
                    x=float(pos.get("x")), y=float(pos.get("y")),
                    mean=pr.num(ts, "delayMeanValue", pr.num(ts, "timeDelay", 0.0)),
                    dev=pr.num(ts, "standardDeviation", 0.0),
                    dist=ts.findtext("p:distribution", namespaces=NS) if ts is not None else None,
                    prio=int(pr.num(ts, "priority", 0)),
                    prob=pr.num(ts, "probability", 1.0), horiz=False)
            elif el.tag == P + "arc":
                arcs.append(pr.arc_dict(el))
        objects.append(dict(name=po.get("name") or pr.txt(page, "p:name/p:text"),
                            x=float(po.get("x", 0)), y=float(po.get("y", 0)),
                            w=float(po.get("width", 300)), h=float(po.get("height", 200)),
                            places=places, trans=trans, arcs=arcs, refs=refs))
    # fusions: (object index, local place id) <-> (object index, place id)
    owner = {pid: i for i, o in enumerate(objects) for pid in o["places"]}
    links = []
    for i, o in enumerate(objects):
        for local, target in o["refs"].items():
            if target in owner:
                links.append(((i, local), (owner[target], target)))
    for i, o in enumerate(objects):
        o["ports"] = {pid for (a, b) in links for (j, pid) in (a, b) if j == i}
    return objects, links


def signature(o):
    """Structure of an object's net, independent of ids and positions."""
    nodes = {**o["places"], **o["trans"]}
    pl = sorted((p["name"], 0 if pid in o["refs"] else p["m"]) for pid, p in o["places"].items())
    tr = sorted((t["name"], t["mean"], t["dev"], t["dist"] or "", t["prio"], t["prob"])
                for t in o["trans"].values())
    ar = sorted((nodes[a["s"]]["name"], nodes[a["t"]]["name"], a["info"], a["w"]) for a in o["arcs"])
    return repr((pl, tr, ar))


def type_name(names):
    if len(names) == 1:
        return names[0]
    words = [n.split() for n in names]
    common = [w for w in words[0] if all(w.lower() in [x.lower() for x in ws] for ws in words[1:])]
    return " ".join(common).capitalize() if common else names[0]


def group_types(objects):
    types = {}
    for i, o in enumerate(objects):
        types.setdefault(signature(o), []).append(i)
    out = []
    for members in types.values():
        out.append(dict(name=type_name([objects[i]["name"] for i in members]), members=members))
    for t in out:
        for i in t["members"]:
            objects[i]["type"] = t["name"]
    return out


# ------------------------------------------------------- label placement
def text_box(x, y, text, pt, ha, va):
    lines = text.split("\n")
    w = max(len(s) for s in lines) * pt * CHAR_W * PT
    h = len(lines) * pt * LINE_H * PT
    x0 = {"left": x, "center": x - w / 2, "right": x - w}[ha]
    y0 = {"top": y, "center": y - h / 2, "bottom": y - h}[va]
    return (x0, y0, x0 + w, y0 + h)


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def seg_hits(box, seg):
    (x1, y1), (x2, y2) = seg
    n = max(int(math.hypot(x2 - x1, y2 - y1) / 2), 1)   # a sample every 2 units
    hits = 0
    for k in range(n + 1):
        x = x1 + (x2 - x1) * k / n
        y = y1 + (y2 - y1) * k / n
        if box[0] - 2 <= x <= box[2] + 2 and box[1] - 2 <= y <= box[3] + 2:
            hits += 1
    return hits


def candidates(n, kind, name_box=None):
    """Anchor offsets (dx, dy, ha, va) around a node, in order of preference."""
    if n["kind"] == "p":
        r = pr.R
        c = [(0, -r - 7, "center", "bottom"), (0, r + 5, "center", "top"),
             (r + 4, 0, "left", "center"), (-r - 4, 0, "right", "center"),
             (r - 2, -r - 2, "left", "bottom"), (-r + 2, -r - 2, "right", "bottom"),
             (r - 2, r + 2, "left", "top"), (-r + 2, r + 2, "right", "top")]
        return c
    hw, hh = n["w"] / 2, n["h"] / 2
    above = (0, -hh - 6, "center", "bottom")
    below = (0, hh + 5, "center", "top")
    right = (hw + 6, 0, "left", "center")
    left = (-hw - 6, 0, "right", "center")
    corners = [(hw + 5, hh + 4, "left", "top"), (-hw - 5, hh + 4, "right", "top"),
               (hw + 5, -hh - 4, "left", "bottom"), (-hw - 5, -hh - 4, "right", "bottom")]
    if kind == "name":
        return [above, below, right, left] + corners
    stacked = []
    if name_box is not None:   # directly under / over the name label
        cx = (name_box[0] + name_box[2]) / 2 - n["x"]
        stacked = [(cx, name_box[3] + 2 - n["y"], "center", "top"),
                   (cx, name_box[1] - 2 - n["y"], "center", "bottom")]
    return [below, right, left] + stacked + [above] + corners


def place_labels(places, trans, arcs):
    nodes = {**places, **trans}
    segs = [((nodes[a["s"]]["x"], nodes[a["s"]]["y"]), (nodes[a["t"]]["x"], nodes[a["t"]]["y"]))
            for a in arcs]
    blocks = []
    for n in places.values():
        blocks.append((n["x"] - pr.R, n["y"] - pr.R, n["x"] + pr.R, n["y"] + pr.R))
    for n in trans.values():
        blocks.append((n["x"] - n["w"] / 2, n["y"] - n["h"] / 2, n["x"] + n["w"] / 2, n["y"] + n["h"] / 2))
    placed = []
    label_off, info_off = {}, {}
    name_boxes = {}
    jobs = [(n, "name", n["name"], NAME_PT) for n in trans.values()]
    jobs += [(n, "info", pr.info_text(n), INFO_PT) for n in trans.values() if pr.info_text(n)]
    jobs += [(n, "name", n["name"], NAME_PT) for n in places.values()]
    for n, kind, text, pt in jobs:
        best = None
        nb = name_boxes.get(id(n)) if kind == "info" else None
        for rank, (dx, dy, ha, va) in enumerate(candidates(n, kind, nb)):
            box = text_box(n["x"] + dx, n["y"] + dy, text, pt, ha, va)
            cost = rank * 0.5
            cost += sum(seg_hits(box, s) for s in segs) * 1.5
            cost += sum(overlap(box, b) for b in blocks) * 0.5
            cost += sum(overlap(box, b) for b in placed) * 2
            if best is None or cost < best[0]:
                best = (cost, (dx, dy, ha, va), box)
        placed.append(best[2])
        if kind == "name":
            name_boxes[id(n)] = best[2]
        (label_off if kind == "name" else info_off)[n["name"]] = best[1]
    return label_off, info_off, placed


# ----------------------------------------------------------- type nets
def render_type(o, tname, instances, out, notes=None):
    places = {k: dict(v) for k, v in o["places"].items()}
    for pid in o["refs"]:          # marking of a fused place belongs to its owner
        places[pid]["m"] = 0
    trans = {k: dict(v) for k, v in o["trans"].items()}
    arcs = [dict(a) for a in o["arcs"]]
    pr.prepare(places, trans, arcs)
    label_off, info_off, boxes = place_labels(places, trans, arcs)
    nodes = list(places.values()) + list(trans.values())
    x0 = min([n["x"] - 30 for n in nodes] + [b[0] for b in boxes]) - 15
    x1 = max([n["x"] + 30 for n in nodes] + [b[2] for b in boxes]) + 15
    y0 = min([n["y"] - 30 for n in nodes] + [b[1] for b in boxes]) - 45 - 13 * len(notes or [])
    y1 = max([n["y"] + 30 for n in nodes] + [b[3] for b in boxes]) + 15
    fig, ax = pr.new_canvas(x0, y0, x1, y1)
    title = tname
    ax.text(x0 + 12, y0 + 12, title, fontsize=10, family=FONT, weight="bold",
            ha="left", va="top")
    if len(instances) > 1:
        ax.text(x0 + 12, y0 + 27, "%d instances: %s" % (len(instances), ", ".join(instances)),
                fontsize=8, family=FONT, ha="left", va="top", color="#444444")
    for k, line in enumerate(notes or []):
        ax.text(x0 + 12, y0 + 40 + 13 * k, line,
                fontsize=8, family=FONT, ha="left", va="top", color="#444444")
    # every instance has its own fusions: shade the union of their ports
    pr.draw_net(ax, places, trans, arcs, label_off, info_off, ports=o["all_ports"])
    pr.save(fig, out)


# ------------------------------------------------------------ cards
CARD_W, HEAD_H, ROW_H, CARD_PAD = 150, 58, 17, 10
SOCKET_R = 4.5


def columns(objects):
    """Group objects into columns by the x centre of their frames, top to bottom."""
    order = sorted(range(len(objects)), key=lambda i: objects[i]["x"] + objects[i]["w"] / 2)
    cols = []
    for i in order:
        cx = objects[i]["x"] + objects[i]["w"] / 2
        if cols and abs(cx - cols[-1]["cx"]) < 120:
            cols[-1]["items"].append(i)
        else:
            cols.append(dict(cx=cx, items=[i]))
    for c in cols:
        c["items"].sort(key=lambda i: objects[i]["y"] + objects[i]["h"] / 2)
    return [c["items"] for c in cols]


def mini_net(ax, o, box):
    """Tiny grey picture of the object's net inside box (x0, y0, x1, y1)."""
    nodes = {**o["places"], **o["trans"]}
    xs = [n["x"] for n in nodes.values()]
    ys = [n["y"] for n in nodes.values()]
    bw, bh = box[2] - box[0], box[3] - box[1]
    k = min(bw / max(max(xs) - min(xs), 1), bh / max(max(ys) - min(ys), 1))
    ox = box[0] + (bw - (max(xs) - min(xs)) * k) / 2
    oy = box[1] + (bh - (max(ys) - min(ys)) * k) / 2
    f = lambda n: (ox + (n["x"] - min(xs)) * k, oy + (n["y"] - min(ys)) * k)
    for a in o["arcs"]:
        (xa, ya), (xb, yb) = f(nodes[a["s"]]), f(nodes[a["t"]])
        ax.plot([xa, xb], [ya, yb], color="#9a9a9a", lw=0.5, zorder=4)
    for pid, p in o["places"].items():
        ax.add_patch(Circle(f(p), 2.6, facecolor=pr.PORT_FILL if pid in o["ports"] else "white",
                            edgecolor="#8a8a8a", lw=0.5, zorder=5))
    for t in o["trans"].values():
        x, y = f(t)
        ax.add_patch(FancyBboxPatch((x - 1, y - 3.2), 2, 6.4, boxstyle="square,pad=0",
                                    color="#8a8a8a", lw=0, zorder=5))


def render_links(objects, links, out, compact=False):
    cols = columns(objects)
    port_names = {}
    for i, o in enumerate(objects):
        port_names[i] = sorted(o["all_ports_by_name"])
    gap_x = 120 if compact else 190
    card_w = 120 if compact else CARD_W
    pos = {}
    x = 0
    for col in cols:
        heights = []
        for i in col:
            if compact:
                heights.append(46)
            else:
                heights.append(HEAD_H + ROW_H * len(port_names[i]) + CARD_PAD)
        total = sum(heights) + 40 * (len(col) - 1)
        y = -total / 2
        for i, h in zip(col, heights):
            pos[i] = (x, y, card_w, h)
            y += h + 40
        x += card_w + gap_x
    x0 = min(p[0] for p in pos.values()) - 30
    x1 = max(p[0] + p[2] for p in pos.values()) + 30
    y0 = min(p[1] for p in pos.values()) - 30
    y1 = max(p[1] + p[3] for p in pos.values()) + 30
    fig, ax = pr.new_canvas(x0, y0, x1, y1)

    for i, (cx, cy, w, h) in pos.items():
        o = objects[i]
        ax.add_patch(FancyBboxPatch((cx, cy), w, h, boxstyle="round,pad=0,rounding_size=9",
                                    facecolor="white", edgecolor="black", lw=1.2, zorder=3))
        if compact:
            ax.text(cx + w / 2, cy + h / 2, o["name"], fontsize=8.5, family=FONT,
                    ha="center", va="center", zorder=6)
            continue
        mini_net(ax, o, (cx + 30, cy + 6, cx + w - 30, cy + 25))
        ax.text(cx + w / 2, cy + 37, o["name"], fontsize=8.5, family=FONT, weight="bold",
                ha="center", va="center", zorder=6)
        if o["type"] != o["name"]:
            ax.text(cx + w / 2, cy + 50, ": " + o["type"], fontsize=7.5, family=FONT,
                    style="italic", color="#444444", ha="center", va="center", zorder=6)

    def port_y(i, pname):
        cx, cy, w, h = pos[i]
        return cy + HEAD_H + ROW_H * port_names[i].index(pname) + ROW_H / 2

    # which side of the card each linked port sits on
    side = {}
    pairs = []
    for (ia, pa), (ib, pb) in links:
        na, nb = objects[ia]["places"][pa]["name"], objects[ib]["places"][pb]["name"]
        pairs.append(((ia, na), (ib, nb)))
        if pos[ia][0] == pos[ib][0]:
            # same column: both ports face the gap on the right (left for the last column)
            s = "L" if pos[ia][0] == max(p[0] for p in pos.values()) else "R"
            side[(ia, na)] = side[(ib, nb)] = s
            continue
        left_to_right = pos[ia][0] < pos[ib][0]
        side[(ia, na)] = "R" if left_to_right else "L"
        side[(ib, nb)] = "L" if left_to_right else "R"

    # order ports: left side, right side, unused; each side by partner height
    partners = {}
    for a, b in pairs:
        partners.setdefault(a, []).append(b)
        partners.setdefault(b, []).append(a)
    for _ in range(3):
        for i in pos:
            def key(pname, i=i):
                s = side.get((i, pname))
                ys = [port_y(j, q) for j, q in partners.get((i, pname), [])]
                return ({"L": 0, "R": 1}.get(s, 2), sum(ys) / len(ys) if ys else 0, pname)
            port_names[i] = sorted(port_names[i], key=key)

    if not compact:
        for i, (cx, cy, w, h) in pos.items():
            for pname in port_names[i]:
                y = port_y(i, pname)
                s = side.get((i, pname))
                ha = "right" if s == "R" else "left" if s == "L" else "center"
                tx = cx + w - 12 if s == "R" else cx + 12 if s == "L" else cx + w / 2
                linked = s is not None
                ax.text(tx, y, pname, fontsize=8, family=FONT, ha=ha, va="center",
                        color="black" if linked else "#888888", zorder=6)
                if linked:
                    ex = cx + w if s == "R" else cx
                    # half-disc socket on the card edge
                    a1, a2 = (-90, 90) if s == "R" else (90, 270)
                    ax.add_patch(Wedge((ex, y), SOCKET_R, a1, a2, color="black", zorder=6))

    # orthogonal connectors: every trunk (one source port, or one object pair
    # in the compact chain) gets its own vertical lane in the gap between columns.
    # A link that skips columns runs horizontally past them at a height free of
    # cards (its own, a corridor between cards, or above/below the column).
    col_of = {i: c for c, col in enumerate(cols) for i in col}
    col_x = [(pos[col[0]][0], pos[col[0]][0] + pos[col[0]][2]) for col in cols]
    used_y = []

    def free_height(ca, cb, ya, yb):
        blocks = [(pos[i][1] - 10, pos[i][1] + pos[i][3] + 10)
                  for c in range(ca + 1, cb) for i in cols[c]]
        top = min(b[0] for b in blocks) - 8
        bottom = max(b[1] for b in blocks) + 8
        cands = [ya, yb, top, bottom]
        for c in range(ca + 1, cb):
            ys = sorted((pos[i][1], pos[i][1] + pos[i][3]) for i in cols[c])
            cands += [(u[1] + v[0]) / 2 for u, v in zip(ys, ys[1:])]
        ok = lambda y: all(not (lo < y < hi) for lo, hi in blocks)
        best = min((y for y in cands if ok(y)), key=lambda y: ((y != ya) + (y != yb), abs(y - ya) + abs(y - yb), y))
        step = -8 if best <= top else 8
        while any(abs(best - u) < 6 for u in used_y) and best not in (ya, yb):
            best += step
        used_y.append(best)
        return best

    # compact chain: every object pair gets its own point on the card edge,
    # spread along the side in the order of the partner cards, so lines never merge
    attach = {}
    if compact:
        centre = lambda i: pos[i][1] + pos[i][3] / 2
        ends = {}
        done = set()
        for (ia, _), (ib, _) in pairs:
            if pos[ia][0] > pos[ib][0]:
                ia, ib = ib, ia
            if (ia, ib) in done:
                continue
            done.add((ia, ib))
            if pos[ia][0] == pos[ib][0]:
                sd = "L" if pos[ia][0] == max(p[0] for p in pos.values()) else "R"
                sa = sb = sd
            else:
                sa, sb = "R", "L"
            for me, other, sd in ((ia, ib, sa), (ib, ia, sb)):
                loop = pos[me][0] == pos[other][0]
                tie = (1 if centre(other) > centre(me) else -1) if loop else 0
                ends.setdefault((me, sd), []).append(((centre(other), tie), (ia, ib)))
        for (me, sd), items in ends.items():
            items.sort()
            for k, (_, pair) in enumerate(items):
                attach[(me, pair)] = pos[me][1] + pos[me][3] * (k + 1) / (len(items) + 1)

    conns = []
    seen = set()
    loops = {}  # same-column loops take the lane nearest to their column
    for (ia, na), (ib, nb) in pairs:
        if pos[ia][0] > pos[ib][0]:
            (ia, na), (ib, nb) = (ib, nb), (ia, na)
        if compact:
            if (ia, ib) in seen:
                continue
            seen.add((ia, ib))
            ya = attach[(ia, (ia, ib))]
            yb = attach[(ib, (ia, ib))]
            trunk = (ia, ib)
        else:
            ya, yb = port_y(ia, na), port_y(ib, nb)
            trunk = (ia, na)
        ca, cb = col_of[ia], col_of[ib]
        segs = []  # (gap index, trunk, y from, y to)
        if ca == cb:
            # same column: a C-shaped detour through the neighbouring gap
            right = ca + 1 < len(cols)
            edge = pos[ia][0] + pos[ia][2] if right else pos[ia][0]
            segs.append((ca if right else ca - 1, trunk, ya, yb))
            loops[(segs[0][0], trunk)] = right
            conns.append(dict(xa=edge, xb=edge, ya=ya, yb=yb, segs=segs))
            continue
        if cb == ca + 1:
            segs.append((ca, trunk, ya, yb))
            yh = None
        else:
            yh = free_height(ca, cb, ya, yb)
            if yh != ya:
                segs.append((ca, trunk, ya, yh))
            if yh != yb:
                segs.append((cb - 1, ("in", ib, nb, ia), yh, yb))
        conns.append(dict(xa=pos[ia][0] + pos[ia][2], xb=pos[ib][0], ya=ya, yb=yb, segs=segs))
    # lane order that avoids crossings: segments going down take the left lanes,
    # the lower the start the further left; segments going up the reverse
    lanes = {}
    for gap in {sg[0] for c in conns for sg in c["segs"]}:
        info = {}
        for c in conns:
            for g, trunk, y0, y1 in c["segs"]:
                if g == gap:
                    info.setdefault(trunk, [y0, []])[1].append(y1)
        def lane_key(item, gap=gap):
            ya, ybs = item[1]
            if (gap, item[0]) in loops:
                return (-1 if loops[(gap, item[0])] else 2, ya)
            down = sum(ybs) / len(ybs) >= ya
            return (0, -ya) if down else (1, ya)
        trunks = sorted(info.items(), key=lane_key)
        xa, xb = col_x[gap][1], col_x[gap + 1][0]
        for k, (trunk, _) in enumerate(trunks):
            lanes[(gap, trunk)] = xa + (xb - xa) * (k + 1) / (len(trunks) + 1)
    for c in conns:
        xs, ys = [c["xa"]], [c["ya"]]
        for g, trunk, y0, y1 in c["segs"]:
            mx = lanes[(g, trunk)]
            xs += [mx, mx]
            ys += [y0, y1]
        xs.append(c["xb"])
        ys.append(c["yb"])
        ax.plot(xs, ys, color="black", lw=1.1, solid_joinstyle="miter", zorder=2)
    pr.save(fig, out)


# ------------------------------------------------------------------ main
def shared_priorities(objects, links):
    """Mark force_p on transitions of different objects linked through a fused place
    (taking from it or reading it) when their priorities differ: each type net shows
    only its own side, so pr.prepare cannot see such a pair."""
    parent = {}

    def find(k):
        parent.setdefault(k, k)
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for a, b in links:
        parent[find(a)] = find(b)
    users = {}
    for i, o in enumerate(objects):
        for pid, u in pr.place_users(o["places"], o["arcs"]).items():
            users.setdefault(find((i, pid)), []).extend(o["trans"][tid] for tid in u)
    for group in users.values():
        if len({id(t) for t in group}) > 1 and len({t["prio"] for t in group}) > 1:
            for t in group:
                t["force_p"] = True


def hold_variants(objects, members):
    """A hold arc and an informational arc between the same nodes are one parameter of
    the type: the first instance's net draws the arc as a hold arc if some instance has
    it, and the caption says which instances have which kind."""
    first = objects[members[0]]
    name = lambda o, nid: {**o["places"], **o["trans"]}[nid]["name"]
    kinds = {}
    for i in members:
        o = objects[i]
        for a in o["arcs"]:
            if a["info"]:
                kinds.setdefault((name(o, a["s"]), name(o, a["t"])), {})[o["name"]] = a["hold"]
    notes = []
    for (s, t), by in kinds.items():
        if len(set(by.values())) > 1:
            for a in first["arcs"]:
                if (name(first, a["s"]), name(first, a["t"])) == (s, t):
                    a["hold"] = True
            held = [n for n, h in by.items() if h]
            read = [n for n, h in by.items() if not h]
            notes.append("%s \u2192 %s: hold arc in %s, informational in %s"
                         % (s, t, ", ".join(held), ", ".join(read)))
    return notes


def main(src, out_dir, params_path=None):
    objects, links = parse(src)
    params = pr.load_params(src, params_path)
    for o in objects:
        pr.apply_params(o["trans"], params)
    types = group_types(objects)
    for t in types:
        names = set()
        for i in t["members"]:
            o = objects[i]
            names |= {o["places"][p]["name"] for p in o["ports"]}
        for i in t["members"]:
            o = objects[i]
            o["all_ports_by_name"] = names
            o["all_ports"] = {pid for pid, p in o["places"].items() if p["name"] in names}
    shared_priorities(objects, links)
    os.makedirs(out_dir, exist_ok=True)
    for t in types:
        first = objects[t["members"][0]]
        forced = {n["name"] for i in t["members"] for n in objects[i]["trans"].values() if n.get("force_p")}
        for n in first["trans"].values():
            n["force_p"] = n["name"] in forced
        notes = hold_variants(objects, t["members"])
        slug = "".join(ch if ch.isalnum() else "-" for ch in t["name"]).strip("-").lower()
        render_type(first, t["name"], [objects[i]["name"] for i in t["members"]],
                    os.path.join(out_dir, "type-" + slug), notes)
    render_links(objects, links, os.path.join(out_dir, "links"))
    render_links(objects, links, os.path.join(out_dir, "chain"), compact=True)
    for t in types:
        print("%-16s x%d: %s" % (t["name"], len(t["members"]),
                                 ", ".join(objects[i]["name"] for i in t["members"])))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
