"""
Ortak el çizimi araçları — profildeki bütün görseller aynı "pastel boya" diliyle çizilir.

Titrek çizgiler, karalama dolgular, el yazısı. Her görsel üç farklı titremeyle çizilir ve
kareler sırayla, yavaşça gösterilir ("kaynayan çizgi" — elle çizilmiş animasyonlardaki gibi).
Hız CYCLE ile ayarlanır; FRAMES = 3
CYCLE = 2.4   # saniye: üç karenin bir turu (kare başına 0.8 sn)
Titreme sabit tohumlu: veri değişmedikçe dosya da değişmez.

Yazı: Gochi Hand (SIL OFL 1.1), görsele gömülü — dışarıdan hiçbir şey yüklenmez.
"""

import base64
import math
import pathlib
import random

ACCENT = "#3fb950"   # fosfor yeşili
PEN = "#8b949e"      # kurşun kalem: GitHub'ın açık ve koyu temada okunan grisi
SUN = "#d29922"      # ikinci boya: kehribar
SEED = 1907
FRAMES = 1   # 1 = durağan. Daha fazlası aynı resmi farklı titremelerle üst üste çizer (animasyon için).

_FONT = pathlib.Path(__file__).resolve().parent.parent / "fonts" / "GochiHand-latin.woff2"


def style() -> str:
    font = base64.b64encode(_FONT.read_bytes()).decode("ascii")
    return (f'@font-face{{font-family:GH;src:url(data:font/woff2;base64,{font}) format("woff2")}}'
            "text{font-family:GH,'Comic Sans MS','Chalkboard SE','Segoe Print',cursive}"
            "path{stroke-linecap:round;stroke-linejoin:round}" + _motion())


def _motion() -> str:
    """Kareleri sırayla gösteren CSS; hareket azaltma tercihinde yalnızca ilk kare görünür."""
    if FRAMES < 2:
        return ""
    delays = "".join(f".f{i}{{animation-delay:-{CYCLE * (FRAMES - i + 1) / FRAMES:.2f}s}}" for i in range(2, FRAMES + 1))
    return (f".f{{opacity:0;animation:boil {CYCLE}s step-end infinite}}{delays}"
            f"@keyframes boil{{0%{{opacity:1}}{100 / FRAMES:.2f}%{{opacity:0}}}}"
            "@media (prefers-reduced-motion:reduce){.f{animation:none}.f1{opacity:1}}")


def smooth(pts) -> str:
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for a, b in zip(pts[1:-1], pts[2:]):
        d += f"Q{a[0]:.1f} {a[1]:.1f} {(a[0] + b[0]) / 2:.1f} {(a[1] + b[1]) / 2:.1f}"
    return d + f"L{pts[-1][0]:.1f} {pts[-1][1]:.1f}"


class Pen:
    """Bir kare boyunca çizilenleri biriktirir; bütün titreme aynı rng'den gelir."""

    def __init__(self, rng: random.Random):
        self.rng = rng
        self.out: list[str] = []

    def raw(self, s: str) -> None:
        self.out.append(s)

    def path(self, d: str, color: str, w=2.0, op=1.0, fill="none") -> None:
        if d:
            self.out.append(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{w}" stroke-opacity="{op}"/>')

    def line(self, x1, y1, x2, y2, color, w=2.0, j=1.6, op=1.0) -> None:
        r = self.rng
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) // 26))
        self.path(smooth([(x1 + (x2 - x1) * i / n + r.uniform(-j, j), y1 + (y2 - y1) * i / n + r.uniform(-j, j))
                          for i in range(n + 1)]), color, w, op)

    def curve(self, pts, color, w=2.0) -> None:
        self.path(smooth(pts), color, w)

    def box(self, x, y, w, h, color, width=2.0, passes=2, op=1.0) -> None:
        """Dikdörtgen: kenarlar ayrı ayrı ve iki kez geçilir, köşeler hafif taşar."""
        for _ in range(passes):
            self.line(x - 2, y, x + w + 2, y, color, width, op=op)
            self.line(x + w, y - 2, x + w, y + h + 2, color, width, op=op)
            self.line(x + w + 2, y + h, x - 2, y + h, color, width, op=op)
            self.line(x, y + h + 2, x, y - 2, color, width, op=op)

    def blob(self, cx, cy, r, color, w=2.0, j=1.5, fill="none", fill_op=1.0) -> None:
        rng = self.rng
        start = rng.uniform(0, 6.28)
        pts = []
        for i in range(15):                   # tam turdan biraz fazla: uçlar üst üste biner
            a = start + i * 6.283 / 13
            rr = r + rng.uniform(-j, j)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        extra = f' fill-opacity="{fill_op}"' if fill != "none" else ""
        self.out.append(f'<path d="{smooth(pts)}" fill="{fill}"{extra} stroke="{color}" stroke-width="{w}"/>')

    def quad(self, x, y, s, color, op, j=1.3) -> None:
        """Dolu, köşeleri titrek küçük kare (takvim hücresi)."""
        r = self.rng
        pts = [(x + r.uniform(-j, j), y + r.uniform(-j, j)), (x + s + r.uniform(-j, j), y + r.uniform(-j, j)),
               (x + s + r.uniform(-j, j), y + s + r.uniform(-j, j)), (x + r.uniform(-j, j), y + s + r.uniform(-j, j))]
        d = "M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in pts) + "Z"
        self.out.append(f'<path d="{d}" fill="{color}" fill-opacity="{op}" stroke="{color}" '
                        f'stroke-opacity="{op}" stroke-width="1.6"/>')

    def scribble(self, x, y, w, h, color, width=4.0, step=15.0, op=0.6) -> None:
        """Aşağıdan yukarı zikzak karalama (dik şekiller için)."""
        r = self.rng
        pts, yy, left = [], y + h - 2, True
        while yy > y + 1:
            pts.append((x + 3 + r.uniform(-2.5, 2) if left else x + w - 3 + r.uniform(-2, 2.5), yy + r.uniform(-1, 1)))
            yy -= step / 2
            left = not left
        if len(pts) >= 2:
            self.path("M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in pts), color, width, op)

    def scribble_h(self, x, y, w, h, color, width=4.0, step=11.0, op=0.75) -> None:
        """Soldan sağa zikzak karalama (yatay çubuklar için)."""
        r = self.rng
        pts, xx, up = [], x + 1.5, True
        while xx < x + w - 1:
            pts.append((xx + r.uniform(-1, 1), y + 2.5 + r.uniform(-1, 1.5) if up else y + h - 2.5 + r.uniform(-1.5, 1)))
            xx += step / 2
            up = not up
        if len(pts) >= 2:
            self.path("M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in pts), color, width, op)
        else:   # çok dar dilim: tek dik çizgi
            self.line(x + w / 2, y + 2, x + w / 2, y + h - 2, color, max(2.0, min(w, width)), .6, op)

    def text(self, x, y, t, size, color, anchor="middle", tilt=3.0) -> None:
        self.out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                        f'transform="rotate({self.rng.uniform(-tilt, tilt):.1f} {x:.1f} {y:.1f})">{t}</text>')

    def svg(self) -> str:
        return "".join(self.out)


def wrap(width: int, height: int, draw, alt: str, viewbox: str | None = None, defs: str = "") -> str:
    """draw(pen, kare_no) her kare için bir kez çağrılır; kareler sırayla görünen katmanlar olur."""
    rng = random.Random(SEED)
    frames = []
    for i in range(1, FRAMES + 1):
        pen = Pen(rng)
        draw(pen, i)
        frames.append(f'<g class="f f{i}">{pen.svg()}</g>' if FRAMES > 1 else f'<g>{pen.svg()}</g>')
    vb = viewbox or f"0 0 {width} {height}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{vb}" '
            f'role="img" aria-label="{alt}">\n  <style>{style()}</style>\n  {defs}'
            + "\n  ".join(frames) + "\n</svg>\n")
