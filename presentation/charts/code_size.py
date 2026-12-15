"""Обсяг ядра бібліотек: PetriObj і PetriObjectModelPaint.

Рядки коду рахуються без порожніх рядків і коментарів. Оригінал —
https://github.com/StetsenkoInna/PetriObjModelPaint, коміт 37793cc, пакет petriobj.

Запуск: python presentation/charts/code_size.py [шлях до клону PetriObjModelPaint]
"""
import re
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

print(f"code: original {orig_files} files {orig_sloc} sloc; PetriObj {ours_files} files {ours_sloc} sloc")


plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 17})
fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.3), dpi=200)
names = ["PetriObj", "PetriObjectModelPaint"]
colors = [ACCENT, GREY]
panels = [("рядків коду", [ours_sloc, orig_sloc]), ("файлів", [ours_files, orig_files])]

for ax, (title, values) in zip(axes, panels):
    bars = ax.bar([0, 1], values, color=colors, width=0.7)
    for b, v in zip(bars, values):
        ax.text(b.get_x() + b.get_width() / 2, v + max(values) * 0.03, f"{v:,}".replace(",", " "),
                ha="center", va="bottom", fontsize=19, fontweight="bold", color=INK)
    ax.set_ylim(0, max(values) * 1.32)
    ax.set_title(title, color=SOFT, fontsize=17, pad=6)
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(LINE)

fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in colors], labels=names,
           loc="upper center", ncol=2, frameon=False, fontsize=17, handlelength=1.2, columnspacing=1.5)
fig.tight_layout(rect=(0, 0, 1, 0.84), w_pad=3)
fig.savefig(ROOT / "img" / "code-size.png", facecolor="white")
