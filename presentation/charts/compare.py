"""Порівняння PetriObj з PetriObjectModelPaint: обсяг ядра і час виконання.

- обсяг: рядки коду без порожніх рядків і коментарів; оригінал —
  https://github.com/StetsenkoInna/PetriObjModelPaint, коміт 37793cc, пакет petriobj;
- час: benchmark/results.csv (benchmark/run.sh) — серія з 20 прогонів по 200 000 с в одному
  потоці на PetriObj і на його копії з переходами загального вигляду, як в оригіналі.

Запуск: python presentation/charts/compare.py [шлях до клону PetriObjModelPaint]
"""
import csv
import re
import statistics as st
import sys
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
INK, SOFT, LINE, ACCENT, GREY = "#14213D", "#4A5568", "#E3DFD3", "#C4561F", "#9AA3AE"


def sloc(files):
    n = 0
    for f in files:
        s = re.sub(r"/\*.*?\*/", "", Path(f).read_text(encoding="utf-8", errors="replace"), flags=re.S)
        n += sum(1 for line in s.splitlines() if line.strip() and not line.strip().startswith("//"))
    return n


ours = sorted((REPO / "code" / "PetriObj").glob("*.cs"))
if len(sys.argv) > 1:
    orig = sorted((Path(sys.argv[1]) / "petri-math/src/main/java/ua/stetsenkoinna/petriobj").glob("*.java"))
    orig_files, orig_sloc = len(orig), sloc(orig)
else:  # виміряно на коміті 37793cc
    orig_files, orig_sloc = 20, 2343
ours_files, ours_sloc = len(ours), sloc(ours)

times = {}
for row in csv.DictReader(open(ROOT / "benchmark" / "results.csv", encoding="utf-8")):
    times.setdefault(row["version"], []).append(float(row["ms"]) / 1000)
summary = {v: (st.median(t), *st.quantiles(t, n=4)[::2], len(t)) for v, t in times.items()}
for v, (med, q1, q3, n) in summary.items():
    print(f"{v}: n={n}, median {med:.3f} s, IQR {q1:.3f}–{q3:.3f}")
print(f"code: original {orig_files} files {orig_sloc} sloc; PetriObj {ours_files} files {ours_sloc} sloc")


def style(ax, xlabel):
    ax.set_xlabel(xlabel, color=SOFT)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.tick_params(axis="x", colors=SOFT)
    ax.grid(axis="x", color=LINE, linewidth=0.8)
    ax.set_axisbelow(True)


plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 17})
fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.8, 6.6), dpi=200)
labels = ["PetriObj", "як в оригіналі"]
colors = [ACCENT, GREY]

values = [ours_sloc, orig_sloc]
bars = a1.barh(["PetriObj", "PetriObjectModelPaint"], values, color=colors, height=0.55)
for b, v in zip(bars, values):
    a1.text(v + orig_sloc * 0.015, b.get_y() + b.get_height() / 2, f"{v:,}".replace(",", " "),
            va="center", fontsize=19, fontweight="bold", color=INK)
a1.set_xlim(0, orig_sloc * 1.3)
a1.invert_yaxis()
style(a1, "рядків коду ядра")

med = [summary["Simple"][0], summary["Full"][0]]
err = [[m - summary[v][1] for m, v in zip(med, ("Simple", "Full"))],
       [summary[v][2] - m for m, v in zip(med, ("Simple", "Full"))]]
bars = a2.barh(labels, med, xerr=err, color=colors, height=0.55,
               error_kw={"ecolor": INK, "capsize": 6, "elinewidth": 1.5})
for b, m, v in zip(bars, med, ("Simple", "Full")):
    a2.text(summary[v][2] + 0.06, b.get_y() + b.get_height() / 2, f"{m:.2f} с".replace(".", ","),
            va="center", fontsize=19, fontweight="bold", color=INK)
a2.set_xlim(0, max(s[2] for s in summary.values()) * 1.35)
a2.invert_yaxis()
style(a2, "секунд на серію з 20 прогонів")

fig.tight_layout(h_pad=2.2)
fig.savefig(ROOT / "img" / "compare.png", facecolor="white")
