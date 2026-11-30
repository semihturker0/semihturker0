"""
assets/ilgi.svg — ilgi alanı simgeleri, TEK görselde.

Simgeler skillicons.dev'den (MIT, github.com/tandpfun/skill-icons) bir kez indirilip
birleştirilir; Assembly orada olmadığı için aynı tarzda elle çizilir. Sonuç repoda
durur: dış servis çökse bile README bozulmaz. Liste değişince yeniden çalıştır:

    python .github/scripts/icons.py
"""

import pathlib
import re
import urllib.request

# Sıra = görseldeki sıra. "asm" yerel çizim.
ICONS = ["c", "cpp", "asm", "linux", "bash", "py", "kali", "raspberrypi"]
LABELS = {"c": "C", "cpp": "C++", "asm": "Assembly", "linux": "Linux", "bash": "Bash",
          "py": "Python", "kali": "Kali Linux", "raspberrypi": "Raspberry Pi"}

UNIT, STEP = 256, 300      # skillicons: 256'lık kare, 44 birim boşluk
SIZE = 64                  # ekranda simge başına piksel (skillicons varsayılanı 48)

ASM = f"""<svg width="256" height="256" viewBox="0 0 256 256" fill="none" xmlns="http://www.w3.org/2000/svg">
<rect width="256" height="256" rx="60" fill="#242938"/>
<text x="128" y="150" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
      font-size="78" font-weight="700" fill="#7B8CDE">ASM</text>
<rect x="64" y="176" width="128" height="10" rx="5" fill="#7B8CDE" opacity="0.45"/>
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
    width = round(vb_w * SIZE / UNIT)
    label = ", ".join(LABELS[n] for n in ICONS)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="{width}" height="{SIZE}" viewBox="0 0 {vb_w} {UNIT}" role="img" aria-label="{label}">'
           + "".join(parts) + "</svg>\n")

    out = pathlib.Path("assets/ilgi.svg")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    print(f"yazıldı: {out} ({width}x{SIZE}px, {len(ICONS)} simge)")


if __name__ == "__main__":
    main()
