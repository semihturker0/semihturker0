"""
Profil README'sindeki commit takvimini günceller — son 6 ay, gün gün (etiketler İngilizce).

Not: GitHub'ın takvimi commit'in yanında PR/issue gibi katkıları da sayar; bu hesapta
neredeyse hepsi commit olduğu için görselde "commits" yazar.

Üretir:   assets/stats.svg  (7 satır x 26 hafta; her gün bir kare)
Günceller: README.md içindeki <!-- stats:start --> ... <!-- stats:end --> bloğu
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
    readme_changed = write_if_changed(readme, updated)

    print(f"{total} {noun(total)} | svg {'güncellendi' if svg_changed else 'aynı'} | "
          f"README {'güncellendi' if readme_changed else 'aynı'}")


if __name__ == "__main__":
    main()
