"""Збирає презентацію і текст доповіді.

- переносить текст доповіді зі speech.json у <aside> кожного слайда;
- index.html — презентація зі slides/*.html, deck.css і deck.json;
- speech.html — текст доповіді для читання і друку (Ctrl+P → PDF).

Запуск: python presentation/build.py
"""
import html as H
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

BLOBS = {
    "b161f83b50bce7de2a35dff1d7f90a9f": "profit-k",
    "0d25c332f16f6a55a0925a52749000e9": "penalty",
    "76f2baf0614aa0901244d693e0fa5c97": "histogram",
    "9d37a2c48a53bedef3aed6f37dc1d823": "transient",
    "e36a80c2f49178017435a84bae03e7dc": "links",
    "c4331f9c2dd87d5817af9dc3d0e26c6a": "type-channel",
    "c5953244cc55d49a1e635d5fea2bc490": "code-size",
}

VIEWER_CSS = """
html, body { margin: 0; height: 100%; background: #0B1222; overflow: hidden; }
#stage { position: absolute; left: 50%; top: 50%; width: 1920px; height: 1080px; transform-origin: 0 0; }
#stage > section { position: absolute; inset: 0; width: 1920px; height: 1080px; box-sizing: border-box; display: none; overflow: hidden; }
#stage > section.on { display: flex; }
#stage h1, #stage h2, #stage h3, #stage p { margin: 0; }
#stage section aside { display: none; }
.xs { clip-path: polygon(0 30%, 60% 30%, 60% 0, 100% 50%, 60% 100%, 60% 70%, 0 70%); }
#bar { position: fixed; right: 16px; bottom: 12px; font: 14px/1 Inter, sans-serif; color: #8A94A6; user-select: none; }
#notes { position: fixed; left: 0; right: 0; bottom: 0; max-height: 40vh; overflow: auto; display: none;
  background: rgba(11, 18, 34, .95); color: #F2EFE6; font: 20px/1.5 Inter, sans-serif; padding: 20px 32px 36px; }
#notes.on { display: block; }
@media print {
  @page { size: 1920px 1080px; margin: 0; }
  html, body { overflow: visible; height: auto; background: none; }
  #stage { position: static; transform: none !important; }
  #stage > section { position: relative; display: flex !important; page-break-after: always; }
  #bar, #notes { display: none !important; }
}
"""

VIEWER_JS = """
const slides = [...document.querySelectorAll('#stage > section')];
const notes = document.getElementById('notes'), bar = document.getElementById('bar');
let i = Math.max(0, Math.min(slides.length - 1, (parseInt(location.hash.slice(1)) || 1) - 1));
function fit() {
  const s = Math.min(innerWidth / 1920, innerHeight / 1080);
  document.getElementById('stage').style.transform = `scale(${s}) translate(-50%, -50%)`;
}
function show(n) {
  i = Math.max(0, Math.min(slides.length - 1, n));
  slides.forEach((s, k) => s.classList.toggle('on', k === i));
  const a = slides[i].querySelector('aside');
  notes.textContent = a ? a.textContent : '';
  bar.textContent = `${i + 1} / ${slides.length}`;
  history.replaceState(null, '', '#' + (i + 1));
}
addEventListener('keydown', e => {
  if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter'].includes(e.key)) show(i + 1);
  else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace'].includes(e.key)) show(i - 1);
  else if (e.key === 'Home') show(0);
  else if (e.key === 'End') show(slides.length - 1);
  else if (e.key === 'n' || e.key === 'т') notes.classList.toggle('on');
  else if (e.key === 'f' || e.key === 'а') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
  else return;
  e.preventDefault();
});
addEventListener('click', e => { if (!notes.contains(e.target)) show(i + (e.clientX > innerWidth / 3 ? 1 : -1)); });
addEventListener('resize', fit);
fit(); show(i);
"""


SPEECH_CSS = """
body { font: 17px/1.55 Inter, 'Segoe UI', sans-serif; color: #14213D; max-width: 760px; margin: 40px auto; padding: 0 24px; }
h1 { font: 600 28px Rubik, sans-serif; margin: 0 0 8px; }
.lead { color: #4A5568; margin: 0 0 28px; }
h2 { font: 600 20px Rubik, sans-serif; display: flex; justify-content: space-between; margin: 26px 0 6px; }
h2 span { color: #C4561F; font-weight: 500; }
p { margin: 0; }
li { margin: 0 0 10px; }
@media print { body { margin: 0 auto; } h2 { break-after: avoid; } }
"""


def sync_notes(deck, speech):
    """Write the speech text into each slide's <aside>."""
    for sid in deck["order"]:
        path = ROOT / "slides" / f"{sid}.html"
        s = path.read_text(encoding="utf-8")
        note = f'[{speech[sid]["time"]}] {H.escape(speech[sid]["text"], quote=False)}'
        s, n = re.subn(r"<aside>.*?</aside>", lambda _: f"<aside>{note}</aside>", s, flags=re.S)
        assert n == 1, sid
        path.write_text(s, encoding="utf-8")


def build_speech(deck, speech):
    words = sum(len(speech[sid]["text"].split()) for sid in deck["order"])
    body = [f"<h1>Текст доповіді</h1>",
            f'<p class="lead">{H.escape(deck["title"])}. {len(deck["order"])} слайдів, близько {words} слів — '
            f"приблизно {str(round(words / 130, 1)).replace('.', ',')} хв спокійного темпу. Числа зі слайдів не зачитуються: "
            f"на них лише вказується, а говориться, що вони означають.</p>"]
    for n, sid in enumerate(deck["order"], 1):
        e = speech[sid]
        body.append(f'<h2>{n}. {H.escape(e["title"])} <span>{e["time"]}</span></h2><p>{H.escape(e["text"])}</p>')
    body.append("<h2>Якщо спитають</h2><ul>")
    body += [f"<li><b>{H.escape(q)}</b> {H.escape(a)}</li>" for q, a in speech["questions"]]
    body.append("</ul>")
    (ROOT / "speech.html").write_text(
        f'<!DOCTYPE html>\n<html lang="uk">\n<head>\n<meta charset="utf-8">\n<title>Текст доповіді</title>\n'
        f"<style>{SPEECH_CSS}</style>\n</head>\n<body>\n" + "\n".join(body) + "\n</body>\n</html>\n",
        encoding="utf-8")
    return words


def main():
    deck = json.loads((ROOT / "deck.json").read_text(encoding="utf-8"))
    speech = json.loads((ROOT / "speech.json").read_text(encoding="utf-8"))
    sync_notes(deck, speech)
    words = build_speech(deck, speech)
    css = (ROOT / "deck.css").read_text(encoding="utf-8")
    fonts = "".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in deck["faces"].values())
    parts = []
    for sid in deck["order"]:
        s = (ROOT / "slides" / f"{sid}.html").read_text(encoding="utf-8")
        for blob, name in BLOBS.items():
            s = s.replace(f"/_blob/{blob}", f"img/{name}.png")
        s = s.replace("<x-shape", '<div class="xs"').replace("</x-shape>", "</div>")
        parts.append(s.strip())
    assert not re.search(r"/_blob/", "".join(parts)), "unmapped image"
    html = f"""<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{deck["title"]}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
{fonts}
<style>
{css}
{VIEWER_CSS}
</style>
</head>
<body>
<div id="stage">
{chr(10).join(parts)}
</div>
<div id="notes"></div>
<div id="bar"></div>
<script>
{VIEWER_JS}
</script>
</body>
</html>
"""
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print(f"index.html: {len(parts)} slides; speech.html: {words} words")


if __name__ == "__main__":
    main()
