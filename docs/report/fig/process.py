"""BPMN diagram of the mainline channel process (figure 1.1).

Usage: python process.py [out_basename]   (writes .png and .svg, default: process)
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon

FONT = "Times New Roman"
FS = 11
LW = 1.2
SCALE = 1 / 90  # inches per model unit

# lanes: name, height
LANES = [
    ("Накопичувач", 160),
    ("Основний канал", 140),
    ("Резервний канал", 130),
    ("Підсистема збоїв\nі відновлення", 230),
]
POOL = "Магістральний канал передачі даних"
X0, X1 = 0, 1270          # pool frame
POOL_W, LANE_W = 32, 34   # label strips

lane_y = []
y = 0
for _, h in LANES:
    lane_y.append((y, y + h))
    y += h
Y1 = y


def cy(i, dy=0):
    a, b = lane_y[i]
    return (a + b) / 2 + dy


fig = plt.figure(figsize=((X1 - X0 + 20) * SCALE, (Y1 + 20) * SCALE))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(X0 - 10, X1 + 10)
ax.set_ylim(Y1 + 10, -10)
ax.set_aspect("equal")
ax.axis("off")


def text(x, y, s, size=FS, **kw):
    ax.text(x, y, s, fontsize=size, family=FONT, ha=kw.pop("ha", "center"),
            va=kw.pop("va", "center"), linespacing=1.1, zorder=6, **kw)


# ---------------------------------------------------------------- pool and lanes
ax.add_patch(FancyBboxPatch((X0, 0), X1 - X0, Y1, boxstyle="square,pad=0",
                            fill=False, lw=LW, zorder=1))
ax.plot([X0 + POOL_W] * 2, [0, Y1], color="black", lw=LW, zorder=1)
ax.plot([X0 + POOL_W + LANE_W] * 2, [0, Y1], color="black", lw=LW, zorder=1)
text(X0 + POOL_W / 2, Y1 / 2, POOL, rotation=90)
for i, (name, _) in enumerate(LANES):
    a, b = lane_y[i]
    if i:
        ax.plot([X0 + POOL_W, X1], [a, a], color="black", lw=LW, zorder=1)
    text(X0 + POOL_W + LANE_W / 2, (a + b) / 2, name, rotation=90)

# ---------------------------------------------------------------- shapes
R = 17  # event radius
TW, TH = 130, 60


def event(x, y, kind="start", label=None, label_pos="below", icon=None):
    if kind == "end":
        ax.add_patch(Circle((x, y), R, fill=True, facecolor="white", edgecolor="black", lw=3.2, zorder=4))
    else:
        ax.add_patch(Circle((x, y), R, facecolor="white", edgecolor="black", lw=LW, zorder=4))
        if kind in ("intermediate", "boundary"):
            ax.add_patch(Circle((x, y), R - 3.5, fill=False, edgecolor="black", lw=LW, zorder=5))
    if icon == "timer":
        ax.add_patch(Circle((x, y), R - 7, fill=False, edgecolor="black", lw=0.9, zorder=5))
        ax.plot([x, x], [y, y - (R - 9)], color="black", lw=0.9, zorder=5)
        ax.plot([x, x + (R - 11)], [y, y], color="black", lw=0.9, zorder=5)
    elif icon in ("signal_throw", "signal_catch"):
        s = R - 7
        tri = [(x, y - s), (x + s * 0.9, y + s * 0.6), (x - s * 0.9, y + s * 0.6)]
        ax.add_patch(Polygon(tri, closed=True, facecolor="black" if icon == "signal_throw" else "white",
                             edgecolor="black", lw=0.9, zorder=5))
    if label:
        if label_pos == "below":
            text(x, y + R + 6, label, va="top")
        elif label_pos == "above":
            text(x, y - R - 6, label, va="bottom")
        elif label_pos == "right":
            text(x + R + 6, y, label, ha="left")
        elif label_pos == "left":
            text(x - R - 6, y, label, ha="right")


def task(x, y, label, w=TW, h=TH):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=9",
                                facecolor="white", edgecolor="black", lw=LW, zorder=4))
    text(x, y, label)
    return dict(l=x - w / 2, r=x + w / 2, t=y - h / 2, b=y + h / 2, x=x, y=y)


G = 24  # gateway half-diagonal


def gateway(x, y, kind="xor", label=None, label_pos="above"):
    ax.add_patch(Polygon([(x, y - G), (x + G, y), (x, y + G), (x - G, y)], closed=True,
                         facecolor="white", edgecolor="black", lw=LW, zorder=4))
    k = G * 0.42
    if kind == "xor":
        ax.plot([x - k, x + k], [y - k, y + k], color="black", lw=2.2, zorder=5)
        ax.plot([x - k, x + k], [y + k, y - k], color="black", lw=2.2, zorder=5)
    else:
        k *= 1.25
        ax.plot([x - k, x + k], [y, y], color="black", lw=2.4, zorder=5)
        ax.plot([x, x], [y - k, y + k], color="black", lw=2.4, zorder=5)
    if label:
        if label_pos == "above":
            text(x, y - G - 5, label, va="bottom")
        else:
            text(x, y + G + 5, label, va="top")


def flow(points, label=None, at=0, dx=0, dy=-9, ha="center"):
    xs, ys = zip(*points)
    ax.plot(xs, ys, color="black", lw=LW, zorder=3, solid_joinstyle="miter")
    (xa, ya), (xb, yb) = points[-2], points[-1]
    L = ((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5
    ux, uy = (xb - xa) / L, (yb - ya) / L
    s = 9
    tip = (xb, yb)
    base = (xb - ux * s, yb - uy * s)
    ax.add_patch(Polygon([tip, (base[0] - uy * s * 0.4, base[1] + ux * s * 0.4),
                          (base[0] + uy * s * 0.4, base[1] - ux * s * 0.4)],
                         closed=True, color="black", zorder=3))
    if label:
        (xa, ya), (xb, yb) = points[at], points[at + 1]
        text((xa + xb) / 2 + dx, (ya + yb) / 2 + dy, label, size=FS - 1, ha=ha)


# ---------------------------------------------------------------- lane 0: storage
y0 = cy(0, 14)
event(120, y0, "start", "Надходження\nповідомлення", icon="timer")
text(120, y0 - R - 6, "9 ± 5 с", va="bottom", size=FS - 1)
q = task(270, y0, "Очікування\nв накопичувачі")
gateway(430, y0, "xor", "Активний\nканал?")
flow([(120 + R, y0), (q["l"], y0)])
flow([(q["r"], y0), (430 - G, y0)])

# ---------------------------------------------------------------- lane 1: main channel
y1 = cy(1, 8)
m = task(620, y1, "Передача основним\nканалом, 7 ± 3 с", w=150)
pm = task(830, y1, "Нарахування\nприбутку 50 − 0,03k", w=150)
event(990, y1, "end", "Передано\nосновним")
flow([(430 + G, y0), (m["x"], y0), (m["x"], m["t"])], "основний", at=0, dy=-9)
flow([(m["r"], y1), (pm["l"], y1)])
flow([(pm["r"], y1), (990 - R, y1)])
# interrupting boundary signal event on the top edge of the main transfer task
bx, by = m["r"] - 24, m["t"]
event(bx, by, "boundary", icon="signal_catch")
text(bx + R + 4, by - 4, "Збій", ha="left", va="bottom", size=FS - 1)
ytop = 18
flow([(bx, by - R), (bx, ytop), (q["x"], ytop), (q["x"], q["t"])],
     "переривання: повернення в накопичувач", at=1, dy=-8)

# ---------------------------------------------------------------- lane 2: backup channel
y2 = cy(2)
b = task(620, y2, "Передача резервним\nканалом, 7 ± 3 с", w=150)
pb = task(830, y2, "Нарахування\nприбутку 25 − 0,03k", w=150)
event(990, y2, "end", "Передано\nрезервним")
flow([(430, y0 + G), (430, y2), (b["l"], y2)], "резервний", at=1, dx=0, dy=-9)
flow([(b["r"], y2), (pb["l"], y2)])
flow([(pb["r"], y2), (990 - R, y2)])

# ---------------------------------------------------------------- lane 3: failures and repair
a3, b3 = lane_y[3]
y3 = cy(3, -10)
yu, yd = y3 - 48, y3 + 48
event(120, y3, "start")
event(220, y3, "intermediate", "Напрацювання\n200 + k ± 35 с", label_pos="above", icon="timer")
event(330, y3, "intermediate", "Збій", icon="signal_throw")
off = task(460, y3, "Вимкнення\nосновного каналу")
gateway(590, y3, "and")
t2x = 680
event(t2x, yu, "intermediate", icon="timer")
text(t2x, yu - R - 4, "2 с", va="bottom", size=FS - 1)
boot = task(820, yu, "Запуск\nрезервного каналу", h=52)
rep = task(760, yd, "Відновлення основного\nканалу, 70 ± 7 с", w=170, h=52)
gateway(960, y3, "and")
sw = task(1110, y3, "Увімкнення основного,\nвимкнення резервного", w=170)
flow([(120 + R, y3), (220 - R, y3)])
flow([(220 + R, y3), (330 - R, y3)])
flow([(330 + R, y3), (off["l"], y3)])
flow([(off["r"], y3), (590 - G, y3)])
flow([(590, y3 - G), (590, yu), (t2x - R, yu)])
flow([(t2x + R, yu), (boot["l"], yu)])
flow([(590, y3 + G), (590, yd), (rep["l"], yd)])
flow([(boot["r"], yu), (960, yu), (960, y3 - G)])
flow([(rep["r"], yd), (960, yd), (960, y3 + G)])
flow([(960 + G, y3), (sw["l"], y3)])
yl = b3 - 14
flow([(sw["x"], sw["b"]), (sw["x"], yl), (220, yl), (220, y3 + R)])

out = sys.argv[1] if len(sys.argv) > 1 else "process"
plt.rcParams["svg.hashsalt"] = "process"
fig.savefig(out + ".png", dpi=200)
fig.savefig(out + ".svg", metadata={"Date": None})
print("ok", out)
