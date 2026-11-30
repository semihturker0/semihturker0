"""
Profil README'sindeki commit takvimini günceller — son 6 ay, gün gün (etiketler İngilizce).

Not: GitHub'ın takvimi commit'in yanında PR/issue gibi katkıları da sayar; bu hesapta
neredeyse hepsi commit olduğu için görselde "commits" yazar.

Üretir:   assets/stats.svg  (7 satır x 26 hafta; her gün bir kare)
          assets/card.svg   (istatistik kartı: PR, repo, seri, aktif gün + toplam halkası)
Günceller: README.md içindeki <!-- stats:... --> ve <!-- card:... --> blokları
           (görselin alt metni toplamı taşır — ekran okuyucu da duyar).

Veri: GitHub'ın kendi katkı takvimi (GraphQL). Renk kademesi de GitHub'ın
hesapladığı yoğunluk seviyesinden (contributionLevel) gelir, yani profildeki
yeşil takvimle aynı ölçü. Özel repolardaki katkılar, profil ayarlarında
"Private contributions" açıksa SAYI olarak dahildir — repo adı, commit mesajı
vb. hiçbir şey çekilmez ve hiçbir yere yazılmaz.

Dosyalar yalnızca içerik değiştiyse yeniden yazılır; Action her gün boş commit atmaz.
"""

import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import subprocess

LOGIN = os.environ.get("LOGIN", "semihturker0")
WEEKS = 26

ACCENT = "#7b8cde"   # semihturker.dev indigo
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
          contributionCalendar { totalContributions weeks { contributionDays { contributionCount } } }
        }
      }
    }
    """
    raw = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}", "-f", f"u={LOGIN}"],
                         capture_output=True, text=True, check=True).stdout
    u = json.loads(raw)["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    counts = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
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

    card, alt = build_card(fetch_profile())
    card_changed = write_if_changed(pathlib.Path("assets/card.svg"), card)
    cv = hashlib.sha1(card.encode("utf-8")).hexdigest()[:8]
    card_block = f'<!-- card:start -->\n<img src="assets/card.svg?v={cv}" alt="{alt}">\n<!-- card:end -->'
    updated = re.sub(r"<!-- card:start -->.*?<!-- card:end -->", lambda _: card_block,
                     updated, count=1, flags=re.S)
    readme_changed = write_if_changed(readme, updated)

    print(f"{total} {noun(total)} | svg {'güncellendi' if svg_changed else 'aynı'} | "
          f"kart {'güncellendi' if card_changed else 'aynı'} | README {'güncellendi' if readme_changed else 'aynı'}")


if __name__ == "__main__":
    main()
