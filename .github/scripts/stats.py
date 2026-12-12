"""
Profil README'sindeki commit takvimini günceller — son 6 ay, gün gün (etiketler İngilizce).

Not: GitHub'ın takvimi commit'in yanında PR/issue gibi katkıları da sayar; bu hesapta
neredeyse hepsi commit olduğu için görselde "commits" yazar.

Üretir:   assets/stats.svg  (7 satır x 26 hafta; her gün bir kare)
          assets/card.svg   (istatistik kartı: PR, repo, seri, aktif gün + toplam halkası)
          assets/langs.svg  (herkese açık repolardaki dil dağılımı çubuğu)
          assets/doodle.svg (el çizimi: haftanın hangi günü kaç commit — pastel boya tarzı)
Günceller: README.md içindeki <!-- stats/card/langs/doodle:... --> blokları
           (görselin alt metni sayıları taşır — ekran okuyucu da duyar).

Veri: GitHub'ın kendi katkı takvimi (GraphQL). Renk kademesi de GitHub'ın
hesapladığı yoğunluk seviyesinden (contributionLevel) gelir, yani profildeki
yeşil takvimle aynı ölçü. Özel repolardaki katkılar, profil ayarlarında
"Private contributions" açıksa SAYI olarak dahildir — repo adı, commit mesajı
vb. hiçbir şey çekilmez ve hiçbir yere yazılmaz.

Dosyalar yalnızca içerik değiştiyse yeniden yazılır; Action her gün boş commit atmaz.
"""

import datetime as dt
import hashlib
import base64
import json
import math
import os
import pathlib
import random
import re
import subprocess

LOGIN = os.environ.get("LOGIN", "semihturker0")
WEEKS = 26

ACCENT = "#3fb950"   # fosfor yeşili
MUTED = "#8b949e"    # GitHub'ın açık ve koyu temada okunan gri tonu
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

CELL, GAP = 18, 4
LEFT, TOP = 40, 58   # gün adları için sol boşluk; başlık + ay adları için üst boşluk

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def noun(total: int) -> str:
    return "commit" if total == 1 else "commits"


def cell_style(level: int) -> str:
    if level == 0:
        return f'fill="{MUTED}" fill-opacity="0.16"'
    return f'fill="{ACCENT}" fill-opacity="{(0.35, 0.55, 0.78, 1.0)[level - 1]}"'


def fetch_days() -> list[dict]:
    now = dt.datetime.now(dt.timezone.utc)
    start = (now - dt.timedelta(weeks=WEEKS)).replace(hour=0, minute=0, second=0, microsecond=0)
    query = """
    query($u: String!, $a: DateTime!, $b: DateTime!) {
      user(login: $u) {
        contributionsCollection(from: $a, to: $b) {
          contributionCalendar {
            weeks { contributionDays { date contributionCount contributionLevel } }
          }
        }
      }
    }
    """
    raw = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={query}", "-f", f"u={LOGIN}",
         "-f", f"a={start.isoformat()}", "-f", f"b={now.isoformat()}"],
        capture_output=True, text=True, check=True,
    ).stdout
    weeks = json.loads(raw)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [
        {"date": dt.date.fromisoformat(d["date"]), "count": d["contributionCount"],
         "level": LEVELS.get(d["contributionLevel"], 0)}
        for w in weeks for d in w["contributionDays"]
    ]


def build_svg(days: list[dict]) -> str:
    days = sorted(days, key=lambda d: d["date"])
    first = days[0]["date"]
    sunday = first - dt.timedelta(days=(first.weekday() + 1) % 7)   # GitHub haftası pazar başlar
    cols = (days[-1]["date"] - sunday).days // 7 + 1

    width = LEFT + cols * (CELL + GAP) - GAP
    grid_h = 7 * (CELL + GAP) - GAP
    height = TOP + grid_h + 34
    total = sum(d["count"] for d in days)
    out = []

    out.append(f'<text x="{LEFT}" y="20" font-family="{FONT}" font-size="20" fill="{MUTED}">'
               f'<tspan fill="{ACCENT}" font-weight="700">{total}</tspan> {noun(total)} · last 6 months</text>')

    # Ay adları: ayın ilk görüldüğü sütunun üstünde. İlk sütun yalnızca bir haftalıksa
    # (ay hemen değişiyorsa) etiket sıkışmasın diye yazılmaz.
    last_month = None
    for c in range(cols):
        month = (sunday + dt.timedelta(weeks=c)).month
        if month != last_month:
            squeezed = c == 0 and (sunday + dt.timedelta(weeks=1)).month != month
            if c < cols - 2 and not squeezed:
                out.append(f'<text x="{LEFT + c * (CELL + GAP)}" y="{TOP - 10}" font-family="{FONT}" '
                           f'font-size="13" fill="{MUTED}">{MONTHS[month - 1]}</text>')
            last_month = month

    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="0" y="{TOP + row * (CELL + GAP) + CELL - 4}" font-family="{FONT}" '
                   f'font-size="12" fill="{MUTED}">{name}</text>')

    for d in days:
        col = (d["date"] - sunday).days // 7
        row = (d["date"].weekday() + 1) % 7
        out.append(f'<rect x="{LEFT + col * (CELL + GAP)}" y="{TOP + row * (CELL + GAP)}" width="{CELL}" '
                   f'height="{CELL}" rx="3" {cell_style(d["level"])}/>')

    # Gösterge: less ▢▢▢▢▢ more (sağ alt)
    ly = TOP + grid_h + 14
    lx = width - 5 * (CELL + GAP) + GAP - 34
    out.append(f'<text x="{lx - 8}" y="{ly + CELL - 4}" text-anchor="end" font-family="{FONT}" '
               f'font-size="12" fill="{MUTED}">less</text>')
    for i in range(5):
        out.append(f'<rect x="{lx + i * (CELL + GAP)}" y="{ly}" width="{CELL}" height="{CELL}" rx="3" '
                   f'{cell_style(i)}/>')
    out.append(f'<text x="{lx + 5 * (CELL + GAP) + 4}" y="{ly + CELL - 4}" font-family="{FONT}" '
               f'font-size="12" fill="{MUTED}">more</text>')

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{total} {noun(total)} in the last 6 months">\n  '
            + "\n  ".join(out) + "\n</svg>\n")


# --- İstatistik kartı (son 12 ay, yalnızca herkese açık sayılar) -------------------------
# Action'daki GITHUB_TOKEN başka repoları göremez; yerelde de aynı sonuç çıksın diye
# özel repo/PR sayılmaz. Takvim toplamı ise profilde herkesin gördüğü sayıdır.

CARD_W, CARD_H = LEFT + 27 * (CELL + GAP) - GAP, 184

ICONS = {
    "pr": '<circle cx="4" cy="3.5" r="2"/><circle cx="4" cy="12.5" r="2"/><path d="M4 5.5v5"/>'
          '<circle cx="12" cy="12.5" r="2"/><path d="M12 10.5V6a2 2 0 0 0-2-2H7.5M9 2.5 7.5 4 9 5.5"/>',
    "repo": '<path d="M3 11.5V3.5a1 1 0 0 1 1-1h8.5V13H4.5A1.5 1.5 0 0 1 3 11.5a1.5 1.5 0 0 1 1.5-1.5h8"/>',
    "branch": '<circle cx="4" cy="3.5" r="2"/><circle cx="4" cy="12.5" r="2"/><circle cx="12" cy="5" r="2"/>'
              '<path d="M4 5.5v5M12 7c0 3.5-8 2-8 3.5"/>',
    "bolt": '<path d="M9 1.5 3.5 9H8l-1 5.5L12.5 7H8z"/>',
    "cal": '<rect x="2.5" y="3.5" width="11" height="10" rx="1.5"/><path d="M2.5 6.5h11M5.5 2v3M10.5 2v3"/>',
}


def fetch_profile() -> dict:
    query = """
    query($u: String!) {
      user(login: $u) {
        pullRequests { totalCount }
        repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) { totalCount }
        repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE], privacy: PUBLIC) { totalCount }
        contributionsCollection {
          contributionCalendar { totalContributions weeks { contributionDays { contributionCount weekday } } }
        }
      }
    }
    """
    raw = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}", "-f", f"u={LOGIN}"],
                         capture_output=True, text=True, check=True).stdout
    u = json.loads(raw)["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    counts = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
    by_day = [0] * 7   # GitHub: 0 = pazar
    for w in cal["weeks"]:
        for d in w["contributionDays"]:
            by_day[d["weekday"]] += d["contributionCount"]
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    return {
        "total": cal["totalContributions"],
        "prs": u["pullRequests"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "contributed": u["repositoriesContributedTo"]["totalCount"],
        "streak": best,
        "active": sum(1 for c in counts if c),
        "weekdays": by_day[1:] + by_day[:1],   # pazartesi .. pazar
    }


def build_card(p: dict) -> tuple[str, str]:
    days = lambda n: f"{n} day" if n == 1 else f"{n} days"
    rows = [
        ("pr", "Pull requests", str(p["prs"])),
        ("repo", "Public repositories", str(p["repos"])),
        ("branch", "Contributed to", str(p["contributed"])),
        ("bolt", "Longest streak", days(p["streak"])),
        ("cal", "Active days", str(p["active"])),
    ]
    out = [f'<rect x=".5" y=".5" width="{CARD_W - 1}" height="{CARD_H - 1}" rx="8" fill="none" '
           f'stroke="{MUTED}" stroke-opacity=".35"/>',
           f'<text x="24" y="36" font-family="{FONT}" font-size="17" font-weight="700" fill="{ACCENT}">'
           f'GitHub stats <tspan fill="{MUTED}" font-weight="400">· last 12 months</tspan></text>']
    for i, (icon, label, value) in enumerate(rows):
        ry = 70 + i * 24
        out.append(f'<g transform="translate(24 {ry - 12})" fill="none" stroke="{MUTED}" stroke-width="1.4" '
                   f'stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>')
        out.append(f'<text x="50" y="{ry}" font-family="{FONT}" font-size="14" fill="{MUTED}">{label}</text>')
        out.append(f'<text x="262" y="{ry}" font-family="{FONT}" font-size="14" font-weight="700" '
                   f'fill="{ACCENT}">{value}</text>')

    # Halka: uydurma bir not yerine toplam commit; açılışta bir kez çizilir.
    cx, cy, r = CARD_W - 120, 104, 52
    circ = 2 * 3.14159265 * r
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{MUTED}" stroke-opacity=".16" stroke-width="9"/>')
    out.append(f'<circle class="ring" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ACCENT}" stroke-width="9" '
               f'stroke-linecap="round" stroke-dasharray="{circ:.1f}" transform="rotate(-90 {cx} {cy})"/>')
    out.append(f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-family="{FONT}" font-size="30" '
               f'font-weight="700" fill="{ACCENT}">{p["total"]}</text>')
    out.append(f'<text x="{cx}" y="{cy + 26}" text-anchor="middle" font-family="{FONT}" font-size="12" '
               f'fill="{MUTED}">{noun(p["total"])}</text>')

    style = (f'.ring{{stroke-dashoffset:0;animation:draw 1.4s cubic-bezier(.3,.7,.3,1) .2s both}}'
             f'@keyframes draw{{from{{stroke-dashoffset:{circ:.1f}}}}}'
             f'@media (prefers-reduced-motion:reduce){{.ring{{animation:none}}}}')
    alt = (f'{p["total"]} {noun(p["total"])} in the last 12 months; {p["prs"]} pull requests; '
           f'{p["repos"]} public repositories; contributed to {p["contributed"]}; '
           f'longest streak {days(p["streak"])}; {p["active"]} active days')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" '
            f'viewBox="0 0 {CARD_W} {CARD_H}" role="img" aria-label="{alt}">\n  <style>{style}</style>\n  '
            + "\n  ".join(out) + "\n</svg>\n"), alt


# --- Dil dağılımı (herkese açık, fork olmayan repolar; bayt oranı) ------------------------

LANG_H = 96
LANG_TOP = 4   # en büyük 4 dil ayrı, gerisi "Other"


def fetch_langs() -> list[tuple[str, str, int]]:
    query = """
    query($u: String!) {
      user(login: $u) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          nodes { languages(first: 20) { edges { size node { name color } } } }
        }
      }
    }
    """
    raw = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}", "-f", f"u={LOGIN}"],
                         capture_output=True, text=True, check=True).stdout
    sizes: dict[str, int] = {}
    colors: dict[str, str] = {}
    for repo in json.loads(raw)["data"]["user"]["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            sizes[name] = sizes.get(name, 0) + e["size"]
            colors[name] = e["node"]["color"] or MUTED
    ranked = sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0]))
    out = [(n, colors[n], b) for n, b in ranked[:LANG_TOP]]
    rest = sum(b for _, b in ranked[LANG_TOP:])
    if rest:
        out.append(("Other", MUTED, rest))
    return out


def build_langs(langs: list[tuple[str, str, int]]) -> tuple[str, str]:
    total = sum(b for _, _, b in langs) or 1
    pct = lambda b: f"{100 * b / total:.1f}%"
    x0, bw, by, bh = 24, CARD_W - 48, 44, 10
    out = [f'<rect x=".5" y=".5" width="{CARD_W - 1}" height="{LANG_H - 1}" rx="8" fill="none" '
           f'stroke="{MUTED}" stroke-opacity=".35"/>',
           f'<text x="24" y="28" font-family="{FONT}" font-size="15" font-weight="700" fill="{ACCENT}">'
           f'Languages <tspan fill="{MUTED}" font-weight="400">· public repositories</tspan></text>',
           f'<clipPath id="bar"><rect x="{x0}" y="{by}" width="{bw}" height="{bh}" rx="{bh / 2}"/></clipPath>',
           f'<rect x="{x0}" y="{by}" width="{bw}" height="{bh}" rx="{bh / 2}" fill="{MUTED}" fill-opacity=".16"/>']
    x = float(x0)
    segs = []
    for name, color, b in langs:
        w = bw * b / total
        segs.append(f'<rect x="{x:.1f}" y="{by}" width="{max(w - 2, 1):.1f}" height="{bh}" fill="{color}"/>')
        x += w
    out.append(f'<g clip-path="url(#bar)">{"".join(segs)}</g>')
    lx = x0
    for name, color, b in langs:
        label = f"{name} {pct(b)}"
        out.append(f'<circle cx="{lx + 5}" cy="{by + 30}" r="5" fill="{color}"/>')
        out.append(f'<text x="{lx + 16}" y="{by + 34.5}" font-family="{FONT}" font-size="13" fill="{MUTED}">'
                   f'{name} <tspan fill="{ACCENT}" font-weight="700">{pct(b)}</tspan></text>')
        lx += 16 + len(label) * 7.9 + 22
    alt = "Languages in public repositories: " + ", ".join(f"{n} {pct(b)}" for n, _, b in langs)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{LANG_H}" '
            f'viewBox="0 0 {CARD_W} {LANG_H}" role="img" aria-label="{alt}">\n  '
            + "\n  ".join(out) + "\n</svg>\n"), alt


# --- El çizimi grafik: haftanın günlerine göre commit ------------------------------------
# Pastel boyayla çizilmiş gibi: titrek çizgiler, karalama dolgu, gülen güneş. Aynı resim
# üç farklı titremeyle çizilir ve sırayla gösterilir ("kaynayan çizgi" — elle çizilmiş
# animasyonlardaki gibi). Titreme sabit tohumlu: veri değişmedikçe dosya değişmez.
# Yazı: Gochi Hand (SIL OFL 1.1), görsele gömülü — dışarıdan hiçbir şey yüklenmez.

DOODLE_W, DOODLE_H = CARD_W, 310
SUN = "#d29922"
PEN = MUTED
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
HAND_FONT = pathlib.Path(__file__).resolve().parent.parent / "fonts" / "GochiHand-latin.woff2"


def _smooth(pts: list[tuple[float, float]]) -> str:
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for a, b in zip(pts[1:-1], pts[2:]):
        d += f"Q{a[0]:.1f} {a[1]:.1f} {(a[0] + b[0]) / 2:.1f} {(a[1] + b[1]) / 2:.1f}"
    return d + f"L{pts[-1][0]:.1f} {pts[-1][1]:.1f}"


def _line(rng, x1, y1, x2, y2, j=1.6) -> str:
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) // 26))
    return _smooth([(x1 + (x2 - x1) * i / n + rng.uniform(-j, j), y1 + (y2 - y1) * i / n + rng.uniform(-j, j))
                    for i in range(n + 1)])


def _blob(rng, cx, cy, r, j=1.5) -> str:
    start = rng.uniform(0, 6.28)
    pts = []
    for i in range(15):                       # tam turdan biraz fazla: uçlar üst üste biner
        a = start + i * 6.283 / 13
        rr = r + rng.uniform(-j, j)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return _smooth(pts)


def _scribble(rng, x, y, w, h, step=15.0) -> str:
    pts, yy, left = [], y + h - 2, True
    while yy > y + 1:
        pts.append((x + 3 + rng.uniform(-2.5, 2) if left else x + w - 3 + rng.uniform(-2, 2.5), yy + rng.uniform(-1, 1)))
        yy -= step / 2
        left = not left
    if len(pts) < 2:
        return ""
    return "M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in pts)


def _doodle_frame(rng, counts: list[int]) -> str:
    stroke = lambda d, color, w=2.0, op=1.0: (f'<path d="{d}" stroke="{color}" stroke-width="{w}" '
                                              f'stroke-opacity="{op}"/>') if d else ""
    text = lambda x, y, t, size, color, anchor="middle": (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
        f'transform="rotate({rng.uniform(-3, 3):.1f} {x:.1f} {y:.1f})">{t}</text>')
    o = []
    x0, x1, base, top = 62, DOODLE_W - 44, 248, 126
    peak = max(max(counts), 1)
    best = counts.index(max(counts))

    # başlık + altı çizili
    o.append(text(40, 44, "which days do i commit?", 30, ACCENT, "start"))
    o.append(stroke(_line(rng, 40, 56, 318, 54, 2.0), ACCENT, 3, .7))

    # gülen güneş
    sx, sy, sr = DOODLE_W - 72, 52, 20
    o.append(stroke(_scribble(rng, sx - sr + 4, sy - sr + 5, 2 * sr - 8, 2 * sr - 9, 11), SUN, 3.5, .5))
    o.append(stroke(_blob(rng, sx, sy, sr), SUN, 2.4))
    for i in range(9):
        a = i * 6.283 / 9 + rng.uniform(-.08, .08)
        o.append(stroke(_line(rng, sx + (sr + 7) * math.cos(a), sy + (sr + 7) * math.sin(a),
                              sx + (sr + 17) * math.cos(a), sy + (sr + 17) * math.sin(a), 1.0), SUN, 2.4))
    o.append(f'<circle cx="{sx - 7}" cy="{sy - 5}" r="2" fill="{SUN}"/><circle cx="{sx + 7}" cy="{sy - 5}" r="2" fill="{SUN}"/>')
    o.append(stroke(_smooth([(sx - 9 + rng.uniform(-1, 1), sy + 4), (sx, sy + 12 + rng.uniform(-1, 1)),
                             (sx + 9 + rng.uniform(-1, 1), sy + 4)]), SUN, 2.2))

    # eksenler (kurşun kalem)
    o.append(stroke(_line(rng, x0, top - 22, x0, base + 3), PEN, 2.2))
    o.append(stroke(_line(rng, x0 - 4, base, x1 + 6, base), PEN, 2.2))

    slot = (x1 - x0 - 16) / 7
    bw = slot * .6
    for i, c in enumerate(counts):
        bx = x0 + 16 + i * slot + (slot - bw) / 2
        h = (base - top) * c / peak
        cx = bx + bw / 2
        if c:
            h = max(h, 6)
            o.append(stroke(_scribble(rng, bx, base - h, bw, h), ACCENT, 4, .6))
            for _ in range(2):   # kenar iki kez geçilir: elle çizilmiş gibi
                o.append(stroke(_line(rng, bx, base, bx + rng.uniform(-1, 1), base - h), ACCENT))
                o.append(stroke(_line(rng, bx - 2, base - h, bx + bw + 2, base - h), ACCENT))
                o.append(stroke(_line(rng, bx + bw, base - h, bx + bw + rng.uniform(-1, 1), base), ACCENT))
            o.append(text(cx, base - h - 9, str(c), 21, ACCENT))
        else:
            o.append(text(cx + 4, base - 12, "z z z", 17, PEN))
        o.append(text(cx, base + 26, DAYS[i], 21, PEN))

    # en yoğun güne ok: yazı çubuğun yanında, ok çubuğun üst köşesine iner
    if max(counts):
        bx = x0 + 16 + best * slot + slot / 2
        bt = base - max((base - top) * counts[best] / peak, 6)
        side = -1 if best >= 4 else 1          # yazı grafiğin içinde kalsın
        tx, ex, ey = bx + side * 50, bx + side * (bw / 2 + 7), bt + 16
        o.append(text(tx, bt - 16, "best day!", 21, SUN, "start" if side > 0 else "end"))
        o.append(stroke(_smooth([(tx + side * 34, bt - 8), (tx + side * 30 + rng.uniform(-2, 2), bt + 12), (ex, ey)]), SUN, 2.2))
        o.append(stroke(_line(rng, ex, ey, ex + side * 10, ey - 6, .8), SUN, 2.2))
        o.append(stroke(_line(rng, ex, ey, ex + side * 9, ey + 6, .8), SUN, 2.2))
    return "".join(o)


def build_doodle(counts: list[int]) -> tuple[str, str]:
    rng = random.Random(1907)
    font = base64.b64encode(HAND_FONT.read_bytes()).decode("ascii")
    frames = "\n  ".join(f'<g class="f f{i}">{_doodle_frame(rng, counts)}</g>' for i in (1, 2, 3))
    style = (f'@font-face{{font-family:GH;src:url(data:font/woff2;base64,{font}) format("woff2")}}'
             "text{font-family:GH,'Comic Sans MS','Chalkboard SE','Segoe Print',cursive}"
             "path{fill:none;stroke-linecap:round;stroke-linejoin:round}"
             ".f{opacity:0;animation:boil .9s step-end infinite}.f2{animation-delay:-.6s}.f3{animation-delay:-.3s}"
             "@keyframes boil{0%{opacity:1}33.33%{opacity:0}}"
             "@media (prefers-reduced-motion:reduce){.f{animation:none}.f1{opacity:1}}")
    alt = "Hand-drawn chart of commits by weekday, last 12 months: " + ", ".join(
        f"{d} {c}" for d, c in zip(DAYS, counts))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{DOODLE_W}" height="{DOODLE_H}" '
            f'viewBox="0 0 {DOODLE_W} {DOODLE_H}" role="img" aria-label="{alt}">\n  <style>{style}</style>\n  '
            + frames + "\n</svg>\n"), alt


def write_if_changed(path: pathlib.Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def main() -> None:
    days = fetch_days()
    total = sum(d["count"] for d in days)

    svg = build_svg(days)
    svg_changed = write_if_changed(pathlib.Path("assets/stats.svg"), svg)
    # Önbellek kırıcı: adres görselin içeriğiyle değişir. GitHub README görsellerini
    # adrese göre önbelleğe alıyor; aynı adreste eski kopya günlerce görünebiliyordu.
    version = hashlib.sha1(svg.encode("utf-8")).hexdigest()[:8]

    readme = pathlib.Path("README.md")
    text = readme.read_text(encoding="utf-8")
    block = (
        "<!-- stats:start -->\n"
        f'<img src="assets/stats.svg?v={version}" alt="{total} {noun(total)} in the last 6 months">\n'
        "<!-- stats:end -->"
    )
    updated = re.sub(r"<!-- stats:start -->.*?<!-- stats:end -->", block, text, count=1, flags=re.S)

    profile = fetch_profile()
    changed = {}
    for name, (image, alt) in (("card", build_card(profile)),
                               ("langs", build_langs(fetch_langs())),
                               ("doodle", build_doodle(profile["weekdays"]))):
        changed[name] = write_if_changed(pathlib.Path(f"assets/{name}.svg"), image)
        v = hashlib.sha1(image.encode("utf-8")).hexdigest()[:8]
        block = f'<!-- {name}:start -->\n<img src="assets/{name}.svg?v={v}" alt="{alt}">\n<!-- {name}:end -->'
        updated = re.sub(rf"<!-- {name}:start -->.*?<!-- {name}:end -->", lambda _: block,
                         updated, count=1, flags=re.S)
    readme_changed = write_if_changed(readme, updated)

    print(f"{total} {noun(total)} | svg {'güncellendi' if svg_changed else 'aynı'} | "
          + " | ".join(f"{n} {'güncellendi' if c else 'aynı'}" for n, c in changed.items())
          + f" | README {'güncellendi' if readme_changed else 'aynı'}")


if __name__ == "__main__":
    main()
