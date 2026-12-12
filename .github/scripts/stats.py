"""
Profil README'sindeki görselleri günceller — hepsi el çizimi tarzında (bkz. sketch.py).

Üretir:   assets/numbers.svg    (istatistik kartı: PR, repo, seri, aktif gün + toplam, son 12 ay)
          assets/languages.svg  (herkese açık repolardaki dil dağılımı çubuğu)
          assets/calendar.svg   (commit takvimi: 7 satır x 26 hafta, her gün bir kare)
          assets/weekdays.svg   (haftanın hangi günü kaç commit)
Günceller: README.md içindeki <!-- ad:start --> ... <!-- ad:end --> blokları
           (görselin alt metni sayıları taşır — ekran okuyucu da duyar).

Not: GitHub'ın takvimi commit'in yanında PR/issue gibi katkıları da sayar; bu hesapta
neredeyse hepsi commit olduğu için görselde "commits" yazar.

Veri: GitHub'ın kendi katkı takvimi (GraphQL), yerleşik GITHUB_TOKEN ile; dış servis yok.
Renk kademesi GitHub'ın hesapladığı yoğunluk seviyesinden (contributionLevel) gelir, yani
profildeki yeşil takvimle aynı ölçü. Özel repolardaki katkılar, profil ayarlarında
"Private contributions" açıksa SAYI olarak dahildir — repo adı, commit mesajı vb. hiçbir
şey çekilmez ve hiçbir yere yazılmaz. Kart ve dil çubuğu yalnızca herkese açık repoları sayar.

Dosyalar yalnızca içerik değiştiyse yeniden yazılır; Action her gün boş commit atmaz.
"""

import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess

from sketch import ACCENT, PEN, SUN, wrap

LOGIN = os.environ.get("LOGIN", "semihturker0")
WEEKS = 26

CELL, GAP = 18, 4
LEFT, TOP = 40, 64   # gün adları için sol boşluk; başlık + ay adları için üst boşluk
WIDTH = LEFT + 27 * (CELL + GAP) - GAP   # bütün görseller aynı genişlikte

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
LEVEL_OP = (0.16, 0.35, 0.55, 0.78, 1.0)


def title(pen, x: float, y: float, head: str, tail: str) -> None:
    """Başlık: vurgulu baş + kurşun kalem devamı, tek satırda (genişlik tahmini gerekmesin)."""
    pen.raw(f'<text x="{x}" y="{y}" font-size="27" fill="{ACCENT}" '
            f'transform="rotate({pen.rng.uniform(-1.5, 1.5):.1f} {x} {y})">{head} '
            f'<tspan font-size="22" fill="{PEN}">· {tail}</tspan></text>')


def noun(total: int) -> str:
    return "commit" if total == 1 else "commits"


def gql(query: str, **variables: str) -> dict:
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, v in variables.items():
        args += ["-f", f"{k}={v}"]
    return json.loads(subprocess.run(args, capture_output=True, text=True, check=True).stdout)["data"]


# --- Veri -------------------------------------------------------------------------------

def fetch_days() -> list[dict]:
    now = dt.datetime.now(dt.timezone.utc)
    start = (now - dt.timedelta(weeks=WEEKS)).replace(hour=0, minute=0, second=0, microsecond=0)
    data = gql("""
    query($u: String!, $a: DateTime!, $b: DateTime!) {
      user(login: $u) {
        contributionsCollection(from: $a, to: $b) {
          contributionCalendar {
            weeks { contributionDays { date contributionCount contributionLevel } }
          }
        }
      }
    }
    """, u=LOGIN, a=start.isoformat(), b=now.isoformat())
    weeks = data["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [
        {"date": dt.date.fromisoformat(d["date"]), "count": d["contributionCount"],
         "level": LEVELS.get(d["contributionLevel"], 0)}
        for w in weeks for d in w["contributionDays"]
    ]


def fetch_profile() -> dict:
    """Son 12 ay. Action'daki GITHUB_TOKEN başka repoları göremez; yerelde de aynı sonuç
    çıksın diye özel repo/PR sayılmaz. Takvim toplamı profilde herkesin gördüğü sayıdır."""
    u = gql("""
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
    """, u=LOGIN)["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    counts = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    by_day = [0] * 7   # GitHub: 0 = pazar
    for w in cal["weeks"]:
        for d in w["contributionDays"]:
            by_day[d["weekday"]] += d["contributionCount"]
    return {
        "total": cal["totalContributions"],
        "prs": u["pullRequests"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "contributed": u["repositoriesContributedTo"]["totalCount"],
        "streak": best,
        "active": sum(1 for c in counts if c),
        "weekdays": by_day[1:] + by_day[:1],   # pazartesi .. pazar
    }


LANG_TOP = 4   # en büyük 4 dil ayrı, gerisi "other"


def fetch_langs() -> list[tuple[str, str, int]]:
    """Herkese açık, fork olmayan repolardaki diller: (ad, renk, bayt)."""
    data = gql("""
    query($u: String!) {
      user(login: $u) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          nodes { languages(first: 20) { edges { size node { name color } } } }
        }
      }
    }
    """, u=LOGIN)
    sizes: dict[str, int] = {}
    colors: dict[str, str] = {}
    for repo in data["user"]["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            sizes[name] = sizes.get(name, 0) + e["size"]
            colors[name] = e["node"]["color"] or PEN
    ranked = sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0]))
    out = [(n, colors[n], b) for n, b in ranked[:LANG_TOP]]
    rest = sum(b for _, b in ranked[LANG_TOP:])
    if rest:
        out.append(("other", PEN, rest))
    return out


# --- İstatistik kartı -------------------------------------------------------------------

CARD_H = 204

ICONS = {
    "pr": '<circle cx="4" cy="3.5" r="2"/><circle cx="4" cy="12.5" r="2"/><path d="M4 5.5v5"/>'
          '<circle cx="12" cy="12.5" r="2"/><path d="M12 10.5V6a2 2 0 0 0-2-2H7.5M9 2.5 7.5 4 9 5.5"/>',
    "repo": '<path d="M3 11.5V3.5a1 1 0 0 1 1-1h8.5V13H4.5A1.5 1.5 0 0 1 3 11.5a1.5 1.5 0 0 1 1.5-1.5h8"/>',
    "branch": '<circle cx="4" cy="3.5" r="2"/><circle cx="4" cy="12.5" r="2"/><circle cx="12" cy="5" r="2"/>'
              '<path d="M4 5.5v5M12 7c0 3.5-8 2-8 3.5"/>',
    "bolt": '<path d="M9 1.5 3.5 9H8l-1 5.5L12.5 7H8z"/>',
    "cal": '<rect x="2.5" y="3.5" width="11" height="10" rx="1.5"/><path d="M2.5 6.5h11M5.5 2v3M10.5 2v3"/>',
}


def build_card(p: dict) -> tuple[str, str]:
    days = lambda n: f"{n} day" if n == 1 else f"{n} days"
    rows = [
        ("pr", "pull requests", str(p["prs"])),
        ("repo", "public repositories", str(p["repos"])),
        ("branch", "contributed to", str(p["contributed"])),
        ("bolt", "longest streak", days(p["streak"])),
        ("cal", "active days", str(p["active"])),
    ]

    def draw(pen, _frame):
        r = pen.rng
        pen.box(5, 5, WIDTH - 10, CARD_H - 10, PEN, 1.8, op=.7)
        title(pen, 28, 44, "github stats", "last 12 months")
        pen.line(28, 54, 150, 53, ACCENT, 2.6, 1.6, .7)
        for i, (icon, label, value) in enumerate(rows):
            ry = 86 + i * 24
            pen.raw(f'<g transform="translate({26 + r.uniform(-.8, .8):.1f} {ry - 13 + r.uniform(-.8, .8):.1f}) '
                    f'rotate({r.uniform(-5, 5):.1f} 8 8)" fill="none" stroke="{PEN}" stroke-width="1.5" '
                    f'stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>')
            pen.text(52, ry, label, 20, PEN, "start", 1.5)
            pen.text(266, ry, value, 21, ACCENT, "start", 1.5)

        # toplam: pastel boyayla iki kez dönülmüş halka + etrafında birkaç kıvılcım
        cx, cy, rad = WIDTH - 118, 106, 52
        pen.blob(cx, cy, rad, ACCENT, 5, 2.2)
        pen.blob(cx, cy, rad - 1, ACCENT, 3, 2.6)
        for a in (-0.9, -0.55, -0.2):
            pen.line(cx + (rad + 12) * math.cos(a), cy + (rad + 12) * math.sin(a),
                     cx + (rad + 22) * math.cos(a), cy + (rad + 22) * math.sin(a), SUN, 2.4, .8)
        pen.text(cx, cy + 8, str(p["total"]), 40, ACCENT)
        pen.text(cx, cy + 28, noun(p["total"]), 18, PEN)

    alt = (f'{p["total"]} {noun(p["total"])} in the last 12 months; {p["prs"]} pull requests; '
           f'{p["repos"]} public repositories; contributed to {p["contributed"]}; '
           f'longest streak {days(p["streak"])}; {p["active"]} active days')
    return wrap(WIDTH, CARD_H, draw, alt), alt


# --- Dil dağılımı -----------------------------------------------------------------------

LANG_H = 124


def build_langs(langs: list[tuple[str, str, int]]) -> tuple[str, str]:
    total = sum(b for _, _, b in langs) or 1
    pct = lambda b: f"{100 * b / total:.1f}%"
    x0, bw, by, bh = 28, WIDTH - 56, 60, 18
    # Gösterge: el yazısında harf genişliği yaklaşık; sığmazsa yazı küçülür.
    size = 19
    need = lambda s: sum(20 + len(f"{n} {pct(b)}") * s * .47 for n, _, b in langs)
    while size > 13 and need(size) > bw - 8 * (len(langs) - 1):
        size -= 1
    gap = (bw - need(size)) / max(len(langs) - 1, 1)

    def draw(pen, _frame):
        pen.box(5, 5, WIDTH - 10, LANG_H - 10, PEN, 1.8, op=.7)
        title(pen, 28, 42, "languages", "public repositories")
        x = float(x0)
        for name, color, b in langs:
            w = bw * b / total
            pen.scribble_h(x, by, w, bh, color)
            x += w
            if x < x0 + bw - 1:
                pen.line(x, by, x, by + bh, PEN, 1.6, .7)
        pen.box(x0, by, bw, bh, PEN, 1.8)
        lx = float(x0)
        for name, color, b in langs:
            label = f"{name} {pct(b)}"
            pen.blob(lx + 7, by + 39, 5.5, color, 2, 1.0, fill=color, fill_op=.7)
            pen.raw(f'<text x="{lx + 19:.1f}" y="{by + 45}" font-size="{size}" fill="{PEN}">{name} '
                    f'<tspan fill="{ACCENT}">{pct(b)}</tspan></text>')
            lx += 20 + len(label) * size * .47 + gap

    alt = "Languages in public repositories: " + ", ".join(f"{n} {pct(b)}" for n, _, b in langs)
    return wrap(WIDTH, LANG_H, draw, alt), alt


# --- Commit takvimi ---------------------------------------------------------------------

def build_calendar(days: list[dict]) -> tuple[str, str]:
    days = sorted(days, key=lambda d: d["date"])
    first = days[0]["date"]
    sunday = first - dt.timedelta(days=(first.weekday() + 1) % 7)   # GitHub haftası pazar başlar
    cols = (days[-1]["date"] - sunday).days // 7 + 1
    width = max(WIDTH, LEFT + cols * (CELL + GAP) - GAP)
    grid_h = 7 * (CELL + GAP) - GAP
    height = TOP + grid_h + 40
    total = sum(d["count"] for d in days)

    def cell(pen, x, y, level):
        pen.quad(x, y, CELL, ACCENT if level else PEN, LEVEL_OP[level])

    def draw(pen, _frame):
        title(pen, LEFT, 26, f"{total} {noun(total)}", "last 6 months")

        # Ay adları: ayın ilk görüldüğü sütunun üstünde. İlk sütun yalnızca bir haftalıksa
        # (ay hemen değişiyorsa) etiket sıkışmasın diye yazılmaz.
        last_month = None
        for c in range(cols):
            month = (sunday + dt.timedelta(weeks=c)).month
            if month != last_month:
                squeezed = c == 0 and (sunday + dt.timedelta(weeks=1)).month != month
                if c < cols - 2 and not squeezed:
                    pen.text(LEFT + c * (CELL + GAP), TOP - 10, MONTHS[month - 1], 18, PEN, "start")
                last_month = month
        for row, name in ((1, "mon"), (3, "wed"), (5, "fri")):
            pen.text(0, TOP + row * (CELL + GAP) + CELL - 3, name, 17, PEN, "start")

        for d in days:
            col = (d["date"] - sunday).days // 7
            row = (d["date"].weekday() + 1) % 7
            cell(pen, LEFT + col * (CELL + GAP), TOP + row * (CELL + GAP), d["level"])

        # Gösterge: less ▢▢▢▢▢ more (sağ alt)
        ly = TOP + grid_h + 16
        lx = width - 5 * (CELL + GAP) + GAP - 48
        pen.text(lx - 8, ly + CELL - 3, "less", 17, PEN, "end")
        for i in range(5):
            cell(pen, lx + i * (CELL + GAP), ly, i)
        pen.text(lx + 5 * (CELL + GAP) + 4, ly + CELL - 3, "more", 17, PEN, "start")

    alt = f"{total} {noun(total)} in the last 6 months"
    return wrap(width, height, draw, alt), alt


# --- Haftanın günleri -------------------------------------------------------------------

DOODLE_H = 310


def build_weekdays(counts: list[int]) -> tuple[str, str]:
    def draw(pen, _frame):
        rng = pen.rng
        x0, x1, base, top = 62, WIDTH - 44, 248, 126
        peak = max(max(counts), 1)
        best = counts.index(max(counts))

        pen.text(40, 44, "which days do i commit?", 30, ACCENT, "start")
        pen.line(40, 56, 318, 54, ACCENT, 3, 2.0, .7)

        # gülen güneş
        sx, sy, sr = WIDTH - 72, 52, 20
        pen.scribble(sx - sr + 4, sy - sr + 5, 2 * sr - 8, 2 * sr - 9, SUN, 3.5, 11, .5)
        pen.blob(sx, sy, sr, SUN, 2.4)
        for i in range(9):
            a = i * 6.283 / 9 + rng.uniform(-.08, .08)
            pen.line(sx + (sr + 7) * math.cos(a), sy + (sr + 7) * math.sin(a),
                     sx + (sr + 17) * math.cos(a), sy + (sr + 17) * math.sin(a), SUN, 2.4, 1.0)
        pen.raw(f'<circle cx="{sx - 7}" cy="{sy - 5}" r="2" fill="{SUN}"/><circle cx="{sx + 7}" cy="{sy - 5}" r="2" fill="{SUN}"/>')
        pen.curve([(sx - 9 + rng.uniform(-1, 1), sy + 4), (sx, sy + 12 + rng.uniform(-1, 1)),
                   (sx + 9 + rng.uniform(-1, 1), sy + 4)], SUN, 2.2)

        # eksenler (kurşun kalem)
        pen.line(x0, top - 22, x0, base + 3, PEN, 2.2)
        pen.line(x0 - 4, base, x1 + 6, base, PEN, 2.2)

        slot = (x1 - x0 - 16) / 7
        bw = slot * .6
        for i, c in enumerate(counts):
            bx = x0 + 16 + i * slot + (slot - bw) / 2
            h = (base - top) * c / peak
            cx = bx + bw / 2
            if c:
                h = max(h, 6)
                pen.scribble(bx, base - h, bw, h, ACCENT)
                for _ in range(2):   # kenar iki kez geçilir: elle çizilmiş gibi
                    pen.line(bx, base, bx + rng.uniform(-1, 1), base - h, ACCENT)
                    pen.line(bx - 2, base - h, bx + bw + 2, base - h, ACCENT)
                    pen.line(bx + bw, base - h, bx + bw + rng.uniform(-1, 1), base, ACCENT)
                pen.text(cx, base - h - 9, str(c), 21, ACCENT)
            else:
                pen.text(cx + 4, base - 12, "z z z", 17, PEN)
            pen.text(cx, base + 26, DAYS[i], 21, PEN)

        # en yoğun güne ok: yazı çubuğun yanında, ok çubuğun üst köşesine iner
        if max(counts):
            bx = x0 + 16 + best * slot + slot / 2
            bt = base - max((base - top) * counts[best] / peak, 6)
            side = -1 if best >= 4 else 1          # yazı grafiğin içinde kalsın
            tx, ex, ey = bx + side * 50, bx + side * (bw / 2 + 7), bt + 16
            pen.text(tx, bt - 16, "best day!", 21, SUN, "start" if side > 0 else "end")
            pen.curve([(tx + side * 34, bt - 8), (tx + side * 30 + rng.uniform(-2, 2), bt + 12), (ex, ey)], SUN, 2.2)
            pen.line(ex, ey, ex + side * 10, ey - 6, SUN, 2.2, .8)
            pen.line(ex, ey, ex + side * 9, ey + 6, SUN, 2.2, .8)

    alt = "Commits by weekday, last 12 months: " + ", ".join(f"{d} {c}" for d, c in zip(DAYS, counts))
    return wrap(WIDTH, DOODLE_H, draw, alt), alt


# --- Yazım ------------------------------------------------------------------------------

def write_if_changed(path: pathlib.Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def main() -> None:
    profile = fetch_profile()
    images = {
        "numbers": build_card(profile),
        "languages": build_langs(fetch_langs()),
        "calendar": build_calendar(fetch_days()),
        "weekdays": build_weekdays(profile["weekdays"]),
    }
    readme = pathlib.Path("README.md")
    text = readme.read_text(encoding="utf-8")
    report = []
    for name, (image, alt) in images.items():
        changed = write_if_changed(pathlib.Path(f"assets/{name}.svg"), image)
        # Önbellek kırıcı: adres görselin içeriğiyle değişir.
        v = hashlib.sha1(image.encode("utf-8")).hexdigest()[:8]
        block = f'<!-- {name}:start -->\n<img src="assets/{name}.svg?v={v}" alt="{alt}">\n<!-- {name}:end -->'
        text = re.sub(rf"<!-- {name}:start -->.*?<!-- {name}:end -->", lambda _: block, text, count=1, flags=re.S)
        report.append(f"{name} {'güncellendi' if changed else 'aynı'}")
    report.append(f"README {'güncellendi' if write_if_changed(readme, text) else 'aynı'}")
    print(" | ".join(report))


if __name__ == "__main__":
    main()
