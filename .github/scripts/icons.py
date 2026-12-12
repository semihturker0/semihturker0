"""
assets/tools.svg — ilgi alanı simgeleri, TEK görselde, el çizimi tarzında (bkz. sketch.py).

Simgeler skillicons.dev'den (MIT, github.com/tandpfun/skill-icons) bir kez indirilip
birleştirilir; Assembly orada olmadığı için aynı tarzda elle çizilir. Kenarlar bir
gürültü filtresiyle yamultulur (kareler sketch.py'deki hızla değişir), altlarına el yazısıyla adları yazılır.
Sonuç repoda durur: dış servis çökse bile README bozulmaz. Liste değişince yeniden çalıştır:

    python .github/scripts/icons.py
"""

import pathlib
import re
import urllib.request

from sketch import ACCENT, FRAMES, PEN, wrap

# Sıra = görseldeki sıra. "asm" yerel çizim.
ICONS = ["c", "cpp", "asm", "linux", "bash", "py", "kali", "raspberrypi"]
LABELS = {"c": "C", "cpp": "C++", "asm": "Assembly", "linux": "Linux", "bash": "Bash",
          "py": "Python", "kali": "Kali Linux", "raspberrypi": "Raspberry Pi"}
SHORT = {"c": "c", "cpp": "c++", "asm": "asm", "linux": "linux", "bash": "bash",
         "py": "python", "kali": "kali", "raspberrypi": "pi"}

UNIT, STEP = 256, 300      # skillicons: 256'lık kare, 44 birim boşluk
SIZE = 64                  # ekranda simge başına piksel (skillicons varsayılanı 48)
PAD, LABEL_H = 14, 96      # titreme payı; simgelerin altındaki yazı şeridi (viewBox birimi)

ASM = f"""<svg width="256" height="256" viewBox="0 0 256 256" fill="none" xmlns="http://www.w3.org/2000/svg">
<rect width="256" height="256" rx="60" fill="#242938"/>
<text x="128" y="150" text-anchor="middle" font-size="96" fill="{ACCENT}">ASM</text>
<rect x="64" y="176" width="128" height="10" rx="5" fill="{ACCENT}" opacity="0.45"/>
</svg>"""


def fetch(name: str) -> str:
    req = urllib.request.Request(f"https://skillicons.dev/icons?i={name}", headers={"User-Agent": "readme-build"})
    with urllib.request.urlopen(req, timeout=20) as r:
        svg = r.read().decode("utf-8")
    inner = re.search(r'<g transform="translate\(0, 0\)">\s*(<svg.*</svg>)\s*</g>', svg, re.S)
    if not inner:
        raise RuntimeError(f"skillicons: '{name}' simgesi bulunamadı")
    return inner.group(1)


def main() -> None:
    parts = []
    for i, name in enumerate(ICONS):
        body = ASM if name == "asm" else fetch(name)
        # Simgeler arası id çakışmasın (bazı simgeler gradient/clipPath id'si taşır).
        body = re.sub(r'id="([^"]+)"', rf'id="{name}-\1"', body)
        body = re.sub(r'url\(#([^)]+)\)', rf'url(#{name}-\1)', body)
        body = re.sub(r'href="#([^"]+)"', rf'href="#{name}-\1"', body)
        parts.append(f'<g transform="translate({i * STEP}, 0)">{body}</g>')

    vb_w = len(ICONS) * STEP - (STEP - UNIT)
    scale = SIZE / UNIT
    width, height = round((vb_w + 2 * PAD) * scale), round((UNIT + 2 * PAD + LABEL_H) * scale)
    filters = "".join(
        f'<filter id="w{i}" x="-2%" y="-12%" width="104%" height="124%">'
        f'<feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="2" seed="{i * 7}" result="n"/>'
        f'<feDisplacementMap in="SourceGraphic" in2="n" scale="13" xChannelSelector="R" yChannelSelector="G"/></filter>'
        for i in range(1, FRAMES + 1))
    defs = f'<defs>{filters}<g id="icons">{"".join(parts)}</g></defs>\n  '

    def draw(pen, frame):
        pen.raw(f'<use href="#icons" filter="url(#w{frame})"/>')
        for i, name in enumerate(ICONS):
            pen.text(i * STEP + UNIT / 2, UNIT + 76, SHORT[name], 72, PEN)

    label = ", ".join(LABELS[n] for n in ICONS)
    svg = wrap(width, height, draw, label, viewbox=f"{-PAD} {-PAD} {vb_w + 2 * PAD} {UNIT + 2 * PAD + LABEL_H}", defs=defs)

    out = pathlib.Path("assets/tools.svg")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    print(f"yazıldı: {out} ({width}x{height}px, {len(ICONS)} simge)")


if __name__ == "__main__":
    main()
