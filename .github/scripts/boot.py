"""
Profilin girişindeki semih-os açılış animasyonunu üretir: assets/boot.svg

Sitedeki konseptin aynısı: kernel satırları → systemd [ OK ] → ekran temizlenir →
"semih-os login: visitor" → "finger semih" → isim. ~5 sn, bir kez oynar ve isimde durur.

- Tamamen statik bir SVG; Action'a gerek yok, metin değişirse elle çalıştırılır:
      py .github/scripts/boot.py
- Animasyon saf CSS (GitHub <img> içindeki SVG'de çalışır, JS çalışmaz).
- Fontlar (Space Grotesk, IBM Plex Mono — OFL) base64 olarak gömülü; GitHub görsellerinde
  dış kaynak yüklenemez.
- Hareket istemeyenlerde (prefers-reduced-motion) doğrudan son kare görünür.
"""

import base64
import pathlib
from html import escape

ROOT = pathlib.Path(__file__).resolve().parents[2]
FONTS = ROOT / ".github" / "fonts"

W, H = 840, 312
BAR = 34                    # üst çubuk
X0, Y0, LH = 28, 66, 21     # metin başlangıcı ve satır aralığı
FS = 14                     # mono boyutu
CW = FS * 0.6               # Plex Mono karakter genişliği

BG, SURFACE, BORDER = "#0d0d10", "#131316", "#26262a"
TEXT, BODY, DIM = "#f2f2f0", "#a8a8b0", "#8a8a90"
ACCENT, GREEN = "#7b8cde", "#5aa579"

DMESG = [
    ("0.000000", "Linux version 6.8.0-semih-os (gcc 13.2.0) #1 SMP PREEMPT_DYNAMIC"),
    ("0.000000", "Command line: BOOT_IMAGE=/vmlinuz root=/dev/nvme0n1p2 ro quiet"),
    ("0.084213", "smpboot: CPU0: x86_64, 8 cores online"),
    ("0.316508", "NET: Registered PF_INET protocol family"),
    ("0.402117", "EXT4-fs (nvme0n1p2): mounted filesystem in read-only mode"),
]
UNITS = [
    "Started systemd-journald.service",
    "Started cryptography.service",
    "Started embedded-systems.service",
    "Started reverse-engineering.service",
    "Reached target multi-user.target",
]
BOOT_TIMES = [0.10, 0.22, 0.34, 0.50, 0.62, 0.85, 1.05, 1.25, 1.45, 1.70]
CLEAR = 2.2


def font(name: str) -> str:
    return base64.b64encode((FONTS / name).read_bytes()).decode()


def y(i: int) -> int:
    return Y0 + i * LH


def line(i: int, inner: str, delay: float, cls: str = "f") -> str:
    return (f'<text class="m {cls}" x="{X0}" y="{y(i)}" style="animation-delay:{delay:.2f}s" '
            f'xml:space="preserve">{inner}</text>')


def typed(text: str, start: float, step: float) -> tuple[str, float]:
    """Her karakter kendi anında belirir; tspan'lar yer kaplamaya devam eder (mono hizası bozulmaz)."""
    spans = "".join(f'<tspan class="t" style="animation-delay:{start + k * step:.2f}s">{escape(c)}</tspan>'
                    for k, c in enumerate(text))
    return spans, start + len(text) * step


def prompt() -> str:
    return (f'<tspan fill="{ACCENT}">visitor@semih-os</tspan><tspan fill="{DIM}">:</tspan>'
            f'<tspan fill="{ACCENT}">~</tspan><tspan fill="{GREEN}">$</tspan> ')


def build() -> str:
    out = []

    # --- 1. Açılış günlüğü (ekran temizlenince kaybolur)
    boot = []
    for i, (ts, msg) in enumerate(DMESG):
        boot.append(line(i, f'<tspan fill="{DIM}">[{ts:>12}]</tspan> {escape(msg)}', BOOT_TIMES[i]))
    for j, unit in enumerate(UNITS):
        i = len(DMESG) + j
        name = unit.split(" ", 1)
        boot.append(line(i, f'<tspan fill="{DIM}">[</tspan>  <tspan fill="{GREEN}">OK</tspan>  '
                            f'<tspan fill="{DIM}">]</tspan> {name[0]} <tspan fill="{TEXT}">{escape(name[1])}</tspan>.',
                         BOOT_TIMES[i]))
    out.append(f'<g id="boot">{"".join(boot)}</g>')

    # --- 2. Giriş
    t = CLEAR + 0.15
    user, t_end = typed("visitor", t + 0.25, 0.07)
    out.append(line(0, f'semih-os login: {user}', t))
    out.append(line(1, f'<tspan fill="{DIM}">Last login: just now on pts/0 from github.com</tspan>', t_end + 0.15))
    t = t_end + 0.3
    cmd, t_end = typed("finger semih", t + 0.2, 0.06)
    out.append(line(2, prompt() + cmd, t))

    # --- 3. Çıktı: isim ve kimlik (son kare bu)
    t = t_end + 0.25
    out.append(f'<text class="name f r" x="{X0 - 2}" y="{y(2) + 66}" style="animation-delay:{t:.2f}s">Semih Türker</text>')
    out.append(f'<text class="sub f r" x="{X0}" y="{y(2) + 100}" style="animation-delay:{t + 0.15:.2f}s">'
               f'Computer engineering student · cyber security &amp; systems programming</text>')
    out.append(f'<text class="m f" x="{X0}" y="{y(2) + 130}" style="animation-delay:{t + 0.3:.2f}s">'
               f'<tspan fill="{DIM}">Plan:</tspan> cryptography · embedded systems · reverse engineering</text>')
    py_ = y(2) + 176
    out.append(f'<text class="m f" x="{X0}" y="{py_}" style="animation-delay:{t + 0.5:.2f}s">{prompt()}</text>')
    out.append(f'<rect class="cur" x="{X0 + 20 * CW:.1f}" y="{py_ - 13}" width="{CW:.1f}" height="17" fill="{ACCENT}" '
               f'style="animation-delay:{t + 0.5:.2f}s,{t + 0.5:.2f}s"/>')

    style = f"""
@font-face{{font-family:SG;src:url(data:font/woff2;base64,{font("SpaceGrotesk-latin.woff2")}) format("woff2");font-weight:300 700}}
@font-face{{font-family:PM;src:url(data:font/woff2;base64,{font("IBMPlexMono-400-latin.woff2")}) format("woff2")}}
.m{{font:{FS}px PM,ui-monospace,Consolas,monospace;fill:{BODY}}}
.name{{font:700 52px SG,'Segoe UI',system-ui,sans-serif;fill:{TEXT};letter-spacing:-.02em}}
.sub{{font:400 18px SG,'Segoe UI',system-ui,sans-serif;fill:{BODY}}}
.bar{{font:12px PM,ui-monospace,Consolas,monospace;fill:{DIM}}}
.f{{animation:fade .3s ease-out both}}
.r{{animation-name:rise}}
.t{{animation:show .01s linear both}}
.cur{{animation:show .01s linear both,blink 1.06s step-end infinite}}
#boot{{opacity:0;animation:boot {CLEAR}s linear both}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes rise{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
@keyframes show{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes blink{{50%{{opacity:0}}}}
@keyframes boot{{0%,95%{{opacity:1}}100%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""
    alt = ("semih-os boots; visitor logs in and runs finger semih: Semih Türker, computer engineering student, "
           "cyber security and systems programming")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{alt}">
<style>{style}</style>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>
<path d="M.5 {BAR}V10.5a10 10 0 0 1 10-10h{W - 21}a10 10 0 0 1 10 10V{BAR}z" fill="{SURFACE}"/>
<line x1="0" y1="{BAR}" x2="{W}" y2="{BAR}" stroke="{BORDER}"/>
<text class="bar" x="{W / 2}" y="{BAR / 2 + 4}" text-anchor="middle">visitor@semih-os: ~</text>
{chr(10).join(out)}
</svg>
"""


if __name__ == "__main__":
    svg = build()
    path = ROOT / "assets" / "boot.svg"
    path.write_text(svg, encoding="utf-8")
    print(f"{path.relative_to(ROOT)}  {len(svg) // 1024} KB")
